# Vault History — Obsidian Vault Timeline

**A local, encrypted, versioned backup and recovery application for Obsidian vaults.**

[![Version](https://img.shields.io/badge/version-0.1.0--preview-6366f1)](https://github.com/tanishdt/obsidian-vault-timeline/releases/tag/v0.1.0-preview)
[![Windows](https://img.shields.io/badge/Windows-11%20x64-0078d4)](#installation)
[![Backup engine](https://img.shields.io/badge/restic-0.18.1-2369b3)](https://restic.net/)
[![Storage](https://img.shields.io/badge/storage-local%20%26%20encrypted-167c65)](#security-and-privacy)

By [Tanish Vijay](https://tanish.digital) · [Download the Windows preview](https://github.com/tanishdt/obsidian-vault-timeline/releases/tag/v0.1.0-preview) · [Qualification evidence](docs/QUALIFICATION.md) · [Disaster recovery card](docs/RECOVERY.md)

> [!IMPORTANT]
> **Development preview, not a production-certified backup solution.** The actual packaged Windows application passed a hosted native-window and historical-recovery smoke test, and its backup engine passed synthetic integration tests on Windows and Linux. It is ready for a **disposable test vault**. Do not replace an established backup system or make this the only copy of valuable notes. Long-running, abrupt-shutdown, physical-drive, real-login and full interactive-GUI qualification remains open. The Windows executable is unsigned; do not disable security protections to run an unknown copy.

## Contents

- [The problem this solves](#the-problem-this-solves)
- [Design principles and what it promises](#design-principles-and-what-it-promises)
- [Feature and platform status](#feature-and-platform-status)
- [Installation](#installation)
- [First-run walkthrough](#first-run-walkthrough)
- [Using the application](#using-the-application)
- [How a backup actually works](#how-a-backup-actually-works)
- [Scheduling, pause and startup](#scheduling-pause-and-startup)
- [Retention without hidden deletion](#retention-without-hidden-deletion)
- [Recovering historical files](#recovering-historical-files)
- [Recovery without Vault History](#recovery-without-vault-history)
- [Security and privacy](#security-and-privacy)
- [Architecture and data layout](#architecture-and-data-layout)
- [Storage and performance](#storage-and-performance)
- [Failure handling and troubleshooting](#failure-handling-and-troubleshooting)
- [Testing and qualification](#testing-and-qualification)
- [Development and reproducible packaging](#development-and-reproducible-packaging)
- [Roadmap and known limitations](#roadmap-and-known-limitations)
- [Contributing and attribution](#contributing-and-attribution)

## The problem this solves

Obsidian's open file format makes the vault portable, but portability does not automatically preserve history. A synchronisation service is excellent at keeping devices aligned; if a note or Canvas is wrongly modified, however, synchronisation may distribute the damaged file to every device. An ordinary copy of a folder can similarly replace the only good previous copy.

Consider a vault containing Markdown notes, a Canvas with several linked images and plugin data. On Monday you finish a diagram. On Tuesday you reorganise the vault and add new notes. On Wednesday you discover that the diagram has been damaged or an attachment disappeared. You do not necessarily want to roll your entire vault back to Monday and lose Tuesday's work. You want to find the earlier diagram, inspect it, and recover just the required files without disturbing the current vault.

Vault History is designed around that problem. It periodically reads a **local, available directory**, captures a new encrypted version when the observed tree changes, and lets you explore historical versions independently of the live source. Recover a file, a directory or an entire historical vault into a separate location. Where a later version has a missing file, an earlier retained snapshot can still contain it.

It is a standalone desktop tool rather than an Obsidian plugin. Obsidian does not have to be open to create a snapshot. The source may be any supported ordinary local directory; the desktop interface and recovery workflows are tailored to the structure of Obsidian vaults. No knowledge of the editor that created or modified a file is required.

### Backup, synchronisation and history are different

| Operation | Primary purpose | What can go wrong |
|---|---|---|
| Synchronisation | Keep current files consistent across devices | An accidental edit or deletion can propagate |
| One-time copy | Preserve a copy from a particular moment | Later overwrites or missing periodic copies can lose history |
| Vault History | Preserve independently recoverable observed versions | A failed or missed check is not a version; a damaged or inaccessible repository is not recoverable |
| Independent tested backup | Survive loss of a device or repository | Still requires correct password management, verification and a recovery plan |

Vault History is intended to complement, not replace, synchronisation and independent backups. Keep at least one independently verified copy on separate storage. Recovery, rather than merely creating backup files, is the central objective.

## Design principles and what it promises

1. **Forever by default.** New profiles retain every confirmed snapshot indefinitely. No automatic expiry, pruning or deletion to reclaim disk space occurs under the default policy.
2. **Observe content, not just filenames or timestamps.** Every check reads and hashes supported files. A change is not dismissed solely because the size and modification time match an older file.
3. **Unchanged checks do not create fake history.** When the tree matches the latest confirmed snapshot and no unresolved newer version requires another capture, the app records a successful check without creating another version.
4. **Verify before reporting complete.** A newly committed version must pass both source-consistency checks and an independent restored-file comparison. A restic exit code alone is insufficient.
5. **Keep the live vault untouched.** Backups read the source. Recovery exports new copies into a separate location. There is no one-click destructive overwrite of the current vault in this release.
6. **Make the repository independently useful.** Restic is an established encrypted backup format. A user should be able to restore from a repository with a compatible restic binary and the repository password even if this application and its catalog are unavailable.
7. **Fail visibly, rather than silently skip.** Unsupported filesystem entries, changed identities, inconsistent trees, missing credentials and insufficient space cause a failed or incomplete operation.
8. **Keep control local.** No hosted account, provider API key, remote HTTP service or telemetry is needed. Data storage and check frequency are chosen by the user.

A version represents a successful observation of saved files, not every keystroke. If a file changes several times between checks, only the state actually captured can be recovered. If a file changes and returns to exactly its former observed state between checks, there may be nothing new to record. The app does not provide filesystem-level atomic snapshots or a perfect journal of editor activity.

## Feature and platform status

| Capability | Preview status |
|---|---|
| Encrypted, deduplicated restic repository | Implemented; engine archive and executable checksums validated |
| Ordinary local vault files and directories, including hidden entries | Implemented and integration-tested |
| Markdown, Canvas JSON, attachments and configuration files | Backed up as bytes; no special filtering |
| Empty directories, Unicode and literal bracket filenames | Covered in synthetic tests |
| User-set 1–1,440 minute checking interval | Implemented; scheduler unit tests and Windows acceptance |
| Immediate manual check, pause, resume, retry | Implemented |
| Independent background agent | Windows named-pipe acceptance passed; packaged window-close smoke passed |
| Windows remember-password option | User-scoped DPAPI acceptance passed |
| Windows start at login | Implemented; actual login/reboot test still pending |
| Version timeline, directory tree, change list, file history | Implemented; full interactive acceptance still pending |
| Plain-text previews and Canvas node/edge counts | Implemented; binary files require export |
| Bounded unified text diff | Implemented |
| Recover selected files/folders or whole vault | Implemented; exact historical bytes verified in tests |
| Recovery without original database | Demonstrated with synthetic repository |
| Default Forever retention | Implemented |
| Optional explicit finite expiry and 24-hour grace | Implemented; synthetic tests passed; remain in Forever for real data until further qualification |
| Structural and full stored-data integrity checks | Implemented |
| Windows x64 standalone ZIP | Built and exercised in hosted Windows runner |
| Linux x86-64 source preview | Core tests and diagnostic CLI passed; native GUI/IPC not qualified in cloud environment |
| Signed installer, macOS build, tray, native raster/Canvas rendering | Not included in this preview |

## Installation

### Windows 11 x64 (portable packaged preview)

1. Download **VaultHistory-0.1.0-Windows-x64-preview.zip** from the [release page](https://github.com/tanishdt/obsidian-vault-timeline/releases/tag/v0.1.0-preview).
2. Download the accompanying checksum file. Verify the ZIP in PowerShell using the published expected SHA-256:

   ```powershell
   Get-FileHash .\VaultHistory-0.1.0-Windows-x64-preview.zip -Algorithm SHA256
   ```

   The value must match `75f0c08e35a0d916d659a731e7ca8474ef37a9baa7e3e0c486b8ee26b0ff6da5`. A mismatch means do not run the file. The checksum verifies sameness with the tested package; it is not malware certification or a code-signing identity.
3. Extract all files to an ordinary local directory. Keep `VaultHistory.exe`, its `_internal` directory, and every accompanying file together. This is a PyInstaller one-directory distribution, not an independently movable single executable. Do not run it inside the ZIP viewer.
4. Launch `VaultHistory.exe`. The desktop starts its local agent if one is not already running.
5. Create a disposable vault, empty repository directory, and separate recovery destination for the first trial.

No Python installation, manual restic installation, network account or Obsidian plugin is necessary for the packaged build. This is an unsigned preview; Windows security warnings are possible. Do not bypass security warnings for an unverified file.

**Important:** do not put the application files, state directory, repository or recovery output inside the live source folder. Choose a locally available folder, not an online-only file-streaming location. Use an independent physical drive for the repository when possible and retain a second copy. The application checks folder separation but cannot establish that two distinct folders are on distinct physical devices.

### Linux x86-64 — source/diagnostic preview

Requirements: Python 3.12, Tk, a standard local filesystem, and a desktop environment for native UI. Clone and install the pinned restic binary at build time:

```sh
git clone https://github.com/tanishdt/obsidian-vault-timeline.git
cd obsidian-vault-timeline
python3 packaging/fetch-engine.py
./run-linux.sh
```

The fetch script downloads the fixed upstream restic 0.18.1 archive, verifies its pinned SHA-256, extracts a single approved executable, checks the executable digest and refuses to overwrite a mismatched existing binary. Linux unattended secure credential storage is not implemented. Unlock the repository in the session when required.

This release packages Windows only. The cloud Linux environment successfully tested the core and diagnostic CLI but blocked Unix-domain and display sockets; the native Linux GUI was not verified. Windows code and Linux code share the backup/recovery service.

### Updating and removing the application

Before replacing application files, pause scheduled checks, allow any current job to finish, and use **Settings → Quit background agent**. Keep the existing repository and profile independent of the executable folder. Disable login startup before moving or removing the application folder, because the registered startup command refers to the executable path. A portable app does not require deleting a repository to uninstall it.

Do not delete or alter the repository or operational state as a routine upgrade step. Back up both appropriately and verify recovery before testing a new build. Automatic update, installer upgrade, schema migration across future versions and complete clean uninstall have not been qualified yet.

## First-run walkthrough

Start with three folders on a local filesystem:

```text
VaultHistoryTrial/
  SampleVault/            ← source
    .obsidian/
      app.json
    Notes/
      Example.md
      Example.canvas
    Attachments/
      Example.png
  BackupRepository/       ← empty at enrollment
  RecoveredCopies/        ← output parent
```

These paths are examples; use disposable data. None should contain another, and they must not overlap the application profile. If you have a sample image or Canvas, create it in the sample vault. The app will treat those files like any other bytes.

1. **Protect a vault.** From Overview, choose **Protect a vault**, select the sample source and wait for inspection. The app counts ordinary files, totals file bytes, and detects the presence of a top-level `.obsidian` directory. A missing `.obsidian` directory displays a warning, not a requirement that the source be a vault.
2. **Select the repository.** Choose an existing empty local directory. The app will initialise an encrypted restic repository there. An existing repository is not a new enrollment target; use recovery-only opening instead. Never point this step at a directory containing other important material.
3. **Pick the interval.** Enter a whole number from **1 to 1,440 minutes**. Default: 10. One minute is useful for a small controlled experiment; begin more conservatively for a large source.
4. **Review enrollment.** Confirm source and destination paths, file count, estimated size and default Forever retention. The review is also a reminder that intermediate edits not observed by a check cannot be restored.
5. **Create the repository password.** Enter and confirm it. Keep an independent offline record in a password manager or other secure location. There is no password-reset service in Vault History. Windows optionally remembers it using DPAPI for the current Windows account. Local remembered credentials are a convenience; do not treat them as your only password copy.
6. **Wait for the first check.** Intake creates the repository and runs the initial backup, then validates the independently restored tree and hashes. A failure or incomplete result is not a confirmed baseline.
7. **Make a known change.** Modify `Example.md` in the disposable source and use **Check now** or allow the next interval. Expect two complete versions when a change is captured. If nothing changes, another successful check should not increase the number of versions.
8. **Restore the earlier version.** Open History; select the old version and the note, then **Recover selected** into `RecoveredCopies`. Inspect the exported file and confirm the newer source note was not overwritten.
9. **Delete a disposable attachment.** Capture another version and recover the missing attachment from an earlier one. Repeat with a folder and a complete vault export. Open recovered files separately from the original vault.
10. **Verify the repository.** In Settings, use the structural or full stored-data check; preserve an independent copy and keep the password separate.

This walkthrough is a recommendation for evaluating the preview, not a claim that every interactive GUI step has already been automated on hosted Windows. The hosted smoke exercised the actual native window and packaged agent API; UI button-by-button testing remains an open gate.

## Using the application

There are three primary tabs.

### Overview — current protection state

Overview shows the source, repository, retention policy and configured checking interval. It also shows last successful check, last change saved, next scheduled check, snapshot count, repository free space and most recent successful structural/full integrity check. **Check now** starts a manual check. **Browse history** opens the timeline. **Unlock** provides the repository password for the current session or optionally stores it securely on Windows. **Open existing backup** prepares a recovery-only profile.

| Display | Meaning |
|---|---|
| Checked | The last successful complete or unchanged observation |
| Last change saved | The completion time of the latest confirmed new version; an unchanged check does not move it |
| Next check | The agent's next target when protection is active; not a guarantee of exact start time |
| Complete | A newly committed version verified against the observed source |
| Unchanged | The observed source matches the latest confirmed manifest; no new version needed |
| Failed / incomplete | Source, engine or verification did not meet the criteria; investigate before trusting a newly recorded snapshot |
| Locked | Agent does not currently have a repository password |
| Paused | Routine scheduled checks are suspended |
| Overdue | While active, the last successful observation is more than two intervals plus one minute old |

A previously verified backup can still be useful when the latest check fails. An upcoming timestamp or running process, by itself, is not proof of protection. Look for the actual last successful check, not merely the schedule.

### History — inspect before recovering

Select a version in the left pane. The middle pane shows the original file and directory tree, with sizes for files. The right pane shows a plain-text preview, a changed-path list or the output of other inspection tools. The timeline displays pages of 50 snapshots, newest first; **Newer**, **Older** and **Refresh** control browsing. Full identifiers are used internally; shortened labels are for orientation, not deletion or engine commands.

- **Changes** compares the selected complete snapshot's recorded manifest with the preceding available complete manifest. Added, removed, modified and metadata-only paths are distinguished.
- **File history** traces the selected literal path through indexed manifests; it reports changes along that path, not a guaranteed identity across renames. Unknown or incomplete snapshots do not have a confirmed manifest.
- **Compare** compares the currently selected file in the selected snapshot with its previously selected version. Choose a version, switch to another, select a matching file and click Compare. This produces a unified line diff, not a visual Canvas diff.
- For Markdown or other small text files, preview displays text without executing HTML, plugins or scripts. A valid Canvas JSON file can display its node and edge count and JSON contents. This is not a graph renderer.
- Individual text file preview is limited to 2 MiB. Binary/invalid-text files are not rendered; recover them to a separate folder. The combined diff is capped at 200,000 characters and 2,500 lines. Large comparisons require safe exports.

Use **Recover selected** for literal selected paths, including nested descendants when you select a directory. Use **Recover entire vault** for a complete historical tree. Both create a new uniquely named output folder.

### Settings — intentional controls

- **Check every (minutes)** and **Save interval** change the target frequency.
- **Pause 15 min**, **Pause 1 hour**, and **Pause until resumed** suspend the automatic schedule. Manual **Check now** remains an explicit action, and **Resume** makes the next scheduled check due.
- **Keep forever / cancel expiry** disables future automatic expiry.
- **Preview finite retention** previews a days-based policy; enabling it is a separate, explicit irreversible-operation confirmation.
- **Verify repository** runs a structural check; **Full data verification** reads stored data too.
- **Start at Windows login** and **Disable login startup** register or remove explicit per-user Windows startup. The packaged app and remembered password are required for unattended login.
- **Quit background agent** stops protection and closes the window. Just closing the desktop window is not equivalent to quitting.

## How a backup actually works

Vault History uses a pinned restic executable for encrypted, deduplicated storage, plus an independent catalog to record operational facts and per-version manifests. It does **not** implement a proprietary encryption or archive format.

```mermaid
flowchart TD
    A[Scheduled or manual check] --> B[Validate source, repository, engine and profile]
    B --> C[Read and hash supported source tree]
    C --> D{Matches latest confirmed manifest?}
    D -->|Yes, no unresolved newer capture| E[Record successful unchanged check]
    D -->|No| F[Forced restic backup]
    F --> G[Rescan source and validate snapshot identity and tree]
    G --> H{Consistent?}
    H -->|No| I[Record incomplete or failed]
    H -->|Yes| J[Restore new version in private staging with verification]
    J --> K{Same paths, types, sizes and content hashes?}
    K -->|No| I
    K -->|Yes| L[Record confirmed complete version]
    E --> M[Next scheduled check]
    L --> M
    I --> N[Retry with backoff; preserve previous versions]
```

### A check, step by step

1. The service verifies the repository directory identity, the restic configuration's full repository ID, the pinned executable's SHA-256 and version, and the source directory's identity. Source, repository and state must remain separate.
2. It reconciles the catalog with the actual repository. Snapshot IDs present in restic but not known to the database are labelled `unknown`, not silently treated as verified.
3. The source scanner walks the supported ordinary tree and reads every file to calculate SHA-256. Paths, file and directory type, sizes, modification time and mode information are recorded. It checks for mutations while a file or directory is being scanned.
4. If the result matches the latest confirmed manifest and there is no unresolved newer capture, the operation records a successful unchanged check. It does not ask restic to commit a redundant version.
5. If the tree differs, the service uses forced restic backup, identifies the new full snapshot ID, and checks its repository, path and unique vault tag information. The forced option avoids relying only on size and modification-time reuse.
6. The source tree is scanned again. The service compares the before/after manifests, the stored snapshot tree paths, entry types and sizes, and backup status/error information.
7. The new version must restore successfully with restic verification to an application-created staging directory. A fresh scan of the restored bytes is compared with the expected paths, file/directory types, sizes and SHA-256 hashes. This adds read I/O and temporary-space requirements but helps detect a source changing away and back during the capture.
8. Only then does the catalog record confirmed completion and advance the last successful check. If a failure occurs, previous confirmed versions remain available; the new version may be incomplete or unknown and requires review.

Structural verification is also performed on the initial backup. Later periodic structural checks and full verification are distinct from the per-version recovery comparison.

### Why not use timestamps alone?

Files can be edited in place while retaining the same byte count and restored modification time. During engine qualification, the pinned restic version's force/parent/skip-if-unchanged combination produced duplicate unchanged trees. The app therefore compares an independently calculated manifest for unchanged suppression and forces a new capture only when necessary. This is a deliberate engineering trade-off: reliable content observation over minimal read activity.

| Observed event | Expected outcome |
|---|---|
| First enrollment | One verified baseline if the complete source can be captured |
| Same contents and tracked metadata at next check | Successful unchanged check, no new snapshot |
| Equal-length text edit, timestamp restored | Hash difference, new verified version |
| File or directory removed | New version omits it; older retained versions can contain it |
| Empty directory added | New version includes the directory |
| File changes while being read or tree differs before/after | Fail or mark incomplete; do not certify the new version complete |
| Formerly populated source suddenly empty | Refuse automatic empty baseline, investigate source |
| Repository disappears, is replaced or has a different engine ID | Abort instead of silently writing to a different repository |

### Filesystem boundaries

Ordinary files and directories are supported, including dot-prefixed files, vault settings and nested attachments. There is no extension-based exclusion in this preview. Names must be representable as safe relative paths; case-insensitive collisions, unsafe or reserved components, symbolic links, reparse points, network shares on Windows, special files and detected offline placeholders are rejected. The app checks identities and content before important operations, but full Windows volume serial/reparse-point and adversarial path-race hardening are not qualified. Do not treat it as a security boundary against arbitrary processes with access to the same filesystem.

The tool reads saved bytes, not application memory. It does not guarantee snapshot consistency across simultaneously edited files, Windows Volume Shadow Copy semantics, complete ACL/NTFS alternate-stream preservation, or capture of remote placeholders. For a sync-backed vault, make files fully available locally; the tool reads the local view and cannot guarantee remote completeness.

## Scheduling, pause and startup

The background agent and UI are separate. This matters for both performance and backup continuity. Closing the GUI destroys the window, but the agent keeps its queue and schedule alive. The native packaged smoke verified this distinction and reopening the window. The agent is a per-profile local process, not a privileged Windows service; it cannot protect files when the computer is powered off, asleep, signed out or when a required drive is unavailable.

- Interval: integer minutes, **1–1,440**, default **10**.
- A monotonic clock drives due checks. Wall time is used for user-visible timestamps, grace periods and expiry.
- Scheduling is based on check start time. When a successful check runs past the next due time, the next attempt is delayed by 15 seconds instead of starting a simultaneous backup.
- On unsuccessful checks the retry delays are **30, 120, 300, 900 seconds**, capped at 900 seconds. A successful complete or unchanged check resets the failure counter.
- One serialized agent performs repository operations; one profile is locked to avoid simultaneous application instances. The request queue is bounded. The current implementation does not fully qualify idempotency or coalescing of many concurrently submitted requests.
- A large detected wall-clock/monotonic discrepancy makes expiry ineligible for the remainder of that agent session. Full sleep, resume, timezone and clock-adjustment testing remains pending.
- Automatic structural verification is attempted roughly weekly after a successful backup check. Days-based expiry eligibility is considered approximately daily after a successful check, only while enabled and after safety conditions are met.

Windows login startup is explicit. Use the Settings control with the packaged executable and the optional remembered credential. DPAPI was tested on a Windows runner. The login-entry code is present; a real reboot/login and overnight run have not passed an end-to-end acceptance test. Always open the overview and check the actual last successful check after a reboot.

The UI refreshes status periodically. It delegates operations to the agent rather than performing repository operations on the GUI thread. A long operation may delay status responses; the preview does not yet provide fine-grained streaming progress or a tray notification system.

## Retention without hidden deletion

### Forever (default and recommended)

Forever means that the application will not automatically forget a snapshot merely because it has become old, the number of snapshots has increased, or the disk is nearly full. A full disk should be visible as a failure requiring storage management, not handled by silently discarding history. Manually moving, deleting or damaging repository files outside the application is not prevented by Forever.

Checks that do not observe a change do not create redundant snapshots. The restic repository deduplicates data; unchanged content can be shared across historical versions. Forever is a policy about retention, not a guarantee of unlimited storage or that a physical drive can never fail.

### Optional days-based expiry (experimental)

Finite retention is available for users who explicitly choose it, but should remain disabled for valuable data until extended power-loss and destructive-operation testing is complete. Enter an integer from 1 to 36,500 days through **Preview finite retention**. The preview displays a proposed count and a limited list of representative eligible IDs and times.

Expiry uses the completion time of the most recent confirmed version, bounded by current time, as the retention anchor. It removes only versions strictly older than the cutoff and protects the newest snapshot and the last snapshot before that boundary. For instance, with a latest confirmed version on Day 40 and retention of 30 days, versions before Day 10 may qualify, but the closest predecessor before Day 10 is retained. This allows recovery around the boundary.

The application does not equate enabling a preview with permission to remove existing history.

1. A policy preview is generated from current snapshot IDs and the current policy revision against the enrolled repository ID.
2. You explicitly confirm the policy. The preview becomes stale after five minutes; changed eligibility, policy revision or repository identity invalidates it.
3. The first deletion is prevented for **24 hours**. You can select **Keep forever / cancel expiry** during that time or at any later time to stop future expiry.
4. Routine expiry requires a successful recent complete/unchanged check, an intact source identity, matching source manifest, no integrity failure, a recent structural integrity check, an unpaused enrolled source, no detected clock anomaly, and only confirmed eligible snapshots. If any snapshot is unknown, incomplete, or future-dated, the expiry candidate calculation refuses deletion.
5. At execution, the engine lists the exact full IDs. It performs an explicit-ID dry-run and verifies that the output resolves uniquely back to precisely the proposed IDs. Files are not removed through generic wildcard or broad age commands.
6. Expiry processes bounded batches of at most 40 IDs, checks the policy and records the actual removed IDs and policy revision in a receipt. **Forget** removes snapshot references; this preview deliberately does not automatically run `prune` to reclaim repository data.
7. Changing to Forever cannot recreate snapshots already removed. The absence of automatic pruning does not mean a forgotten snapshot remains normally recoverable.

These are implementation safeguards, not a promise of zero risk in every interruption scenario. Do not experiment with finite retention on the only copy of real notes.

## Recovering historical files

### A single deleted or damaged note

Use History and choose a complete snapshot from before the problem. Expand original directories, select the file, and click **Recover selected**. Choose a destination parent separate from the source, repository and state directory. The app confirms version ID, state, selection and location, then exports into a fresh folder such as `Recovered-1a2b3c4d-uniqueid`.

The live source is not the recovery target. Inspect the recovered file, then decide outside the application how to integrate it into the current vault. Keep the new version of the note until you are certain which content to retain.

### Recover a Canvas and its attachments

A Canvas is a JSON document that can reference other files. Select the Canvas and related attachments, or select their containing folders, from the **same historical snapshot**. Original relative paths are preserved. Exporting only a Canvas does not automatically discover all attachment references, and the app does not rewrite links. For a complicated cross-linked structure, a whole-vault export to another folder is safer.

### Whole-vault inspection

Choose **Recover entire vault**, select a separate parent, and wait for verification. The output recreates the historical directory tree. Obsidian can open the recovered folder independently; inspect plugin/configuration content before enabling community plugins and do not unintentionally attach it to the original synchronisation service. The export is a historical copy, not a rollback command.

### Why recovery needs temporary space

The preview restores the whole selected snapshot with restic's verification option into a private staging directory, checks its paths/types/sizes and recorded content hashes if available, and copies the requested literal files and directories to a prepared new output. It checks copied file hashes and the exact selection again before renaming the prepared output into the new recovered directory. Staging is then removed on normal completion or handled failure. A hard termination or power loss may leave temporary material behind; automatic cleanup after every possible crash is not qualified.

This deliberately favours correctness over storage efficiency. Recovering one small note from a 20 GiB version can still require space for the 20 GiB staged restore. The set of selected files needs additional space. The free-space check includes a 16 MiB margin but cannot promise success if parallel applications consume storage. Exported files and staged restored data are plaintext.

### Recovery-only profile

If the original application database is unavailable, choose **Open existing backup** in a fresh profile and enter the repository password. This path does not initialise a repository, does not configure a live source, and starts paused with Forever policy. The app enumerates the repository directly. Previously unseen snapshot IDs are marked unknown to the catalog; the engine can still restore them with verification, but prior application-level completion manifests cannot be magically reconstructed from that database.

If a snapshot is incomplete or unknown, treat it as potentially partial and inspect the export carefully. Do not use the most recent ID blindly simply because its timestamp is newest.

## Recovery without Vault History

The restic repository is the durable recovery boundary. The application database helps index versions, check whether restored content matches a recorded source observation, and preserve operational policy. It is not required to decrypt the repository.

In the event of losing the app, keep the repository directory entirely intact, keep the independent password, obtain the correct compatible restic executable, and work into a **new empty directory**. The commands below are illustrative and require replacing the repository path and choosing a full snapshot ID. Restic can prompt for the password; do not place it in shell history.

```powershell
restic -r "E:\MyVaultBackup\repo" snapshots
restic -r "E:\MyVaultBackup\repo" check
$SnapshotId = Read-Host "Enter the chosen full snapshot ID"
restic -r "E:\MyVaultBackup\repo" ls $SnapshotId
$Output = Join-Path $env:USERPROFILE ("Recovered-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $Output -ErrorAction Stop
restic -r "E:\MyVaultBackup\repo" restore $SnapshotId --target $Output --verify
```

Stop if any step reports a problem. Review recovered names, contents, Canvas relationships and attachments before opening or migrating anything. The engine's listing cannot by itself tell you whether an unknown snapshot was considered complete by the original application.

See the expanded [recovery card](docs/RECOVERY.md) and upstream [restic restore documentation](https://restic.readthedocs.io/en/v0.18.1/050_restore.html). Regularly verify recovery to a separate directory while the existing source and copies still exist. An independent backup of the repository should cover its entire directory, not a selected subset of encrypted files. Pause the agent and wait for idle before copying the repository; verify and restore from the copied repository before relying on it.

## Security and privacy

| Data | Storage / treatment |
|---|---|
| Live vault | Original ordinary files; not encrypted by this application |
| Repository | Encrypted, authenticated restic objects; password required for recovery |
| Operational catalog | SQLite; filenames, paths, hashes, status, job and policy metadata; **not encrypted** |
| Staging/cache | Local working directories; restored plaintext may exist temporarily |
| Exported notes | Ordinary plaintext files in user-selected output directory |
| Windows remembered password | User-scoped DPAPI encrypted credential file; not a replacement for independent password storage |
| Linux password | Session only; no persistent credential-store integration in this preview |
| Agent IPC | Authenticated local Windows named pipe or Linux Unix-domain socket; bounded JSON messages and no HTTP listener |
| Logs and external transmission | Operational data stays local; no telemetry, account service or remote backup integration in the app |

The password is supplied to the local restic child process through its environment, not in command-line arguments. Runtime environment variables for cloud storage and restic are filtered so the configured local operation is not silently redirected by inherited environment configuration. Processes with equivalent user access can still pose risks to the user's files, credentials and operational metadata. This preview has not been security audited and does not claim stronger isolation than the current operating-system user/filesystem boundary.

The upstream restic binary and version are verified before repository operations. The application does not automatically fetch a new engine at runtime. The build-time fetcher validates the documented pinned archive and executable digests. The signed checksum file and public key are stored in `bin/`; upstream license is [included](bin/RESTIC-LICENSE). Never install an engine by ignoring a checksum mismatch.

Use an independent repository password and trustworthy storage. Keep the operational profile and any recovery directory out of publicly shared folders. A local backup can fail alongside a source drive or be affected by malware or accidental removal. Repository encryption does not protect a lost password or restore missing data.

## Architecture and data layout

The application uses Python 3.12, Tk/ttk, SQLite and restic 0.18.1. The desktop handles presentation and scheduling requests; the local agent serialises domain operations; the backup engine provides the durable repository format.

```mermaid
flowchart LR
    UI[Tk desktop: Overview / History / Settings] -->|Authenticated JSON IPC| Agent[Local per-profile agent]
    Agent --> Scheduler[Monotonic schedule and retry]
    Agent --> Service[Backup and recovery service]
    Service -->|Read only| Source[Local source vault]
    Service --> Catalog[(SQLite: operational facts)]
    Service -->|Fixed executable + checked commands| Restic[restic 0.18.1]
    Restic --> Repo[(Encrypted repository)]
    Restic --> Stage[Private verified staging]
    Stage --> Export[New recovery directory]
```

| Module | Responsibility |
|---|---|
| `vault_history/ui.py` | Desktop tabs, controls, folder selection, review dialogs, previews and background RPC |
| `vault_history/agent.py` | Per-profile lock, local authenticated IPC, schedule, retry, Windows credential handling and login registration |
| `vault_history/core.py` | Filesystem guards, source manifests, checked restic wrapper, SQLite catalog, verified capture, comparison, export, retention |
| `vault_history/cli.py` | Headless diagnostic operations using the same service and per-profile lock |
| `vault_history/__main__.py` | Command-line entry and agent/desktop launch |
| `packaging/` | Fixed engine fetching, checksum checks and Windows portable build |
| `tests/` | Synthetic unit, integration, Windows acceptance, packaged smoke and benchmark fixtures |
| `docs/` | Qualification logs, benchmark and independent recovery guide |

The default Windows profile is `%LOCALAPPDATA%\VaultHistory\state`. Linux uses `$XDG_DATA_HOME/vault-history` or `~/.local/share/vault-history`. Advanced users can launch a separate profile using `--profile`; one source/repository enrollment per profile is supported. A separate profile is useful for a recovery-only trial. Avoid using multiple profiles concurrently against the same repository: cross-profile operational coordination has not been qualified.

Typical profile data:

```text
state/
  catalog.sqlite            # config, snapshots, jobs, receipts
  catalog.sqlite-wal        # SQLite write-ahead journal, while present
  agent.key                 # local IPC authentication material
  agent.lock                # per-profile instance lock
  credential.dpapi          # optional, Windows only
  cache/                    # restic local cache
  backup-verify-*/          # temporary private per-version restore during verification
```

The actual restic repository is separate, user-chosen, and owned by restic. Do not edit its internals. The SQLite catalog uses write-ahead logging and full synchronous mode. A snapshot ID maps to engine timestamp, status, completion and optional observed manifest. The catalog records job start/end outcomes and retention receipts. Reconciliation lists actual IDs, labels unrecognised snapshots unknown, removes stale index rows for snapshots that no longer exist, and marks outstanding running jobs uncertain. This permits discovery after an interruption; it does not amount to a fully crash-atomic two-phase commit across SQLite and restic.

This separation deliberately keeps the ability to restore independent of a particular UI framework or catalog schema.

## Storage and performance

Historical versioning does not create a complete plaintext folder copy for every retained version. Restic stores deduplicated data in an encrypted repository. The precise size depends on changed bytes, compression, encryption overhead, metadata and data uniqueness. Frequent changes to large binary files may grow storage faster than frequent changes to small notes. The catalog also stores per-version manifests; long histories can grow both the repository and catalog.

Three places need space:

1. **Repository volume:** initial and unique stored data plus metadata and restic overhead. The backup service refuses to proceed when its preflight detects less than a 16 MiB minimum margin; this is not a complete prediction of the eventual repository growth.
2. **Profile volume:** catalog/cache and a full temporary restored version for each new-version verification.
3. **Recovery destination volume:** full staging restore, selected output and a safety margin. Whole-vault recovery may require approximately two logical copies temporarily.

The 5,000-file Linux benchmark contained 2,106,342,802 logical bytes (roughly 2.1 GB), including a deliberately repetitive large file. Results were approximately:

| Workload | Observed elapsed time |
|---|---:|
| Initial backup plus independent verified restore | 21.967 s |
| Unchanged full-content check | 3.454 s |
| Change four small notes plus independent verified restore | 16.742 s |
| Verified single-file export (with full staging) | 6.384 s |
| Full stored-data integrity read | 1.258 s |

These numbers are from **one synthetic run on a Linux cloud computer**, not a Windows benchmark, p95 latency, nor a promise about a real vault. The large file was intentionally repetitive and highly deduplicable; the resulting stored-data amount and integrity time are not representative of a vault with 2 GiB of unique images, recordings and PDFs. See [raw benchmark results](docs/final-benchmark-log.jsonl). Short target intervals trade battery, disk I/O and CPU for more opportunities to capture intermediate states. For large vaults, choose an interval that leaves time for every independent complete-version verification.

## Failure handling and troubleshooting

### When a check fails

| Symptom | Likely cause or next safe action |
|---|---|
| Repository is locked | Use **Unlock** with the correct independently stored password |
| Unavailable source or repository | Check whether original local directories and drive are mounted; do not initialise a replacement in their place |
| Directory/repository identity changed | Investigate path or disk replacement. Do not bypass validation or point the existing enrollment at an unrelated folder |
| Previously populated source now empty | Verify sync/local availability. Preserve the existing repository rather than capturing an accidental empty baseline |
| Link/offline placeholder or unsupported path | Make ordinary local files available; avoid links, reparse points and unsupported names. Do not silently discard missing files |
| Source changed during read | Let the operation retry when the source is stable. If edits are frequent, choose a sensible interval |
| Insufficient staging space | Free unrelated space or choose appropriately sized independent storage; don't delete old snapshots just to make a failed check appear successful |
| New version incomplete/unknown | Do not count it as a confirmed recovery point. Inspect earlier confirmed versions and perform another check |
| Integrity failure | Preserve repository and password; verify independent copies. The app blocks subsequent normal backup checks until successful verification |
| Engine checksum/version mismatch | Obtain the correct verified build from the official release or build process. Do not disable the check |
| No new version after check | If state is Unchanged, this is expected for matching content and tracked metadata |
| Window closed but agent still running | Intended. Reopen the app, or use Settings → Quit background agent |
| Already enrolled | The profile is bound to one enrollment. Use a separate profile for a different source or recovery-only access |
| Cannot preview binary or large file | Recover a copy into a separate directory for inspection |
| Output parent overlaps source/repository/profile | Select a separate existing local directory |
| Old versions are not disappearing | Forever is default; optional finite expiry is deliberately conditional and no automatic prune occurs |

A failed check or disk outage may mean there is a gap in your history. Never present the scheduled time as proof that a backup succeeded. The repository itself may contain a newly committed but unconfirmed version after an interruption; reconciliation labels it unknown. The interface can still enumerate repository snapshots but may not have confirmed manifest history for them. Do not automatically forget unknown snapshots.

If a crash leaves an application-created staging directory, first ensure the agent has stopped and no job is still using it. Investigate and preserve evidence if uncertain. Never remove similarly named user directories or repository contents as part of manual cleanup.

### Report a reproducible issue

Use a synthetic directory containing only the minimum files needed to reproduce the fault. Include the app version, OS, whether packaged/source, interval, precise operation, state shown, and steps to reproduce. If relevant, report the names and types of test files, not personal content. Do not share repository passwords, state databases, recovery exports, IPC keys, credential files or real vault contents. An issue can use anonymised synthetic names and a screenshot with private paths redacted.

## Testing and qualification

Qualification is deliberately a combination of tests, actual restores and packaging, rather than only checking whether the application starts.

| Test layer | Observed result |
|---|---|
| Linux development computer, unit + integrations | **21/21 passed** |
| GitHub-hosted Ubuntu | **21/21 passed** |
| GitHub-hosted Windows | **20 passed, 1 POSIX-specific symlink test skipped** |
| Windows named-pipe and DPAPI test suite | **2/2 passed** |
| Packaged Windows x64 native smoke | **1/1 passed**, 18.827 s |
| Windows packaging | Completed; artifact uploaded and downloaded; outer/inner ZIP and bundled restic SHA-256 verified |
| Independent recovery | Restored two historical byte sequences from a synthetic repository without the original catalog |
| Scale experiment | 5,000 synthetic files, 2.1 GB logical size; verified restore and change checks measured |

[View the successful hosted workflow run](https://github.com/tanishdt/obsidian-vault-timeline/actions/runs/52379141851) · [Detailed qualification record](docs/QUALIFICATION.md) · [Linux final test log](docs/final-test-log.txt).

Test coverage includes initial capture, unchanged suppression, equal-size edit with preserved mtime, deleted files, empty directories, hidden configuration, literal paths with brackets and Unicode, unsupported links on POSIX, wrong repository/source identities, exact selected/full restore, independent recovery without the original database, Forever retention/default policy, finite expiry safeguards on disposable repositories, corrupted data detection, unknown snapshot reconciliation and pure scheduling behavior.

The actual packaged Windows executable was launched in a clean hosted Windows job with a temporary synthetic vault and repository. The native window became visible. The package created two historical versions using its agent API, exported the earlier file with exact expected bytes without modifying the source, closed the window while the agent remained running, and reopened the window. Windows-specific acceptance separately verified the user-scoped DPAPI credential and named-pipe agent startup/restart. The packaged smoke used the agent API for operations, not mouse clicks through every UI control; it is important not to overstate that result.

No real or personal vault was accessed. Native Obsidian on Linux could not be launched in the cloud environment because the display/socket infrastructure was unavailable. This is a standalone filesystem backup tool; compatibility with typical vault contents was tested using synthetic Markdown, Canvas JSON, configuration and attachments, not with a live Obsidian UI.

### Preview qualification is not production qualification

A passing synthetic suite is evidence for covered cases, not assurance about every file, driver, filesystem, machine or crash timing. Before trusting the product with valuable real history, complete independent recovery from a second physical copy, extended scheduled operation, reboot/login tests, disk disconnects and abrupt termination tests. Test the distinction between an incomplete backup and a confirmed version. A recovery plan must work even when the application is unavailable.

## Development and reproducible packaging

For source development on a supported architecture, use the pinned engine fetcher before running code or tests. On Windows the source preview can launch via `run-windows.cmd` after installing Python 3.12 with Tk and running `py -3.12 packaging/fetch-engine.py`.

```sh
python3 packaging/fetch-engine.py
python3 -m unittest discover -s tests -v
PYTHONPATH=. python3 tests/benchmark.py
```

The benchmark creates large synthetic files; ensure the scratch disk has sufficient free space. For a Windows runner:

```powershell
py -3.12 packaging/fetch-engine.py
py -3.12 -m unittest discover -s tests -v
py -3.12 -m unittest discover -s tests -p windows_acceptance.py -v
.\packaging\build-windows.ps1
py -3.12 -m unittest discover -s tests -p packaged_windows_smoke.py -v
```

The packaging script creates a virtual environment, installs the specified PyInstaller version, reruns the integration suite, verifies the engine and builds a PyInstaller one-directory app. The output ZIP contains the runtime and restic executable. The release workflow publishes the **exact prior hosted test artifact** after checking its expected ZIP hash, rather than replacing it with an untested new build. Build environment dependencies are not fully lockfile-qualified for bit-identical reproduction; exact released artifact hashes are published separately.

### Headless diagnostic interface

The source-only CLI uses one operation at a time and shares the same per-profile lock. Quit the desktop agent for that profile before using it. It prompts for the password for repository operations; status alone does not require one. Use only separate disposable paths:

```sh
mkdir -p /tmp/vh-example/{vault,repo,recovered}
printf 'First version\n' > /tmp/vh-example/vault/Note.md
python3 -m vault_history.cli --profile /tmp/vh-example/profile enroll /tmp/vh-example/vault /tmp/vh-example/repo
python3 -m vault_history.cli --profile /tmp/vh-example/profile snapshots
python3 -m vault_history.cli --profile /tmp/vh-example/profile check
python3 -m vault_history.cli --profile /tmp/vh-example/profile verify --full
```

Use the full returned snapshot identifier for `tree` or `export`:

```sh
python3 -m vault_history.cli --profile /tmp/vh-example/profile tree FULL_SNAPSHOT_ID
python3 -m vault_history.cli --profile /tmp/vh-example/profile export FULL_SNAPSHOT_ID /tmp/vh-example/recovered Note.md
```

For recovery-only access to an existing independent test repository, use a fresh profile and `open` instead of `enroll`. The CLI is diagnostic, not the intended persistent scheduler; the desktop agent owns unattended checks. Follow the normal path separation and recovery warnings even in headless use.

### Provenance

Restic 0.18.1: [official release](https://github.com/restic/restic/releases/tag/v0.18.1) · [official verification instructions](https://restic.readthedocs.io/en/v0.18.1/020_installation.html).

| Binary | Pinned executable SHA-256 |
|---|---|
| Linux x86-64 restic | `01143daba61a1dc8afb0cb3d03ba83e6b118f55b6b146b27473a09efc3df13d6` |
| Windows x64 restic.exe | `034b7bf67a23049d30d58ddf4fb318239726cc74728b80bff876de824f2fc786` |

The upstream SHA256SUMS signature was verified with fingerprint `CF8F18F2844575973F79D4E191A6868BD3F7A907`, independently matched to the official documentation. The local GPG trust database did not certify the key. See [signature verification output](docs/engine-signature.txt), [upstream checksums](bin/SHA256SUMS), and the [upstream license](bin/RESTIC-LICENSE).

## Roadmap and known limitations

The initial objective is a dependable local timeline, with recovery independent of the desktop app. The following remain explicit release gates, not promises of already shipped features:

- A long-running synthetic Windows agent trial and a real login/reboot/resume test; prove elapsed interval behavior across missed checks, shutdown, sleep and unavailable disks.
- Crash injection before and after engine commit, catalog update, verification and recovery rename; reconcile interrupted jobs and staging without incorrectly certifying or deleting anything.
- Locked-file, full-disk, Windows volume identity, reparse-point, long-path, and same-user IPC ACL qualification; no misleading success when source coverage is incomplete.
- Full button-by-button desktop acceptance and usability testing, reliable tray, pause/resume notification, progress and error reporting.
- Large-history catalog scalability and paging, performance measurement on representative unique attachments, resource usage, queued-request idempotency and expiry audit visibility.
- Expanded synthetic expiry boundary, concurrent mutation and power-loss tests; avoid automatic destructive maintenance until safety evidence is sufficient.
- Safe raster preview, richer Canvas/data-aware comparison, calendar filtering, explicit dependency-aware restore and independently qualified platform builds.
- Maintainable signed Windows installer, documented upgrade/migration, clean removal, and further reproducible-build work.
- A multi-day disposable pilot with actual restores at the end, followed by staged real-world usage only when independent backup and explicit permission are in place.

Not supported: automated in-place restore, browser/phone app, cloud repository integration, live editors' unsaved buffers, streamed placeholders, every keystroke version, operating-system-level whole machine snapshots, and automatic history deletion to free disk space. Do not interpret a future roadmap item as available in this version.

## Contributing and attribution

Issues and pull requests are welcome. Focus on small reproducible fixtures and recovery evidence; do not attach private vaults or credentials. Changes affecting path validation, repository commands, retention or restoration must include targeted tests and should be exercised on disposable repositories before approval. Be very careful with any change that can remove stored history or report an unverified version as successful.

The application is maintained by **Tanish Vijay** ([tanish.digital](https://tanish.digital)). Please attribute reuse to this project. Upstream restic and other bundled third-party components retain their own licensing terms; no change to their licenses is implied. The source is published for inspection, development and review.

---

**Make the backup, verify the backup, and practise restoring the backup.** A trustworthy history tool is measured by what it can actually recover, not by how many snapshots it claims to have created.
