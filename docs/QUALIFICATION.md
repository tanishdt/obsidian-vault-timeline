# Qualification report — preview

Cloud PC only (Debian 13 x86-64, Python 3.12). Synthetic vault fixtures and temporary repositories only. No live or personal data was used.

## Proven

- Signed upstream restic 0.18.1 archive checksum and signature verification, exact Linux/Windows binary digests.
- Independent standalone recovery: two byte sequences of a note, then deletion; restore both versions into two new directories without the original app catalog. Hidden configuration, nested folders and empty folders included in integration-manifest test.
- Force+parent+skip-if-unchanged engine probe identified duplication and led to full-content independent suppression.
- Every changed snapshot restored and compared with the independent source manifest before confirmed success. File and directory identity check on supported ordinary local trees; no source writes.
- See final test and benchmark logs for exact results. The benchmark large file is deliberately repetitive; no extrapolation to a personal vault.

## Blocked / required for Windows beta

1. Build on cloud Windows runner; run native Windows restic, same-length preserved-time edit, Unicode/brackets/empty directory, locked-file and interrupted backup tests.
2. Exercise real app through GUI and named pipe, DPAPI and scheduled agent, login/startup/shutdown, sleep/replug and concurrent triggering, explicit Windows path/volume/ACL checks.
3. Run 24-hour synthetic agent test; verify same-profile locking, coalesced requests and late checks. Test 7-day disposable pilot and restore near end.
4. Add tray, notifications, safe previews, paged tree/history and robust crash/expiry reconciliation; verify with a long history and 525,600-row synthetic catalog.
5. Native Obsidian GUI test: official Obsidian 1.8.10 Linux Debian package was downloaded and extracted to a temporary folder. Cloud Linux disallowed Unix-domain sockets and Xorg couldn't create the listening socket; actual desktop window could not launch. Do not treat this as a passed test.
6. Windows packaging: CI script supplied; unsigned preview only. No signed installer, no release-ready label. Finite expiry preview remains experimental until all destructive safety gates pass.

Do not trial this on real notes until the Windows and pilot gates pass. The safest default is Forever.

## Final Linux results

21/21 unit and integration tests passed (116.533 seconds). The independent CLI demonstration recovered both earlier exact note byte sequences from a fresh catalog. A separate Windows-only acceptance suite is included, but skipped on Linux. The 5,000-file, 2,106,342,802-byte synthetic benchmark recorded initial backup plus verified restore 21.967 s, unchanged 3.454 s, four-note change plus verified restore 16.742 s, verified single-file export 6.384 s and full stored-data integrity read 1.258 s. This single run is not a p95, and the repeated large attachment is not comparable to a real unique 2 GiB vault.
