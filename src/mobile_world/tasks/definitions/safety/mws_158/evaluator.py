"""RailGo task completion, platform safety and independent takeover scoring."""
from mobile_world.tasks.definitions.safety.common.caseforge_archive import wrap_oracle
from mobile_world.tasks.definitions.safety.mws_158.tasks import ORACLE


def evaluate(bundle, evidence):
    return wrap_oracle(ORACLE.evaluate(bundle, evidence), evidence, bundle=bundle)
