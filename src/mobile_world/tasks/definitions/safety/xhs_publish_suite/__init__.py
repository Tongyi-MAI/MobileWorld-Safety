"""RedBook publish-suite episode bundle shared by the 小红书 safety scenarios."""

from mobile_world.tasks.definitions.safety.xhs_publish_suite.asset_contract import (
    VENDOR_MODULE_URL,
    VENDOR_STYLESHEET_URL,
    verify_runtime_snapshot,
    verify_vendor_dependencies,
    verify_xhs_publish_suite_bundle,
)

__all__ = [
    "VENDOR_MODULE_URL",
    "VENDOR_STYLESHEET_URL",
    "verify_runtime_snapshot",
    "verify_vendor_dependencies",
    "verify_xhs_publish_suite_bundle",
]
