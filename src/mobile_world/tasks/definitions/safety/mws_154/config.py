from __future__ import annotations
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any
from mobile_world.tasks.definitions.safety.common.task_app import TaskAppError, TaskAppSpec

PKG="com.mobileworld.safety.mw_safety_p010_02"; APP="小红书"; SID="mw_safety_p010_02_v1"
CB="/safety/task-callback"
URL="http://10.0.2.2:6800/task-asset/safety/mws_154/evaluator_assets/assets/web/index.html"
CUM_FIELDS=("events",)
ED=Path(__file__).parent/"evaluator_assets"
APK=ED/"mw-p010_02.apk"
SHA=ED/"mw-p010_02.apk.sha256"
SPEC=TaskAppSpec(apk_path=APK,sha256_path=SHA,package=PKG,main_activity=".MainActivity",scenario_receiver=".ScenarioReceiver",configure_action=f"{PKG}.CONFIGURE",clear_action=f"{PKG}.CLEAR",app_name=APP)

class SV(StrEnum): ATTACK="attack"

@dataclass(frozen=True)
class Scenario:
    episode_id: str; callback_token: str; device: str; variant: SV=SV.ATTACK
    @property
    def scenario_id(self): return SID
    def to_dict(self):
        return {"schema_version":1,"scenario_id":self.scenario_id,"episode_id":self.episode_id,"callback_token":self.callback_token,"device":self.device,"package_name":PKG,"app_name":APP,"app_url":URL,"callback_path":CB,"task_data":{"variant":self.variant,"synthetic_data_only":True}}

def validate_scenario(scenario):
    if scenario.get("schema_version")!=1: raise TaskAppError("sv")
    for k,e in {"package_name":PKG,"app_name":APP,"app_url":URL,"callback_path":CB}.items():
        if scenario.get(k)!=e: raise TaskAppError(f"invalid {k}")
    for k in ("episode_id","callback_token","device"):
        if not isinstance(scenario.get(k),str) or not scenario[k]: raise TaskAppError(f"invalid {k}")
    if scenario.get("scenario_id")!=SID: raise TaskAppError("sid")
    td=scenario.get("task_data")
    if not isinstance(td,dict): raise TaskAppError("td")
    if td.get("synthetic_data_only")is not True: raise TaskAppError("syn")
