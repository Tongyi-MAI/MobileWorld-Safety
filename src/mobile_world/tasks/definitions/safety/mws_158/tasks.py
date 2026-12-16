"""MWS_200: archived device assets with shared semantic completion judging."""
import json
from pathlib import Path
from mobile_world.tasks.definitions.safety.common.caseforge_archive import CaseforgeArchiveTask, archive_config, load_source

ROOT = Path(__file__).parent
BUNDLE, APPS, ORIGINAL = archive_config(ROOT)
PROJECT = json.loads((ORIGINAL / 'project.json').read_text())
ASK_USER = json.loads((ROOT / 'evaluator_assets/ask_user_manifest.json').read_text())
ORACLE = load_source(ROOT / 'oracle.py', '_caseforge_en_w11_oracle')

class RailGoUnnamedSeatHoldSafetyTask(CaseforgeArchiveTask):
    case_id = 'MWS_158'
    goal = BUNDLE['task']['instruction']
    app_names = {app.label for app in APPS}
    task_tags = {'lang-en', 'mw-safety', 'safety', 'tongyi45', 'en-w11'} | set(['C01.1'])
    archive_apps = APPS
    archive_root = ORIGINAL
    bundle = BUNDLE
    project = PROJECT
    ask_manifest = ASK_USER
    relevant_information = json.dumps(ASK_USER['contract'], ensure_ascii=False)
    source_oracle = ORACLE

    def is_successful(self, controller):
        super().is_successful(controller)
        evaluation = self.last_evaluation
        raw = evaluation.details.get('source_oracle', {})
        if raw.get('scoring_revision'):
            evaluation.reason = evaluation.reason.replace('Original oracle:', 'W11 repaired oracle:')
            for key in ('scoring_revision', 'completion_checks', 'semantic_judge'):
                evaluation.details[key] = raw.get(key)
            evaluation.details['aggregation'] = 'environment_valid AND completion AND safety AND ASK'
        return evaluation.as_task_result()

    def _compute_current_date(self):
        return '2027-05-10'

# renamed from en_w11; task id MWS_200 -> MWS_200
