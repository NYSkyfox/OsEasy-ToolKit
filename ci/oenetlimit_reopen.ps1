# -*- coding: utf-8 -*-
<#
.SYNOPSIS
    不重启把 OeNetLimit 重新打开：先清掉它卸载时泄漏的两个 WFP callout，再 sc start。

.DESCRIPTION
    静态 + 运行时证据：驱动卸载例程里删 callout 的分支条件写反了（JNZ + 恒传 id=0），
    所以真实 callout 从不删除。stop 之后 `netsh wfp show state` 里仍能看到：

        {d969fc67-6fb2-4504-91ce-a97c3c32ad40}  WfpSampleInboundIPV4CalloutName
        {d969fc67-6fb2-4504-91ce-a97c3c32ad41}  WfpSampleOutboundIPV4CalloutName

    于是第二次加载时 FwpmCalloutAdd0 撞 FWP_E_ALREADY_EXISTS，DriverEntry 失败。
    这个脚本用 fwpuclnt.dll 的 FwpmCalloutDeleteByKey0 把这两个残留删掉，再启动。
#>

$ErrorActionPreference = 'Continue'
$Service = 'OeNetLimit'
$Work = Join-Path $env:RUNNER_TEMP 'oenetlimit-reopen'
New-Item -ItemType Directory -Force -Path $Work | Out-Null
$Log = Join-Path $Work 'report.txt'
$Out = Join-Path $env:GITHUB_WORKSPACE 'oenetlimit-out'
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

Add-Type -Namespace W -Name F -MemberDefinition @'
[DllImport("fwpuclnt.dll")] public static extern uint FwpmEngineOpen0(IntPtr name, uint authn, IntPtr identity, IntPtr session, out IntPtr engine);
[DllImport("fwpuclnt.dll")] public static extern uint FwpmCalloutDeleteByKey0(IntPtr engine, ref Guid key);
[DllImport("fwpuclnt.dll")] public static extern uint FwpmEngineClose0(IntPtr engine);
'@

$CalloutGuids = @('d969fc67-6fb2-4504-91ce-a97c3c32ad40', 'd969fc67-6fb2-4504-91ce-a97c3c32ad41')

function Show-Callouts($tag) {
    $xml = Join-Path $Work ('wfp-' + $tag + '.xml')
    if (Test-Path $xml) { Remove-Item $xml -Force }
    & netsh wfp show state file=$xml | Out-Null
    Start-Sleep -Milliseconds 800
    if (-not (Test-Path $xml)) { Say ('  [WFP] ' + $tag + ': 未生成'); return }
    $text = Get-Content $xml -Raw
    foreach ($g in $CalloutGuids) {
        $n = ([regex]::Matches($text, [regex]::Escape($g), 'IgnoreCase')).Count
        Say ('  [WFP] ' + $tag + '  ' + $g.Substring(9, 4) + ' 命中 ' + $n)
    }
}

Say '=== 0. 准备驱动 ==='
$sys = Join-Path $env:SystemRoot 'System32\drivers\OeNetLimit.sys'
Copy-Item 'samples/os-easy/OeNetLimit.sys' $sys -Force
Say ('  ' + $sys + ' (' + (Get-Item $sys).Length + ' 字节)')

Say ''
Say '=== 1. 注册并启动（第一次）==='
[void](Run 'sc.exe' @('stop', $Service) 30)
[void](Run 'sc.exe' @('delete', $Service) 30)
Start-Sleep -Seconds 1
[void](Run 'sc.exe' @('create', $Service, 'type=', 'kernel', 'start=', 'demand', 'error=', 'normal', 'binPath=', $sys, 'DisplayName=', 'OeNetLimit') 30)
[void](Run 'sc.exe' @('start', $Service) 30)
Show-Callouts 'before-stop'

Say ''
Say '=== 2. 停掉（会泄漏 callout）==='
[void](Run 'sc.exe' @('stop', $Service) 30)
Start-Sleep -Seconds 2
Show-Callouts 'after-stop'

Say ''
Say '=== 3. 不清理直接再启动（复现失败）==='
$naive = Run 'sc.exe' @('start', $Service) 30
Say ('  直接启动: ' + (Explain $naive))
[void](Run 'sc.exe' @('query', $Service) 20)

Say ''
Say '=== 4. 清掉残留 callout 后再启动 ==='
$engine = [IntPtr]::Zero
$rc = [W.F]::FwpmEngineOpen0([IntPtr]::Zero, 10, [IntPtr]::Zero, [IntPtr]::Zero, [ref]$engine)   # 10 = RPC_C_AUTHN_WINNT
Say ('  FwpmEngineOpen0 -> ' + $rc + ' engine=' + $engine)
if ($rc -eq 0 -and $engine -ne [IntPtr]::Zero) {
    foreach ($g in $CalloutGuids) {
        $guid = [Guid]$g
        $del = [W.F]::FwpmCalloutDeleteByKey0($engine, [ref]$guid)
        Say ('  delete ' + $g + ' -> ' + $del)
    }
    [void][W.F]::FwpmEngineClose0($engine)
}
Show-Callouts 'after-clean'

Say '  重新注册服务（先删后建，确保干净）'
[void](Run 'sc.exe' @('stop', $Service) 30)
[void](Run 'sc.exe' @('delete', $Service) 30)
Start-Sleep -Seconds 1
[void](Run 'sc.exe' @('create', $Service, 'type=', 'kernel', 'start=', 'demand', 'error=', 'normal', 'binPath=', $sys, 'DisplayName=', 'OeNetLimit') 30)
$retry = Run 'sc.exe' @('start', $Service) 30
Say ('  清理后启动: ' + (Explain $retry))
[void](Run 'sc.exe' @('query', $Service) 20)

Say ''
Say '=== 4.5 决定性对照：换一个映像文件名再注册 ==='
Say '  如果换名能起来 -> 是「上一次的驱动映像还占着文件/节对象」；这本身就是一个免重启的办法。'
$alt = Join-Path $env:SystemRoot 'System32\drivers\OeNetLimitAlt.sys'
Copy-Item 'samples/os-easy/OeNetLimit.sys' $alt -Force
Say ('  副本: ' + $alt + ' (' + (Get-Item $alt).Length + ' 字节)')
$altSvc = 'OeNetLimitAlt'
[void](Run 'sc.exe' @('stop', $altSvc) 20)
[void](Run 'sc.exe' @('delete', $altSvc) 20)
Start-Sleep -Seconds 1
[void](Run 'sc.exe' @('create', $altSvc, 'type=', 'kernel', 'start=', 'demand', 'error=', 'normal', 'binPath=', $alt, 'DisplayName=', 'OeNetLimitAlt') 30)
$altStart = Run 'sc.exe' @('start', $altSvc) 30
Say ('  换名启动: ' + (Explain $altStart))
[void](Run 'sc.exe' @('query', $altSvc) 20)

Say ''
Say '=== 4.6 直接问对象管理器：\Device\OeNetLimit 还在不在 ==='
Add-Type -Namespace K -Name F -MemberDefinition '[DllImport("kernel32.dll", SetLastError=true, CharSet=CharSet.Unicode)] public static extern IntPtr CreateFileW(string name, uint access, uint share, IntPtr sec, uint disp, uint flags, IntPtr tmpl); [DllImport("kernel32.dll", SetLastError=true)] public static extern bool CloseHandle(IntPtr h);'
foreach ($dev in '\\.\OeNetLimit', '\??\GLOBALROOT\Device\OeNetLimit') {
    $h = [K.F]::CreateFileW($dev, 0, 3, [IntPtr]::Zero, 3, 0, [IntPtr]::Zero)
    $err = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
    $ok = ($h -ne [IntPtr]::Zero -and $h.ToInt64() -ne -1)
    if ($ok) { [void][K.F]::CloseHandle($h) }
    Say ('  ' + $dev + ' -> 可打开=' + $ok + ' err=' + $err)
}
Say '  说明：GLOBALROOT 那条能打开 = 设备对象仍在内核里（驱动已卸载但它没被删），'
Say '        这就是第二次 DriverEntry 里 IoCreateDevice 撞名、返回 31 的原因；用户态没有删除它的手段。'

Say ''
Say '=== 5. 收尾 ==='
[void](Run 'sc.exe' @('stop', $Service) 30)
[void](Run 'sc.exe' @('delete', $Service) 30)
Copy-Item (Join-Path $Work '*') $Out -Force -ErrorAction SilentlyContinue
Say ('产物: ' + $Out)
exit 0
