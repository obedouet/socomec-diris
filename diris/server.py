"""
Drop-in replacement for api/main.py: same endpoints as README.md, but
reading the Modbus bus directly (no /run/diris files, no shell spool).
Issue 2: a failed read returns 500 like the original -- it never crashes.

Serial device selection is NOT configured here: DirisReader() owns it
(DIRIS_PORT env or auto-detection of /dev/serial/by-id/*, ttyUSB1, ttyUSB0).
Use --device only to override it for this process.

Usage:
  python3 -m diris.server
  python3 -m diris.server --device /dev/ttyUSB0
  DIRIS_PORT=/dev/serial/by-id/usb-FTDI_...-if00-port0 python3 -m diris.server
"""

import argparse
import logging
import os
import sys

from flask import Flask
from flask_restful import Resource, Api

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from diris.reader import DirisReader
from diris.registers import ENDPOINTS

logging.basicConfig(
    level=os.environ.get("DIRIS_LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("diris.server")

DEFAULT_LISTEN_PORT = 5002


def make_resource(reader, path):
    class _Value(Resource):
        def get(self):
            try:
                v = reader.read_endpoint(path)
            except Exception as e:            # bus fault -> graceful 500
                log.exception("read failed for %s", path)
                return {"error": str(e), "device": reader.cfg["port"]}, 500
            if v is None:                      # empty / discarded value
                log.warning("no value for %s on %s", path, reader.cfg["port"])
                return {"error": "no value", "device": reader.cfg["port"]}, 500
            return v
    return _Value


def make_health(reader):
    class Health(Resource):
        def get(self):
            return reader.status()
    return Health


def create_app(reader):
    app = Flask(__name__)
    api = Api(app)
    for path in ENDPOINTS:
        endpoint = "value_" + path.replace("/", "_")
        api.add_resource(make_resource(reader, path), "/" + path, endpoint=endpoint)
    api.add_resource(make_health(reader), "/health", endpoint="health")
    return app


app = create_app(DirisReader())


def main(argv=None):
    parser = argparse.ArgumentParser(prog="diris.server")
    parser.add_argument("--device", "--port", dest="device", default=None,
                        help="serial device override (default: DirisReader logic)")
    parser.add_argument("--listen", type=int, default=DEFAULT_LISTEN_PORT,
                        help=f"HTTP listen port (default: {DEFAULT_LISTEN_PORT})")
    args = parser.parse_args(argv)

    reader = DirisReader(port=args.device)
    log.info("serial device = %s (%s, slave %s)",
             reader.cfg["port"], reader.cfg["parity"], reader.cfg["slave"])
    create_app(reader).run(host="0.0.0.0", port=args.listen)


if __name__ == "__main__":
    main()
