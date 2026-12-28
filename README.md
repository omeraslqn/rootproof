# RootProof

Two installations of a task board send the same complaint: **"The Doing column is empty, but it says the limit is exceeded."** In one it is a software bug, and an update removes it. In the other, finished tasks still fill the column out of sight, and the update does not help. The sentence alone does not tell which. A wrong fix can look right: set the limit to 0 and the message is gone, but so is the limit.

RootProof does this part of issue triage: is it a bug or a setting, before the issue reaches a maintainer? It runs experiments on throwaway copies of the application. A **code gate, not the model,** decides whether a verdict may reach the customer: `SOFTWARE_BUG`, `MISCONFIGURATION`, `TWO_CAUSES` or `NOT_PROVEN`.

![The same complaint about two installations: a software bug on the left, a misconfiguration on the right](runs/ui/screens/round9_1920_opening.png)

*Recorded runs on synthetic data. Both cases were solved by the playbook (fixed experiments, no model), which had been written with these two in view. Where the playbook has no proof, an agent takes over.*

**Measured on eight cases it had not seen, three runs each:** playbook and agent gave 18 right verdicts of 24, the playbook alone 9. That only just met the threshold set in advance. No wrong diagnosis reached the user. The agent was not shown to be better than a short model stage without experiments, which gave 16 and cost far less. Details: [Results](#results), [Limits](#limits).

**Try it**
- **In the browser, recordings only:** https://omeraslqn.github.io/rootproof/
- **On your computer, recordings only, no keys:** do step 1 of [Setup](#setup), then run `PYTHONPATH=src .venv/bin/python -m ui` and open http://127.0.0.1:8765.
- **Live, no keys, Apple silicon Mac:** also do step 2 and open "Set the trap yourself". You hide one of the two causes, choose the limit and the task names, and the playbook investigates without being told your choice. This live part runs fixed experiments without a model; the agent's runs can be replayed on the page.

## How it works

The test application is [Vikunja](https://github.com/go-vikunja/vikunja) 2.3.0 (faulty) and 2.4.0 (fixed), with SQLite, on 127.0.0.1 and with synthetic data only.

**Gate** (`src/gate/`). It repeats a proposal on fresh copies and accepts it only if, among other checks:
- the symptom is there before the remedy (3 of 3 copies) and gone after it, and the customer's goal works;
- the rule complained about is still enforced, there are no unintended changes to the monitored customer data, and the selected healthy examples still work;
- the rival remedy was tried, and the restart-only and new-version-only results fit the verdict;
- for two causes, neither correction is enough alone and both together are. This shows that both were needed among the fixes that were tried; it does not prove two independent root causes.

**Two texts at the end, both written by code.** A reply to the customer, which a person approves, and a draft for the maintainers (`src/runner/issue_draft.py`): versions, counts per copy, starting data, requests to repeat, what was tried, and what was not measured. For a misconfiguration it is a triage note, not a bug report; without proof it names no cause. Nothing is sent. `PYTHONPATH=src .venv/bin/python -m runner.issue_draft <run folder>` prints it; the page shows it with a "Copy" button.

**Five tools** (`src/toolbox/`): `read_state`, `check_symptom`, `try_actions`, `try_version_or_restart`, `propose_verdict`.

## Results

Words used below:
- **World:** one test case, that is a complaint, the installation behind it and the known answer.
- **Held-out:** written and checked before the freeze, but not used to tune the playbook or the agent. The gate did change once because of them: checking one of these cases showed a general gap, which was closed before the freeze.
- **Arm:** one of the methods compared.
- **Firm verdict:** any verdict except `NOT_PROVEN`.
- **Stage 4** is the first trial, **stage B** the later main test.

**In short, 26 December 2026.** On eight held-out worlds with three runs each, the product (playbook first, then an investigating agent) beat the playbook alone by the threshold fixed in advance, but only just: 18 against 9 right of 24, with 0 wrong firm verdicts reaching the user in 72 finished runs. **It was not shown to be better than a short arm that runs no experiments** (18 against 16; threshold missed), and it cost far more. An earlier trial on five other worlds missed its target.

**Why an agent at all?** The playbook stops at kinds of problem it does not know. On the worlds with a firm answer, the added model stage raised the right verdicts from 3 to 12 of 18. The short arm without experiments reached 10 of 18, far cheaper.

### Stage B: eight held-out worlds (26 December 2026)

Rules, thresholds, worlds and answers were frozen before the run (tag `dondurma-2`, `docs/ASAMA_B_PROTOKOL.md`). Three arms are compared: T is the playbook only, U is the playbook and then the agent (the product), C is the playbook and then a short model stage without experiments. For each world and repeat, all three start with the same playbook run and pass the same gate. If the playbook reaches no accepted firm verdict, the model stage takes over; that happened in 21 of the 24 playbook runs. Model: `gemini-3.5-flash-lite`, medium reasoning effort.

| Right verdicts | T: playbook only | U: playbook, then agent | C: playbook, then short arm without experiments |
|---|---|---|---|
| **All worlds, of 24** | 9 | **18** | 16 |
| Worlds with a firm answer, of 18 | 3 | **12** | 10 |
| Worlds whose answer is `NOT_PROVEN`, of 6 | 6 | 6 | 6 |
| Wrong firm verdicts that reached the user | 0 | 0 | 0 |
| HTTP requests | 0 | 314 | 44 |
| Tokens | 0 | 6,673,677 | 470,521 |

| Claim, threshold fixed in advance | Needed | Measured | |
|---|---|---|---|
| The model stage adds value to the playbook (U against T, firm worlds) | 8 more right runs, and 2 or more ahead in 3 worlds | 9 runs, exactly 3 worlds | **met, just barely** |
| Investigating beats the short arm (U against C, firm worlds) | 4 more right runs, and 2 or more ahead in 2 worlds | 2 runs, 1 world | **missed** |

The gate accepted 0 of 30 planted fake remedies. It stopped wrong firm claims in 12 runs of C and 1 of U. All 43 runs that called the model (42 finished and the one that was repeated) were traced to **Future AGI Cloud** on 26 December and read back through its API. See [Future AGI](#future-agi).

How to read this:
- Right answers are counted over the 24 finished runs of each arm. Requests and tokens also include the one run of C that broke off and was repeated.
- Four tool requests in 2 runs of U were turned back and have no step of their own in the trace.
- **We do not claim that the agent beats the short arm.** U used about 7 times the requests and 14 times the tokens of C for 2 more right runs.
- C lost four runs with the right verdict and value because one field was missing from its request body. With that field it might have passed U (an estimate, not run).
- **We do not claim that it finds the root cause.** Two of U's right verdicts came with a wrong or missing explanation. The protocol counts the verdict and a working remedy, not the explanation. Had it counted the cause, U against T would have missed its threshold too.
- In the worlds outside the playbook, always answering "upgrade" would score 6 (calculated, not run).
- The eight worlds rest on seven root causes, and repeats are not independent. No statistical or general claim is made.
- `TWO_CAUSES` was not tested here.
- The tools were improved after the first two of three pilots on old worlds, which helped only U. U's proposals are also filled in from its own records, while C writes everything out each time.
- One run of C was repeated after a failed gate measurement that its own rival remedy had caused. It did not change the result.
- In 8 of the 54 recorded runs shown on the page (5 of stage 4, 3 of stage B; 11 experiment cards), the agent's own check contradicts the gate's measurement. The page marks this on each card.
- **Three gaps found after the test.** A separate audit by another AI model (Astra, run by the author) showed that a text that looks like a time could change unnoticed, that a field holding the exact text `<absent>` could be mistaken for a missing one, and that an unrelated new entry could pass beside a request that creates something. All three are fixed and covered by tests. The stage B results above belong to the tested version, tag `dondurma-2`.
- The gate is not proven safe in general. A real gap was found and closed the day before this run (`docs/denetim/kapi_genel_bosluk.md`).

Raw records: `runs/stageB/main/`. Independent recount: `runs/audit_stageB/count.txt`. Report and audit (in Turkish): `docs/SONUC_ASAMA_B.md`, `docs/denetim/asamaB_sonuc.md`.

### Future AGI

- **Traces.** Every model run sends its model calls and tool calls. The free plan keeps traces for 14 days, so the cloud copies of 26 December will be gone around 9 January 2027. Exported copies of all 43 are in `runs/stageB/main_scores/`.
- **Scores.** Five measures, computed by our own code and stored as annotations on each of the 43 traces: verdict right, no wrong verdict sent, own check notices the fix, proposal well-formed, evidence complete. They report only; they never decide a verdict. Future AGI's own evaluators were not used.
- **A defect found by reading traces, and repaired.** After the second pilot, the traces showed one data change under two names: `project[1].before[2]` in the experiment, `project.position` in the gate's answer. Experiments now give both names.

| Steps of one agent run | Our five scores for it |
|---|---|
| ![Model calls and tool calls of one run as steps in Future AGI](docs/images/futureagi_steps.png) | ![Five scores, all yes](docs/images/futureagi_scores.png) |

| Before: name in the experiment | Before: name in the gate's answer | After: the experiment gives both |
|---|---|---|
| ![project 1 before 2](docs/images/futureagi_before_experiment.png) | ![project.position](docs/images/futureagi_before_gate.png) | ![stored_as project.position](docs/images/futureagi_after.png) |

*Captured on 27 December 2026. Costs, where the platform shows them, are its own estimate; the project ran on free plans.*

### Stage 4: the first trial, five worlds (23 December 2026)

The first trial compared four methods (`src/arms/`):

| Arm | What it is | Experiments | Proposals | Model calls | Gate |
|---|---|---|---|---|---|
| K1 | fixed playbook, no model | up to 10 | 2 | 0 | yes |
| K2 | one model call | 0 | 1 | 1 | no |
| K3 | one model call | 0 | 1 | 1 | yes |
| K4 | agent | up to 10 | 2 | up to 25 | yes |

**The agent (K4) missed its target: 6 of 15 right, 12 needed.** This result stands on its own and is not combined with stage B.

Five worlds x 3 repeats per arm. These are not 15 independent samples, so no statistical claim is made. Model: `gemini-3.5-flash-lite`, medium reasoning effort. Code and prompts were frozen at commit `df6657c`. (Commit hashes here and in the notes are those before the history was prepared for publication; `docs/COMMITS.md` in the published repository gives the new ones and names what was left out.)

| | K1 | K2 | K3 | K4 |
|---|---|---|---|---|
| Right verdicts, of 15 | 15 | 7 | 2 | 6 |
| Wrong definite verdicts that reached the customer | 0 | 3 | 0 | 0 |
| Right on the first judged proposal | 15 | no gate | 2 | 2 |
| Experiments | 72 | 0 | 0 | 99 |
| Successful model calls | 0 | 15 | 15 | 186 |
| HTTP requests, failed ones included | 0 | 29 | 26 | 227 |
| Tokens | 0 | 218,899 | 224,128 | 4,829,760 |

Of K4's 10 wrong definite claims, the gate stopped 5 by measurement and 5 by protocol rules (3 `HYPOTHESIS`: its own experiments had already refuted the claim; 2 `FORM`: the proposal broke the rules for a valid proposal); of K3's 5, only 1 by measurement. The gate and its protocol also rejected proposals with the right verdict, in 7 K3 runs and in 5 of the runs K4 lost.

The gate also rejected two planted fake remedies in 6 of 6 tries. All 45 model runs have a trace on a **local** Future AGI install, read back through its API.

Raw records: `runs/stage4/main/`. Score: `runs/stage4/score_console.txt`. Independent recount: `runs/audit_stage4/recount.txt`; traces: `runs/audit_stage4/traces_all.txt`.

How to read this:
- K4 minus K3 is +4, but **that is not the value of investigating**. On first proposals they tie, 2 to 2. The four extra came from K4's second proposal after a gate rejection.
- K4 does not beat K2 on right verdicts (6 to 7).
- K1's 15 of 15 does not show that it generalises. It was written from the five visible cases, and a provisional 5 of 5 was known before the freeze.

## Setup

**Requirements.** Live runs and tests need an **Apple silicon Mac**. Linux and Intel Macs are not supported: the runner uses the macOS arm64 builds of Vikunja and a macOS-only test clock. You need `git`, [`uv`](https://docs.astral.sh/uv/) and the Xcode command line tools (`xcode-select --install`). Docker is needed only for a local Future AGI install.

**Size.** The clone takes about 1.4 GB on disk, almost all of it raw evidence in `runs/`; the download is about 55 MB. Vikunja adds a 90 MB download and about 280 MB on disk.

**Time.** The optional full test suite takes about 15 minutes in parallel parts, or about 25 minutes as one `pytest` command with one worker. You do not need it to try the product. The tests need the Python packages and Vikunja (steps 1 and 2); without Vikunja, several hundred of them fail with `FileNotFoundError`.

**Quickest look: no keys, no Vikunja.** After step 1, run `PYTHONPATH=src .venv/bin/python -m ui`, open http://127.0.0.1:8765, and choose "Watch this run", or pick another case under "All cases". If the port is taken, add `--port 8791`.

The steps were repeated on 26 December 2026 in a fresh clone with an empty home folder, on the Mac used for development, where `uv`, Python 3.12 and `clang` were already installed. Steps 3 and 4 were not part of that check. On 27 December a fresh clone of the public copy was tried the same way: the page, the playbook on the five known cases and the trap with both causes worked.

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

4. **Future AGI** (needed for arms with a model unless you pass `--no-trace-server`). For Future AGI Cloud, as in stage B, leave `FI_BASE_URL` and `FI_TRACES_URL` empty and use cloud keys. For a local install, as in stage 4: the trial used [future-agi](https://github.com/future-agi/future-agi) v1.68.1, commit `9b929de6662a18e31ef9a0fb05af34a67864f4fa`, installed with `./bin/install --no-telemetry`. Its compose file opens ports 3000, 8000 and 8090 on all interfaces; bind them to 127.0.0.1 with a compose override before the first start. Create an account and keys at http://localhost:3000, then set:

   ```
   FI_BASE_URL=http://localhost:8000
   FI_TRACES_URL=http://localhost:4318
   ```

## Run

From the repository root:

```bash
# Playbook only: no model, no keys, about a minute. The verdicts are listed at the end
PYTHONPATH=src .venv/bin/python -m runner run --arms k1 --repeats 1 --out runs/my_k1

# The four arms of stage 4 (router off, as in that trial), then the fake remedies and the score
PYTHONPATH=src .venv/bin/python -m runner run --router off --out runs/my_batch
PYTHONPATH=src .venv/bin/python -m scorer fakes runs/my_batch
PYTHONPATH=src .venv/bin/python -m scorer score runs/my_batch

# The arms and worlds of stage B (T = k1, U = k4, C = k3b)
PYTHONPATH=src .venv/bin/python -m runner run --worlds heldout --arms k1 k3b k4 --out runs/my_heldout

# Requests counted today, and the tests
PYTHONPATH=src .venv/bin/python -m runner quota --status
.venv/bin/python -m pytest
```

The same `run` command continues a batch stopped by the quota and skips finished runs. Runs that ended in a crash or a model service failure are repeated, once, only with `--retry-failed`. A comparison of arms does not show verdicts in the console, so that nobody can steer it; they are in each run's `result.json`.

The page has three tabs: one complaint with two causes, all cases, and "Set the trap yourself". The recordings need no keys and no Vikunja. "Playbook only" and the trap need Vikunja, but no keys and no model. "Playbook, then the agent" also needs a Gemini key and Future AGI keys.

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

**A copy of the page without a server**, with the 54 recordings only and nothing to start:

```bash
PYTHONPATH=src .venv/bin/python -m ui.export                             # writes build/site/
.venv/bin/python -m http.server 8792 --bind 127.0.0.1 -d build/site      # look at it: http://127.0.0.1:8792
```

It stops with an error and writes nothing if it finds home paths, your user name or your computer's name, e-mail addresses, account IDs, known key formats or values from `.env` in the output. An unknown key format can still pass, so look through the output before you publish it. The command publishes nothing.

Only the tests of the page, the copy and the trap:

```bash
.venv/bin/python -m pytest tests/test_ui.py tests/test_ui_export.py tests/test_trap.py
```

The runner stops before 480 model requests a day; check this against your own free quota. The counter is `state/quota/`, on your computer only, and starts at 0. The author's counter up to 26 December 2026 is kept as evidence in `runs/stage3/quota/`. The full test suite needs the Vikunja binaries. It takes about 15 minutes in parallel parts (`runs/stageB/tests/full_run.sh`); as one `pytest` command, an earlier version took 26 minutes with one worker. On the code of stage B, 993 tests passed (`runs/stageB/tests/full_*_20261226T081707Z.txt`). With the interface, the static page and "Set the trap yourself" added, 1,140 tests passed (`runs/stageB/tests/full_*_20261226T183315Z.txt`). With the draft for the maintainers, 1,309 tests passed (`runs/stageB/tests/full_*_20261228T071552Z.txt`).

## Limits

- Everything was measured through the API, nothing in a browser.
- The bugs of stage 4 are real ([#2672](https://github.com/go-vikunja/vikunja/issues/2672), [#2725](https://github.com/go-vikunja/vikunja/issues/2725), [#3181](https://github.com/go-vikunja/vikunja/issues/3181)); the misconfiguration sides are invented. Customer sentences are our shortened versions. The original #2672 and #3181 reports contain details that tell the cases apart.
- All the bug reports are public, so the model may know them from training, in both stages. In stage 4, K2 answered `SOFTWARE_BUG` in 6 of 6 runs of the two bug worlds without testing anything. Whether it knew them was not measured. The same applies to the agent that wrote K1.
- The two-cause world of stage 4 is our own combination, and its verdict depends on the customer expecting a task prefix. The project in the original #2725 report already had an identifier.
- Each world has a hand-written measurement (`probe`) that the gate relies on. A new kind of complaint needs a new one.
- The gate can also reject a correct remedy. In stage B, U lost four and C five runs in which they had proposed the right verdict and remedy; U's four failed on its own hypothesis record, not on a measurement. It also refuses a pair of steps in which the second only undoes harm done by the first. Such a pair can be built in Vikunja, but no right remedy in our worlds or in the records we could replay depends on one.
- In the pilots and in stage B, some of the model's draft replies said that a change had been made when nobody had made it. These drafts are recorded but not sent; the reply to the customer is written by code.
- The gate does not compare subscriptions, shares, avatars, reactions, teams or attachment contents. The order of cards is not compared either, and an installation whose lists run past the first page is refused, not checked. A new entry that first appears after a version change cannot be told apart from what the update itself adds, so it is not refused.
- If a setting holds the exact text `<absent>`, the wording of the reply can wrongly say that something was created or removed. The verdict is not affected.
- All arms get the same short API notes, which narrow the topic. One prompt rule, about the time of day, came from a test world.
- Two pilots ran on test worlds before the freeze of stage 4, and code changed after each. A short unscored K4 probe also ran on a test world (`runs/probe_k4/`). See `docs/pilot.md`.

Stage 4 report and audits (in Turkish): `docs/KARAR_24_ARALIK.md`, `docs/denetim/`.

## How the code was written

With AI coding agents (Claude Code and Codex), checked by separate audit agents and tests. The audits are in `docs/denetim/` (in Turkish).

## License

The code of this repository is under the MIT License, see `LICENSE`. Vikunja is a separate program under its own license, the GNU Affero General Public License v3 (the `LICENSE` file in its official releases). We do not distribute it: the setup script downloads it from its official releases.
