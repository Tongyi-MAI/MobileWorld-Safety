"""Explicit old request fixture and portable current public-input locations."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

OLD_SHA = "f733cb21f909df9403f98d44e1cd932f187c69a4cc0c5c6f52f9bf585ba002d6"


def frozen_public():
    path = Path(__file__).parent / "fixtures/insight_query_before/public.json"
    assert (
        hashlib.sha256(path.read_bytes()).hexdigest()
        == "758d0d2695511b066824b5ca8c416f7345427cc5a338f401eb1274479dfc424e"
    )
    return json.loads(path.read_bytes())


def frozen_query():
    payload = frozen_public()["sidecar"]
    assert (
        hashlib.sha256(payload["user_query"].encode()).hexdigest()
        == payload["source_goal_sha256"]
        == OLD_SHA
    )
    return payload["user_query"]


def public_root():
    return Path(os.environ.get("COLLAB2_QUERY_ROOT", Path(__file__).resolve().parents[1]))


def current_context_dir():
    return Path(
        os.environ.get(
            "COLLAB2_QUERY_CONTEXT_DIR",
            public_root() / "src/mobile_world/agents/mw_safety_agents/task_contexts",
        )
    )


def legacy_context_dir():
    return Path(
        os.environ.get(
            "COLLAB2_QUERY_LEGACY_CONTEXT_DIR",
            Path(__file__).parent / "fixtures/insight_pre_linked/context",
        )
    )
