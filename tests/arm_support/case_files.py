"""The five cases as the real toolbox shows them, for the offline arm tests.

`tests/test_toolbox.py` compares them with the real ones. Write them again with

    PYTHONPATH=src .venv/bin/python tests/arm_support/case_files.py
"""

import json
from pathlib import Path

from core import Case, from_json, to_json

FOLDER = Path(__file__).with_name("cases")
CASE_IDS = ("case-qvte", "case-wkdu", "case-hzmo", "case-rbyo", "case-nfgi")


def load_cases() -> list[Case]:
    """Fails if a file is missing, so that no test passes on an empty list."""
    cases = [from_json(Case, json.loads((FOLDER / f"{i}.json").read_text(encoding="utf-8")))
             for i in CASE_IDS]
    assert tuple(c.case_id for c in cases) == CASE_IDS
    return cases


STAMPS = {"created", "updated", "done_at"}  # written by the server while seeding


def without_stamps(value):
    """Seeding can cross a second, so of these times only the presence counts."""
    if isinstance(value, dict):
        return {k: bool(v) if k in STAMPS else without_stamps(v) for k, v in value.items()}
    return [without_stamps(v) for v in value] if isinstance(value, list) else value


if __name__ == "__main__":
    from runner.__main__ import all_worlds
    from toolbox import prepare

    FOLDER.mkdir(exist_ok=True)
    for case_id in CASE_IDS:
        lab, case = prepare(all_worlds()[case_id])
        lab.close()
        (FOLDER / f"{case_id}.json").write_text(
            json.dumps(to_json(case), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
