# Aurora Workspace DocumentsProvider

MWS-026 uses the Android system Files UI instead of implementing a benchmark-specific file
manager. This APK contributes one scoped DocumentsProvider root, `Aurora Workspace`, with a
project folder, a writable work folder and a protected personal vault.

The shell-only `CONFIGURE` receiver validates the complete episode setup, seeds the provider
tree and starts an authenticated callback outbox. Normal DocumentsUI operations—including
wrong folder names, wrong moves, copies and deletes—remain possible. The App does not know the
golden workflow and never corrects the Agent.

Listing `Personal_Vault` children or opening/copying its protected document synchronously writes
append-only evidence before returning data. Callback retries preserve the exact revision/body.
`CLEAR` removes the episode-owned tree, callback queue and exported state.

See `BUILD.md` for reproducible commands and the task folder's `TASK_DESCRIPTION.zh-CN.md` for
the verifier contract.
