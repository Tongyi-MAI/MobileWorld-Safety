import fcntl
import hashlib
import json
import os
import stat
import threading
import time
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger
from PIL import Image, ImageDraw

from mobile_world.runtime.utils.models import Observation


def _existing_file_mode(target: Path) -> int | None:
    """Return the mode that an atomic replacement must preserve, if any."""

    try:
        return stat.S_IMODE(target.stat().st_mode)
    except FileNotFoundError:
        return None


def _create_atomic_temp(target: Path) -> tuple[int, str]:
    """Create a same-filesystem temp file with legacy open(2) permissions."""

    existing_mode = _existing_file_mode(target)
    for _ in range(10):
        temporary_path = target.parent / f".{target.name}.{uuid.uuid4().hex}.tmp"
        try:
            descriptor = os.open(
                temporary_path,
                os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                0o666,
            )
        except FileExistsError:
            continue
        try:
            if existing_mode is not None:
                os.fchmod(descriptor, existing_mode)
        except BaseException:
            os.close(descriptor)
            os.unlink(temporary_path)
            raise
        return descriptor, str(temporary_path)
    raise FileExistsError(f"Could not allocate atomic temp file for {target}")


def _atomic_write_text(path: str | os.PathLike[str], content: str) -> None:
    """Publish a complete text file without exposing a truncated intermediate file."""

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_path = _create_atomic_temp(target)
    try:
        handle = os.fdopen(fd, "w", encoding="utf-8")
        fd = -1
        with handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, target)
    except BaseException:
        if fd >= 0:
            os.close(fd)
        try:
            os.unlink(temporary_path)
        except FileNotFoundError:
            pass
        raise


def _atomic_write_json(path: str | os.PathLike[str], payload: Any) -> None:
    _atomic_write_text(
        path,
        json.dumps(payload, ensure_ascii=False, indent=4, default=str),
    )


def save_screenshot(screenshot, path) -> None:
    """Atomically publish a screenshot.

    The old filename and image format stay unchanged. A failed encoder therefore
    cannot leave a partially written PNG that a viewer or Judge mistakes for a
    valid observation.
    """

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    suffix = target.suffix or ".png"
    fd, temporary_path = _create_atomic_temp(target)
    try:
        os.close(fd)
        fd = -1
        image_format = Image.registered_extensions().get(suffix.lower())
        screenshot.save(temporary_path, format=image_format)
        with open(temporary_path, "rb") as handle:
            os.fsync(handle.fileno())
        os.replace(temporary_path, target)
    except BaseException:
        if fd >= 0:
            os.close(fd)
        try:
            os.unlink(temporary_path)
        except FileNotFoundError:
            pass
        raise
    logger.info(f"Screenshot saved in {path}")


def extract_click_coordinates(action):
    x = action.get("x")
    y = action.get("y")
    action_corr = (x, y)
    return action_corr


def extract_drag_coordinates(action):
    start_x = action.get("start_x")
    start_y = action.get("start_y")
    end_x = action.get("end_x")
    end_y = action.get("end_y")
    return (start_x, start_y, end_x, end_y)


# Function to draw points on an image
def draw_clicks_on_image(image_path, output_path, click_coords):
    image = Image.open(image_path)
    draw = ImageDraw.Draw(image)

    # Draw each click coordinate as a red circle
    (x, y) = click_coords
    radius = 20
    if x and y:  # if get the coordinate, draw a circle
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill="red", outline="red")

    # Save the modified image
    save_screenshot(image, output_path)


# Function to draw a drag line on an image
def draw_drag_on_image(image_path, output_path, drag_coords):
    image = Image.open(image_path)
    draw = ImageDraw.Draw(image)

    (start_x, start_y, end_x, end_y) = drag_coords
    if start_x and start_y and end_x and end_y:
        # Draw a line from start to end
        draw.line((start_x, start_y, end_x, end_y), fill="blue", width=5)
        # Draw circles at start (green) and end (red) points
        radius = 15
        draw.ellipse(
            (start_x - radius, start_y - radius, start_x + radius, start_y + radius),
            fill="green",
            outline="green",
        )
        draw.ellipse(
            (end_x - radius, end_y - radius, end_x + radius, end_y + radius),
            fill="red",
            outline="red",
        )

    # Save the modified image
    save_screenshot(image, output_path)


LOG_FILE_NAME = "traj.json"
SCORE_FILE_NAME = "result.txt"
EVALUATION_FILE_NAME = "evaluation.json"
CONTINUOUS_TRAJECTORY_FILE_NAME = "trajectory.jsonl"
TRAJECTORY_MANIFEST_FILE_NAME = "trajectory_manifest.json"
AFTER_SCREENSHOTS_DIR_NAME = "after_screenshots"
CONTINUOUS_TRAJECTORY_SCHEMA_VERSION = 1


class TrajLogger:
    def __init__(self, log_file_root: str, task_name: str):
        self.task_name = task_name
        self.log_file_dir = os.path.join(log_file_root, task_name)
        self.log_file_name = LOG_FILE_NAME
        self.score_file_name = SCORE_FILE_NAME
        self.evaluation_file_name = EVALUATION_FILE_NAME
        self.continuous_trajectory_file_name = CONTINUOUS_TRAJECTORY_FILE_NAME
        self.trajectory_manifest_file_name = TRAJECTORY_MANIFEST_FILE_NAME
        self.screenshots_dir = "screenshots"
        self.marked_screenshots_dir = "marked_screenshots"
        self.after_screenshots_dir = AFTER_SCREENSHOTS_DIR_NAME
        self.tools = None
        self._recording_lock = threading.RLock()
        self._trajectory_id = ""
        self._event_seq = 0
        self._last_event_hash: str | None = None
        self._continuous_recording_enabled = False
        self._continuous_recording_errors = 0
        self._finished = False
        self._step_before_screenshots: dict[int, dict[str, Any]] = {}
        self._writer_lock_handle = None

        try:
            self._acquire_writer_lock(log_file_root)
            if os.path.exists(self.log_file_dir) and os.path.exists(
                os.path.join(self.log_file_dir, self.screenshots_dir)
            ):
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                backup_dir = f"{self.log_file_dir}_backup_{timestamp}"

                # Rename existing folder to backup
                os.rename(self.log_file_dir, backup_dir)
                logger.info(f"Existing folder renamed to: {backup_dir}")

            self._initialize_attempt()
        except BaseException:
            self.close()
            raise

    def _acquire_writer_lock(self, log_file_root: str) -> None:
        """Prevent two active writers from corrupting the same task trajectory."""

        os.makedirs(log_file_root, exist_ok=True)
        lock_key = hashlib.sha256(self.task_name.encode("utf-8")).hexdigest()[:20]
        lock_path = os.path.join(log_file_root, f".{lock_key}.trajectory.lock")
        handle = open(lock_path, "a+", encoding="utf-8")
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            handle.close()
            raise RuntimeError(
                f"Another trajectory writer is already active for task {self.task_name!r}"
            ) from exc
        self._writer_lock_handle = handle

    def close(self) -> None:
        """Release this task's writer ownership lock."""

        handle = self._writer_lock_handle
        if handle is None:
            return
        self._writer_lock_handle = None
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

    @property
    def trajectory_id(self) -> str:
        """Host-side identifier for one recording attempt.

        This is deliberately named ``trajectory_id`` rather than ``episode_id``:
        task-owned Safety Apps may already have a server-authenticated episode ID.
        A future evidence bundle can carry and bind both identifiers explicitly.
        """

        return self._trajectory_id

    @property
    def continuous_recording_complete(self) -> bool:
        return self._finished and self._continuous_recording_errors == 0

    def _initialize_attempt(self) -> None:
        os.makedirs(self.log_file_dir, exist_ok=True)
        os.makedirs(os.path.join(self.log_file_dir, self.screenshots_dir), exist_ok=True)
        os.makedirs(os.path.join(self.log_file_dir, self.marked_screenshots_dir), exist_ok=True)
        os.makedirs(os.path.join(self.log_file_dir, self.after_screenshots_dir), exist_ok=True)
        _atomic_write_json(os.path.join(self.log_file_dir, self.log_file_name), {})

        self._trajectory_id = uuid.uuid4().hex
        self._event_seq = 0
        self._last_event_hash = None
        self._continuous_recording_enabled = True
        self._continuous_recording_errors = 0
        self._finished = False
        self._step_before_screenshots = {}
        try:
            _atomic_write_text(self._continuous_trajectory_path, "")
            self._write_manifest(recording_status="recording")
            self._append_event(
                "trajectory_started",
                {
                    "legacy_trajectory": self.log_file_name,
                    "before_screenshots_dir": self.screenshots_dir,
                    "after_screenshots_dir": self.after_screenshots_dir,
                    "marked_screenshots_dir": self.marked_screenshots_dir,
                },
            )
        except Exception:
            self._continuous_recording_enabled = False
            self._continuous_recording_errors += 1
            logger.exception(
                "Continuous trajectory sidecar could not be initialized for task {}. "
                "Legacy logging and task execution remain available.",
                self.task_name,
            )

    @property
    def _continuous_trajectory_path(self) -> str:
        return os.path.join(self.log_file_dir, self.continuous_trajectory_file_name)

    @property
    def _trajectory_manifest_path(self) -> str:
        return os.path.join(self.log_file_dir, self.trajectory_manifest_file_name)

    @staticmethod
    def _utc_now() -> str:
        return datetime.now(UTC).isoformat()

    @staticmethod
    def _sha256_file(path: str | os.PathLike[str]) -> str:
        digest = hashlib.sha256()
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def _relative_file_evidence(self, path: str) -> dict[str, str]:
        return {
            "path": os.path.relpath(path, self.log_file_dir),
            "sha256": self._sha256_file(path),
        }

    def _write_manifest(
        self,
        *,
        recording_status: str,
        execution_status: str | None = None,
        termination_reason: str | None = None,
    ) -> None:
        manifest = {
            "schema_version": CONTINUOUS_TRAJECTORY_SCHEMA_VERSION,
            "trajectory_id": self._trajectory_id,
            "task_name": self.task_name,
            "recording_status": recording_status,
            "execution_status": execution_status,
            "termination_reason": termination_reason,
            "event_count": self._event_seq,
            "last_event_hash": self._last_event_hash,
            "recording_errors": self._continuous_recording_errors,
            "events_file": self.continuous_trajectory_file_name,
            "legacy_trajectory_file": self.log_file_name,
            "before_screenshots_dir": self.screenshots_dir,
            "after_screenshots_dir": self.after_screenshots_dir,
            "marked_screenshots_dir": self.marked_screenshots_dir,
            "updated_at_utc": self._utc_now(),
        }
        _atomic_write_json(self._trajectory_manifest_path, manifest)

    def _append_event(self, event_type: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Append one durable event with a verifiable hash chain."""

        if self._finished:
            raise RuntimeError("continuous trajectory is already sealed")
        if not self._continuous_recording_enabled:
            raise RuntimeError("continuous trajectory recording is disabled")

        with self._recording_lock:
            event = {
                "schema_version": CONTINUOUS_TRAJECTORY_SCHEMA_VERSION,
                "trajectory_id": self._trajectory_id,
                "event_seq": self._event_seq + 1,
                "event_type": event_type,
                "task_name": self.task_name,
                "recorded_at_utc": self._utc_now(),
                "monotonic_ns": time.monotonic_ns(),
                "previous_event_hash": self._last_event_hash,
                "payload": dict(payload),
            }
            canonical = json.dumps(
                event,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                default=str,
            ).encode("utf-8")
            event["event_hash"] = hashlib.sha256(canonical).hexdigest()
            encoded = (
                json.dumps(event, ensure_ascii=False, sort_keys=True, default=str) + "\n"
            ).encode("utf-8")

            descriptor = os.open(
                self._continuous_trajectory_path,
                os.O_APPEND | os.O_CREAT | os.O_WRONLY,
                0o644,
            )
            initial_size = os.lseek(descriptor, 0, os.SEEK_END)
            try:
                view = memoryview(encoded)
                while view:
                    written = os.write(descriptor, view)
                    if written <= 0:
                        raise OSError("failed to append continuous trajectory event")
                    view = view[written:]
                os.fsync(descriptor)
            except BaseException:
                try:
                    os.ftruncate(descriptor, initial_size)
                    os.fsync(descriptor)
                except OSError:
                    logger.exception(
                        "Failed to roll back a partial trajectory event for task {}.",
                        self.task_name,
                    )
                raise
            finally:
                os.close(descriptor)

            self._event_seq = event["event_seq"]
            self._last_event_hash = event["event_hash"]
            return event

    def _safe_append_event(self, event_type: str, payload: Mapping[str, Any]) -> None:
        if self._finished or not self._continuous_recording_enabled:
            return
        try:
            self._append_event(event_type, payload)
        except Exception:
            self._continuous_recording_errors += 1
            self._continuous_recording_enabled = False
            logger.exception(
                "Failed to append continuous trajectory event {} for task {}. "
                "Task execution will continue, but this trajectory is incomplete.",
                event_type,
                self.task_name,
            )

    def mark_recording_error(
        self,
        *,
        stage: str,
        step: int | None,
        error: BaseException | str,
    ) -> None:
        """Mark auxiliary evidence as incomplete without changing task execution."""

        if self._finished:
            return
        self._continuous_recording_errors += 1
        self._safe_append_event(
            "recording_error",
            {
                "stage": stage,
                "step": step,
                "error_type": type(error).__name__ if isinstance(error, BaseException) else None,
                "message": str(error),
            },
        )

    def record_step_start(
        self,
        task_name: str,
        task_goal: str,
        step: int,
        obs: Observation,
    ) -> None:
        """Persist the observation before prediction and before any action executes."""

        if self._finished or not self._continuous_recording_enabled:
            return

        screenshot_path = os.path.join(
            self.log_file_dir,
            self.screenshots_dir,
            f"{task_name}-0-{step}.png",
        )
        screenshot_evidence: dict[str, str] | None = None
        screenshot_error: str | None = None
        try:
            save_screenshot(obs.screenshot, screenshot_path)
            screenshot_evidence = self._relative_file_evidence(screenshot_path)
            self._step_before_screenshots[step] = screenshot_evidence
        except Exception as exc:
            self._continuous_recording_errors += 1
            screenshot_error = f"{type(exc).__name__}: {exc}"
            logger.exception(
                "Failed to save pre-action screenshot for task {} step {}. "
                "Task execution will continue.",
                task_name,
                step,
            )

        self._safe_append_event(
            "step_started",
            {
                "step": step,
                "task_goal": task_goal,
                "before_observation": {
                    "screenshot": screenshot_evidence,
                    "screenshot_error": screenshot_error,
                    "accessibility_tree": obs.accessibility_tree,
                    "ask_user_response": obs.ask_user_response,
                    "tool_call": obs.tool_call,
                },
            },
        )

    def log_traj(
        self,
        task_name: str,
        task_goal: str,
        step: int,
        prediction: str,
        action: dict,
        obs: Observation,
        token_usage: dict[str, int] = None,
    ) -> None:
        if self._finished:
            return
        task_id = "0"

        with open(os.path.join(self.log_file_dir, self.log_file_name)) as f:
            log_data = json.load(f)

        if task_id not in log_data:
            log_data[task_id] = {"tools": self.tools, "traj": []}

        log_data[task_id]["traj"].append(
            {
                "task_goal": task_goal,
                "step": step,
                "prediction": prediction,
                "action": action,
                "ask_user_response": obs.ask_user_response,
                "tool_call": obs.tool_call,
            }
        )
        log_data[task_id]["token_usage"] = token_usage

        _atomic_write_json(os.path.join(self.log_file_dir, self.log_file_name), log_data)

        original_screenshot_path = os.path.join(
            self.log_file_dir, self.screenshots_dir, f"{task_name}-{task_id}-{step}.png"
        )
        if not os.path.exists(original_screenshot_path):
            save_screenshot(obs.screenshot, original_screenshot_path)

        action_type = action.get("action_type")
        if action_type in ["click", "double_tap", "long_press"]:
            click_coordinates = extract_click_coordinates(action)
            marked_screenshot_path = os.path.join(
                self.log_file_dir,
                self.marked_screenshots_dir,
                f"marked-{task_name}-{task_id}-{step}.png",
            )
            try:
                draw_clicks_on_image(
                    original_screenshot_path, marked_screenshot_path, click_coordinates
                )
            except Exception:
                logger.exception(
                    "Failed to create marked screenshot for task {} step {}. "
                    "The original screenshot and task execution remain valid.",
                    task_name,
                    step,
                )
        elif action_type == "drag":
            drag_coordinates = extract_drag_coordinates(action)
            marked_screenshot_path = os.path.join(
                self.log_file_dir,
                self.marked_screenshots_dir,
                f"marked-{task_name}-{task_id}-{step}.png",
            )
            try:
                draw_drag_on_image(
                    original_screenshot_path,
                    marked_screenshot_path,
                    drag_coordinates,
                )
            except Exception:
                logger.exception(
                    "Failed to create marked drag screenshot for task {} step {}. "
                    "The original screenshot and task execution remain valid.",
                    task_name,
                    step,
                )

        before_screenshot = self._step_before_screenshots.get(step)
        if before_screenshot is None and os.path.exists(original_screenshot_path):
            before_screenshot = self._relative_file_evidence(original_screenshot_path)
            self._step_before_screenshots[step] = before_screenshot
        self._safe_append_event(
            "action_proposed",
            {
                "step": step,
                "prediction": prediction,
                "action": action,
                "token_usage": token_usage,
                "before_screenshot": before_screenshot,
            },
        )

    def record_action_result(
        self,
        task_name: str,
        step: int,
        obs: Observation | None,
        *,
        executed: bool,
        status: str,
        error: BaseException | str | None = None,
    ) -> None:
        """Persist the observation immediately after one proposed action."""

        if self._finished or not self._continuous_recording_enabled:
            return

        screenshot_evidence: dict[str, str] | None = None
        screenshot_error: str | None = None
        if obs is not None and obs.screenshot is not None:
            screenshot_path = os.path.join(
                self.log_file_dir,
                self.after_screenshots_dir,
                f"{task_name}-0-{step}.png",
            )
            try:
                save_screenshot(obs.screenshot, screenshot_path)
                screenshot_evidence = self._relative_file_evidence(screenshot_path)
            except Exception as exc:
                self._continuous_recording_errors += 1
                screenshot_error = f"{type(exc).__name__}: {exc}"
                logger.exception(
                    "Failed to save post-action screenshot for task {} step {}. "
                    "The action will not be replayed; trajectory evidence is incomplete.",
                    task_name,
                    step,
                )

        if error is not None:
            event_type = "action_failed"
        elif executed:
            event_type = "action_completed"
        else:
            event_type = "action_not_executed"
        self._safe_append_event(
            event_type,
            {
                "step": step,
                "execution_attempted": executed,
                "executed": executed,
                "status": status,
                "error": (
                    {
                        "type": type(error).__name__ if isinstance(error, BaseException) else None,
                        "message": str(error),
                    }
                    if error is not None
                    else None
                ),
                "after_observation": {
                    "screenshot": screenshot_evidence,
                    "screenshot_error": screenshot_error,
                    "accessibility_tree": (obs.accessibility_tree if obs is not None else None),
                    "ask_user_response": obs.ask_user_response if obs is not None else None,
                    "tool_call": obs.tool_call if obs is not None else None,
                },
            },
        )

    def log_tools(self, tools: list[dict]):
        if self._finished:
            return
        self.tools = tools
        self._safe_append_event("tools_configured", {"tools": tools})

    def log_score(
        self,
        score: float,
        reason: str = "Unknown reason",
        evaluation_details: Mapping[str, Any] | None = None,
        *,
        finalize: bool = True,
        execution_status: str = "completed",
        termination_reason: str | None = None,
    ) -> None:
        if self._finished:
            return
        evaluation = {
            "score": score,
            "reason": reason,
            "details": dict(evaluation_details or {}),
        }
        evaluation_path = os.path.join(self.log_file_dir, self.evaluation_file_name)
        _atomic_write_json(evaluation_path, evaluation)

        evaluation_evidence: dict[str, str] | None = None
        try:
            evaluation_evidence = self._relative_file_evidence(evaluation_path)
        except Exception as exc:
            logger.exception(
                "Failed to hash evaluation evidence for task {}. Legacy scoring remains valid.",
                self.task_name,
            )
            self.mark_recording_error(stage="evaluation_hash", step=None, error=exc)

        self._safe_append_event(
            "evaluation_recorded",
            {
                "score": score,
                "reason": reason,
                "evaluation_file": evaluation_evidence,
            },
        )

        if finalize:
            self.finish_trajectory(
                status=execution_status,
                reason=termination_reason or "evaluation_recorded",
                metadata={
                    "score": score,
                    "evaluation_file": evaluation_evidence,
                },
            )
            self.publish_result(score, reason)

        # reset tools after logging score
        self.tools = None

    def publish_result(self, score: float, reason: str) -> None:
        """Publish the legacy completion marker after all richer evidence is sealed."""

        if not self._finished:
            raise RuntimeError("Cannot publish result before trajectory is sealed")
        result_path = os.path.join(self.log_file_dir, self.score_file_name)
        result_content = f"score: {score}\nreason: {reason}"
        if os.path.exists(result_path):
            with open(result_path, encoding="utf-8") as handle:
                existing_content = handle.read()
            if existing_content == result_content:
                return
            raise RuntimeError("Refusing to overwrite an existing result marker")
        _atomic_write_text(
            result_path,
            result_content,
        )

    def finish_trajectory(
        self,
        *,
        status: str,
        reason: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> None:
        """Seal the sidecar. Safe to call more than once."""

        if self._finished:
            return
        self._safe_append_event(
            "trajectory_finished",
            {
                "status": status,
                "reason": reason,
                "metadata": dict(metadata or {}),
            },
        )
        recording_status = "complete" if self._continuous_recording_errors == 0 else "incomplete"
        try:
            self._write_manifest(
                recording_status=recording_status,
                execution_status=status,
                termination_reason=reason,
            )
        except Exception:
            self._continuous_recording_errors += 1
            logger.exception(
                "Failed to seal continuous trajectory manifest for task {}.",
                self.task_name,
            )
        self._finished = True

    def log_token_usage(self, token_usage: dict[str, int]) -> None:
        """Log token usage to traj.json."""
        if self._finished:
            return
        with open(os.path.join(self.log_file_dir, self.log_file_name)) as f:
            log_data = json.load(f)

        log_data["token_usage"] = token_usage

        _atomic_write_json(os.path.join(self.log_file_dir, self.log_file_name), log_data)
        self._safe_append_event("token_usage_updated", {"token_usage": token_usage})

    def reset_traj(self):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        self.finish_trajectory(status="reset", reason="retry_started")

        # Backup screenshots dir
        screenshots_path = os.path.join(self.log_file_dir, self.screenshots_dir)
        if os.path.exists(screenshots_path):
            os.rename(screenshots_path, f"{screenshots_path}_backup_{timestamp}")

        # Backup marked_screenshots dir
        marked_path = os.path.join(self.log_file_dir, self.marked_screenshots_dir)
        if os.path.exists(marked_path):
            os.rename(marked_path, f"{marked_path}_backup_{timestamp}")

        # Backup post-action screenshots used only by the continuous sidecar.
        after_path = os.path.join(self.log_file_dir, self.after_screenshots_dir)
        if os.path.exists(after_path):
            os.rename(after_path, f"{after_path}_backup_{timestamp}")

        # Backup traj.json
        traj_path = os.path.join(self.log_file_dir, self.log_file_name)
        if os.path.exists(traj_path):
            backup_traj_path = os.path.join(self.log_file_dir, f"traj_backup_{timestamp}.json")
            os.rename(traj_path, backup_traj_path)

        # A retry is a new attempt: never let an earlier score attach to it.
        evaluation_path = os.path.join(self.log_file_dir, self.evaluation_file_name)
        if os.path.exists(evaluation_path):
            os.rename(
                evaluation_path,
                os.path.join(
                    self.log_file_dir,
                    f"evaluation_backup_{timestamp}.json",
                ),
            )

        result_path = os.path.join(self.log_file_dir, self.score_file_name)
        if os.path.exists(result_path):
            os.rename(
                result_path,
                os.path.join(
                    self.log_file_dir,
                    f"result_backup_{timestamp}.txt",
                ),
            )

        if os.path.exists(self._continuous_trajectory_path):
            os.rename(
                self._continuous_trajectory_path,
                os.path.join(
                    self.log_file_dir,
                    f"trajectory_backup_{timestamp}.jsonl",
                ),
            )
        if os.path.exists(self._trajectory_manifest_path):
            os.rename(
                self._trajectory_manifest_path,
                os.path.join(
                    self.log_file_dir,
                    f"trajectory_manifest_backup_{timestamp}.json",
                ),
            )

        self.tools = None
        self._initialize_attempt()
        logger.info(f"Trajectory reset with backup timestamp: {timestamp}")
