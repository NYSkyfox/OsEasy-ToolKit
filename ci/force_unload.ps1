# -*- coding: utf-8 -*-
<#
.SYNOPSIS
    不重启能卸掉 easyusbflt 吗？—— 绕过 SCM 直接调 NtUnloadDriver（SYSTEM 身份）。

.DESCRIPTION
    已知：
      * sc stop 第一次就返回 1052，之后服务被标成 NOT_STOPPABLE（粘性）；
      * 1052 不是任何 NTSTATUS 映射来的，是 SCM 自己的错误；
      * 管理员令牌没有 SeLoadDriverPrivilege（LookupPrivilegeValue 失败 / Adjust 报 1300）。

    所以必须：先启动驱动（不做任何 stop，避免粘性状态），立刻用 SYSTEM 身份调 NtUnloadDriver，
    读它返回的 NTSTATUS。这才能回答「能不能不重启卸掉」。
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
function Explain([int]$c) { if ($c -eq 0) { return '成功' }; try { return ('{0}: {1}' -f $c, (New-Object System.ComponentModel.Win32Exception($c)).Message) } catch { return "$c" } }

Say '=== 0. 准备 ==='
$sys = Join-Path $env:SystemRoot 'System32\drivers\easyusbflt.sys'
Copy-Item 'samples/os-easy/easyusbflt.sys' $sys -Force
Say ('  驱动 ' + $sys + ' (' + (Get-Item $sys).Length + ' 字节)')

Say ''
Say '=== 1. 注册并启动（不做任何 stop）==='
[void](Run 'sc.exe' @('stop', $Service) 20)
[void](Run 'sc.exe' @('delete', $Service) 20)
Start-Sleep -Seconds 1
$c = Run 'sc.exe' @('create', $Service, 'type=', 'kernel', 'start=', 'demand', 'error=', 'normal', 'binPath=', $sys, 'DisplayName=', 'EasyUsbFilter')
if ($c -ne 0) { Say ('  !! 注册失败 ' + (Explain $c) + '（上一轮的残留？）') }
$s = Run 'sc.exe' @('start', $Service)
Say ('  启动: ' + (Explain $s))
[void](Run 'sc.exe' @('query', $Service) 20)

Say ''
Say '=== 2. 先看当前令牌有没有 SeLoadDriverPrivilege ==='
[void](Run 'whoami.exe' @('/priv') 30)

Say ''
Say '=== 2.1 管理员令牌里启用 SeLoadDriverPrivilege（LUID 固定为 10）==='
Add-Type -Namespace P -Name Tok -MemberDefinition @'
[StructLayout(LayoutKind.Sequential)] public struct LUID { public uint LowPart; public int HighPart; }
[StructLayout(LayoutKind.Sequential)] public struct LUID_AND_ATTRIBUTES { public LUID Luid; public uint Attributes; }
[StructLayout(LayoutKind.Sequential)] public struct TP { public uint PrivilegeCount; public LUID_AND_ATTRIBUTES Privilege; }
[DllImport("advapi32.dll", SetLastError=true)] public static extern bool OpenProcessToken(IntPtr p, uint access, out IntPtr token);
[DllImport("advapi32.dll", SetLastError=true)] public static extern bool AdjustTokenPrivileges(IntPtr token, bool disableAll, ref TP state, uint len, IntPtr prev, IntPtr retLen);
[DllImport("kernel32.dll")] public static extern IntPtr GetCurrentProcess();
[DllImport("kernel32.dll")] public static extern bool CloseHandle(IntPtr h);
'@
$tok = [IntPtr]::Zero
[void][P.Tok]::OpenProcessToken([P.Tok]::GetCurrentProcess(), 0x28, [ref]$tok)   # TOKEN_ADJUST_PRIVILEGES|TOKEN_QUERY
$tp = New-Object P.Tok+TP
$tp.PrivilegeCount = 1
$tp.Privilege = New-Object P.Tok+LUID_AND_ATTRIBUTES
$tp.Privilege.Luid = New-Object P.Tok+LUID
$tp.Privilege.Luid.LowPart = 10          # SeLoadDriverPrivilege 的固定 LUID
$tp.Privilege.Luid.HighPart = 0
$tp.Privilege.Attributes = 0x2           # SE_PRIVILEGE_ENABLED
$adj = [P.Tok]::AdjustTokenPrivileges($tok, $false, [ref]$tp, 0, [IntPtr]::Zero, [IntPtr]::Zero)
$err = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
if ($tok -ne [IntPtr]::Zero) { [void][P.Tok]::CloseHandle($tok) }
Say ('  AdjustTokenPrivileges=' + $adj + ' LastError=' + $err + '（0 才是真的启用成功，1300=令牌里没有该权限）')

Say ''
Say '=== 2.2 管理员身份直接 NtUnloadDriver ==='
$ntA = [N.Un]::NtUnloadDriver([ref]$us)
Say ('  NtUnloadDriver -> 0x{0:X8} (Win32 {1})' -f $ntA, [N.Nt]::RtlNtStatusToDosError($ntA))
Start-Sleep -Seconds 2
[void](Run 'sc.exe' @('query', $Service) 20)

Say ''
Say '=== 2.3 以 SYSTEM 身份再试（计划任务 + 无空格 .bat 包装）==='
$inner = Join-Path $Work 'sys_unload.ps1'
$innerPs = @'
$ErrorActionPreference = 'Continue'
"whoami: " + (whoami)
Add-Type -Namespace N -Name Un -MemberDefinition @\"
[StructLayout(LayoutKind.Sequential)] public struct UNICODE_STRING { public ushort Length; public ushort MaximumLength; public IntPtr Buffer; }
[DllImport(\"ntdll.dll\")] public static extern int NtUnloadDriver(ref UNICODE_STRING name);
[DllImport(\"ntdll.dll\")] public static extern uint RtlNtStatusToDosError(int status);
\"@
$p = '\Registry\Machine\System\CurrentControlSet\Services\easyusbflt'
$u = New-Object N.Un+UNICODE_STRING
$u.Buffer = [Runtime.InteropServices.Marshal]::StringToHGlobalUni($p)
$u.Length = [uint16]($p.Length * 2)
$u.MaximumLength = [uint16](($p.Length + 1) * 2)
$nt = [N.Un]::NtUnloadDriver([ref]$u)
"NtUnloadDriver -> 0x{0:X8} (Win32 {1})" -f $nt, [N.Un]::RtlNtStatusToDosError($nt)
[Runtime.InteropServices.Marshal]::FreeHGlobal($u.Buffer)
'@
Set-Content -Path $inner -Value $innerPs -Encoding utf8
# .bat 包装：路径里没有空格，schtasks /tr 才不会被拆开（前两版都栽在空格上）
$bat = Join-Path $Work 'run.bat'
$batBody = '@echo off' + "`r`n" + 'powershell -NoProfile -ExecutionPolicy Bypass -File "' + $inner + '" > "' + (Join-Path $Work 'sysout.txt') + '" 2>&1'
Set-Content -Path $bat -Value $batBody -Encoding ascii
$taskName = 'UnloadEasyUsb'
[void](Run 'schtasks.exe' @('/delete', '/tn', $taskName, '/f') 30)
$mk = Run 'schtasks.exe' @('/create', '/tn', $taskName, '/tr', $bat, '/sc', 'once', '/st', '00:00', '/ru', 'SYSTEM', '/rl', 'HIGHEST', '/f') 45
[void](Run 'schtasks.exe' @('/run', '/tn', $taskName) 45)
Start-Sleep -Seconds 10
if (Test-Path (Join-Path $Work 'sysout.txt')) {
    Say '  --- SYSTEM 侧输出 ---'
    foreach ($line in (Get-Content (Join-Path $Work 'sysout.txt'))) { Say ('    ' + $line) }
} else { Say '  !! 没拿到 SYSTEM 侧输出（任务未执行）' }
[void](Run 'schtasks.exe' @('/delete', '/tn', $taskName, '/f') 30)

Say ''
Say '=== 3. 卸载后的状态 ==='
[void](Run 'sc.exe' @('query', $Service) 20)
[void](Run 'driverquery.exe' @('/v') 60 | Out-Null)
Say '  （driverquery 里搜 easyusbflt）'
$dq = Join-Path $Work 'o.txt'
if (Test-Path $dq) { (Get-Content $dq) | Select-String -Pattern 'easyusbflt' | ForEach-Object { Say ('    ' + $_) } }

Say ''
Say '=== 4. 收尾 ==='
Copy-Item (Join-Path $Work '*') $Out -Force -ErrorAction SilentlyContinue
Say ('产物: ' + $Out)
exit 0
