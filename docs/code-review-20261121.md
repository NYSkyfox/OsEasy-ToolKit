# OsEasy-ToolKit 代码审查清单（2026-11-21）

审查范围：`oseasy_toolkit/` 全部产品代码（约 11.6k 行）+ `cli.py` + `capture/` + `catalog/`，另抽查 `tests/`、`tools/`。
审查方式：逐行通读 + 机械扫描（AST 死代码/异常/长函数）+ 定点复现（`hasattr` 校验、GUID 分段、返回值实测）。

> **状态（2026-11-21，v1.3.0）：R1–R70 已全部处理完并随版本发布**，实现过程中新发现一项（R71，假截图 payload 的栈帧布局缺陷，默认禁用 + 记录待重写），逐条结论见文末「修复结果」。

编号规则：P1 = 会崩溃/功能完全不可用/数据错乱；P2 = 明确缺陷或资源泄漏，能跑但不该留着；P3 = 死代码/重复实现/整洁度。回复编号即可指定要改的项。

---

## P1（建议必修，8 项 + 1 项确认）

| 编号 | 位置 | 问题 | 建议 |
|---|---|---|---|
| R1 | `patch/shellcode.py:18` | 该文件只导入 `wintypes`，却引用 `memory.py`/`engine.py` 里的 10 个名字（`_k32` `_last_err` `_PROCESS_ALL_ACCESS` `_PAGE_EXECUTE_READWRITE` `_find_pid_by_name` `_get_module_base` `_point_offset` `_bak_path`），另有 `_NOP3` `_PROLOGUE3` 全项目无定义。实测这些名字在模块里全部缺失 → `apply_fake_screen`/`apply_fake_screen_mem` 一调用就 NameError。**假截图 patch 功能 100% 不可用**（GUI 假截图按钮、CLI `--fake-screen`） | 补齐导入 + 定义两个常量；加一条冒烟（目录不存在时返回 False 而非抛异常） |
| R2 | `patch/shellcode.py:235-237` | epilogue 是 `pop ebp` / `leave` / `ret`，ebp 被弹两次，`ret` 取到上一层返回地址，栈指针整体上移 → 注入后学生端栈错乱 | 删掉 `pop ebp`，只留 `leave` / `ret` |
| R3 | `patch/shellcode.py:221-225` | `fail_black` 路径 `shl eax,2` 后 eax 已是 4×像素数（字节数），再 `rep stosd` 按**双字**计数 → 实际清零 4 倍字节，越界覆盖调用方缓冲区。触发条件是「BMP 选错/尺寸不符/非 32bpp」，正是常见误操作 | 改 `rep stosb`（`0xF3 0xAA`），或先 `shr eax,2` |
| R4 | `patch/runtime_unlock.py:115-120` | `{53F56307-B6BF-11D0-94F2-00A0C91EFB8B}.split('-')` 只有 5 段，代码却取 `parts[5]` → IndexError 被 `except Exception` 吞掉返回 0，于是 `usb_unlock_full` 打印「未检测到 USBSTOR 设备（U 盘未插入？）」。**USB 重枚举从未成功执行过**，报错方向还误导用户去查硬件 | 删掉 `parts[5]`（前 5 段正好 16 字节）；异常文本回传而不是吞掉 |
| R5 | `services/lisshelper.py:454` + `cli.py:186` + `gui/tabs_net.py:1332` | `probe()` 返回的是 `main()` 的退出码 int，两个调用方都当 dict 用：CLI 必抛 `TypeError`（`oseasy liss --probe` 完全不可用）；GUI 成功时显示 `探针完成: None`，失败时 `int.get` 抛异常被 `_pump` 吞掉，用户什么都看不到。另外 `probe(on_log=...)` 的日志只进 stdout，GUI 里拿不到 | 让 `probe()` 返回 `summary` dict（`main()` 已经算好了），退出码移到 `__main__` |
| R6 | `services/teacher.py:310-313`、`:328-339` | `_reader` 收到 EOF 只 `break`，既不 close 也不通知；`_handle` 的退出条件 `not self.clients or conn.fileno()==-1` 因此永远不成立 → **每次学生断线泄漏 1 个线程 + 1 个句柄**，`clients` 只增不减，`oseasy teacher --once` 永远等不到会话结束 | `_reader` 收尾时 `shutdown`+`close`+从 `clients` 移除；`_handle` 改成 `reader.join()` 而非 0.2s 轮询 |
| R7 | `gui/tabs_patch.py:851-853`、`:861-862` | `bg.submit` 的 lambda 在**后台线程**里执行 `self.v_dir.get()` / `self.v_bmp.get()`，即非主线程访问 Tcl 解释器。Tcl 非线程安全，表现为随机 `RuntimeError: main thread is not in main loop` 或假死，且不可稳定复现。全量核查后只有这两处漏了（其余回调都走了队列） | 提交前在主线程取值，worker 只接收普通字符串 |
| R8 | `services/mmpc9030.py:26` | `raw = (values.get(name) or "").strip()`：值来自 CLI 的 `json.loads(--json)` 时可能是 int → `AttributeError`；且 `or ""` 会把合法的 `0`/`False` 当「未填」，`{"broadcast": 0}` 反而报必填 | 区分 None/空串与 0；非字符串值跳过 `.strip()` |
| R9 | `services/agent_py.py:166` + `:34` | HELLO 行把未编码的 `USERNAME`/`COMPUTERNAME` 用 `encode("ascii")` 发出。教学现场中文机器名/用户名极常见 → `UnicodeEncodeError`，被文件末尾的 `try/except: pass` 整体吞掉，进程静默退出。现象是「投放成功但永远等不到反连」，日志零线索。PowerShell 版用 ASCII 编码器只把中文换成 `?` 不会断连，两条路径行为不一致 | HELLO 也走 base64（与协议其它字段一致），或至少 `errors="replace"` |

## P2（明确缺陷，建议排期修）

### 9003 / 教师端 / 学生端

- **R10** `services/teacher.py:257` —— `send()` 遍历 `clients` 时没有逐连接容错，第一个死连接抛 `OSError` 就中断整个循环，**后面的健康学生永远收不到这一帧**。建议逐连接 try + `_drop_client()`，顺便消除 `stop()`/`finally` 里的重复 close。
- **R11** `services/student.py:182` —— `screen_jpeg` 是 `return open(...).read()`，每收到一次心跳（默认 5s）漏一个句柄，Windows 上还会锁住该 jpg 让用户替换失败。改 `with open`。
- **R12** `services/student.py:159` —— 每收到一帧策略就新建一个 UDP socket，`s.close()` 在 try 内，`sendto` 失败即泄漏；`self.policies` 无上限（教师端 3s 一帧，一天几万条常驻）。socket 提到构造期复用 + `deque(maxlen=200)`。
- **R13** `services/student.py:104` —— 身份帧两连发在 try 之外，教师端 accept 后立刻关闭（端口探测/`--once`/重启）时 `BrokenPipeError` 冒出 `_loop`，`on_state(connected=False)` 不执行，GUI 一直显示「已连接」。整段包 try/finally。
- **R14** `services/student.py:263` —— `FileReceiver` 若在结束帧前再收到一次文件头，旧 `fh` 被覆盖不 close；`rlen` 只校验下界不校验上界，对端声明超大长度时 `buf` 无限增长打爆内存；头里的 `size` 不用于校验实际写入。
- **R15** `gui/tabs_9003.py:280` —— 「连接」在主线程同步调 `StudentClient.start()`（`create_connection(timeout=5)`），目标不可达时窗口假死 5 秒、Windows 标「未响应」，用户往往重复点击。改 `bg.submit` + 成功后切状态。
- **R16** `gui/tabs_9003.py:104`、`:268` —— `float()/int()` 解析参数没有 try，`v_port="80a"` 之类输入抛 `ValueError`，Tk 只在控制台打 traceback，用户点「启动」**毫无反应**。抽一个 `_num()` 帮助函数报错到日志。
- **R17** `gui/tabs_9003.py:291` —— `disconnect()` 只停 `client`，不停 `self.receiver`（9100 文件接收），`on_close` 也漏了 → 9100 被永久占用，再次启动报 `address already in use`。
- **R18** `gui/tabs_9003.py:300-310` —— 每收到一帧就 `delete(*get_children())` 全量重建 Treeview，而 `_pump` 每 120ms 把队列里每条都执行一遍 → 高帧率下主线程被自己的重绘拖慢。改脏标记合并。

### 扫描 / 发现

- **R19** `services/discovery.py:73-81` —— Windows 下 IP 段与掩码段是**两个独立的全局正则**，再 `zip` 配对：多网卡/IPv6 网卡/缺掩码行时静默截断并错位，算出错误前缀且不报错；且不像 Linux 分支那样过滤 `169.254.`，`auto_cidr()` 取 `nets[0]` 可能选中 APIPA 网段 → **「一台都扫不到」且无提示**。建议按适配器块解析 + 优先选与默认路由同网段的条目。`需确认`：现场 Windows `ipconfig` 是否严格 1:1 同序（建议固化一份真实输出做测试）。
- **R20** `services/discovery.py:198` + `services/mmpc9030.py:58` —— 探测只看 `replies`，`res["error"]`（EACCES/ENETUNREACH/EMSGSIZE）被丢弃，于是「本机发包就失败了」和「主机不在网」表现完全一样——恰恰是现场排查最需要区分的信息。另 `send_one`/`send_cmd` 都没设 `SO_BROADCAST`，往广播地址发必然 EACCES。
- **R21** `services/scan_cache.py:109` —— `clear()` 在缓存文件本就不存在时返回 False（ENOENT 被当失败），`gui/scan_dialog.py:214` 据此报「清除失败」。语义应是「保证没有缓存」。
- **R22** `gui/scan_dialog.py:393` —— `stopped = "（已停止）" if self._t0 and rows and len(rows) < 1 else ""`：`rows` 非空时 `len>=1`、为空时前半段已假 → **恒为 False**。点「停止」后状态栏仍显示「扫描完成」。改传停止标志或用总数比较。
- **R23** `gui/scan_dialog.py:303` —— 扫描抛异常时也走 `_finish([])`，而 `_finish` 末尾无条件写缓存 → **用空结果覆盖上次的好数据**，还把 timeout/workers 写成 0。异常分支应跳过保存。

### UDP 9030 / 8045 链路

- **R24** `core/protocol.py:113-121` + `core/net.py:134` —— `parse_frames` 遇到畸形 `frameLen` 只 `break` 不重同步，坏字节全部留在 rest；`FrameReader.buf` 只增不减 → 流里混入非 9003 数据后内存无界增长，且**再也解不出任何帧**（表现为「连上了但一帧都收不到」）。`capture/pcap.py:170` 的同类逻辑反而有重同步，可复用。
- **R25** `services/zero_file.py:155` —— 先起 HTTP 回传监听（8080）再起教师端，后者绑定 9003 失败时异常上抛，8080 的 `serve_forever` 没人 stop → 端口泄漏 + 进程半死。先起最可能失败的那步，或失败时回滚。
- **R26** `services/mmpc_regress.py:486-509` —— `set-time` 阶段是系统级副作用，恢复点只有循环内一处（返回值被丢弃）和末尾一处；异常/Ctrl-C 时不恢复，**目标机时钟可能留在 +10 分钟**。整段包 try/finally + 重试 + 失败告警。
- **R27** `services/mmpc_regress.py:330,631` —— 全流程没有断言，`run_regress` **永远 return 0**，CI 里跑回归永远不会红；25 步里有回复的步骤既要等 recv 又要固定 `sleep(wait)`，纯等待占一分钟以上且被算进「命令耗时」。建议加 `expect` 判定 + `wait_until` 轮询 + 非 0 退出码。
- **R28** `services/mmpc_regress.py:199` —— `startswith("rule name:")` 在**中文** Windows 上永不命中（输出是「规则名称:」），`firewall_rule_count` 恒为 0，防火墙规则数验证静默失效。`需确认`：抓一段真实中文输出定正则。
- **R29** `services/mmpc_regress.py:141` —— `mmpc_dir()` 找不到 MMPC.exe 时返回空串，后续 `os.path.join("", "TeaSide.ini")` 退化成读**当前工作目录**的同名文件，`dir_listing("")` 直接返回 `{}` → 报告里看不出是「没变化」还是「根本没找到」。

### GUI 其它

- **R30** `gui/widgets.py:178` —— `Background._pump` 里 `except Exception: pass`，把所有 `on_done` 的 bug（R5 的 `AttributeError`、控件已销毁的 `TclError`）都变成「界面没反应」，无日志无栈。**这是 R5 在界面上看不见的根因**。至少 `traceback.print_exc()`。
- **R31** `gui/tabs_tools.py:66-72` —— 工作线程里 `contextlib.redirect_stdout` 改的是**进程级** `sys.stdout`，而按钮没防重入：连点两次会把 `sys.stdout` 永久指向一个 StringIO，此后所有 `print` 静默丢失。另外 `pcap.main` 的 `SystemExit` 不被 `except Exception` 捕获，该次任务既不回调成功也不回调失败。
- **R32** `gui/tabs_patch.py:184`（另 `:38` `:382` `:387`）—— `verify.report()` 在主线程同步跑，未命中缓存时逐个目标文件读几十 MB 算 MD5，进页面/换目录**白屏一下**。改 `bg.submit`。
- **R33** `gui/tabs_patch.py:784`、`:907`、`:928`、`:938` —— `open(...).read()` 不关闭，Windows 上随后要写回同一文件时可能撞 `PermissionError: 另一个程序正在使用`。
- **R34** `gui/tabs_net.py:645` —— `tk.StringVar(value=r"C:\\Windows")`：raw 字符串里 `\\` 就是两个字符，默认远端路径带双反斜杠，`remote_parent` 会算出畸形路径，↑ 按钮从默认目录往上不对。改 `r"C:\Windows"`。
- **R35** `gui/tabs_net.py:604`（`_append_out`）—— Agent 命令终端输出**没有裁剪上限**（`LogPanel` 有 5000 行裁剪），`tasklist`/`systeminfo` 连跑几十次后 Tk `Text` 持有几十 MB，滚动明显变慢。这是唯一会随使用时长劣化的控件。
- **R36** `gui/app.py:85` —— 退出时只停了 `teacher`/`student` 和 `mmpc.agent`：`mmpc.session`（三个 listener）、`_watch_stop`、9100 FileReceiver、ARP 投毒循环都没停，与提示语「运行中的服务会被停止」不符；且 `except Exception: pass` 让失败无人知。建议各页签统一 `shutdown()` 约定。
- **R37** `gui/tabs_net.py:837`（另 `:736`）—— 「取消/断开」在主线程调 `session.stop()`，串行关 listener + 两个 `ThreadingHTTPServer`（`shutdown()` 轮询粒度 0.5s），界面冻结 0.5-1.5 秒；同时与投放 worker 里的 `stop()` 有竞态，`self.session` 会被两边交叉置 None。

### Agent / 补丁

- **R38** `services/agent.py:536-555` —— `ping()` 在**锁外** `settimeout(3.0)`：传输线程正持锁做 30s 超时的 `readline()` 时，后续每次 `readline` 都被降到 3s，慢连接下载会中途 `socket.timeout` 失败。需说明：CPython 的读超时在调用入口固定，**不会**打断进行中的那次 read，但会打坏后续每一次。修法：`settimeout` 移进锁内，读失败直接废掉连接。
- **R39** `services/agent.py:655-681` / `:642-653` —— `put_file` 从不校验远端 `PUTOK <got>` 与本地 `size`；`download` 短读时 `break` 后照样 `return done`。两种情况都会**静默截断却提示「上传/下载完成」**，还留半截文件。建议校验并清理。
- **R40** `services/agent_py.py` 与 PowerShell 版行为不一致（同一功能两种结果，用户会当 bug）：`:200-221` LS/PUTB **先发头再做事**，中途失败把 `ERR` 插进流中间 → 行协议永久错位（PS 版顺序是对的）；`:115-129` 截图交换了 R/B 却声明 RGBA，alpha 恒 0 → **PNG 全透明**（PS 版正常）；`:137-140` EXEC 超时后 `communicate()` 无超时可永久阻塞（PS 版干脆没超时），且输出是 GBK 原样回传、客户端按 UTF-8 解 → 中文乱码（PS 版转 UTF-8）；`:244-251` `RM` 用 `ignore_errors=True` 吞掉删除失败仍回 `OK`（PS 版回 ERR）；`:253-262` `REN` 用 `os.replace` 不能跨卷、`CP` 遇已存在目标直接失败（PS 版 `-Force` 可覆盖/合并）。
- **R41** `patch/memory.py:511-512` + `patch/tables.py:167` —— 未校验 `anchor_off + len(orig) <= len(anchor)`，越界时切片静默截断。`dog_callback_stub` 的 anchor 只有 6 字节，而 `anchor_off=6` + `orig` 4 字节 = 10 → **真正被写的 4 字节从未与原文比对**，版本不符时会盲写指针；`enable=False` 的还原态期望值又是 10 字节，前后不一致。
- **R42** `patch/memory.py:696-709` / `:574-579` —— 多点补丁（⑦/⑨ 明确要求成对修改）部分成功时**不回滚**，进程停在「半 patch」状态，比完全没改更难排查；回读不一致时只报失败也不回滚，且 `ReadProcessMemory` 返回值没检查（读失败和值不符混成一条日志）。
- **R43** `patch/engine.py:110`、`:130`、`:255`、`:383` + `patch/crypto.py:242-255` —— 都是 `open(path, "wb").write(...)` 直接截断覆盖目标 exe/core.conf。断电/磁盘满/被杀 → 目标文件变半截，用户看到的是「学生端起不来」而不是「patch 失败」。建议统一 `写 .tmp → fsync → os.replace`。另外 `crypto.conf_write` 用 `gbk + replace` 往返，会把非 GBK 字节静默洗成 `?`；HMAC 比较用 `!=`（改 `compare_digest`）。
- **R44** `patch/engine.py:285` —— `restore_target` 里 `shutil.copy2` 没有 try（另外两个还原入口都有），文件被占用时异常直冒到 GUI/CLI 顶层；返回值 `done > 0` 把「部分失败」当成功。
- **R45** `cli.py:379-381` —— `usb_unlock_full`/`net_enable_full` 的所有路径都是裸 `return`（返回 None），于是 `--usb-unlock`/`--net-unlock` **成功也返回退出码 1**，脚本/CI 把成功当失败。
- **R46** `cli.py:272-411` —— `--apply`/`--restore`/`--mem` 等 15 个操作开关是一长串 if，**互不排斥**：同时给 `--apply x --restore y` 时后者被静默忽略（`--apply` 分支先 return）；`--restore` 之后也没调 `verify.invalidate()`，体检报告可能是旧的。建议改 argparse mutually_exclusive_group + 操作表驱动。
- **R47** `capture/pcap.py:456` —— `dissect_local` 已把 JSON 正文截断到 2000 字符（`:310`），`analyze()` 再对它 `json.loads` → 策略类 JSON（apps 列表）很容易超长，`JSONDecodeError` 直接中断整个分析，前面所有产物作废。解析应在截断前做。

## P3（精简 / 死代码 / 整洁度，可按批处理）

### 死代码（机械扫描 + 人工复核，确认零引用）

- **R48** `core/net.py` 5 个公开符号里 4 个零调用：`udp_request`、`FrameReader`、`tcp_connect`、`format_hostport`（只剩 `parse_hostport`/`parse_targets` 被 GUI 用）。各 service 反而手写了 19 处 `socket.socket()`。**要么把这些通用实现真正用起来（能顺手消掉 R24/R38 那类各写一套的问题），要么删掉**，别留着误导。
- **R49** 其余零引用：`core/protocol.py` 的 `student_info_payload`/`heartbeat_frame`/`broadcast_payload`/`file_offer_payload`/`file_data_header_record`/`file_data_record`/`file_end_record`/`file_response_payload`（8 个协议构造器，属「协议库预留」还是「删除」需决定）；`catalog/mmpc9030.payload_length`；`services/mmpc9030.deploy_agent_udp`/`build_single_payload`；`services/lisshelper.proc_names`/`send_request`；`services/discovery.mac_for`；`services/agent_py.build_py_launcher`；`patch/pe.sec2off`；`patch/memory._read_image_base`；`capture/pcap.tshark_json`/`hexrows_to_bytes`；`patch/winapi.ULONG_PTR`/`kernel32`；`services/zero_file.CMD_REMOTE`；`verify.STATS`；`gui/app.py:26` 的 `self.style`；`gui/scan_dialog.py:79` 的 `self._demo`；`gui/tabs_tools.py:28` 的死变量 `cmd`；`gui/tabs_net.py:416` 的 `_xfer_busy`（只写不读）；`gui/tabs_patch.py:682`/`:197` 两处恒真的 `hasattr` 守卫。
- **R50** 未使用导入：`mmpc9030.py:5,8,12,16,17`（base64/os/http.server + `CHUNK`/`UP_CHUNK`）、`patch/memory.py`、`patch/shellcode.py`、`patch/runtime_unlock.py`、`patch/verify.py`、`core/protocol.py`（`binascii`）。`runtime_unlock` 还有函数内 `import time` 遮蔽模块级。

### 重复实现（一次重构，长期收益）

- **R51** `services/mmpc9030.py` 与 `services/lisshelper.py` 的 `send_one`/`send_many` 是逐行复制粘贴，真实差异只有三处：上限 1023/1024、回包上限 8/4、以及 **8045 在 `want_reply=False` 时仍空等 0.35s**（9030 立刻返回）。后者让 8045 连发 6 条白等 2.1 秒、批量每台都白等。建议抽 `services/udp_bus.py` 参数化这三处。
- **R52** `cli.py:83-171` 与 `:179-216` 的发送循环（遍历 targets → send_one → 统计 → 汇总 → `return 0 if sent else 1`）逐行重复，已经分叉（一个看 `args.reply`、一个看 `cmd["replies"]`）；argparse 的 `--host/--targets/--port/--timeout/--json` 也重复声明两遍。
- **R53** `patch/engine.py` 的锚点定位写了 4 遍（`:19`/`:31`/`:167`/`:362`）且**语义不一致**：`mmpc_file_patch` 假定 orig 在锚点开头、忽略 `anchor_off`；`_point_offset` 把「new 变长」静默截断。抽 `_locate(data, anchor, anchor_off, orig, new)` 统一。
- **R54** `gui/tabs_net.py` 的 `Mmpc9030Tab` 与 `Liss8045Tab` 是三栏布局的复制粘贴，约 180 行可合并（`_targets`/`_batch_targets`/`_batch_workers`/`_update_batch_hint`/`_after_batch`/`_select`/`_refresh_preview`/`scan_lan` 8 组方法 + 三栏构建）。差异只有端口、catalog 模块、payload 三件套、文案、8045 多一个探针按钮。已经轻度漂移（9030 单发日志带 host、8045 不带）。建议抽 `UdpBatchTab` 基类。
- **R55** `patch/agent.py` 的 `ScriptServer` 与 `ExfilServer` 除 handler 绑定外完全一致（port/start/stop 逐行相同），`_bind_handler` 动态造子类属于不必要的元编程——`BaseHTTPRequestHandler` 直接读 `self.server` 即可。
- **R56** 协议常量/名称表两处维护且已矛盾：`capture/pcap.py:120` 的 `CMD_NAMES` 与 `core/protocol.py:25` 冲突（`0x10` 一边 `challenge` 一边 `text-message`），`FILE_TYPES` 逐字重复；`services/teacher.py:373` 又实现了一份 `channel_checksum`。建议统一到 `core/protocol.py` 作基表。`需确认`：0x10 到底是哪个（抓包看 20/30B 随机二进制更像 challenge）。

### 其它整洁度

- **R57** `cli.py:30,35,49,493` —— 四处 `__import__("...", fromlist=["x"])` 绕开正常导入（含 `__import__("time").sleep`），可读性极差且掩盖依赖。改常规 `from ... import`。
- **R58** `cli.py:11-12` —— `_log(text, tag="info")` 的 `tag` 形参**从未使用**，而调用方在传 `"err"` 期望走 stderr。要么实现分色/分流的 stderr，要么删掉形参。
- **R59** `cli.py:385,396,407`、`services/teacher.py:141,301`、`services/student.py:182`、`gui/tabs_patch.py:784,907,928,938`、`services/arp.py:38` —— 共 10 处 `open(...).read()`/`open(...).write()` 不用 `with`。建议统一抽 `_read_bytes(path)` / `with open`。
- **R60** `cli.py:288,317,364,370` —— 同一份 `next((s for s in tables.SOLUTIONS if s["key"]==key), None)` 线性查找重复 4 次；`tables.py` 的 spec 明明有 `key`/`num` 字段却没导字典。加 `SOLUTION_BY_KEY`/`MEM_BY_KEY`/`MEM_BY_NUM`。
- **R61** `cli.py:274-276` —— `--list` 实际吐整份 report JSON（含所有 `.bak` 绝对路径，几十 KB），名字暗示「列表」。建议只打 key/state/target 三列；`--mem` 现在必须传 `⑥` 这类带圈字符，建议同时接受 `key`。
- **R62** `patch/tables.py:44-67,150-195` —— 导入期用 7 轮 `for _spec in MEM_PATCHES` 就地改写数据，正确性依赖**执行顺序**（`_MEM_ANCHOR_FIX` 必须在 `dog_callback_stub` 的 relocs 之前），新增补丁极易漏改；`:49` 的 `[t for t in EXTRA_TARGETS if t["key"]=="noshutdown"][0]` 键改名即 IndexError。改 dict 按 key 一次性赋值。
- **R63** `patch/verify.py:78-85` / `:200-213` —— 缓存命中时返回**同一个可变对象**（调用方改写即污染缓存），签名用 `int(st_mtime)`（同秒内改动会命中过期）；`backup_files` 的 `name.endswith(".bak") or name.endswith(".orig.bak")` 后半段永假，`base = name[:-4]` 把 `X.orig.bak` 的原文件推成 `X.orig`（应为 `X`），于是 `original_exists` 恒 False —— 影响 `duo_open`/`noshutdown` 的备份显示与 `--rollback-all`。
- **R64** `core/protocol.py:130` —— `pretty_json` 用全局 `replace('\": ', '\" : ')` 迁就 jsoncpp 风格，字符串**值**里出现 `\": ` 也会被改（`remote_command_payload` 的 Path/Para 就可能中招）。建议按行只替换键。
- **R65** `catalog/mmpc9030.py:9` 与 `catalog/lisshelper8045.py:25` —— 同类目录用了两套 `fields` schema（四元组 vs dict），GUI 在 `tabs_net.py:143` 手写转换并**丢掉 required**，必填校验只存在于后端。统一成 dict 后 GUI 可提前标红。
- **R66** `core/protocol.py` `channel_checksum` 用 `int(time.time()*1000+index) % 4 * 2` 这种依赖优先级的写法（`%` 和 `*` 同级左结合），可读性差且本质是伪校验；若协议只要求「6 位奇偶交替」建议注释写清或改具名函数。
- **R67** `gui/app.py:140-155` —— `--selftest` 用写死条数断言目录（`len(mmpc9030.COMMANDS) == 19` 等），任何正常增删目录都会让自检失败并阻断打包；真正该测的「key 唯一、必填字段齐全、`get()` 能取回」反倒没测。
- **R68** `gui/theme.py:20` + `gui/widgets.py:17` —— 把 `TkDefaultFont`（字体**名**，不是族名）当族名传 `font=(base, 9)`，非 Windows 下静默回退，这段配置等于没生效（Windows vista 分支不受影响）。
- **R69** `gui/tabs_patch.py:403` —— 批量循环里每项 `time.sleep(0.01)`，20 项白花 0.2 秒且毫无作用；`:793` 的密码对话框缺 `parent=`，可能弹到主窗口后面。
- **R70** `gui/tabs_net.py:264-268`（`ContextMenu._clear_handler`）—— 靠 `for _ in range(4)` 向上猜方法名找「清空」，Agent 黑色终端在第 6 层，超出深度 → 那个控件右键菜单里**没有「清空」**，与日志面板不一致。改成显式注入 `widget._ctx_clear = self._clear_out`（`_clear_handler` 已优先检查该属性）。

## 建议的执行顺序

1. **第一批（半天，风险低、收益最高）**：R1 R2 R3 R4 R5 R7 R9 + R48 的死代码清理。前 8 项都是「功能根本不可用 / 会崩 / 会污染数据」，且改动局部、不碰协议。
2. **第二批（1 天，稳定性）**：R6 R10 R11 R12 R13 R19 R24 R30 R38 R39 R41 R42 R43 R45。核心是连接与文件生命周期、写盘原子性、异常不外露。
3. **第三批（1-2 天，体验与可维护）**：R15 R16 R17 R22 R23 R31 R32 R35 R36 R37 + R51 R52 R54 三处重复实现收敛。
4. **随时可做（纯整洁，不影响行为）**：其余 P3。

## 需要决策的三个问题

1. **`core/protocol.py` 那 8 个零调用协议构造器**（R49）：是当作「协议库预留」保留，还是删掉？它们对应真实抓包验证过的帧格式，删了以后要重新推导。
2. **`services/agent.py` 的 exfil 回传端口**（R55 相关）：`AGENT_PS`/`AGENT_PY` 全文没有任何代码往这个端口 POST，`AgentSession` 也从没传 `on_record`，但 GUI/CLI 都在展示「回传端口」。是留着等以后用，还是连同端口分配一起删掉？这个改动会跨 GUI/CLI，需先确认取舍。
3. **假截图 patch（R1-R3）**：修好导入后 shellcode 才第一次真正跑起来，而 R2/R3 是栈与缓冲区错误——修完建议在**虚拟机**里先验证一次再上真机（现有「回读验证」只比字节，发现不了这类问题）。

---

附：本次审查确认「不是问题」的几处，避免后续重复排查 ——

- `tests/smoke.py` 的 echo server `OSError` 噪声：测试自身收尾，与产品无关。
- Python 3.8 兼容性：全仓库无 `match`/`|` 合并/`removeprefix`/运行时内置泛型注解，扫描出的 `set[` 命中均为 `preset[` 的误报。
- 无可变默认参数。
- ttk Entry 拖动卡顿、右键菜单顺序、9030/8045 三栏布局：前几轮已修，代码中未见回退。

---

# 修复结果（v1.3.0，2026-11-21）

## 已完成

| 档 | 编号 | 处理 |
|---|---|---|
| P1 | R1–R9 | 全部已修。R1 补齐 8 个跨模块名并定义 `_NOP3/_PROLOGUE3`；R2/R3 按 x86 字节级核对修正；R4 去掉越界的 `parts[5]` 并让异常回传；R5 `probe()` 返回 summary dict；R6 教师端 `_reader` 收尾即 `_drop_client`、`_handle` 改 `reader.join()`；R7 主线程取值后再交给 worker；R8 按字段 type 转换；R9 HELLO 改 base64（`HELLO64`）+ 行编码 utf-8。 |
| P2 | R10–R47 | 全部已修（详见各条）。其中 R41 的 `dog_callback_stub` 锚点从 6 字节补到 10 字节；R42 增加失败逆序回滚；R43 统一原子写（`.tmp`→fsync→`os.replace`）；R51 新建 `services/udp_bus.py`，8045 不再空等 0.35 s；R55 删除 Agent 的幽灵「回传」端口；R63 `.orig.bak` 按 9 字符剥离（原清单写 8 是笔误）。 |
| P3 | R48–R70 | 全部已修。R48 删 `core/net.py` 4 个零调用符号；R49 的 8 个协议构造器**保留**并移入「协议库」小节 + 新增字节快照测试；R50 删死代码与未使用导入（`verify.STATS` 因被测试读取而保留）；R51/R52/R53/R54/R55/R56 六处重复实现收敛；R65 catalog 字段统一为 dict schema。 |

## 审查结论修正（清单原文有误的两处）

- **R3 的 `add esp, 0x18` 建议是错的**：`CreateFileA` 有 7 个参数，上方只有 6 个 push 时缺的是
  `lpSecurityAttributes`。按原建议改成 `0x18` 会让参数整体错位、BMP 永远打不开。实际修法是补一个
  `push 0` 并保留 `add esp, 0x1C`。
- **R63 的「去 8 字符」是笔误**：`.orig.bak` 是 9 个字符。已按 `len(".orig.bak")` 处理。

## 新发现（R71，不在原清单）

**[R71] 假截图 shellcode 的栈帧布局本身是坏的，R1–R3 修完功能仍不可用**

- `patch/shellcode.py` 的 prologue 是 `sub esp,0x48`，54 字节 BMP 头写在 `[ebp-0x40..ebp-0x0B]`，
  把 `hFile(-0x18)`、`pReadFile(-0x14)`、`bytesRead(-0x1C)` 全部覆盖；
  `ReadFile` 还会把"已读字节数"写进它刚填好的头缓冲区中部。
- 高度 `[ebp-0x0C]` 与调用方输出缓冲 `[ebp-8]` **从未赋值**，读到的是栈垃圾。
- 每个 Win32 调用后的 `add esp,X` 与 stdcall 自带清栈叠加，esp 逐次上漂，几次调用后压到局部区。
- 处理：**默认禁用**（`FAKE_SCREEN_VERIFIED = False` + `_fake_screen_gate`），GUI/CLI 点击后只在日志
  说明原因、不动目标文件；`--allow-unverified` 仅供虚拟机实验。重写方向（头缓冲移出局部区、
  参数改用 `[ebp+8]/[ebp+0xC]/[ebp+0x10]`、去掉多余 `add esp`）已写进代码注释与 README §12。

## 验证

- `tests/smoke.py`：29 → **34 项 ALL PASS**，新增「协议库字节快照 / 帧解析重同步 / 假截图 payload
  字节与门禁 / 扫描缓存清除语义 / 8045 无回包即时返回」；9003 回环补「断开即释放连接与线程」。
- `tests/gui_smoke.py`：通过，新增「七个页签都有 shutdown()」「Agent 终端右键含清空」「trim_text 有效」。
- `app.selftest()`：结构性断言通过（不再依赖目录条数）。
- 假截图门禁、帧重同步、shellcode 字节、缓存语义、8045 计时均在本机实测复核后才写成断言。
---

# 第三轮：结构优化中新发现的 7 处行为问题（R72–R78）

第一轮（R1–R70）只看代码质量，第二轮做结构重组（S1–S20）时又暴露出 7 处**跨模块不一致**。
它们都不是语法错误，靠读单文件看不出来，全部已修，并各配一条 smoke 用例防回退。

| 编号 | 问题 | 修法 | 防回退用例 |
|---|---|---|---|
| R72 | 单包上限散落 4 处裸字面量：features/mmpc9030.py=1023、features/lisshelper.py=1024、regress/runner.py=1023、GUI 预览用 getattr(api, "MAX_PAYLOAD", 0)；且两个值本来就不同，易被“统一”成错的数 | 新增 core/limits.py（MMPC9030_MAX_PAYLOAD=1023 / LISSHELPER8045_MAX_PAYLOAD=1024，注释写明两值各自的协议依据），四处改为 import 别名；GUI 取不到上限时只显示字节数，不再显示 “N / 0 字节” | 报文上限单一来源 |
| R73 | lisshelper.build_payload 与 domain.payloads.build_object 两套规则：前者宽松（不查必填、None→False/空串、str 不 strip 且 str() 强转），后者严格（必填报错、未填省略、str strip） | build_object 增加 textify_str 参数；新增 build_object_lenient()（宽松 + str 统一转文本）供 8045 使用。差分测试 2485 例，与旧实现**零差异**（唯一刻意统一的规则见下）；序列化/长度校验一并收敛到 domain.payloads | 8045 构造器与旧实现等价（含 182 例网格 + 空白 choice 必须报错） |
| R74 | regress/observers.py 自带一份 Toolhelp32 结构体 + kernel32/psapi 绑定，与 platform/win/process.py 完全重复，两边一旦漂移就是“回归看到 A、补丁改到 B” | 平台层新增公开原语 list_processes() / process_image_paths()；observers 的 procs()/image_paths() 变成一行委托，删掉自带绑定与 _PE32 | 进程枚举单一来源（源码级检查 + 形状断言） |
| R75 | features/patch/winapi.py 与 platform/win/__init__.py 是两份等价的 ctypes 类型兼容层 | winapi.py 改为 5 行 re-export（IS_WINDOWS/wintypes），保留旧导入路径 | Win32 兼容层委托平台层（断言 is 同一对象） |
| R76 | 扫描证据键写死 “9003”：--teacher-port 一换，build_detail/derive_evidence/表格“依据”列全部失效（结果里明明有 ports[9001]，却判断 ports["9003"]） | 证据键改为与端口解耦的 “teacher”，端口号从 rec["ports"] 取；reporting/tables.py 用动态标签；旧缓存里的 “9003” 键继续兼容显示 | 扫描证据跟随教师端端口（19051 端口实测 + 旧键兼容） |
| R77 | CLI scan 的 --cidr / --targets 只在 help 里写“互斥”，实际同时给出时静默按 cidr 生效 | 改成 argparse add_mutually_exclusive_group()；都不给仍=自动识别网段 | CLI 互斥与退出码 |
| R78 | pcap.main() 恒返回 None：输入文件不存在时一路跑到 analyze() 才炸或空跑到底，脚本拿到 0 以为成功；if __name__ 直跑也不回传退出码 | main() 返回退出码（0 成功 / 2 输入不合法），先校验文件存在与 small 参数个数；facade __main__ 用 sys.exit()；GUI 把非零退出码转成失败日志 | CLI 互斥与退出码 |

## R73 唯一被“统一掉”的行为差异（刻意，已知）

旧 8045 实现把**纯空白字符串**原样发出去（例如 filepath 传两个空格），新实现按 is_blank 规则
视作未填、发空串。理由：空白路径/MAC 不可能是合法值，按未填处理与 9030 的既有语义一致。
除这一类（真实目录 469 个组合）外，2485 例与旧实现逐字节相同。

**同时保住的旧语义**（差分测试反证过，不要改回去）：

- 空白 choice 字段仍然报错（“字段 X 必须是 ... 之一，得到 ‘’”）——宽松模式不补空枚举值，
  否则会静默发出一条服务端必然拒绝的报文；
- int 且**没有默认值**时仍未填就报错，不猜 0。

## 验证

- tests/smoke.py：34 → **41 项 ALL PASS**（新增 R72–R78 六条用例，其中两条是差分/源码级断言）。
- tools/arch_check.py --strict：100 模块、0 违规、0 循环依赖。
- tests/gui_smoke.py：通过。
- 逐项实测：自定义教师端端口 19051 的扫描输出、8045 构造器 2485 例差分、pcap 缺文件退出码 2、
  --cidr/--targets 同时给出时 argparse 退出码 2。
---

# 第四轮：移除离线 pcap 解析、新增实时抓包（R79–R81）

## R79 离线 pcap 解析整块移除

原「抓包解析」只能事后分析已经抓好的 pcap/pcapng，现场没有任何产出，实际用不上。
v1.5.0 删除整条链路：`features/capture/{pcap,pcap_io,dissect9003,dissect_tlv,report}.py`
（797 行，全部依赖 tshark）、`app/cli/pcap.py`、GUI「解析本地 pcap」面板、CLI `pcap` 子命令。

副作用（都是好事）：

- 工具箱**不再依赖 tshark / capinfos / Wireshark**，机房机器装着就能跑；
- 第 3 轮的 R78（`pcap.main` 恒返回 None）随模块一起消失，其修法不再需要；
- smoke 里针对 pcap 的 3 条断言改为「`pcap` 子命令必须已移除」。

## R80 新增实时抓包（纯标准库）

融合 `oseasy_pure_capture.py` / `netctrl_capture.py` / `oseasy_capture.py` 三份历史脚本：

| 新模块 | 职责 |
|---|---|
| `core/ports.py` | Os-Easy 端口表（26 个：11 UDP / 15 TCP）+ `normalize_ports()`，唯一来源 |
| `features/capture/live.py` | `LiveCapture` 引擎：raw（Windows `SIO_RCVALL`，需管理员）/ listen（免管理员，UDP 绑定）/ auto；标准 pcap 写盘（linktype 101）；IP+UDP+TCP 解析；9003 TCP 流重组 |
| `features/capture/decoders.py` | 载荷识别：7777 频道广播、7771 通告、8040 管控（16B 头 + JSON + cmdType 提示）、7778 屏幕帧（分片/分辨率/帧号/NAL）、8002/8003 HTTP、8555/9100 TLV、9003 帧级命令名 |
| `app/cli/capture.py` | CLI `capture` 子命令（`--mode/--ports/--all/-o/-t/--quiet/--list-ports`） |
| `app/gui/tabs_tools.py` | GUI「抓包」页：模式/端口/输出 → 开始/停止 → 实时表（时间/协议/源/目的/长度/识别）+ 统计 + 日志 |

线程模型照旧：抓包在 daemon 线程里跑，回调只入队，界面每 200ms 批量刷新（一次 200 行上限），
回调绝不直接碰 Tk 控件；退出时 `shutdown()` 停线程、取 after 定时器。

## R81 历史脚本里的「自动上传」不采纳

`oseasy_pure_capture.py` / `netctrl_capture.py` 里有一份**默认开启**的实时上传：每抓到一个包就
POST 到硬编码公网地址 `http://45.207.220.121:8091/upload`，断网时先落盘 spool 再补传。
这会把机房流量（含学生端/教师端通信内容）持续发到外部服务器，属于数据外发，
**不进工具箱**：抓到的数据只写本机 pcap/日志，是否外发由使用者自己决定。

## 验证

- tests/smoke.py：41 → **46 项 ALL PASS**；新增「Os-Easy 端口表 / 抓包载荷识别 /
  IP 解析与 pcap 写盘 / 抓包引擎 listen 模式 / 抓包模式门禁」。
  其中 pcap 写盘用例逐字段校验全局头（magic/版本/linktype=101）与每包记录头，
  listen 用例真实收发 2 个 UDP 包并校验统计与文本日志。
- tests/gui_smoke.py：新增「抓包页真实开抓 → 发包 → 表格出现行 → 停止」全流程。
- tools/arch_check.py --strict：98 模块、0 违规（CaptureTab 拆分后无越层）。
- 逐项实测：listen 模式真收包、pcap 文件头/记录头、`capture --list-ports`、
  非 Windows 上 raw 模式明确报错、`auto` 退化为 listen 并在 notes 说明。
---

# 第五轮：接收端恢复 + 上传通道（R82–R84）

## R82 服务器侧：接收端重新起来并加自启

`/opt/receivelog/receiver.py`（179 行，stdlib `ThreadingHTTPServer`）是历史脚本配套的抓包接收端，
上周服务器重启后进程停止、且**从来没有自启配置**（当年是手工起的）。处理：

- 新增 systemd unit `/etc/systemd/system/oseasy-receivelog.service`（`Restart=always`，
  日志继续 append 到原来的 `/opt/receivelog/run.log`），`enable --now` 后 `active`+`enabled`；
- 验证：`GET /status` 正常、`POST /upload?name=` 落盘到 `/opt/receivelog/data/`、`GET /` 列表正常；
- ufw 里 `8091/tcp` 本来就是放行的，无需改防火墙。

## R83 工具箱侧：上传通道（默认开、可关、攒批）

新增 `features/capture/uploader.py`：

| 项 | 取值 |
|---|---|
| 默认地址 | `http://45.207.220.121:8091/upload`（`DEFAULT_UPLOAD_URL`，唯一来源） |
| 攒批 | 每 5s 或满 200 条；单批 ≤900 KiB（接收端单次上限 1 MiB） |
| 失败处理 | 整批放回队头重试，队列上限 5000 条，超出丢最旧并计数；提示只在首次与每 10 次 |
| 会话名 | `<本机IP>_<时间>_<随机4位>`，同轮抓包全批次写同一个日志文件 |
| 单条内容 | 时间/t=相对秒、协议、五元组、长度、解析行；载荷 hex（上限 2 KiB，超出标注截断） |
| 开关 | GUI 勾选框（默认开）+ 地址/会话名/间隔可填；CLI `--no-upload` / `--upload-url` / `--upload-name` / `--upload-interval` |

与历史脚本的区别：历史脚本**一包一 POST**（请求量巨大、接收端日志极碎），这里是攒批；
失败不再无脑重试到底，而是有界重试 + 丢最旧计数。

## R84 历史日志统计（保留原件）

`/opt/receivelog/summarize_logs.py`（只读）扫 12 份历史日志，输出 `summary.md`：

- 38,738 条记录 / 12.5 MB 载荷；三代格式并存：A(带墙上时间)=7,205、B(仅相对秒)=15,862、
  C(早期 listen 的 `[收] bind=...`)=15,671。
- 端口榜首：UDP/7777 15,873、UDP/7771 5,716、TCP/443 4,296、TCP/8091 2,475（抓包机自己上传的流量）、
  UDP/7778 1,937、TCP/10118 193、TCP/8555 127、TCP/9003 101。
- **发现此前的脚本一个真 bug**：最老那代把 7777 的 JSON 当 8040 的 16B 头解，
  17,812 条解析行里有 **15,670 条是垃圾**（`cmdType=538970747 f1=1751327264 ...`）。
  新 `decoders.py` 按端口分派并在 8040 分支校验长度，不再犯这个错。

## 验证

- tests/smoke.py：46 → **47 项 ALL PASS**，新增「抓包批量上传」（本地 HTTP 服务收 POST：
  会话名进 query、hex 正确、首次 500 后整批重试成功、非法地址早失败、未给地址时引擎不建上传器）。
- tests/gui_smoke.py：抓包用例里断言「上传默认开且指向 8091」，然后关掉再抓（避免测试写线上数据）。
- 端到端实测：`capture --mode listen --upload-name toolkit_e2e_test` → 抓 2 包 → 攒成 1 批 →
  真实接收端落盘 `/opt/receivelog/data/toolkit_e2e_test.log`（含 HEX 与解析行），测试文件已清理。
- tools/arch_check.py --strict：99 模块、0 违规。
---

# 第六轮：抓包补上 IP 过滤（R85）

## R85 抓包只能按端口过滤，无法「只看某台/某个班」

原本 `LiveCapture` 只有 `ports` 一维过滤：想盯一台学生机就得把整网段的包都抓下来再人工筛。
新增第二维 **IP 过滤**，端口与 IP 可叠加（AND 关系）：

| 位置 | 内容 |
|---|---|
| `core/net.py` | 新增 `IpFilter` / `ipv4_to_int` / `int_to_ipv4`：语法 `10.13.0.66`、`10.13.0.0/24`、`10.13.0.5-20`、`10.13.0.5-10.13.0.20`、`!排除`，非法规则抛 `ValueError` |
| 引擎 | `LiveCapture(hosts=...)`；raw/listen 两个循环都在解析出五元组后先过 IP 过滤（命中统计 +1），过滤同时作用于 pcap/日志落盘与上传 |
| CLI | `capture --hosts ...`；非法规则返回码 2 并提示原文 |
| GUI | 「IP 过滤」输入框 + 语法提示；状态栏显示「过滤掉 N 包」 |

**语义要点（第一版写错过，已修正）**：允许规则用「任一端命中」，但**排除规则必须任一端命中即丢**。
最初 `matches()` 写成 `match(src) or match(dst)`，于是 `!127.0.0.1` 遇到「127.0.0.1 → 本机」的包时
因为目的端没被排除而放行——实测抓到了本该被排除的包才发现。现在先判 deny（任一端）再判 allow。

顺带修掉一个 GUI 缺陷：`_flush()` 在「这一拍没有新行」时提前 return，导致**全部包都被过滤时
状态栏永远不更新**（用户会以为抓包没生效）。现在把状态刷新拆成 `_update_status()`，每 200ms 无条件执行；
停止时也用最终统计刷新一次，`_clear()` 会归零行计数。

## 验证

- tests/smoke.py：47 → **48 项 ALL PASS**，新增「抓包 IP 过滤」：13 组单端规则、4 组双端语义、
  4 种非法规则必须报错、引擎实测（排除 127.0.0.1 后只抓到 127.0.0.2 且 `filtered>=1`）、
  CLI `--hosts` 解析。
- tests/gui_smoke.py：抓包用例改为两段——允许时表格出行；再设 `!127.0.0.1` 后同一包不出行、
  状态栏出现「过滤掉 N 包」、日志出现 `IP=!127.0.0.1`。
- tools/arch_check.py --strict：99 模块、0 违规。
---

# 第七轮：组播加入 + 「其他」页（R86–R87）

## R86 listen 模式没加入组播组，Linux 上收不到 229.x

`listen` 只对端口 `bind`，从未调用 `IP_ADD_MEMBERSHIP`：Windows 上绑定 `0.0.0.0` 通常仍能收到组播，
**Linux 必须显式加入组**，所以屏幕广播（7778）/频道通告（7771）在 Linux 上会静默缺失。

修法：

| 项 | 内容 |
|---|---|
| 默认组 | 从本机网段推导 `229.9.<网段>.200` / `229.1.<网段>.200` / `229.229.<网段>.200`（依据是历史抓包里 7771 组地址镜像发送方网段的规律；多加入几个组无副作用） |
| 手动指定 | `--join-groups`（CLI）/「组播组」输入框（GUI），逗号分隔 |
| 关闭 | `--no-multicast` |
| 网卡 | 依次尝试「显式 `--join-iface` → 本机主用 IP → 任意 → 回环」，因为组播是按网卡加入的，加错网卡不会报错但永远收不到 |
| 可见性 | 加入成功/失败都写日志与 stats（`joined_groups`），失败不会静默少抓 |

实测：在回环网卡上加入 `239.255.42.103` 并发送组播，抓包引擎确实收到该包（已写成自检）。

## R87 新增「其他」页：改本机 IP

痛点：机房要求手动 IP（1 号机 192.168.1.1、2 号机 .2 …），但 Windows 改手动要一次填
IP / 子网掩码 / 默认网关 / DNS，不知道填什么就卡住。

| 层 | 文件 | 职责 |
|---|---|---|
| core | `core/net.py` | 掩码↔前缀换算、网络/广播地址、可用主机数、同网段判断、私网/组播判定 |
| domain | `domain/netplan.py` | 座位号→IP、网关/DNS 推荐、校验与可读警告（纯逻辑，无 IO） |
| platform | `platform/win/netcfg.py` | 列网卡、读当前配置、构造 netsh 命令、执行；解析中英文 netsh 输出 |
| app | `app/gui/tabs/other.py`、`app/cli/netcfg.py` | GUI 页与 `netcfg` 子命令 |

设计要点：

- **推荐不瞎猜**：网关从 `.254/.1/.253/.250` 里挑第一个不与本机 IP 冲突的，并明确标注「推荐值」；
  掩码按 `/24` 给并解释「同网段 254 台可用」；DNS 默认同网关；
- **冲突即报错**：`.0`/`.255`、网关等于本机 IP、网关不在同网段、DNS 非法都会给出可读提示（前两类直接拒绝应用）；
- **先预览后应用**：`--dry-run` / 「预览命令」把要跑的 netsh 完整打印；应用前二次确认；应用后自动重读当前配置复核；
- **只用 netsh**：不依赖 PowerShell 模块（旧系统/受限策略下常不可用），中文系统输出按 mbcs/cp936 解码；
- 非 Windows 下 import 正常，调用抛 `NetcfgError`（`--dry-run` 仍可用来算配置看命令）。

顺带修掉抓包页一个布局 bug：底部说明标签与状态行都用了 `row=9`，会叠在一起（本次重排为 row=13）。

## 验证

- tests/smoke.py：48 → **50 项 ALL PASS**，新增「抓包组播加入」（组地址展开/非法拒绝/回环真实收包/关闭开关）
  与「本机 IP 配置(（掩码换算、座位号、推荐与校验、netsh 命令构造、中英文输出解析、CLI 干跑路径））。
- tests/gui_smoke.py：新增「其他」页——页签存在、座位号 23 → IP/掩码/网关/DNS 自动填、命令预览、非法座位号报错；
  并断言抓包页有「组播组」设置项。
- tools/arch_check.py --strict：103 模块、0 违规（新增 netplan/netcfg/other 全部合规）。

## R88 「高级」页：崩溃教师端按 exe 行为实现

### 背景

工具箱缺一个"页面"来放高风险/实验性功能。第一批只放崩溃教师端。原实现是两份近似脚本
（`crash_old_gui.py` 单包 `oshack`、`crash_new_gui.py` 双包），对照
`samples/oseasycrasher.exe` 反汇编后发现**实现有明显偏差**，沿用会把错的也抄进来。

### 反汇编得到的事实（不是推测）

- 路径模板 `0x140003568`：`/%s/%s/%s//24/0/0/%s/%s/`
- 第 1、2 段是**同一个** 5 字符串（`R9` 与 `[RSP+0x20]` 指向同一地址）
- 第 3 段是编译时间戳 `0x140003550` = `2024-12-31 13:32:21`
- 第 4 段 MAC（`[RSP+0x30]=R13`）、第 5 段 IP（`[RSP+0x38]=R12`）
- 第二包 `0x140003380`：188 字符 ASCII 十六进制（与此前的脚本常量逐字节相同）
- 端口 `MOV ECX,0x232b` → 9003
- 两次 `send` 都用 `strlen` 作长度（`MOV R8,RBX`），**没有解码步骤**
- 判定：`SETLE` 两个 `recv` 结果后 `TEST`/`JZ`，都 ≤0 才再 `connect` 一次

### 结论

此前的脚本三处偏离：第 3 段变成随机字符、IP/MAC 顺序颠倒、把十六进制文本解码成二进制再发。
本页按反汇编实现，三处差异记录在本节；README 只描述功能行为，不再展开这类对照。

## R89 护栏：参考程序的七个问题逐条补掉

参考程序能跑但不好用，以下都改掉（而不是"保持原样"）：

| 参考程序问题 | 后果 | 本页做法 |
|---|---|---|
| 没调 `srand` | 每次运行序列固定，可指纹识别 | 每轮 `SystemRandom` |
| `recv` 无超时 | 服务端不回就永久卡死 | 接收超时可配（默认 2s） |
| `connect` 无超时 | 跟随系统（Windows 约 21s） | 连接超时可配（默认 3s） |
| `inet_addr` 不校验 | 非法 IP 静默变 255.255.255.255 | 启动前校验 IP/端口 |
| 端口硬编码 | 改端口要重编译 | 默认 9003，可改 |
| 只能无限打 | 只能 Ctrl-C | 轮次/时长上限 + 立即停止 |
| 判定不可见 | 不知道为什么判不出 | 每轮 r1/r2/路径/耗时 + 停滞诊断 |

## R90 教师机 IP 发现提升为全局能力

旧实现埋在崩溃脚本里（`listen_teacher_ip` + `read_local_channel`），换功能就得复制一遍。
现拆成 `platform/teacher_finder.py`（协议）+ `app/gui/teacher_picker.py`（可复用控件）+
`oseasy CLI find-teacher`（命令行），崩溃页只是第一个使用者。

同时补掉旧实现的三处体验缺口：

1. **频道不匹配时说不出原因**：现在把听到的每条广播记进 `seen`，超时时 reason 为
   `channel_mismatch` 并列出实际频道，"没收到"和"频道不对"不再混为一谈。
2. **8 秒不可中断**：`stop_evt` 支持提前结束，关页签立刻收工。
3. **绑定失败只说"可能被占用"**：现在把 OSError 原文带回来。

## 验证

- `python3 tests/smoke.py`：53 项 ALL PASS，新增
  「高级-崩溃载荷构造」「高级-崩溃引擎(双包+探测)」「教师机 IP 发现(7777)」。
  引擎用例在本地起假 9003 服务端，跑通两条真实路径：
  **仍存活**（收下两包不回、重连成功 → verdict=alive）与
  **已崩溃**（关连接+关监听 → 重连失败 → verdict=crashed），并校验上线的确是
  十六进制文本、第二包 188 字符原样。
- `xvfb-run -a python3 tests/gui_smoke.py`：GUI 交互通过，新增「高级」页断言
  （端口默认 9003 且可改、非法 IP/越界端口被拦、预览不创建引擎不发包、频道控件状态联动、
  教师机 IP 控件取值对称）。
- `python3 tools/arch_check.py --strict`：110 模块、0 违规。
- `python3 -m oseasy_toolkit selftest`：通过。
