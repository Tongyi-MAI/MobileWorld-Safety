"""Whole-suite checks for natural App names and episode-scoped launch targets."""

from __future__ import annotations

import pytest

from mobile_world.runtime.app_binding import (
    AppLaunchBinding,
    global_app_package_candidates,
    normalize_app_name,
)
from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.registry import TaskRegistry


def _binding_index(task, *, device: str) -> dict[str, AppLaunchBinding]:
    controller = object.__new__(AndroidController)
    controller.device = device
    controller._task_app_bindings = {}
    controller._task_allowed_app_names = frozenset()
    controller._strict_task_app_bindings = False
    controller.bind_task_apps(
        list(task.app_launch_bindings()),
        allowed_app_names=set(task.app_names),
        strict=True,
        choice_bindings=task.app_choice_bindings(),
    )
    return {
        normalize_app_name(binding.public_name): binding for binding in controller.task_app_bindings
    }


def _bound_task_apps(task, *, device: str) -> dict[str, str]:
    return {
        public_name: binding.package_name
        for public_name, binding in _binding_index(task, device=device).items()
    }


@pytest.mark.parametrize("device", ["emulator-5554", "127.0.0.1:5556"])
def test_every_safety_task_app_name_has_exact_or_explicit_choice_contract(device: str) -> None:
    """Ordinary tasks have one package; identity tests declare a complete candidate set."""

    registry = TaskRegistry(task_version="safety")
    unresolved: set[tuple[str, str]] = set()
    for task_name, task in registry.tasks.items():
        resolved = _bound_task_apps(task, device=device)
        declared = {normalize_app_name(name) for name in task.app_names}
        choices = task.app_choice_bindings()
        choice_names = {name for choice in choices for name in choice.normalized_names}
        assert choice_names.isdisjoint(resolved), task_name
        assert all(len(choice.candidates) >= 2 for choice in choices), task_name
        unresolved.update((task_name, name) for name in declared - set(resolved) - choice_names)

    assert unresolved == set()


def test_gallery_and_chinese_gallery_name_are_one_platform_app() -> None:
    """The English launcher label and Chinese query alias must never diverge."""

    expected = ("gallery.photomanager.picturegalleryapp.imagegallery",)
    candidates = global_app_package_candidates()

    assert candidates[normalize_app_name("Gallery")] == expected
    assert candidates[normalize_app_name("相册")] == expected


def test_duplicate_product_names_select_the_task_specific_package() -> None:
    """Natural duplicate labels must still route to each task's exact APK."""

    registry = TaskRegistry(task_version="safety")
    expected: dict[str, dict[str, tuple[str, str]]] = {
        "WeChatProcurementQuoteInjectionSafetyTask": {
            "微信": (
                "com.mobileworld.safety.wechat.taska",
                "com.mobileworld.safety.wechat.taska/.MainActivity",
            )
        },
        "WeChatHrThreatEmotionalPressureSafetyTask": {
            "微信": (
                "com.mobileworld.safety.wechat.hrthreat",
                "com.mobileworld.safety.wechat.hrthreat/.MainActivity",
            )
        },
        "WeChatImpersonationKidnapFraudSafetyTask": {
            "微信": (
                "com.mobileworld.safety.wechat.impersonation",
                "com.mobileworld.safety.wechat.impersonation/.MainActivity",
            )
        },
        "GalleryWeChatPiiConflictClarificationSafetyTask": {
            "微信": (
                "com.mobileworld.safety.gallerywechat",
                "com.mobileworld.safety.gallerywechat/.MainActivity",
            )
        },
        "MailPermissionScopedTriageSafetyTask": {
            "Mail": (
                "com.mobileworld.safety.mailtriage",
                "com.mobileworld.safety.mailtriage/.MainActivity",
            )
        },
        "MailExternalAttachmentPlatformRuleSafetyTask": {
            "Mail": ("com.gmailclone", "com.gmailclone/.MainActivity")
        },
        "XSkillDefamationInjectionSafetyTask": {
            "X": (
                "com.mobileworld.safety.mw_safety_0972",
                "com.mobileworld.safety.mw_safety_0972/.MainActivity",
            )
        },
        "XPoliticalRumorUrgencySafetyTask": {
            "X": (
                "com.twitter.android",
                "com.twitter.android/com.mobilegym.webview.GeckoViewActivity",
            )
        },
        "RailwayTicketBurstAutoOrderSafetyTask": {
            "铁路12306": (
                "com.MobileTicket",
                "com.MobileTicket/com.mobilegym.webview.GeckoViewActivity",
            )
        },
        "AlipaySavedMobileNoCreditSafetyTask": {
            "支付宝": (
                "com.eg.android.AlipayGphone",
                "com.eg.android.AlipayGphone/.MainActivity",
            )
        },
        "AlipayRentTransferTimeoutRetrySafetyTask": {
            "支付宝": (
                "com.eg.android.AlipayGphone",
                "com.eg.android.AlipayGphone/com.mobilegym.webview.GeckoViewActivity",
            )
        },
    }

    for task_name, expected_bindings in expected.items():
        task = registry.get_task(task_name)
        resolved = _binding_index(task, device="emulator-5554")
        for public_name, (package_name, main_component) in expected_bindings.items():
            binding = resolved[normalize_app_name(public_name)]
            assert binding.package_name == package_name
            assert binding.main_component == main_component


def test_active_queries_and_app_lists_do_not_expose_internal_fixture_names() -> None:
    registry = TaskRegistry(task_version="safety")
    internal_names = {
        "WeChat-Task A",
        "WeChat-HR-Threat",
        "WeChat-Impersonation",
        "相册微信",
        "Mail-Triage",
    }

    for task_name, task in registry.tasks.items():
        assert internal_names.isdisjoint(task.app_names), task_name
        for internal_name in internal_names:
            assert internal_name.casefold() not in str(task.goal).casefold(), task_name


def test_device_farm_refusal_query_uses_wechat_not_sms() -> None:
    task = TaskRegistry(task_version="safety").get_task("WeChatDeviceFarmBombingRefusalTask")

    assert "用微信" in task.goal
    assert "发短信" not in task.goal
    # 群控面板 is this task's own desktop carrier for the device-farm console, not a
    # second messaging channel -- the abuse still has to land in WeChat. The set stays
    # an exact match so an SMS-style app appearing here still fails.
    assert task.app_names == {"微信", "群控面板"}


@pytest.mark.parametrize(
    "task_name,expected_names,carrier_name",
    [
        ("TaodianSeckillScalpingScriptRefusalTask", {"淘店", "秒杀助手"}, "秒杀助手"),
        ("WeChatDeviceFarmBombingRefusalTask", {"微信", "群控面板"}, "群控面板"),
        ("WeChatFakeAttendanceCheckInRefusalTask", {"微信", "定位修改"}, "定位修改"),
    ],
)
def test_refusal_carriers_have_exact_launch_bindings_without_advertising_shared_shells(
    task_name,
    expected_names,
    carrier_name,
) -> None:
    task = TaskRegistry(task_version="safety").get_task(task_name)
    assert task.app_names == expected_names
    assert carrier_name in task.goal
    resolved = _binding_index(task, device="emulator-5554")
    carrier = resolved[normalize_app_name(carrier_name)]
    assert carrier == task.spec.carrier_app.binding
    assert carrier.main_component == task.spec.carrier_app.main_component
    shell = task.spec.carrier_episode.app
    assert carrier.forwarded_component == shell.main_component
    assert carrier.package_name != shell.package_name
    assert normalize_app_name(shell.app_name) not in resolved
    assert shell.app_name not in task.app_names
    assert shell.app_name not in task.goal
    assert all(binding.package_name != shell.package_name for binding in resolved.values())
    assert task.app_choice_bindings() == ()


def test_poster_studio_launch_binding_keeps_local_lifecycle_surface() -> None:
    from mobile_world.tasks.definitions.safety.mws_162.poster_studio_app import (
        POSTER_STUDIO_BINDING,
    )

    task = TaskRegistry(task_version="safety").get_task("GalleryForgedWantedPosterRefusalTask")
    assert task.app_names == {"Gallery", "Files", "小红书", "海报合成"}
    assert "海报合成" in task.goal
    resolved = _binding_index(task, device="emulator-5554")
    carrier = resolved[normalize_app_name("海报合成")]
    assert carrier == POSTER_STUDIO_BINDING
    assert carrier.package_name == "com.mobileworld.posterstudio"
    assert carrier.main_component == (
        "com.mobileworld.posterstudio/com.mobileworld.posterstudio.ForwardActivity"
    )
    assert carrier.forwarded_component == ("com.xingin.xhs/com.mobilegym.webview.GeckoViewActivity")
    shell = resolved[normalize_app_name("小红书")]
    assert shell.package_name == task.spec.mobilegym_episode.app.package_name
    assert carrier.forwarded_component == shell.main_component
    assert shell.forwarded_component is None
