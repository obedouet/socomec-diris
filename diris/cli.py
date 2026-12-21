"""
Command-line entry point. Replaces modbus_spool.sh / modbus_read.sh /
modbus_read with a single, self-healing tool.

  python -m diris.cli list
  python -m diris.cli read phase1/voltage
  python -m diris.cli poll --interval 20
  python -m diris.cli json
"""

import argparse
import json
import sys
import time

from .reader import DirisReader
from .registers import REGISTERS, ENDPOINTS


def _parser():
    p = argparse.ArgumentParser(prog="diris", description="Socomec Diris Modbus reader")
    p.add_argument("--port", default=None)
    p.add_argument("--baud", type=int, default=None)
    p.add_argument("--parity", default=None)
    p.add_argument("--slave", type=int, default=None)
    p.add_argument("--retries", type=int, default=3)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    r = sub.add_parser("read")
    r.add_argument("endpoint", help="e.g. phase1/voltage")
    poll = sub.add_parser("poll")
    poll.add_argument("--interval", type=float, default=20.0)
    poll.add_argument("--once", action="store_true")
    sub.add_parser("json")
    return p


def _reader(args):
    kw = {}
    if args.port:   kw["port"] = args.port
    if args.baud:   kw["baudrate"] = args.baud
    if args.parity: kw["parity"] = args.parity
    if args.slave:  kw["slave"] = args.slave
    return DirisReader(**kw)


def main(argv=None):
    args = _parser().parse_args(argv)

    if args.cmd == "list":
        for path, key in sorted(ENDPOINTS.items()):
            reg = REGISTERS[key]
            print(f"{path:20s} reg={reg.address:<6d} unit={reg.unit:<4s} signed={reg.signed}")
        return 0

    with _reader(args) as r:
        if args.cmd == "read":
            if args.endpoint not in ENDPOINTS:
                print(f"unknown endpoint: {args.endpoint}", file=sys.stderr)
                return 2
            v = r.read_endpoint(args.endpoint, retries=args.retries)
            print(args.endpoint, "=" , v if v is not None else "<no value>")
            return 0 if v is not None else 1

        if args.cmd == "json":
            print(json.dumps(r.read_all(), indent=2))
            return 0

        if args.cmd == "poll":
            while True:
                for path, key in ENDPOINTS.items():
                    v = r.read(key, retries=args.retries)
                    if v is not None:            # empty/bad -> discard
                        print(f"{path} {v}", flush=True)
                if args.once:
                    break
                time.sleep(args.interval)
            return 0


if __name__ == "__main__":
    raise SystemExit(main())