"""All-in-one Socomec Diris Modbus reader (Issue 1).

Usage:
    from diris import DirisReader, REGISTERS, ENDPOINTS
    with DirisReader() as r:        # device auto-detected, see reader.resolve_port
        print(r.read_endpoint("total/real"))
"""

from .reader import DirisReader, resolve_port
from .registers import REGISTERS, ENDPOINTS, Reg

__all__ = ["DirisReader", "REGISTERS", "ENDPOINTS", "Reg", "resolve_port"]