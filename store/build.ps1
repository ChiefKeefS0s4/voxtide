# Builds dist\Voxtide-<version>.msix, the package for the Microsoft Store. It is not signed, Microsoft does that.
# Needs Python with requirements.txt and the Windows SDK (makeappx, makepri).
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
$version = python tools/check.py version
$tools = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\10.*\x64\makeappx.exe" | Sort-Object { [version]$_.Directory.Parent.Name } | Select-Object -Last 1
if (-not $tools) { throw 'The Windows SDK is missing.' }

$env:VOXTIDE_STORE = '1'
python -m PyInstaller --noconfirm --clean --log-level WARN voxtide.spec
if ($LASTEXITCODE) { throw 'The program could not be built.' }
Remove-Item Env:VOXTIDE_STORE

$folder = 'dist\store'
$names = Get-Content store\identity.json -Raw -Encoding UTF8 | ConvertFrom-Json
$text = (Get-Content store\AppxManifest.xml -Raw -Encoding UTF8).Replace('@NAME@', $names.name).Replace('@PUBLISHER@', $names.publisher).Replace('@MAKER@', $names.maker).Replace('@TITLE@', $names.title).Replace('@VERSION@', $version)
[IO.File]::WriteAllText("$PWD\$folder\AppxManifest.xml", $text)
Copy-Item store\Assets $folder -Recurse -Force
# The index of all pictures, so Windows finds the right size.
& "$($tools.DirectoryName)\makepri.exe" createconfig /cf dist\pictures.xml /dq en-US /o | Out-Null
& "$($tools.DirectoryName)\makepri.exe" new /pr "$folder" /cf dist\pictures.xml /mn "$folder\AppxManifest.xml" /of "$folder\resources.pri" /o | Out-Null
if ($LASTEXITCODE) { throw 'The pictures could not be listed.' }
& $tools.FullName pack /d $folder /p "dist\Voxtide-$version.msix" /o | Select-Object -Last 3
if ($LASTEXITCODE) { throw 'The package could not be made.' }
"Done: dist\Voxtide-$version.msix"