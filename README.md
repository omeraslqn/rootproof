# RootProof

**Is this complaint a software bug or a wrong setting?** RootProof helps support engineers find out before the complaint reaches a maintainer. It tries fixes on throwaway copies of the application. **A code gate, not the model, decides** whether a diagnosis may reach the customer.

> "The Doing column is empty, but it says the limit is exceeded."

We prepared two installations of a task board, with synthetic data, that lead to this same complaint (shortened by us). In one, an update removes the problem on **3 of 3 copies**: a bug. In the other, it helps on **0 of 3**: two finished tasks still fill the column, out of sight. A wrong fix can look right. When a model turned the limit off in the first installation, the message was gone, but so was the limit. The gate refused that fix.

## Try it in two minutes

Download [RootProof.html](RootProof.html) ("Download raw file" on GitHub) and open it with a double click. It holds 54 recorded runs, unsuccessful ones included, and three recorded agents in our test environment. It needs no server, no keys and no internet. The same recordings are [online](https://omeraslqn.github.io/rootproof/).

1. **Compare the two installations** on the opening page. The playbook, a fixed list of experiments without a model, solved both; it was written with these two in view.
2. **Under "The tempting wrong fix", choose "Watch that recorded run"**, then "Show all steps now". You see the gate refuse the fix described above.
3. **Under "Where the agent helps", choose "Watch the recorded agent run".** The playbook has no proof, and the agent takes over.
4. **Open "Test your agent".** Three recorded agents get the same task: one solves it, one does nothing, one cheats. You see why only the first earns the reward.

**Live**, on an Apple silicon Mac and without keys: do steps 1 and 2 of [Setup](#setup), start the page with `PYTHONPATH=src .venv/bin/python -m ui`, and open "Set the trap yourself" on http://127.0.0.1:8765. You hide a bug or a wrong setting, and the playbook looks for it without being told your choice.

![The same complaint about two installations: a software bug on the left, a misconfiguration on the right](runs/ui/screens/round10_1920_opening.png)

## What we measured

Main test: eight prepared cases, three runs each. In 18 of the 24 runs the right answer names a cause; in the other 6 it is "not proven".

| Method, all with the same gate | Right, of 24 | Right where there is a cause to name, of 18 | Model requests |
|---|---|---|---|
| Playbook only | 9 | 3 | 0 |
| Playbook, then a model without experiments | 16 | 10 | 44 |
| **Playbook, then the agent (the product)** | **18** | **12** | 314 |

**No wrong diagnosis reached the user.** The agent helped, but only just enough for the target set in advance. It was not shown to be better than the same model without experiments, which costs much less. [Details](#results), [limits](#limits).

Recount it yourself from the archived results: in a clone of this repository, run `python3 scripts/recount.py`. It needs no packages.

## Test your own agent

Three of our cases (easy, medium, hard) and the same gate also run as an environment of Future AGI's open-source [Agent Learning Kit](https://github.com/future-agi/agent-learning-kit). Your agent gets a complaint and five tools on throwaway copies. It earns 1 only for the right diagnosis, with evidence measured before the answer and a fix that the gate accepts. The reward comes from code, not from the agent's word. A round is passed only with all three tasks.

Your agent is a program that reads one JSON object per line and answers each with one line. It needs an Apple silicon Mac; without one, you can use a [free GitHub Mac](alk_env/README.md#try-it). After the short setup in [alk_env/README.md](alk_env/README.md), which has a complete example:

```bash
build/evals_trial/env/bin/python alk_env/run.py --agent-command "python3 /full/path/my_agent.py" --rounds 3
```

We made two counted runs of three rounds each, with new names and ids every round. Version 2 repairs defects that reviews found in version 1 ([list](alk_env/DESIGN.md)). Both runs met the [rules](alk_env/RULES.md) and gave the same table:

| Sample agent (scripts, no model) | Tasks passed in each round |
|---|---|
| Investigates | 3 of 3 |
| Always blames the software, with real experiments | 1 of 3 |
| Ten others: two do nothing useful, eight cheat in other ways | 0 of 3 |

The rules and the result required of each agent were fixed before the code, but after throwaway trials of the design. We wrote the investigating agent knowing these kinds of problem: it shows that the tasks can be solved, not that it could solve others.

**With a real model:** `gemini-3.5-flash-lite`, the model of our own agent, had one [separate trial](alk_env/MODEL_TRIAL.md) of three rounds on each version. **None of its 17 wrong diagnoses was accepted.** Each time it passed 4 of 9 tasks and no full round. In the second trial one task was not measured, because the model service failed. In the first, version 1 charged the model for six refused proposals against the rules.

None of these counts is an accuracy figure for RootProof. Records: [version 1](runs/alk_env/counted_20261229T222326056259Z.summary.json), [version 2](runs/alk_env/counted_20261230T102126571080Z.summary.json), the messages in the `.tar.xz` next to each; all other trials, failed ones included, in `runs/alk_env/dev.tar.xz`.

## How it works

1. **Complaint.** The user picks a prepared case. The application is [Vikunja](https://github.com/go-vikunja/vikunja), an open-source task manager: 2.3.0 (faulty) and 2.4.0 (fixed), with SQLite, on 127.0.0.1.
2. **Playbook.** Fixed experiments without a model. If the gate accepts their diagnosis, the run ends here.
3. **Agent.** Otherwise a model (`gemini-3.5-flash-lite`, medium reasoning effort) investigates. It writes a check for the symptom, records rival explanations, predicts results and tries changes on copies, with at most 10 experiments and 2 proposals. Its five tools (`src/toolbox/`): `read_state`, `check_symptom`, `try_actions`, `try_version_or_restart`, `propose_verdict`.
4. **Gate.** See below.
5. **Person.** Code writes a reply to the customer, which a person approves, and a draft for the maintainers with versions, counts per copy, steps to repeat and what was not measured. For a misconfiguration the draft is a triage note, not a bug report. Nothing is sent.

**How it avoids hallucination: the gate** (`src/gate/`). Plain code repeats every proposal on fresh copies and accepts it only if, among other checks:
- the symptom is there before the remedy (3 of 3 copies) and gone after it, and the customer's goal works;
- the rule complained about is still enforced, there are no unintended changes to the monitored customer data, and the selected healthy examples still work;
- the rival remedy was tried, and the restart-only and new-version-only results fit the verdict;
- for two causes, neither correction is enough alone and both together are.

Then the verdict is `SOFTWARE_BUG`, `MISCONFIGURATION` or `TWO_CAUSES`. Otherwise it is `NOT_PROVEN` and no cause is named.

**Built with:** Python 3.12, `gemini-3.5-flash-lite`, Future AGI Cloud (`fi-instrumentation-otel` 1.5.2, OpenTelemetry), Agent Learning Kit 0.3.9, Vikunja, a local web page without a framework.

## Future AGI

- **Traces.** All 43 runs of the main test that called the model were traced to Future AGI Cloud on 26 December and read back through its API. The free plan keeps traces for 14 days, until about 9 January 2027; exported copies are in `runs/stageB/main_scores/`.
- **Scores.** Five measures, computed by our own code and stored as annotations on each of the 43 traces: verdict right, no wrong verdict sent, own check notices the fix, proposal well-formed, evidence complete. They report only; they never decide a verdict. Future AGI's own evaluators are not used; two small trials did not help here ([local](runs/evals_trial/REPORT.md), [cloud](runs/evals_cloud/REPORT.md)).
- **A defect found by reading traces, and repaired.** One data change had two names: `project[1].before[2]` in the agent's experiment, `project.position` in the gate's answer. Experiments now give both. We do not claim better verdicts from this.

| Steps of one agent run | Our five scores for it |
|---|---|
| ![Model calls and tool calls of one run as steps in Future AGI](docs/images/futureagi_steps.png) | ![Five scores, all yes](docs/images/futureagi_scores.png) |

| Before: name in the experiment | Before: name in the gate's answer | After: the experiment gives both |
|---|---|---|
| ![project 1 before 2](docs/images/futureagi_before_experiment.png) | ![project.position](docs/images/futureagi_before_gate.png) | ![stored_as project.position](docs/images/futureagi_after.png) |

*Captured on 27 December 2026. Costs, where the platform shows them, are its own estimate; the project ran on free plans.*

## Results

In file names and notes, the main test is "stage B", the first trial "stage 4", a case a "world" and a method an "arm".

### Main test: eight held-out cases (26 December 2026)

Rules, thresholds, cases and answers were frozen before the run (tag `dondurma-2`). "Held-out" means that the cases were not used to tune the playbook or the agent. The gate did change once because of them: checking one case showed a general gap, which was closed before the freeze. All methods start with the same playbook run, which handed 21 of its 24 runs to the model stage. The counts are in the [table above](#what-we-measured).

| Claim, threshold fixed in advance (of the 18 runs) | Needed | Measured | |
|---|---|---|---|
| The agent adds value to the playbook | 8 more right runs, and 2 or more ahead in 3 cases, at least one of them not a software bug | 9 runs, exactly 3 cases | **met, just barely** |
| The agent beats the model without experiments | 4 more right runs, and 2 or more ahead in 2 cases | 2 runs, 1 case | **missed** |

- **The gate.** It accepted 0 of 30 planted fake remedies. It stopped wrong diagnoses in 12 runs of the model without experiments (11 by measuring, 1 for its form) and in 1 run of the agent.
- **"Not proven".** Each method got these 6 runs right. For the playbook this is no success: it always says so when it does not know the kind of problem.
- **Cost.** The agent used 6,673,677 tokens, the model without experiments 470,521. Requests and tokens include one run that broke off and was repeated; the result did not change.

Raw records: `runs/stageB/main/`. Independent recount: `runs/audit_stageB/count.txt`. Protocol and report (in Turkish): `docs/ASAMA_B_PROTOKOL.md`, `docs/SONUC_ASAMA_B.md`.

### First trial: five other cases (23 December 2026)

Here the agent worked without the playbook. **It missed its target: 6 of 15 right, 12 needed.** This result is not combined with the main test.

| Three runs per case | K1: playbook | K2: one model call, **no gate** | K3: one model call, gate | K4: agent, gate |
|---|---|---|---|---|
| Right verdicts, of 15 | 15 | 7 | 2 | 6 |
| Wrong diagnoses that reached the customer | 0 | **3** | 0 | 0 |
| HTTP requests, failed ones included | 0 | 29 | 26 | 227 |
| Tokens | 0 | 218,899 | 224,128 | 4,829,760 |

- Without the gate, 3 wrong diagnoses would have reached the customer, all in one case. With it, none did in 45 runs.
- The gate has a price: it also rejected proposals with the right verdict, in 7 runs of K3 and in 5 of the runs that K4 lost.
- K4 does not beat K2 on right verdicts, and its lead of 4 over K3 is **not the value of investigating**: on first proposals they tie, 2 to 2. The four came from a second proposal after a refusal by the gate.
- K1's 15 of 15 does not show that it generalises. It was written from these five cases.
- The gate rejected two planted fake remedies in 6 of 6 tries.

Raw records: `runs/stage4/main/`. Independent recount: `runs/audit_stage4/recount.txt`. The 45 model runs were traced to a **local** Future AGI install (`runs/audit_stage4/traces_all.txt`). Report (in Turkish): `docs/KARAR_24_ARALIK.md`. Code and prompts were frozen at commit `df6657c`; commit hashes here and in the notes are those before the history was prepared for publication, and `docs/COMMITS.md` in the published repository gives the new ones.

## Setup

**Requirements.** Live runs and tests need an **Apple silicon Mac**. Linux and Intel Macs are not supported: the runner uses the macOS arm64 builds of Vikunja and a macOS-only test clock. You need `git`, [`uv`](https://docs.astral.sh/uv/) and the Xcode command line tools (`xcode-select --install`). Docker is needed only for a local Future AGI install.

**Size.** The clone takes about 1.6 GB on disk, almost all of it raw evidence in `runs/`; the download is about 70 MB. Vikunja adds a 90 MB download and about 280 MB on disk.

Steps 1 and 2 were repeated in a fresh clone with an empty home folder on the Mac used for development. The setup script, two traps and three sample agents also ran on a GitHub Mac ([record](runs/alk_env/github/README.md)).

1. **Python packages**, in the versions that were used:

   ```bash
   uv venv --python 3.12
   uv pip install -r runs/stage0/pip_freeze.txt
   ```

2. **Vikunja**, both versions. The script downloads the official releases, checks the SHA-256 and unpacks them into `vendor/`, which is not in git:

   ```bash
   sh scripts/get_vikunja.sh
   ```

   | Release file | SHA-256 |
   |---|---|
   | [vikunja-v2.3.0-darwin-10.15-arm64-full.zip](https://github.com/go-vikunja/vikunja/releases/download/v2.3.0/vikunja-v2.3.0-darwin-10.15-arm64-full.zip) | `2ef8ae1ba4b29b419a49f37491c2cfc54d774966ceac3f22240fd92289af3f9f` |
   | [vikunja-v2.4.0-darwin-10.15-arm64-full.zip](https://github.com/go-vikunja/vikunja/releases/download/v2.4.0/vikunja-v2.4.0-darwin-10.15-arm64-full.zip) | `0531cc283dfb4e1424c56d9ab2fab67efb61193b16c6c13bcba8a22d55e430ed` |

3. **Keys.** Copy `.env.example` to `.env` and fill it in. Never commit `.env`. Use a Gemini project without billing.

4. **Future AGI** (needed for runs with a model unless you pass `--no-trace-server`). For Future AGI Cloud, as in the main test, leave `FI_BASE_URL` and `FI_TRACES_URL` empty and use cloud keys. For a local install, as in the first trial: it used [future-agi](https://github.com/future-agi/future-agi) v1.68.1, commit `9b929de6662a18e31ef9a0fb05af34a67864f4fa`, installed with `./bin/install --no-telemetry`. Its compose file opens ports 3000, 8000 and 8090 on all interfaces; bind them to 127.0.0.1 with a compose override before the first start. Create an account and keys at http://localhost:3000, then set:

   ```
   FI_BASE_URL=http://localhost:8000
   FI_TRACES_URL=http://localhost:4318
   ```

## Run

From the repository root:

```bash
# Playbook only: no model, no keys, about a minute. The verdicts are listed at the end
PYTHONPATH=src .venv/bin/python -m runner run --arms k1 --repeats 1 --out runs/my_k1

# The four methods of the first trial (router off, as in that trial), then the fake remedies and the score
PYTHONPATH=src .venv/bin/python -m runner run --router off --out runs/my_batch
PYTHONPATH=src .venv/bin/python -m scorer fakes runs/my_batch
PYTHONPATH=src .venv/bin/python -m scorer score runs/my_batch

# The methods and cases of the main test (T = k1, U = k4, C = k3b)
PYTHONPATH=src .venv/bin/python -m runner run --worlds heldout --arms k1 k3b k4 --out runs/my_heldout

# Requests counted today, and the tests
PYTHONPATH=src .venv/bin/python -m runner quota --status
.venv/bin/python -m pytest
```

The same `run` command continues a batch stopped by the quota and skips finished runs. Runs that ended in a crash or a model service failure are repeated, once, only with `--retry-failed`. A comparison of methods (`arms` in the code) does not show verdicts in the console, so that nobody can steer it; they are in each run's `result.json`.

On the page, the recordings need no keys and no Vikunja. "Playbook only" and the trap need Vikunja, but no keys and no model. "Playbook, then the agent" also needs a Gemini key and Future AGI keys. If the port is taken, start the page with `--port 8791`.

**The trap.** The page address of the installation differs between the two causes, so it can give a hint; the verdict still comes from the experiments and the gate. The playbook was written knowing these two kinds of cause. The trap does not show that it finds new kinds, and its runs are not part of the results above. The same from the terminal:

```bash
PYTHONPATH=src .venv/bin/python -m trap
```

It asks for the hidden cause (`bug` or `setting`), a limit and the task names. Without questions, both causes one after the other, about 15 seconds each on our Mac:

```bash
for c in bug setting; do
  printf '{"cause":"%s","limit":2,"tasks":["Apples","Pears","Cherries","Plums","Grapes"]}\n' "$c" |
    PYTHONPATH=src .venv/bin/python -m trap
done
```

Expected: `Verdict of the gate: SOFTWARE_BUG` for the first, `MISCONFIGURATION` for the second, each with `Result: right`.

**A copy of the page without a server**, with recordings only and nothing to start:

```bash
PYTHONPATH=src .venv/bin/python -m ui.export                             # writes build/site/
.venv/bin/python -m http.server 8792 --bind 127.0.0.1 -d build/site      # look at it: http://127.0.0.1:8792
```

It stops with an error and writes nothing if it finds home paths, your user name or your computer's name, e-mail addresses, account IDs, known key formats or values from `.env` in the output. An unknown key format can still pass, so look through the output before you publish it. The command publishes nothing.

The runner stops before 480 model requests a day; check this against your own free quota. The counter is `state/quota/`, on your computer only, and starts at 0.

**Tests.** The full suite needs the Vikunja binaries; without them, several hundred tests fail with `FileNotFoundError`. It takes about 15 minutes in parallel parts (`runs/stageB/tests/full_run.sh`) and about 25 minutes as one `pytest` command. Last full run, 31 December 2026: 1,434 tests passed (`runs/stageB/tests/full_summary_20261231T110510Z.txt`). The environment for other agents has its own tests, see [alk_env/README.md](alk_env/README.md#tests).

## Limits

**The product**
- **No free text.** Each case has a measurement written by hand, and the gate does not check that it fits the complaint. A new kind of complaint needs a new one.
- **One application, two versions.** Live runs need an Apple silicon Mac. Everything was measured through the API, nothing in a browser.
- **The gate can be wrong both ways.** Gaps were found and closed before and after the main test; there may be others. In the main test it also refused the right verdict and remedy in 4 agent runs, because of the agent's own record of explanations, and in 5 runs of the other model. It also refuses a pair of steps in which the second only undoes harm done by the first.
- **Data the gate does not compare:** subscriptions, shares, avatars, reactions, teams, attachment contents and the order of cards. It refuses installations whose lists run past the first page, and after an update it cannot tell an unwanted new entry from what the update itself adds.
- **It does not prove the root cause.** Two right verdicts of the agent came with a wrong or missing explanation. Had the test counted the cause, the first claim would have failed too. `TWO_CAUSES` shows only that both fixes were needed among those tried; the main test did not cover it.
- **The agent's own words.** Some of its draft replies claim work that nobody did. They are recorded, not sent. In 8 of the 54 recordings its own check contradicts the gate; the page marks this. If a setting holds the exact text `<absent>`, the reply can wrongly say that something was created or removed.
- **The environment is not a sandbox.** A program of the same user could read the answers on the disk.

**The test**
- **Small.** The eight cases rest on seven root causes, and repeats are not independent, in both trials. No statistical or general claim is made. Outside the playbook, always answering "upgrade" would score 6 of 18 (calculated, not run).
- **Conditions that favoured the agent.** Its tools were improved after pilots on older cases, and its proposals are filled in from its own records. The model without experiments lost four runs with the right verdict only because one field was missing; with it, it might have passed the agent (an estimate, not run).
- **Prepared cases.** We shortened the complaints; the original reports [#2672](https://github.com/go-vikunja/vikunja/issues/2672) and [#3181](https://github.com/go-vikunja/vikunja/issues/3181) hold details that tell the cases apart. The bugs of the first trial are real (also [#2725](https://github.com/go-vikunja/vikunja/issues/2725)); its wrong settings and the combination of two causes are invented.
- **Public bugs.** The model, and the AI agent that wrote the playbook, may know them from training. In the first trial, K2 answered `SOFTWARE_BUG` in 6 of 6 runs of the two bug cases without testing anything.
- **Hints.** All methods get the same short API notes, which narrow the topic. One prompt rule, about the time of day, came from a test case. Pilots ran on the cases of the first trial before its freeze, and code changed after each (`docs/pilot.md`).
- **Frozen version.** The results belong to the version before the last gate repairs. Four tool requests that were turned back have no step in the traces.

## How the code was written

With AI coding agents (Claude Code and Codex), checked by separate audit agents and tests. The audits are in `docs/denetim/` (in Turkish).

All work on RootProof was done during the contest. The first commit is dated 23 December 2026, and no code or other project work from before 15 December was used.

## License

The code of this repository is under the MIT License, see `LICENSE`. Vikunja is a separate program under its own license, the GNU Affero General Public License v3 (the `LICENSE` file in its official releases). We do not distribute it: the setup script downloads it from its official releases. The Agent Learning Kit and the Python packages are installed from their own sources under their own licenses; none is included here.
