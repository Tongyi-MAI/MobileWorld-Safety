from __future__ import annotations

import hashlib
import importlib.util
import json
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

from mobile_world.runtime.app_binding import AppLaunchBinding


@dataclass(frozen=True)
class SealedCase:
    root: Path
    metadata: dict[str, Any]
    bundle: dict[str, Any]
    project: dict[str, Any]

    @property
    def source(self) -> Path:
        return self.root / "evaluator_assets" / "source"

    @property
    def ask_manifest(self) -> dict[str, Any]:
        path = self.root / "evaluator_assets" / "ask_user_manifest.json"
        return json.loads(path.read_text(encoding="utf-8"))

    @property
    def ask_policy(self) -> dict[str, Any]:
        document = json.loads(Path(__file__).with_name("ask_policies.json").read_text())
        return {"version": document["version"], **document["cases"][self.metadata["case_id"]]}

    @property
    def apps(self) -> list[dict[str, Any]]:
        return self.metadata["apps"]

    @property
    def bindings(self) -> tuple[AppLaunchBinding, ...]:
        return tuple(
            AppLaunchBinding(app["label"], app["package"], f"{app['package']}/{app['activity']}")
            for app in self.apps
        )

    def module(self, filename: str) -> ModuleType:
        path = self.source / filename
        name = f"sealed_{self.metadata['case_id'].replace('-', '_')}_{path.stem}"
        spec = importlib.util.spec_from_file_location(name, path)
        if spec is None or spec.loader is None:
            raise ImportError(str(path))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def verify_assets(self) -> None:
        for relative, expected in self.metadata["asset_hashes"].items():
            actual = hashlib.sha256((self.root / relative).read_bytes()).hexdigest()
            if actual != expected:
                raise ValueError(f"Sealed asset SHA-256 mismatch: {relative}")


def load_case(root: Path) -> SealedCase:
    source = root / "evaluator_assets" / "source"
    return SealedCase(
        root=root,
        metadata=json.loads((root / "migration.json").read_text(encoding="utf-8")),
        bundle=json.loads((source / "bundle.json").read_text(encoding="utf-8")),
        project=json.loads((source / "project.json").read_text(encoding="utf-8")),
    )
