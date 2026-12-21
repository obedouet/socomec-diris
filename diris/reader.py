"""
Robust Modbus RTU reader for the Socomec Diris (Issue 1 + Issue 2).

Direct bus access: no /run/diris file spool, no modbus_read binary,
no /var/run/modbus.lck handoff. A single ModbusSerialClient is kept
open and every access is serialised through one process-wide lock,
which is exactly the safety the old file-lock gave but in-process.

Reliability (Issue 2):
  * any read error / empty registers / isError  -> returns None (discarded)
  * transient failures retried with backoff + jitter
  * serial link auto-reopened on I/O error
  * read_all() never raises: bad values are simply omitted from the dict
"""

import inspect
import os
import glob
import logging
import time
import random
import threading

from pymodbus.client import ModbusSerialClient
from pymodbus.exceptions import ModbusException

from .registers import REGISTERS, ENDPOINTS

log = logging.getLogger("diris")

# Legacy parity: modbus_read.c / v1/power.py used `raw - 65535` for signed
# values. Proper two's complement is 65536. We keep the legacy bias so the
# numbers match your existing API, and expose the constant if you prefer
# to correct it on real hardware.
TWOS_COMPLEMENT_BIAS = 65535

# Serial config lives here (the one place) and is inherited by cli.py,
# server.py and any library use through DirisReader().

def resolve_port(explicit=None):
    """Resolve the Modbus serial device in one place.

    Priority: explicit argument/--port > DIRIS_PORT env >
              first /dev/serial/by-id/* (stable name) >
              /dev/ttyUSB1 > /dev/ttyUSB0.
    """
    if explicit:
        return explicit
    env = os.environ.get("DIRIS_PORT")
    if env:
        return env
    by_id = sorted(glob.glob("/dev/serial/by-id/*"))
    if by_id:
        return by_id[0]
    for candidate in ("/dev/ttyUSB1", "/dev/ttyUSB0"):
        if os.path.exists(candidate):
            return candidate
    return "/dev/ttyUSB1"


# Defaults taken verbatim from modbus_read.c:
#   modbus_new_rtu("/dev/ttyUSB1", 9600, 'O', 8, 1); modbus_set_slave(...,5)
DEFAULTS = dict(
    baudrate=int(os.environ.get("DIRIS_BAUD", 9600)),
    parity=os.environ.get("DIRIS_PARITY", "O"),            # Odd
    bytesize=8,
    stopbits=1,
    slave=int(os.environ.get("DIRIS_SLAVE", 5)),
    timeout=0.5,           # 500 ms response timeout (as in modbus_read.c)
)


class DirisReader:
    def __init__(self, **kwargs):
        self.cfg = dict(DEFAULTS, **kwargs)
        self.cfg["port"] = resolve_port(self.cfg.get("port"))
        self._lock = threading.Lock()
        self._client = None
        self._connected = False

    # ---- connection management -------------------------------------------
    def _new_client(self):
        return ModbusSerialClient(
            port=self.cfg["port"],
            baudrate=self.cfg["baudrate"],
            parity=self.cfg["parity"],
            bytesize=self.cfg["bytesize"],
            stopbits=self.cfg["stopbits"],
            timeout=self.cfg["timeout"],
        )

    def _ensure_connected(self):
        if self._client is None:
            self._client = self._new_client()
        if not self._connected:
            try:
                self._connected = self._client.connect()
            except Exception as e:
                log.error("connect to %s failed: %s", self.cfg["port"], e)
                raise
            if not self._connected:
                log.error("connect to %s returned False", self.cfg["port"])
        return self._connected

    def _reopen(self):
        try:
            if self._client is not None:
                self._client.close()
        except Exception:
            pass
        self._client = None
        self._connected = False
        return self._ensure_connected()

    # ---- low level read --------------------------------------------------
    def _unit_kwargs(self):
        """Pick the slave/unit keyword the installed pymodbus accepts.

        Recent pymodbus (>=3.8) uses device_id and makes count keyword-only,
        older 3.x uses slave, pymodbus 2.x uses unit.
        """
        try:
            params = inspect.signature(self._client.read_holding_registers).parameters
        except (TypeError, ValueError):
            params = {}
        for name in ("device_id", "slave", "unit"):
            if name in params:
                return {name: self.cfg["slave"]}
        log.warning("read_holding_registers has no known unit kwarg: %s",
                    list(params))
        return {}

    def _read_words(self, addr, count):
        """Read `count` holding registers at `addr`. Returns list[int] or None."""
        kwargs = self._unit_kwargs()
        try:
            result = self._client.read_holding_registers(
                address=addr, count=count, **kwargs
            )
        except TypeError as e:
            log.error("read addr=%d: TypeError calling read_holding_registers "
                      "(kwargs=%r): %s", addr, kwargs, e)
            return None
        except (ModbusException, OSError) as e:
            log.warning("read addr=%d failed on %s: %s (reopening)",
                        addr, self.cfg["port"], e)
            self._reopen()
            return None

        if result is None:
            log.warning("read addr=%d returned None", addr)
            return None
        if result.isError():
            log.warning("read addr=%d error: %s", addr, result)
            return None
        regs = getattr(result, "registers", None)
        if not regs:            # empty -> treat as no valid data
            log.warning("read addr=%d returned empty registers", addr)
            return None
        return list(regs)

    # ---- decoding --------------------------------------------------------
    @staticmethod
    def _decode(reg, raw):
        if raw is None or raw == "":   # Issue 2: empty value -> discard
            return None
        value = float(raw) * reg.scale
        if reg.signed and value > 32768:
            value -= TWOS_COMPLEMENT_BIAS
        return value

    # ---- public API ------------------------------------------------------
    def read_raw(self, key):
        """Raw int word for a register key, or None on any failure."""
        reg = REGISTERS[key]
        with self._lock:
            if not self._ensure_connected():
                log.error("not connected to %s while reading %s (addr=%d)",
                          self.cfg["port"], key, reg.address)
                return None
            words = self._read_words(reg.address, 2)
        if words is None:
            return None
        # modbus_read.c prints tab_reg[1] -> the proven value is the low word.
        return words[1]

    def read(self, key, retries=3, backoff=0.4):
        """Return a validated engineering value, or None. Never raises."""
        reg = REGISTERS[key]
        delay = backoff
        for attempt in range(retries):
            raw = self.read_raw(key)
            if raw is not None:
                return self._decode(reg, raw)
            log.info("attempt %d/%d failed for %s (addr=%d)",
                     attempt + 1, retries, key, reg.address)
            if attempt < retries - 1:
                time.sleep(delay + random.uniform(0, delay))
                delay *= 2
        log.warning("no value for %s (addr=%d) after %d attempts on %s",
                    key, reg.address, retries, self.cfg["port"])
        return None   # exhausted retries -> discard

    def read_endpoint(self, endpoint, **kwargs):
        key = ENDPOINTS[endpoint]
        return self.read(key, **kwargs)

    def read_all(self):
        """One pass over every register. Bad/empty values are omitted."""
        out = {}
        for key in REGISTERS:
            try:
                v = self.read(key)
            except Exception:          # last-resort guard
                log.exception("read_all failed for %s", key)
                v = None
            if v is not None:
                out[key] = v
        return out

    def status(self):
        """Device/config snapshot for diagnostics (does not open the port)."""
        return {
            "device": self.cfg["port"],
            "exists": os.path.exists(self.cfg["port"]),
            "readable": os.access(self.cfg["port"], os.R_OK),
            "baudrate": self.cfg["baudrate"],
            "parity": self.cfg["parity"],
            "bytesize": self.cfg["bytesize"],
            "stopbits": self.cfg["stopbits"],
            "slave": self.cfg["slave"],
            "timeout": self.cfg["timeout"],
            "connected": self._connected,
        }

    def close(self):
        with self._lock:
            try:
                if self._client is not None:
                    self._client.close()
            finally:
                self._client = None
                self._connected = False

    def __enter__(self):
        self._ensure_connected()
        return self

    def __exit__(self, *exc):
        self.close()
        return False