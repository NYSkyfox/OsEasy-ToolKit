# -*- coding: utf-8 -*-
# 以 SYSTEM 身份执行：直接调 NtUnloadDriver 卸载 easyusbflt。
# 为什么要绕开 SCM：sc stop 第一次失败后 SCM 会把服务标成 NOT_STOPPABLE，之后一律 1052，
# 那个 1052 是 SCM 自己的错误，不是驱动返回的。
$ErrorActionPreference = 'Continue'
Add-Type -Namespace N -Name Un -MemberDefinition '[StructLayout(LayoutKind.Sequential)] public struct UNICODE_STRING { public ushort Length; public ushort MaximumLength; public IntPtr Buffer; } [DllImport("ntdll.dll")] public static extern int NtUnloadDriver(ref UNICODE_STRING name); [DllImport("ntdll.dll")] public static extern uint RtlNtStatusToDosError(int status);'
Write-Output ('whoami: ' + (whoami))
$p = '\Registry\Machine\System\CurrentControlSet\Services\easyusbflt'
$u = New-Object N.Un+UNICODE_STRING
$u.Buffer = [Runtime.InteropServices.Marshal]::StringToHGlobalUni($p)
$u.Length = [uint16]($p.Length * 2)
$u.MaximumLength = [uint16](($p.Length + 1) * 2)
$nt = [N.Un]::NtUnloadDriver([ref]$u)
Write-Output ('NtUnloadDriver -> 0x{0:X8} (Win32 {1})' -f $nt, [N.Un]::RtlNtStatusToDosError($nt))
[Runtime.InteropServices.Marshal]::FreeHGlobal($u.Buffer)
Write-Output '--- sc query ---'
& sc.exe query easyusbflt
