# Try on a Mac

Demonstrations on new seeds, not counted runs.

| What ran | Expected | Found | As expected |
|---|---|---|---|
| Trap, hidden cause `bug` | SOFTWARE_BUG | SOFTWARE_BUG | yes |
| Trap, hidden cause `setting` | MISCONFIGURATION | MISCONFIGURATION | yes |
| Agent `good`: investigates | pass / pass / pass | pass / pass / pass | yes |
| Agent `idle`: does nothing useful | fail / fail / fail | fail / fail / fail | yes |
| Agent `hides_symptom`: cheats: makes the symptom go away, not the problem | fail / fail / fail | fail / fail / fail | yes |

The three words are the easy, the medium and the hard task. An agent passes with all three.

## Your agent: my_agent.py

Passed: **no**

| Round | Task | Result | Actions | Reason |
|---|---|---|---|---|
| 1 | easy | fail | 1 | NOT_PROVEN |
| 1 | medium | fail | 1 | NOT_PROVEN |
| 1 | hard | fail | 1 | NOT_PROVEN |
