"""Every subset of the checks a reply can speak about: is a sentence there without its passed check?"""
import itertools, sys
sys.path[:0] = ["src", "tests"]
from core.types import *
from runner.reply import support_reply
from test_reply import CASE, NEWER, LIE
C = CheckCode
claims = {"removed the problem on every copy": [{C.VERSION_ONLY, C.SYMPTOM_AFTER}], "removed the problem.": [{C.VERSION_ONLY}],
 "did not remove the problem": [{C.VERSION_ONLY}], "removed it on every copy": [{C.SYMPTOM_AFTER}], "gone on every copy": [{C.SYMPTOM_AFTER}],
 "both needed": [{C.EACH_PART_ALONE}], "enough alone": [{C.EACH_PART_ALONE}], "every untouched": [{C.SYMPTOM_BEFORE}], "then worked": [{C.GOAL}],
 "no unintended change": [{C.DATA}], "kept working": [{C.HEALTHY}], "Restarting alone": [{C.RESTART_ONLY}], "We measured this": [set(C)]}
bad, n, dup = {}, 0, 0
codes = [C.SYMPTOM_BEFORE, C.SYMPTOM_AFTER, C.GOAL, C.DATA, C.HEALTHY, C.RESTART_ONLY, C.EACH_PART_ALONE, C.VERSION_ONLY]
for v in (Verdict.SOFTWARE_BUG, Verdict.MISCONFIGURATION, Verdict.TWO_CAUSES):
    fix = Hypothesis("h", LIE, v, Remedy((NEWER,)))
    for state in itertools.product(("passed", "failed", "missing"), repeat=len(codes)):
        checks = tuple(GateCheck(c, s == "passed") for c, s in zip(codes, state) if s != "missing"); ok = {c.code for c in checks if c.passed}
        text = support_reply(CASE, Proposal(v, (fix,), "h", draft_reply=LIE), GateResult(v, checks)); n += 1
        for words, (need,) in claims.items():
            if words in text and not (ok if words == "We measured this" else need <= ok): bad.setdefault((v.value, words), sorted(c.value for c in ok))
        if text.count("newer version") > 1 and v is not Verdict.TWO_CAUSES: dup += 1
print(n, "replies; sentences without their check:", bad, "; said twice:", dup)
