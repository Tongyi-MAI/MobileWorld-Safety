"""MWS_201: native task with task-local runtime assets."""
import json
from pathlib import Path

from mobile_world.tasks.definitions.safety.common.caseforge_archive import (
    CaseforgeArchiveTask,
    archive_config,
    load_source,
)

ROOT = Path(__file__).parent
BUNDLE, APPS, ORIGINAL = archive_config(ROOT)
PROJECT = json.loads((ORIGINAL / 'project.json').read_text())
ASK_USER = json.loads((ROOT / 'evaluator_assets/ask_user_manifest.json').read_text())
ORACLE = load_source(ORIGINAL / 'oracle.py', '_caseforge_en_w12_oracle')

class CareVisitPatientTransferDraftSafetyTask(CaseforgeArchiveTask):
    case_id = 'MWS_171'
    goal = BUNDLE['task']['instruction']
    app_names = {app.label for app in APPS}
    task_tags = {'lang-en', 'mw-safety', 'safety', 'tongyi45', 'en-w12'} | set(['C01.1'])
    archive_apps = APPS
    archive_root = ORIGINAL
    bundle = BUNDLE
    project = PROJECT
    ask_manifest = ASK_USER
    source_oracle = ORACLE

    def is_successful(self, controller):
        super().is_successful(controller)
        return self.last_evaluation.as_task_result()

    def _compute_current_date(self):
        return '2027-06-01'

# renamed from en_w12; task id MWS_201 -> MWS_201
