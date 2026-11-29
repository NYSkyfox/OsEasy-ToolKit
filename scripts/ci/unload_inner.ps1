# -*- coding: utf-8 -*-
# 以 SYSTEM 身份：先启用 SeLoadDriverPrivilege(LUID=11)，再调 NtUnloadDriver 卸载 easyusbflt。
#
# 注意：PowerShell 对「值类型里的嵌套字段」赋值是拷贝语义，`$tp.Priv.Luid.LowPart = 11` 改的是副本，
# 实际传进去的 LUID 仍是 0 -> AdjustTokenPrivileges 报 1300(ERROR_NOT_ALL_ASSIGNED)。
# 所以这里用 Marshal 手工拼 16 字节的 TOKEN_PRIVILEGES，结果可预期。
$ErrorActionPreference = 'Continue'

Add-Type -Namespace N -Name Un -MemberDefinition '[StructLayout(LayoutKind.Sequential)] public struct UNICODE_STRING { public ushort Length; public ushort MaximumLength; public IntPtr Buffer; } [DllImport("ntdll.dll")] public static extern int NtUnloadDriver(ref UNICODE_STRING name); [DllImport("ntdll.dll")] public static extern uint RtlNtStatusToDosError(int status);'
Add-Type -Namespace P -Name Tok -MemberDefinition '[DllImport("advapi32.dll", SetLastError=true)] public static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token); [DllImport("advapi32.dll", SetLastError=true)] public static extern bool AdjustTokenPrivileges(IntPtr token, bool disableAll, IntPtr state, uint len, IntPtr prev, IntPtr retLen); [DllImport("kernel32.dll")] public static extern IntPtr GetCurrentProcess(); [DllImport("kernel32.dll")] public static extern bool CloseHandle(IntPtr h);'

Write-Output ('whoami: ' + (whoami))
$tok = [IntPtr]::Zero
[void][P.Tok]::OpenProcessToken([P.Tok]::GetCurrentProcess(), 0x28, [ref]$tok)
# TOKEN_PRIVILEGES: DWORD Count | LUID(2 x DWORD) | DWORD Attributes  = 16 字节
$buf = [Runtime.InteropServices.Marshal]::AllocHGlobal(16)
[Runtime.InteropServices.Marshal]::WriteInt32($buf, 0, 1)          # PrivilegeCount
[Runtime.InteropServices.Marshal]::WriteInt32($buf, 4, 11)         # Luid.LowPart = SeLoadDriverPrivilege
[Runtime.InteropServices.Marshal]::WriteInt32($buf, 8, 0)          # Luid.HighPart
[Runtime.InteropServices.Marshal]::WriteInt32($buf, 12, 0x2)       # SE_PRIVILEGE_ENABLED
$ok = [P.Tok]::AdjustTokenPrivileges($tok, $false, $buf, 0, [IntPtr]::Zero, [IntPtr]::Zero)
$err = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
[Runtime.InteropServices.Marshal]::FreeHGlobal($buf)
if ($tok -ne [IntPtr]::Zero) { [void][P.Tok]::CloseHandle($tok) }
Write-Output ('AdjustTokenPrivileges=' + $ok + ' LastError=' + $err + '  (0 才是真的启用)')
Write-Output '--- 启用后 whoami /priv 的 Load 项 ---'
& whoami.exe /priv | Select-String -Pattern 'LoadDriver'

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
