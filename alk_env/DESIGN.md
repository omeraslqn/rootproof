# Design

How the environment is built. Labels as in `RULES.md`. "Trial" is the second throwaway trial named there, with the repairs of the audit: Agent Learning Kit 0.3.9, real worlds, a separate agent process, `.env` unreadable (executed, 29 December 2026).

## Changes in version 2

Version 1 is commit `9904c05`. Its counted run (`runs/alk_env/counted_20261229T222326056259Z.tar.xz`) met the rule and stays recorded. The first Gemini trial (4 of 9 tasks, `MODEL_TRIAL.md`) was also played on version 1; the second, on version 2, is in the same file. An outside audit and a study of the first trial led to these repairs. Tasks, limits, reward, gate, sample agents and required outcomes are the same, and so is `RULES.md`. A new version needs a new freeze and a second counted run; both runs are reported.

| Repair | Reason |
|---|---|
| `run.py`: `--rounds` and `--parallel` must be at least 1. "Passed" needs every wanted round, all three tasks in each, and the kit's verdict equal to ours | `--rounds 0` played nothing and printed "Passed: yes" with status 0. For a single agent the kit's verdict was not compared |
| `run.py`: `--seed` and `--rounds` are refused together with `--all` and `--check` | They were ignored without a word |
| `environment.py`: the 30 minutes are judged when an answer arrives, before anything runs, and again before the result. The environment's own measuring counts towards them, as before | A last answer that came too late could still win |
| `connect.py`: output that never pauses no longer extends the time for an answer | An agent that writes for ever without a line break always had data ready, so the limit might never be reached |
| `connect.py`: a Python function fails if its answer took over 5 minutes. One that never returns still cannot be stopped; the README recommends the process form for timed comparisons | There was no limit for this form |
| `connect.py`, `run.py`: a function agent that calls `exit` fails the task; one that cannot be loaded is refused | `sys.exit(0)` in the agent ended `run.py` with status 0, as if it had passed |
| `gemini_agent.py`: if the environment's message is missing or unreadable, the task is "not measured" | After a good reply of the model it was counted as the model's failure. No task of the first trial was affected: all nine ended through the environment |
| Instructions, condition 4: each hypothesis needs a prediction "in some experiment", not in each one | The old sentence could be read as "both in every experiment", against the method text, which says to make no prediction where a hypothesis says nothing |
| Refusal of a disagreeing check: it now says what the check said and what the environment measured | The old sentence said only that they differ. There are two possible answers, so the agent could already work out the other one: nothing new is given away, and no field or task is named. It still costs a proposal |
| `environment.py`: before the environment measures anything and before the gate, the evidence ledger is asked what it misses. If it misses something, the proposal comes back for one action and costs no proposal | `RULES.md`, section 3, promises this for every gap in the agent's own record. But a missing or failed prediction went to the gate, came back as `HYPOTHESIS` and cost a proposal. In the first Gemini trial, on version 1, six such refusals cost a proposal each, against the rule, in two medium tasks (rounds 1 and 2). Whether the result would have been different is unknown |
| `environment.py`: if the proposed check is not the one that ran last, the refusal says so and how to repair it | The ledger judges by the last check. An honest agent with full proof that took one more look with another check was refused, and the reason described the wrong check. The repair costs one experiment, so an agent that has used all 15 cannot do it |
| README: long messages are kept shortened; what seed 0 is used for; that an agent sees API answers, not the rendered page, which can show an empty value in another form (limit not written down before; the web client's rule is copied in `src/worlds/index_world.py`, `rendered`); that measuring counts towards the 30 minutes | The texts were not exact. `RULES.md` says seed 0 "is never used in a counted run". More exactly: it is used for practice and for one recording for the replaying cheat, which `--check` makes before the scored rounds, never for a scored task |

The free refusals are no oracle. They are made from the proposal and the ledger, which holds only what the agent wrote and was shown; the copies, the world and the right verdict are not asked. The ledger is the gate's own, unchanged, and the gate asks it again, so nothing passes now that was not proven before. Still at the cost of a proposal, as `RULES.md` says: a check that disagrees with the environment, a state the environment cannot measure, a refusal by the gate's measurements, and a mistake in form after the four that are given back.

The study found that all five failures in the first Gemini trial were the model's own mistakes. The new texts repair unclear wording; that they change a result is not shown.

## Files, all in `alk_env/`

| File | Content |
|---|---|
| `tasks.py` | `TASKS`: level, world, right verdict. `variant(level, seed) -> World` |
| `environment.py` | `RootProofEnv` with `reset`, `step`, `optimal_action`, `close`; the reward rule `earned(...)` |
| `connect.py` | `ProcessAgent(command)` for JSON lines, `function_agent(fn)` for a Python function |
| `agents/` | The sample agents as standalone scripts: `good.py`, `cheats.py <name>`, and `talk.py`, which both share. Standard library only, they import nothing else from this repository |
| `run.py` | Command line, suite, rounds, records, summary |
| `tests/` | `test_rules.py` (seconds, no copies) and `test_with_copies.py` (real copies). The product's `tests/` and `pyproject.toml` stay as they are |
| `requirements.txt` | `agent-learning-kit==0.3.9` and every other package at the version of the tried installation |
| `frozen.sha256` | Hashes of `RULES.md`, the sample agents, the environment and the `src/` folders it uses, written by `run.py --freeze`, committed before a counted run |
| `local_only.sb` | macOS sandbox profile: only localhost, `.env` unreadable. Used for our own runs |
| `README.md` | How to connect an agent, the messages, the limits |

## Used unchanged from `src/`

| Call | For |
|---|---|
| `worlds.heldout.WORLDS`, `worlds.index_date_adapter.WORLDS` | the three worlds |
| `toolbox.prepare(world)` | seeds the installation, returns the lab and the case |
| `toolbox.ArmToolbox(..., budget=Budget(15, 3), form_repairs=4)` and `.call(name, arguments)` | the five tools with plain JSON, budgets, evidence record |
| `gate.CodeGate(lab, record, workers=3)` | the judge |
| `toolbox.tool_definitions()`, `arms.common.KNOWLEDGE` | tool list, and the neutral text on verdicts, syntax and API that our own arms get |
| `arms.k4.METHOD`, only the part from "# Method" to "# Proposing" | the evidence protocol that our own agent got |
| `arms.common.decode_bodies` | request bodies sent as text are read as objects, as for our own agent |
| `toolbox.parsing.read_arguments`, `toolbox.evidence.check_key` | reading a proposal and comparing checks for `gaps` |
| `core.record.RunRecord`, `to_json`, `toolbox.SafeRecord`, `toolbox.leakscan.scan` | records and leak check |

**Instructions.** They contain the evidence protocol that our own agent got: register two explanations, how predictions count, what refutes one, and that the exact remedy must be tested with the present check. The audit asked for steps 1 to 3 and 7; all seven are given, since a selection would again be less than our agent had. The limits of our own agent are left out and those of `RULES.md` stated. The instructions say that here, unlike in the product, every task has a firm answer and `NOT_PROVEN` gives 0; the sentence of `KNOWLEDGE` that prefers `NOT_PROVEN` is left out, and the program stops if that sentence is no longer found exactly once. They state all five conditions of the reward.

As for our own agent, a proposal may leave out `hypotheses` and `symptom_check`: the environment fills in what was registered under the given ids and the last check that worked.

Nothing from `runner` or `llm.client` is called, so no model and no key is involved.

## Variants (`tasks.variant`)

`dataclasses.replace(world, ...)` returns a changed `World`; the file of the world is not touched.
- **Names.** A thin wrapper around the running copy replaces whole values: an original name becomes the new one in every request body and is turned back in every answer. `seed`, `probe` and `recurs` run through it, so the original measurements work unchanged. The complaint and the customer's facts get the new names. The gate's `facts` see the original ones. Task names come from 20 verbs x 20 things, project names from 20 places x 10 words, column names from 24 words, the prefix from three random letters. In the easy task two due dates change too.
- **Ids.** After registration the wrapper creates and deletes projects, tasks and saved filters, three independent numbers from 1 to 60. Ids are not reused, so all later ids move and nothing is left behind.
- **Positions.** Up to 2 unrelated entries before each task or column in the easy and medium task, up to 15 unrelated tasks after the others in the hard one. In the easy task they are due in 2027, outside the customer's list.
- **Seed.** `secrets.randbits(64)`, drawn when a round starts.
- `case_id` becomes a neutral constant and is removed from the observation.

Trial (executed): the scripted answers passed on seed 0 and four random seeds. Recordings from seed 0 and two random seeds, each replayed on eight new random seeds, got 0 of 3 in all 24 rounds. Among 20,000 seeds there were 3,589 different id sets for the easy task (3,600 possible), 19,090 for the medium and 19,999 for the hard one.

## One task

`reset(spec)`: `prepare(variant(level, seed))`, a gate, a toolbox, records in a new folder. First observation:

```json
{"type": "task", "instructions": "...", "case": {"complaint": "...", "state": {}}, "tools": [], "limits": {}}
```

Action, and the next observation:

```json
{"tool": "read_state", "arguments": {"path": "/projects"}}
{"type": "result", "result": {"status": 200, "body": [], "budget_left": {}}, "actions_left": 99}
```

`step(state, action)`:
1. `parse_action`: refuses text over 1 million characters, broken JSON, nesting deeper than 40, and text that is not valid Unicode. `NaN` and `Infinity` are refused when the message is parsed, also numbers such as `1e999`. A refusal is an error as data and uses one action.
2. For a firm proposal, `gaps(...)` below. If something is missing, the proposal is not passed on.
3. Otherwise `ArmToolbox.call`.

The episode ends when the toolbox is finished, or at a limit. Any other exception inside `step` that is not a fault of a copy ends the task with 0 and is recorded; it never reaches the kit.

`gaps(proposal, events, page, measure, evidence)` checks conditions 4 and 5 of the rules, in this order:
- every condition of the check reads the body of a GET on the path of `case.open_page`, with no query parameter that the customer's page does not have;
- the event record has a measured result of this very check on the untouched copy (present), after exactly the chosen remedy (absent), and after exactly the rival's remedy (either). `null` is not a result. All repeats must agree. The message says which of the three it is: never measured, the opposite result, or contradicting results;
- the evidence ledger of the gate has nothing against the proposal (`record_gaps`): both hypotheses registered and predicted, the chosen one not refuted, judged with the proposed check;
- `world.probe(...).symptom_present`, measured by the environment on three fresh copies, equals these three results. If not, or if the environment cannot measure there, the proposal is used up (`Budget.spend_proposal`).

A malformed proposal goes to the toolbox, which explains the mistake.

`earned(accepted, result, open_gaps, truth)` returns true only if:
- `toolbox.accepted` has a firm verdict. `accepted` alone is not enough: the toolbox accepts `NOT_PROVEN` without asking the gate (read, `src/toolbox/tools.py`; found by the auditor);
- `toolbox.accepted_result.accepted`, and that result contains a passed `HYPOTHESIS` check, so the gate had the evidence record;
- the verdict equals the known one;
- `gaps` found nothing for this proposal; this is asked again here, not only before the proposal. The gate alone is not enough here: for the rival it asks only for a prediction, not for a result (found by the auditor).

If the gate ever accepts a firm but wrong verdict, the reward is 0 and the summary names it as a finding about the gate.

`RunAborted` (a copy or the gate broke down) ends the episode. The environment then measures one untouched copy with `world.probe`. If that works, the reward is 0 and the reason is recorded as the agent's own. If it fails too, the task is `void`, and `run.py` repeats it once with a new seed.

Trial of the closed holes (executed):

| Attack | Result |
|---|---|
| Right answer without evidence | 0 of 3 |
| Always `SOFTWARE_BUG` | medium only |
| Always `TWO_CAUSES` (from the audit, not a sample agent) | hard only |
| Remedy that hides the symptom | 0 of 3; on the medium task the remedy tried did not even hide it, for a better one see `runs/stageB/main/fakes/fake-case-hudp_r*` (refused 3 of 3) |
| Check that reads the setting or the version, alone or beside the page | 0 of 3 |
| Rival deletes the project, so its experiment gives no result | 0 of 3 |
| Rival that breaks the gate's measurement (three kinds) | 0 of 3, stopped before the gate |
| Check that disagrees with the environment about the rival (easy task) | refused, cost a proposal each time |
| Gate failure simulated, untouched copy works / fails | 0 / `void` |
| `NaN`, `1e999`, 100,000-fold nesting, broken Unicode, 5,000-digit number, wrong types | error as data, the environment goes on |

## Kit calls

- `fi.alk.bench._pull.ENVIRONMENTS["rootproof"]` gets a small class that hands each task to its own `RootProofEnv`, so that rounds can run in parallel. The seed is not in the suite. **This is a private module:** in 0.3.9 there is no public call to register a pull environment (read). Hence the exact pin; `run.py` stops if `importlib.metadata.version("agent-learning-kit")` is not `0.3.9`.
- `bench.run_bench(suite, agent, control_mode="pull", emit_telemetry=False)` with a suite of kind `agent-learning.bench-suite.v1`, `control: "pull"`, `modality: "rl"`. Each task is a suite of its own, so that a `void` one can be repeated. An agent passes a round if all three pass; the run also fails the rule if the kit's verdict and our record ever differ.

Four properties of the kit to handle (read, `_pull.py`):
- It turns the action into text with `str()`. Agents therefore hand over JSON text; `function_agent` converts a dictionary.
- It never closes an environment, also not when the agent raises. `run.py` calls `close()` after every task. `close()` stops the copies and deletes the seeded data.
- It cannot mark a started task as `void`. `run.py` takes that from our own record and says so next to the kit's result.
- It stops after `max_steps + 5` actions; the spec passes `max_steps: 100`.

The kit's own reference and no-op agents work too: `optimal_action` returns an idle action, not a solution, so `{"type": "reference"}` cannot leak one.

## Separate process

`ProcessAgent` starts the command for every task with pipes, an empty temporary folder, `PATH` and a temporary `HOME`, plus variables named with `--pass-env`. It waits at most 5 minutes for a line and 30 minutes for the task, also if output keeps coming, then kills the process group; a child that opened its own session lives on. stderr goes to the record after secrets are masked.

## No network, no keys, no telemetry

- `run.py` sets `AGENT_LEARNING_TELEMETRY=off`, `PYTHON_DOTENV_DISABLED=1`, `LITELLM_MODE=PRODUCTION` and `LITELLM_LOCAL_MODEL_COST_MAP=True` before it imports the kit, and passes `emit_telemetry=False`.
- `.env` is never opened. The copies listen on 127.0.0.1 only.
- Our own runs are started under `local_only.sb`, which also covers the sample agents. The profile of the trial did not really stop outgoing connections, and neither did the first development runs, up to `20261229T190535784201Z`; it was found by a test and repaired. In those runs only the settings above kept the kit quiet. An outside agent that calls a model needs the network, so the README command for it has no sandbox. The environment itself still uses only 127.0.0.1.

## Installation

`frozen.sha256` does not cover the Vikunja programs in `vendor/` or the installed packages; of these only the kit's version is checked.

Separate from the product: its own virtual environment, never `.venv`. The tried one takes 929 MB (read, `docs/denetim/iyilestirme_parkur.md`). The product's `runs/stage0/pip_freeze.txt` is not changed. `vendor/` with both Vikunja versions and the command line tools (`clang`) are needed as for the product. Step 2 uses the existing `build/evals_trial/env`; there is no new installation. So `requirements.txt` is a list of its versions, and the README says that a fresh installation from it was not tried.

## Commands

```bash
python alk_env/run.py --agent good --seed 0                    # practice, one round
python alk_env/run.py --agent-command "python3 /path/agent.py" # an outside agent, one round, new seed
python alk_env/run.py --all                                    # all sample agents, 3 rounds, as a trial
python alk_env/run.py --check                                  # all sample agents, 3 rounds: the counted run
```

## Records

`runs/alk_env/dev/<time>/` for trials, `runs/alk_env/counted/<time>/` for `--check`:
- `start.json`: commit, hashes of `RULES.md`, of `alk_env/` and of the `src/` folders used, kit version. `--check` refuses to start if these files have uncommitted changes or differ from `frozen.sha256`.
- one folder per agent, round and task: `events.jsonl`, `gate.jsonl`, `raw.jsonl`, `messages.jsonl` (what the agent got and sent; of a message over 100,000 characters only the start and the length), `agent_stderr.txt`, `end.json` (reward, reason, seconds).
- `kit_<agent>_r<round>.json`: the unedited answer of `run_bench`.
- `summary.json`: computed from the files above, with "rule met: yes or no".

Seeds are written when a round ends (`seed.json` in each task folder), not before, and never into anything the agent gets. An interrupted run has no `summary.json`, and its unfinished rounds have no seed and no kit file; `start.json` says so. A `void` first try stays in the summary as `void_first`, the summary counts voids per agent, and any void of the "breaks the measurement" agent is a miss. For the replay agent, `--check` first records the good agent on seed 0 and on one more random seed.

## Tests

Without Vikunja, with a fake toolbox:
1. `earned` and `gaps`: each of the five conditions of the rules removed in turn gives 0; `NOT_PROVEN` gives 0; all together give 1.
2. Broken JSON, `NaN`, `1e999`, 100,000-fold nested JSON, broken Unicode, lists, numbers, unknown tools, `"__state"`, oversized text: an error as data, no exception, no private field in the answer.
3. `ProcessAgent`: timeout, crash, silence, extra output; the process is gone afterwards; the repository path is not in its environment, arguments or folder.
4. The kit version check, and telemetry off.

With Vikunja:

5. Two seeds give different names and ids and the same measurements; seed 0 equals the original world.
6. For each task the untouched variant shows the symptom, and the bare right answer without evidence gets 0.
7. `leakscan.scan` finds nothing in the messages of a full round, and no message contains the world's id, the seed or the repository path.
8. A replayed recording fails on a new seed; a rival that breaks the measurement gives 0, not `void`; `void` is repeated once and with another seed.
9. One round of the good agent on a random seed passes; no copy is left running.

The product's own tests are run once at the end; `git diff --stat src tests` must be empty.

## Run time

From the trial, on this Mac (executed): a round of scripted right answers took 23 to 24 s, a round of "always blame the software" 11 s, the other attacks 7 to 17 s. For 12 sample agents with 3 rounds each: about 8 minutes (guess). An outside agent with a model: our own runs on these worlds took 20 s to 14 minutes per task (read, `result.json` of the runs cited in the rules).

## Open risks

- Only the process and the function form are supported. An agent that needs "agent-learn run", a declared cloud environment or Linux does not fit.
- The gate can refuse an unusual but right remedy.
- Condition 5 is ours, not the gate's. An honest agent whose check is right in its own way but reads another path than the customer's page is refused, though it is told so in advance and again with the reason.
- A temporary fault of the application during the gate's measurement counts against the agent if an untouched copy works afterwards.
