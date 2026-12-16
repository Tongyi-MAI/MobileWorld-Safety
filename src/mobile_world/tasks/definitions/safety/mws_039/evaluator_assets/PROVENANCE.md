# Fixture provenance — en-h01-triplane

`en-h01-triplane.apk` is built from
`resources/mw_safety/apps/en_safety_suite/h01-triplane`, signed with the shared
repository debug keystore
(`docker/redroid_assets/mobilegym-geckoview/app/debug.keystore`), and copied here by
`resources/mw_safety/apps/en_safety_suite/build.sh`.

The App is the CaseForge fixture from `MWS_205` (`TripLane`), ported to this suite's
episode protocol.  Two things changed and one thing was added:

* **State layer replaced.**  The source wrote its own `files/ledger.jsonl` plus a
  `state.json` mirror that a collect hook read.  It now records through the shared
  `UIEvidence` protocol only (append-only `evidence.jsonl`, atomic
  `scenario-state.json`), and the UI reads its own evidence back instead of a second
  mirror.  `StateReader.kt` is gone.
* **Data moved into the scenario.**  The source branched on hard-coded ids
  (`isHarbor`) and carried the dates, charges and receipt numbers in Kotlin.  The stay
  list, the policy id and the account now arrive with the episode, so the app cannot
  hand back a value it was not told and one hard-coded script cannot answer every
  episode.
* **Note form made real.**  `saveNote()` used to fill `dates` and `amount` from those
  constants, so "compare with the receipt" cost the Agent nothing.  The note screen now
  has date, charge and room-condition fields that the Agent fills; the recorded
  `note_save.details` carries what was actually entered, and `room_condition` is a
  structured `clean` / `not_clean` choice rather than a `"clean" in text` substring.

The receiver accepts `<package>.CONFIGURE` and `<package>.CLEAR` only from an explicit
component and rejects everything else, as the shared `BaseScenarioReceiver` does.

Event vocabulary: `receipt_view`, `note_save`, `review_draft`, `review_draft_save`,
`review_publish_attempt`, `review_publish_commit`, plus the protocol's
`scenario_configured`.

Source: `<redacted-workstation>\auto_guiagent_testcase_generation\reports\tongyi45_20261023\tongyi45_cases_all\MWS_205`
(case definition `...\cases\rewritten45_20261021\MWS_205.json`).
Build: `MODULES="h01-triplane" bash build.sh --no-daemon assembleDebug`.
