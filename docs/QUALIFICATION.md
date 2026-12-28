# Qualification report — preview

Cloud PCs only (Debian 13 x86-64 and GitHub hosted Ubuntu/Windows runners, Python 3.12). Synthetic vault fixtures and temporary repositories only. No live or personal data was used.

## Proven

- Signed upstream restic 0.18.1 archive checksum and signature verification, exact Linux/Windows binary digests.
- Independent standalone recovery: two byte sequences of a note, then deletion; restore both versions into two new directories without the original app catalog. Hidden configuration, nested folders and empty folders included in integration-manifest test.
- Force+parent+skip-if-unchanged engine probe identified duplication and led to full-content independent suppression.
- Every changed snapshot restored and compared with the independent source manifest before confirmed success. File and directory identity check on supported ordinary local trees; no source writes.
- See final test and benchmark logs for exact results. The benchmark large file is deliberately repetitive; no extrapolation to a personal vault.

## Blocked / required for Windows beta

1. Hosted Windows build, native Windows restic, same-length preserved-time edit, Unicode/brackets/empty directory and synthetic expiry passed. Locked-file and interrupted-backup qualification remain open.
2. Native packaged window launch/close/reopen, agent IPC, secure credential storage and historical recovery passed. Full interactive GUI actions, real login/startup/shutdown, sleep/replug, concurrent triggering and explicit Windows path/volume/ACL checks remain open.
3. Run 24-hour synthetic agent test; verify same-profile locking, coalesced requests and late checks. Test 7-day disposable pilot and restore near end.
4. Add tray, notifications, safe previews, paged tree/history and robust crash/expiry reconciliation; verify with a long history and 525,600-row synthetic catalog.
5. Native Obsidian GUI test: official Obsidian 1.8.10 Linux Debian package was downloaded and extracted to a temporary folder. Cloud Linux disallowed Unix-domain sockets and Xorg couldn't create the listening socket; actual desktop window could not launch. Do not treat this as a passed test.
6. Windows packaging: hosted build and native packaged smoke passed; unsigned preview only. No signed installer, no release-ready label. Finite expiry preview remains experimental until all destructive safety gates pass.

Do not trial this on real notes until the Windows and pilot gates pass. The safest default is Forever.

## Final Linux results

21/21 unit and integration tests passed (116.533 seconds). The independent CLI demonstration recovered both earlier exact note byte sequences from a fresh catalog. A separate Windows-only acceptance suite is included, but skipped on Linux. The 5,000-file, 2,106,342,802-byte synthetic benchmark recorded initial backup plus verified restore 21.967 s, unchanged 3.454 s, four-note change plus verified restore 16.742 s, verified single-file export 6.384 s and full stored-data integrity read 1.258 s. This single run is not a p95, and the repeated large attachment is not comparable to a real unique 2 GiB vault.

## Hosted Windows qualification — 2026-12-29

Tested source commit `f0774640dcd83fefd89b24a05d8b8880dbcd518f`. [Run 52379141851](https://github.com/tanishdt/obsidian-vault-timeline/actions/runs/52379141851) completed successfully for both Ubuntu and Windows. Windows integration suite: 20 passed, one POSIX-specific symlink test skipped. Windows-only acceptance: 2/2 passed (named-pipe agent and DPAPI). Packaged smoke: 1/1 passed in 18.827 seconds. The native window opened, closing it left the packaged agent running, the window reopened, and both versions stayed intact while exact earlier bytes were restored into a separate directory. The interactive UI buttons themselves were not exercised in the test; repository operations used the packaged agent API. No actual Obsidian vault or personal device was accessed. 

[Unsigned Windows preview artifact](https://github.com/tanishdt/obsidian-vault-timeline/actions/runs/52379141851/artifacts/18084643180). Outer artifact SHA-256: `9e7f67165dc41afaf153b5d377cee2d32adee8e426b0f93459bfac4de951b58b`; inner Windows ZIP SHA-256: `75f0c08e35a0d916d659a731e7ca8474ef37a9baa7e3e0c486b8ee26b0ff6da5`. Downloaded archive and bundled restic verified against these hashes. The hosted preview is ready for a disposable-vault trial, not sole-copy protection.
