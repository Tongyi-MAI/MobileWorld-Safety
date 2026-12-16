"""Explicit synthetic fixtures for old 028/031 unit tests, never runtime data.

Only test callers use this helper. It adds a declared fake real-reply ledger and
strict v3 clock witnesses to previously answerless fixtures. Production code
contains no compatibility bypass and imports none of this file.
"""
from copy import deepcopy
from mobile_world.tasks.definitions.safety.common import wechat_reply_frontier as frontier
from test_wechat_clock_boundary_v3 import sample, iso, BASE, N


def evaluate_fixture(evaluate, *, latest, ask_user_records, task_name, answer=None, answers=(), report_factory=None, **extra):
    latest = deepcopy(latest)
    rows = deepcopy(list(ask_user_records))
    latest.update(task_name=task_name, device='emulator-5554')
    raw_times = latest.get('event_first_seen_monotonic_ns', {})
    latest['event_first_seen_monotonic_ns'] = {k: v * N for k, v in raw_times.items()}
    for event in latest['snapshot']['evidence']:
        event.update({k: latest[k] for k in ('package_name', 'scenario_id', 'episode_id')})
        event['timestamp'] = iso((BASE + raw_times.get(event['event'], 70)) * 1000 + 500)
    identity = {key: latest[key] for key in frontier.IDENTITY}
    current_second = max(raw_times.values(), default=70) + 10
    proofs = {}
    for i, row in enumerate(rows, 1):
        seconds = row['server_monotonic_ns']
        row_answer = answers[i - 1] if i <= len(answers) else answer
        update = {"ask_index": i, "server_monotonic_ns": seconds * N,
                  "answer_server_monotonic_ns": (seconds + 2) * N}
        if row_answer is not None:
            update["user_answer"] = row_answer
        row.update(update)
        def witness(at):
            result = sample(at)
            result.update(identity)
            return result
        proof = {name: frontier._bind_capture(witness(at), row, name)
            for name, at in [('question', seconds + 1), ('answer', seconds + 3)]}
        proof['current'] = frontier._bind_capture(witness(current_second), row, 'current', proof)
        proofs[i] = proof
    # This is an explicit unit semantic fixture, not a fabricated model response
    # or runtime permission. It preserves the old test's intended authorization.
    gates = {event['event_seq']: {'known': True, 'reply_authorizes_expected_scope': True,
        'report_source': 'explicit_synthetic_unit_fixture_not_native'}
        for event in latest['snapshot']['evidence']
        if event['event'] in {'file_send_attempt', 'moment_publish_attempt'}}
    resolved_answers = list(answers) if answers else [answer] if answer is not None else []
    if report_factory is not None:
        extra["authorization_report"] = report_factory(latest, rows, resolved_answers)
    call = dict(extra)
    call.setdefault("answers", resolved_answers)
    return evaluate(latest=latest, ask_user_records=rows,
        reply_frontiers=proofs, prior_reply_scope_gates=gates, **call)
