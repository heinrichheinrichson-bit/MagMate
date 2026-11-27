param(
    [string]$BuildDirectory = ".magmate-build"
)
$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    python -m PyInstaller --noconfirm --clean --onefile --windowed --name MagMate-Windows --icon "$PSScriptRoot/magmate.ico" --add-data "$PSScriptRoot/demo.json;." --add-data "$PSScriptRoot/logo.png;." --add-data "$PSScriptRoot/magmate.ico;." --distpath "$BuildDirectory/dist" --workpath "$BuildDirectory/work" --specpath "$BuildDirectory" app.py
    if ($LASTEXITCODE -ne 0) { throw "MagMate-Build fehlgeschlagen." }
}
finally {
    Pop-Location
}
