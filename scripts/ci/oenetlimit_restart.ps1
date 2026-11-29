# -*- coding: utf-8 -*-
<#
.SYNOPSIS
    OeNetLimit「停得掉、起不来」的决定性实验（第二版）。

.DESCRIPTION
    第一版已经复现出错误码：StartService FAILED 2（The system cannot find the file specified）。
    但错误 2 有两种来源，必须分开：

      (a) SCM 找不到 ImagePath 指向的文件；
      (b) DriverEntry 返回 STATUS_OBJECT_NAME_NOT_FOUND(0xC0000034)，SCM 把它映射成 2。

    这一版每次都记录：文件是否存在（Test-Path）、sc qc 的 ImagePath、是否还能打开设备
    \\.\OeNetLimit（判断上一次实例有没有泄漏设备对象）。并做三组对照：

      组1 System32\drivers（真实安装位置）  组2 %TEMP%（第一版的位置）
      组3 失败后「删掉服务重新注册」还能不能起来
#>

$ErrorActionPreference = 'Continue'
$Service = 'OeNetLimit'
$Work = Join-Path $env:RUNNER_TEMP 'oenetlimit2'
New-Item -ItemType Directory -Force -Path $Work | Out-Null
$Log = Join-Path $Work 'report.txt'
$Out = Join-Path $env:GITHUB_WORKSPACE 'oenetlimit-out'
New-Item -ItemType Directory -Force -Path $Out | Out-Null

function Say($text) {
    Write-Host $text
    Add-Content -Path $Log -Value $text -Encoding utf8
}

function Run($exe, [string[]]$arguments, [int]$timeoutSec = 90) {
    $stdout = Join-Path $Work 'cmd.out'
    $stderr = Join-Path $Work 'cmd.err'
    Remove-Item $stdout, $stderr -Force -ErrorAction SilentlyContinue
    Say ('  $ ' + $exe + ' ' + ($arguments -join ' '))
    $code = -1
    try {
        $proc = Start-Process -FilePath $exe -ArgumentList $arguments -NoNewWindow -PassThru `
            -RedirectStandardOutput $stdout -RedirectStandardError $stderr
        if (-not $proc.WaitForExit($timeoutSec * 1000)) {
            try { $proc.Kill($true) } catch { }
            Say ('    !! 超时 ' + $timeoutSec + ' 秒，已强杀')
        } else { $code = $proc.ExitCode }
    } catch { Say ('    !! 启动失败: ' + $_.Exception.Message) }
    $out = ''
    foreach ($file in $stdout, $stderr) {
        if (Test-Path $file) { $out += (Get-Content $file -Raw -ErrorAction SilentlyContinue) + "`n" }
    }
    foreach ($line in ($out -split "`n")) { if ($line.Trim()) { Say ('    ' + $line.TrimEnd()) } }
    Say ('    -> exit=' + $code)
    return @{ code = $code; out = $out }
}

function Explain([int]$code) {
    if ($code -eq 0) { return '成功' }
    try { return ('{0}: {1}' -f $code, (New-Object System.ComponentModel.Win32Exception($code)).Message) }
    catch { return ('{0}' -f $code) }
}

# 设备对象探测：句柄有效 = 上一次实例的 \Device\OeNetLimit 还在（泄漏）
Add-Type -Namespace W -Name K -MemberDefinition @'
[DllImport("kernel32.dll", SetLastError=true, CharSet=CharSet.Unicode)]
public static extern IntPtr CreateFileW(string name, uint access, uint share, IntPtr sec, uint disp, uint flags, IntPtr tmpl);
[DllImport("kernel32.dll", SetLastError=true)]
public static extern bool CloseHandle(IntPtr handle);
'@

function ProbeDevice() {
    $h = [W.K]::CreateFileW('\\.\OeNetLimit', 0, 3, [IntPtr]::Zero, 3, 0, [IntPtr]::Zero)
    $err = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
    if ($h -ne [IntPtr]::Zero -and $h.ToInt64() -ne -1) {
        [void][W.K]::CloseHandle($h)
        Say ('  [设备] \\.\OeNetLimit 仍可打开 -> 上一次实例的设备对象**还在**（泄漏）')
    } else {
        Say ('  [设备] \\.\OeNetLimit 打不开 -> Win32 ' + $err + '（2 = 符号链接已删干净）')
    }
}

function State($tag) {
    Say ('  [' + $tag + '] 文件存在=' + (Test-Path $Script:Image) + '  ' + $Script:Image)
    $q = Run 'sc.exe' @('qc', $Service) 30
    if ($q.code -eq 0) {
        foreach ($line in ($q.out -split "`n")) {
            if ($line -match 'BINARY_PATH_NAME|START_TYPE|SERVICE_NAME') { Say ('    ' + $line.Trim()) }
        }
    }
    ProbeDevice
}

function InstallAndTest($imagePath, $label) {
    Say ''
    Say ('=== ' + $label + ' ===')
    $Script:Image = $imagePath
    Run 'sc.exe' @('stop', $Service) 30 | Out-Null
    Run 'sc.exe' @('delete', $Service) 30 | Out-Null
    Start-Sleep -Seconds 1
    $c = Run 'sc.exe' @('create', $Service, 'type=', 'kernel', 'start=', 'demand', 'error=', 'normal', 'binPath=', $imagePath, 'DisplayName=', 'OeEasyNetLimit')
    if ($c.code -ne 0) { Say ('  注册失败: ' + (Explain $c.code)); return }
    State ($label + ' 启动前')
    $s1 = Run 'sc.exe' @('start', $Service)
    Say ('  首次启动: ' + (Explain $s1.code))
    if ($s1.code -ne 0) { State ($label + ' 首次启动失败后'); return }
    $st = Run 'sc.exe' @('stop', $Service)
    Say ('  停止: ' + (Explain $st.code))
    Start-Sleep -Seconds 2
    State ($label + ' 停止后')
    $s2 = Run 'sc.exe' @('start', $Service)
    Say ('  再启动: ' + (Explain $s2.code))
    if ($s2.code -ne 0) {
        State ($label + ' 再启动失败后')
        Say '  --- 对照组：换个服务名（排除服务项本身的问题）---'
        Run 'sc.exe' @('delete', 'OeNetLimitAlt') 30 | Out-Null
        Run 'sc.exe' @('create', 'OeNetLimitAlt', 'type=', 'kernel', 'start=', 'demand', 'error=', 'normal', 'binPath=', $imagePath, 'DisplayName=', 'OeNetLimitAlt') | Out-Null
        $alt = Run 'sc.exe' @('start', 'OeNetLimitAlt')
        Say ('  换个服务名启动: ' + (Explain $alt.code))
        Run 'sc.exe' @('delete', 'OeNetLimitAlt') 30 | Out-Null
        Say '  --- 对照组：删掉服务重新注册能否绕过 ---'
        Run 'sc.exe' @('delete', $Service) 30 | Out-Null
        Start-Sleep -Seconds 1
        Run 'sc.exe' @('create', $Service, 'type=', 'kernel', 'start=', 'demand', 'error=', 'normal', 'binPath=', $imagePath, 'DisplayName=', 'OeEasyNetLimit') | Out-Null
        $s3 = Run 'sc.exe' @('start', $Service)
        Say ('  重新注册后启动: ' + (Explain $s3.code))
        if ($s3.code -eq 0) {
            Run 'sc.exe' @('stop', $Service) | Out-Null
            Start-Sleep -Seconds 2
            $s4 = Run 'sc.exe' @('start', $Service)
            Say ('  再走一次停→起: ' + (Explain $s4.code))
        }
    }
}

Say '=== 0. 准备 ==='
$src = 'samples/os-easy'
Copy-Item (Join-Path $src 'OeNetLimit.sys') $Work -Force
$sysTemp = Join-Path $Work 'OeNetLimit.sys'
$sysReal = Join-Path $env:SystemRoot 'System32\drivers\OeNetLimit.sys'
Copy-Item $sysTemp $sysReal -Force
Say ('  临时副本: ' + $sysTemp + ' (' + (Get-Item $sysTemp).Length + ' 字节)')
Say ('  System32 副本: ' + $sysReal + ' (' + (Get-Item $sysReal).Length + ' 字节)')
Say ('  两处 sha256 相同: ' + ((Get-FileHash $sysTemp).Hash -eq (Get-FileHash $sysReal).Hash))

Say ''
Say '=== 0.5 关键：NTSTATUS → Win32 错误码映射 ==='
Add-Type -Namespace N -Name Nt -MemberDefinition @'
[DllImport("ntdll.dll")]
public static extern uint RtlNtStatusToDosError(int status);
'@
foreach ($code in @(0xC0000034, 0xC0000001, 0xC0000035, 0xC0220009, 0xC022000A, 0x80320009)) {
    $mapped = [N.Nt]::RtlNtStatusToDosError([int]$code)
    Say ('  NTSTATUS 0x{0:X8} -> Win32 {1}' -f $code, $mapped)
}

InstallAndTest $sysReal '组1 真实安装位置 System32\drivers'
InstallAndTest $sysTemp '组2 临时目录 %TEMP%'

Say ''
Say '=== 3. 失败后的内核视角 ==='
Run 'driverquery.exe' @('/v') 60
$svcKey = 'HKLM:\SYSTEM\CurrentControlSet\Services\' + $Service
if (Test-Path $svcKey) {
    $p = Get-ItemProperty $svcKey
    Say ('  ImagePath = ' + $p.ImagePath)
    Say ('  文件存在 = ' + (Test-Path $p.ImagePath))
}

Say ''
Say '=== 4. 收尾 ==='
Run 'sc.exe' @('stop', $Service) 30 | Out-Null
Run 'sc.exe' @('delete', $Service) 30 | Out-Null
Copy-Item (Join-Path $Work '*') $Out -Force -ErrorAction SilentlyContinue
Say ('产物: ' + $Out)
exit 0
