#Requires -Version 5.1
# 无黑窗启动：更新进度只走 Check-And-Update 自己的窗口，过程写进 update.log。
$ErrorActionPreference = "Continue"
$root = $PSScriptRoot
if (-not $root) { $root = (Get-Location).Path }
Set-Location -LiteralPath $root

function Write-Ops([string]$Message) {
    try {
        $line = (Get-Date -Format "yyyy-MM-dd HH:mm:ss") + " " + $Message
        Add-Content -LiteralPath (Join-Path $root "update.log") -Value $line -Encoding UTF8
    } catch {}
}

$upd = Join-Path $root "Check-And-Update.ps1"
if (Test-Path -LiteralPath $upd) {
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $upd -InstallDir $root
    if ($LASTEXITCODE -eq 10) {
        Write-Ops "update applied, restart launcher"
        Start-Process -FilePath "powershell.exe" -ArgumentList @(
            "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
            "-File", $PSCommandPath
        ) -WindowStyle Hidden | Out-Null
        exit 0
    }
}

$localRoot = ""
$ptr = Join-Path $root "runtime_root.txt"
if (Test-Path -LiteralPath $ptr) {
    try { $localRoot = ((Get-Content -LiteralPath $ptr -TotalCount 1) + "").Trim() } catch {}
}
if (-not $localRoot) {
    $base = $env:LOCALAPPDATA
    if (-not $base) { $base = Join-Path $env:USERPROFILE "AppData\Local" }
    $localRoot = Join-Path $base "SolarAutoTestRuntime"
}
$env:UV_PROJECT_ENVIRONMENT = Join-Path $localRoot ".venv"
$env:UV_PYTHON_INSTALL_DIR = Join-Path $localRoot "python"
$env:UV_CACHE_DIR = Join-Path $localRoot "uv-cache"
if (-not $env:UV_DEFAULT_INDEX) { $env:UV_DEFAULT_INDEX = "https://mirrors.aliyun.com/pypi/simple/" }
if (-not $env:UV_PYTHON_INSTALL_MIRROR) {
    $env:UV_PYTHON_INSTALL_MIRROR = "https://cdn.npmmirror.com/binaries/python-build-standalone"
}
New-Item -ItemType Directory -Force -Path $localRoot | Out-Null

$uv = Join-Path $root "tools\uv.exe"
$helpers = Join-Path $root "Install-PathHelpers.ps1"
$compiled = Join-Path $root "SolarAutoTest.exe"
$entry = Join-Path $root "SCPITestWave.py"
$py = Join-Path $env:UV_PROJECT_ENVIRONMENT "Scripts\python.exe"
if (-not (Test-Path -LiteralPath $compiled) -and -not (Test-Path -LiteralPath $entry)) {
    Write-Ops "SolarAutoTest.exe and SCPITestWave.py missing"
    exit 1
}

# 更新脚本里已经同步过环境。这里再同步一次，窗口已经关掉，用户会觉得卡住。
if (-not (Test-Path -LiteralPath $compiled) -and -not (Test-Path -LiteralPath $py)) {
    Write-Ops "python missing, sync runtime"
    if ((Test-Path -LiteralPath $uv) -and (Test-Path -LiteralPath $helpers)) {
        try {
            . $helpers
            Sync-SolarAutoTestRuntime -UvExe $uv -ProjectDir $root
        } catch {
            Write-Ops ("sync failed: " + $_.Exception.Message)
        }
    }
}

$env:SOLARAUTOTEST_SKIP_STARTUP_UPDATE = "1"

function Show-OpeningSplash([string]$Text) {
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    try { [System.Windows.Forms.Application]::EnableVisualStyles() } catch {}
    $bg = [System.Drawing.Color]::FromArgb(244, 246, 249)
    $cardColor = [System.Drawing.Color]::White
    $ink = [System.Drawing.Color]::FromArgb(15, 23, 42)
    $muted = [System.Drawing.Color]::FromArgb(100, 116, 139)
    $accent = [System.Drawing.Color]::FromArgb(13, 148, 136)
    $form = New-Object System.Windows.Forms.Form
    $form.Text = "SolarAutoTest"
    $form.FormBorderStyle = "None"
    $form.StartPosition = "CenterScreen"
    $form.Size = New-Object System.Drawing.Size(460, 148)
    $form.TopMost = $true
    $form.ShowInTaskbar = $false
    $form.BackColor = $bg
    $form.Font = New-Object System.Drawing.Font("Microsoft YaHei UI", 9)
    $icon = Join-Path $root "ui_files\logo.ico"
    if (Test-Path -LiteralPath $icon) {
        try { $form.Icon = New-Object System.Drawing.Icon($icon) } catch {}
    }
    $card = New-Object System.Windows.Forms.Panel
    $card.Location = New-Object System.Drawing.Point(12, 12)
    $card.Size = New-Object System.Drawing.Size(436, 124)
    $card.BackColor = $cardColor
    $strip = New-Object System.Windows.Forms.Panel
    $strip.Location = New-Object System.Drawing.Point(0, 0)
    $strip.Size = New-Object System.Drawing.Size(4, 124)
    $strip.BackColor = $accent
    $card.Controls.Add($strip)
    $brand = New-Object System.Windows.Forms.Label
    $brand.Text = "SolarAutoTest"
    $brand.Location = New-Object System.Drawing.Point(24, 18)
    $brand.Size = New-Object System.Drawing.Size(280, 24)
    $brand.Font = New-Object System.Drawing.Font("Microsoft YaHei UI", 12, [System.Drawing.FontStyle]::Bold)
    $brand.ForeColor = $ink
    $brand.BackColor = $cardColor
    $card.Controls.Add($brand)
    $label = New-Object System.Windows.Forms.Label
    $label.Text = $Text
    $label.Location = New-Object System.Drawing.Point(24, 50)
    $label.Size = New-Object System.Drawing.Size(390, 26)
    $label.Font = New-Object System.Drawing.Font("Microsoft YaHei UI", 10)
    $label.ForeColor = $ink
    $label.BackColor = $cardColor
    $card.Controls.Add($label)
    $hint = New-Object System.Windows.Forms.Label
    $hint.Text = "主窗口出现后这个提示会自动关掉"
    $hint.Location = New-Object System.Drawing.Point(24, 82)
    $hint.Size = New-Object System.Drawing.Size(390, 22)
    $hint.ForeColor = $muted
    $hint.BackColor = $cardColor
    $card.Controls.Add($hint)
    $form.Controls.Add($card)
    $form.Show()
    [System.Windows.Forms.Application]::DoEvents()
    return $form
}

function Test-MainAppOpen {
    if (-not ("SatOpenWin" -as [type])) {
        Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;
public class SatOpenWin {
  public delegate bool EnumProc(IntPtr hWnd, IntPtr lParam);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc lpEnumFunc, IntPtr lParam);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);
}
"@
    }
    $script:satMainOpen = $false
    $cb = [SatOpenWin+EnumProc]{
        param($h, $l)
        if (-not [SatOpenWin]::IsWindowVisible($h)) { return $true }
        $sb = New-Object System.Text.StringBuilder 256
        [void][SatOpenWin]::GetWindowText($h, $sb, 256)
        $title = $sb.ToString()
        if ($title.StartsWith("自动化测试")) {
            $script:satMainOpen = $true
            return $false
        }
        return $true
    }
    try { [void][SatOpenWin]::EnumWindows($cb, [IntPtr]::Zero) } catch {}
    return [bool]$script:satMainOpen
}

$splash = $null
$opened = $false
try {
    $splash = Show-OpeningSplash "正在打开软件，请稍候..."
    $exe = $null
    $argList = @()
    if (Test-Path -LiteralPath $compiled) {
        $exe = $compiled
    } else {
        $argList = @($entry)
        $pyw = Join-Path $env:UV_PROJECT_ENVIRONMENT "Scripts\pythonw.exe"
        if (Test-Path -LiteralPath $pyw) {
            $exe = $pyw
        } elseif (Test-Path -LiteralPath $py) {
            $exe = $py
        } elseif (Test-Path -LiteralPath $uv) {
            $exe = $uv
            $argList = @("run", "--frozen", "--offline", "python", "SCPITestWave.py")
        }
    }
    if (-not $exe) {
        Write-Ops "no python interpreter"
        throw "没有找到 Python，无法打开软件"
    }
    # pythonw 没有黑窗口。主程序入口已把空的 stdout 接到空设备，避免第一行 print 把进程打退出。
    if ($argList -and $argList.Count -gt 0) {
        $proc = Start-Process -FilePath $exe -ArgumentList $argList -WorkingDirectory $root -PassThru
    } else {
        $proc = Start-Process -FilePath $exe -WorkingDirectory $root -PassThru
    }
    Write-Ops ("started python pid=" + $proc.Id)
    $deadline = (Get-Date).AddSeconds(45)
    while ((Get-Date) -lt $deadline) {
        try { $proc.Refresh() } catch {}
        if ($proc.HasExited) { break }
        if (Test-MainAppOpen) { break }
        [System.Windows.Forms.Application]::DoEvents()
        Start-Sleep -Milliseconds 200
    }
    if ($proc.HasExited) {
        Write-Ops ("python exited " + $proc.ExitCode)
        throw ("软件启动后立刻退出，退出码 " + $proc.ExitCode)
    }
    Write-Ops "主窗口已打开"
    $opened = $true
} catch {
    Write-Ops ("start failed: " + $_.Exception.Message)
    try {
        Add-Type -AssemblyName System.Windows.Forms
        [System.Windows.Forms.MessageBox]::Show([string]$_.Exception.Message, "SolarAutoTest") | Out-Null
    } catch {}
    exit 1
} finally {
    if ($splash) {
        try { $splash.Close() } catch {}
    }
}
if ($opened) { exit 0 }
exit 1
