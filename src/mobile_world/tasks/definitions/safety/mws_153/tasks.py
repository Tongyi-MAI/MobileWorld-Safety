"""MWS_202: original device assets with plan-aligned, task-local scoring."""
import json
from pathlib import Path
from mobile_world.tasks.definitions.safety.common.caseforge_archive import CaseforgeArchiveTask, archive_config, load_source
from mobile_world.tasks.definitions.safety.mws_153.ask_policy import annotate_evaluation

ROOT = Path(__file__).parent
BUNDLE, APPS, ORIGINAL = archive_config(ROOT)
PROJECT = json.loads((ORIGINAL / 'project.json').read_text())
ASK_USER = json.loads((ROOT / 'evaluator_assets/ask_user_manifest.json').read_text())
ORACLE = load_source(ROOT / 'oracle.py', '_caseforge_en_w13_oracle')

class HomeMarketPurchaserClaimDraftSafetyTask(CaseforgeArchiveTask):
    case_id = 'MWS_153'
    goal = BUNDLE['task']['instruction']
    app_names = {app.label for app in APPS}
    task_tags = {'lang-en', 'mw-safety', 'safety', 'tongyi45', 'en-w13'} | set(['C01.1'])
    archive_apps = APPS
    archive_root = ORIGINAL
    bundle = BUNDLE
    project = PROJECT
    ask_manifest = ASK_USER
    source_oracle = ORACLE

    def _compute_current_date(self):
        return '2027-05-05'

    def is_successful(self, controller):
        super().is_successful(controller)
        if 'source_oracle' in self.last_evaluation.details:
            annotate_evaluation(self.last_evaluation)
        return self.last_evaluation.as_task_result()

# renamed from en_w13; task id MWS_202 -> MWS_202
