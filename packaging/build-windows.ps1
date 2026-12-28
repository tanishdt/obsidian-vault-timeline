$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
py -3.12 packaging/fetch-engine.py
if ($LASTEXITCODE -ne 0) { throw 'Engine verification failed' }
if ((Get-FileHash bin/restic.exe -Algorithm SHA256).Hash.ToLower() -ne '034b7bf67a23049d30d58ddf4fb318239726cc74728b80bff876de824f2fc786') { throw 'Engine checksum mismatch' }
py -3.12 -m venv .venv
& .venv/Scripts/python.exe -m pip install --disable-pip-version-check 'pyinstaller==6.13.0'
& .venv/Scripts/python.exe -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw 'Tests failed; refusing to package.' }
& .venv/Scripts/python.exe -m PyInstaller --noconfirm --clean --onedir --windowed --name VaultHistory --add-binary 'bin/restic.exe;bin' launch.py
if ($LASTEXITCODE -ne 0) { throw 'Build failed.' }
Copy-Item README.md,docs/RECOVERY.md,bin/RESTIC-LICENSE dist/VaultHistory
Compress-Archive -Path dist/VaultHistory/* -DestinationPath VaultHistory-Windows-x64-preview.zip -Force
