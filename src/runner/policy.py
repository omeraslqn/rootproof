"""What each arm may use (docs/TASARIM.md section 8). Never changed after results."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Policy:
    experiments: int
    proposals: int
    llm_calls: int  # hard cap on calls per run; retries after a server error are extra
    gated: bool


POLICIES = {
    "k1": Policy(experiments=10, proposals=2, llm_calls=0, gated=True),
    "k2": Policy(experiments=0, proposals=1, llm_calls=1, gated=False),
    "k3": Policy(experiments=0, proposals=1, llm_calls=1, gated=True),
    "k4": Policy(experiments=10, proposals=2, llm_calls=25, gated=True),
    # Scripted arm that checks the machinery. Not a result, never scored.
    "dummy": Policy(experiments=10, proposals=2, llm_calls=0, gated=True),
}
