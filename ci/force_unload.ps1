# -*- coding: utf-8 -*-
<#
.SYNOPSIS
    不重启能卸掉 easyusbflt 吗？—— 用 SYSTEM 身份直接调 NtUnloadDriver，绕过 SCM 的 1052 粘性状态。

.DESCRIPTION
    已知事实：
      * sc stop 第一次就 1052，之后服务被标 NOT_STOPPABLE；
      * 1052 不是任何 NTSTATUS 映射来的，是 SCM 自己的错误；
      * 管理员令牌没有 SeLoadDriverPrivilege（AdjustTokenPrivileges 报 1300），只能用 SYSTEM。
#>

$ErrorActionPreference = 'Continue'
$Service = 'easyusbflt'
$Work = Join-Path $env:RUNNER_TEMP 'unloadtest'
New-Item -ItemType Directory -Force -Path $Work | Out-Null
$Log = Join-Path $Work 'report.txt'
$Out = Join-Path $env:GITHUB_WORKSPACE 'easyusbflt-out'
New-Item -ItemType Directory -Force -Path $Out | Out-Null

function Say($t) { Write-Host $t; Add-Content -Path $Log -Value $t -Encoding utf8 }
function Run($exe, [string[]]$a, [int]$to = 60) {
    $o = Join-Path $Work 'o.txt'; $e = Join-Path $Work 'e.txt'
    Remove-Item $o, $e -Force -ErrorAction SilentlyContinue
    Say ('  $ ' + $exe + ' ' + ($a -join ' '))
    $code = -1
    try {
        $p = Start-Process -FilePath $exe -ArgumentList $a -NoNewWindow -PassThru -RedirectStandardOutput $o -RedirectStandardError $e
        if (-not $p.WaitForExit($to * 1000)) { try { $p.Kill($true) } catch {} ; Say '    !! 超时' } else { $code = $p.ExitCode }
    } catch { Say ('    !! ' + $_.Exception.Message) }
    $text = ''
    foreach ($x in $o, $e) { if (Test-Path $x) { $text += (Get-Content $x -Raw -ErrorAction SilentlyContinue) + "`n" } }
    foreach ($line in ($text -split "`n")) { if ($line.Trim()) { Say ('    ' + $line.TrimEnd()) } }
    Say ('    -> exit=' + $code)
    return $code
}

Say '=== 0. 准备 ==='
$sys = Join-Path $env:SystemRoot 'System32\drivers\easyusbflt.sys'
Copy-Item 'samples/os-easy/easyusbflt.sys' $sys -Force
Say ('  驱动 ' + $sys + ' (' + (Get-Item $sys).Length + ' 字节)')

Say ''
Say '=== 1. 注册并启动（不做任何 stop，避免粘性状态）==='
[void](Run 'sc.exe' @('stop', $Service) 20)
[void](Run 'sc.exe' @('delete', $Service) 20)
Start-Sleep -Seconds 1
[void](Run 'sc.exe' @('create', $Service, 'type=', 'kernel', 'start=', 'demand', 'error=', 'normal', 'binPath=', $sys, 'DisplayName=', 'EasyUsbFilter') 30)
[void](Run 'sc.exe' @('start', $Service) 30)
[void](Run 'sc.exe' @('query', $Service) 20)

Say ''
Say '=== 2. 以 SYSTEM 身份调 NtUnloadDriver ==='
$inner = Join-Path $env:GITHUB_WORKSPACE 'ci\unload_inner.ps1'
$bat = Join-Path $Work 'run.bat'
$batBody = '@echo off' + "`r`n" + 'powershell -NoProfile -ExecutionPolicy Bypass -File "' + $inner + '" > "' + (Join-Path $Work 'sysout.txt') + '" 2>&1'
Set-Content -Path $bat -Value $batBody -Encoding ascii
Say ('  包装脚本: ' + $bat)
$taskName = 'UnloadEasyUsb'
[void](Run 'schtasks.exe' @('/delete', '/tn', $taskName, '/f') 30)
[void](Run 'schtasks.exe' @('/create', '/tn', $taskName, '/tr', $bat, '/sc', 'once', '/st', '00:00', '/ru', 'SYSTEM', '/rl', 'HIGHEST', '/f') 45)
[void](Run 'schtasks.exe' @('/run', '/tn', $taskName) 45)
Start-Sleep -Seconds 12
if (Test-Path (Join-Path $Work 'sysout.txt')) {
    Say '  --- SYSTEM 侧输出 ---'
    foreach ($line in (Get-Content (Join-Path $Work 'sysout.txt'))) { Say ('    ' + $line) }
} else { Say '  !! 没拿到 SYSTEM 侧输出' }
[void](Run 'schtasks.exe' @('/delete', '/tn', $taskName, '/f') 30)

Say ''
Say '=== 3. 卸载后的状态 ==='
[void](Run 'sc.exe' @('query', $Service) 20)
[void](Run 'driverquery.exe' @('/v') 60 | Out-Null)
$dq = Join-Path $Work 'o.txt'
if (Test-Path $dq) { (Get-Content $dq) | Select-String -Pattern 'easyusbflt' | ForEach-Object { Say ('    ' + $_) } }

Say ''
Say '=== 4. 收尾 ==='
Copy-Item (Join-Path $Work '*') $Out -Force -ErrorAction SilentlyContinue
Say ('产物: ' + $Out)
exit 0
