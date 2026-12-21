"""All-in-one Socomec Diris Modbus reader (Issue 1).

Usage:
    from diris import DirisReader, REGISTERS, ENDPOINTS
    with DirisReader(port="/dev/ttyUSB1") as r:
        print(r.read_endpoint("total/real"))
"""

from .reader import DirisReader
from .registers import REGISTERS, ENDPOINTS, Reg

__all__ = ["DirisReader", "REGISTERS", "ENDPOINTS", "Reg"]