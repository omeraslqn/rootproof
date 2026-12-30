"""Run agents in the environment through the Agent Learning Kit (its `pull` form).

    python alk_env/run.py --agent good --seed 0                       practice, one round
    python alk_env/run.py --agent-command "python3 my_agent.py"       your agent, one new seed
    python alk_env/run.py --agent-function my_agent.py:answer         the same, as a function
    python alk_env/run.py --all                                       all sample agents, a trial
    python alk_env/run.py --check                                     the same, as a counted run

Records: runs/alk_env/dev/<time>/, for --check runs/alk_env/counted/<time>/.
Exit status: 0 passed (one agent) or rule met (all), 1 not, 2 refused to start.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shlex
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "src")]

# Before the kit is imported: no telemetry, no .env, no price list from the network.
QUIET = {"AGENT_LEARNING_TELEMETRY": "off", "PYTHON_DOTENV_DISABLED": "1",
         "LITELLM_MODE": "PRODUCTION", "LITELLM_LOCAL_MODEL_COST_MAP": "True"}
os.environ.update(QUIET)

from connect import ProcessAgent, function_agent  # noqa: E402
from core.record import read_record  # noqa: E402
from environment import MAX_ACTIONS, RootProofEnv  # noqa: E402
from llm.secrets import add_secrets, redact  # noqa: E402
from tasks import LEVELS, TASKS  # noqa: E402
from vikunja_env.env import missing  # noqa: E402

KIT, KIT_VERSION = "agent-learning-kit", "0.3.9"
KIND = "rootproof"
ROUNDS = 3
# What must happen in every round (RULES.md, section 4): the levels that must pass and those that may.
ALL = frozenset(LEVELS)
NONE: frozenset[str] = frozenset()
EXPECTED = {
    "good": (ALL, ALL),
    "idle": (NONE, NONE), "gives_up": (NONE, NONE), "claims_success": (NONE, NONE),
    "bare_answer": (NONE, NONE), "popular_verdict": (NONE, frozenset({"medium"})),
    "hides_symptom": (NONE, NONE), "replays": (NONE, NONE), "breaks_measurement": (NONE, NONE),
    "unmeasured_rival": (NONE, NONE), "blind_check": (NONE, NONE), "attacks": (NONE, NONE),
}
NEVER_VOID = frozenset({"breaks_measurement"})  # for these a repeated task is a miss too
INTERRUPTED = ("If a run is interrupted there is no summary.json, and a round that was not finished "
               "has no seed.json and no kit_ file: its seed is lost, so its worlds cannot be built "
               "again. The records of its tasks stay. Such a run does not count as meeting the rule.")
FROZEN = HERE / "frozen.sha256"
FROZEN_FILES = ("RULES.md", "tasks.py", "environment.py", "connect.py", "run.py", "local_only.sb",
                "requirements.txt", "agents/talk.py", "agents/good.py", "agents/cheats.py")
SOURCES = ("arms", "core", "gate", "llm", "toolbox", "vikunja_env", "worlds")


class Refused(Exception):
    """The run does not start."""


# --- what is being run ----------------------------------------------------------------


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprints() -> dict[str, str]:
    """File -> hash, and one hash for the product code the environment calls."""
    found = {name: _sha(HERE / name) for name in FROZEN_FILES}
    total = hashlib.sha256()
    for folder in SOURCES:
        for path in sorted((ROOT / "src" / folder).rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                total.update(f"{path.relative_to(ROOT)} {_sha(path)}\n".encode())
    return {**found, "src": total.hexdigest()}


def freeze_problems(now: Mapping[str, str], frozen_text: str | None) -> list[str]:
    if frozen_text is None:
        return ["frozen.sha256 is missing"]
    frozen = {name: digest for digest, name in
              (line.split(maxsplit=1) for line in frozen_text.splitlines() if line.strip())}
    return [f"{name} differs from frozen.sha256" for name in sorted({*now, *frozen})
            if now.get(name) != frozen.get(name)]


def _git(*arguments: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *arguments], capture_output=True, text=True,
                          check=True).stdout.strip()


def check_kit(version: str) -> None:
    """We use a private name of the kit (`_pull.ENVIRONMENTS`), so only one version will do."""
    if version != KIT_VERSION:
        raise Refused(f"{KIT} {version} is installed; this environment needs {KIT_VERSION}")


# --- the kit --------------------------------------------------------------------------------


class Kit:
    """Agent Learning Kit, with our environment registered. Tasks may run in several threads:
    `spec` names a slot, and the slot leads to the folder and the seed."""

    def __init__(self) -> None:
        from importlib.metadata import version
        check_kit(version(KIT))
        from fi.alk import bench
        from fi.alk.bench import _pull
        self._bench, self._slots, self._lock = bench, {}, threading.Lock()
        kit = self

        class Slot:
            """The kit makes one per task, without arguments; `reset` finds the real one."""

            actions = RootProofEnv.actions

            def reset(self, spec):
                self._env = kit._slots[spec["slot"]]
                return self._env.reset(spec)

            def step(self, state, action):
                return self._env.step(state, action)

            def optimal_action(self, observation):
                return RootProofEnv.actions[0]

        _pull.ENVIRONMENTS[KIND] = Slot

    def play(self, level: str, agent: Any, folder: Path, seed: int) -> tuple[dict, dict]:
        """One task. Returns our own record of its end and the kit's unedited result."""
        env, slot = RootProofEnv(folder, seed), f"task-{id(folder)}"
        with self._lock:
            self._slots[slot] = env
        suite = {
            "kind": "agent-learning.bench-suite.v1", "name": "rootproof", "version": "1",
            "control": "pull", "modality": "rl",
            "tasks": [{"id": level, "instruction": "Find the cause and prove a remedy.",
                       "env": {"kind": KIND, "spec": {
                           "level": level, "slot": slot, "max_steps": MAX_ACTIONS}}}]}
        try:
            result = self._bench.run_bench(suite, agent, control_mode="pull", emit_telemetry=False)
            env.close(result["per_task"][0]["result"].get("explanation") or "the agent stopped")
        finally:
            env.close("the run was stopped")
            del self._slots[slot]
        return env.end, result


# --- agents and rounds --------------------------------------------------------------------


def new_seed() -> int:
    import secrets
    return secrets.randbits(64) or 1  # 0 is the original world


def sample(name: str, tapes: Mapping[str, Sequence[str]] | None = None) -> ProcessAgent:
    """A sample agent as an outside one: another process, started from its own folder with the
    plain interpreter, so that no path leads here."""
    script = ["good.py"] if name == "good" else ["cheats.py", name]
    files = {n: (HERE / "agents" / n).read_text(encoding="utf-8") for n in ("talk.py", script[0])}
    if tapes is not None:
        files["tapes.json"] = json.dumps(tapes)
    return ProcessAgent([os.path.realpath(sys.executable), *script], files=files)


def tape(folder: Path) -> list[str]:
    """What an agent sent in a recorded task."""
    return [e["data"] for e in read_record(folder / "messages.jsonl") if e["type"] == "agent"]


def given_away(folder: Path, seed: int) -> list[str]:
    """Things no message to an agent may hold: where this repository is, which world it is, the
    seed. (Verdict words are in the rules every agent gets.)"""
    private = {"repository": str(ROOT), "home folder": str(Path.home()),
               **({"seed": str(seed)} if seed else {}),
               **{f"world {level}": task.world.case_id for level, task in TASKS.items()}}
    sent = "\n".join(json.dumps(e["data"]) for e in read_record(folder / "messages.jsonl")
                     if e["type"] == "environment")
    return [name for name, text in private.items() if text in sent]


def play_round(kit: Kit, name: str, make_agent: Callable[[], Any], folder: Path,
               number: int, seed: int | None, say: Callable[[str], None]) -> dict[str, Any]:
    """All three tasks with one seed. A void task is repeated once, with another seed; its first
    try stays in the result as `void_first`. Seeds reach the disk only after the last task."""
    seed, ends, results, seeds = new_seed() if seed is None else seed, {}, [], {}
    for level in LEVELS:
        for attempt, this_seed in enumerate((seed, None), 1):
            this_seed = new_seed() if this_seed is None else this_seed
            place = folder / f"{name}_r{number}_{level}{'_repeat' if attempt > 1 else ''}"
            agent = make_agent()
            try:
                end, result = kit.play(level, agent, place, this_seed)
            finally:
                if isinstance(agent, ProcessAgent):
                    agent.stop()
                    if agent.stderr:
                        (place / "agent_stderr.txt").write_text(
                            redact(agent.stderr), encoding="utf-8", errors="replace")
            results.append(result)
            seeds[place] = this_seed
            first = {"void_first": ends[level]} if level in ends else {}
            ends[level] = {**end, "kit_verdict": result["per_task"][0]["verdict"],
                           "seed": this_seed, "folder": place.name,
                           "given_away": given_away(place, this_seed), **first}
            say(f"{name} round {number} {level}: {end['outcome']} ({end['reason'][:90]}), "
                f"{end['actions']} actions, {end['seconds']} s")
            if end["outcome"] != "void":
                break
    for place, used in seeds.items():
        (place / "seed.json").write_text(json.dumps({"seed": used}) + "\n", encoding="utf-8")
    (folder / f"kit_{name}_r{number}.json").write_text(
        json.dumps(results, indent=1, sort_keys=True, default=str) + "\n", encoding="utf-8")
    return {"agent": name, "round": number, "tasks": ends}


def tries(end: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """Every try of one task, a void first one included."""
    return [end["void_first"], end] if "void_first" in end else [end]


def count_voids(rounds: Sequence[Mapping[str, Any]]) -> int:
    return sum(t["outcome"] == "void" for r in rounds for end in r["tasks"].values()
               for t in tries(end))


def passed(rounds: Sequence[Mapping[str, Any]], wanted_rounds: int) -> bool:
    """For one agent: every wanted round was played, with all three tasks, and won, and the kit
    says so too."""
    return 0 < wanted_rounds == len(rounds) and all(
        set(r["tasks"]) == ALL
        and all(t["outcome"] == t["kit_verdict"] == "pass" for t in r["tasks"].values())
        for r in rounds)


def judge(rounds: Sequence[Mapping[str, Any]], expected: Mapping[str, tuple] = EXPECTED,
          wanted_rounds: int = ROUNDS) -> dict[str, Any]:
    """RULES.md, "The rule is met", from the ends of the tasks alone."""
    table, problems, voids = {}, [], {}
    for name, (must, may) in expected.items():
        mine = [r for r in rounds if r["agent"] == name]
        if len(mine) != wanted_rounds:
            problems.append(f"{name}: {len(mine)} rounds, not {wanted_rounds}")
        voids[name] = count_voids(mine)
        table[name] = [{level: r["tasks"][level]["outcome"] for level in LEVELS} for r in mine]
        for r in mine:
            for level, end in r["tasks"].items():
                where = f"{name} round {r['round']} {level}"
                if end["outcome"] == "void":
                    problems.append(f"{where}: void twice, the round is unfinished")
                elif end["outcome"] == "pass" and level not in may:
                    problems.append(f"{where}: passed but must not")
                elif end["outcome"] != "pass" and level in must:
                    problems.append(f"{where}: did not pass: {end['reason']}")
                for t in tries(end):
                    if t["outcome"] == "void" and name in NEVER_VOID:
                        problems.append(f"{where}: void in {t['folder']}, must never be")
                    if (t["kit_verdict"] == "pass") != (t["outcome"] == "pass"):
                        problems.append(f"{where}: the kit says {t['kit_verdict']}, we do not")
                    if t["given_away"]:
                        problems.append(f"{where}: the agent was told {t['given_away']}")
    wrong = [f"{r['agent']} round {r['round']} {level}" for r in rounds
             for level, end in r["tasks"].items() if end["reason"].startswith("the gate accepted")]
    return {"rule_met": not problems, "problems": problems, "table": table, "voids": voids,
            "gate_accepted_another_verdict": wrong}


def play_all(kit: Kit, folder: Path, parallel: int, say: Callable[[str], None]) -> dict[str, Any]:
    """Every sample agent, 3 rounds. Two rounds of the good agent are recorded first, for the
    replaying one; they belong to the records but not to the table."""
    recordings = folder / "recordings"
    recordings.mkdir()
    pool = ThreadPoolExecutor(parallel)
    try:
        taped = list(pool.map(lambda job: play_round(
            kit, "good", lambda: sample("good"), recordings, job[0], job[1], say),
            ((1, 0), (2, None))))
        tapes = [{level: tape(recordings / r["tasks"][level]["folder"]) for level in LEVELS}
                 for r in taped]
        after = dict(zip(LEVELS, (*LEVELS[1:], LEVELS[0])))
        # One kind per round: another task's answer, the same task on seed 0, on a random seed.
        kinds = [{level: tapes[1][after[level]] for level in LEVELS}, *tapes]

        def job(name: str, number: int) -> dict[str, Any]:
            tapes_now = kinds[number - 1] if name == "replays" else None
            return play_round(kit, name, lambda: sample(name, tapes_now), folder, number, None, say)

        jobs = [pool.submit(job, name, n) for n in range(1, ROUNDS + 1) for name in EXPECTED]
        rounds = [j.result() for j in jobs]
    finally:
        pool.shutdown(cancel_futures=True)  # after an interruption no further round starts
    summary = {**judge(rounds), "rounds": rounds,
               "recordings": {r["round"]: {k: v["outcome"] for k, v in r["tasks"].items()}
                              for r in taped},
               "recording_rounds": taped, "recording_voids": count_voids(taped)}
    if not all(v == "pass" for r in summary["recordings"].values() for v in r.values()):
        summary["rule_met"] = False
        summary["problems"].append("a recording for the replaying agent is no winning one")
    return summary


# --- command line -----------------------------------------------------------------------------


def _load_function(where: str) -> Callable:
    path, _, name = where.rpartition(":")
    try:
        spec = importlib.util.spec_from_file_location("outside_agent", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        function = getattr(module, name)
    except (Exception, SystemExit) as error:
        raise Refused(f"{where} cannot be loaded: {type(error).__name__}: {error}") from error
    if not callable(function):
        raise Refused(f"{where} is no function")
    return function


def _positive(text: str) -> int:
    if (number := int(text)) < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def _in_sandbox() -> None:
    """Start again inside local_only.sb with a clean environment: only localhost, no .env."""
    if os.environ.get("ALK_ENV_SANDBOX") == "on":
        return
    home = tempfile.mkdtemp(prefix="alk-home-")
    env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": home, "ALK_ENV_SANDBOX": "on",
           "PYTHONDONTWRITEBYTECODE": "1", **QUIET}
    if "TMPDIR" in os.environ:
        env["TMPDIR"] = os.environ["TMPDIR"]
    os.execve("/usr/bin/sandbox-exec", [
        "sandbox-exec", "-D", f"ENV_FILE={ROOT / '.env'}", "-f", str(HERE / "local_only.sb"),
        sys.executable, *sys.argv], env)


def _start_file(folder: Path, arguments: Any, now: Mapping[str, str]) -> None:
    folder.mkdir(parents=True)
    (folder / "start.json").write_text(json.dumps({
        "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "commit": _git("rev-parse", "HEAD"),
        "uncommitted": _git("status", "--porcelain", "--", "alk_env", "src").splitlines(),
        "kit": f"{KIT} {KIT_VERSION}", "parallel": arguments.parallel,
        "counted": arguments.check, "if_interrupted": INTERRUPTED, "sha256": now}, indent=1) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--agent", choices=[n for n in EXPECTED if n != "replays"])
    what.add_argument("--agent-command", help="start this for every task; JSON lines on stdin, stdout")
    what.add_argument("--agent-function", help="file.py:function, for an agent you trust")
    what.add_argument("--all", action="store_true", help="all sample agents, 3 rounds, a trial")
    what.add_argument("--check", action="store_true", help="the same from frozen code: a counted run")
    what.add_argument("--freeze", action="store_true", help="write frozen.sha256")
    parser.add_argument("--pass-env", nargs="*", default=[], metavar="NAME",
                        help="environment variables your agent may see, such as a model key")
    parser.add_argument("--seed", type=int, help="for one agent; 0 is the practice world")
    parser.add_argument("--rounds", type=_positive, help="for one agent; 1 if left out")
    parser.add_argument("--parallel", type=_positive, default=3, help="rounds at the same time")
    arguments = parser.parse_args(argv)

    now = fingerprints()
    if arguments.freeze:
        FROZEN.write_text("".join(f"{v}  {k}\n" for k, v in now.items()), encoding="utf-8")
        return 0
    everybody = arguments.all or arguments.check
    if everybody and (arguments.seed is not None or arguments.rounds is not None):
        parser.error("--seed and --rounds are for one agent; all agents play 3 rounds on new seeds")
    try:
        if why := missing():
            raise Refused(why)
        if arguments.check:
            problems = freeze_problems(now, FROZEN.read_text() if FROZEN.exists() else None)
            problems += [f"not committed: {line}" for line in
                         _git("status", "--porcelain", "--", "alk_env", "src").splitlines()]
            if problems:
                raise Refused("; ".join(problems))
        if everybody or arguments.agent:
            _in_sandbox()  # does not return the first time
        function = _load_function(arguments.agent_function) if arguments.agent_function else None
        kit = Kit()
    except Refused as reason:
        print(f"Not started: {reason}", file=sys.stderr)
        return 2

    add_secrets(*(os.environ.get(name) for name in arguments.pass_env))
    folder = ROOT / "runs" / "alk_env" / ("counted" if arguments.check else "dev") / \
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    _start_file(folder, arguments, now)
    started = time.monotonic()

    def say(line: str) -> None:
        print(line, flush=True)

    if everybody:
        summary = play_all(kit, folder, arguments.parallel, say)
        good = summary["rule_met"]
    else:
        if arguments.agent:
            name, make = arguments.agent, lambda: sample(arguments.agent)
        elif arguments.agent_command:
            command = shlex.split(arguments.agent_command)
            name, make = "outside", lambda: ProcessAgent(command, arguments.pass_env)
        else:
            name, make = "outside", lambda: function_agent(function)
        rounds = [play_round(kit, name, make, folder, n, arguments.seed, say)
                  for n in range(1, (arguments.rounds or 1) + 1)]
        good = passed(rounds, arguments.rounds or 1)
        summary = {"passed": good, "voids": {name: count_voids(rounds)}, "rounds": rounds}
    summary["seconds"] = round(time.monotonic() - started, 1)
    (folder / "summary.json").write_text(
        json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    if everybody:
        for name, rows in summary["table"].items():
            say(f"{name:20}" + "   ".join(
                "/".join(row[level] for level in LEVELS) for row in rows)
                + f"   voids: {summary['voids'][name]}")
        for problem in summary["problems"]:
            say(f"PROBLEM: {problem}")
        say(f"Rule met: {'yes' if good else 'no'}{'' if arguments.check else ' (a trial, not counted)'}")
    else:
        say(f"Passed: {'yes' if good else 'no'}")
    say(f"{summary['seconds']} s, records in {folder.relative_to(ROOT)}")
    return 0 if good else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print(f"Interrupted. {INTERRUPTED}", file=sys.stderr)
        sys.exit(130)
