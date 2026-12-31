#Requires -Version 5.1
<#
.SYNOPSIS
  Compile SolarAutoTest into a standalone folder with no .py source.

.DESCRIPTION
  Keeps dist\nuitka-build between runs so Nuitka can rebuild only changed modules.
  Use -CleanCompile to discard the cache and compile everything again.
#>
[CmdletBinding()]
param(
    [string]$OutDir = "",
    [string]$Python = "",
    [switch]$ReuseBuild,
    [switch]$CleanCompile
)

$ErrorActionPreference = "Stop"
$repoRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
if (-not $OutDir) {
    $OutDir = Join-Path $repoRoot "dist\compiled-app"
}
$OutDir = [System.IO.Path]::GetFullPath($OutDir)
if (-not $Python) {
    $Python = Join-Path $repoRoot ".venv\Scripts\python.exe"
}
if (-not (Test-Path -LiteralPath $Python)) {
    throw "Python not found: $Python"
}

function Invoke-NuitkaWithRetry([string[]]$NuitkaArgs, [string]$Label, [string]$ObjectHint) {
    $attempt = 1
    $argsNow = @($NuitkaArgs)
    while ($true) {
        Write-Host ("Nuitka: " + ($argsNow -join " "))
        & $Python (Join-Path $PSScriptRoot "run_nuitka.py") @argsNow
        if ($LASTEXITCODE -eq 0) { return }
        $canReuse = $ObjectHint -and (Test-Path -LiteralPath $ObjectHint)
        if ($attempt -ge 3 -or -not $canReuse) {
            throw ($Label + " failed: " + $LASTEXITCODE)
        }
        Write-Host ($Label + " failed, retrying after the new exe is released ...")
        Start-Sleep -Seconds 15
        if ($argsNow -notcontains "--devel-recompile-c-only") {
            $argsNow += "--devel-recompile-c-only"
        }
        $attempt++
    }
}

function Get-TextSha256([string]$Text) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        $bytes = [System.Text.Encoding]::UTF8.GetBytes($Text)
        return ([System.BitConverter]::ToString($sha.ComputeHash($bytes)) -replace "-", "").ToLowerInvariant()
    }
    finally {
        $sha.Dispose()
    }
}

function Get-AnalysisSourceHash([string]$AnalysisRoot) {
    $files = New-Object System.Collections.Generic.List[string]
    $entry = Join-Path $AnalysisRoot "run_headless.py"
    if (Test-Path -LiteralPath $entry) { [void]$files.Add($entry) }
    $srcRoot = Join-Path $AnalysisRoot "src"
    if (Test-Path -LiteralPath $srcRoot) {
        Get-ChildItem -LiteralPath $srcRoot -Recurse -File -Filter *.py | ForEach-Object {
            [void]$files.Add($_.FullName)
        }
    }
    $lines = foreach ($path in ($files | Sort-Object)) {
        $rel = $path.Substring($AnalysisRoot.Length).TrimStart("\", "/")
        $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant()
        ($rel + "=" + $hash)
    }
    return Get-TextSha256 (($lines -join "`n"))
}

function Read-CompileStamp([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { return $null }
    try {
        return (Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json)
    }
    catch {
        return $null
    }
}

& $Python -c "import nuitka" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing Nuitka ..."
    & uv pip install "nuitka>=4.2" --python $Python
    if ($LASTEXITCODE -ne 0) { throw "Failed to install Nuitka" }
}

$pythonVersion = (& $Python -c "import sys; print(sys.version.split()[0])").Trim()
$nuitkaVersion = (& $Python -c "import nuitka; print(getattr(nuitka, '__version__', 'unknown'))").Trim()

$packages = @(
    "agent", "app", "components", "config", "config_manager", "devices",
    "dialogs", "enums", "infra", "RecPlayer", "setup", "ui_files", "utils"
)
$modules = @(
    "func", "modbus_visa", "scpi_to_modbustcp", "SCPI_Test",
    "DewetronTestPage", "dewetron_autotest", "SCPITestWave"
)

$flagText = @(
    "standalone", "zig", "pyqt5", "console-disable", "runtime-dlls",
    ($packages -join ","),
    ($modules -join ","),
    "compiled_main.py"
) -join "|"
$flagHash = Get-TextSha256 $flagText

$buildRoot = Join-Path $repoRoot "dist\nuitka-build"
$stampPath = Join-Path $buildRoot "compile-stamp.json"
$mainBuild = Join-Path $buildRoot "compiled_main.build"
$mainObject = Join-Path $mainBuild "module.SCPITestWave.o"
$stamp = Read-CompileStamp $stampPath

$compilerChanged = $false
if ($stamp) {
    if ([string]$stamp.python -ne $pythonVersion) { $compilerChanged = $true }
    if ([string]$stamp.nuitka -ne $nuitkaVersion) { $compilerChanged = $true }
    if ([string]$stamp.flags -ne $flagHash) { $compilerChanged = $true }
}

$canReuse = (-not $CleanCompile) -and (Test-Path -LiteralPath $mainBuild) -and (-not $compilerChanged)
if ($ReuseBuild -and -not $canReuse -and -not $CleanCompile) {
    Write-Host "ReuseBuild requested, but no usable cache is available; compiling from scratch"
}
if ($compilerChanged) {
    Write-Host "Compiler or Nuitka flags changed; discarding previous cache"
}

if ($canReuse) {
    Write-Host "Reusing previous Nuitka cache; changed modules will be rebuilt"
    if (-not (Test-Path -LiteralPath $buildRoot)) {
        New-Item -ItemType Directory -Path $buildRoot -Force | Out-Null
    }
} else {
    if (Test-Path $buildRoot) { Remove-Item -Recurse -Force $buildRoot }
    New-Item -ItemType Directory -Path $buildRoot -Force | Out-Null
}

if (Test-Path $OutDir) { Remove-Item -Recurse -Force $OutDir }
New-Item -ItemType Directory -Path $OutDir -Force | Out-Null

$nuitkaArgs = @(
    "--standalone",
    "--zig",
    "--assume-yes-for-downloads",
    "--enable-plugin=pyqt5",
    "--windows-console-mode=disable",
    "--output-dir=$buildRoot",
    "--output-filename=SolarAutoTest.exe",
    "--include-windows-runtime-dlls=yes"
)
foreach ($pkg in $packages) {
    if (Test-Path (Join-Path $repoRoot $pkg)) {
        $nuitkaArgs += "--include-package=$pkg"
    }
}
foreach ($mod in $modules) {
    $nuitkaArgs += "--include-module=$mod"
}
$nuitkaArgs += (Join-Path $PSScriptRoot "compiled_main.py")

function Invoke-MainCompile([switch]$AllowCleanRetry) {
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    Write-Host "Compiling SolarAutoTest.exe ..."
    Push-Location $repoRoot
    try {
        try {
            Invoke-NuitkaWithRetry -NuitkaArgs $nuitkaArgs -Label "SolarAutoTest compile" -ObjectHint $mainObject
        }
        catch {
            if (-not $AllowCleanRetry) { throw }
            Write-Host "Cached compile failed; cleaning cache and compiling again"
            if (Test-Path $buildRoot) { Remove-Item -Recurse -Force $buildRoot }
            New-Item -ItemType Directory -Path $buildRoot -Force | Out-Null
            Invoke-NuitkaWithRetry -NuitkaArgs $nuitkaArgs -Label "SolarAutoTest compile" -ObjectHint $mainObject
        }
    }
    finally {
        Pop-Location
    }
    Write-Host ("[TIME] SolarAutoTest compile {0:n1}s" -f $sw.Elapsed.TotalSeconds)
}

Invoke-MainCompile -AllowCleanRetry:$canReuse

$dist = Join-Path $buildRoot "compiled_main.dist"
if (-not (Test-Path (Join-Path $dist "SolarAutoTest.exe"))) {
    throw "Compiled exe missing: $dist"
}
& robocopy $dist $OutDir /E /NFL /NDL /NJH /NJS /NC /NS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Copy compiled app failed: $LASTEXITCODE" }

$dataDirs = @(
    "cmd_files", "config", "config_files", "dewetron_media", "iot_templates",
    "local_file", "settings", "ui_files", "WT3000E", "QU配置表", "命令"
)
foreach ($name in $dataDirs) {
    $src = Join-Path $repoRoot $name
    if (-not (Test-Path -LiteralPath $src)) { continue }
    $dst = Join-Path $OutDir $name
    & robocopy $src $dst /E /NFL /NDL /NJH /NJS /NC /NS /NP /XF *.py *.pyc *.pyo | Out-Null
    if ($LASTEXITCODE -ge 8) { throw ("Copy data failed: " + $name) }
}

$analysisCandidates = @(
    (Join-Path $repoRoot "..\MyProject\SolarTestDataAnalysisApp\CEI"),
    "E:\MyProject\SolarTestDataAnalysisApp\CEI",
    "E:\SolarTestDataAnalysisApp\CEI"
)
$analysisSrc = $null
foreach ($cand in $analysisCandidates) {
    $full = [System.IO.Path]::GetFullPath($cand)
    if (Test-Path (Join-Path $full "run_headless.py")) {
        $analysisSrc = $full
        break
    }
}
if (-not $analysisSrc) {
    throw "Analysis CEI not found; compiled package would miss report generation"
}

$analysisHash = Get-AnalysisSourceHash $analysisSrc
$analysisBuild = Join-Path $buildRoot "analysis"
$analysisDist = Join-Path $analysisBuild "run_headless.dist"
$analysisExe = Join-Path $analysisDist "run_headless.exe"
$reuseAnalysis = $canReuse -and $stamp -and ([string]$stamp.analysis_src -eq $analysisSrc) -and ([string]$stamp.analysis_hash -eq $analysisHash) -and (Test-Path -LiteralPath $analysisExe)

$analysisWatch = [System.Diagnostics.Stopwatch]::StartNew()
if ($reuseAnalysis) {
    Write-Host "Analysis sources unchanged; reusing previous run_headless.exe"
} else {
    New-Item -ItemType Directory -Path $analysisBuild -Force | Out-Null
    Write-Host "Compiling run_headless.exe ..."
    Push-Location $analysisSrc
    try {
        $env:PYTHONPATH = (Join-Path $analysisSrc "src")
        Invoke-NuitkaWithRetry -NuitkaArgs @(
            "--standalone", "--zig", "--assume-yes-for-downloads",
            "--windows-console-mode=force",
            "--output-dir=$analysisBuild",
            "--output-filename=run_headless.exe",
            "--include-package=mypkg",
            (Join-Path $analysisSrc "run_headless.py")
        ) -Label "Analysis compile" -ObjectHint (Join-Path $analysisBuild "run_headless.build")
    }
    finally {
        Pop-Location
    }
}
Write-Host ("[TIME] Analysis step {0:n1}s" -f $analysisWatch.Elapsed.TotalSeconds)

if (-not (Test-Path -LiteralPath $analysisExe)) {
    throw "Compiled analysis exe missing: $analysisExe"
}
$analysisOut = Join-Path $OutDir "bundled_analysis"
New-Item -ItemType Directory -Path $analysisOut -Force | Out-Null
& robocopy $analysisDist $analysisOut /E /NFL /NDL /NJH /NJS /NC /NS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "Copy compiled analysis failed" }
foreach ($name in @("resources")) {
    $src = Join-Path $analysisSrc $name
    if (Test-Path $src) {
        & robocopy $src (Join-Path $analysisOut $name) /E /NFL /NDL /NJH /NJS /NC /NS /NP /XF *.py *.pyc | Out-Null
    }
}
$mypkgSrc = Join-Path $analysisSrc "src\mypkg"
if (Test-Path -LiteralPath $mypkgSrc) {
    & robocopy $mypkgSrc (Join-Path $analysisOut "mypkg") /E /NFL /NDL /NJH /NJS /NC /NS /NP /XF *.py *.pyc *.pyo | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "Copy analysis data failed" }
}
foreach ($name in @("all_data.json")) {
    $src = Join-Path $analysisSrc $name
    if (Test-Path $src) { Copy-Item -Force $src (Join-Path $analysisOut $name) }
}

$leaks = @(Get-ChildItem -LiteralPath $OutDir -Recurse -File -Include *.py, *.pyc, *.pyo -ErrorAction SilentlyContinue)
if ($leaks.Count -gt 0) {
    $sample = ($leaks | Select-Object -First 8 | ForEach-Object { $_.FullName }) -join "; "
    throw ("Compiled package still contains Python source: " + $sample)
}
if (-not (Test-Path (Join-Path $OutDir "SolarAutoTest.exe"))) {
    throw "SolarAutoTest.exe missing after compile"
}
if (-not (Test-Path (Join-Path $analysisOut "run_headless.exe"))) {
    throw "run_headless.exe missing after compile"
}

$stampOut = [ordered]@{
    python = $pythonVersion
    nuitka = $nuitkaVersion
    flags = $flagHash
    analysis_src = $analysisSrc
    analysis_hash = $analysisHash
    built = (Get-Date -Format "yyyy-MM-dd HH:mm:ss")
}
($stampOut | ConvertTo-Json) | Set-Content -LiteralPath $stampPath -Encoding UTF8
Write-Host ("[OK] Compiled app: " + $OutDir)
