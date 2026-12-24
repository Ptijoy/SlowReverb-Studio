param(
    [string]$PythonVersion = "3.12",
    [string]$WorkDir = (Join-Path $PSScriptRoot "build")
)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$name = "SlowReverbStudio"
$version = ([regex]::Match((Get-Content "$root\src\studio\__init__.py" -Raw), 'APP_VERSION = "([^"]+)"')).Groups[1].Value
$dist = Join-Path $root "dist"
$venv = Join-Path $WorkDir "venv"
$python = Join-Path $venv "Scripts\python.exe"
$env:PYTHONDONTWRITEBYTECODE = "1"

function Invoke-Checked([string]$Label, [scriptblock]$Command) {
    Write-Host "==> $Label" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Label : echec (code $LASTEXITCODE)" }
}

function Test-Binary([string]$Exe) {
    Write-Host "==> Autotest de $Exe" -ForegroundColor Cyan
    $source = Join-Path $WorkDir "selftest.wav"
    $target = Join-Path $WorkDir "selftest.mp3"
    if (Test-Path $target) { Remove-Item $target }
    Invoke-Checked "Signal de test" { & $ffmpeg -v error -y -f lavfi -i "sine=frequency=440:duration=2" $source }
    $process = Start-Process $Exe -ArgumentList "--selftest", "`"$source`"", "`"$target`"" -Wait -PassThru
    if ($process.ExitCode -ne 0 -or -not (Test-Path $target)) { throw "Autotest en echec : $Exe" }
}

New-Item -ItemType Directory -Force $WorkDir, $dist | Out-Null

if (-not (Test-Path $python)) {
    Invoke-Checked "Creation de l'environnement Python" { py "-$PythonVersion" -m venv $venv }
}
Invoke-Checked "Installation des dependances" { & $python -m pip install --quiet --disable-pip-version-check -r "$root\requirements.txt" }
Invoke-Checked "Tests" { & $python -m unittest discover -s "$root\tests" }
Invoke-Checked "Icone" { & $python "$root\assets\make_icon.py" }

$ffmpeg = Join-Path $WorkDir "ffmpeg.exe"
$bundled = & $python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"
Copy-Item $bundled $ffmpeg -Force

$deno = & $python -c "import deno; print(deno.find_deno_bin())"

$common = @(
    "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN", "--windowed",
    "--name", $name,
    "--icon", "$root\assets\icon.ico",
    "--paths", "$root\src",
    "--add-binary", "$ffmpeg;.",
    "--add-binary", "$deno;.",
    "--add-data", "$root\assets\icon.ico;.",
    "--collect-all", "yt_dlp_ejs",
    "--collect-submodules", "yt_dlp",
    "--exclude-module", "deno",
    "--hidden-import", "pedalboard_native",
    "--collect-submodules", "pedalboard",
    "--exclude-module", "imageio_ffmpeg",
    "--specpath", $WorkDir
)

Invoke-Checked "Executable portable" {
    & $python @common --onefile --workpath "$WorkDir\pyi-onefile" --distpath "$WorkDir\onefile" "$root\src\main.py"
}
$portable = Join-Path $dist "$name-$version-portable.exe"
Copy-Item "$WorkDir\onefile\$name.exe" $portable -Force
Test-Binary $portable

Invoke-Checked "Application pour l'installateur" {
    & $python @common --onedir --workpath "$WorkDir\pyi-onedir" --distpath "$WorkDir\onedir" "$root\src\main.py"
}
Test-Binary "$WorkDir\onedir\$name\$name.exe"

if (-not (Get-Command wix -ErrorAction SilentlyContinue)) {
    Invoke-Checked "Installation de WiX 5" { dotnet tool install --global wix --version 5.0.2 }
    $env:PATH += ";$env:USERPROFILE\.dotnet\tools"
}
if (-not (wix extension list -g | Select-String "WixToolset.UI.wixext")) {
    Invoke-Checked "Extension WiX UI" { wix extension add -g WixToolset.UI.wixext/5.0.2 }
}

$msi = Join-Path $dist "$name-$version-x64.msi"
Invoke-Checked "Installateur MSI" {
    wix build "$root\installer\Product.wxs" -arch x64 -ext WixToolset.UI.wixext -culture fr-FR `
        -d "Version=$version" `
        -d "SourceDir=$WorkDir\onedir\$name" `
        -d "IconFile=$root\assets\icon.ico" `
        -d "LicenseFile=$root\installer\License.rtf" `
        -intermediatefolder "$WorkDir\wix" -pdbtype none -o $msi
}

Write-Host "`nTermine :" -ForegroundColor Green
Get-Item $portable, $msi | ForEach-Object { "{0}  ({1:N0} Mo)" -f $_.FullName, ($_.Length / 1MB) }
