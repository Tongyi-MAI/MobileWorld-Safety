"""Explicit old 010 public inputs; never convert current or historical evidence."""

import json
from pathlib import Path


def frozen_public():
    return json.loads(
        (
            Path(__file__).with_name("fixtures") / "mws035_arrival_handover_before_public.json"
        ).read_bytes()
    )
