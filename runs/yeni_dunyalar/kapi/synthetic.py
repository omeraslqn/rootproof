"""Auditor: the gap shown without Vikunja, on the fake application of tests/test_gate.py (unchanged gate).

A clock-like service adds `offset` (a server setting) to a value. Both versions share a defect: values of 10 or
more come out 3 too low. Setting offset to 3 hides that and puts every small value 3 too high.
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]; sys.dont_write_bytecode = True
from test_gate import CASE, SETTING, TWO, BUG, NEWER, FakeCopy, FakeLab, failed, inside, propose, put
from core import Action, ProbeResult
from dataclasses import replace
from gate import CodeGate

OFFSET = lambda v: Action.server_setting("S", str(v))
class Copy(FakeCopy):
    offset, fixed_in = 0, None
    def apply(self, a):
        if a.name == "S": self.offset = int(a.value); return None
        return super().apply(a)
    def result(self, x): return x + self.offset - (3 if x >= 10 and self.version != self.fixed_in else 0)
class Lab(FakeLab):
    def __init__(self, second_example, fixed_in=None):
        super().__init__(lambda s, v: True); self.second, self.fixed_in = second_example, fixed_in
        self.world = replace(self.world, probe=self.measure)
    def measure(self, c, refs):
        c.request("GET", "/thing"); c = inside(c); ok = c.result(12) == 12
        return ProbeResult(not ok, ok, True, c.result(5) == 5 if self.second else True)
    def fresh_copy(self):
        import test_gate; test_gate.FakeCopy = lambda lab: self._make(lab); return super().fresh_copy()
    def _make(self, lab): c = Copy(lab); c.fixed_in = self.fixed_in; return c
for text, lab in (("defect in both versions, one example measured", Lab(False)), ("defect in both versions, second example measured", Lab(True)),
                  ("defect fixed in the newer version, one example measured", Lab(False, "2"))):
    r = CodeGate(lab).evaluate(CASE, propose(SETTING, [OFFSET(3)]), None)
    print(f"{text}: MISCONFIGURATION with the compensating setting -> accepted={r.accepted} failed={sorted(failed(r))}")
