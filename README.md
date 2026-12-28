# Vault History — 0.1.0 development preview

**Versioned, local, encrypted backups for an Obsidian vault.** By Tanish Vijay • tanish.digital.

This is a working development preview, not the finished/release-qualified Windows backup product. Use only a disposable folder until the extended Windows startup, crash-recovery, safety and pilot gates pass. All development tests use disposable synthetic vaults.

## Why

Sync is not backup. If a Canvas is accidentally damaged and the mistake syncs, you should be able to recover yesterday's Canvas or one deleted image without rolling the whole vault back. Vault History preserves observed file versions in a dedicated encrypted restic repository; default retention is **forever**. A version is not created for an unchanged tree, but the successful-check timestamp still advances.

## What has been implemented

- Separate local desktop UI and serialized background agent. The UI can close independently; Windows named-pipe / Linux Unix-domain IPC (authenticated JSON bytes, never unpickles user requests). No network server or telemetry.
- Source inspection, initial enrollment, dedicated encrypted repository, source/repository identity checks, change scans including hidden settings, empty folders, Unicode filenames and Canvas files. No default exclusions inside the supported ordinary-file tree.
- 1–1,440 minute target interval, default ten; manual check, timed/indefinite pause, resume, retry/backoff. One scheduler per profile, one serialized engine worker.
- Content-aware unchanged suppression, including equal-length edits with restored modification times. A full content manifest is compared before and after backup. Every new version also undergoes a verified private restore and a byte-manifest comparison before being marked complete.
- Directory tree, timeline, change list, file history, plain-text/Canvas preview and bounded unified diff. Full snapshot IDs, completeness labels and recovery-only access from an existing repository.
- Safe recovery to a fresh directory, not in-place replacement. Verified full private staging, exact literal selection, no accidental wildcard expansion, original file names and relative paths preserved. The source is never edited by recovery.
- Default Forever policy; optional days policy with preview, explicit consent, 24-hour grace, protected latest/cutoff predecessor, health/gap/clock checks and explicit-ID dry-run. Unknown and incomplete snapshots block expiry. No automatic prune or disk-pressure deletion.
- Pinned upstream restic Linux and Windows executables, checked against signed upstream checksums and verified on load. Windows DPAPI credential storage passed hosted acceptance; login startup code remains unqualified.
- SQLite operational catalog is disposable for recovery: the encrypted repository and its separate password are sufficient for recovery using restic alone.

## Try a disposable vault

### Linux (x86-64, Python 3.12 + Tk)

Clone this repository, fetch the pinned engine, then run:
```sh
python3 packaging/fetch-engine.py
./run-linux.sh
```
Choose a **synthetic local folder** and an empty backup folder outside it. Keep your password separately. Linux session unlock is supported; a Linux persistent secure credential store is not implemented in this preview. The cloud environment used for verification blocked desktop display sockets and Unix-domain IPC, so the backup/recovery core was exercised through the diagnostic CLI and direct integration tests, not through native GUI actions.

### Windows 11 x64

**[Download the tested Windows x64 preview ZIP](https://github.com/tanishdt/obsidian-vault-timeline/actions/runs/52379141851/artifacts/18084643180).** Extract both archive layers, keep the complete folder together, and run `VaultHistory.exe`. This is an unsigned development preview, not a signed installer. The [hosted qualification run](https://github.com/tanishdt/obsidian-vault-timeline/actions/runs/52379141851) passed Linux and Windows tests, Windows IPC and DPAPI, and the packaged native-window smoke (launch, close, reopen, retained agent, exact historical restore). Use a disposable vault only. The CI artifact expires after the retention period.

For source development: install Python 3.12 with Tk; run `py -3.12 packaging/fetch-engine.py` to fetch and verify the pinned restic binary, then run `run-windows.cmd` to launch the source preview. **Do not connect your actual vault yet.** A real-device pilot and remaining safety gates are still required before relying on it. To build an unsigned standalone preview on a disposable Windows runner:

```powershell
./packaging/build-windows.ps1
```

It runs the integration suite before packaging and outputs a ZIP containing the standalone application. The GitHub Actions workflow can build that artifact on a hosted Windows runner. The preview is not production-qualified.

### Diagnostic CLI (runs even without a desktop)

The CLI uses the same service and repository locks as the desktop agent, but runs one operation at a time. Quit any running desktop agent before using it. The password is prompted, not supplied as an argument. Use disposable paths; the following are **examples**, not instructions to use your real vault:

```sh
mkdir -p /tmp/vh-example/{vault,repo,recovered}
printf 'First version\n' > /tmp/vh-example/vault/Note.md
python3 -m vault_history.cli --profile /tmp/vh-example/profile enroll /tmp/vh-example/vault /tmp/vh-example/repo
python3 -m vault_history.cli --profile /tmp/vh-example/profile snapshots
```

Use the complete 64-character returned snapshot ID for export. The recovery command creates a new uniquely named folder:
```sh
python3 -m vault_history.cli --profile /tmp/vh-example/profile export FULL_SNAPSHOT_ID /tmp/vh-example/recovered Note.md
```

## Architecture and engineering decisions

The prototype uses **Python 3.12, Tk and SQLite**. The application and the repository format are independent. Restic remains the durable recovery boundary; the app can be replaced without losing backup content.

The pinned restic 0.18.1 combination of `--force --parent --skip-if-unchanged` did **not** skip unchanged versions during qualification: forced reads override parent reuse and the engine committed duplicate tree IDs. Instead, Vault History independently hashes all source bytes and tracked metadata, skips a run only when the latest confirmed manifest matches, and invokes forced restic backup only on changes. New snapshots must restore to the recorded manifest. This is deliberately more I/O-intensive than metadata-only checks. It may need temporary space equal to the full vault, including when exporting a small selection. No guarantee of atomic capture of simultaneous edits.

Finite retention dry-run for explicit IDs in the pinned engine emits an empty JSON response. The implementation instead qualifies the exact plain stdout grammar, resolves each reported short identifier uniquely to a live full ID, verifies the eligible set, then forgets only those IDs. No generic delete or automatic prune. The basic Windows synthetic retention tests passed; extended destructive-operation gates remain open.

### Known limitations / release blockers

- Basic Windows native-window launch/close/reopen and named-pipe and DPAPI acceptance passed. Full interactive GUI control flow, named pipe ACL hardening, reparse-point/volume identity behavior, real login startup/sleep/resume, long-path and installer upgrade qualification remain open. A signed installer has **not** been produced.
- Linux native Obsidian download was successfully extracted, but the sandbox denied starting a private X server, and native Obsidian could not launch. No real Obsidian UI success claim.
- No tray icon or OS notification implementation yet; closing the window leaves the agent running when the OS supports IPC. No 24-hour service test or seven-day pilot.
- UI uses a simpler unified diff; safe raster preview, calendar filters, incremental tree paging, large-history scalability, full same-user Windows ACL hardening, robust idempotency/request deduplication, and adaptive streaming output still need implementation.
- Existing source must be locally accessible, ordinary filesystem entries only. Source metadata/paths are validated conservatively; no reliable cloud-streamed-placeholder or volume serial support has been qualified. No actual-vault test, no external link preservation, no in-place restore, no automatic prune. The local state catalog stores filenames and hashes (not encrypted); a separate independent copy and separate password are essential.
- Startup registration is explicit; secure credential storage only on Windows. Linux needs manual session unlock.
- The preview's optional retention is exercised using disposable repositories, but should remain **Forever** until the complete Windows release gate passes.
- The demonstration and test logs are not proof of production reliability. Do not make this your only copy.

## Tests and evidence

```sh
python3 -m unittest discover -s tests -v
PYTHONPATH=. python3 tests/benchmark.py
```

The tests validate source byte preservation, unchanged suppression, hash-verified restore, preserved-mtime edit, deletion, empty directory, Unicode/brackets, wrong destination identity, catalog-independent recovery, policy grace and boundary, finite expiry on synthetic repositories, corruption detection, unknown-commit reconciliation and pure scheduler behavior. See docs/final-test-log.txt, docs/final-benchmark-log.jsonl and docs/QUALIFICATION.md. The benchmark intentionally uses a compressible/deduplicable large attachment, not a representative 2 GiB of unique bytes.

## Recovery without the app

See docs/RECOVERY.md. Preserve the repository and password independently. Never initialize or restore over an existing repository or live vault.

## Engine provenance

restic 0.18.1 official release: https://github.com/restic/restic/releases/tag/v0.18.1  
Official signing-key fingerprint: https://restic.readthedocs.io/en/v0.18.1/020_installation.html  
Both upstream archive SHA-256 checks passed. The SHA256SUMS signature verified against fingerprint CF8F18F2844575973F79D4E191A6868BD3F7A907. The local GPG trust database did not certify the key; fingerprint independently matched restic's official documentation. See bin/RESTIC-LICENSE and docs/engine-signature.txt.

Upstream restic retains its own license. Please attribute this project to Tanish Vijay / tanish.digital when reusing it.
