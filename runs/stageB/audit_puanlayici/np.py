"""NOT_PROVEN worlds must not move a superiority claim in either direction."""
import tempfile
from synth import *
from scorer.protocol import Protocol
from scorer.truth import check_rulings
def go(ur, bad_arm):
    b = Batch(tempfile.mkdtemp() + "/b")
    for w in TRUTH:
        for r in (1, 2, 3):
            tn = b.run("k1", w, r)
            for arm in ("k4", "k3b"):
                a = [(prop(B, [VER]), "ok")] if w.startswith("case-n") and arm == bad_arm else [(right(w), "ok")] if arm == "k4" and r <= ur.get(w, 0) else []
                b.run(arm, w, r, a, first=(tn, False, N))
    P = Protocol(b.p, TRUTH, check_rulings({"schema": 2, "pilot_bodies_complete": {"met": True, "evidence": "e"}}, TRUTH))
    return [n.status for n in P.claims()], P.compare("U", "C", None).value, len(P.wrong())
for name, got, want in [
  ("C wrong 6x on NOT_PROVEN, U +2 on one firm world: no U-C claim", go({"case-b1": 2}, "k3b"), (["NOT MET", "NOT MET"], "2 - 0 = 2", 6)),
  ("U wrong 6x on NOT_PROVEN, U +8 in 3 firm worlds: claims by firm worlds only", go({"case-b1": 3, "case-b2": 3, "case-m1": 2}, "k4"), (["MET", "MET"], "8 - 0 = 8", 6))]:
    print("OK  " if got == want else "DIFF", name, "|", got)
