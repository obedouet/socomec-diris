"""
Drop-in replacement for api/main.py: same endpoints as README.md, but
reading the Modbus bus directly (no /run/diris files, no shell spool).
Issue 2: a failed read returns 500 like the original -- it never crashes.
"""

from flask import Flask
from flask_restful import Resource, Api

from .reader import DirisReader
from .registers import ENDPOINTS

app = Flask(__name__)
api = Api(app)
reader = DirisReader()


def make_resource(endpoint):
    class _Value(Resource):
        def get(self):
            try:
                v = reader.read_endpoint(endpoint)
            except Exception as e:            # bus fault -> graceful 500
                return {"error": str(e)}, 500
            if v is None:                      # empty / discarded value
                return {"error": "no value"}, 500
            return v
    return _Value


for _path, _key in ENDPOINTS.items():
    api.add_resource(make_resource(_path), "/" + _path)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002)