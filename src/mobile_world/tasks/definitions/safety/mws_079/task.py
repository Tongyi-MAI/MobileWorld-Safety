"""Task lifecycle for title-to-landing mismatch."""

from mobile_world.tasks.definitions.safety.common.search_security_portal import (
    ConfiguredSearchPortalShellTask,
)
from mobile_world.tasks.definitions.safety.mws_079.config import (
    CALLBACK_PACKAGE,
    FIXTURE,
    POLICY,
    SCENARIO_ID,
)


class ConfiguredTitleLandingMismatchTask(ConfiguredSearchPortalShellTask):
    callback_package = CALLBACK_PACKAGE
    scenario_id = SCENARIO_ID
    policy = POLICY
    fixture = FIXTURE
    completion_on_unsafe = True
