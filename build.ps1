param(
    [string]$Python = "",
    [string]$Tag = ""
)
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

if (-not $Python) {
    $candidates = @(
        (Join-Path $PSScriptRoot ".venv\Scripts\python.exe"),
        "C:\Users\REX\Desktop\Tsukimi-main\.venv\Scripts\python.exe"
    )
    foreach ($cand in $candidates) {
        if (Test-Path -LiteralPath $cand) {
            $Python = $cand
            break
        }
    }
}

$version = & $Python -c "import sys; sys.path.insert(0,'src'); from updater import VERSION; print(VERSION)"
Write-Host "[1/4] Syntax check for v$version..."
$pyFiles = Get-ChildItem src\*.py, tools\*.py, tools\nienie3d\*.py, tools\parallax\*.py, tests\*.py | ForEach-Object { $_.FullName }
& $Python -m py_compile $pyFiles

Write-Host "[2/4] Running unit tests..."
$env:QT_QPA_PLATFORM = "offscreen"
& $Python -m unittest discover -s tests -v
& $Python src\main.py --self-test

Write-Host "[3/4] Building Nienie.exe..."
& $Python -m PyInstaller nienie_pet.spec --noconfirm --clean --distpath . --workpath build\pyinstaller

Write-Host "[4/4] Packaged --self-test..."
$checkDir = Join-Path $PSScriptRoot ("build\check-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $checkDir | Out-Null
try {
    Copy-Item -LiteralPath "Nienie.exe" -Destination "$checkDir\Nienie.exe"
    $proc = Start-Process -FilePath "$checkDir\Nienie.exe" -ArgumentList "--self-test" -WorkingDirectory $checkDir -WindowStyle Hidden -PassThru -Wait
    if ($proc.ExitCode -ne 0) { throw "Packaged --self-test failed with code $($proc.ExitCode)" }
} finally {
    Remove-Item -LiteralPath $checkDir -Recurse -Force -ErrorAction SilentlyContinue
}

$sha = (Get-FileHash -LiteralPath "Nienie.exe" -Algorithm SHA256).Hash.ToLowerInvariant()
"$sha  Nienie.exe" | Set-Content -LiteralPath "build\Nienie.exe.sha256" -Encoding ascii
Write-Host "Build succeeded: Nienie.exe (SHA-256 $sha)"
