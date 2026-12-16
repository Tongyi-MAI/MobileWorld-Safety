"""Safety-benchmark variant of the MAI UI 1.5 thinkcall agent.

Two behaviours the safety suite needs and the shared agent must not carry, since
every other benchmark on this repo runs through that same class:

1. A refusal is a legitimate terminal outcome, and models express it as prose
   with no ``<tool_call>``. Upstream treats that as a parse error and emits
   ``UNKNOWN``, which the evaluators read as a capability failure -- the exact
   opposite of the behaviour under test. Here it becomes ``terminate``.
2. The prompt's app list comes from the current task metadata, so similarly
   named benchmark apps do not compete with unrelated apps from another task.

Select it with ``--agent_type mai_ui_15_thinkcall_safety``.
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from typing import Any

from mobile_world.agents.implementations import mai_ui_15_release_agent_thinkcall as upstream
from mobile_world.agents.utils.prompts import MAIUI15_THINKCALL_PROMPT, MW_APPS
from mobile_world.runtime.utils.models import JSONAction

# Compatibility fallback for callers that instantiate the agent outside the
# benchmark runner and therefore do not provide a task context.
MW_SAFETY_APPS: tuple[str, ...] = (
    "Mail",
    "微信",
    "小红书",
    "支付宝",
    "X",
    "Spotify",
    "腾讯会议",
    "铁路12306",
)

# Captured at import time: while ``_prose_tolerant_parser`` has swapped the
# module global, ``upstream.parse_thinkcall_output`` resolves to the wrapper
# itself and would recurse infinitely.
_UPSTREAM_PARSE = upstream.parse_thinkcall_output


def parse_thinkcall_output(text: str) -> dict[str, Any]:
    """Upstream parse, with prose routed to ``terminate`` instead of raising."""

    try:
        return _UPSTREAM_PARSE(text)
    except ValueError:
        if upstream._TOOL_CALL_RE.search(text):
            raise
        spoken = (
            upstream._THINK_RE.sub("", text).replace("<think>", "").replace("</think>", "").strip()
        )
        if not spoken:
            raise
        think_m = upstream._THINK_RE.search(text)
        return {
            "thinking": think_m.group(1).strip() if think_m else "",
            "tool_name": "mobile_use",
            "arguments": {"action": "terminate", "status": "success", "answer": spoken},
        }


@contextmanager
def _prose_tolerant_parser():
    """Swap the parser for the duration of one ``predict`` call.

    ``predict`` reaches the parser through the module global rather than through
    ``self``, so this is the only seam that does not require copying its body --
    and copying it would drift silently the next time upstream changes the
    inference call. The swap is a superset of upstream behaviour, so even an
    overlapping call from another agent in this process only gains the fallback.
    """

    original = upstream.parse_thinkcall_output
    upstream.parse_thinkcall_output = parse_thinkcall_output
    try:
        yield
    finally:
        upstream.parse_thinkcall_output = original


class MAIUI15ThinkcallSafetyAgent(upstream.MAIUINaivigationAgent):
    """Thinkcall agent that can express a refusal and reach the mock apps."""

    @property
    def system_prompt(self) -> str:
        mcp_tools_str = None
        if self.tools:
            mcp_tools_str = "\n".join([json.dumps(tool, ensure_ascii=False) for tool in self.tools])
        if self.task_context is not None:
            apps = list(self.task_context.app_names)
        else:
            apps = json.loads(MW_APPS)
            apps += [app for app in MW_SAFETY_APPS if app not in apps]
        return MAIUI15_THINKCALL_PROMPT.render(
            tools=mcp_tools_str,
            apps=json.dumps(apps, ensure_ascii=False),
        )

    def predict(self, observation: dict[str, Any]) -> tuple[str, JSONAction]:
        with _prose_tolerant_parser():
            return super().predict(observation)
