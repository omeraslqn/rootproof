"""The held-out worlds, by neutral case id. Expected verdicts are not kept here.

People who write or repair an arm must not read this folder before the main run.
"""

from . import boards, lists, tasks

ALL = {w.case_id: w for w in sorted((*boards.WORLDS, *lists.WORLDS, *tasks.WORLDS),
                                    key=lambda w: w.case_id)}
# Built and measured, but not part of the batch.
SPARE = ("case-lmek", "case-tzwb")
WORLDS = {case_id: w for case_id, w in ALL.items() if case_id not in SPARE}
