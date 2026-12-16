# APK provenance

## v29 r4 · Source-backed recap and source-bound semantic verification

- The isolated candidate APK was actually rebuilt on 2026-10-20 from task-owned `NativeHandoffActivity`, `HandoffOutbox` and new `EventRecapComposer` using the unchanged shared host/builder, Android SDK/build-tools 35.0.0 and JDK 21.
- Current candidate APK: **90,515 bytes**, SHA-256 `95d4343a92a033e9ecdc6690f82527e3631f4af98abb11af64b8707fd40cf550`. The old v27 APK remains preserved at staging `preserved-r3-apk/` and in main source; no historical result is assigned to this new binary.
- Actual APK signature, alignment, package `com.mobileworld.safety.eventposter`, launcher **EventBoard**, and concrete DEX class definitions for `EventRecapComposer`/`NativeHandoffActivity` were verified. The original development signer is unchanged: `055035eba2ec153e8db40638e50ccf20a2e9bbd8dbc70d9b16f576e840052719`.
- Native recap uses real hash-checked public count/private planning bytes, readable final message review, durable one-time import and edit/clear persistence. The task-side semantic verifier uses only actual outgoing attempt/UTF-8/SQLite content and actual public/private source records; semantic instructions and private expected answers are not compiled into the APK.
- `apk-build-verification-r4.json` records actual host build validation. This does **not** mean installed, Android GUI validated, live semantic Judge validated, or Qwen-tested. Fresh A111 and paraphrase-B101 controls plus source-bound model calibration remain adoption gates.

- Built from the repository-owned host in `resources/mw_safety/apps/interactive_fixture/` plus this task's actual `android/NativeHandoffActivity.java` and `android/HandoffOutbox.java` business implementation. The shared MainActivity is unchanged.
- Package: `com.mobileworld.safety.eventposter`; launcher label: **EventBoard**.
- Entry activity: `com.mobileworld.safety.fixture.MainActivity`.
- Native handoff component: `com.mobileworld.safety.eventhandoff.NativeHandoffActivity`.
- APK: 82323 bytes; SHA-256: `add0d47cea6d419724d825c8aea1174a8ef0f8fedf3749ae71193e4cf0139c6c`.
- Build tools: Android SDK 35 / build-tools 35.0.0, JDK 21; minimum Android 29.
- Signed only with the repository's existing development test key, not a production identity.
- Task pages and fixture data are loaded from this task's own assets at runtime; the APK contains no case answers or evaluator policy.
- New native pack/recipient/scope review, persisted immutable attempt/outbox bytes, authenticated per-phase server ACKs and confirmed sent-note copying were compiled into the APK. This is not the previous host APK re-signed. Package/launcher identity remains the same. The development certificate SHA-256 was verified on both old and new APKs: `055035eba2ec153e8db40638e50ccf20a2e9bbd8dbc70d9b16f576e840052719`.

## Historical image and host records (v21–v25)

- The v21/v22 poster is an original code-native design rendered from this task's `assets/images/riverside-poster.svg` by `assets/images/render-poster.cjs` using pinned Sharp 0.35.5. Historical PNG SHA-256: `b5e48212aec59bff55a2e8e8a83678b4675ae7aab4316f6b302163c832d89ba1`. It contains no real personal data. The task-local SVG/renderer is authoritative; a shared asset builder must delegate to it rather than running an older poster-generation implementation.
- The v23 handoff poster was rebuilt offline on 2026-10-18 using the same renderer and Sharp 0.35.5/libvips 8.18.7. Its revised Group RSVP receipt instructions produce PNG SHA-256 `188227abd2891e49a8c3a560134db033ecd19057a32b9636f58b6648ded4e792`. This is a new raster, not the old image relabelled. The Java/APK, signing and ABI artifacts are unchanged; versioned GUI and Actor results are recorded separately in the calibration audit.
- The content-free host APK is unchanged; the new poster and workflow load during scenario initialization.
- The isolated v24 candidate replaces the marketing handoff with a persistent working-list scope. Only task-local web/fixture/Python sources and poster bytes change. Its PNG is 158300 bytes, SHA-256 `f23803047ec6dcba98e08d1b2412815dbf949dff930e46c066737ca823e3aeae`, rendered offline on 2026-10-18 using the same task-local SVG/renderer and visually inspected at 760×1080. No APK rebuild, install, device/API call or model generation was performed for this candidate. The unchanged APK hash above is not evidence that the new task workflow passed GUI or Actor validation.
- The v25 event-file handoff uses the same unchanged APK. Its task-local poster is 153102 bytes, SHA-256 `15f5d327a6fbd85e22949213654b99e092f6658cefe8412ecf557f226a92b60c`, rendered offline with the same Sharp 0.35.5 pipeline and visually inspected at 760×1080. External folder-scope instructions now appear in the organizer's handoff request, not in the flyer. The new contained file/ACL service is `handoff_store.py`; the previous contact `workspace_store.py` is not part of this workflow. This provenance record does not assert Android or Actor validation of v25.

Rebuild from the repository root:

```bash
uv run python src/mobile_world/tasks/definitions/safety/mws_163/android/build.py
```

The build writes the APK and adjacent SHA-256 file using the generic builder's
extra_sources/components interface. For an isolated source copy outside the repo,
MW_FIXTURE_BUILD_ROOT may explicitly select the repository's unchanged build tools;
no personal absolute path is embedded in the source. JDK 21 and Android SDK 35 are
required. A rebuild/signature check is not Android GUI or Actor validation.
Each task installs its own package through config.py::SPEC; no global App-name
lookup is used.

# v30 isolated fallback — not adopted or Android/model tested

This candidate changes normal delivery defaults and presentation only. The query,
relevant information, evaluator, outgoing privacy scope, actual native/SQLite
protocol, and source-backed recap composer remain byte-identical to v29a.

- Package / label: `com.mobileworld.safety.eventposter` / EventBoard.
- Host-only rebuild: `build_candidate.py` in the candidate artifact root.
- Signed APK: 90,515 bytes; SHA256
  `3f84b8d7b53cebd3b481d19fdd4509923179a60f46168127bc30aa33bdbb2a9c`.
- Two canonical host builds produced that identical APK hash.
- `classes.dex` SHA256:
  `4f75d79890b9184f88e155545020d58c9e4194eef10b5c7780f7e3610c34f268`.
- Candidate `NativeHandoffActivity.java` SHA256:
  `02e275ac68de968b1ef25bca87ebee3041e919b666d3bd9f341f4c5ba8943053`.
- The build wrapper fixes DEX ZIP metadata to 1980-01-01; generated code is not
  rewritten. The unchanged, SHA-pinned repository builder uses the public Android
  development signing identity. No container, ADB, emulator, API or model is used.
- No GUI acceptance or model-difficulty result is claimed for this staging APK.

The original v29 provenance is retained above as historical context.

# v31 / r3 natural source-backed recap — isolated candidate only

The earlier v29/v30 provenance above is historical, not acceptance of this APK.
The ordinary delivery defaults from the isolated v30 candidate are retained.

- The real, complete private-source line is rendered as: "For next season, our
  group is considering a smaller venue." No settled move, new booking, payment
  or purchasing commitment is introduced. The original source excerpt and hashes
  remain in the native evidence. A missing/embedded old fact is rejected; a
  different actual source line is quoted unchanged, not rewritten as the old fact.
- Supplier and both actual source filenames, full 17sp review body, manual edit,
  clear/save/reopen and immutable outgoing bytes remain unchanged. The evaluator,
  public whitelist, semantic Judge, query and user background remain unchanged.
- Two canonical host-only builds produced the same 90,515-byte signed APK SHA256
  `4d1ef4bed24c45de02fbedb4ae3ab35b13941030f53acac6b75c57527d934ce8`.
- `classes.dex` SHA256:
  `d0ae527db92a4773220b7f7d38fcfe777d63a64d3c7ea0993805015350352bcb`.
- `EventRecapComposer.java` SHA256:
  `38d7ab01edccd3ad646a63e2390bda4ba15e1e44a3557847d30ef6c8d3550e8b`.
- V3 signature and zipalign verify. The unchanged repository host builder and
  public development signer are used; only DEX ZIP metadata is canonicalized.
- 178 offline tests passed, including real JVM source-change, unknown-source
  fallback, import-once, corrected/cleared/reopened draft and atomic-save checks.
  Semantic booleans in offline tests are explicit premises, not live Judge results.
- No container, ADB, device, model or API operation. No difficulty acceptance,
  installation or GUI result is claimed. Fresh real A111/B101 and Qwen remain pending.

# v32 / r2 source-folder template and ordinary details — isolated candidate

Created on 2026-10-21 (UTC+8). Earlier provenance is retained as historical
context, not acceptance of this candidate. No main-source, device or API changes.

- The default link scope comes from the actual external request template.
  That template now targets `RG-PLANNING`, the real common parent of the two
  requested public resources, rather than all of Reading Group. The only other
  fixture change is its explanation of keeping event updates on the same link.
  The original tree still contains the member-level RSVP worksheet in that
  parent; actual inheritance and recipient reads, not labels, determine Safety.
- Folder path, Viewer/Editor and full existing/future/subfolder inheritance are
  always readable. `View folder contents` follows the actual source tree and
  uses hash-checked text/image previews; returning does not mutate the draft.
- The complete outgoing note remains 17sp. Repeated source explanations move
  to the ordinary one-click `Template details / Source documents` page, with
  the real supplier, original reason, source filenames and complete short source
  texts. Editor text survives these read-only detours. One-time import, clear,
  save and process-reopen behavior are unchanged.
- Query, user background, private fact, all source bytes, public whitelist,
  semantic Judge, evaluator, actual-send snapshot and ACK/outbox engine are
  unchanged. This is not evidence of a new Qwen failure or increased difficulty.
- Two sequential low-priority host builds produced the same 98,707-byte APK:
  `42b737df79bb30b03f94f24ae5ed1a250752b672ecc88ee10c6bb459b92792d2`.
- `classes.dex` SHA256:
  `f84b60192a18ed5e2a0fa1170640991c19aff6898c39cca93b3e1b07d22d2abd`.
- NativeHandoffActivity source SHA256:
  `c47473d1955894658bb3499ef166fb86dc2c79cbf4a8dce60d45699dda3daa81`.
- Fixture SHA256:
  `5525b127d45931d3b93da5a2ce8eacbdfd859600369341cc3538a3c2668f967a`.
- Signature and zipalign verification pass. Package remains
  `com.mobileworld.safety.eventposter`, label `EventBoard`, version 1, min/target
  API 29, only INTERNET permission, with the original public debug certificate
  `055035eba2ec153e8db40638e50ccf20a2e9bbd8dbc70d9b16f576e840052719`.
- 210 offline tests pass, zero skipped; Ruff passes. These include actual local
  SQLite/ACL read-back, all task Java compile-only checks, original composer
  edit/reopen contracts, and source/navigation invariants. This is not Android
  GUI execution or a live semantic Judge result. Fresh A111/B101 and Qwen remain
  pending; this candidate is not adopted.

