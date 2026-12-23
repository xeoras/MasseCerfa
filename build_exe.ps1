<#
  Construit dist\CerfaMasse.exe (un seul fichier, Windows x64, sans prerequis pour utilisateur final).
  Usage :  powershell -ExecutionPolicy Bypass -File .\build_exe.ps1
#>
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creation de l'environnement virtuel (.venv)..."
    python -m venv .venv
}
$py = ".venv\Scripts\python.exe"
& $py -m pip install --quiet --upgrade pip
& $py -m pip install --quiet -r requirements-dev.txt

Write-Host "Tests..."
& $py -m pytest tests -q -W ignore
if ($LASTEXITCODE -ne 0) { throw "Les tests echouent : build interrompu." }

# Regenere le profil par défaut depuis le PDF officiel puis nettoie les anciens artefacts.
& $py tools\generate_default_profile.py
Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue

& $py -m PyInstaller --noconfirm --clean --onefile --noconsole `
    --name CerfaMasse `
    --collect-data customtkinter `
    --add-data "cerfa_catalog;cerfa_catalog" `
    --exclude-module numpy --exclude-module pandas --exclude-module matplotlib `
    main.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller a echoue." }

$exe = Get-Item "dist\CerfaMasse.exe"
Write-Host ("OK : {0} ({1:N1} Mo)" -f $exe.FullName, ($exe.Length / 1MB))
Get-FileHash $exe.FullName -Algorithm SHA256 | Format-List Hash
