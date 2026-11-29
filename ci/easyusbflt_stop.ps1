# -*- coding: utf-8 -*-
<#
.SYNOPSIS
    easyusbflt（USB 管控过滤驱动）为什么连管理员都 sc stop 不掉？

.DESCRIPTION
    要区分的两种可能：
      (A) 服务的安全描述符不给管理员 SERVICE_STOP 权限 -> 报拒绝访问(5)；
      (B) 驱动本身拒绝卸载（挂着的设备栈没摘干净 / Unload 返回失败）-> 报 1052/1053/31。

    做法：先按普通方式注册并启动，然后：
      1. 打印服务 DACL（sc sdshow），看管理员到底有没有 STOP 权限；
      2. 当前管理员身份 sc stop，记录错误码；
      3. 用计划任务以 SYSTEM 身份再 stop 一次 —— 若 SYSTEM 能停而管理员不能，就是 (A)；
      4. 都停不掉就是 (B)，并把 System 事件日志里 SCM 的记录抓下来。
#>

$ErrorActionPreference = 'Continue'
$Service = 'easyusbflt'
$Work = Join-Path $env:RUNNER_TEMP 'easyusbflt'
New-Item -ItemType Directory -Force -Path $Work | Out-Null
$Log = Join-Path $Work 'report.txt'
$Out = Join-Path $env:GITHUB_WORKSPACE 'easyusbflt-out'
New-Item -ItemType Directory -Force -Path $Out | Out-Null

function Say($text) { Write-Host $text; Add-Content -Path $Log -Value $text -Encoding utf8 }

function Run($exe, [string[]]$arguments, [int]$timeoutSec = 60) {
    $stdout = Join-Path $Work 'cmd.out'; $stderr = Join-Path $Work 'cmd.err'
    Remove-Item $stdout, $stderr -Force -ErrorAction SilentlyContinue
    Say ('  $ ' + $exe + ' ' + ($arguments -join ' '))
    $code = -1
    try {
        $p = Start-Process -FilePath $exe -ArgumentList $arguments -NoNewWindow -PassThru `
            -RedirectStandardOutput $stdout -RedirectStandardError $stderr
        if (-not $p.WaitForExit($timeoutSec * 1000)) { try { $p.Kill($true) } catch {} ; Say '    !! 超时' }
        else { $code = $p.ExitCode }
    } catch { Say ('    !! 启动失败: ' + $_.Exception.Message) }
    $out = ''
    foreach ($f in $stdout, $stderr) { if (Test-Path $f) { $out += (Get-Content $f -Raw -ErrorAction SilentlyContinue) + "`n" } }
    foreach ($line in ($out -split "`n")) { if ($line.Trim()) { Say ('    ' + $line.TrimEnd()) } }
    Say ('    -> exit=' + $code)
    return @{ code = $code; out = $out }
}

function Explain([int]$code) {
    if ($code -eq 0) { return '成功' }
    try { return ('{0}: {1}' -f $code, (New-Object System.ComponentModel.Win32Exception($code)).Message) }
    catch { return ('{0}' -f $code) }
}

Say '=== 0. 准备 ==='
$src = 'samples/os-easy/easyusbflt.sys'
$sys = Join-Path $env:SystemRoot 'System32\drivers\easyusbflt.sys'
Copy-Item $src $sys -Force
Say ('  驱动: ' + $sys + ' (' + (Get-Item $sys).Length + ' 字节)')
$sig = Get-AuthenticodeSignature $sys
Say ('  签名: ' + $sig.Status + ' / ' + $sig.SignerCertificate.Subject)

Say ''
Say '=== 1. 注册并启动 ==='
Run 'sc.exe' @('stop', $Service) 30 | Out-Null
Run 'sc.exe' @('delete', $Service) 30 | Out-Null
Start-Sleep -Seconds 1
$c = Run 'sc.exe' @('create', $Service, 'type=', 'kernel', 'start=', 'demand', 'error=', 'normal', 'binPath=', $sys, 'DisplayName=', 'EasyUsbFilter')
if ($c.code -ne 0) { Say ('注册失败: ' + (Explain $c.code)) }
$s = Run 'sc.exe' @('start', $Service)
Say ('  启动: ' + (Explain $s.code))
Run 'sc.exe' @('query', $Service) 30 | Out-Null

Say ''
Say '=== 1.5 NTSTATUS -> Win32 映射（判断 1052 从哪来）==='
Add-Type -Namespace N -Name Nt -MemberDefinition @'
[DllImport("ntdll.dll")]
public static extern uint RtlNtStatusToDosError(int status);
'@
foreach ($code in @(0xC0000010, 0xC000004F, 0xC0000120, 0xC0000022, 0xC0000365, 0xC0000001)) {
    Say ('  NTSTATUS 0x{0:X8} -> Win32 {1}' -f $code, [N.Nt]::RtlNtStatusToDosError([int]$code))
}

Say ''
Say '=== 2. 服务配置与 DACL ==='
Run 'sc.exe' @('qc', $Service) 30 | Out-Null
Say '  --- sc sdshow（看 BA 有没有 STOP 权限）---'
Run 'sc.exe' @('sdshow', $Service) 30 | Out-Null

Say ''
Say '=== 2.5 设备对象是否可打开（有句柄时会 busy）==='
Add-Type -Namespace W -Name K -MemberDefinition @'
[DllImport("kernel32.dll", SetLastError=true, CharSet=CharSet.Unicode)]
public static extern IntPtr CreateFileW(string name, uint access, uint share, IntPtr sec, uint disp, uint flags, IntPtr tmpl);
'@
foreach ($dev in '\\.\easyusbflt', '\\.\EasyUsbFilter') {
    $h = [W.K]::CreateFileW($dev, 0, 3, [IntPtr]::Zero, 3, 0, [IntPtr]::Zero)
    $err = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
    Say ('  ' + $dev + ' -> handle=' + $h.ToInt64() + ' err=' + $err)
}

Say ''
Say '=== 3. 管理员身份 sc stop ==='
$stop1 = Run 'sc.exe' @('stop', $Service)
Say ('  管理员 stop: ' + (Explain $stop1.code))
Say '  --- 对照：sc control 直接发 SERVICE_CONTROL_STOP(1) ---'
$ctl = Run 'sc.exe' @('control', $Service, '1')
Say ('  sc control 1: ' + (Explain $ctl.code))
Run 'sc.exe' @('query', $Service) 30 | Out-Null

Say ''
Say '=== 4. SYSTEM 身份 sc stop（用计划任务）==='
$taskName = 'EasyUsbStopTest'
Run 'schtasks.exe' @('/delete', '/tn', $taskName, '/f') 30 | Out-Null
# /tr 的值里有空格，必须整体加引号，否则 schtasks 会把 /c 当成自己的参数（第一版就踩了）
$tr = '"cmd.exe /c sc stop ' + $Service + ' > ' + (Join-Path $Work 'sysstop.txt') + ' 2>&1"'
Run 'schtasks.exe' @('/create', '/tn', $taskName, '/tr', $tr, '/sc', 'once', '/st', '00:00', '/ru', 'SYSTEM', '/rl', 'HIGHEST', '/f') 45 | Out-Null
Run 'schtasks.exe' @('/run', '/tn', $taskName) 45 | Out-Null
Start-Sleep -Seconds 5
if (Test-Path (Join-Path $Work 'sysstop.txt')) {
    Say '  --- SYSTEM 侧输出 ---'
    foreach ($line in (Get-Content (Join-Path $Work 'sysstop.txt'))) { Say ('    ' + $line) }
} else { Say '  没有拿到 SYSTEM 侧输出' }
Run 'sc.exe' @('query', $Service) 30 | Out-Null
Run 'schtasks.exe' @('/delete', '/tn', $taskName, '/f') 30 | Out-Null

Say ''
Say '=== 4.5 决定性实验：绕过 SCM，直接 NtUnloadDriver ==='
Say '  SCM 拒绝(1052) 与驱动能否卸载是两件事。直接调 NtUnloadDriver 可以分开它们：'
Say '    返回 0            -> 驱动自己愿意卸，是 SCM 拦住的；'
Say '    返回 0xC0000010   -> 运行时 DriverObject->DriverUnload 为空（与静态分析矛盾，需 WinDbg 复核）。'
Add-Type -Namespace N -Name Un -MemberDefinition @'
[DllImport("ntdll.dll")]
public static extern int NtUnloadDriver(ref UNICODE_STRING driverServiceName);
[StructLayout(LayoutKind.Sequential)]
public struct UNICODE_STRING { public ushort Length; public ushort MaximumLength; public IntPtr Buffer; }
'@
$svcPath = '\Registry\Machine\System\CurrentControlSet\Services\' + $Service
$us = New-Object N.Un+UNICODE_STRING
$us.Buffer = [Runtime.InteropServices.Marshal]::StringToHGlobalUni($svcPath)
$us.Length = [uint16]($svcPath.Length * 2)
$us.MaximumLength = [uint16](($svcPath.Length + 1) * 2)
$nt = [N.Un]::NtUnloadDriver([ref]$us)
Say ('  NtUnloadDriver -> 0x{0:X8} (Win32 {1})' -f $nt, [N.Nt]::RtlNtStatusToDosError($nt))
[Runtime.InteropServices.Marshal]::FreeHGlobal($us.Buffer)
Start-Sleep -Seconds 2
Run 'sc.exe' @('query', $Service) 30 | Out-Null

Say ''
Say '=== 4.6 不重启方案验证：启用 SeLoadDriverPrivilege 后直接 NtUnloadDriver ==='
Say '  sc stop 的 1052 是 SCM 的粘性状态（NOT_STOPPABLE），绕过它才能知道驱动到底能不能卸。'
Add-Type -Namespace P -Name Tok -MemberDefinition @'
[StructLayout(LayoutKind.Sequential)] public struct LUID { public uint LowPart; public int HighPart; }
[StructLayout(LayoutKind.Sequential)] public struct LUID_AND_ATTRIBUTES { public LUID Luid; public uint Attributes; }
[StructLayout(LayoutKind.Sequential)] public struct TOKEN_PRIVILEGES { public uint PrivilegeCount; public LUID_AND_ATTRIBUTES Privilege; }
[DllImport("advapi32.dll", SetLastError=true)] public static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token);
[DllImport("advapi32.dll", SetLastError=true)] public static extern bool LookupPrivilegeValueW(string system, string name, out LUID luid);
[DllImport("advapi32.dll", SetLastError=true)] public static extern bool AdjustTokenPrivileges(IntPtr token, bool disableAll, ref TOKEN_PRIVILEGES state, uint len, IntPtr prev, IntPtr retLen);
[DllImport("kernel32.dll", SetLastError=true)] public static extern IntPtr GetCurrentProcess();
[DllImport("kernel32.dll", SetLastError=true)] public static extern bool CloseHandle(IntPtr handle);
'@
$tok = [IntPtr]::Zero
$opened = [P.Tok]::OpenProcessToken([P.Tok]::GetCurrentProcess(), 0x28, [ref]$tok)
$luid = New-Object P.Tok+LUID
$found = [P.Tok]::LookupPrivilegeValueW($null, 'SeLoadDriverPrivilege', [ref]$luid)
$tp = New-Object P.Tok+TOKEN_PRIVILEGES
$tp.PrivilegeCount = 1
$tp.Privilege = New-Object P.Tok+LUID_AND_ATTRIBUTES
$tp.Privilege.Luid = $luid
$tp.Privilege.Attributes = 0x2   # SE_PRIVILEGE_ENABLED
$ok = [P.Tok]::AdjustTokenPrivileges($tok, $false, [ref]$tp, 0, [IntPtr]::Zero, [IntPtr]::Zero)
$lastErr = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
Say ('  OpenProcessToken=' + $opened + ' LookupPrivilege=' + $found + ' AdjustTokenPrivileges=' + $ok + ' (LastError=' + $lastErr + ')')
if ($tok -ne [IntPtr]::Zero) { [void][P.Tok]::CloseHandle($tok) }

Say '  重新注册并启动（清掉上一轮 SCM 的粘性状态）'
Run 'sc.exe' @('delete', $Service) 30 | Out-Null
Start-Sleep -Seconds 1
Run 'sc.exe' @('create', $Service, 'type=', 'kernel', 'start=', 'demand', 'error=', 'normal', 'binPath=', $sys, 'DisplayName=', 'EasyUsbFilter') | Out-Null
Run 'sc.exe' @('start', $Service) 30 | Out-Null
Run 'sc.exe' @('query', $Service) 30 | Out-Null

Say '  --- 直接 NtUnloadDriver（已启用 SeLoadDriverPrivilege）---'
$nt2 = [N.Un]::NtUnloadDriver([ref]$us)
Say ('  NtUnloadDriver -> 0x{0:X8} (Win32 {1})' -f $nt2, [N.Nt]::RtlNtStatusToDosError($nt2))
Start-Sleep -Seconds 2
Run 'sc.exe' @('query', $Service) 30 | Out-Null

Say ''
Say '=== 5. 它到底挂在哪些设备栈上 ==='
Run 'fltmc.exe' @('filters') 30 | Out-Null
Say '  （若上面没有 easyusbflt，说明它不是 minifilter，而是 WDM 设备过滤器 —— 与导入表一致）'

Say ''
Say '=== 6. System 事件日志（SCM / 内核）==='
$since = (Get-Date).AddMinutes(-10)
$events = Get-WinEvent -FilterHashtable @{ LogName = 'System'; StartTime = $since } -ErrorAction SilentlyContinue |
    Where-Object { $_.ProviderName -match 'Service Control Manager|Kernel' }
foreach ($e in ($events | Select-Object -First 25)) {
    $msg = ($e.Message -replace "`r?`n", ' ')
    if ($msg.Length -gt 320) { $msg = $msg.Substring(0, 320) }
    Say ('  [' + $e.TimeCreated.ToString('HH:mm:ss') + '] ' + $e.ProviderName + ' #' + $e.Id + ' ' + $msg)
}

Say ''
Say '=== 7. 收尾 ==='
Run 'sc.exe' @('delete', $Service) 30 | Out-Null
Copy-Item (Join-Path $Work '*') $Out -Force -ErrorAction SilentlyContinue
Say ('产物: ' + $Out)
exit 0
