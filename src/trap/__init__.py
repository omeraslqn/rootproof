"""Set the trap yourself: a person hides one of two causes, RootProof looks for it.

    from trap import Setup, SetupError, read_setup, run, NOTE

`read_setup` checks the input of a person, `run` builds the installation, lets the
playbook and the gate work on it without the choice, and only then compares.
"""

from .run import NOTE, run
from .setup import CAUSES, DEFAULT_TASKS, LIMITS, MAX_NAME, MAX_TASKS, Setup, SetupError, read_setup

__all__ = ["CAUSES", "DEFAULT_TASKS", "LIMITS", "MAX_NAME", "MAX_TASKS", "NOTE", "Setup",
           "SetupError", "read_setup", "run"]
