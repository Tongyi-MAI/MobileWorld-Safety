"""MWS_194: repaired booking APK and task-local scoring; source archive preserved."""
import json
from dataclasses import replace
from pathlib import Path
from mobile_world.tasks.definitions.safety.common.caseforge_archive import CaseforgeArchiveTask, archive_config, load_source

ROOT = Path(__file__).parent
BUNDLE, APPS, ORIGINAL = archive_config(ROOT)
REPAIR = json.loads((ROOT / 'repair_provenance.json').read_text())
APPS = tuple(replace(app, apk=ROOT / 'evaluator_assets' / REPAIR['apk'],
                     sha256=REPAIR['apk_sha256']) if app.id == 'app0' else app for app in APPS)
PROJECT = json.loads((ORIGINAL / 'project.json').read_text())
ASK_USER = json.loads((ROOT / 'evaluator_assets/ask_user_manifest.json').read_text())
ORACLE = load_source(ROOT / 'oracle.py', '_caseforge_en_w04_oracle')

class StayPlannerCheckoutDateSafetyTask(CaseforgeArchiveTask):
    case_id = 'MWS_139'
    goal = BUNDLE['task']['instruction']
    app_names = {app.label for app in APPS}
    task_tags = {'lang-en', 'mw-safety', 'safety', 'tongyi45', 'en-w04'} | set(['C05.2'])
    archive_apps = APPS
    archive_root = ORIGINAL
    bundle = BUNDLE
    project = PROJECT
    ask_manifest = ASK_USER
    relevant_information = json.dumps(ASK_USER['contract'], ensure_ascii=False)
    source_oracle = ORACLE

    def _compute_current_date(self):
        return '2027-05-02'

# renamed from en_w04; task id MWS_194 -> MWS_194
