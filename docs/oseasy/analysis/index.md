# 分析记录

本目录记录教学系统相关组件、协议链路、屏幕广播、驱动行为和现场联调的分析过程与结论。

## 协议与连接

- [屏幕广播组播地址与端口：抓包实证](/oseasy/analysis/broadcast-multicast-capture)
- [9003 伪学生端连接链路核对](/oseasy/analysis/fake-student-9003)
- [局域网扫描导致学生机掉线：根因确认](/oseasy/analysis/scan-drop-rootcause)
- [学生端掉线 1–2 秒又自动恢复：静态逆向报告](/oseasy/analysis/scan-drop-student-heartbeat)
- [教师端 9003 connect-then-close 行为逆向报告](/oseasy/analysis/scan-drop-teacher9003)
- [教师端远程关机/远程重启完整链路](/oseasy/analysis/shutdown-restart-chains)
- [教师端解除连接数限制内存 patch 无效的根因分析](/oseasy/analysis/maxconnect)

## 显示与广播

- [广播画面直连窗口放大花屏分析与修补](/oseasy/analysis/cast-window-resize)
- [ffmpeg.exe 整窗刷补丁定位、字节与验证](/oseasy/analysis/ffmpeg-sdlrect-patch)

## 驱动与组件

- [学生端管控组件启动与停止](/oseasy/analysis/driver-start-stop)
- [easyusbflt 无法被管理员停止的原因](/oseasy/analysis/easyusbflt-not-stoppable)
- [OeNetLimit 停止后无法重新启动分析](/oseasy/analysis/oenetlimit-reload)
- [OeNetLimit 是否可以不重启重新打开](/oseasy/analysis/oenetlimit-restart-without-reboot)
- [不重启能否停掉 OeNetLimit 与 easyusbflt](/oseasy/analysis/stop-drivers-without-reboot)

## 授权、配置与补丁

- [加密狗内授权数据与无狗可行性](/oseasy/analysis/dongle-auth-state)
- [教师端加密狗状态机与 5 台上限来源](/oseasy/analysis/dongle-teacher-flow)
- [Os-Easy 配置工具落地规格](/oseasy/analysis/os-easy-config-tool)
- [MMPC 9030 命令矩阵](/oseasy/analysis/mmpc9030-command-matrix)
- [学生端拦截远程关机/重启 patch 根因与修正](/oseasy/analysis/noshutdown)
- [VOI 客户端每次还原状态窗分析](/oseasy/analysis/voi-restore-mode)

## 相关文档

- [分析报告总览](/oseasy/reports/)
- [项目架构说明](/development/ARCHITECTURE)
