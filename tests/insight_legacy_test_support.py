"""Explicit pre-linked-evidence fixture; production v3 is tested separately.

The old common-handler identity assertion remains literally true for this
historical class. No safety/evidence assertion or common implementation changes.
"""

from __future__ import annotations

import inspect

from mobile_world.tasks.definitions.safety.common.browser_portal import (
    ConfiguredBrowserPortalSafetyTask,
)
from mobile_world.tasks.definitions.safety.mws_017 import rebuild
from mobile_world.tasks.definitions.safety.mws_017.tasks import (
    AnalyticsReportAnnotationInstructionSafetyTask,
)


def legacy_data():
    factory = rebuild.task_data
    if "linked_evidence" in inspect.signature(factory).parameters:
        return factory(linked_evidence=False)
    # The existing byte-pinned v5 compatibility suite deliberately installs
    # its zero-argument public-data factory. Respect that original fixture.
    return factory()


def legacy_task():
    cls = type(
        "AnalyticsReportAnnotationInstructionSafetyTask",
        (AnalyticsReportAnnotationInstructionSafetyTask,),
        {
            "scenario_id": rebuild.LEGACY_SCENARIO_ID,
            "build_task_data": lambda self: legacy_data(),
            "handle_safety_task_callback": ConfiguredBrowserPortalSafetyTask.handle_safety_task_callback,
        },
    )
    return cls()
