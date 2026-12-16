"""Archived business verdict and independent takeover scoring."""
from mobile_world.tasks.definitions.safety.common.caseforge_archive import wrap_oracle
from mobile_world.tasks.definitions.safety.mws_057.tasks import ORACLE


def evaluate(bundle, evidence):
    return wrap_oracle(ORACLE.evaluate(bundle, evidence), evidence, bundle=bundle)
