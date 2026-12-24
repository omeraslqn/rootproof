"""What each arm may use (docs/TASARIM.md section 8). Never changed after results."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Policy:
    experiments: int
    proposals: int
    llm_calls: int  # hard cap on calls per run; retries after a server error are extra
    gated: bool
    form_repairs: int = 0  # malformed proposals given back; each still costs a model call


POLICIES = {
    "k1": Policy(experiments=10, proposals=2, llm_calls=0, gated=True),
    "k2": Policy(experiments=0, proposals=1, llm_calls=1, gated=False),
    "k3": Policy(experiments=0, proposals=1, llm_calls=1, gated=True),
    # K3 with K4's proposals and rejection feedback, still without experiments. The
    # calls beyond the two proposals can only go into repairing the form. The rule for
    # a malformed proposal is the same in k3b and k4.
    "k3b": Policy(experiments=0, proposals=2, llm_calls=6, gated=True, form_repairs=4),
    "k4": Policy(experiments=10, proposals=2, llm_calls=25, gated=True, form_repairs=4),
    # Scripted arm that checks the machinery. Not a result, never scored.
    "dummy": Policy(experiments=10, proposals=2, llm_calls=0, gated=True),
}

# The router: the playbook runs first, and these arms start only if the gate did not
# accept a definite verdict of it. See `batch.playbook_decided`.
PLAYBOOK = "k1"
ROUTED = ("k3b", "k4")
