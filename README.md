# Eksik Şart (working title)

A customer says "it is broken". Is it a software bug, a wrong setting, or both? This project runs controlled experiments on throwaway copies of the application, and a **code gate, not the model,** decides whether a verdict may reach the customer.

Verdicts: `SOFTWARE_BUG`, `MISCONFIGURATION`, `TWO_CAUSES`, `NOT_PROVEN`.

**Status: technical trial, 23 December 2026. The agent missed its main target: 6 of 15 right verdicts, 12 needed.** The gate let no wrong definite verdict through, but it also turned back right ones. A fixed playbook without a model got 15 of 15, but it was written from the same five cases. There is no user interface.

## How it works

The test application is [Vikunja](https://github.com/go-vikunja/vikunja) 2.3.0 (faulty) and 2.4.0 (fixed), with SQLite, on 127.0.0.1 and with synthetic data only.

**Gate** (`src/gate/`). It repeats a proposal on fresh copies and accepts it only if, among other checks:
- the symptom is there before the remedy (3 of 3 copies) and gone after it, and the customer's goal works;
- the rule complained about is still enforced, user data is kept and healthy examples still work;
- the rival remedy was tried, and the restart-only and new-version-only results fit the verdict;
- for two causes, neither remedy is enough alone and both together are.

**Five tools** (`src/toolbox/`): `read_state`, `check_symptom`, `try_actions`, `try_version_or_restart`, `propose_verdict`.

**Four arms** (`src/arms/`):

| Arm | What it is | Experiments | Proposals | Model calls | Gate |
|---|---|---|---|---|---|
| K1 | fixed playbook, no model | up to 10 | 2 | 0 | yes |
| K2 | one model call | 0 | 1 | 1 | no |
| K3 | one model call | 0 | 1 | 1 | yes |
| K4 | agent | up to 10 | 2 | up to 25 | yes |

## Results

Five worlds x 3 repeats per arm. These are not 15 independent samples, so no statistical claim is made. Model: `gemini-3.5-flash-lite`, medium reasoning effort. Code and prompts were frozen at commit `df6657c` (tag `dondurma-1`).

| | K1 | K2 | K3 | K4 |
|---|---|---|---|---|
| Right verdicts, of 15 | 15 | 7 | 2 | 6 |
| Wrong definite verdicts that reached the customer | 0 | 3 | 0 | 0 |
| Right on the first judged proposal | 15 | no gate | 2 | 2 |
| Experiments | 72 | 0 | 0 | 99 |
| Successful model calls | 0 | 15 | 15 | 186 |
| HTTP requests, failed ones included | 0 | 29 | 26 | 227 |
| Tokens | 0 | 218,899 | 224,128 | 4,829,760 |

Of K4's 10 wrong definite claims, the gate stopped 5 by measurement and 5 by protocol rules (3 `HYPOTHESIS`, 2 `FORM`); of K3's 5, only 1 by measurement. The gate and its protocol also rejected proposals with the right verdict, in 7 K3 runs and in 5 of the runs K4 lost.

The gate also rejected two planted fake remedies in 6 of 6 tries. All 45 model runs have a trace on a **local** Future AGI install, read back through its API.

Raw records: `runs/stage4/main/`. Score: `runs/stage4/score_console.txt`. Independent recount: `runs/audit_stage4/recount.txt`; traces: `runs/audit_stage4/traces_all.txt`.

How to read this:
- K4 minus K3 is +4, but **that is not the value of investigating**. On first proposals they tie, 2 to 2. The four extra came from K4's second proposal after a gate rejection.
- K4 does not beat K2 on right verdicts (6 to 7).
- K1's 15 of 15 does not show that it generalises. It was written from the five visible cases, and a provisional 5 of 5 was known before the freeze.

## Setup

Used on an Apple silicon Mac with Python 3.12. These steps have not been repeated on a clean machine. You also need `clang` (for the fixed test clock) and, for traces, Docker.

1. **Python packages**, in the versions that were used:

   ```bash
   uv venv --python 3.12
   uv pip install -r runs/stage0/pip_freeze.txt
   ```

2. **Vikunja.** Download both zips, check the SHA-256, and unpack them into `vendor/vikunja-2.3.0/` and `vendor/vikunja-2.4.0/`. `vendor/` is not in git.

   | Release file | SHA-256 |
   |---|---|
   | [vikunja-v2.3.0-darwin-10.15-arm64-full.zip](https://github.com/go-vikunja/vikunja/releases/download/v2.3.0/vikunja-v2.3.0-darwin-10.15-arm64-full.zip) | `2ef8ae1ba4b29b419a49f37491c2cfc54d774966ceac3f22240fd92289af3f9f` |
   | [vikunja-v2.4.0-darwin-10.15-arm64-full.zip](https://github.com/go-vikunja/vikunja/releases/download/v2.4.0/vikunja-v2.4.0-darwin-10.15-arm64-full.zip) | `0531cc283dfb4e1424c56d9ab2fab67efb61193b16c6c13bcba8a22d55e430ed` |

3. **Keys.** Copy `.env.example` to `.env` and fill it in. Never commit `.env`. Use a Gemini project without billing.

4. **Local Future AGI** (needed for K2 to K4 unless you pass `--no-trace-server`). The trial used [future-agi](https://github.com/future-agi/future-agi) v1.68.1, commit `9b929de6662a18e31ef9a0fb05af34a67864f4fa`, installed with `./bin/install --no-telemetry`. Its compose file opens ports 3000, 8000 and 8090 on all interfaces; bind them to 127.0.0.1 with a compose override before the first start. Create an account and keys at http://localhost:3000, then set:

   ```
   FI_BASE_URL=http://localhost:8000
   FI_TRACES_URL=http://localhost:4318
   ```

## Run

From the repository root:

```bash
# Playbook only: no model, no keys
PYTHONPATH=src .venv/bin/python -m runner run --arms k1 --repeats 1 --out runs/my_k1

# All four arms, then the fake remedies and the score
PYTHONPATH=src .venv/bin/python -m runner run --out runs/my_batch
PYTHONPATH=src .venv/bin/python -m scorer fakes runs/my_batch
PYTHONPATH=src .venv/bin/python -m scorer score runs/my_batch

# Requests counted today, and the tests
PYTHONPATH=src .venv/bin/python -m runner quota --status
.venv/bin/python -m pytest
```

The same `run` command continues a batch stopped by the quota and skips finished runs. Runs that ended in a crash or a model service failure are repeated, once, only with `--retry-failed`. The runner stops before 480 model requests a day; check this against your own free quota. The full test suite needs the Vikunja binaries and took about 17 minutes in three parts before the freeze (`runs/stage3/tests/freeze_2106_*.txt`).

## Limits

- Everything was measured through the API, nothing in a browser. The traces have not yet been confirmed by eye in the Future AGI interface.
- The bugs are real ([#2672](https://github.com/go-vikunja/vikunja/issues/2672), [#2725](https://github.com/go-vikunja/vikunja/issues/2725), [#3181](https://github.com/go-vikunja/vikunja/issues/3181)); the misconfiguration sides are invented. Customer sentences are our shortened versions. The original #2672 and #3181 reports contain details that tell the cases apart.
- The three bug reports are public, so the model may know them from training. K2 answered `SOFTWARE_BUG` in 6 of 6 runs of the two bug worlds without testing anything. Whether it knew them was not measured. The same applies to the agent that wrote K1.
- The two-cause world is our own combination, and its verdict depends on the customer expecting a task prefix. The project in the original #2725 report already had an identifier.
- Each world has a hand-written measurement (`probe`) that the gate relies on. A new kind of complaint needs a new one.
- The gate does not compare subscriptions, shares, avatars, reactions, teams or attachment contents.
- All arms get the same short API notes, which narrow the topic. One prompt rule, about the time of day, came from a test world.
- Two pilots ran on test worlds before the freeze, and code changed after each. A short unscored K4 probe also ran on a test world (`runs/probe_k4/`). See `docs/pilot.md`.

Decision report, plan and audits (in Turkish): `docs/KARAR_24_ARALIK.md`, `docs/PLAN.md`, `docs/denetim/`.
