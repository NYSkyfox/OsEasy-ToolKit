# -*- coding: utf-8 -*-
<#
.SYNOPSIS
    在真机上复现 OeNetLimit 服务「sc stop 能停、sc start 起不来」，并把失败原因钉死。

.DESCRIPTION
    为什么需要它：静态分析给出的假设是「卸载时没删干净 WFP 对象（callout/sublayer），
    第二次加载撞 FWP_E_ALREADY_EXISTS」。但假设只有真机能证实，所以这个脚本做三件事：

      1. 用两种方式把驱动装起来（直接 sc create / 走 INF），看哪条能成功；
      2. 停 → 起 反复三轮，每轮都记录 sc 的退出码、Win32 错误文本；
      3. 每轮前后各 dump 一次 WFP 状态，检查驱动自己的 sublayer/callout GUID 有没有残留；
    并把 System 事件日志里 SCM 的记录一并抓下来。

    全程不抛异常终止：任何一步失败都记下来继续，因为「哪一步失败」本身就是答案。
#>

$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'

# 静态分析得到的三组 GUID（见 README / 分析记录）
$SublayerGuid = 'ed6a516a-36d1-4881-bcf0-aceb4c04c21c'
$CalloutGuids = @(
    'd969fc67-6fb2-4504-91ce-a97c3c32ad40',
    'd969fc67-6fb2-4504-91ce-a97c3c32ad41',
    'd969fc67-6fb2-4504-91ce-a97c3c32ad42'
)
$Service = 'OeNetLimit'

$Work = Join-Path $env:RUNNER_TEMP 'oenetlimit'
New-Item -ItemType Directory -Force -Path $Work | Out-Null
$Log = Join-Path $Work 'report.txt'

function Say($text) {
    Write-Host $text
    Add-Content -Path $Log -Value $text -Encoding utf8
}

function Run($exe, [string[]]$arguments, [int]$timeoutSec = 90) {
    <# 跑一条命令，返回 @{code;out}。

       为什么不用 & 直接调：pnputil 之类遇到未签名驱动会**等交互输入**，CI 里没有 stdin，
       整步会一直挂着（第一次跑就卡了 8 分钟）。这里统一走 Start-Process + 超时强杀。
    #>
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
        } else {
            $code = $proc.ExitCode
        }
    } catch {
        Say ('    !! 启动失败: ' + $_.Exception.Message)
    }
    $out = ''
    foreach ($file in $stdout, $stderr) {
        if (Test-Path $file) { $out += (Get-Content $file -Raw -ErrorAction SilentlyContinue) + "`n" }
    }
    foreach ($line in ($out -split "`n")) {
        if ($line.Trim()) { Say ('    ' + $line.TrimEnd()) }
    }
    Say ('    -> exit=' + $code)
    return @{ code = $code; out = $out }
}

function Explain([int]$code) {
    <# 把 Win32 错误码翻译成人话（中英文系统都能出结果） #>
    if ($code -eq 0) { return '成功' }
    try {
        $msg = (New-Object System.ComponentModel.Win32Exception($code)).Message
        return ('{0}: {1}' -f $code, $msg)
    } catch {
        return ('{0}: (无法翻译)' -f $code)
    }
}

function Snapshot($tag) {
    <# dump 一份 WFP 状态并检查我们的 GUID 是否还在 #>
    $file = Join-Path $Work ('wfp-' + $tag + '.xml')
    if (Test-Path $file) { Remove-Item $file -Force }
    & netsh wfp show state file=$file | Out-Null
    Start-Sleep -Milliseconds 500
    if (-not (Test-Path $file)) {
        Say ('  [WFP] ' + $tag + ': 没能生成状态文件')
        return
    }
    $size = (Get-Item $file).Length
    $hits = @(Select-String -Path $file -Pattern $SublayerGuid -SimpleMatch)
    $calloutHits = 0
    foreach ($g in $CalloutGuids) {
        $calloutHits += @(Select-String -Path $file -Pattern $g -SimpleMatch).Count
    }
    Say ('  [WFP] ' + $tag + ': ' + $size + ' 字节；sublayer 命中 ' + $hits.Count + ' 处；callout 命中 ' + $calloutHits + ' 处')
}

Say '=== 0. 准备文件 ==='
$src = 'samples/os-easy'
foreach ($name in 'OeNetLimit.sys', 'OeNetLimit.inf', 'oenetlimitx64.cat', 'oenetlimitx86.cat') {
    $from = Join-Path $src $name
    if (Test-Path $from) { Copy-Item $from $Work -Force; Say ('  已复制 ' + $name) }
    else { Say ('  缺少 ' + $name) }
}
$sys = Join-Path $Work 'OeNetLimit.sys'
Say ('  驱动大小 ' + (Get-Item $sys).Length + ' 字节')

Say ''
Say '=== 1. 签名 ==='
foreach ($f in 'OeNetLimit.sys', 'oenetlimitx64.cat') {
    $path = Join-Path $Work $f
    if (-not (Test-Path $path)) { continue }
    $sig = Get-AuthenticodeSignature $path
    Say ('  ' + $f + ' -> ' + $sig.Status + ' / ' + $sig.StatusMessage)
    if ($sig.SignerCertificate) { Say ('      签名者: ' + $sig.SignerCertificate.Subject) }
}
Say ('  系统签名策略: ' + (bcdedit /enum '{current}' | Select-String -Pattern 'testsigning|nointegritychecks' | Out-String).Trim())

Say ''
Say '=== 2. 安装方式 A：直接按服务注册（不装 INF）==='
$qc = Run 'sc.exe' @('query', $Service)
if ($qc.code -eq 0) {
    Say '  服务已存在，先清理'
    Run 'sc.exe' @('stop', $Service) | Out-Null
    Start-Sleep -Seconds 1
    Run 'sc.exe' @('delete', $Service) | Out-Null
    Start-Sleep -Seconds 1
}
# DisplayName 不能带空格：sc 按空格切参数，带空格会被拆成多余参数（报 1639）
$create = Run 'sc.exe' @('create', $Service, 'type=', 'kernel', 'start=', 'demand', 'error=', 'normal', 'binPath=', $sys, 'DisplayName=', 'OeEasyNetLimit')
$startA = Run 'sc.exe' @('start', $Service)
Say ('  A 结果: ' + (Explain $startA.code))

$reproduced = $false
Say ''
Say '=== 3. 停 → 起（三轮，方式 A 能起来才做）==='
if ($startA.code -ne 0) {
    Say '  方式 A 起不来，跳过循环；改用 INF 再试'
} else {
    Snapshot 'before'
    for ($i = 1; $i -le 3; $i++) {
        Say ('--- 第 ' + $i + ' 轮 ---')
        $stop = Run 'sc.exe' @('stop', $Service)
        Say ('  停止: ' + (Explain $stop.code))
        Start-Sleep -Seconds 2
        Snapshot ('after-stop-' + $i)
        $start = Run 'sc.exe' @('start', $Service)
        Say ('  再启动: ' + (Explain $start.code))
        if ($start.code -ne 0) {
            Say '  *** 复现失败 ***'
            $reproduced = $true
            Snapshot ('after-fail-' + $i)
            Say '  再试一次（确认是持续性失败而非时序）'
            Start-Sleep -Seconds 1
            $again = Run 'sc.exe' @('start', $Service)
            Say ('  第二次再启动: ' + (Explain $again.code))
            break
        }
        Start-Sleep -Seconds 1
    }
}

Say ''
Say '=== 4. 安装方式 B：走 INF（pnputil / netcfg）==='
$inf = Join-Path $Work 'OeNetLimit.inf'
Run 'sc.exe' @('stop', $Service) | Out-Null
Run 'sc.exe' @('delete', $Service) | Out-Null
Start-Sleep -Seconds 1
$pnp = Run 'pnputil.exe' @('/add-driver', $inf, '/install') 45
Say ('  pnputil: ' + (Explain $pnp.code))
if ($pnp.code -ne 0) {
    $netcfg = Run 'netcfg.exe' @('-v', '-l', $inf, '-c', 'p', '-i', $Service) 45
    Say ('  netcfg: ' + (Explain $netcfg.code))
}
Run 'sc.exe' @('query', $Service)
$startB = Run 'sc.exe' @('start', $Service)
if ($startB.code -ne 0) { $reproduced = $true }
Say ('  B 启动: ' + (Explain $startB.code))

Say ''
Say '=== 4.5 关键实验：重启 BFE 后再启动 ==='
Say '  如果重启 BFE（清空所有 WFP 动态状态）之后能启动，就证明残留物在 WFP 里，不在 SCM 里。'
if (-not $reproduced) {
    Say '  没有复现失败，跳过本实验'
}
$bef = if ($reproduced) { Get-Service bfe -ErrorAction SilentlyContinue } else { $null }
if ($bef) {
    Say ('  BFE 当前状态: ' + $bef.Status)
    # BFE 是受保护服务，Restart-Service 会报 cannot open；改用 sc 并只记录结果
    $stopBfe = Run 'sc.exe' @('stop', 'bfe') 20
    if ($stopBfe.code -eq 0) {
        Start-Sleep -Seconds 3
        Run 'sc.exe' @('start', 'bfe') 20 | Out-Null
        Start-Sleep -Seconds 2
        $afterBfe = Run 'sc.exe' @('start', $Service)
        Say ('  BFE 重启后再启动: ' + (Explain $afterBfe.code))
    } else {
        Say '  BFE 停不掉（受保护服务），本实验跳过 —— 不影响主结论'
    }
} else {
    Say '  没有 BFE 服务'
}

Say ''
Say '=== 5. SCM / 内核事件日志 ==='
$since = (Get-Date).AddMinutes(-15)
$events = Get-WinEvent -FilterHashtable @{ LogName = 'System'; StartTime = $since } -ErrorAction SilentlyContinue |
    Where-Object { $_.ProviderName -match 'Service Control Manager|Kernel|Application Error|WER' }
if ($events) {
    foreach ($e in $events | Select-Object -First 40) {
        $msg = ($e.Message -replace "`r?`n", ' ')
        if ($msg.Length -gt 400) { $msg = $msg.Substring(0, 400) }
        Say ('  [' + $e.TimeCreated.ToString('HH:mm:ss') + '] ' + $e.ProviderName + ' #' + $e.Id + ' ' + $msg)
    }
} else {
    Say '  （没有相关事件）'
}

Say ''
Say '=== 6. 服务配置核对（路径类问题的关键）==='
Run 'sc.exe' @('qc', $Service)
$imgKey = 'HKLM:\SYSTEM\CurrentControlSet\Services\' + $Service
if (Test-Path $imgKey) {
    $conf = Get-ItemProperty $imgKey -ErrorAction SilentlyContinue
    Say ('  ImagePath = ' + $conf.ImagePath)
    $img = $conf.ImagePath
    if ($img) {
        # ImagePath 可能是 \??\C:\...、\SystemRoot\System32\...、或裸 System32\... —— 三种都要还原
        $img = $img.Replace('"', '')
        if ($img.StartsWith('\??\')) { $img = $img.Substring(4) }
        elseif ($img.StartsWith('\SystemRoot\')) { $img = Join-Path $env:SystemRoot $img.Substring(12) }
        elseif ($img -match '^[Ss]ystem32\\') { $img = Join-Path $env:SystemRoot $img }
        Say ('  文件存在: ' + (Test-Path $img) + ' -> ' + $img)
    }
}

Say ''
Say '=== 7. 收尾 ==='
$out = Join-Path $env:GITHUB_WORKSPACE 'oenetlimit-out'
New-Item -ItemType Directory -Force -Path $out | Out-Null
Copy-Item (Join-Path $Work '*') $out -Force -ErrorAction SilentlyContinue
Say ('产物目录: ' + $out)
Run 'sc.exe' @('stop', $Service) | Out-Null
Run 'sc.exe' @('delete', $Service) | Out-Null
Say ('报告: ' + $Log)

# 结论不决定流水线红绿：这是调查，不是回归测试
exit 0
