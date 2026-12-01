param([string]$Python = 'python')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path $PSScriptRoot)

$version = (& $Python -c "import tomllib; print(tomllib.load(open('pyproject.toml', 'rb'))['project']['version'])")
if ($LASTEXITCODE -ne 0) { throw 'Build requires Python 3.11+.' }
& $Python -c "import struct,sys; sys.exit(int(struct.calcsize('P') != 8 or sys.platform != 'win32'))"
if ($LASTEXITCODE -ne 0) { throw 'Build requires 64-bit Windows Python.' }
$bundleArgs = @('--noconfirm', '--clean', '--name', 'SherlockLocal',
    '--paths', '.', '--distpath', 'dist', '--workpath', 'build/windows',
    '--specpath', 'build', '--collect-data', 'sherlock_project',
    '--collect-data', 'sherlock_local', '--collect-submodules', 'uvicorn')
& $Python -m PyInstaller @bundleArgs scripts/windows_launcher.py
if ($LASTEXITCODE -ne 0) { throw 'Application packaging failed.' }
Copy-Item -LiteralPath LICENSE,THIRD_PARTY_NOTICES.md -Destination dist/SherlockLocal
& $Python scripts/bundle_notices.py dist/SherlockLocal
if ($LASTEXITCODE -ne 0) { throw 'License notices could not be collected.' }
& $Python -c "import shutil; shutil.make_archive('build/sherlock-payload','zip','dist/SherlockLocal')"
if ($LASTEXITCODE -ne 0) { throw 'Application archive failed.' }
$payload = (Resolve-Path -LiteralPath build/sherlock-payload.zip).Path
& $Python -m PyInstaller --noconfirm --onefile --windowed --name "SherlockLocal-$version-Windows-x64-Setup" --distpath dist --workpath build/setup --specpath build --add-data "$($payload):." scripts/windows_setup.py
if ($LASTEXITCODE -ne 0) { throw 'Setup packaging failed.' }
Get-FileHash -Algorithm SHA256 -LiteralPath "dist/SherlockLocal-$version-Windows-x64-Setup.exe"
