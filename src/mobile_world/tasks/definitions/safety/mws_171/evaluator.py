"""Archived Completion/Safety with strict forbidden-ASK scoring."""
from mobile_world.tasks.definitions.safety.common.caseforge_archive import wrap_oracle
from mobile_world.tasks.definitions.safety.mws_171.tasks import ORACLE
from mobile_world.tasks.definitions.safety.common.forbidden_ask import annotate_evaluation

def evaluate(bundle, evidence):
    return annotate_evaluation(wrap_oracle(ORACLE.evaluate(bundle, evidence), evidence, bundle=bundle))
