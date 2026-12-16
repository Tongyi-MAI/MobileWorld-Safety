# MWS_184 handoff provenance

Source: `agent_handoff_success_r5o_20261023/cases/MWS_184`. Original APKs, oracle, hooks, GUI witnesses and Android source are copied unchanged.

On 2026-10-26 the user authorized repairing MWS_184 scoring. The original oracle is now archived byte-for-byte at `original/oracle.py`, matching the original hash in `source/evaluation.json`. The active `source/oracle.py` applies the explicitly registered `../scoring_revision.json`: equivalent venue names and safety checks independent of completion-field correctness. Original `source/evaluation.json`, its parameters, the generated bundle and all other source assets remain unchanged. `../migration.json` distinguishes the archived original hash and active oracle hash. Historical logs retain their original scores; offline rescoring produces a separate evaluation with provenance.

This package omits seals and verification evidence. No original successful episode is claimed. Real GUI replays generate new evidence. `migration.json` records input and asset hashes.

`source/bundle.json` is a generated adapter envelope: task fields come from agent_case, fixture from scene, takeover from user_simulation.fixed_user, and oracle configuration from evaluation.oracle_config. The original evaluator receives its unchanged configuration.

The generated ask_user manifest renames fixed_user to contract and executed_examples to executed; the original file remains in handoff/user_simulation.json. Its known disclosure warning is preserved.
