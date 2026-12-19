# 8045 实测验证（GitHub Actions / Windows runner）

> 目的：在真实 Windows runner 上安装并启动 `MMPC.exe` 服务（根服务），观察它拉起了哪些学生端组件、
> 8045 是否被 `LissHelper` 监听，并对 6 条命令逐条发包验证协议契约。
> 关联：[`03_8045_PROTOCOL_SPEC.md`](03_8045_PROTOCOL_SPEC.md)（报文规范）、
> [`../others/07_PORT_8045_LOOPBACK.md`](../others/07_PORT_8045_LOOPBACK.md)（客户端矩阵）、
> 勘误：`../99_CONCLUSION.md` 台账 #20（support fail-open）。
> 日期：2026-11-08。

---

## 0. 结论速览

1. **MMPC 服务会拉起 LISS 组件**：`OE_MMPC` 服务 RUNNING → UDP 9030（2 s）→ `Student.exe`（8 s）→ **`LissHelper.exe`（10 s）→ `0.0.0.0:8045` 监听**。不需要教师端连接、也不需要在目标事先安装 LISS SDK。
2. **6 条 8045 命令全部实测通过协议断言**（workflow run `42479654799`，PASS 6/6）。
3. **`support-use-device-control` 是 fail-open**：无 `LISSClientSDK.dll`、无 `HKLM\SOFTWARE\LISSClient` 时仍回 `success`。REA 复核 `LissHelper!FUN_0040df20`：`No LissSDK` 分支**没有 `return FALSE`**，控制流落到函数末尾 `return 1`。
4. **`start-lissNet` 实锤拉起 `LISSNetInfoSniffer.exe`**（无 SDK 路径：杀旧进程 + `CreateProcessA`），某次运行还观察到 `DeviceControl_x64.exe` 新增。
5. 之前“8045 是需装 LISS 才活跃的潜伏总线”的判断已被实测推翻：**命令面默认存在，只是真实管控/广播/嗅探效果受 SDK 缺失影响**（相关报告已修正）。

---

## 1. 运行环境与文件

| 项 | 值 |
|---|---|
| Runner | `windows-latest`（GitHub Actions） |
| Python | 3.8（`actions/setup-python`，与机房一致） |
| 被测目标 | 仓库内 `samples/os-easy/`，以 junction `oe` 挂载 |
| MMPC 启动 | `New-Service OE_MMPC -BinaryPathName "<oe>\MMPC.exe"` + `Start-Service`；失败则 `Start-Process` 回退 |
| 探针 | `lisshelper8045_probe.py`（发包、回包断言、进程/监听快照、`results.json`/`summary.md`） |
| Workflow | `.github/workflows/probe8045.yml`（`workflow_dispatch`） |

可调输入：`wait_seconds`（默认 30）、`auto_start_lisshelper`（默认 true）、`probe_timeout`（默认 1.0）、`skip_lissnet`（默认 false）。

### 1.1 运行历史

| run | 结果 | 说明 |
|---|---|---|
| `42478691009` | ❌ | 探针输出中文 verdict 触发 Windows cp1252 `UnicodeEncodeError` → 已修（stdout 强制 UTF-8 + `PYTHONIOENCODING`） |
| `42479013631` | ✅ PASS 6/6 | MMPC → Student(8 s) + LissHelper(10 s)，8045 监听 |
| `42479314825` | ❌ | 新增 LISS inventory 步骤被 `reg.exe` 非 0 退出码打断 → 改纯 PowerShell |
| `42479580606` | ⏹ cancelled | 旧版 inventory 全盘递归搜索过慢，取消 |
| **`42479654799`** | ✅ **PASS 6/6** | 最终版：settle 2 s、每命令后进程增量、末尾重测 check-liss-sdk、LISS 清单 |

---

## 2. MMPC 服务拉起证据（run 42479654799，`bringup.txt`）

```
SERVICE_NAME: OE_MMPC
        TYPE               : 10  WIN32_OWN_PROCESS
        STATE              : 4  RUNNING

first-seen ports:
  UDP/8045  at 10s  UDP    0.0.0.0:8045           *:*   7260
  UDP/9030  at 2s   UDP    0.0.0.0:9030           *:*   2980

first-seen processes:
  MMPC        pid=2980  at 2s
  Student     pid=7900  at 8s
  LissHelper  pid=7260  at 10s

current UDP listeners (8045/9030/8454):
  UDP :::9030  pid=2980(MMPC)
  UDP :::8045  pid=7260(LissHelper)
```

- **8045 的监听方 = `LissHelper.exe`**（PID 与 8045 端口归属一致）；
- 未连接教师端、未安装 LISS SDK 时，`LissHelper` 仍被拉起；
- `DeviceControl_x64.exe` 在部分运行中于探针开始前已存在、部分在探针期间出现（见 §5 残留）。

---

## 3. 六条命令实测矩阵

run `42479654799`（2026-11-08）：

| # | `type` | 请求字节 | 回包 | 时延 | 判定 |
|---|---|---|---|---|---|
| 1 | `check-liss-sdk` | 25 | `failed` | 2.0 ms | PASS |
| 2 | `can-broadcast` | 24 | `success` | 2.0 ms | PASS |
| 3 | `support-use-device-control`（四维 true） | 103 | `success` | 2.0 ms | PASS（fail-open） |
| 4 | `stop-device-control`（四 stop true） | 112 | `success` | 4.0 ms | PASS（恒 success） |
| 5 | `send-broadcast-type`（`closeall`, start=false） | 71 | 无回包 | — | PASS（预期） |
| 6 | `start-lissNet`（ip/mac/filepath） | 82 | 无回包 | — | PASS（预期） |

- **开头与末尾各测一次 `check-liss-sdk`，均为 `failed`** ⇒ 排除“启动竞态”；
- 回包源均为 `127.0.0.1:8045`，源端口校验通过；
- 末尾重测 `check-liss-sdk` 仍 `failed`，而 `support` 为 `success` ⇒ 服务端语义独立于客户端判定。

---

## 4. `support-use-device-control` fail-open（勘误）

| 证据 | 内容 |
|---|---|
| CI 实测 | `check-liss-sdk=failed` 同时 `support=success`；`liss_inventory.txt` 显示无 `LISSClientSDK.dll`、注册表键不存在 |
| REA | `LissHelper!FUN_0040df20`（`ev_23640a25…`）：`p_IsSupportMMCStrategy==NULL || p_SendMMCStopStrategy==NULL` 分支只打 `No LissSDK` 日志，**无 `return FALSE`**，控制流落到末尾 `return 1` ⇒ `success` |
| 影响 | 客户端 `!(reply=="failed")` 的“超时=支持”之外，**服务端无 SDK 时也恒成功**，因此 `support` 不能用于判断能力；唯一可靠探针是 `check-liss-sdk` |

已同步修正：`others/03_LISSHELPER_REVERSE.md` §6.1/§17、`others/07_PORT_8045_LOOPBACK.md` §0/§5、
`behaviorcontrol/03_8045_PROTOCOL_SPEC.md` §2.1、`00_SYSTEM_ARCHITECTURE.md` §22、`99_CONCLUSION.md` 台账 #20。

---

## 5. `start-lissNet` 副作用

| 运行 | 探针前后新增进程 |
|---|---|
| `42479013631` | `DeviceControl_x64.exe`、`LISSNetInfoSniffer.exe` |
| `42479654799` | `LISSNetInfoSniffer.exe` |

- 无 SDK 路径符合静态：先结束旧 `LISSNetInfoSniffer.exe`，再以 `"x86\LISSNetInfoSniffer.exe " + ip + mac + filepath` `CreateProcessA`；
- 探针发送的 `ip/mac` 来自 runner 实际网卡（示例 `10.1.0.130 / 7C:ED:8D:70:6B:3D`），`filepath=""`；
- 嗅探器是否真正抓包/上报，抓包与进程证据均未覆盖（残留）。

---

## 6. 环境清单（`liss_inventory.txt`）

```
files matching LISS/Liss under package:
  oe\LissHelper.exe                  185856
  oe\skin\liss-warning.png           567
  oe\x86\LISSMonDb.dll               0
  oe\x86\LISSNetInfoSniffer.exe      513024

registry HKLM:\SOFTWARE\LISSClient: key NOT found
LISSClientSDK.dll in common dirs (depth<=2): none found
```

⇒ 本包**不带** LISS SDK，但 8045/LissHelper 仍工作（见 §2、§3）。

---

## 7. 工件与复跑

工件（每次 run 上传 `probe8045_output`）：

- `bringup.txt`（服务状态 + 9030/8045/8454 first-seen + 进程 first-seen）
- `liss_inventory.txt`（文件/注册表/SDK 搜索）
- `results.json` / `summary.md`（六条命令矩阵、回包原文、时延、进程增量）
- `netstat_*.txt`（每 2 s 快照）、`tasklist_before/after.csv`、`udp_endpoints_after.txt`、`procs_after.txt`
- `probe_exit.txt`

复跑：Actions → `probe8045` → Run workflow；输入见 §1。

---

## 8. 残留

1. **`DeviceControl_x64.exe` 的触发归属**：可能来自 `npd-auto`、Student 守护定时器或 `start-lissNet` 间接触发，当前仅“探针前后新增”，未逐 PID 归因；
2. **父进程链**：只证明 MMPC 启动后 10 s 出现 `LissHelper`，未取证其父进程（`tasklist` 无 PPID；需 WMI/ETW）；
3. **嗅探器行为**：`LISSNetInfoSniffer.exe` 实际抓包/关键词匹配/上报未验证；
4. `support` fail-open 的设计意图未知（二进制推断为“缺失即放行”的默认路径）。