# -*- coding: utf-8 -*-
# 以 SYSTEM 身份执行：先启用 SeLoadDriverPrivilege，再调 NtUnloadDriver 卸载 easyusbflt。
# 不启用特权的话 NtUnloadDriver 直接返回 0xC0000061（STATUS_PRIVILEGE_NOT_HELD），驱动根本不会被问到。
$ErrorActionPreference = 'Continue'
Add-Type -Namespace N -Name Un -MemberDefinition '[StructLayout(LayoutKind.Sequential)] public struct UNICODE_STRING { public ushort Length; public ushort MaximumLength; public IntPtr Buffer; } [DllImport("ntdll.dll")] public static extern int NtUnloadDriver(ref UNICODE_STRING name); [DllImport("ntdll.dll")] public static extern uint RtlNtStatusToDosError(int status);'
Add-Type -Namespace P -Name Tok -MemberDefinition '[StructLayout(LayoutKind.Sequential)] public struct LUID { public uint LowPart; public int HighPart; } [StructLayout(LayoutKind.Sequential)] public struct LAA { public LUID Luid; public uint Attributes; } [StructLayout(LayoutKind.Sequential)] public struct TP { public uint Count; public LAA Priv; } [DllImport("advapi32.dll", SetLastError=true)] public static extern bool OpenProcessToken(IntPtr p, uint access, out IntPtr token); [DllImport("advapi32.dll", SetLastError=true)] public static extern bool AdjustTokenPrivileges(IntPtr token, bool disableAll, ref TP state, uint len, IntPtr prev, IntPtr retLen); [DllImport("kernel32.dll")] public static extern IntPtr GetCurrentProcess(); [DllImport("kernel32.dll")] public static extern bool CloseHandle(IntPtr h);'
Write-Output ('whoami: ' + (whoami))
$tok = [IntPtr]::Zero
[void][P.Tok]::OpenProcessToken([P.Tok]::GetCurrentProcess(), 0x28, [ref]$tok)
$tp = New-Object P.Tok+TP
$tp.Count = 1
$tp.Priv = New-Object P.Tok+LAA
$tp.Priv.Luid = New-Object P.Tok+LUID
# SeLoadDriverPrivilege 的 LUID 是 11（10 是 SeTakeOwnershipPrivilege，写错会报 1300 未指派）
$tp.Priv.Luid.LowPart = 11
$tp.Priv.Luid.HighPart = 0
$tp.Priv.Attributes = 0x2
$ok = [P.Tok]::AdjustTokenPrivileges($tok, $false, [ref]$tp, 0, [IntPtr]::Zero, [IntPtr]::Zero)
$err = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
if ($tok -ne [IntPtr]::Zero) { [void][P.Tok]::CloseHandle($tok) }
Write-Output ('AdjustTokenPrivileges=' + $ok + ' LastError=' + $err + ' (0=已启用)')
Write-Output '--- whoami /priv 里的 Load 项 ---'
& whoami.exe /priv | Select-String -Pattern 'Load|SeLoadDriver'
$p = '\Registry\Machine\System\CurrentControlSet\Services\easyusbflt'
$u = New-Object N.Un+UNICODE_STRING
$u.Buffer = [Runtime.InteropServices.Marshal]::StringToHGlobalUni($p)
$u.Length = [uint16]($p.Length * 2)
$u.MaximumLength = [uint16](($p.Length + 1) * 2)
$nt = [N.Un]::NtUnloadDriver([ref]$u)
Write-Output ('NtUnloadDriver -> 0x{0:X8} (Win32 {1})' -f $nt, [N.Un]::RtlNtStatusToDosError($nt))
[Runtime.InteropServices.Marshal]::FreeHGlobal($u.Buffer)
Start-Sleep -Seconds 2
Write-Output '--- sc query ---'
& sc.exe query easyusbflt
