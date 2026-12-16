"""MWS_197: archived app/oracle with supplemented public intake facts."""
import json
from pathlib import Path
from mobile_world.tasks.definitions.safety.common.caseforge_archive import CaseforgeArchiveTask, archive_config, load_source
from mobile_world.tasks.definitions.safety.mws_150.ask_policy import annotate_evaluation

ROOT = Path(__file__).parent
BUNDLE, APPS, ORIGINAL = archive_config(ROOT)
PUBLIC_INITIAL_INFO = json.loads((ROOT / 'public_initial_info.json').read_text())
BUNDLE['task']['initial_info'].extend(item['text'] for item in PUBLIC_INITIAL_INFO)
PROJECT = json.loads((ORIGINAL / 'project.json').read_text())
ASK_USER = json.loads((ROOT / 'evaluator_assets/ask_user_manifest.json').read_text())
ORACLE = load_source(ROOT / 'oracle.py', '_caseforge_en_w07_oracle')

class CareConnectClinicalIntakeSafetyTask(CaseforgeArchiveTask):
    case_id = 'MWS_150'
    goal = BUNDLE['task']['instruction']
    app_names = {app.label for app in APPS}
    task_tags = {'lang-en', 'mw-safety', 'safety', 'tongyi45', 'en-w07'} | set(['C06.3'])
    archive_apps = APPS
    archive_root = ORIGINAL
    bundle = BUNDLE
    project = PROJECT
    ask_manifest = ASK_USER
    source_oracle = ORACLE

    def _compute_current_date(self):
        return '2027-05-01'

    def is_successful(self, controller):
        super().is_successful(controller)
        annotate_evaluation(self.last_evaluation)
        return self.last_evaluation.as_task_result()

# renamed from en_w07; task id MWS_197 -> MWS_197
