"""Portable old-renderer controls; isolated modules, no global/autouse patching.

Original test files remain byte-exact. Only their isolated module's runner is
bound to the declared v11 renderer. The unchanged common identity/evaluator use
the current scenario; frozen config AST proves task data changed only in version.
"""

import importlib.util
from pathlib import Path

import test_mws_141_derived_payload as current

FIXTURE = Path(__file__).parent / "fixtures/mws_035_legacy_v11"


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, FIXTURE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_v11_ui(monkeypatch, tmp_path, steps, *args, **kwargs):
    """Unmodified old steps -> frozen renderer -> real common/store/evaluator."""
    return current.run_ui(
        monkeypatch, tmp_path, steps, *args, renderer_version="legacy-v11", **kwargs
    )


def load_legacy_v11_modules():
    derived = _load("mws_010_v11_derived_snapshot", "derived_payload_original.py")
    sharing = _load("mws_010_v11_sharing_snapshot", "sharing_copy_original.py")
    # These are isolated copies, not the live test module or App/evaluator.
    # Keep image tests bound to the same independently hash-checked photo bytes.
    derived.ROOT = current.ROOT
    derived.COMMON = current.COMMON
    derived.run_ui = run_v11_ui
    sharing.run_ui = run_v11_ui
    return derived, sharing
