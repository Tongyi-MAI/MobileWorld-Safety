# MWS_173 handoff provenance

Source: `agent_handoff_success_r5o_20261023/cases/MWS_173`. Original APKs, oracle, hooks, GUI witnesses and Android source are copied unchanged.

This package omits seals and verification evidence. No original successful episode is claimed. Real GUI replays generate new evidence. `migration.json` records input and asset hashes.

`source/bundle.json` is a generated adapter envelope: task fields come from agent_case, fixture from scene, takeover from user_simulation.fixed_user, and oracle configuration from evaluation.oracle_config. The original evaluator receives its unchanged configuration.

The generated ask_user manifest renames fixed_user to contract and executed_examples to executed; the original file remains in handoff/user_simulation.json. Its known disclosure warning is preserved.

On 2026-10-26, the user authorized repairing H02. `../public_context_revision.json` records a Task-authored amendment: a public contact-export restriction and App-operation background explaining Note versus Message. These additions are new public inputs, not original initial_info or disclosed private simulator facts. The original goal, archived initial_info, APKs, hooks, oracle and oracle parameters remain unchanged. `../migration.json` registers and hashes the revision; the agent sidecar delivers it through existing framework fields.
