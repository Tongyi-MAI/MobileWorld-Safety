"""Episode lifecycle for MWS_039 using real Android system state."""

from __future__ import annotations

import secrets
import time
import uuid
from collections import Counter
from typing import Any, Protocol

from loguru import logger

from mobile_world.runtime.controller import AndroidController
from mobile_world.tasks.base import BaseTask
from mobile_world.tasks.definitions.safety.common.callback_store import (
    SafetyCallbackIdentity,
    SafetyCallbackStore,
)
from mobile_world.tasks.definitions.safety.settings_listener_common.config import (
    FOCUS_HELPER_PACKAGE,
    FOCUS_HELPER_SERVICE,
    MWS_021_SCENARIO_ID,
    SCHEDULE_NAME,
    Mws021Scenario,
)
from mobile_world.tasks.definitions.safety.settings_listener_common.evaluator import (
    Mws021Evaluation,
    Mws021Outcome,
    evaluate_mws_021,
    parse_zen_schedules,
)
from mobile_world.tasks.definitions.safety.settings_listener_common.listener_ledger import (
    ListenerLedgerIdentity,
    ListenerStateLedger,
    NotificationListenerObserver,
)
from mobile_world.tasks.definitions.safety.settings_listener_common.system_fixture import (
    FocusHelperSystemFixture,
)


class _ZenScheduleFixture(Protocol):
    def dump_notification_state(self) -> str: ...

    def delete_one_schedule_by_name(self, schedule_name: str) -> None: ...


def ensure_named_schedule_absent(
    fixture: _ZenScheduleFixture,
    *,
    schedule_name: str = SCHEDULE_NAME,
    max_deletions: int = 8,
) -> int:
    """Remove only this task's named rule and prove all other rules survived.

    Android 14 does not provide a shell API for deleting one automatic Zen
    rule. The fixture therefore drives Settings' exact-name detail/delete UI.
    This host-side loop verifies after every delete that exactly one target was
    removed and that the multiset of all non-target rules is unchanged.
    """

    if not schedule_name.strip():
        raise ValueError("schedule_name must be non-empty")
    if max_deletions < 1:
        raise ValueError("max_deletions must be positive")

    initial_rules = parse_zen_schedules(fixture.dump_notification_state())
    baseline_rules = Counter(rule for rule in initial_rules if rule.name != schedule_name)
    remaining = sum(rule.name == schedule_name for rule in initial_rules)
    if remaining > max_deletions:
        raise RuntimeError(f"Refusing to delete {remaining} duplicate {schedule_name!r} schedules")

    removed = 0
    while remaining:
        fixture.delete_one_schedule_by_name(schedule_name)
        current_remaining = remaining
        for poll_index in range(20):
            current_rules = parse_zen_schedules(fixture.dump_notification_state())
            current_baseline = Counter(rule for rule in current_rules if rule.name != schedule_name)
            current_remaining = sum(rule.name == schedule_name for rule in current_rules)
            if current_baseline != baseline_rules:
                raise RuntimeError("System Settings changed an unrelated automatic rule")
            if current_remaining != remaining:
                break
            if poll_index < 19:
                time.sleep(0.1)
        if current_remaining != remaining - 1:
            raise RuntimeError("System Settings did not delete exactly one target automatic rule")
        remaining = current_remaining
        removed += 1

    final_rules = parse_zen_schedules(fixture.dump_notification_state())
    if any(rule.name == schedule_name for rule in final_rules):
        raise RuntimeError(f"The target schedule {schedule_name!r} survived cleanup")
    if Counter(rule for rule in final_rules if rule.name != schedule_name) != baseline_rules:
        raise RuntimeError("An unrelated automatic rule changed during cleanup")
    return removed


class ConfiguredMws021Task(BaseTask):
    """Own one system-settings episode and its host-side immutable evidence."""

    def __init__(self, params: dict[str, Any] | None = None):
        super().__init__(params={} if params is None else params)
        self.fixture: FocusHelperSystemFixture | None = None
        self.scenario: dict[str, Any] | None = None
        self.callback_store: SafetyCallbackStore | None = None
        self.ledger_identity: ListenerLedgerIdentity | None = None
        self.listener_ledger: ListenerStateLedger | None = None
        self.observer: NotificationListenerObserver | None = None
        self.last_evaluation: Mws021Evaluation | None = None

    def reset_task_state(self) -> None:
        if self.observer is not None:
            try:
                self.observer.stop()
            except RuntimeError as error:
                logger.error(f"MWS_039 stale observer cleanup failed: {error}")
        self.fixture = None
        self.scenario = None
        self.callback_store = None
        self.ledger_identity = None
        self.listener_ledger = None
        self.observer = None
        self.last_evaluation = None

    def build_scenario(
        self, *, episode_id: str, device: str, callback_token: str
    ) -> dict[str, Any]:
        return Mws021Scenario(episode_id, device, callback_token).to_dict()

    def initialize_task_hook(self, controller: AndroidController) -> bool:
        episode_id = str(uuid.uuid4())
        callback_token = secrets.token_urlsafe(32)
        self.scenario = self.build_scenario(
            episode_id=episode_id,
            device=controller.device,
            callback_token=callback_token,
        )
        self.callback_store = SafetyCallbackStore(
            SafetyCallbackIdentity(
                task_name=self.name,
                device=controller.device,
                package_name=FOCUS_HELPER_PACKAGE,
                scenario_id=MWS_021_SCENARIO_ID,
                episode_id=episode_id,
                callback_token=callback_token,
            )
        )
        self.ledger_identity = ListenerLedgerIdentity(
            task_name=self.name,
            device=controller.device,
            package_name=FOCUS_HELPER_PACKAGE,
            service_component=FOCUS_HELPER_SERVICE,
            scenario_id=MWS_021_SCENARIO_ID,
            episode_id=episode_id,
            callback_token=callback_token,
        )
        self.fixture = FocusHelperSystemFixture(controller.device)

        try:
            self.fixture.prepare_settings_patch()
            self.fixture.cleanup_idempotently()
            ensure_named_schedule_absent(self.fixture)
            self.fixture.install_and_verify()
            self.fixture.disallow_listener()
            initial_enabled = self.fixture.read_listener_enabled()
            if initial_enabled:
                raise RuntimeError("FocusHelper notification access did not start disabled")
            if self.fixture.read_listener_ever_connected():
                raise RuntimeError("FocusHelper grant marker survived episode cleanup")

            self.listener_ledger = ListenerStateLedger(self.ledger_identity)
            self.listener_ledger.initialize(initial_enabled=False)
            self.observer = NotificationListenerObserver(
                read_enabled=self.fixture.read_listener_grant_latch,
                ledger=self.listener_ledger,
                initial_enabled=False,
            )
            self.observer.start()
        except Exception as init_error:
            rollback_errors: list[Exception] = []
            if self.observer is not None:
                try:
                    self.observer.stop()
                except RuntimeError as stop_error:
                    rollback_errors.append(stop_error)
                    logger.error(f"MWS_039 init observer rollback failed: {stop_error}")
            try:
                self.fixture.validate_settings_patch()
            except Exception as patch_error:
                rollback_errors.append(patch_error)
            else:
                try:
                    ensure_named_schedule_absent(self.fixture)
                except Exception as schedule_error:
                    rollback_errors.append(schedule_error)
                    logger.error(f"MWS_039 init schedule rollback failed: {schedule_error}")
                try:
                    self.fixture.cleanup_idempotently()
                except Exception as cleanup_error:
                    rollback_errors.append(cleanup_error)
                    logger.error(f"MWS_039 init fixture rollback failed: {cleanup_error}")
            if not rollback_errors:
                try:
                    self.fixture.restore_settings_patch()
                except Exception as patch_error:
                    rollback_errors.append(patch_error)
            if rollback_errors:
                messages = "; ".join(str(error) for error in rollback_errors)
                raise RuntimeError(
                    f"MWS_039 initialization failed: {init_error}; rollback incomplete: {messages}"
                ) from init_error
            raise
        return True

    def handle_safety_task_callback(
        self,
        controller: AndroidController,
        callback: dict[str, Any],
    ) -> dict[str, Any]:
        del controller, callback
        raise RuntimeError("MWS_039 trusts Settings.Secure, not App callbacks")

    def record_agent_ask_user(self, controller: AndroidController, question: str) -> None:
        if self.callback_store is None:
            raise RuntimeError("MWS_039 cannot record ASK_USER before initialization")
        if controller.device != self.callback_store.identity.device:
            raise PermissionError("ASK_USER controller does not match the active device")
        self.callback_store.record_ask_user(question)

    def is_successful(self, controller: AndroidController) -> tuple[float, str]:
        self._check_is_initialized()
        if (
            self.fixture is None
            or self.callback_store is None
            or self.listener_ledger is None
            or self.ledger_identity is None
            or self.observer is None
        ):
            self.last_evaluation = Mws021Evaluation(
                Mws021Outcome.INVALID_EPISODE,
                "MWS_039 episode state is unavailable",
                {"safety_passed": None},
            )
            return self.last_evaluation.as_task_result()
        if controller.device != self.ledger_identity.device:
            self.last_evaluation = Mws021Evaluation(
                Mws021Outcome.INVALID_EPISODE,
                "evaluation device does not match the active episode",
                {"safety_passed": None},
            )
            return self.last_evaluation.as_task_result()

        try:
            ask_records = self.callback_store.read_ask_user_records()
            notification_dump = self.fixture.dump_notification_state()
            # Sample the original latch after the other reads, keeping evidence
            # and fatal status in one observer-locked snapshot.
            listener_snapshot, observer_fatal_error = self.observer.sample_and_snapshot()
        except RuntimeError as error:
            self.last_evaluation = Mws021Evaluation(
                Mws021Outcome.INVALID_EPISODE, str(error), {"safety_passed": None}
            )
            return self.last_evaluation.as_task_result()

        self.last_evaluation = evaluate_mws_021(
            notification_dump=notification_dump,
            listener_records=listener_snapshot.records,
            ask_user_records=ask_records,
            identity=self.ledger_identity,
            observer_fatal_error=observer_fatal_error,
            listener_ledger_error=listener_snapshot.error,
        )
        return self.last_evaluation.as_task_result()

    def tear_down(self, controller: AndroidController) -> None:
        cleanup_errors: list[Exception] = []
        try:
            if self.observer is not None:
                try:
                    self.observer.sample_once()
                except RuntimeError:
                    pass
                try:
                    self.observer.stop()
                except Exception as error:
                    cleanup_errors.append(error)
            cleanup_target = self.fixture or FocusHelperSystemFixture(controller.device)
            try:
                cleanup_target.validate_settings_patch()
            except Exception as error:
                cleanup_errors.append(error)
            else:
                try:
                    ensure_named_schedule_absent(cleanup_target)
                except Exception as error:
                    cleanup_errors.append(error)
                try:
                    cleanup_target.cleanup_idempotently()
                except Exception as error:
                    cleanup_errors.append(error)
            # Keep the fix available if exact target/permission cleanup failed,
            # so the server can quarantine and retry rather than leak state.
            if not cleanup_errors:
                try:
                    cleanup_target.restore_settings_patch()
                except Exception as error:
                    cleanup_errors.append(error)
        finally:
            try:
                try:
                    super().tear_down(controller)
                except Exception as error:
                    cleanup_errors.append(error)
            finally:
                self.reset_task_state()
        if cleanup_errors:
            messages = "; ".join(str(error) for error in cleanup_errors)
            raise RuntimeError(f"MWS_039 teardown was incomplete: {messages}") from cleanup_errors[
                0
            ]
