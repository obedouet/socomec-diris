# modbus reader for Socomec Diris

Here is a set of tools to read data from a Socomec's Diris circuit metering with a RS485/Modbus unit

## Requisites
 - Socomec Diris (tested on A21) with Modbus option
 - Modbus USB device
 - Python 3 and the dependencies in `requirements.txt` (new package)
 - libmodbus and gcc (only for the legacy C tools)

## Python package (`diris/`, recommended)

The `diris` package talks to the Modbus bus directly: no `/run/diris` spool,
no `modbus_read` binary, no `libmodbus`. It replaces the spool scripts and the
old Flask API with the same endpoints.

### Install
```
python3 -m pip install -r requirements.txt
```

### Serial device selection

The device is resolved once in `diris/reader.py` and inherited by both the CLI
and the server. Priority:
1. `--device` (server) or `--port` (CLI)
2. `DIRIS_PORT` environment variable
3. first `/dev/serial/by-id/*` entry (stable name across replugs)
4. `/dev/ttyUSB1`
5. `/dev/ttyUSB0`

Serial defaults (overridable with `DIRIS_BAUD`, `DIRIS_PARITY`, `DIRIS_SLAVE`):
9600 baud, odd parity (`O`), 8 data bits, 1 stop bit, slave 5. The user running
the service must have read/write access to the device (usually the `dialout`
group on Linux).

### API server
```
python3 -m diris.server                                  # auto-detect device
python3 -m diris.server --device /dev/ttyUSB0            # override device
DIRIS_PORT=/dev/ttyUSB0 python3 -m diris.server          # override via env
python3 -m diris.server --listen 5002                    # HTTP listen port
```

The HTTP API listens on `0.0.0.0:5002` by default and exposes the same
endpoints listed in "API CALLS" below. A failed Modbus read returns HTTP 500
with a JSON body such as `{"error": "no value", "device": "/dev/ttyUSB0"}` and
is logged to stderr.

Diagnostics:
```
curl -s http://localhost:5002/health
```
`/health` returns the selected device, whether it exists and is readable, the
serial settings, and the connection state.

Logging level can be changed with `DIRIS_LOG_LEVEL` (default `INFO`), e.g.
```
DIRIS_LOG_LEVEL=DEBUG python3 -m diris.server
```

### CLI (same reader, no HTTP)
```
python3 -m diris.cli list
python3 -m diris.cli read phase1/voltage
python3 -m diris.cli json
python3 -m diris.cli poll --interval 20
python3 -m diris.cli --port /dev/ttyUSB0 read phase1/voltage
```

## Legacy C tool

It's an helper to diagnose issues when trying to setup the python API.

### Build

With gcc:
```
gcc -O2 -o modbus_read modbus_read.c -lmodbus
```

#### Run (legacy spool)

From current directory:
```
Usage: ./modbus_read [-d device] [-t timeout_ms] [register]
```

## API CALLS

`python3 -m diris.server` listen on port 5002 on all interfaces by default.

```
/total/real : total real power in Watts
/total/apparent : total apparent power in VA
/total/kwh : total energy in kWh
/phase1/frequency : in cents of Hz
/phase1/voltage : in volts
/phase1/amps : in mA
/phase1/apparent : apparent power in VA
/phase1/reactive : reactive power in VAR
/phase1/real : real power in Watts
/phase1/pf : Power Factor
/phase2/voltage : in volts
/phase2/amps : in mA
/phase2/apparent : apparent power in VA
/phase2/reactive : reactive power in VAR
/phase2/real : real power in Watts
/phase2/pf : Power Factor
/phase3/voltage : in volts
/phase3/amps : in mA
/phase3/apparent : apparent power in VA
/phase3/reactive : reactive power in VAR
/phase3/real : real power in Watts
/phase3/pf : Power Factor
/neutral/amps : in mA
/health : device/settings/connection diagnostics (new package only)
```

Real Power is signed, as it can be negative.
Power Factor need to be converted, if value is over 32768, you have to do "65535 - value" to find the real value.

Modbus read failures return HTTP 500. With the new package the body includes
the reason and the device used, and the failure is also written to the server
log.


