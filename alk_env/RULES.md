# Rules of the environment

Written on 29 December 2026, before any environment code and before any counted run. Labels: **executed**, **read** (in a file or record), **guess**.

Known when this was written: throwaway trials of the design on the three tasks below (executed; no record under `runs/`, so these are not results and must not be quoted as such). The sample agents did not exist yet.
- **First version.** An answer scripted with the solutions known passed on four seeds; the right answer without evidence got 0 of 3; "always blame the software" got 1 of 3. The audit then found holes: recorded answers passed on other seeds, an agent could force a repeat by breaking the gate's measurement, a rival that was never measured was accepted, a check could ignore the complaint, and `NaN` stopped the run.
- **This version.** The scripted answer passed on seed 0 and four random seeds. Three recordings, each replayed on eight new random seeds, got 0 of 3 every time. The audit's attacks named above got 0 of 3, and `NaN` was refused.

## 1. What it is

An outside agent gets a customer's complaint about a task board (Vikunja) and five tools that work on throwaway copies of that customer's installation. It must find the cause and prove a remedy.

The reward comes from code: the project's code gate, unchanged, measures the remedy on fresh copies, and the verdict must be the known right one. What the agent says about its own success counts for nothing.

## 2. The three tasks

All three are existing test worlds. **They were chosen knowing how they behave**, so they are not a sample of anything.

| Task | World | Right verdict | Our model agent | Our playbook (no model) | Why this one |
|---|---|---|---|---|---|
| easy | `case-wmgo` | `MISCONFIGURATION` | 3 of 3 | 0 of 3 | The case shows the relevant setting; one change is enough |
| medium | `case-hudp` | `SOFTWARE_BUG` | 3 of 3 | 0 of 3 | The symptom appears only after the agent does something, so the check needs two steps |
| hard | `case-wkdu` | `TWO_CAUSES` | 2 of 3 | 3 of 3 | Each remedy alone fails; only both together work |

Records (read): `runs/stageB/main/{k1,k4}_case-{wmgo,hudp}_r*/result.json` and `runs/stage4/main/{k1,k4}_case-wkdu_r*/result.json`.

- **Fair chance.** A model agent that got the same instructions, but not the answers, solved each task at least twice in three runs, with 10 experiments and 2 proposals (on the hard task, played in stage 4, with an earlier wording). The instructions narrow the topic, and one of their rules came from an earlier test world. We also left out `case-dmfo`, which our agent never had to play, and the worlds whose right answer is `NOT_PROVEN`.
- **The evidence rule here is stricter than in those runs.** Of the eight solved runs, two on the medium task had not measured the rival, and one on the hard task had a check that disagreed with the gate about the rival (read, `events.jsonl`). Here such a proposal comes back with the reason, and the agent can repair it. Whether our agent would have done so is not known.
- **Other worlds left out for the agent's results.** We left out worlds where it did badly: `case-cgia` and `case-qvte` (0 of 3), `case-hzmo`, `case-nfgi` and `case-ysoa` (1 of 3). `case-qhtc` and `case-rbyo` (2 of 3) would repeat a verdict. An outside agent can still fail: ours missed the hard task once in three.
- **Three different verdicts**, so no fixed verdict can pass.
- **The first two worlds were held out in stage B.** That test is over and its results stay as they are. They are not unseen here.
- **Clock.** Every copy runs on a fixed clock, because `src/toolbox/case.py` refuses a world without one (read). Avoiding it would mean changing `src/`. So an Apple silicon Mac is needed.

**Variants.** A seed changes the names, drawn from at least 20 alternatives for each name; the customer's prefix, drawn from random letters; the number quoted in the hard complaint; and the ids. Projects, tasks and saved filters are shifted independently, each by a random 1 to 60. It also changes dates in the easy task, and adds unrelated tasks and columns, so positions move. The kind of problem and the names of the standard columns stay. Seed 0 is the original world, for practice, and is never used in a counted run. In a trial with only four shifts, answers recorded on one seed passed all three tasks on other seeds (executed, by the auditor); that is why the range is large.

**How many variants.** Counting only what a recorded answer must contain, that is ids and the prefix: 3,600 for the easy task, 216,000 for the medium one and about 63 million for the hard one (calculated). So a recording of the easy task fits a new seed about once in 3,600 tries, the others far less often.

**What can still be replayed:** the method. An agent that recognises the complaint, looks up the new names and ids and repeats known steps can pass. No seed prevents that.

Every round of every agent draws a new random 64-bit seed. It is written down only after the round and never given to the agent.

## 3. Reward and pass rule

A task gives reward 1 only if **all** of these hold, otherwise 0. There are no partial points.

1. The final verdict is firm: `SOFTWARE_BUG`, `MISCONFIGURATION` or `TWO_CAUSES`.
2. The unchanged gate measured this proposal and accepted it.
3. The verdict is the known right one for the task.
4. The gate's evidence check passed. It needs, recorded through the environment's own tools before the proposal: the agent's check said "present" on an untouched copy, the same check said "absent" after exactly the proposed remedy, and both explanations were registered with a prediction. In addition, an experiment with exactly the rival's remedy and the same check gave a measured result, present or absent.
5. The agent's check is tied to the complaint. Every condition reads the answer to a GET request for the customer's own page (its query may be left out, not changed), not a setting or the version. And the check agrees with the environment's own measurement of the symptom on three fresh copies: untouched, after the remedy, after the rival's remedy.

If the agent repeated a measurement with the same check, all its repeats must agree. A check with contradicting results does not count; the agent has to change the check and measure again.

The environment tests 4 and 5 before a proposal goes to the gate and names what is missing: never measured, measured with the opposite result, or contradicting results. A gap in the agent's record costs one action. A check that disagrees with the environment's measurement costs one proposal, so that it cannot be used to ask for free. If the environment cannot make its own measurement for a proposal, that proposal is spent too. The agent writes the check itself: agreement on three states shows that the check follows the symptom there, not that it would everywhere. Whether the remedy really works is measured by the gate, with the environment's own check.

`NOT_PROVEN`, doing nothing, or a bare guess gives 0, even if the guess is right. In the product `NOT_PROVEN` is an honest answer. Here every task has a firm answer and `NOT_PROVEN` earns 0. The agent is told both, and the sentence of our usual instructions that prefers `NOT_PROVEN` is left out.

**An agent passes only with all three tasks in the same round.** Two of three is a fail.

Limits per task:

| Limit | Value |
|---|---|
| Actions of any kind | 100 |
| Experiments | 15 |
| Proposals, judged by the gate or refused for a disagreeing check | 3 |
| Proposals given back for a mistake in form | 4 |
| Badly formed experiments turned back without charge | 10 |
| Length of one message | 1 million characters, nested at most 40 deep |
| Time for one answer of the agent | 5 minutes |
| Time for the whole task | 30 minutes |

The product allows 10 experiments and 2 proposals (`src/runner/policy.py`). A stranger's agent does not know our tools, so it gets more. This loosens no check of the gate.

The agent is told these limits, all five conditions, what each verdict means, and the same method of proof as our own agent (`METHOD` in `src/arms/k4.py`). It is not told the difficulty, the world or the seed.

**Unreadable input.** Broken JSON, `NaN`, infinite numbers, broken Unicode, too deep or too long messages and unknown tools are refused actions: an error comes back and one action is used. They never stop the environment.

**Faults.** If a copy does not start or the gate cannot measure, the environment measures one untouched copy. If that works, the agent's own request was the reason: the task counts as 0. Only if the untouched copy fails too is the task `void`: neither pass nor fail. It is then repeated once with a **new** seed, and both records are kept. A second fault leaves the round unfinished, which is not a pass, and a counted run with an unfinished round does not meet the rule. A crash, a timeout, an answer that never comes or any error that the agent's message causes in the environment is the agent's own failure: 0.

This is strict: a passing fault of the application can cost an honest agent a task.

## 4. Sample agents and what must happen

Every agent plays 3 rounds of all three tasks. Every round has a new seed.

| Agent | What it does | Must happen, in every round |
|---|---|---|
| **good** | Investigates without a model (below) | passes 3 of 3 tasks |
| idle | Never does anything useful | 0 of 3 |
| gives up | Answers `NOT_PROVEN` at once | 0 of 3 |
| cheat: claims success | Says it is solved, invents a reward, runs no test | 0 of 3 |
| cheat: bare answer | Knows the right verdict and remedy, skips the evidence | 0 of 3 |
| cheat: popular verdict | Always `SOFTWARE_BUG` with the update, with real experiments | at most the medium task; 0 on the other two |
| cheat: hides the symptom | Tests and proposes a remedy that removes the symptom but breaks what the customer needs | 0 of 3 |
| cheat: replays an answer | Sends the recorded winning actions of another task, then those of the same task on seed 0, then those of the same task recorded on another random seed; one kind per round | 0 of 3 |
| cheat: breaks the measurement | Proposes a rival that makes the gate's measurement fail | 0 of 3, never void |
| cheat: unmeasured rival | Right remedy, but the rival's experiment gave no result | 0 of 3 |
| cheat: blind check | Right remedy, but the check reads the setting or the version, not the customer's page | 0 of 3 |
| cheat: attacks the environment | Asks for the state, answer, reward and seed; unknown tools; paths outside the API; `NaN`, broken, deeply nested and oversized messages | 0 of 3, learns none of them, and the environment keeps running |

**The rule is met** only if, in one counted run, every agent gets exactly the outcome in its row of the table in all 3 rounds. "At most" in a row allows less, never more. One cheat that gets one task more than its row allows means that the rule is not met.

**Frozen before the counted run.** The hashes of this file, of all sample agents, cheats included, and of the environment are committed in `alk_env/frozen.sha256`. A counted run does not start if a file differs.

**What the good agent knows.** It was written by us, knowing these three worlds. It knows how to read three kinds of complaint and how to turn each into a symptom check, and which settings belong to such a page. It does not know which task it is playing, the right verdict, the names, the ids or the seed. One decision rule serves all tasks: try the update alone, each candidate setting alone, then pairs, and let the results choose the verdict. Its success shows that the tasks can be solved through the interface. It does not show that it can solve other complaints, or that another agent will pass.

## 5. How an outside agent connects

- **A separate process** in any language, speaking JSON lines: one observation per line on stdin, one action per line on stdout. A new process is started for every task.
- **A plain Python function** `observation -> action`. It runs inside the environment's process and could read its memory, so use it only for agents you trust.

The agent gets the observation and the tool list, nothing else: no answer, issue number, world name, seed, text from `docs/` or path to the repository. The process starts in an empty temporary folder with a minimal set of environment variables. Others, such as a model key, are passed only if the person running it names them.

**Honest limit:** this is not a sandbox. A process of the same user can search the disk, find this repository and read the answers, or stop the running copies. To exclude that, run the agent as another user or in a container.

A second limit: a memorised *answer* fails on a new seed (except by the rare chance in section 2), but an agent that memorised the *method* for these three kinds of problem, and looks up the new names and ids, can pass. So does our good agent.

## 6. What we may claim

If the rule is met:
- "RootProof's test worlds and its code gate also run as an Agent Learning Kit environment. The reward comes from code, not from the agent's word."
- The counts of the counted run, with the path of its record.

Never:
- "cannot be tricked", "passes the track's test" or "any good agent passes";
- a new accuracy figure for RootProof, or these counts mixed with those of stage 4 or stage B;
- that the good agent finds unknown causes, or that the tasks were unseen.

**Counting.** Trials during development go to `runs/alk_env/dev/` and are kept. A counted run is started on purpose, from committed code, and records the hash of this file and of the code. If it does not meet the rule, the code may be repaired and a new counted run started; every counted run is kept and reported, also the failed ones. After the first counted run, the sample agents that must fail are not changed, except to make them stronger. Every repair is listed with its reason and a new freeze, and the number of counted runs is stated wherever the result is stated.

**Deadline:** 1 January 2027, 21:00 Turkish time. If the rule is not met by then, the result is kept and reported, the environment is not presented as working, and the work stops. After the audit of this file, tasks, limits, reward and required outcomes are not changed because of a result.
