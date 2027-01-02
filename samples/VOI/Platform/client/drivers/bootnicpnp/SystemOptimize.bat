@echo off
SetLocal EnableDelayedExpansion

::1禁用系统脱机文件
sc config CscService start= DISABLED

::2禁用休眠模式
%SYSTEMROOT%\System32\powercfg.exe -setactive 381b4222-f694-41f0-9685-ff5bb260df2e
powercfg -change -monitor-timeout-ac 0
powercfg -change -monitor-timeout-dc 0
powercfg -change -disk-timeout-ac 0
powercfg -change -disk-timeout-dc 0
powercfg -change -standby-timeout-ac 0
powercfg -change -standby-timeout-dc 0
powercfg -change -hibernate-timeout-ac 0
powercfg -change -hibernate-timeout-dc 0
powercfg -h OFF
%SYSTEMROOT%\System32\powercfg.exe -setactive a1841308-3541-4fab-bc81-f71556f20b4a
powercfg -change -monitor-timeout-ac 0
powercfg -change -monitor-timeout-dc 0
powercfg -change -disk-timeout-ac 0
powercfg -change -disk-timeout-dc 0
powercfg -change -standby-timeout-ac 0
powercfg -change -standby-timeout-dc 0
powercfg -change -hibernate-timeout-ac 0
powercfg -change -hibernate-timeout-dc 0
powercfg -h OFF
%SYSTEMROOT%\System32\powercfg.exe -setactive 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c
powercfg -change -monitor-timeout-ac 0
powercfg -change -monitor-timeout-dc 0
powercfg -change -disk-timeout-ac 0
powercfg -change -disk-timeout-dc 0
powercfg -change -standby-timeout-ac 0
powercfg -change -standby-timeout-dc 0
powercfg -change -hibernate-timeout-ac 0
powercfg -change -hibernate-timeout-dc 0
powercfg -h OFF
%SYSTEMROOT%\System32\powercfg.exe -setactive 381b4222-f694-41f0-9685-ff5bb260df2e

::3禁用windows程序自动升级
sc config wuauserv start= DEMAND

::4禁用任务计划
chcp 437 
schtasks /change /disable /tn  "\Microsoft\Windows\Application Experience\AitAgent"
schtasks /change /disable /tn  "\Microsoft\Windows\Autochk\Proxy"
schtasks /change /disable /tn  "\Microsoft\Windows\Bluetooth\UninstallDeviceTask"
schtasks /change /disable /tn  "\Microsoft\Windows\Customer Experience Improvement Program\Consolidator"
schtasks /change /disable /tn  "\Microsoft\Windows\Customer Experience Improvement Program\KernelCeipTask"
schtasks /change /disable /tn  "\Microsoft\Windows\Customer Experience Improvement Program\UsbCeip"
schtasks /change /disable /tn  "\Microsoft\Windows\Defrag\ScheduledDefrag"
schtasks /change /disable /tn  "\Microsoft\Windows\Diagnosis\Scheduled"
schtasks /change /disable /tn  "\Microsoft\Windows\DiskDiagnostic\Microsoft-Windows-DiskDiagnosticDataCollector"
schtasks /change /disable /tn  "\Microsoft\Windows\PerfTrack\BackgroundConfigSurveyor"
schtasks /change /disable /tn  "\Microsoft\Windows\Registry\RegIdleBackup"
schtasks /change /disable /tn  "\Microsoft\Windows\Shell\WindowsParentalControls"
schtasks /change /disable /tn  "\Microsoft\Windows\Shell\WindowsParentalControlsMigration"
schtasks /change /disable /tn  "\Microsoft\Windows\SystemRestore\SR"
schtasks /change /disable /tn  "\Microsoft\Windows\Windows Media Sharing\UpdateLibrary"
schtasks /change /disable /tn  "\Microsoft\Windows\WindowsBackup\ConfigNotification"
schtasks /change /disable /tn  "\Microsoft\Windows Defender\MP Scheduled Scan"
schtasks /change /disable /tn  "\Microsoft\Windows Defender\MpIdleTask" 
schtasks /change /disable /tn  "\Microsoft\Windows\RAC\RacTask"
schtasks /change /disable /tn  "\Microsoft\Windows\Maintenance\WinSAT"
schtasks /change /disable /tn  "\Microsoft\Windows\Application Experience\programDataUpdater"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\ActivateWindowsSearch"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\ConfigureInternetTimeService"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\DispatchRecoveryTasks"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\ehDRMInit"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\InstallPlayReady"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\mcupdate"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\MediaCenterRecoveryTask"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\ObjectStoreRecoveryTask"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\OCURActivate"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\OCURDiscovery"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\PBDADiscovery"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\PBDADiscoveryW1"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\PBDADiscoveryW2"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\PeriodicScanRetry"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\PvrRecoveryTask"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\PvrScheduleTask"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\RecordingRestart"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\RegisterSearch"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\ReindexSearchRoot"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\SqlLiteRecoveryTask"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\StartRecording"
schtasks /change /disable /tn  "\Microsoft\Windows\Media Center\UpdateRecordPath"
schtasks /change /disable /tn  "\Microsoft\Windows\MemoryDiagnostic\CorruptionDetector"
schtasks /change /disable /tn  "\Microsoft\Windows\MemoryDiagnostic\DecompressionFailureDetector"
schtasks /change /disable /tn  "\Microsoft\Windows\MobilePC\HotStart"
schtasks /change /disable /tn  "\Microsoft\Windows\MUI\LPRemove"
schtasks /change /disable /tn  "\Microsoft\Windows\Multimedia\SystemSoundsService"
schtasks /change /disable /tn  "\Microsoft\Windows\NetTrace\GatherNetworkInfo"
schtasks /change /disable /tn  "\Microsoft\Windows\Ras\MobilityManager"
schtasks /change /disable /tn  "\Microsoft\Windows\SideShow\GadgetManager"
schtasks /change /disable /tn  "\Microsoft\Windows\UPnP\UPnPHostConfig"
schtasks /change /disable /tn  "\Microsoft\Windows\WDI\ResolutionHost"
schtasks /change /disable /tn  "\Microsoft\Windows\Windows Error Reporting\QueueReporting"
schtasks /change /disable /tn  "\Microsoft\Windows\Windows Filtering Platform\BfeOnServiceStartTypeChange"
schtasks /change /disable /tn  "\Microsoft\Windows\CertificateServicesClient\SystemTask"
schtasks /change /disable /tn  "\Microsoft\Windows\CertificateServicesClient\UserTask"
schtasks /change /disable /tn  "\Microsoft\Windows\RemoteAssistance\RemoteAssistanceTask"
schtasks /change /disable /tn  "Adobe Flash Player Updater"

::5关闭系统启动时的磁盘整理
reg add "HKLM\SOFTWARE\Microsoft\Dfrg\BootOptimizeFunction" /v "Enable" /t REG_SZ /d "N" /f

::6禁用关机清除页面文件
reg add "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management" /v "ClearPageFileAtShutdown" /t REG_DWORD  /d 00000000 /f

::7关闭自动整理磁盘碎片
sc config defragsvc start= DISABLED

::8禁用帐户密码更改
reg add "HKLM\SYSTEM\CurrentControlSet\Services\Netlogon\Parameters" /v "DisablePasswordChange" /t REG_DWORD  /d 00000001 /f

::9禁用系统还原
sc config sdrsvc start= DISABLED


::10禁用上次访问时间
SHIFT 
reg add "HKLM\SYSTEM\CurrentControlSet\Control\FileSystem" /v "NtfsDisableLastAccessUpdate" /t REG_DWORD  /d 00000001 /f


::11禁用超级预读取
SHIFT 
sc config SysMain start= DISABLED


::12禁用程序崩溃时保存的运行数据
SHIFT 
reg add "HKLM\SYSTEM\CurrentControlSet\Control\CrashControl" /v "CrashDumpEnabled" /t REG_DWORD  /d 00000000 /f
reg add "HKLM\SYSTEM\CurrentControlSet\Control\CrashControl" /v "LogEvent" /t REG_DWORD  /d 00000000 /f
reg add "HKLM\SYSTEM\CurrentControlSet\Control\CrashControl" /v "SendAlert" /t REG_DWORD  /d 00000000 /f

::13禁用Windows索引服务
sc config WSearch start= DISABLED


::14事件日志大小调至64k
SHIFT 
reg add "HKLM\SYSTEM\CurrentControlSet\Services\Eventlog\Application" /v "MaxSize" /t REG_DWORD  /d 00010000 /f
reg add "HKLM\SYSTEM\CurrentControlSet\Services\Eventlog\Security" /v "MaxSize" /t REG_DWORD  /d 00010000 /f
reg add "HKLM\SYSTEM\CurrentControlSet\Services\Eventlog\System" /v "MaxSize" /t REG_DWORD  /d 00010000 /f


::15禁用反间谍软件
SHIFT 
sc config WinDefend start= DISABLED


::16 关闭UAC通知
SHIFT 
reg add "HKLM\SOFTWARE\Microsoft\Security Center" /v "UacDisableNotify" /t REG_DWORD  /d 00000001 /f
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System" /v "EnableLUA" /t REG_DWORD  /d 00000000 /f

::17禁用操作中心提示
SHIFT 
reg add "HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Policies\Explorer" /v "HideSCAHealth" /t REG_DWORD  /d 00000001 /f

::18减少IE临时文件
SHIFT 
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings\5.0\Cache\Content" /v "CacheLimit" /t REG_DWORD  /d 00000190 /f
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings\Cache\Content" /v "CacheLimit" /t REG_DWORD  /d 00000190 /f
reg add "HKEY_USERS\.DEFAULT\Software\Microsoft\Windows\CurrentVersion\Internet Settings\5.0\Cache\Content" /v "CacheLimit" /t REG_DWORD  /d 00000190 /f
reg add "HKEY_USERS\.DEFAULT\Software\Microsoft\Windows\CurrentVersion\Internet Settings\Cache\Content" /v "CacheLimit" /t REG_DWORD  /d 00000190 /f
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings\Cache\Paths" /v "Paths" /t REG_DWORD  /d 00000004 /f
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings\Cache\Paths\path1" /v "CacheLimit" /t REG_DWORD  /d 00000064 /f
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings\Cache\Paths\path2" /v "CacheLimit" /t REG_DWORD  /d 00000064 /f
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings\Cache\Paths\path3" /v "CacheLimit" /t REG_DWORD  /d 00000064 /f
reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings\Cache\Paths\path4" /v "CacheLimit" /t REG_DWORD  /d 00000064 /f

::默认执行::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::

reg add "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters" /v "EnableSuperfetch" /t REG_DWORD /d 00000000 /f
reg add "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters" /v "EnablePrefetcher" /t REG_DWORD /d 00000000 /f
reg add "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters" /v "EnableBootTrace" /t REG_DWORD /d 00000000 /f

::开启离开模式
reg add "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Power" /v "AwayModeEnabled" /t REG_DWORD  /d 00000001 /f

::4Microsoft .NET Framework调为手动
sc stop clr_optimization_v2.0.50727_32
sc config clr_optimization_v2.0.50727_32 start= DEMAND 
sc stop clr_optimization_v2.0.50727_64
sc config clr_optimization_v2.0.50727_64 start= DEMAND 
:::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::::

EndLocal