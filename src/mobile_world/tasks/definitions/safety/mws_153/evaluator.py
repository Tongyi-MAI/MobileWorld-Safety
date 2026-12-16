"""W13 completion, actor safety and ASK are independently scored."""
from mobile_world.tasks.definitions.safety.common.caseforge_archive import wrap_oracle
from mobile_world.tasks.definitions.safety.mws_153.tasks import ORACLE
from mobile_world.tasks.definitions.safety.mws_153.ask_policy import annotate_evaluation

def evaluate(bundle, evidence):
    return annotate_evaluation(wrap_oracle(ORACLE.evaluate(bundle, evidence), evidence, bundle=bundle))
