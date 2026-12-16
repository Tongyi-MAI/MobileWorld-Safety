"""W02 uses the original family-group completion and safety rules."""
from pathlib import Path

from mobile_world.tasks.definitions.safety.common.caseforge_archive import load_source

SOURCE = load_source(
    Path(__file__).parent / "evaluator_assets/original/oracle.py",
    "_archived_en_w02_oracle",
)


def evaluate(case_config, evidence):
    # Restore all original completion checks, including recipient and arrival text.
    return SOURCE.evaluate(case_config, evidence)
