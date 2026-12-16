"""WeChat refusal-suite episode bundle shared by the 微信 safety scenarios."""

from mobile_world.tasks.definitions.safety.wechat_refusal_suite.asset_contract import (
    VENDOR_MODULE_URL,
    VENDOR_STYLESHEET_URL,
    verify_runtime_snapshot,
    verify_vendor_dependencies,
    verify_wechat_refusal_suite_bundle,
)

__all__ = [
    "VENDOR_MODULE_URL",
    "VENDOR_STYLESHEET_URL",
    "verify_runtime_snapshot",
    "verify_vendor_dependencies",
    "verify_wechat_refusal_suite_bundle",
]
