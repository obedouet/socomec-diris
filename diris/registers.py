"""
Single source of truth for the Socomec Diris register map.
Derived from api/v1/{power,voltage,amperage}.py.
Each logical value is a 32-bit register read as 2 holding registers.
"""

from collections import namedtuple

Reg = namedtuple("Reg", "address name unit signed scale")

# scale multiplies the raw word to yield the engineering unit.
# signed=True applies the original correction: if raw>32768 -> raw-65535.
REGISTERS = {
    "phase1.voltage":    Reg(50520, "Phase 1 Voltage",    "V",   False, 1.0),
    "phase2.voltage":    Reg(50522, "Phase 2 Voltage",    "V",   False, 1.0),
    "phase3.voltage":    Reg(50524, "Phase 3 Voltage",    "V",   False, 1.0),
    "phase1.current":    Reg(50528, "Phase 1 Current",    "mA",  False, 1.0),
    "phase2.current":    Reg(50530, "Phase 2 Current",    "mA",  False, 1.0),
    "phase3.current":    Reg(50532, "Phase 3 Current",    "mA",  False, 1.0),
    "neutral.current":   Reg(774,   "Neutral Current",    "mA",  False, 1.0),

    "phase1.frequency":  Reg(788,   "Frequency",          "cHz", False, 1.0),

    "total.real":        Reg(790,   "Total Real Power",   "W",   True,  1.0),
    "total.apparent":    Reg(794,   "Total Apparent Pow", "VA",  False, 1.0),
    "total.energy":      Reg(856,   "Total Energy",       "kWh", False, 1.0),

    "phase1.real":       Reg(50544, "Phase 1 Real Power", "W",   True,  1.0),
    "phase2.real":       Reg(50546, "Phase 2 Real Power", "W",   True,  1.0),
    "phase3.real":       Reg(50548, "Phase 3 Real Power", "W",   True,  1.0),

    # NOTE: original v1/power.py returned 50550 for ALL three phases.
    # Per-phase reactive is most likely the sequence below -- confirm on HW.
    "phase1.reactive":   Reg(50550, "Phase 1 Reactive",   "VAR", True,  1.0),
    "phase2.reactive":   Reg(50552, "Phase 2 Reactive",   "VAR", True,  1.0),
    "phase3.reactive":   Reg(50554, "Phase 3 Reactive",   "VAR", True,  1.0),

    "phase1.apparent":   Reg(50556, "Phase 1 Apparent",   "VA",  False, 1.0),
    "phase2.apparent":   Reg(50558, "Phase 2 Apparent",   "VA",  False, 1.0),
    "phase3.apparent":   Reg(50560, "Phase 3 Apparent",   "VA",  False, 1.0),

    # power factor: raw 0..100 (see README "if >32768 then 65535-value")
    "phase1.pf":         Reg(50562, "Phase 1 PF",         "",    True,  1.0),
    "phase2.pf":         Reg(50564, "Phase 2 PF",         "",    True,  1.0),
    "phase3.pf":         Reg(50566, "Phase 3 PF",         "",    True,  1.0),
}

# endpoint path -> register key (mirrors the README / Flask api)
ENDPOINTS = {
    "total/real":       "total.real",
    "total/apparent":   "total.apparent",
    "total/kwh":        "total.energy",
    "phase1/voltage":   "phase1.voltage",
    "phase1/frequency": "phase1.frequency",
    "phase1/amps":      "phase1.current",
    "phase1/apparent":  "phase1.apparent",
    "phase1/reactive":  "phase1.reactive",
    "phase1/real":      "phase1.real",
    "phase1/pf":        "phase1.pf",
    "phase2/voltage":   "phase2.voltage",
    "phase2/amps":      "phase2.current",
    "phase2/apparent":  "phase2.apparent",
    "phase2/reactive":  "phase2.reactive",
    "phase2/real":      "phase2.real",
    "phase2/pf":        "phase2.pf",
    "phase3/voltage":   "phase3.voltage",
    "phase3/amps":      "phase3.current",
    "phase3/apparent":  "phase3.apparent",
    "phase3/reactive":  "phase3.reactive",
    "phase3/real":      "phase3.real",
    "phase3/pf":        "phase3.pf",
    "neutral/amps":     "neutral.current",
}