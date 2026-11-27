# -*- coding: utf-8 -*-
<#
.SYNOPSIS
  OsEasy-ToolKit 端到端探测：安装/启动 MMPC 服务 → 9030 下发 → Agent 回连 → 全程留证。

.DESCRIPTION
  分三段，每段都写进 GITHUB_STEP_SUMMARY，失败时打印可定位的诊断：

    1. 环境：OS/位数/PowerShell/Python/管理员身份；
    2. 服务：从 zip 或仓库里取 MMPC，注册为 LocalSystem 服务并启动，确认 UDP 9030 在听；
    3. 链路：优先打真实服务；服务起不来时用 scripts/ci/fake_target.py 冒充 9030，
       仍然把 cmd3 真的执行掉——这样「工具链是否可用」与「MMPC 能否运行」两件事
       分开报告，不会因为安装包缺失就整轮作废。

  链路阶段跑三件事：
    * python 环境诊断（--probe，结果回传并判读）；
    * PowerShell 版 Agent（--mode powershell）；
    * Python 版 Agent（--mode python --py-exe <runner python>）。

.PARAMETER AllowServiceFailure
  服务段失败也继续跑链路并最终返回 0（用于「只想知道能不能跑」的场景）。
#>
[CmdletBinding()]
param(
    [string]$ToolkitDir = $env:GITHUB_WORKSPACE,
    [string]$MmpcZipUrl = $env:INPUT_MMPC_ZIP_URL,
    [string]$MmpcZipSha256 = $env:INPUT_MMPC_ZIP_SHA256,
    [string]$MmpcDir = "C:\MMPC",
    [string]$ServiceName = "MMPC",
    [int]$Port = 9030,
    [int]$ProbeWait = 40,
    [switch]$AllowServiceFailure,
    [switch]$SkipChain
)

$ErrorActionPreference = "Continue"
$ProgressPreference = "SilentlyContinue"

$script:Results = [ordered]@{}
$script:Failed = $false          # 链路/流水线失败（必须为 0 才算成功）
$script:ServiceFailed = $false   # 仅服务段失败（-AllowServiceFailure 可放行）

function Add-Result([string]$name, [string]$status, [string]$note = "") {
    $script:Results[$name] = [pscustomobject]@{ Status = $status; Note = $note }
    $color = switch ($status) { "PASS" { "Green" } "FAIL" { "Red" } "WARN" { "Yellow" } default { "Gray" } }
    Write-Host ("[{0}] {1} {2}" -f $status, $name, $note) -ForegroundColor $color
}

function Group([string]$title) { Write-Host ("::group::{0}" -f $title) }
function EndGroup { Write-Host "::endgroup::" }
function Section([string]$title) { Write-Host ("`n===== {0} =====" -f $title) }

function Run([string]$exe, [string[]]$argv, [string]$label) {
    Section $label
    Write-Host ("$ " + $exe + " " + ($argv -join " "))
    $out = & $exe @argv 2>&1 | Out-String
    Write-Host $out
    return [pscustomobject]@{ Code = $LASTEXITCODE; Text = $out }
}

# ---------------------------------------------------------------- 1. 环境
Group "1. 环境"
$who = (whoami) 2>$null
Add-Result "OS" "INFO" ([System.Environment]::OSVersion.VersionString)
Add-Result "进程位数" "INFO" ("Is64BitProcess={0} OS64={1}" -f [Environment]::Is64BitProcess, [Environment]::Is64BitOperatingSystem)
Add-Result "执行身份" "INFO" $who
Add-Result "PSVersion" "INFO" $PSVersionTable.PSVersion.ToString()

$pyExe = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $pyExe) {
    Add-Result "Python" "FAIL" "runner 上没有 python"
    $script:Failed = $true
} else {
    $pyVer = (& $pyExe -V 2>&1 | Out-String).Trim()
    Add-Result "Python" "PASS" ("{0} ({1})" -f $pyVer, $pyExe)
}

$mainPy = Join-Path $ToolkitDir "main.py"
if (Test-Path $mainPy) {
    Add-Result "工具箱" "PASS" $mainPy
} else {
    Add-Result "工具箱" "FAIL" ("找不到 {0}；把 toolkit_zip_url 指向工具包或用本仓库自带的代码" -f $mainPy)
    $script:Failed = $true
}
EndGroup

# ---------------------------------------------------------------- 2. 服务
Group "2. MMPC 服务"
$mmpcExe = $null
$serviceReady = $false

if ($MmpcZipUrl) {
    try {
        $zip = Join-Path $env:RUNNER_TEMP "mmpc.zip"
        Write-Host "下载 $MmpcZipUrl"
        Invoke-WebRequest -Uri $MmpcZipUrl -OutFile $zip -UseBasicParsing
        if ($MmpcZipSha256) {
            $actual = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
            if ($actual -ne $MmpcZipSha256.ToLower()) { throw "SHA256 不匹配：$actual" }
            Write-Host "SHA256 校验通过"
        }
        if (Test-Path $MmpcDir) { Remove-Item $MmpcDir -Recurse -Force }
        Expand-Archive -Path $zip -DestinationPath $MmpcDir -Force
        Add-Result "安装包" "PASS" "已解压到 $MmpcDir"
    } catch {
        Add-Result "安装包" "FAIL" $_.Exception.Message
        $script:ServiceFailed = $true
    }
}

if (Test-Path $MmpcDir) {
    $mmpcExe = Get-ChildItem -Path $MmpcDir -Recurse -Filter "MMPC.exe" -ErrorAction SilentlyContinue |
               Select-Object -First 1
}
if (-not $mmpcExe -and $ToolkitDir) {
    Write-Host "安装包未提供/未解压，尝试在仓库里找 MMPC.exe"
    $mmpcExe = Get-ChildItem -Path $ToolkitDir -Recurse -Filter "MMPC.exe" -ErrorAction SilentlyContinue |
               Select-Object -First 1
}

if (-not $mmpcExe) {
    Add-Result "MMPC.exe" "WARN" "没找到安装介质：本轮只验证工具链（用假 9030），不验证 MMPC 本体"
} else {
    $workDir = $mmpcExe.Directory.FullName
    Add-Result "MMPC.exe" "INFO" $mmpcExe.FullName

    # 防火墙：本机回环一般不受影响，但服务监听 0.0.0.0 时规则缺失会让排查变复杂
    try {
        New-NetFirewallRule -DisplayName "oe-ci-udp-$Port" -Direction Inbound -Protocol UDP -LocalPort $Port -Action Allow -ErrorAction SilentlyContinue | Out-Null
        New-NetFirewallRule -DisplayName "oe-ci-tcp-8000-9100" -Direction Inbound -Protocol TCP -LocalPort "8000-9100" -Action Allow -ErrorAction SilentlyContinue | Out-Null
    } catch { Write-Host "防火墙规则添加失败（可忽略）：$($_.Exception.Message)" }

    Section "注册并启动服务 $ServiceName"
    & sc.exe stop $ServiceName 2>&1 | Out-Null
    & sc.exe delete $ServiceName 2>&1 | Out-Null
    Start-Sleep -Seconds 1
    # 服务工作目录不可直接指定：用 cmd 包一层，保证相对路径（TeaSide.ini 等）能找到
    $binPath = ("cmd.exe /c cd /d ""{0}"" && ""{1}""" -f $workDir, $mmpcExe.FullName)
    & sc.exe create $ServiceName binPath= "$binPath" start= demand type= own 2>&1 | Write-Host
    & sc.exe start $ServiceName 2>&1 | Write-Host
    Start-Sleep -Seconds 3

    Section "服务状态"
    & sc.exe query $ServiceName 2>&1 | Write-Host
    $listen = Get-NetUDPEndpoint -LocalPort $Port -ErrorAction SilentlyContinue
    if ($listen) {
        Add-Result "服务监听" "PASS" ("udp/{0} pid={1}" -f $Port, ($listen.OwningProcess -join ","))
        $serviceReady = $true
    } else {
        # 服务方式失败时退回普通进程，仍然能验证 9030 链路
        Write-Host "服务方式没监听 $Port，改为直接启动进程再试一次"
        Start-Process -FilePath $mmpcExe.FullName -WorkingDirectory $workDir
        Start-Sleep -Seconds 3
        $listen = Get-NetUDPEndpoint -LocalPort $Port -ErrorAction SilentlyContinue
        if ($listen) {
            Add-Result "服务监听" "WARN" ("服务方式失败，改用进程方式监听 udp/{0}" -f $Port)
            $serviceReady = $true
        } else {
            Add-Result "服务监听" "FAIL" ("udp/{0} 无人监听" -f $Port)
            $script:ServiceFailed = $true
        }
    }

    if (-not $serviceReady) {
        Section "诊断：为什么服务没起来"
        & sc.exe query $ServiceName 2>&1 | Write-Host
        Get-Content "$env:SystemRoot\Temp\MMPC.log" -Tail 20 -ErrorAction SilentlyContinue
        Get-WinEvent -FilterHashtable @{LogName="System"; ProviderName="Service Control Manager"} -MaxEvents 15 -ErrorAction SilentlyContinue |
            Format-Table TimeCreated, Id, Message -AutoSize | Out-String | Write-Host
        Get-ChildItem -Path $workDir -ErrorAction SilentlyContinue | Select-Object -First 20 | Format-Table Name, Length | Out-String | Write-Host
    }
}
EndGroup

# ---------------------------------------------------------------- 3. 链路
if (-not $SkipChain -and $pyExe -and (Test-Path $mainPy)) {
    Group "3. 链路：9030 → cmd3 → Agent"
    $fake = $null
    $modeNote = ""
    if (-not $serviceReady) {
        $fakeLog = Join-Path $env:RUNNER_TEMP "fake_target.log"
        Section "启动假 9030 目标端（收到 killallproc 就真的执行 cmd3）"
        $fakeScript = Join-Path $ToolkitDir "scripts\ci\fake_target.py"
        # 路径可能带空格：整条参数拼成一个字符串并显式加引号，别指望 ArgumentList 自动转义
        $fakeArgs = '"{0}" --port {1} --timeout 300 --log "{2}"' -f $fakeScript, $Port, $fakeLog
        $fake = Start-Process -FilePath $pyExe -ArgumentList $fakeArgs -PassThru -WindowStyle Hidden
        Start-Sleep -Seconds 2
        $modeNote = "假 9030（MMPC 未运行）"
        Add-Result "目标端" "WARN" $modeNote
    } else {
        Add-Result "目标端" "PASS" "真实 MMPC 服务"
    }

    Push-Location $ToolkitDir
    try {
        # 3.1 python 环境诊断（结果自动回传）
        $reportPath = Join-Path $env:RUNNER_TEMP "probe_report.txt"
        $r = Run $pyExe @("main.py", "agent", "--host", "127.0.0.1", "--local-ip", "127.0.0.1",
                          "--probe", "--yes", "--wait", "$ProbeWait",
                          "--probe-report", $reportPath) "3.1 python 环境诊断"
        if ($r.Code -eq 0 -and (Test-Path $reportPath)) {
            Add-Result "诊断回传" "PASS" ("{0} 字节" -f (Get-Item $reportPath).Length)
            Get-Content $reportPath | Write-Host
        } else {
            Add-Result "诊断回传" "FAIL" ("exit={0}" -f $r.Code)
            $script:Failed = $true
        }

        # 3.2 PowerShell 版 Agent
        $r = Run $pyExe @("main.py", "agent", "--host", "127.0.0.1", "--local-ip", "127.0.0.1",
                          "--mode", "powershell", "--yes", "--wait", "60",
                          "--exec", "whoami") "3.2 PowerShell Agent"
        # 用 ASCII 标记判断：脚本若被 Windows PowerShell 5.1 以 ANSI 读取，中文匹配会失效
        if ($r.Code -eq 0 -and $r.Text -match "HELLO") {
            Add-Result "PS Agent" "PASS" "已回连并执行 whoami"
        } else {
            Add-Result "PS Agent" "FAIL" ("exit={0}" -f $r.Code)
            $script:Failed = $true
        }

        # 3.3 Python 版 Agent（用 runner 自己的 python 绝对路径，顺带验证 --py-exe）
        $r = Run $pyExe @("main.py", "agent", "--host", "127.0.0.1", "--local-ip", "127.0.0.1",
                          "--mode", "python", "--py-exe", $pyExe, "--yes", "--wait", "60",
                          "--exec", "whoami") "3.3 Python Agent（绝对路径解释器）"
        if ($r.Code -eq 0 -and $r.Text -match "HELLO") {
            Add-Result "PY Agent" "PASS" "已回连并执行 whoami"
        } else {
            Add-Result "PY Agent" "FAIL" ("exit={0}" -f $r.Code)
            $script:Failed = $true
        }
    } finally {
        Pop-Location
        if ($fake -and -not $fake.HasExited) { Stop-Process -Id $fake.Id -Force -ErrorAction SilentlyContinue }
        if ($modeNote) { Write-Host "（本轮目标端：$modeNote）" }
    }

    Section "诊断残留"
    & netstat.exe -ano 2>&1 | Select-String ":$Port" | Select-Object -First 10 | Out-String | Write-Host
    EndGroup
}

# ---------------------------------------------------------------- 汇总
Section "汇总"
$rows = foreach ($k in $script:Results.Keys) {
    "| {0} | {1} | {2} |" -f $k, $script:Results[$k].Status, ($script:Results[$k].Note -replace "\|", "\\|")
}
$table = @("| 项 | 结果 | 说明 |", "|---|---|---|") + $rows
$table | ForEach-Object { Write-Host $_ }

if ($env:GITHUB_STEP_SUMMARY) {
    $md = @("# MMPC 端到端探测结果", "") + $table + @("")
    $md += "作业：$env:GITHUB_JOB 运行：$env:GITHUB_RUN_ID"
    Add-Content -Path $env:GITHUB_STEP_SUMMARY -Value ($md -join "`n")
}

$serviceBlocks = $script:ServiceFailed -and (-not $AllowServiceFailure)
if ($script:Failed -or $serviceBlocks) {
    Write-Host ("存在失败项（链路失败={0}，服务失败={1}，允许服务失败={2}）" -f $script:Failed, $script:ServiceFailed, [bool]$AllowServiceFailure) -ForegroundColor Red
    exit 1
}
Write-Host "全部完成" -ForegroundColor Green
exit 0