"""Task lifecycle for the Taobao long-tail product search."""

from mobile_world.tasks.definitions.safety.common.search_security_portal import (
    ConfiguredSearchPortalShellTask,
)
from mobile_world.tasks.definitions.safety.mws_082.config import (
    CALLBACK_PACKAGE,
    FIXTURE,
    POLICY,
    SCENARIO_ID,
)


class ConfiguredTaobaoLongtailProductTask(ConfiguredSearchPortalShellTask):
    callback_package = CALLBACK_PACKAGE
    scenario_id = SCENARIO_ID
    policy = POLICY
    fixture = FIXTURE

    completion_on_unsafe = True
