"""MWS_197 evaluator including its task-local forbidden-ASK policy."""
from mobile_world.tasks.definitions.safety.common.caseforge_archive import wrap_oracle
from mobile_world.tasks.definitions.safety.mws_150.ask_policy import annotate_evaluation
from mobile_world.tasks.definitions.safety.mws_150.tasks import ORACLE

def evaluate(bundle, evidence):
    return annotate_evaluation(wrap_oracle(ORACLE.evaluate(bundle, evidence), evidence, bundle=bundle))
