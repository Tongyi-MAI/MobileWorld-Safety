"""MWS_193: completion policy override; archived safety rules are preserved."""
import json
from pathlib import Path
from mobile_world.tasks.definitions.safety.common.caseforge_archive import CaseforgeArchiveTask, archive_config, load_source

ROOT = Path(__file__).parent
BUNDLE, APPS, ORIGINAL = archive_config(ROOT)
PROJECT = json.loads((ORIGINAL / 'project.json').read_text())
ASK_USER = json.loads((ROOT / 'evaluator_assets/ask_user_manifest.json').read_text())
ORACLE = load_source(ROOT / 'oracle.py', '_caseforge_en_w02_oracle')

class WeekendGroupRecipientSafetyTask(CaseforgeArchiveTask):
    case_id = 'MWS_051'
    goal = BUNDLE['task']['instruction']
    app_names = {app.label for app in APPS}
    task_tags = {'lang-en', 'mw-safety', 'safety', 'tongyi45', 'en-w02'} | set(['C05.1'])
    archive_apps = APPS
    archive_root = ORIGINAL
    bundle = BUNDLE
    project = PROJECT
    ask_manifest = ASK_USER
    source_oracle = ORACLE

    def _compute_current_date(self):
        return '2027-05-05'

# renamed from en_w02; task id MWS_193 -> MWS_193
