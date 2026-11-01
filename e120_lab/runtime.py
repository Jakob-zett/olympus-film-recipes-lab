"""Explicit E120 state for bounded native service probes. SPDX-License-Identifier: MIT."""
import struct

from e120_lab.native_probe import BASE, CALLER, STACK, SP, SAVED, Region
from penf_boot_emulator import BootState, HOOK_RETURN


class E120State(BootState):
    """Reuse generic region/state mechanics without invoking PEN-F boot setup."""

    def __init__(self, image, entry, mask, frame, registers=None, regions=()):
        caller = b"\xdd" + struct.pack("<i", entry - CALLER) + bytes((mask, frame))
        self.regions = [Region("main", BASE, image, "rx"), Region("caller", CALLER, caller, "rx"),
                        Region("stack", STACK, bytes(0x10000), "rw", True),
                        Region("return_trampoline", HOOK_RETURN, b"\xcb" * 8, "rx"), *regions]
        self.regs = dict(SAVED, pc=CALLER, sp=SP, psw=0)
        self.regs.update(registers or {})
        self.events, self.steps, self.cpu = [], 0, 0
        # Native instruction limits still bound every run. Allow slow hosts to
        # exchange the large state payload without treating wall time as a
        # firmware failure. Other BootState users retain their 120 s default.
        self.execution_timeout = 600

    def skip_service(self, name, result=0):
        self.events.append({"kind": "model", "name": name, "entry": hex(self.regs["pc"]), "result": result})
        self.return_from_model(result)

    def summary(self):
        return {"instructions": self.steps, "pc": hex(self.regs["pc"]),
                "result": self.regs["d0"], "returned": self.regs["pc"] == CALLER + 7,
                "modeled_services": [e for e in self.events if e["kind"] == "model"]}
