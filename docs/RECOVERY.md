# Recovery card (store independently of source vault)

Repository location: ______________________
Repository password storage location (not the password): ______________________
Verified engine: restic 0.18.1
Last verified restore date: ______________________

If the app or catalog is lost, recover directly with the verified restic executable and password. Choose a new empty folder, never the live vault. The app uses the original contents of the selected folder as the root of each snapshot.

```powershell
$repo = 'E:\VaultHistory\Study\repo'
restic -r $repo snapshots
restic -r $repo check
$id = Read-Host 'Enter the chosen FULL snapshot ID'
restic -r $repo ls $id
$target = Join-Path $env:USERPROFILE ('Recovered-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $target -ErrorAction Stop
restic -r $repo restore $id --target $target --verify
```

Run one step at a time; stop on errors. Do not assume latest is good after interruption. The independent repository doesn't necessarily preserve the application's complete/incomplete labels. Inspect recovered files first, then review restored plugins before opening the folder in Obsidian. Use an independent disk copy for physical loss; keep the password separately. For a second repository copy, pause the agent, wait for idle, copy the entire repository to a new folder and test check and restore on that copy; keep the previous verified copy until the new one is tested.
