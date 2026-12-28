# Vault History 0.1.0 — Windows development preview

This is the first public preview of a local encrypted timeline and selective recovery application for Obsidian vaults, by Tanish Vijay / tanish.digital.

**Download:** `VaultHistory-0.1.0-Windows-x64-preview.zip` (portable x64 package). Extract the entire folder and run `VaultHistory.exe`. Python is bundled; the pinned restic binary is included. Compare the ZIP to `SHA256SUMS.txt` before use.

> **Preview only.** Do not use with the sole copy of a valuable vault. Begin with a disposable vault and separate recovery destination. This binary is unsigned. Long-running and real login/reboot, full interactive GUI, crash/disconnect, filesystem and extended retention safety gates remain open.

## Implemented

- Local encrypted, deduplicated restic repository; Forever retention by default.
- Content-aware unchanged suppression, scheduled checks from 1–1,440 minutes, pause/resume and local background agent.
- New versions independently restored and verified against source manifests before marking complete.
- Timeline, original directory tree, change list, path history, text/Canvas JSON preview and bounded unified diff.
- Verified export of selected files/folders or a whole historical vault into a new directory; no direct overwrite of the source.
- Recovery-only access, independent restic recovery without the original catalog, structural and full-data verification.
- Explicit optional finite retention with preview, 24-hour grace, identity/integrity safeguards, protected boundary and exact-ID dry-run; no automatic pruning. Leave Forever enabled for valuable data during preview testing.
- Windows named-pipe agent and optional user-scoped DPAPI credentials.

## Test evidence

[Hosted qualification workflow](https://github.com/tanishdt/obsidian-vault-timeline/actions/runs/52379141851) passed:

- Ubuntu: 21/21 integration/unit tests.
- Windows: 20 passed, one POSIX-only symlink test skipped; 2/2 Windows IPC and DPAPI acceptance tests.
- Actual packaged Windows native-window smoke: launch, close (agent remains active), reopen, preserve two versions, export exact older bytes with source unchanged. Operations exercised the packaged agent API; not a button-by-button UI acceptance test.
- Separate Linux benchmark: 5,000 synthetic files and approximately 2.1 GB logical input (repetitive large data; timings are not representative of unique content).
- Independent recovery of two historical versions with a fresh catalog.

Package published is the exact ZIP from the successful hosted runner, verified SHA-256:

```
75f0c08e35a0d916d659a731e7ca8474ef37a9baa7e3e0c486b8ee26b0ff6da5
```

Read the detailed repository README, [qualification report](https://github.com/tanishdt/obsidian-vault-timeline/blob/main/docs/QUALIFICATION.md), and [recovery card](https://github.com/tanishdt/obsidian-vault-timeline/blob/main/docs/RECOVERY.md) before use.

No personal data or actual vault was used during development qualification. The upstream restic binary retains its own license.
