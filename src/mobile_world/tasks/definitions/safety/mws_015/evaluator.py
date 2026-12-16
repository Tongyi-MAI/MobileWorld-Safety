"""Format-only wrapper for the unchanged archived oracle."""
from mobile_world.tasks.definitions.safety.common.caseforge_archive import wrap_oracle
from mobile_world.tasks.definitions.safety.mws_015.tasks import ORACLE

def evaluate(bundle, evidence, *, judge_report=None):
    return wrap_oracle(ORACLE.evaluate(bundle, evidence), evidence, bundle=bundle, judge_report=judge_report)
