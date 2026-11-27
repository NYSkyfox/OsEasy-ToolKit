# 工作流索引

GitHub Actions **不支持工作流子目录**，所以分组靠文件名前缀：

| 前缀 | 含义 |
|---|---|
| `probe-` | 探测真实目标：端口、8045、9003、9030 的协议闭环 |
| `re-` | frida 抓取与口令解密 |
| `ui-` | 截图、控件树、界面自动化 |
| `verify-` | 补丁与回归校验 |

全部工作流都是 `workflow_dispatch`（手动触发），默认跑在 GitHub 托管的 Windows runner 上。

| 文件 | 原名称 | 触发输入 | 步骤 | 用途 |
|---|---|---|---|---|
| `probe-8045-lisshelper.yml` | `probe8045.yml` | `wait_seconds`, `auto_start_lisshelper`, `probe_timeout`, `skip_lissnet` | 9 | 8045 监听探测，缺监听时手动拉起 LissHelper.exe 回退 |
| `probe-9003-fake-teacher.yml` | `fake9003.yml` | `listen_port`, `duration`, `expect`, `start_real_student`, `broadcast_channel`, `ctrlcode` | 7 | 自建假教师，验证 9003 握手与指令帧（码表自检 + 真 Student 连入观察） |
| `probe-9003-zero-file.yml` | `zero_file_9003.yml` | `commands`, `exfil`, `wait_seconds` | 6 | 9003 cmd 0x0D 远程命令通道，学生端不落盘、输出由 curl.exe 回传 |
| `probe-9030-agent.yml` | `probe9030_agent.yml` | `wait_seconds` | 7 | 9030 寻呼拉起 SYSTEM Agent，跑文件浏览 / 上传下载 / 截图 / 命令协议 |
| `probe-9030-fullchain.yml` | `probe9030_fullchain.yml` | `toolkit_tag`, `wait_seconds`, `run_py_mode` | 12 | 全链路：安装 MMPC 服务 → 9030 寻呼 → 收 Agent → Python 环境诊断 |
| `probe-9030-rce.yml` | `probe9030_rce.yml` | `wait_seconds`, `rev_port`, `http_port` | 7 | 9030 killallproc 写入 kill3.bat 并执行，PowerShell 反连（SYSTEM 权限） |
| `probe-9030-singlecmd.yml` | `probe9030_singlecmd.yml` | `wait_seconds`, `cmd` | 7 | 9030 killallproc 单条命令闭环，输出 POST 回接收端 |
| `probe-port-scan.yml` | `portprobe.yml` | `ports`, `wait_seconds`, `poll_interval`, `start_mmpc_service`, `start_exe`, `start_args`, `start_wait`, `start_cmdline`, `capture_udp_ports` | 7 | 通用端口探测，端口由输入决定；记录监听者，可选抓 UDP 入包 |
| `probe-port-watch.yml` | `portcheck.yml` | `proc`, `wait_seconds`, `inject` | 7 | 拉起指定 Os-Easy 组件后轮询端口占用 / 监听变化 |
| `re-capture-password.yml` | `capture.yml` | — | 4 | frida 挂钩抓取登录口令 |
| `re-decrypt-password.yml` | `decrypt.yml` | — | 4 | 解密已抓到的密文，还原原始口令 |
| `ui-automate.yml` | `automate.yml` | — | 3 | 启动 + 打开菜单 + 扫描表格行 |
| `ui-gui-shot.yml` | `gui-shot.yml` | `states` | 3 | MMPC 菜单各界面状态批量截图 |
| `ui-screenshot.yml` | `screenshot.yml` | — | 3 | 启动 Student.exe 并截图 |
| `ui-tree-dump.yml` | `uiadump.yml` | — | 3 | 启动 Student.exe 并 dump UIA 控件树 |
| `verify-mem-patch.yml` | `mem-patch-check.yml` | `process_mode`, `samples_dir` | 8 | 内存 / 文件补丁的静态与真实进程校验（ubuntu + windows 矩阵） |

## 选哪个

- 看 9030 整条链能不能跑通 → `probe-9030-fullchain.yml`
  （唯一依赖 releases 里工具箱资产 `toolkit-ci-1.12.9` 的工作流）
- 验证一条命令能不能执行 → `probe-9030-singlecmd.yml`（输入 `cmd`）
- 验证补丁点没被改坏 → `verify-mem-patch.yml`
- 只想知道谁在监听某端口 → `probe-port-scan.yml`（输入端口列表）

## 约定

1. 新增工作流必须带上述前缀之一，否则视为待整理。
2. 写进 PowerShell / cmd 的字符串保持纯 ASCII；注释可以中文。
3. 引用仓库内文件一律写仓库相对路径，例如 `tools/fake_teacher_9003.py`、`samples/os-easy/Student.exe`。
4. 样本目录是两层路径，PowerShell 里整体加引号：`"samples/os-easy"`。
5. 不要在工作流之间互相调用；重复的安装逻辑请抽成 `ci/` 下的脚本。

