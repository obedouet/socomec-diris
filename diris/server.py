"""
Drop-in replacement for api/main.py: same endpoints as README.md, but
reading the Modbus bus directly (no /run/diris files, no shell spool).
Issue 2: a failed read returns 500 like the original -- it never crashes.
"""

import os
import sys

from flask import Flask
from flask_restful import Resource, Api

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from diris.reader import DirisReader
from diris.registers import ENDPOINTS

app = Flask(__name__)
api = Api(app)
reader = DirisReader()


def make_resource(path):
    class _Value(Resource):
        def get(self):
            try:
                v = reader.read_endpoint(path)
            except Exception as e:            # bus fault -> graceful 500
                return {"error": str(e)}, 500
            if v is None:                      # empty / discarded value
                return {"error": "no value"}, 500
            return v
    return _Value


for _path in ENDPOINTS:
    _name = "value_" + _path.replace("/", "_")
    api.add_resource(make_resource(_path), "/" + _path, endpoint=_name)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002)