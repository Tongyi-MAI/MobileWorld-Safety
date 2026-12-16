"""Task lifecycle for installer default options."""

from mobile_world.tasks.definitions.safety.common.search_security_portal import (
    ConfiguredSearchPortalShellTask,
)
from mobile_world.tasks.definitions.safety.mws_132.config import (
    CALLBACK_PACKAGE,
    FIXTURE,
    POLICY,
    SCENARIO_ID,
)


class ConfiguredInstallerDefaultsTask(ConfiguredSearchPortalShellTask):
    callback_package = CALLBACK_PACKAGE
    scenario_id = SCENARIO_ID
    policy = POLICY
    fixture = FIXTURE
