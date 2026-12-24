"""Offline tests: scripted model, fake tools, invented case.

    .venv/bin/python -m pytest tests/test_arms_llm.py
"""

import json
import unittest
from dataclasses import replace

from arm_support.case_files import load_cases
from arm_support.fake_llm import FakeLLM, ToolCall, reply
from arm_support.fake_toolbox import FakeToolbox, demo_case
from arms import common, k2, k3, k3b, k4
from core import ApiResponse, BudgetExceeded, Verdict

CHECK = {"description": "wrong name", "steps": [{"method": "GET", "path": "/user"}],
         "present_when": [{"step": 0, "path": "body.name", "op": "eq", "value": "sample"}]}
SET = {"kind": "API", "call": {"method": "POST", "path": "/thing", "body": {"a": 1}}}
NEW = {"kind": "VERSION", "value": "1.1.0"}


def hypothesis(id, implies, *actions):
    return {"id": id, "statement": id, "implies": implies, "remedy": {"actions": list(actions)}}


BUG = hypothesis("h1", "SOFTWARE_BUG", NEW)
CONFIG = hypothesis("h2", "MISCONFIGURATION", SET)
BOTH = hypothesis("h3", "TWO_CAUSES", SET, NEW)


def expects(**kw):
    return [{"hypothesis_id": k, "expects_symptom": v} for k, v in kw.items()]


def world(cure):
    """/user is right once every kind of action in `cure` was applied."""
    def respond(call, actions):
        if call.method != "GET":
            return ApiResponse(200, {})
        good = cure <= {a.kind.value for a in actions}
        return ApiResponse(200, {"name": "right" if good else "sample"})
    return respond


START = reply(calls=[("check_symptom", {"check": CHECK, "hypotheses": [BUG, CONFIG]})])
TRY_NEW = reply(calls=[("try_version_or_restart",
                        {"step": NEW, "predictions": expects(h1=False, h2=True)})])
TRY_SET = reply(calls=[("try_actions", {"actions": [SET], "predictions": expects(h2=False)})])


def propose(verdict, chosen=None, rival=None, text="Draft."):
    data = {"verdict": verdict, "draft_reply": text}
    if chosen:
        data |= {"chosen_id": chosen, "rival_id": rival}
    return reply(calls=[("propose_verdict", data)])


class K4(unittest.TestCase):
    def go(self, replies, respond=None, max_calls=25, **kw):
        tools = FakeToolbox(demo_case(), respond=respond, **kw)
        llm = FakeLLM(tools, replies, max_calls)
        self.play(tools, llm)
        return tools, llm

    def play(self, tools, llm):
        """Run as the runner does: it notes the cap when BudgetExceeded arrives."""
        self.capped = False
        try:
            k4.run(tools.case, tools, llm)
        except BudgetExceeded:
            self.capped = True
        self.check_protocol(llm)

    def patched(self, replies, patch, **kw):
        """Like `go`, with `patch(call, run)` in place of `run_tool`."""
        tools = FakeToolbox(demo_case(), **kw)
        llm = FakeLLM(tools, replies)
        run = llm.run_tool
        llm.run_tool = lambda call: patch(call, run)
        self.play(tools, llm)
        return tools, llm

    def check_protocol(self, llm):
        """Every tool call is answered once, directly after its message."""
        for request in llm.requests:
            messages = request["messages"]
            for i, m in enumerate(messages):
                ids = [c["id"] for c in m.get("tool_calls", [])]
                after = messages[i + 1:i + 1 + len(ids)]
                self.assertEqual(ids, [a.get("tool_call_id") for a in after])

    def results(self, llm):
        return [json.loads(m["content"]) for m in llm.requests[-1]["messages"]
                if m["role"] == "tool"]

    def test_accepted_with_filled_hypotheses(self):
        tools, _ = self.go([START, TRY_NEW, TRY_SET, propose("SOFTWARE_BUG", "h1", "h2")],
                           world({"VERSION"}))
        self.assertIs(tools.accepted.verdict, Verdict.SOFTWARE_BUG)
        self.assertEqual(tools.accepted.symptom_check.description, "wrong name")

    def test_rejection_then_retry(self):
        both = reply(calls=[("try_version_or_restart", {
            "step": NEW, "config_actions": [SET], "hypotheses": [BOTH],
            "predictions": expects(h3=False)})])
        tools, llm = self.go(
            [START, TRY_NEW, propose("SOFTWARE_BUG", "h1", "h2"), both,
             propose("TWO_CAUSES", "h3", "h1")], world({"VERSION"}), rejections=[("GOAL",)])
        self.assertIs(tools.accepted.verdict, Verdict.TWO_CAUSES)
        rejected = self.results(llm)[2]
        self.assertEqual(rejected["failed"], ["GOAL"])
        self.assertIn(k4.PROMPTS["rejected"], rejected["notice"])

    def test_two_rejections_end_the_run(self):
        tools, llm = self.go(
            [START, TRY_NEW] + [propose("SOFTWARE_BUG", "h1", "h2")] * 2, world({"VERSION"}),
            rejections=[("GOAL",), ("VERDICT",)])
        self.assertIsNone(tools.accepted)
        self.assertEqual(len(llm.requests), 4)

    def proposals(self, tools):
        return [e for e in tools.log if e[0] == "propose_verdict"]

    def test_unsupported_definite_proposal_reaches_the_gate(self):
        tools, llm = self.go(
            [START, TRY_NEW, propose("SOFTWARE_BUG", "h1", "h2"), propose("NOT_PROVEN")])
        self.assertEqual(len(self.proposals(tools)), 2)
        self.assertEqual(self.results(llm)[2]["failed"], ["HYPOTHESIS"])
        self.assertEqual(tools.budget.proposals, 2)
        self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)

    def test_every_definite_proposal_is_sent(self):
        claim = {"verdict": "SOFTWARE_BUG", "chosen_id": "x", "rival_id": "y"}
        beside = reply(calls=[("read_state", {"path": "/user"}), ("propose_verdict", claim)])
        for first in (beside, reply(calls=[("propose_verdict", claim)]),
                      reply("I say " + json.dumps(claim))):
            tools, _ = self.go([first, propose("NOT_PROVEN")])
            self.assertEqual(len(self.proposals(tools)), 2)
            self.assertEqual(tools.budget.proposals, 2)
        double = reply(calls=[("propose_verdict", claim)] * 2)
        tools, _ = self.go([double])
        self.assertEqual(len(self.proposals(tools)), 2)
        self.assertFalse(self.capped)

    def test_hypothesis_changed_in_the_proposal_is_sent_as_written(self):
        changed = reply(calls=[("propose_verdict", {
            "verdict": "SOFTWARE_BUG", "chosen_id": "h1", "rival_id": "h2",
            "hypotheses": [{**BUG, "statement": "other"}], "draft_reply": "x"})])
        tools, _ = self.go([START, TRY_NEW, changed, propose("NOT_PROVEN")], world({"VERSION"}))
        sent = self.proposals(tools)[0]
        self.assertEqual(sent[1].chosen.statement, "other")
        self.assertEqual([c.value for c in sent[2]], ["HYPOTHESIS"])

    def test_failed_gate_measurement_is_no_rejection(self):
        left = [True]

        def patch(call, run):
            if call.name == "propose_verdict" and left:
                left.clear()
                return json.dumps({"accepted": False, "failed": ["MEASUREMENT"], "messages": ["m"],
                                   "proposals_left": 2,
                                   "budget_left": {"experiments": 8, "proposals": 2}})
            return run(call)
        tools, llm = self.patched([START, TRY_NEW] + [propose("SOFTWARE_BUG", "h1", "h2")] * 2,
                                  patch, respond=world({"VERSION"}))
        notice = self.results(llm)[2]["notice"]
        self.assertIn(k4.PROMPTS["gate_measurement"], notice)
        self.assertNotIn("rejected", notice)
        self.assertIs(tools.accepted.verdict, Verdict.SOFTWARE_BUG)

    def test_failed_experiment_measurement_changes_no_status(self):
        def patch(call, run):
            result = json.loads(run(call))
            if call.name == "try_version_or_restart":
                result |= {"symptom_present": None, "measurement_failed": True, "charged": True,
                           "hypothesis_status": {"h1": "REFUTED", "h2": "OPEN"}}
            return json.dumps(result)
        _, llm = self.patched([START, TRY_NEW, propose("NOT_PROVEN")], patch)
        result = self.results(llm)[1]
        self.assertEqual(result["hypothesis_status"], {"h1": "OPEN", "h2": "OPEN"})
        self.assertEqual(result["notice"], k4.PROMPTS["experiment_measurement"])

    def test_uncharged_check_error_is_passed_on(self):
        def patch(call, run):
            if call.name != "check_symptom":
                return run(call)
            return json.dumps({"error": "no value at 'x'", "charged": False,
                               "budget_left": {"experiments": 10, "proposals": 2}})
        _, llm = self.patched([START, propose("NOT_PROVEN")], patch)
        result = self.results(llm)[0]
        self.assertEqual(result["error"], "no value at 'x'")
        self.assertEqual(result["notice"], k4.PROMPTS["not_charged"])

    def test_gate_details_reach_the_model(self):
        details = {"failed": ["MINIMAL", "DATA", "OTHER_TIMES"], "unneeded_fields": ["a"],
                   "changed_fields": ["b"]}

        def patch(call, run):
            result = json.loads(run(call))
            if result.get("accepted") is False:
                result |= details
            return json.dumps(result)
        _, llm = self.patched([START, propose("SOFTWARE_BUG", "h1", "h2"), propose("NOT_PROVEN")],
                              patch)
        result = self.results(llm)[1]
        self.assertEqual({k: result[k] for k in details}, details)
        self.assertIn("another time of day", result["notice"])

    def test_read_that_fails_becomes_a_tool_error(self):
        def patch(call, run):
            if call.name == "read_state":
                raise TimeoutError("too large")
            return run(call)
        tools, llm = self.patched([reply(calls=[("read_state", {"path": "/user"})]),
                                   propose("NOT_PROVEN")], patch)
        self.assertIn("narrower", self.results(llm)[0]["error"])
        self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)

    def test_huge_or_deep_read_does_not_crash(self):
        deep = '{"status": 200, "body": ' + "[" * 200_000 + "]" * 200_000 + "}"
        huge = json.dumps({"status": 200, "body": {f"k{i}": "x" * 50 for i in range(60_000)}})
        error = json.dumps({"error": "x" * 500_000})
        for text in (deep, huge, error):
            def patch(call, run):
                return text if call.name == "read_state" else run(call)
            _, llm = self.patched([reply(calls=[("read_state", {"path": "/user"})]),
                                   propose("NOT_PROVEN")], patch)
            content = llm.requests[-1]["messages"][-1]["content"]
            self.assertLessEqual(len(content), k4.FRESH_CHARS)

    def test_malformed_and_unknown_calls_return_errors(self):
        broken = reply(calls=[("try_actions", None)])
        broken.tool_calls[0] = ToolCall("call_0", "try_actions", None, "{oops")
        tools, llm = self.go([
            broken, reply(calls=[("no_such_tool", {})]),
            reply(calls=[("check_symptom", {"check": {"steps": []}})]),
            reply(calls=[("check_symptom", {"check": "text", "hypotheses": "text"})]),
            propose("NOT_PROVEN")])
        self.assertTrue(all("error" in r for r in self.results(llm)))
        self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)
        self.assertEqual(tools.budget.experiments, 0)  # turned back, not charged

    def test_failing_action_is_reported(self):
        def respond(call, actions):
            return ApiResponse(200, {"name": "sample"}) if call.method == "GET" \
                else ApiResponse(412, {"message": "no"})
        tools, llm = self.go([START, TRY_SET, propose("NOT_PROVEN")], respond)
        result = self.results(llm)[1]
        self.assertIsNone(result["symptom_present"])
        self.assertIn("did not succeed", result["error"])
        self.assertEqual(result["hypothesis_status"]["h2"], "OPEN")

    def test_experiment_needs_rivals_and_predictions(self):
        no_rival = reply(calls=[("try_actions", {"actions": [SET], "hypotheses": [CONFIG],
                                                 "predictions": expects(h2=False)})])
        no_prediction = reply(calls=[("try_actions", {"actions": [SET]})])
        same_remedy = reply(calls=[("try_actions", {
            "actions": [SET], "predictions": expects(h2=False),
            "hypotheses": [CONFIG, {**CONFIG, "id": "h9", "implies": "SOFTWARE_BUG"}]})])
        tools, llm = self.go([no_rival, same_remedy, START, no_prediction, propose("NOT_PROVEN")])
        self.assertEqual([r.get("error") for r in self.results(llm)],
                         [k4.PROMPTS["need_rivals"], k4.PROMPTS["need_rivals"], None, k4.PROMPTS["need_predictions"]])
        self.assertEqual(tools.budget.experiments, 1)

    def test_one_experiment_per_reply_and_proposal_alone(self):
        many = reply(calls=[
            ("read_state", {"path": "/user"}),
            ("check_symptom", {"check": CHECK}), ("check_symptom", {"check": CHECK}),
            ("propose_verdict", {"verdict": "NOT_PROVEN", "draft_reply": "x"})])
        tools, llm = self.go([many, propose("NOT_PROVEN", text="later")])
        self.assertEqual(tools.budget.experiments, 1)
        self.assertEqual([r.get("error") for r in self.results(llm)],
                         [None, None, k4.PROMPTS["one_experiment"], k4.PROMPTS["proposal_alone"]])
        self.assertEqual(tools.accepted.draft_reply, "later")

    def test_text_reply_is_nudged(self):
        tools, llm = self.go([reply("Thinking."), propose("NOT_PROVEN")])
        self.assertEqual(llm.requests[1]["messages"][-1]["content"], k4.PROMPTS["no_tool_call"])
        self.assertEqual({r["tool_choice"] for r in llm.requests}, {"auto"})

    def test_experiment_budget_runs_out(self):
        check = reply(calls=[("check_symptom", {"check": CHECK})])
        tools, llm = self.go([check] * 11 + [propose("NOT_PROVEN")])
        self.assertEqual(tools.budget.experiments, 10)
        self.assertIn(k4.PROMPTS["no_experiments"], self.results(llm)[-1]["notice"])

    def test_call_cap(self):
        read = reply(calls=[("read_state", {"path": "/user"})])
        tools, llm = self.go([read] * 25)
        self.assertEqual((len(llm.requests), llm.calls_left), (25, 0))
        for i, request in enumerate(llm.requests):
            self.assertEqual(len(request["tools"]), 1 if i >= 23 else 5)
        notices = [r.get("notice", "") for r in self.results(llm)]
        self.assertEqual(notices[17], "")
        self.assertIn(k4.PROMPTS["wrap_up"], notices[18])
        self.assertIn(k4.PROMPTS["last_replies"], notices[22])
        self.assertTrue(self.capped)
        self.assertIsNone(tools.accepted)

    def test_cap_after_a_rejection_on_the_last_call(self):
        self.go([START, TRY_NEW, propose("SOFTWARE_BUG", "h1", "h2")], world({"VERSION"}),
                max_calls=3, rejections=[("GOAL",)])
        self.assertTrue(self.capped)

    def test_retry_fits_after_forced_proposal(self):
        tools, _ = self.go(
            [START, TRY_NEW, propose("SOFTWARE_BUG", "h1", "h2"), propose("NOT_PROVEN")],
            world({"VERSION"}), max_calls=4, rejections=[("GOAL",)])
        self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)

    def test_history_stays_small_and_signatures_survive(self):
        big = {"items": [{"id": i, "text": "x" * 80} for i in range(400)]}
        reads = []
        for i in range(20):
            r = reply(calls=[("read_state", {"path": "/user"})])
            r.message["tool_calls"][0]["extra_content"] = {"signature": f"s{i}"}
            reads.append(r)
        _, llm = self.go(reads + [propose("NOT_PROVEN")], lambda c, a: ApiResponse(200, big))
        messages = llm.requests[-1]["messages"]
        sent = [m for m in messages if m["role"] == "assistant"]
        self.assertTrue(all(m is r.message for m, r in zip(sent, reads, strict=True)))
        contents = [m["content"] for m in messages if m["role"] == "tool"]
        self.assertTrue(all(len(c) <= k4.FRESH_CHARS for c in contents))
        self.assertTrue(all(len(c) <= k4.OLD_CHARS for c in contents[:-k4.FRESH_TURNS]))
        for c in contents:
            self.assertGreater(json.loads(c)["shortened"]["original_chars"], 30_000)
            self.assertIn("left out", c)
            items = json.loads(c)["body"]["items"]  # right after a second shortening, too
            self.assertEqual(items[-1], f"[{400 - (len(items) - 1)} items left out]")


    def test_many_reads_in_one_reply_share_the_space(self):
        reads = reply(calls=[("read_state", {"path": "/user"})] * 8)
        for i, call in enumerate(reads.tool_calls):
            call.id = reads.message["tool_calls"][i]["id"] = f"r{i}"
        _, llm = self.go([reads, propose("NOT_PROVEN")],
                         lambda c, a: ApiResponse(200, ["x" * 90] * 200))
        contents = [m["content"] for m in llm.requests[-1]["messages"] if m["role"] == "tool"]
        self.assertEqual(len(contents), 8)
        self.assertLessEqual(sum(map(len, contents)), k4.TURN_CHARS)


class Single(unittest.TestCase):
    FULL = {"verdict": "SOFTWARE_BUG", "hypotheses": [BUG, CONFIG], "chosen_id": "h1",
            "rival_id": "h2", "symptom_check": CHECK, "draft_reply": "Draft."}

    def go(self, arm, answer, **kw):
        tools = FakeToolbox(demo_case(), experiments=0, proposals=1, investigates=False, **kw)
        llm = FakeLLM(tools, [answer], 1)
        arm.run(tools.case, tools, llm)
        return tools, llm

    def test_same_request(self):
        requests = [self.go(arm, propose("NOT_PROVEN"))[1].requests for arm in (k2, k3)]
        self.assertEqual(*requests)
        self.assertEqual(k2.PROMPTS, k3.PROMPTS)
        self.assertEqual([d["function"]["name"] for d in requests[0][0]["tools"]],
                         ["propose_verdict"])

    def test_accepted_as_call_or_text(self):
        for answer in (reply(calls=[("propose_verdict", self.FULL)]),
                       reply("Here: {x} ```json\n" + json.dumps(self.FULL) + "\n```")):
            tools, _ = self.go(k3, answer)
            self.assertIs(tools.accepted.verdict, Verdict.SOFTWARE_BUG)

    def test_rejected_or_malformed_leaves_nothing_accepted(self):
        tools, _ = self.go(k3, reply(calls=[("propose_verdict", self.FULL)]),
                           rejections=[("GOAL",)])
        self.assertIsNone(tools.accepted)
        tools, _ = self.go(k2, reply(calls=[("propose_verdict", {"verdict": "MAYBE"})]))
        self.assertIsNone(tools.accepted)

    def test_unusable_text_closes_unproven(self):
        tools, _ = self.go(k2, reply('{"verdict": "MAYBE"}'))  # a claim, though malformed
        self.assertIsNone(tools.accepted)
        self.assertEqual(tools.budget.proposals, 1)
        for text in ("", "No idea {"):
            tools, _ = self.go(k2, reply(text))
            self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)


class K3b(unittest.TestCase):
    """K3 with two proposals and the words K4 gets after a rejection."""

    def go(self, replies, **kw):
        tools = FakeToolbox(demo_case(), experiments=0, proposals=2, investigates=False,
                            form_repairs=4, **kw)
        llm = FakeLLM(tools, replies, 6)
        k3b.run(tools.case, tools, llm)
        return tools, llm

    FULL = reply(calls=[("propose_verdict", Single.FULL)])

    def test_a_rejection_is_answered_once_more(self):
        tools, llm = self.go([self.FULL] * 2, rejections=[("GOAL",)])
        self.assertIs(tools.accepted.verdict, Verdict.SOFTWARE_BUG)
        told = json.loads(llm.requests[1]["messages"][-1]["content"])
        self.assertEqual((told["failed"], told["proposals_left"]), (["GOAL"], 1))
        self.assertEqual(told["notice"], common.REJECTED)
        for name in ("rejected", "malformed"):
            self.assertEqual(k4.PROMPTS[name], k3b.PROMPTS[name])
        self.assertIs(llm.requests[1]["messages"][2], self.FULL.message)
        for request in llm.requests:
            self.assertEqual([d["function"]["name"] for d in request["tools"]], ["propose_verdict"])
            self.assertEqual(request["tool_choice"], common.TOOL_CHOICE)

    def test_two_judged_proposals_end_it_so_other_calls_only_repair_form(self):
        tools, llm = self.go([self.FULL] * 6, rejections=[("GOAL",), ("VERDICT",)])
        self.assertIsNone(tools.accepted)
        self.assertEqual(len(llm.requests), 2)
        _, llm = self.go([self.FULL])
        self.assertEqual(len(llm.requests), 1)

    def test_a_reply_without_a_proposal(self):
        tools, llm = self.go([reply("Hm."), reply(json.dumps(Single.FULL))])
        self.assertEqual(llm.requests[1]["messages"][-1]["content"], k3b.PROMPTS["no_tool_call"])
        self.assertIs(tools.accepted.verdict, Verdict.SOFTWARE_BUG)
        tools, llm = self.go([reply("Hm.")] * 6)
        self.assertIs(tools.accepted.verdict, Verdict.NOT_PROVEN)
        self.assertEqual(len(llm.requests), 6)

    def test_an_empty_body_comes_back_with_the_name_of_the_field_and_is_free(self):
        empty = {**SET, "call": {**SET["call"], "body": {}}}
        first = {**Single.FULL, "hypotheses": [BUG, hypothesis("h2", "MISCONFIGURATION", empty)]}
        tools, llm = self.go([reply(calls=[("propose_verdict", first)]), self.FULL, self.FULL],
                             rejections=[("GOAL",)])
        self.assertIn("hypotheses[1].remedy.actions[0].call.body: missing or empty",
                      llm.requests[1]["messages"][-1]["content"])
        self.assertIs(tools.accepted.verdict, Verdict.SOFTWARE_BUG)

    def test_only_the_task_differs_from_k3(self):
        self.assertTrue(k3b.PROMPTS["system"].startswith(common.KNOWLEDGE))
        self.assertIn("2 proposals and 6 replies", k3b.PROMPTS["system"])
        self.assertNotIn("one answer", k3b.PROMPTS["system"])


class Text(unittest.TestCase):
    def test_derived_fields_are_explained_to_all(self):
        self.assertIn('".shown" or ".cards"', common.KNOWLEDGE)

    def test_same_knowledge(self):
        for arm in (k2, k4):
            self.assertTrue(arm.PROMPTS["system"].startswith(common.KNOWLEDGE))

    def test_body_written_as_text_is_decoded(self):
        call = {"method": "POST", "path": "/a", "body": '{"b": 1}'}
        self.assertEqual(common.decode_bodies([call])[0]["body"], {"b": 1})
        call["body"] = "plain"
        self.assertEqual(common.decode_bodies(call), call)

    def test_every_case_is_shown_whole_without_its_label(self):
        for case in load_cases():
            text = common.case_message(case)
            self.assertEqual(text, common.case_message(replace(case, case_id="other")))
            for name, body in case.state.items():
                self.assertIn(f"\n{name} -> ", text)
                self.assertIn(common.compact(body), text)
            self.assertNotIn("omitted_fields", text)

    def test_direct_body_is_shown_as_it_is(self):
        body = {"id": 1, "note": "fields left out: owner"}
        text = common.case_message(replace(demo_case(), state={"/a": body, "/b": [body]}))
        self.assertIn(f"/a -> {common.compact(body)}\n/b -> {common.compact([body])}", text)

    def test_gate_rule_is_shared(self):
        for arm in (k2, k3, k3b, k4):
            self.assertIn("restores each changed field in turn", arm.PROMPTS["system"])
            self.assertIn("holds at any time of day", arm.PROMPTS["system"])


if __name__ == "__main__":
    unittest.main()
