# 补丁模块实现

补丁页负责三件事：定位并修改磁盘文件、修改运行中进程的内存、管理备份与回滚。所有补丁数据以字节锚点、RVA、原字节和新字节描述，界面只负责展示和编排，真正的读写逻辑在 `features/patch`。

## 界面截图

![补丁页文件体检](/assets/images/screenshot-patch.png)

*补丁页文件体检。*

![内存 patch 子页](/assets/images/screenshot-patch-memory.png)

*内存 patch 子页。*

![备份管理子页](/assets/images/screenshot-patch-backup.png)

*备份管理子页。*

![广播窗口化子页](/assets/images/screenshot-patch-broadcast.png)

*广播窗口化子页。*

![假截图子页](/assets/images/screenshot-patch-fakescreen.png)

*假截图子页。*

![ffmpeg 补丁子页](/assets/images/screenshot-patch-ffmpeg.png)

*ffmpeg 补丁子页。*


## 1. 代码入口

| 模块 | 职责 |
| --- | --- |
| `app/gui/pages/patch/tab.py` | 体检表、批处理、进度、进程轮询、工具子页 |
| `features/patch/tables.py` | 文件方案、内存补丁、扩展目标与 MMPC 文件补丁的数据表 |
| `features/patch/engine.py` | 锚点定位、文件状态、应用/还原、备份与原子写回 |
| `features/patch/memory_patch.py` | 进程/模块定位、锚点校验、重定位、多写入点逆序回滚 |
| `features/patch/verify.py` | 安装目录体检、缓存、备份列表与报告 |
| `features/patch/broadcast.py`、`ffmpeg_sdl.py` | 广播窗口化与 ffmpeg 整窗刷新专项补丁 |
| `features/patch/fake_screen.py` | 假截图 shellcode 生成与文件/内存注入 |
| `features/patch/crypto.py`、`oseasy_config/passwd.py` | core.conf 密码加解密与签名 |
| `app/gui/pages/patch/tools/` | 备份管理、广播窗口化、假截图、ffmpeg 子页 |

## 2. 数据模型与定位

一条文件补丁由 `target`、锚点 `anchor`、锚点偏移 `anchor_off`、原字节 `orig` 和新字节 `new` 组成；一个方案可包含多个写入点，同一文件的多个站点必须全部匹配才会写入。

`locate()` 的流程：

1. 按文件名读取目标文件。
2. 在文件中查找锚点；要求唯一命中。
3. 在锚点偏移处检查 `orig`，已等于 `new` 时视为已完成（幂等）。
4. 校验可选的语义窗口和版本签名；不同版本或字节不符直接拒绝写入。

文件补丁默认生成 `<文件名>.bak`，写入采用同目录临时文件、`fsync` 和 `os.replace`，避免中途失败留下半个文件；写入后回读 = 验证。还原只使用已有备份，不根据新字节推算旧内容。

当前数据表包含 5 个文件方案、12 条内存补丁、10 个扩展目标和 1 个单独的 MMPC 文件补丁。数量由 `tables.py` 决定；新增补丁需要同时提供样本身份、锚点和原/新字节，不能只写一个偏移。

## 3. 内存补丁

内存补丁通过 `OpenProcess`、模块枚举、`ReadProcessMemory` 和 `WriteProcessMemory` 操作目标进程，不修改磁盘文件，重启进程后失效。

流程如下：

1. 按进程名查找 PID，按模块名取加载基址。
2. 由 RVA 计算运行时地址，校验锚点与版本边界。
3. 存在重定位点时，根据模块实际基址计算 delta 并修正绝对地址。
4. 对多写入点逐项写入并回读；任一站点失败就逆序回滚本进程已写入的站点。
5. 单条失败不影响同批其它补丁；结果以“成功/失败/已回滚”记录。

## 4. 专项补丁

### 广播窗口化

`broadcast.py` 修改 `MultiClient.exe` 中 `ScreenRender` 启动参数的 `fullscreen` 取值，使全屏广播以普通窗口显示；可附带「不锁键鼠」「不切换桌面」子项。数据表和方案说明见 [统一窗口广播补丁方案](../../oseasy/reports/screenbroadcast/50_PATCH_UNIFIED_WINDOW.md)。

### ffmpeg 整窗刷新

`ffmpeg_sdl.py` 将 `SDL_UpdateRect` 的 x/y/w/h 四个参数改为 0，使每帧刷新整个窗口，修复拉大播放窗口后的花屏。四个站点各 4 字节，文件长度不变、不移动地址；修改前保留 `.bak`。

### 假截图

`fake_screen.py` 生成替换 `StudentLogic.dll` 截图函数的 shellcode，从本地 32bpp BMP 读取像素。当前 payload 的栈帧布局存在已知缺陷，默认拒绝写入；只有显式传入 `allow_unverified` 才会执行。该功能应只在隔离虚拟机中验证，不能作为稳定功能使用。

### MMPC 文件补丁与 USB/网络限制

MMPC 文件补丁需要停止 MMPC 服务后替换目标字节；USB 与 OeNetLimit 解锁通过平台层 IOCTL 或驱动策略清零完成，属于运行时状态修改，不卸载驱动。

## 5. 后台任务与安全流程

- 体检查询按目标文件的 `(mtime_ns, size)` 缓存，文件变化后自动失效。
- 页面在后台线程执行文件读写和批量补丁，进度条与日志写回主线程。
- 进程轮询按可调间隔刷新运行状态；`patch.watch_ms` 控制间隔，拖动窗口或退出时暂停。
- 应用前需要确认选中项的效果与停止条件；涉及 MMPC 服务的条目先停止服务再写入。
- 假截图、内存补丁和非 Windows 平台会明确拒绝执行；不支持的平台不会静默跳过。

## 6. 验证与限制

- 单元测试位于 `tests/cases/patch.py`，界面测试位于 `tests/gui/patch*.py`；覆盖锚点定位、幂等、原子写、回滚与报告。
- 文件补丁绑定具体版本；`MD5` 或锚点不确定时 fail-closed。
- 内存补丁需要目标进程运行且版本匹配，管理员权限、反作弊或保护机制会影响写入。
- 所有补丁都可能影响教学软件稳定性；先备份、在隔离环境验证，再决定是否应用到实际设备。

## 7. 相关文档

- [统一窗口广播补丁方案](../../oseasy/reports/screenbroadcast/50_PATCH_UNIFIED_WINDOW.md)
- [OsEasy 配置页实现](oseasy-config.md)
- [解锁动作实现](unlock.md)
