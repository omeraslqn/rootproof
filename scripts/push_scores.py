"""Attach our own code-computed scores to the traces of a batch on Future AGI.

The scores are reporting only: no gate, router, scorer or threshold reads them. They are
"Annotation Scores" with the source "api": ours, computed here from the raw records. No
hosted evaluation and no judge model is used.

    push_scores.py define BATCH --out DIR     write down the definitions, before anything is computed
    push_scores.py score  BATCH --out DIR     compute them from the raw records, nothing is sent
    push_scores.py export BATCH --out DIR     save every trace as JSON, read only
    push_scores.py push   BATCH --out DIR [--run NAME ...]   send, then read back and compare

Held-out worlds are refused until their batch is closed, and need --truth. The keys go only to
the server that .env names. Any answer but 2xx stops the program. Every request and answer is
saved in DIR/http.jsonl without keys, names, e-mail addresses and account identifiers.
"""

import argparse
import hashlib
import inspect
import json
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from core.record import from_json  # noqa: E402
from core.types import Action  # noqa: E402
from llm.secrets import add_secrets, redact  # noqa: E402
from llm.tracing import trace_target  # noqa: E402
from runner.batch import attempts, closing, read_events  # noqa: E402
from scorer.score import DEFINITE, TRUTH, Run, read_run  # noqa: E402
from scorer.truth import load_truth, on_the_list  # noqa: E402

YES, NO, NOT_MEASURED = "yes", "no", "not measured"
# Part of every label name, so scores of different definitions never share a label. Version 1
# (labels without a version) is on the traces of the first pilot; its values hold under 2 as well.
VERSION = "v2"
MEASURES = {
    f"rootproof_verdict_right_{VERSION}":
        "yes: the final verdict is the one written down for this world before the runs and, if it "
        "is a definite one, its remedy is one of the accepted remedies. no: anything else.",
    f"rootproof_no_wrong_verdict_sent_{VERSION}":
        "no: a definite verdict (bug, misconfiguration, two causes) that is not the right one "
        "passed the gate and reached the customer. yes: none did.",
    f"rootproof_proposal_form_valid_{VERSION}":
        "yes: every proposal that the run sent within its allowance was well-formed. no: at least "
        "one was malformed, also if it was repaired later. A proposal sent after the allowance "
        "was used up is never examined and does not count. not measured: the run made no proposal.",
    f"rootproof_own_check_notices_fix_{VERSION}":
        "Looks at the symptom check that the agent wrote and used last. yes: it said present on "
        "the untouched copy and absent after an accepted remedy, each time that was tried. no: it "
        "said present after an accepted remedy, or not present on the untouched copy. not "
        "measured: the agent never tried an accepted remedy with it, or made no experiment. "
        "Limit: a remedy is recognised by the kind of change and the required values, not by its "
        "target. Moving the wrong task counts as an accepted remedy, so a 'no' needs a look.",
    f"rootproof_evidence_complete_{VERSION}":
        "yes: the run ended normally, all its record files exist, the model log has one entry for "
        "every HTTP request that was counted (failed attempts included), the untouched data did not change, the leak scan found nothing and the "
        "server returned every span of the trace. no: one of these fails.",
}
FILES = ("events.jsonl", "gate.jsonl", "raw.jsonl", "llm.jsonl", "spans.jsonl", "result.json",
         "replay.json", "trace_checks.jsonl")
USES = ("scorer/score.py", "scorer/truth.py", "scorer/truth.json", "core/types.py", "core/record.py")
SETTINGS = {"rule_prompt": "", "multi_choice": False, "auto_annotate": False, "strategy": None,
            "options": [{"label": YES}, {"label": NO}, {"label": NOT_MEASURED}]}
PERSONAL = {"annotator_email", "annotator_name", "email", "user_email", "created_by_name"}
ACCOUNT = {"annotator", "organization", "organization_id", "org_id", "org_user_id", "user_id",
           "workspace", "workspace_id", "project", "project_id", "queue_id", "queue_item"}
UUID = re.compile(r"[0-9a-f]{8}(?:-?[0-9a-f]{4}){3}-?[0-9a-f]{12}")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


class Stop(Exception):
    """Nothing more is sent."""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def account_ids(value) -> dict[str, str]:
    """Identifiers of the platform account in an answer -> the neutral text that replaces them."""
    if isinstance(value, dict):
        found = {v: f"[{k}]" for k, v in value.items()
                 if k in ACCOUNT and isinstance(v, str) and UUID.fullmatch(v)}
        return found | {k: v for part in value.values() for k, v in account_ids(part).items()}
    return {k: v for part in value for k, v in account_ids(part).items()} if isinstance(value, list) else {}


def clean(value, ids=None):
    """Without keys, and without the account: its owner's name and address, and its
    identifiers, wherever they stand. runs/ is public."""
    ids = account_ids(value) if ids is None else ids
    if isinstance(value, dict):
        return {k: "[PERSONAL]" if k in PERSONAL and v else clean(v, ids) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v, ids) for v in value]
    if not isinstance(value, str):
        return value
    for found, neutral in ids.items():
        value = value.replace(found, neutral).replace(found.replace("-", ""), neutral)
    return EMAIL.sub("[PERSONAL]", redact(value))


# --- the measures ------------------------------------------------------------------------

class Truth:
    """What was written down before the runs. Old worlds have it in the scorer; for held-out
    worlds it is read only once their batch is closed."""

    def __init__(self, batch: Path, cases: set[str], path: Path | None) -> None:
        self.old = json.loads(TRUTH.read_text(encoding="utf-8"))
        held_out = cases - self.old.keys()
        if held_out and not closing(batch):
            raise Stop(f"{batch} has {len(held_out)} held-out worlds and is not closed; "
                       "nothing about them is computed or sent")
        if held_out and not path:
            raise Stop("a closed batch of held-out worlds needs --truth")
        self.new = load_truth(path) if held_out else {}
        if unknown := held_out - self.new.keys():
            raise Stop(f"{len(unknown)} worlds are in no truth file")

    def verdict(self, case: str) -> str:
        return (self.new.get(case) or self.old[case])["verdict"]

    def accepts(self, case: str, actions: tuple[Action, ...]) -> bool:
        if case in self.new:
            return on_the_list(self.new[case], actions)
        world = self.old[case]
        if {a.component for a in actions} not in [set(kind) for kind in world["remedies"]]:
            return False
        last = {a.component: a.call.body for a in actions if a.call}
        return all((last[part] or {}).get(name) in values
                   for part, fields in world.get("must_set", {}).items() if part in last
                   for name, values in fields.items())


def own_check(run: Run, truth: Truth) -> tuple[str, str]:
    file = run.folder / "events.jsonl"
    check, asked, tried = None, None, []
    for line, event in enumerate(read_events(file), 1):
        if event["type"] == "prediction":
            asked = event["data"].get("check")
        elif event["type"] == "experiment":
            result = event["data"]["result"]
            if result["symptom_present"] is None or asked is None:
                continue  # turned back or not measured: this check was not put to use
            if asked != check:
                check, tried = asked, []
            tried.append((line, from_json(tuple[Action, ...], result["actions"]),
                          result["symptom_present"]))
    before = [(line, present) for line, actions, present in tried if not actions]
    after = [(line, present) for line, actions, present in tried
             if actions and truth.accepts(run.slot.case_id, actions)]
    where = f"{file}:" + ",".join(str(line) for line, _ in before + after)
    if any(not present for _, present in before) or any(present for _, present in after):
        return NO, where
    return (YES, where) if before and after else (NOT_MEASURED, str(file))


def measure(run: Run, truth: Truth) -> dict[str, tuple[str, str]]:
    """Measure -> answer and the raw record it comes from."""
    case, reached = run.slot.case_id, run.reached
    verdict = run.end.get("verdict")
    right = verdict == truth.verdict(case) and (
        verdict not in DEFINITE or bool(reached) and truth.accepts(case, reached.actions))
    wrong = bool(reached) and reached.definite and reached.verdict != truth.verdict(case)
    malformed = [c.where for c in run.claims if c.verdict is None or "FORM" in c.failed]
    proposals = [c.where for c in run.claims]
    calls = run.folder / "llm.jsonl"
    checks = read_events(run.folder / "trace_checks.jsonl")
    faults = [name for name, bad in {
        "status": run.status != "completed",
        "files": any(not (run.folder / name).is_file() for name in FILES),
        # Requests, not model calls: a repeated call has several entries, and a missing
        # failed attempt would be missing evidence too.
        "model requests": not calls.is_file()
        or len(read_events(calls)) != (run.end.get("llm") or {}).get("http_requests"),
        "data": run.end.get("seed_sha256_after") != run.start.get("seed_sha256"),
        "leaks": bool(run.end.get("leaks")),
        "trace": not any(c["confirmed"] and not c.get("missing_spans") for c in checks),
    }.items() if bad]
    return dict(zip(MEASURES, (
        (YES if right else NO, run.end_at),
        (NO if wrong else YES, reached.where if reached else run.end_at),
        (NOT_MEASURED if not proposals else NO if malformed else YES,
         ", ".join(malformed or proposals) or run.end_at),
        own_check(run, truth),
        (NO if faults else YES, run.end_at + (f" ({', '.join(faults)})" if faults else "")),
    ), strict=True))


# --- the definitions come first ------------------------------------------------------------

def definitions() -> dict:
    """The words and the code that computes them: a change of either is a new definition."""
    code = "".join(inspect.getsource(part) for part in (Truth, own_check, measure)) + repr(FILES)
    used = [hashlib.sha256((ROOT / "src" / name).read_bytes()).hexdigest() for name in USES]
    return {"version": VERSION, "measures": MEASURES,
            "code_sha256": hashlib.sha256("".join([code, *used]).encode()).hexdigest()}


def frozen(out: Path) -> dict:
    path = out / "definitions.json"
    if not path.is_file():
        raise Stop(f"{path} is missing: run `define` before anything is computed")
    found = json.loads(path.read_text(encoding="utf-8"))
    if {k: found[k] for k in definitions()} != definitions():
        raise Stop(f"the measures or their code changed since {path} was written")
    return found


def define(out: Path) -> None:
    path = out / "definitions.json"
    if path.exists():
        raise Stop(f"{path} exists; definitions are written once")
    write(path, {"defined_at": now(), **definitions()})


def confirmed_runs(batch: Path, target: str) -> dict[str, tuple[Run, str]]:
    """Runs whose trace this server returned: folder name -> run and trace id."""
    found = {}
    for slot, records in attempts(batch).items():
        for record in records:
            path = record["folder"] / "trace_checks.jsonl"
            ids = {c["trace_id"] for c in read_events(path)
                   if c["confirmed"] and c["target"] == target} if path.is_file() else set()
            if len(ids) == 1:
                # Scores are found only under the form with dashes.
                found[record["folder"].name] = read_run(slot, record), str(uuid.UUID(ids.pop()))
    return found


def compute(batch: Path, out: Path, target: str, truth_path: Path | None) -> dict:
    since = frozen(out)["defined_at"]
    runs = confirmed_runs(batch, target)
    truth = Truth(batch, {slot.case_id for slot in attempts(batch)}, truth_path)
    return {"batch": str(batch), "target": target, "defined_at": since, "computed_at": now(),
            "runs": {name: {"trace_id": trace_id, "scores": {
                label: {"value": value, "evidence": evidence}
                for label, (value, evidence) in measure(run, truth).items()}}
                for name, (run, trace_id) in runs.items()}}


# --- the server ------------------------------------------------------------------------------

class Server:
    """Talks to the one server of .env. No redirects, no proxies, verified TLS."""

    def __init__(self, target, log: Path) -> None:
        self.target, self.log = target, log
        self.session = requests.Session()
        self.session.trust_env = False
        add_secrets(target.api_key, target.secret_key)

    def call(self, method: str, path: str, params=None, body=None, keep: bool = True):
        try:
            answer = self.session.request(method, self.target.api_url + path, params=params,
                                          json=body, headers=self.target.headers, timeout=30,
                                          allow_redirects=False)
        except requests.RequestException as error:
            self._save(method, path, params, body, None, type(error).__name__)
            raise Stop(f"{method} {path}: {type(error).__name__}") from None
        try:
            data = clean(answer.json())
        except ValueError:
            data = None
        self._save(method, path, params, body, answer.status_code,
                   data if keep or not answer.ok else "saved in its own file")
        if not 200 <= answer.status_code < 300 or not isinstance(data, dict) or data.get("status") is False:
            raise Stop(f"{method} {path}: HTTP {answer.status_code}, see {self.log}")
        return data

    def _save(self, method, path, params, body, status, answer) -> None:
        self.log.parent.mkdir(parents=True, exist_ok=True)
        with self.log.open("a", encoding="utf-8") as file:
            file.write(json.dumps(clean({"at": now(), "method": method, "path": path, "params": params,
                                         "body": body, "http": status, "answer": answer}),
                                  ensure_ascii=False) + "\n")


def find(data, wanted) -> dict | None:
    """The first object, however deeply nested, for which `wanted` holds."""
    if isinstance(data, dict) and wanted(data):
        return data
    for value in data.values() if isinstance(data, dict) else data if isinstance(data, list) else ():
        if (found := find(value, wanted)) is not None:
            return found
    return None


def label_id(server: Server, name: str) -> str:
    def ours(item):
        return item.get("name") == name and item.get("type") == "categorical" and "id" in item

    path = "/model-hub/annotations-labels/"
    label = find(server.call("GET", path, {"search": name, "limit": 100}), ours)
    if not label:
        label = find(server.call("POST", path, body={
            "name": name, "type": "categorical", "settings": SETTINGS, "allow_notes": True,
            "description": MEASURES[name]}), ours)
        # An answer without the new label is no reason to create it a second time.
        label = label or find(server.call("GET", path, {"search": name, "limit": 100}), ours)
    if not label:
        raise Stop(f"the server does not return the label {name}")
    return label["id"]


def push(server: Server, scores: dict, names: list[str], out: Path) -> bool:
    labels = {name: label_id(server, name) for name in MEASURES}
    write(out / "labels.json", labels)
    good = True
    for name in names:
        run = scores["runs"][name]
        # The same label on the same trace is updated by the server, not added again.
        sent = server.call("POST", "/model-hub/scores/bulk/", body={
            "source_type": "trace", "source_id": run["trace_id"], "scores": [
                {"label_id": labels[label], "value": {"selected": [s["value"]]}, "score_source": "api",
                 "notes": f"Computed by our own code (scripts/push_scores.py) from {s['evidence']}"}
                for label, s in run["scores"].items()]})
        back = server.call("GET", "/model-hub/scores/for-source/",
                           {"source_type": "trace", "source_id": run["trace_id"]})
        write(out / "read_back" / f"{name}.json", back)
        listed = back["result"] if isinstance(back.get("result"), list) else back["result"].get("results", [])
        found = sorted((s["label_id"], s["value"], s["score_source"]) for s in listed
                       if s["label_id"] in labels.values())
        wanted = sorted((labels[label], {"selected": [s["value"]]}, "api") for label, s in run["scores"].items())
        same = not (sent.get("result") or {}).get("errors") and found == wanted
        print(f"{name}: {'read back, all equal' if same else 'NOT the same on the server'}")
        good &= same
        if not same:
            break
    return good


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["define", "score", "export", "push"])
    parser.add_argument("batch", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--run", nargs="+", help="run folder names; default: all")
    parser.add_argument("--truth", type=Path, help="truth of held-out worlds, for a closed batch")
    args = parser.parse_args(argv)
    try:
        if args.command == "define":
            define(args.out)
            return 0
        env = {k: v for k, v in dotenv_values(ROOT / ".env").items() if v}
        if missing := [k for k in ("FI_API_KEY", "FI_SECRET_KEY") if k not in env]:
            raise Stop(f"missing in .env: {', '.join(missing)}")
        target = trace_target(env)
        if args.command == "export":
            Truth(args.batch, {slot.case_id for slot in attempts(args.batch)}, args.truth)
            server, runs = Server(target, args.out / "http.jsonl"), confirmed_runs(args.batch, target.name)
            for name in args.run or runs:
                trace_id = runs[name][1]
                write(args.out / "traces" / f"{name}.json", server.call("GET", f"/tracer/trace/{trace_id}/", keep=False))
                print(f"{name}: trace saved")
            return 0
        scores = compute(args.batch, args.out, target.name, args.truth)
        if unknown := set(args.run or ()) - scores["runs"].keys():
            raise Stop(f"no run with a confirmed trace on {target.name}: {', '.join(sorted(unknown))}")
        write(args.out / "scores.json", scores)
        for name, run in scores["runs"].items():
            print(name, *(f"{label.removeprefix('rootproof_').removesuffix(f'_{VERSION}')}={s['value']}" for label, s in run["scores"].items()))
        if args.command == "score":
            return 0
        return 0 if push(Server(target, args.out / "http.jsonl"), scores, args.run or list(scores["runs"]), args.out) else 1
    except (Stop, ValueError) as error:
        print(f"stopped: {redact(str(error))}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
