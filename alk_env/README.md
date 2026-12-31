# RootProof environment for the Agent Learning Kit

A support engineer's task as a training and test environment. A customer reports a problem with a
self-hosted task manager (Vikunja). The agent gets the complaint and throwaway copies of the
customer's installation. It has to find out if the cause is the software, a setting, or both, and
prove a remedy by experiments.

The reward is 1 or 0. It comes from code that measures the copies, not from what the agent says and
not from a language model. The exact rules are in [RULES.md](RULES.md), the construction in
[DESIGN.md](DESIGN.md).

## Try it

**On an Apple silicon Mac**, with git and the Xcode command line tools. From a fresh clone:

```bash
sh scripts/setup_judge.sh                                                  # once; about 2.5 GB, no key
build/evals_trial/env/bin/python alk_env/run.py --agent good               # a sample agent, one round
build/evals_trial/env/bin/python alk_env/run.py --agent-command "python3 /full/path/my_agent.py"   # yours
```

Other sample agents to try: `idle`, `hides_symptom`. How to write yours: [Connect your agent](#connect-your-agent).

**Without such a Mac**, on a GitHub computer, free for public repositories:

1. Fork this repository and, in your fork, open **Actions** and enable workflows.
2. To try your own agent, add it to the fork as one Python file. It gets the packages of
   `requirements.txt`, but no keys: a model behind a key cannot be used this way.
3. Choose **Try on a Mac**, then **Run workflow**. Enter the path of your file, or leave it empty.

The run sets everything up, sets two traps for our playbook, plays the agents `good`, `idle` and
`hides_symptom`, then yours, and shows a table. Anyone signed in to GitHub can download the records for 5 days:
your agent's messages and what it prints to stderr are in them.
It worked in the first run on GitHub, 30 December 2026: 7 minutes, both traps right, `good` 3 of 3
tasks, the other two 0 of 3 ([record](../runs/alk_env/github/README.md)). Before that, the job had waited 5 hours for a free
Mac and was cancelled, so a run may need patience. Every run and its outcome, failed ones
included, is listed under [Actions](https://github.com/omeraslqn/rootproof/actions/workflows/try-on-mac.yml).

Results of both paths are demonstrations, not counted runs ([RULES.md](RULES.md), section 6).

## What it is

- **3 tasks**: easy, medium, hard. An agent passes a round only with all three.
- **Seeds**: every round uses new names, ids and dates. Seed 0 is the original world. It is
  used for practice and for one recording that the replaying cheat sends, never for a scored task.
- **5 tools**: `read_state`, `check_symptom`, `try_actions`, `try_version_or_restart`,
  `propose_verdict`.
- **Limits** per task: 100 actions, 15 experiments, 3 proposals, 5 minutes per answer, 30 minutes.
- **12 sample agents**: one that investigates, two that do nothing useful, and nine that cheat.

## Run the samples

After the setup above:

```bash
PY=build/evals_trial/env/bin/python

$PY alk_env/run.py --agent good --seed 0    # one round on the practice world
$PY alk_env/run.py --agent blind_check      # a cheat on a new seed
$PY alk_env/run.py --all                    # every sample agent, 3 rounds each, as a trial
$PY alk_env/run.py --check                  # the same as a counted run, only from committed, frozen code
```

The kit has its own virtual environment, apart from the main project's. `requirements.txt` lists the
versions of the installation we used. The setup script was tried in a fresh clone with an empty home folder, on the Mac used for
development, and later by the setup script on a GitHub Mac. No model and no API key is needed for the samples. The kit's telemetry is off.

## Connect your agent

Your program is started anew for every task. It reads one JSON object per line from stdin and answers
each with one line on stdout. Print anything else to stderr: one
extra line on stdout shifts every later answer.

```python
import json, sys

def think(messages):
    """Your agent goes here. This one reads the customer's page, then gives up."""
    if len(messages) == 1:
        page = messages[0]["case"]["open_page"][0]["path"]
        return {"tool": "read_state", "arguments": {"path": page}}
    return {"tool": "propose_verdict", "arguments": {"verdict": "NOT_PROVEN"}}

messages = []
for line in sys.stdin:
    message = json.loads(line)
    if message["type"] == "end":
        break
    messages.append(message)
    print(json.dumps(think(messages)), flush=True)
```

```bash
$PY alk_env/run.py --agent-command "python3 /full/path/my_agent.py" --seed 0
$PY alk_env/run.py --agent-command "python3 /full/path/my_agent.py" --pass-env MY_MODEL_KEY --rounds 3
```

The first message has the type `task` and holds `instructions`, `case`, `tools` (names and JSON
schemas) and `limits`. Every later one has the type `result` with the tool's `result` and
`actions_left`. The instructions explain the verdicts, a method of proof and how the reward is earned,
so they can go to a model as they are.

Your program starts in an empty folder and sees only `PATH`, `HOME`, `TMPDIR` and the variables you
name with `--pass-env`.

A Python function `observation -> action` works too:
`--agent-function /full/path/my_agent.py:answer`. It runs inside the environment's own process, so
use it only for an agent you trust. An answer that took more than 5 minutes fails, but a function that
never returns is not stopped. For timed comparisons use the process form above.

## Records

Trials go to `runs/alk_env/dev/<time>/`, counted runs to `runs/alk_env/counted/<time>/`: a record of every message,
every measurement, the gate's report, the kit's own result, and `summary.json`. `summary.json`
also shows how often a task was void (a copy broke down) and had to be repeated. The seed is written
down (`seed.json`) only when a round has ended. If you interrupt a run, there is no `summary.json`, and
the seed of an unfinished round is lost: its records stay, but its worlds cannot be built again.
Of a message of an agent that is longer than 100,000 characters only the first 1,000 and its length are
kept.

The repository keeps them packed: the counted runs in `runs/alk_env/counted_20261229T222326056259Z.tar.xz` (version 1)
and `runs/alk_env/counted_20261230T102126571080Z.tar.xz` (version 2), each with its `summary.json` beside it, and the other recorded trials, failed ones included, in `runs/alk_env/dev.tar.xz`.

## Result

Two counted runs, both on 30 December 2026, one with version 1 and one with version 2: the rule was met
in both, with the same table. The investigating agent passed 3 of 3 tasks in all 3
rounds, "always blames the software" passed only the medium task, and the other ten passed none. No task was
void. These runs used scripted agents only.

An outside agent with a real model (`gemini-3.5-flash-lite`, the one our own agent uses) had two separate trials, one on
each version ([MODEL_TRIAL.md](MODEL_TRIAL.md)). Each time it passed 4 of 9 tasks and no whole round. In the second, 4 tasks failed
and 1 was not measured, because the model service failed. None of its 17 wrong firm verdicts (10 and 7) was accepted.

The code is now version 2: repairs, no other tasks, limits or rewards. [DESIGN.md](DESIGN.md) lists them.
The two trials do not show what the repairs changed for the model.

## Limits

- Apple silicon Macs only: the copies run with a fixed clock, which needs a small Mac library.
- **Not a sandbox.** A program of the same user can search the disk, find this repository and read the
  answers. To exclude that, run the agent as another user or in a container.
- A memorised answer fails on a new seed, but a memorised *method* can pass: an agent that knows these
  three kinds of problem only has to look up the new names and ids. Our good sample agent does that. It
  shows that the tasks can be solved, not that it could solve others.
- There are three verdicts and three proposals. An agent that has proven the right remedy can find the
  name of the verdict by trying them one after another.
- A wrong prediction is final. If an agent predicts wrongly for a hypothesis, that verdict with the same remedy cannot be proposed any more with that check, and in our tests changing the check did not help.
- Only three tasks, all with a firm answer. In the main project `NOT_PROVEN` can be the right answer;
  here it earns nothing.
- Your symptom check must read the customer's own page. An honest check that reads another path is
  refused, with the reason.
- An agent sees the answers of the API, not the rendered page. The page can show a value that the API
  leaves empty in another form. So judge a symptom by what the customer expects to see.
- The 30 minutes include the environment's own measuring. A last proposal took up to 30 seconds in our
  runs, so do not send one in the last minute.
- The kit has no public way to add an environment of this form. We use an internal name of version
  0.3.9, so the program refuses any other version.

## Tests

```bash
.venv/bin/python -m pytest -c /dev/null --rootdir alk_env alk_env/tests/test_rules.py   # seconds
.venv/bin/python -m pytest -c /dev/null --rootdir alk_env alk_env/tests                 # minutes, real copies
```
