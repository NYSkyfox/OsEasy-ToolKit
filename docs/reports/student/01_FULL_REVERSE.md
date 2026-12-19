# Student.exe 完整静态逆向报告（REA / Ghidra 12.1.3）

> 目标：`Student.exe` —— Os-Easy 多播教学系统**学生端主程序**
> 方法：全流程使用 **REA 6.7.0 MCP**（Ghidra 12.1.3 provider）驱动；未使用任何自研反汇编启发式替代 REA 结论
> 覆盖：**Student.exe 12,090 / 12,090** + **StudentLogic.dll 20,562 / 20,562** = **32,652 / 32,652** 个本地函数全部取得 REA 反编译结果（0 失败）
> 字符串：**Student.exe 6,757** + **StudentLogic.dll 3,456** = **10,213 / 10,213** 全部取得 REA 权威 xref
> 日期：2026-10-25

---

## 目录

| 章 | 内容 |
|---|---|
| §1 | 样本标识与校验 |
| §2 | 构建信息与编译环境 |
| §3 | 依赖组件 |
| §4 | 内存布局与节表 |
| §5 | 入口点与启动链 |
| §6 | 主窗口与 UI 框架（DuiLib） |
| §7 | 配置系统 |
| §8 | **本地 RPC：向 MMPC 服务发命令（127.0.0.1:9030）** |
| §9 | 外部 HTTP 通信 |
| §10 | 外部进程：终止清单与启动通道 |
| §11 | 桌面/窗口/输入控制 |
| §12 | 考试子系统 |
| §13 | **StudentLogic.dll —— 学生端核心业务 DLL（完整逆向，20,562 函数）** |
| §14 | 加密与网络抓包组件 |
| §15 | 函数全量清单与分类 |
| §16 | 调用图与可达性 |
| §17 | 字符串索引（权威 xref） |
| §18 | Win32 API 使用画像 |
| §19 | 静态分析边界（不可达结论） |
| §20 | 残余未知项 |
| §21 | 方法论：本轮如何用 REA |
| §22 | 产物索引 |

---

## §1 样本标识与校验

| 项 | 值 |
|---|---|
| 文件 | `samples/os-easy/Student.exe` |
| 大小 | **2,161,152** 字节 |
| SHA-256 | `b97a03a047f2020f63c292c871a5b74848630e7bb040f885cbf72df5d3939450` |
| 格式 | PE32 (pei-i386)，GUI 子系统 |
| 架构 | x86 (i386) |
| ImageBase | `0x400000` |
| 入口点（PE AddressOfEntryPoint） | `0x0050de04` |
| 链接器 | MSVC 14.x（VS2015 UCRT），`/MD` 动态 CRT |
| 签名 | 无（未签名） |

**REA 证据**：`outputs/student/overview.json`（`binary_overview`，`ev_c73cf030168e25fc980274bf8c3cc606e972ea8a49f01d7fdce988d9e0f02f78`）
`inspect_with_objdump` file_headers：`ev_41e3c19bf918b2bdbdd2393c78c8863f8c0e782c3ac5af407ba3ffcbada9b10f`

### 同目录相关变体

| 文件 | SHA-256 | 说明 |
|---|---|---|
| `Student.exe` | `b97a03a0…f3939450` | **本报告对象**（原始发行版） |
| `Student_duo_open.exe` | `a56437ce…5455969` | 同尺寸补丁变体；**不在本报告范围**，差异未验证 |
| `StudentLogic.dll` | `468ddbe8…4c1700` | 学生端业务逻辑 DLL（§13） |

> `Student_duo_open.exe` 与 `Student.exe` 字节不同但大小相同，属于二次修改产物；本报告仅分析未修改的原始 `Student.exe`。

---

## §2 构建信息与编译环境

从 `.rdata` 里保留的源码路径、PDB 痕迹与 RTTI 名字推断：

| 项 | 观察值 | 证据 |
|---|---|---|
| 工具链 | MSVC 14.x（VS2015 Update 3 时代 UCRT） | 导入 `VCRUNTIME140.dll` / `MSVCP140.dll` / `api-ms-win-crt-*` |
| 运行库 | `/MD`（动态链接 CRT） | 同上 |
| C++ 标准库 | MSVC STL（`std::` 名字大量保留） | 6,819 个已恢复符号名 |
| MFC | 动态 `mfc140u.dll`（Unicode） | 导入表；`CPropertySection`/`CDialogTemplate`/`CMFCFontInfo` 等符号 |
| ATL | 静态内联（`ATL::_ATL_BASE_MODULE70`） | 已恢复符号 |
| 异常模型 | `/EHsc` + SEH（`__CxxFrameHandler3`、`_except_handler4_common`、87 个 `Catch_All@` 桩） | 导入 + 符号 |
| 安全 | `/GS`（`__security_check_cookie`、`___security_init_cookie`）、`/guard:cf`（`guard_check_icall`） | 入口 `0x50de04` 反编译 |
| PDB | 未内嵌；REA `pdb_observations` 无结果 | `analysis_profile.parameters.pdb_observations` |
| 调试符号 | objdump `-t` 报 `no symbols`；DWARF 为空 | `inspect_with_objdump symbols` / `dwarf` |

**源码文件名残留**（来自断言/日志字符串，可据此还原模块划分）：

```
ExamEditCustomWnd.cpp      SafeQuitDlg.h            SubmitFileDlg.h
DiscussOnlineStu.cpp       DiscussOnlineTc.cpp      AudioOrVideoBroadcastDlg.cpp
```
（`ExamEditCustomWnd.cpp_IsExportExam`、`SubmitFileDlg.filenumber`、`SafeQuitDlg.h_PleaseDoNotCarrySymbols` 等）

---

## §3 依赖组件

### 3.1 导入 DLL（30 个）

**系统 API**
`KERNEL32.dll` `USER32.dll` `GDI32.dll` `ADVAPI32.dll` `SHELL32.dll` `SHLWAPI.dll`
`COMCTL32.dll` `COMDLG32.dll` `OLE32.dll` `OLEAUT32.dll` `IMM32.dll`
`WS2_32.dll` `IPHLPAPI.DLL` `PSAPI.DLL` `dbghelp.dll` `gdiplus.dll`

**CRT / 语言运行库**
`VCRUNTIME140.dll` `MSVCP140.dll` `api-ms-win-crt-{convert,filesystem,heap,locale,math,runtime,stdio,string,time,utility}-l1-1-0.dll`

**厂商自有 / 第三方**
| DLL | 作用 |
|---|---|
| **`MmcImplBase.dll`** | Os-Easy 公共实现库（202 个导出，C++ 类 + `OE_*` C 函数） |
| **`mfc140u.dll`** | MFC Unicode 动态库 |

> **关键发现**：与 `MultiClient.exe`（纯 Boost.Beast/Asio + 无 UI）不同，`Student.exe` **不导入**任何 Boost DLL
> （Boost 全部头文件内联），但**大量使用 DuiLib 与 MFC**，并且**不链接 `libcurl`**
> （`Teacher.exe` 链接了 `libcurl.dll`，见教师端报告）。

### 3.2 静态内联的第三方库（从 RTTI / 符号名识别）

| 库 | 证据 |
|---|---|
| **DuiLib**（DirectUI 界面库） | 1,653 个 `DuiLib::*` 函数；`CPaintManagerUI`/`CWindowWnd`/`CControlUI`/`CWebBrowserUI` 等 |
| **Boost**（部分） | `boost::exception_detail::refcount_ptr`、`boost::xpressive`（正则，见下） |
| **Boost.Xpressive** | 大量正则错误消息：`"The recursive sub-expression refers to an invalid marking group, or is unterminated."` 等 |
| **CryptoPP** | `CryptoPP::` RTTI 名（`DES_EDE2`、`CBC_Encryption`、`StringSinkTemplate` 等） |
| **ConcRT / PPL** | 59 个 `Concurrency::details::*`（`WorkQueue`、`_Task_impl`、`FreeThreadProxyFactory`） |
| **nlohmann::json 风格值模型** | `FUN_004d8150`..`FUN_004d84a0` 一族（type tag `4|0x100` = string，见 §8.2） |
| **stb_image** | `"not BMP"` `"unknown BMP"` `"bad BMP"` `"outofmem"` `"BMP RLE"` `"invalid filter"` |
| **libpng** | `"multiple IHDR"` `"wrong channel count"` |
| **zlib** | `"RoundUpToMultipleOf: integer overflow"` |

---

## §4 内存布局与节表

```
Idx Name     Size       VMA        File off
 0  .text    001725ae   00401000   00000400   CODE   READONLY
 1  .rdata   0007431a   00574000   00172a00   DATA   READONLY
 2  .data    00006800   005e9000   001e6e00   DATA
 3  .rsrc    0000bcb8   005f2000   001ed600   DATA   READONLY
 4  .reloc   00016468   005fe000   001f9400   DATA   READONLY
```

REA `binary_overview` 额外报告了一个 `tdb` 段（`0xffdff000`-`0xffe00000`，TEB 结构，Ghidra 自动建模）。
`.text` 实际分析范围 `0x401000`-`0x573600`（Ghidra 函数体覆盖）。

**VA ↔ file offset 换算**
```
.text  : off = VA - 0x401000 + 0x400
.rdata : off = VA - 0x574000 + 0x172a00
.data  : off = VA - 0x5e9000 + 0x1e6e00
```

### 资源（`.rsrc`）

REA `inspect_pe_resources`：`examined_entries=33`，`resources=15`，**无自定义资源**，仅图标组 + manifest。
即学生端的全部 UI 布局来自外部 XML（`skin/` 目录），不在可执行文件内。
manifest 为标准 `urn:schemas-microsoft-com:asm.v1`（`level="asInvoker"`，未申请提权）。

---

## §5 入口点与启动链

### 5.1 调用链

```
entry                        0x0050de04
 ├─ ___security_init_cookie
 └─ FUN_0050dc88              __scrt_common_main（CRT 初始化 + initterm）
     ├─ ___scrt_initialize_crt / ___scrt_acquire_startup_lock
     ├─ initterm_e(&DAT_00574d20, &DAT_00574d34)      静态 C 初始化
     ├─ initterm  (&DAT_00574b78, &DAT_00574d1c)      静态 C++ 构造
     └─ FUN_004bcc60(0x400000, 0, lpCmdLine, nShow)   ★ WinMain
```

### 5.2 WinMain `0x004bcc60`（24,891 B 反编译）

按反编译顺序的启动步骤：

| 步骤 | 调用 | 含义 |
|---|---|---|
| 1 | `FUN_004bb820()` | **清理**上一轮残留的 20 个辅助进程（`if(存在) TerminateProcess`，§10.1） |
| 2 | `FUN_004bb950()` / `FUN_004bb960()` | 早期杂项初始化 |
| 3 | `FUN_00422380()` | COM / OLE 初始化前置 |
| 4 | `FUN_00409f80()` / `FUN_004120c0()` | 全局对象构造 |
| 5 | `FUN_00403dd0("…")` ×N | 日志/字符串构造（`std::string` 包装） |
| 6 | `FUN_0040bce0()` / `FUN_004b2110()` | 单实例锁 / 互斥量 |
| 7 | `WaitForSingleObject(…, INFINITE)` | ⚠ **等待单实例/登录事件** |
| 8 | `FUN_004baa50()` ×2 | 配置读取（返回 bool，见 §7） |
| 9 | `FUN_00441d30()` | **是否处于 VDI/SPICE 环境**（决定性分支） |
| 10 | `FUN_0048af70()` / `std::locale::global` | 本地化初始化 |
| 11 | `FUN_004b8d00()` | 日志文件初始化 |
| 12 | `GetModuleFileNameA(NULL, buf, 0x100)` + `std::string::find("\\")` | 求程序所在目录 |
| 13 | `FUN_00416b00()` + `operator<<` | 写启动日志 |
| 14 | `FUN_004bc0c0()` | … |
| 15 | `FUN_00450770()` / `DuiLib::CWindowWnd::ShowModal` | **显示模态对话框**（`TeacherWarning` / `ConfigError`） |
| 16 | `CoUninitialize()` / `FUN_00493210()` | COM 反初始化 |
| 17 | `FUN_00423920()` | 退出清理 |

**分支语义（重要）**：

```
local_1686 = FUN_004baa50()   // 读第 1 个配置开关
if (local_1686 == 0) {
    DuiLib::CWindowWnd::Create(local_bd4, 0, L"TeacherWarning", …)
    …DuiLib::CDuiString(…, "ConfigError"…)…
    DuiLib::CWindowWnd::ShowModal(local_bd4)
    CoUninitialize(); FUN_00493210()
} else {
    …正常启动…
}
```

即：**配置缺失/非法时，不进入主界面，弹出 `TeacherWarning` 或 `ConfigError` 模态框后退出。**
`TeacherWarning` 窗口类名说明学生端与学生机上的"教师端告警"UI 复用同一套 DuiLib 窗口注册。

---

## §6 主窗口与 UI 框架（DuiLib）

### 6.1 框架识别

`Student.exe` 的界面**完全**基于 **DuiLib**（DirectUI 开源库，Windows 版 Qt-Quick 风格）：

- 1,653 个已恢复的 `DuiLib::*` 函数
- 关键类：`CPaintManagerUI`(201)、`CControlUI`(128)、`CRichEditUI`(116)、`CListUI`(107)、
  `CComboUI`(101)、`CScrollBarUI`(84)、`CContainerUI`(74)、`CWebBrowserUI`(70)、
  `CTreeNodeUI`(54)、`CLabelUI`(53)、`CEditUI`(50) …
- `CWebBrowserUI`(70) + `CActiveXUI`(28) ⇒ 学生端内嵌 **IE/WebBrowser 控件**（可能用于课件/网页展示）

### 6.2 布局资源：全部外置

可执行文件**不包含**任何对话框资源（`.rsrc` 只有图标）。全部界面来自 `skin/` 目录下的 XML：

| 文件 | 触发字符串地址 |
|---|---|
| `skin\core.conf` | `0x58b404` |
| `..\skin\core.conf` | `0x591200` |
| `skin\res.config` | `0x591224` |
| `user.conf` | `0x58b41c`, `0x590d78` |
| `general.conf` | `0x591214` |
| `.conf`（后缀拼接） | `0x58b430` |
| `student.conf` | `0x590d94` |
| `DlgInfo.json` | `0x574d68`, `0x574d80` |
| `CommMessageBox.xml` / `CommMessageBoxEx.xml` / `CommMessageBoxEx1.xml` | 多处 |
| `Exam*.xml`（**40+ 个**：`ExamTableItem{Title,Single,Mul,YN,Blank,Answer}.xml`、`ExamBtn{Cancel,Single,Mul,Blank}.xml`、`Exam{ListMenu,PauseWnd,ShowPic,TitleNum,CorrectWnd,EditCustomWnd}.xml` …） | `0x57a2xx`-`0x57cxxx` |
| `Stu{LockWnd,SendMsgWnd,SignWnd,AnswerWnd}.xml` | `0x57d4xx`-`0x57fxxx` |
| `AudioOrVideoBroadcastDlg*` | `0x57e9a4` 起 |
| `element/*.png`（大量，`pc_teacher.png`、`voice_talking.png`、`congratulations.png` …） | 全篇 |

### 6.3 关键 UI 控件名（DuiLib XML 里的 `name=`）

```
VStudentName  VStudentID  EditStudentName  EditStudentID  VStudentIDEx1/Ex2  VStudentHead
TestList  TestListContent  ListHead_df  Labeldf
ExamGrade ExamClass SubjectName ExamName ExamTimeLen ExamTitle
exam_student_count label_student_count label_student_end_count
exam_id exam_time exam_name exam_duration exam_total_score
```
（`0x57c188`-`0x57c278`、`0x57a2xx`、`0x581b68`-`0x584d2c`）

---

## §7 配置系统

### 7.1 配置文件

| 文件 | 相对位置 | 读取函数 |
|---|---|---|
| `user.conf` | 程序目录 | `FUN_004a7bc0`（1,621 B）、`FUN_004ba840`（1,809 B） |
| `skin\core.conf` / `..\skin\core.conf` | 程序目录 / 上级 | `FUN_004a78c0`（1,567 B） |
| `student.conf` | 程序目录 | 字符串 `0x590d94`，**引用点 `0x4bd058` 位于 WinMain（`FUN_004bcc60`）内** |
| `teacher.ico` | 资源图标名 | `0x578dc0` 起（窗口图标） |
| `DlgInfo.json` | 程序目录 | `0x574d68` |

> 学生端的配置文件命名与其"教师端"配对的 `TeaSide.ini` 同时存在：
> `TeaSide.ini` 的 xref 是 `0x4b187d`、`0x49d413`、`0x49d46e`（`FUN_004b187d` / `FUN_0049d230`）。

**注意**：`MultiClient.exe` 用的 `mmc.cfg` 在 `Student.exe` 中**没有引用**——
两者通过 WS/HTTP 通信，不共享配置文件（`MultiClient` 的 `mmc.cfg` 在 §8 的 RPC 中由 MultiClient 自己加载）。

### 7.2 配置项（从字符串与 xref 提取）

| 键/值字符串 | 地址 | 引用函数 |
|---|---|---|
| `StuConnectIp` | `0x589880`, `0x589890` | `0x495ca7`, `0x495cc5` |
| `home_work_server_ip` | `0x588f44`, `0x589368` | `0x493c28`, `0x493c78` |
| `GeneralEducation` | 多处（`0x57a4c4`…`0x592fb4`，共 22+ 处） | 大量考试/UI 函数 |
| `IpProto` | `0x58b444` | `0x4ac4ad`, `0x4b9737` |
| `multi-config` | `0x58b47c` | `0x4a3b3f` |
| `npd-auto` | `0x591234` | `0x4bb5ab` |
| `type` / `exePath` | `0x58b458`+ | `0x4a3b00`（multi-config 命令体） |
| `sDepartment` `sStudentName` `sStudentid` | `0x58cxxx` | `0x46b0a0` |
| `service_type` `grade_id` `class_id` `exam_id` `edit_model` `sTxtDir` | `0x58cxxx` | `0x46b0a0` |
| `stunumber` `stunum` `pcname` `shownum` `autosign` | `0x58a5xx` | `0x4967c0` |
| `ranking` `flowernum` `showranking` `curflowernum` `totalflowernum` `sendState` `tipInfo` | `0x58a7xx` | `0x4967c0`（送花/点赞 UI 状态） |
| `bautoCall:%d` `g[Student][nWndSize]:%d` `[Student][nCallBack]:%d` | `0x587be0` 等 | 调试日志格式串 |

### 7.3 Windows API 配置读取

`GetPrivateProfileStringW` 仅 **1** 个调用点，`WritePrivateProfileStringW` **2** 个 ——
说明学生端主要用**自有 JSON/自定义格式解析器**（nlohmann 风格，见 §8.2），而不是 INI API。
注册表：`RegOpenKeyExW` 3 处、`RegQueryValueExW`（由 `0x4b187d` 一类函数使用）。

---

## §8 本地 RPC：向 MMPC 服务发命令（127.0.0.1:9030）

> **这是本轮最重要的发现。** `Student.exe` 自己不实现业务通道，而是把命令发给
> 运行在同一台机器上的**系统控制服务** **`MMPC.exe`**（Windows Service，服务名 `MMPC`，
> 监听 **`0x2346` = 9030**）。
>
> **后补修正（MMPC 逆向完成后）**：早期版本此处误写为「发给 `MultiClient.exe`」。
> 实际上 9030 的监听方是 **`MMPC.exe`**（证据：`MMPC!FUN_00435230` 硬编码 `0x2346` +
> `udp::socket` + `bind success!`/`bind error:%s`；且 `Student.exe` 发的 6 条 `type` 与
> `StudentLogic.dll` 发的 5 条**全部命中 MMPC 的 19 条命令表**，`MultiClient.exe` 一条都不实现）。
> 详见 [`reports/mmpc/01_FULL_REVERSE.md`](../mmpc/01_FULL_REVERSE.md) §3.4。

### 8.1 端口与地址

| 项 | 值 | 证据 |
|---|---|---|
| 目标地址 | **`127.0.0.1`** | 字符串 `0x58b44c`，xref `0x4ac4d2` |
| 目标端口 | **`0x2346` = 9030** | 反编译中直接 `PUSH 0x2346`；`MOV word ptr […], 0x2346` |
| 协议 | **原生 Winsock UDP 单包（`sendto`）**，非 TCP、非 WebSocket | `Ordinal_115`=WSAStartup, `Ordinal_9`=htons, `Ordinal_23`=socket, `Ordinal_20`=**sendto**, `Ordinal_3`=closesocket；导入表**无 `connect`(4)/`listen`(13)/`accept`(1)/`bind`(2)** |
| 消息体 | JSON（nlohmann 风格，序列化后发送） | §8.2 |

**证据链**：
- `inspect_with_objdump symbols` → `no symbols`；改用 IAT 解析
- `procedure_assembly 0x4ac470`：`CALL dword ptr [0x0057481c]`（= htons）、
  `CALL dword ptr [0x00574808]`（= socket）、`CALL dword ptr [0x00574820]`（= **sendto**，ord 20）、
  `CALL dword ptr [0x00574814]`（= closesocket）、`CALL dword ptr [0x0057480c]`（= **WSAStartup**）
- IAT 槽位 `0x57480c`/`0x574810` 经 PE 导入表解析 → `WS2_32.dll ord 115` / `ord 116`
  = `WSAStartup` / `WSACleanup`

> **纠错记录**：Ghidra 把两个 ordinal 导入渲染为 `Ordinal_115` / `Ordinal_116`，
> 而 `MmcImplBase.dll` 的导出序号 115/116 恰好是 `OE_KillProcessW`/`OE_KillThread`。
> 若不做 IAT 归属解析就会**误判为杀进程 API**。实际归属 DLL 是 `WS2_32.dll`。见 §21.4。

> **2026-11-08 传输层修正（REA 复核）**：本节早期版本把 `Ordinal_20` 读作 `connect` 并据此判为 TCP，**该判定错误**。
> 依据（REA）：① `inspect_pe_imports` 显示 `Student.exe` 的 `WS2_32` 仅导入序号
> `23/115/116/3/20/11/9`（+ `inet_ntop`/`inet_pton`），**无 `connect(4)`/`listen(13)`/`accept(1)`/`bind(2)`**
> （证据 `ev_5cbb927d78a5c96c97ba7334ef45a6ec351b3aaf179bcaac7d679cb98a0d08cf`）；
> ② 序号语义可交叉验证：`MultiClient.exe` 同时导入 `2/4/16/17/18/20`，而 `ord 20 = sendto`、`ord 4 = connect`；
> ③ `MMPC` 侧 9030 只有 UDP 监听（实测 `netstat -ano` 无 TCP 9030）。
> ⇒ `Student.exe`→`MMPC.exe` 的本地控制命令是 **UDP 单包 JSON（`sendto`）**。
>
> **REA 指令级取证**（`FUN_004AC470`，证据 `ev_c88e3d2c6f422b7e8e8002b22cb43cb8c46ef16731e2e73d89f1533a065e9b3a`）：
> 读 `IpProto` → 分支构造 `sockaddr_in`(family=2)/`sockaddr_in6`(family=0x17) →
> `htons(9030)` → `inet_addr`/`inet_pton` → `socket` → **`sendto`（Ordinal_20）** → `Sleep(10)` → `closesocket`；
> 配套 `FUN_004AC7F0` 仅调用 `WSACleanup`（Ordinal_116）。**全链路无 `connect`、无收发循环**。

### 8.2 JSON 构造器（值模型）

一族小函数构成一个带 type tag 的 JSON 值对象（与 nlohmann::json 的 ABI 形状一致）：

| 函数 | 作用 |
|---|---|
| `FUN_004d8150`（1,235 B） | 构造/重置值（`type` 字段切换 string/array/object） |
| `FUN_004d8110`（395 B） | 设为 **字符串**（`type=4 | 0x100`，`0x100` 位 = 拥有堆缓冲） |
| `FUN_004d8070`（366 B） | 从 `std::string` 设为字符串 |
| `FUN_004d8940`（219 B） | 设置 **对象键名** |
| `FUN_004d8560`（374 B） | 提交键值对 |
| `FUN_004d84a0`（1,016 B） | 析构（按 type 释放） |
| `FUN_004da4b0`（577 B） | 构造根对象 |
| `FUN_004d9750` | 字符串赋值（长度校验 `0x7ffffffa`） |
| `FUN_004d9e50` / `FUN_004d9980` | 字符串转数值（`stoi` 风格，返回 bool） |

### 8.3 RPC 消息格式（逐字段还原）

每个命令一个独立函数，模式统一：
`WSAStartup(0x202) → 建 JSON 对象 → 设 "type" 值 → 追加字段 → connect → send → closesocket → WSACleanup`

**键名表**（`.rdata` 按字节读出，非推断）：

| 地址 | 字符串 |
|---|---|
| `0x58b474` | `type` |
| `0x58b484` | `exePath` |
| `0x58b4c4` | `cmd1` |
| `0x58b4cc` | `cmd3` |
| `0x58b44c` | `127.0.0.1` |
| `0x58b458` | `::1` |
| `0x58b45c` | `socket INVALID_SOCKET` |

**命令值**（同区 `.rdata`）：`multi-config`(0x58b47c)、`daemon`(0x58b494)、
`quit-daemon`(0x58b49c)、`start-teacher`(0x58b4a8)、`killallproc`(0x58b4b8)、
`npd-auto`(0x591234)。

**完整 JSON 载荷**（由 `FUN_004d8150`=建值 / `FUN_004d8110`=设字符串 /
`FUN_004d8070`=从 std::string 设值 / `FUN_004d8940`=设键 / `FUN_004d8560`=提交
的调用顺序还原）：

| # | 发布函数 | 完整 JSON | 语义 |
|---|---|---|---|
| 1 | `FUN_004a3990`（param==0） | `{"type":"quit-daemon"}` | MultiClient 退出守护模式 |
| 2 | `FUN_004a3990`（param≠0） | `{"type":"daemon"}` | MultiClient 进入守护模式 |
| 3 | `FUN_004a3c20` | `{"type":"start-teacher"}` | 请求启动教师端 |
| 4 | `FUN_004bb570` | `{"type":"npd-auto"}` | 自动网络策略（NPD = Network Policy Daemon） |
| 5 | `FUN_004a3b00` | `{"type":"multi-config","exePath":"<栈参>"}` | 下发多播配置 + 目标 exe 路径 |
| 6 | `FUN_004a3770` | `{"type":"killallproc","cmd1":"<栈参>","cmd3":"<栈参>"}` | 强杀本会话相关进程（两个命令行参数） |

> **完整性验证**：全程序只有 **5 个函数**引用端口常量 `0x2346`：
> `FUN_004a3770`、`FUN_004a3990`（含 2 条命令）、`FUN_004a3b00`、`FUN_004a3c20`、`FUN_004bb570`。
> 与本表 6 条命令**完全对应，无遗漏**。
>
> **纠错**：早期草稿把首字段误记为 `"j"`（Ghidra 把某个栈槽渲染成了 `"j"` 字面量）。
> 按 `.rdata` 字节 + 调用序列核对后，实际键名是 **`type`**。见 §21.4。

### 8.4 IPv4 / IPv6 双栈

`FUN_004ac470` 按 `FUN_00416e40()`（协议族判定）分支：

| 分支 | 地址族 | 目标地址字符串 |
|---|---|---|
| `== 6` | `AF_INET6` | **`"::1"`**（`0x58b458`） |
| 其它 | `AF_INET` | **`"127.0.0.1"`**（`0x58b44c`） |

两条分支都 `htons(0x2346)` 并 `connect()` 到 **9030**，失败抛 `"socket INVALID_SOCKET"`。

**协议族来源**：`FUN_00416e40()`（1,213 B）返回 `6` 时走 IPv6。该函数内部先调
`FUN_00413190()`（VDI/会话判定）再调 `FUN_0041c480()`，**未直接看到它读取 `IpProto`**。
同函数的调用点前确实构造了 `"IpProto"` 字符串（`0x58b444`），
但 `IpProto` 与该返回值的**确切因果关系未经证实**——见 §19。

> **与 MultiClient 的对应**：`MultiClient.exe` 侧在 `0x0042b8c0`（App::onMessage，28,355 B）
> 处理 6 个二进制命令码；`0x0042ad10` 负责 `mmc.cfg` 加载。
> 学生端这 6 个 JSON `type` 值应与 MultiClient 的 6 个处理分支一一对应
> （**对应关系本身未逐条验证**，见 §19）。

### 8.5 谁触发这些 RPC

| 命令 | 触发场景 | 观察到的调用者 |
|---|---|---|
| `killallproc` | 注销/切换用户/退出教学 | `FUN_00493a80`（桌面恢复大函数，51,178 B） |
| `start-teacher` | 学生机需要唤起教师控制台 | `FUN_004a3c20` 被 UI 回调调用 |
| `multi-config` | 教师端下发多播参数 | — |
| `daemon`/`quit-daemon` | 会话生命周期 | — |

---

### 8.3 另一条本地总线：UDP `127.0.0.1:8454` → `DeviceControl`

**2026-11-08 新增（REA）**：`StudentLogic.dll` 除向 MMPC 发 UDP 9030 外，还向**本机 `DeviceControl`** 推送管控策略。

| 观测 | 位置 / 证据 |
|---|---|
| `PUSH 0x2106`（= 8454） | 教师消息总调度器 `FUN_10076160` 内 `0x10079101`，`ev_60920814eae787bba022e17f658104a660cb3c1b588caf3596d43de7fb8ef390` |
| 随后构造 `"127.0.0.1"` 目标串（字面量 `0x1023B5D4`） | `ev_e220a8548bdc0e98db6313371def00a3aae8eef1e56a275502006399dd697e51` |
| 再调用 `FUN_1008E6C0`：与 8045 系列同款 UDP 发送器（`htons→inet_addr/inet_pton→socket→sendto→Sleep(10)→closesocket`，无回包） | `ev_2b3087992dedbd127b58f8e7278befd4cdf36e8b6f9b86ae442c9f511dc4d8b8` |

⇒ 学生端本机管控方向：
```
Teacher.exe →（教师消息）→ StudentLogic!FUN_10076160
        ├─ UDP 127.0.0.1:9030 → MMPC（系统控制，19 命令）
        ├─ UDP 127.0.0.1:8454 → DeviceControl（策略：CtrlCode/apps）
        └─ UDP 127.0.0.1:8045 → LissHelper（由 MMPC 拉起；无 SDK 也应答，能力多为 fail-open）
```
`DeviceControl` 的 `FUN_140029310` 正是 8454 的唯一处理器；`StudentLogic` 是它的**上游发送方**
（此项此前被推断为「LISSClientSDK 侧」，现已推翻，详见 [`../devicecontrol/01_FULL_REVERSE.md`](../devicecontrol/01_FULL_REVERSE.md) §6.4）。

## §9 外部 HTTP 通信

### 9.1 唯一的 URL 模板

```
http://%s:%d/client/?grade_name=%s&class_name=%s&student_name=%s
```
地址：`0x593080`，xref 站点 **`0x4c6d5c`**（函数 `0x4c6d40` 附近，`FUN_004c6d40` 域）

推断：向"作业/考试服务端"上报 **年级 / 班级 / 学生姓名**，通常用于考试答题页或作业提交
（对应 `home_work_server_ip` 配置项）。`%d` 为端口号，实际取值由配置提供，静态不可确定。

### 9.2 其他网络相关字符串

| 字符串 | 地址 | 说明 |
|---|---|---|
| `http://www.baidu.com` | `0x586dcc` | 网络连通性探测（典型 keep-alive 检查） |
| `0.0.0.0` | `0x5898a0`, `0x58bb5c` | 绑定地址 |
| `127.0.0.1` | `0x58b44c` | 本地 RPC |
| `IpProto` | `0x58b444` | 协议选择（`tcp`/`udp`） |

### 9.3 无 libcurl

学生端**不导入** `libcurl.dll`，全部 HTTP 由自研 Winsock 代码（§8.1 的 `0x4ac470` 族）实现。
这是与 `Teacher.exe`（导入 `libcurl.dll`）的结构性差异。

---

## §10 外部进程：终止清单与启动通道

### 10.1 进程终止清单（20 个辅助程序）

`FUN_004a0050` 与 `FUN_004bb820` 各 785 B，**调用序列完全相同**（各 20 次
`FUN_0049ff70(L"<name>.exe")`）：

```
AudioPlayRender.exe     AudioRecordSender.exe    AudioRender.exe
AudioSender.exe         Barrage.exe              client_console.exe
CSimulateMouse.exe      DiffSharedDesktop.exe    ExameditingTool.exe
LissHelper.exe          LISSNetInfoSniffer.exe   MacRender.exe
MicrIcon.exe            MultiClient.exe          MultiRender.exe
OePainter.exe           ScreenRender.exe         ScreenSender.exe
ScreenShot.exe          SharedDesktop.exe
```

**语义（已按被调函数逐层核实 —— 早期草稿此处判断错误）**：

```c
// FUN_0049ff70(name)  785B 的调用者实际做的事：
if (FUN_004b1e90(name)) {        // ① 进程是否存在（Toolhelp32 枚举 + _wcsicmp）
    …log…
    FUN_004b1f90(name);          // ② 存在则 OpenProcess(1) + TerminateProcess(h, 0)
}

// FUN_004b1e90  → 返回 bool（枚举到同名进程 = true）
// FUN_004b1f90  → 枚举到则 OpenProcess + TerminateProcess，无返回值
```

⇒ **这是"结束这 20 个辅助进程"的清理例程，不是启动清单。**
`FUN_004bb820` 在 WinMain 的**第一步**被调用 —— 启动时先清理上一轮残留的辅助进程；
`FUN_004a0050` 是同内容的另一份（用于退出/重置路径）。

> **纠错记录**：早期草稿写成"把 20 个名字注册进内部外部程序表"。
> 实际 `FUN_0049ff70` 的 `if (exists) { log; kill; }` 结构只能解释为**终止**。见 §21.4。

### 10.1.1 真正的启动机制

| 函数 | API | 说明 |
|---|---|---|
| `FUN_004b2110`（1,512 B） | **`CreateProcessA`** | 通用启动包装：`memset(&si,0,0x44)`、`si.cb=0x44`、`si.dwFlags=STARTF_USESHOWWINDOW`、**条件设置 `si.lpDesktop`**、返回 `hProcess` |
| `FUN_004b21a0`（1,518 B） | **`CreateProcessW`** | 同上，Unicode 版 |
| `FUN_0049a0c0` | `ShellExecuteW` + `WinExec` | 混合启动路径 |
| `FUN_004a1bb0` / `FUN_004a1de0` / `FUN_004a2200` | `ShellExecuteW` | 打开文档/URL |
| `FUN_0045a2c0` | `CreateProcessW` | — |

**`lpDesktop` 条件设置**（与 `MultiClient.exe` 的 `Barrage.exe` 启动逻辑一致）：
```c
if (FUN_00413190() == 0)                 // 是否处于 VDI/SPICE 会话
    si.lpDesktop = FUN_00406af0();       // 指定桌面名（如 "NetTeachingDesktop"）
```
⇒ 子进程被拉起到**指定桌面**上，实现"学生看不到"的隔离效果。

### 10.2 直接启动（`WinExec`，仅 2 处）

| 命令 | 位置 | 语义 |
|---|---|---|
| `WinExec("C:\\Windows\\explorer.exe", 5)` | `FUN_00493a80` 内 2 处 | 桌面 shell 恢复：先 `killallproc`，`Sleep(5000)`，然后轮询最多 20 次、每次 `Sleep(500)` 拉起 explorer |

### 10.3 启动路径的三条通道

| 通道 | 机制 | 证据 |
|---|---|---|
| **A. 直接启动** | `FUN_004b2110` / `FUN_004b21a0`（`CreateProcessA/W`，可指定 `lpDesktop`） | §10.1.1 |
| **B. 委托 MMPC 服务** | 发 RPC `{"type":"start-teacher"}` / `{"type":"multi-config","exePath":…}` 给 `127.0.0.1:9030`，由 **`MMPC.exe`（SYSTEM 服务）** 以登录用户身份启动 | §8.3 |
| **C. 插件内部启动** | `StudentLogic.dll` 加载后自行 `CreateProcess` | §13（DLL 未逆向） |

> **注意**：`Student.exe` 自己的 20 个辅助程序名**只用于终止**（§10.1）。
> 它们的**启动**由 **`MMPC.exe` 服务**（通道 B）或插件（通道 C）负责。
> 这与"MMPC 是系统控制服务、Student 是 UI/业务层"的分工一致。

### 10.4 进程存在性检查

`FUN_004b1e90`（`0x4b1e90`）：`CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS)` +
`Process32FirstW`/`Process32NextW` + `_wcsicmp` → 判断指定 exe 是否在运行。
被 `FUN_00493a80` 用于等待 explorer 稳定。
（`CreateToolhelp32Snapshot` 全程序 4 个使用点。）

---

## §11 桌面/窗口/输入控制

### 11.1 桌面隐藏/恢复（`FUN_004bba40`，1,866 B）

同一函数按参数分支：

| 参数 | 行为 |
|---|---|
| `param == 1`（**锁定**） | `ShowWindow(Shell_TrayWnd, 0)` 隐藏任务栏；`ShowWindow(ProgMan, 0)` 隐藏桌面；`ShowWindow(FindWindowW("Button"), 0)` 隐藏开始按钮；`SystemParametersInfoW(0x2f, …)` 改工作区；`EnableWindow(禁用)` |
| `param == 0`（**恢复**） | `GetWindowRect(Shell_TrayWnd)` 算任务栏高度；`SystemParametersInfoW(0x2f, …)` 还原工作区；`ShowWindow(…, 5)` 显示任务栏/桌面/开始按钮；`EnableWindow(启用)` |
| 其它 | 仍执行 `FUN_004b1f90(L"mmc.exe")` |

**注意**：`0x2f` = `SPI_SETWORKAREA`。

### 11.2 桌面重定向（`FUN_00493a80`，51,178 B — 全程序第 3 大函数）

Win32 API 使用（REA 反编译提取，121 个外部符号）：

```
AttachThreadInput      GetCurrentThreadId     GetForegroundWindow
GetWindowThreadProcessId                       PostMessageW
SetForegroundWindow    SetWindowPos           ShowWindow
SetTimer(…,3,10000,…)  SetTimer(…,4,12000,…)  GetSystemMetrics
GetUserNameW           WinExec                Sleep
```

语义（按反编译顺序归纳）：
1. 通过 `AttachThreadInput` 把本线程挂到前台窗口线程 → 强制夺取焦点；
2. `SetForegroundWindow` / `BringWindowToTop` / `SetWindowPos` 把学生端窗口置顶并铺满；
3. 调用 **RPC `killallproc`**（`FUN_004a3770`）；
4. 判 Windows 版本（`FUN_0049fc50` 用 `ntdll!RtlGetNtVersionNumbers`，判断是否 Win10）；
5. `Sleep(5000)`，轮询 explorer 是否起来（`FUN_004b1e90("explorer.exe")`），
   最多 20 次 × `Sleep(500)`，必要时 `WinExec("C:\Windows\explorer.exe", 5)`；
6. `SetTimer(hwnd, 3, 10000)` / `SetTimer(hwnd, 4, 12000)` 注册两个 10s/12s 定时器。

> **静态结论**：学生端具备**接管整机桌面**的能力（隐藏任务栏/桌面/开始按钮、抢占前台、
> 杀进程、重启 shell）。这与"机房教学管控"的产品定位一致。
> **但这不等于它一定执行** —— 是否走到该分支由教师端命令驱动（运行时决定）。

### 11.3 Windows 版本探测（`FUN_0049fc50`）

```c
LoadLibraryW(L"ntdll.dll");
p = GetProcAddress(h, "RtlGetNtVersionNumbers");
p(&major, &minor, &build);
return (major == 10 && minor == 0);   // 是否 Windows 10
```
（`0x49fc50`，`0x49fc50` 的 `local_40=1` 分支）

---

## §12 考试子系统

学生端最庞大的业务面。**404** 个含 `Exam` 的字符串、**74** 个含 `exam` 的字符串。

### 12.1 消息分派器 `FUN_004967c0`（29,724 B）

**函数签名**：`FUN_004967c0(int cmd, byte *payload, size_t len)`
—— 学生端的**主消息分派器**：按数字命令码 `cmd` 分支，`payload/len` 是原始字节。

REA 反编译显示 **27 个 `param_1 == <code>` 分支**：

| 命令码 | 十进制 | 已确认语义 | 证据（分支内联字符串） |
|---|---:|---|---|
| **`0x77`** | 119 | **暂停考试** | `"exampause"` + `Classification::EXAMCMDPAUSE` |
| **`0x78`** | 120 | **结束考试（收卷）** | `"examend"` + `Classification::EXAMCMDEND` |
| **`0x7a`** | 122 | **延长考试时间** | `"examextend"` + `Classification::EXAMCMDEXTEND:%s` |
| **`0x4f`** | 79 | **推送答案成功** | `"pushsucceed"` + `Classification::EXAMCMDPUSHANS` |
| **`0x5b`** | 91 | **连接建立** | `"connected"` |
| **`0x4a`** | 74 | **连接断开** | `"disconnted"`（原文拼写如此） |
| `0x79` | 121 | 考试相关（含 `student_exam_temp` + `zipDirectory:%s`） | 部分 |
| — | — | **教师端发送格式（交叉验证）**：`{"SendExam":"exampause|examend|pushans|examextend","context":…}`，由 `Teacher.exe!FUN_00541ff0` 分派 | 见 `reports/teacher/01_FULL_REVERSE.md` §13.4.1 |
| `0x2f` | 47 | 同上（`student_exam_temp` + `zipDirectory:%s`） | 部分 |
| `0x19` `0x4e` | 25 / 78 | 含 `student_exam_temp` | 部分 |
| `0x7d` `0x32` `0x33` `0x34` `0x35` `0x36` `0x3a` `0x3b` `0x43` `0x4d` `0x63` `0x67` `0x6f` `0x72` `0x73` `0x74` `0x1f4` | 125/50/51/52/53/54/58/59/67/77/99/103/111/114/115/116/500 | **未定**（见 §19） | 分支内无区分性字符串 |

**典型分支代码形态**（`0x7a` 延长考试）：
```c
else if (cmd == 0x7a) {
    pvVar2 = malloc(len + 1);
    memset(pvVar2, 0, len + 1);
    memcpy(pvVar2, payload, len);
    FUN_004422e0(/*fmt*/ "[DataFromLogicEx]Classification::EXAMCMDEXTEND:%s", pvVar2);
    … "info" … "examextend" …
}
```

**日志标签**：所有分支都以
`[DataFromLogicEx]Classification::<NAME>` 记录，`DataFromLogicEx` = "来自逻辑层的数据"。

**时间同步**：字符串 `net time \\%s /set /y`（`0x58a6dc`，xref `0x4979ff`，
即本函数内）—— 学生端会把本机时钟同步到教师端。
这是"可执行任意命令行"的引用点之一（`system()`/`WinExec`）。

### 12.2 考试数据结构（`FUN_0046b0a0`，18,953 B）

JSON/配置键：

```
exam_id  edit_model  sTxtDir  service_type  grade_id  class_id
sDepartment  sStudentName  sStudentid
exam_time  subject_name  exam_name  exam_duration
exam_total_score  exam_total_givescore  exam_author
exam_student_count  exam_commit_count  exam_state
ac  tc
```

函数签名：`FUN_0046b0a0(int *param_1)` —— 把 21 个 JSON 字段读入一个结构体。
`ac` / `tc` 与另两个函数呼应：
- `FUN_00464140` 构造 `{"j": …, "id": …, "ac_id": …}`（**ac** = 学生端会话）
- `FUN_00464a90` 构造 `{"j": …, "id": …, "tc_id": …}`（**tc** = 教师端会话）

⇒ 学生端同时持有**学生会话（ac）**与**教师会话（tc）**两套标识
（学生端可被教师端接管/演示，需要教师会话 id）。

### 12.3 试卷文件格式

| 文件/路径 | 说明 |
|---|---|
| `\exam.xml` | 试卷主 XML（`0x57a314`, `0x57d004`, `0x581b5c`, `0x584414`, `0x584bc4`） |
| `\exam` | 试卷目录（`0x57aa68`, `0x57aa90`） |
| `\exam.docx` | 导出 Word（`0x57d094`） |
| `examTemp.7z` | 临时压缩包（`0x57f7ec`） |
| `examStuEndTemp.7z` | 收卷临时包（`0x57ec90`） |
| `student_exam` / `student_exam_temp` | 学生答题目录/临时目录 |
| `ExportXmlFile` / `(*.xml,*.XML)` / `*.xml;*.XML;` | 导出对话框 |
| `ExportDocxFile` / `(*.docx)` | 导出 Word 对话框 |
| `ConvertWordToXml.exe` / `ConvertXmlToWord.exe` | 试卷格式转换子进程 |

### 12.4 互动功能

| 功能 | 字符串 | 说明 |
|---|---|---|
| 抢答 | `qiangda`, `RequestHandUp`（StudentLogic 导出） | 举手/抢答 |
| 点名 | `RollCall`, `StuAnswerWnd.xml` | 教师点名，学生应答 |
| 送花/点赞 | `flowernum` `totalflowernum` `curflowernum` `showranking` `ranking` `Reward.Congratulations` `Reward.CancelReward` `element/congratulations.png` `element/CancelReward.png` | 课堂互动排行榜 |
| 消息 | `SendMsg`, `StuSendMsgWnd.xml` | 学生消息窗 |
| 签到 | `StuSignWnd.xml`, `autosign`, `stunum` | 自动签到 |
| 讨论 | `DiscussOnlineStu.cpp_IsShowWnd`, `DiscussOnlineTc.cpp_YES/NO` | 在线讨论 |
| 锁屏/静默 | `StuLockWnd.xml` | 教师锁学生机时显示 |
| 考试编辑 | `ExamEditCustomWnd.cpp_*`（`_Exam` `_ExamEdit` `_PreviewExam` `_ExamMarking` `_ExaminationPaper` `_LimitString` `_IsExportExam`） | 学生端也能编辑（复用教师端代码） |
| 音视频广播 | `AudioOrVideoBroadcastDlg.cpp_{allfile,voicefile,videofile,fileexist}` | 接收广播 |

---

## §13 StudentLogic.dll —— 学生端核心业务 DLL（完整逆向）

> **本节取代早期草稿中"仅记录 ABI 边界"的版本。**
> `StudentLogic.dll`（2,887,680 B，SHA256 `468ddbe85dccd0bf36bf2056bbce7e227e610e6d9ce5e9460306ab42324c1700`）
> 才是学生端真正的业务主体。`Student.exe` 只是外壳（UI + 启动器）。
> **本轮已完成该 DLL 的全量 REA 逆向：20,562 / 20,562 个函数反编译成功（100%，0 失败），
> 3,456 / 3,456 个字符串取得权威 xref。**

### 13.1 样本标识与布局

| 项 | 值 | 证据 |
|---|---|---|
| 文件大小 | 2,887,680 B | `ls` |
| SHA-256 | `468ddbe85dccd0bf36bf2056bbce7e227e610e6d9ce5e9460306ab42324c1700` | REA `open_binary` |
| 格式 / 架构 | PE32 / i386，DLL（`subsystem=2`，`DllCharacteristics=0x140`） | `peinfo.py` 解析 PE 头 |
| ImageBase | **`0x10000000`** | `binary_overview` |
| 入口（`AddressOfEntryPoint`） | `0x1020fdf3` → `dllmain_raw` → `dllmain_dispatch` → `dllmain_crt_dispatch` | REA `procedure_info` |
| 构建路径 | `D:\dmt\master\10.9\Output\Release\StudentLogic.pdb` | `.rdata` 字符串 |
| 编译器 | MSVC 14.x，`/MD`，`/GS` + `/guard:cf`（`guard_check_icall` @ `0x101344b0`） | 反编译特征 |
| PDB | 路径存在但未嵌入（`Debug Directory` 的 `CodeView` 指向不存在文件） | `peinfo.py` |

**节表**（`inspect_with_objdump section_headers`）：

| 节 | 起始 VA | 长度 | 文件偏移 |
|---|---|---|---|
| `.text` | `0x10001000` | 2,302,464 B（`0x23216c`） | `0x400` |
| `.rdata` | `0x10234000` | 363,520 B（`0x58a5c`） | `0x232600` |
| `.data` | `0x1028d000` | 134,452 B（`0x20d34`，含未初始化部分） | `0x28b200` |
| `.rsrc` | `0x102ae000` | 512 B | `0x2a6400` |
| `.reloc` | `0x102af000` | 109,056 B（`0x1a990`） | `0x2a6600` |

> `.text` 占全文件 **79.7%**，`.reloc` 109 KB 说明重定位密集（大量静态对象 + vftable）。
> `.rsrc` 仅 512 B —— **该 DLL 无图标、无对话框、无字符串表**，纯逻辑模块。

### 13.2 导出表：54 个有序导出，仅 20 个是业务 API

`peinfo.py` 解析 `IMAGE_EXPORT_DIRECTORY`：`OrdinalBase=1`，`NumberOfFunctions=54`，`NumberOfNames=54`（全部具名）。

**前 34 个是 CxImage 图像库的 C++ 修饰名导出**（`CxFile` / `CxIOFile` / `CxMemFile` / `CxImage` 的
ctor/dtor/虚函数），与业务无关：

```
ord 1..34: ??0CxFile@@QAE@ABV0@@Z, ??0CxIOFile@@QAE@PAU_iobuf@@@Z,
           ??1CxImage@@UAE@XZ, ??_7CxFile@@6B@ (vftable), ?Open@CxIOFile@@QAE_NPB_W0@Z,
           ?Read@CxIOFile@@UAEIPAXII@Z, ?Write@CxIOFile@@UAEIPBXII@Z, …
```

**后 20 个才是插件 ABI**（`ord 35..54`，地址连续 `0x1002ee70`–`0x1002f170`，每个都是 3–8 条指令的转发桩）：

| ord | 导出名 | VA | 转发目标 | 语义（本轮确认） |
|---:|---|---|---|---|
| 35 | `Barrage` | `0x1002ee70` | `FUN_10072f00` | 弹幕；`FUN_10012b30` 投递 **`0x7f`(127)** 消息 |
| 36 | `ControlRunningBoard` | `0x1002ee90` | `FUN_10074520` | 跑马灯；参数 `0` = 停止，非 0 = 启动并查 `whiteBoard.GetRuning()` |
| 37 | `ElectronicAnswer` | `0x1002eed0` | `FUN_10074930` | 电子答题；投递 **`0x52`(82)** |
| 38 | `ExamNotifyTeacher` | `0x1002ef00` | `FUN_10074bc0` | 考试事件上报；消息码 = **调用方传入的 param_1** |
| 39 | `GetAttention` | `0x1002ef30` | — | **返回 `&DAT_102a8178` 的 `std::mutex` 内部指针**（不是函数，是全局对象访问器） |
| 40 | `Load` | `0x1002ef40` | `FUN_10080230` | **初始化总入口**（见 13.4） |
| 41 | `Message` | `0x1002ef90` | `FUN_10081490` | 收发消息文本（UTF-16LE）；投递 **`0x10`(16)** |
| 42 | `NotifyUpdateAudiostatus` | `0x1002efc0` | `FUN_10083aa0` | 音频状态；投递 **`0x6d`(109)**，带 `param_1` 作参数 |
| 43 | `RequestHandUp` | `0x1002efe0` | `FUN_100877f0` | 举手；投递 **`0x11`(17)** |
| 44 | `RequestSubmitFile` | `0x1002eff0` | `FUN_100878a0` | 请求交文件；投递 **`0x60`(96)** |
| 45 | `RespondSignIn` | `0x1002f010` | `FUN_100879d0` | 签到应答；投递 **`0x0b`(11)** |
| 46 | `ReturnCommandCall` | `0x1002f040` | `FUN_10087ab0` | **命令回调（Student.exe 主用入口）**；投递 **`0x0d`(13)** |
| 47 | `SendFile` | `0x1002f070` | `FUN_10089050` | 发文件；投递 **`0x2f`(47)** |
| 48 | `SendMsgToWebClient` | `0x1002f090` | `FUN_10089270` | 发给内嵌 Web 客户端 |
| 49 | `SendToWeb` | `0x1002f0c0` | `FUN_10089460`→`FUN_100893c0` | 转发到 `StudentLogic.dll!SendToWeb` 的 `GetProcAddress` 链 |
| 50 | `SetUiEx` | `0x1002f0e0` | `FUN_1008a670` | UI 扩展设置 |
| 51 | `SubmitBlock` | `0x1002f110` | `FUN_1008d350` | 提交块数据；投递 **`0x62`(98)**，`param_2` 作参数 |
| 52 | `SubmitErrorCode` | `0x1002f130` | `FUN_1008d410` | 提交错误码；投递 **`0x66`(102)** |
| 53 | `UnLoad` | `0x1002f160` | `FUN_1008f150` | **卸载总入口**（见 13.5） |
| 54 | `WillCompleted` | `0x1002f170` | `FUN_1008ffc0` | 即将完成；投递 **`100`** |

> **ABI 结论**：这 20 个导出全部是 **`__cdecl` 的 C 风格薄转发**，
> 内部统一走 **`FUN_10012b80`/`FUN_10012b30`（消息结构入队）+ `FUN_1001b650`（投递）**
> 的窗口消息机制，最终由 **`FUN_10083d20`（52,907 B，`WM_TIMER` 分派器）** 消费。
> 导出层没有任何业务逻辑，**真正的业务全在 DLL 内部**。

### 13.3 与 `Student.exe` 的对接点（双向确认）

`Student.exe` 侧的 ABI 名字表在 `.rdata 0x58bb64`–`0x58bc90`（`list_strings` 逐条读出）：

```
0x58bb64 RequestSubmitFile   0x58bb78 SubmitBlock        0x58bb84 SubmitErrorCode
0x58bbdc UnLoad              0x58bc00 GetAttention       0x58bc10 Message
0x58bc18 Barrage             0x58bc20 SendToWeb          0x58bc2c ReturnCommandCall
0x58bc40 WillCompleted       0x58bc50 SetUiEx            0x58bc58 RequestHandUp
0x58bc68 ControlRunningBoard 0x58bc7c SendMsgToWebClient 0x58bc90 ExamNotifyTeacher
```

**与 DLL 导出表逐条对应，20 个导出中 `Student.exe` 引用 19 个**
（仅 `Load` 与 `ElectronicAnswer` 走不同路径：`Load` 由 `Student.exe` 隐式依赖触发，
`ElectronicAnswer` 通过 `0x589430`/`0x589444`/`0x592ca0` 三处引用）。

`Student.exe` 的加载器 `FUN_004a7410`（REA 反编译）：

```c
// Student.exe 0x4a7410 —— 真实调用序列
local_20 = FUN_00403dd0("ReturnCommandCall");   // std::string 构造
local_28 = FUN_004084a0(L"StudentLogic.dll");   // LoadLibraryW
FUN_0040c1f0();                                 // 取模块句柄
local_18 = (code *)FUN_0040b7e0();              // GetProcAddress
if (local_18 != NULL) {
    FUN_0040bd80(&stack0x00000004);             // 构造参数
    (*local_18)();                              // 调用 ReturnCommandCall
}
```

> Ghidra 把 `L"StudentLogic.dll"` 之后的常量误渲染成乱码宽字符串
> （`L"䖉诬…"`）—— 这是 Ghidra 对 UTF-16 立即数的已知显示问题，
> `.rdata` 实际字节是 `StudentLogic.dll`（已在 `0x578c20` 独立字符串记录中确认）。

### 13.4 `Load` 导出：初始化全流程（`FUN_10080230`，5,908 B）

反编译按调用顺序还原：

```c
void Load(void) {
    FUN_1003c8a0();                     // ① 初始化配置单例（两次）
    FUN_1003c8a0();
    FUN_100740f0();                     // ② 初始化日志
    uVar1 = FUN_10075cb0();             // ③ 读 LockScreen 状态 → 0x2f4
    SetTimer(NULL, 1, 10, FUN_1008d760);  // ④ 起 10ms 心跳定时器 → 0x3d8
    FUN_10082ad0();                     // ⑤ RPC: {"type":"npd-auto"} → MMPC:9030
    FUN_1003fb30(FUN_100826c0, ...);    // ⑥ 注册回调
    FUN_1007f200();                     // ⑦ 子模块初始化
    // ⑧ 读 "NetworkBroken" 配置
    if (FUN_1007f720() == 0) {          //    未处于断网锁定
        if (*(char*)(this+0x2f4) != 0) {//    LockScreen 开启
            local_31 = FUN_1007d230("NetworkBroken");   // 读 JSON
            FUN_1008ac40();             //    黑屏锁桌面
            log("bLockKeyborad:%d", local_31);
            if (local_31 != 0) {
                *(char*)(this+0x2fb) = 1;
                FUN_1008d200();         //    投递消息
            }
        }
    }
}
```

**关键**：`SetTimer(NULL, 1, 10, FUN_1008d760)` —— 全局 10 ms 心跳，
`FUN_1008d760` 直接转调 **`FUN_10083d20(param_3)`**（`WM_TIMER` 分派器），
所以整个 DLL 是**单线程消息驱动**架构。

### 13.5 `UnLoad` 导出：反初始化（`FUN_1008f150`，3,696 B）

```c
void UnLoad(void) {
    log(...);                            // "StudentLogic::UnLoad"
    *(char*)(this+0x354) = 1;            // 置退出标志
    if (*(this+0x3a0)) { … FUN_100723d0(); *(this+0x3a0)=0; }   // 释放 WebSocket 服务
    if (*(this+0x35c)) { FUN_1003d5b0(); FUN_1003d7e0();        // 关闭 IDP 屏幕通道
                         FUN_100723a0(); *(this+0x35c)=0; }
    if (*(this+0x358)) { … FUN_10082cc0(); FUN_1008fe30();      // 停止 TSpace 通道
                         FUN_100722e0(); *(this+0x358)=0; }
    if (*(this+0x360)) { FUN_10072230(); *(this+0x360)=0; }     // 释放音频
    if (*(this+0x338)) { FUN_10072230(); *(this+0x338)=0; }
    if (*(this+0x33c)) { FUN_10072230(); *(this+0x33c)=0; }
    FUN_1003e160() ×3;                   // 释放 COM / OLE 对象
    FUN_1008f890();
    KillTimer(NULL, *(this+0x3e4)); KillTimer(NULL, *(this+0x3d8));  // 杀掉 11 个定时器
    KillTimer(NULL, *(this+0x3f8)); KillTimer(NULL, *(this+0x3fc));
    KillTimer(NULL, *(this+0x400)); KillTimer(NULL, *(this+0x3f0));
    KillTimer(NULL, *(this+0x3f4)); KillTimer(NULL, *(this+0x3dc));
    KillTimer(NULL, *(this+0x3e0)); KillTimer(NULL, 1000);
    KillTimer(NULL, *(this+0x3ec));
    *(this+0x2b0)=1; *(this+0x2a0)=1; *(this+0x2a8)=1;          // 3 个状态位
    FUN_1008f0e0();
}
```

**对象字段偏移表**（从 `Load`/`UnLoad`/`FUN_10083d20` 交叉还原）：

| 偏移 | 类型 | 含义 |
|---|---|---|
| `+0x2a0` / `+0x2a8` / `+0x2b0` | `char` | 退出/清理状态位 |
| `+0x2f4` | `char` | **LockScreen** 状态（`FUN_10075cb0` 返回） |
| `+0x2f9` | `char` | 网络就绪标志（`FUN_10081490` 检查） |
| `+0x2fa` | `char` | 未定（`UnLoad` 分支条件） |
| `+0x2fb` | `char` | **键盘锁定**状态（`bLockKeyborad`） |
| `+0x300` | `std::function<void()>` | 回调槽 |
| `+0x338` / `+0x33c` | `ptr` | 音频/视频对象 |
| `+0x354` | `char` | **UnLoad 已执行** 标志 |
| `+0x358` | `ptr` | **TSpace 通道**对象 |
| `+0x35c` | `ptr` | **IDP 屏幕通道**（`IdpScreenClient`） |
| `+0x360` | `ptr` | **WebSocket 服务**（`EnableWebSocket`） |
| `+0x3a0` | `ptr` | WebSocket 服务（备用槽） |
| `+0x3d8` | `UINT_PTR` | 心跳定时器（10 ms） |
| `+0x3dc`…`+0x400`, `+1000` | `UINT_PTR` | 其余 10 个定时器 |
| `+0x438` | `char` | 远程控制状态（`FUN_100756d0` 置 1） |
| `+0x43c` | `std::string` | 远程控制目标 |
| `+0x560`–`+0x56c` | `int`×4 | **区域广播矩形** `left/top/width/height` |
| `+0x5c4` | `int` | 广播通道索引 |

### 13.6 `GetAttention` 是全局互斥锁，不是函数

```c
void GetAttention(void) {
    std::_Mutex_base::_Mymtx((_Mutex_base *)&DAT_102a8178);   // 返回 mutex 内部指针
}
```

**这是 Ghidra 的误判**：`DAT_102a8178` 是全局 `std::mutex` 对象，
`_Mymtx` 是 MSVC STL 的 `mutex::_Mymtx()` 访问器（返回 `_Mtx_internal_imp_t*`）。
导出它的用途是让宿主（`Student.exe`）能**拿到 DLL 内部的全局锁**做跨模块同步。

### 13.7 初始化与 DllMain 特征

| 符号 | 地址 | 说明 |
|---|---|---|
| `entry` | `0x1020fdf3` | 导出表登记的入口 |
| `dllmain_raw` | `0x1020fdbf` | 原始 `DllMain` |
| `dllmain_dispatch` | `0x1020fcb9` | `__scrt_dllmain` 包装（`switch(reason)` 处理 `PROCESS_ATTACH`/`THREAD_ATTACH`/…） |
| `dllmain_crt_dispatch` | `0x1020facf` | CRT 初始化分派 |
| `tls_callback_0` | `0x101fadc0` | **TLS 回调**（在 `DllMain` 之前运行） |
| `_initterm` / `_initterm_e` | — | 静态构造器表遍历 |
| `dynamic_initializer_for_'STATIC_CREATOR'` ×34 | `0x100018f0`–`0x100021c0` | **34 个静态对象构造器**（全局单例） |

> `dllmain_dispatch` 的反编译显示它按 `fdwReason` 分派 6 个分支（`case 0/1/2/3/4/…`），
> 对应 MSVC 的 `__scrt_dllmain_exception_filter` + `__scrt_dllmain_after_initialize_c` 等。

### 13.8 依赖组件（导入表，26 个 DLL）

`peinfo.py` 解析 `IMAGE_IMPORT_DESCRIPTOR`：

| DLL | 函数数 | 关键导入 |
|---|---:|---|
| `KERNEL32.dll` | 124 | `CreateProcessA/W`、`TerminateProcess`、`OpenProcess`、`CreateToolhelp32Snapshot`、`DeviceIoControl`、`SetLocalTime`、`CreateFileMappingW`、`QueueUserAPC` |
| `USER32.dll` | 26 | **`SetWindowsHookExW`**、**`SetThreadDesktop`**、**`OpenInputDesktop`**、**`SwitchDesktop`**、**`CloseDesktop`**、`keybd_event`、`mouse_event`、`SendNotifyMessageW`、`EnumDisplaySettingsW` |
| `GDI32.dll` | 12 | `BitBlt`、`CreateDCW`、`CreateCompatibleBitmap`、`GetDIBits`（**屏幕抓取**） |
| `ADVAPI32.dll` | 12 | `CryptGenRandom`、`CryptAcquireContextA`、`RegSetValueExA`、`OpenProcessToken` |
| `SHELL32.dll` | 3 | `SHGetFolderPathW`、`SHCreateDirectoryExW`、`SHCreateItemFromParsingName` |
| `ole32.dll` | 5 | `CoInitialize`、`CoCreateInstance`、`CreateStreamOnHGlobal`、`CreateBindCtx` |
| `OLEAUT32.dll` | 8 | ordinal `#2 #6 #8 #9 #12 #200 #201 #202` |
| `MSVCP140.dll` | 200 | C++ 标准库 |
| **`MmcImplBase.dll`** | 11 | `OE_EvCreateEvent`、`OE_EvWaitEventMessge`、`OE_EvSendEventMessge`、`OE_EvResetEvent`、`OE_EvCloseEvent`、`OE_CreateLock`、`OE_DeleteLock`、`OE_Sleep`、`OE_DeleteFile`、`OE_DeleteFile64`、`OE_IsFileExist` |
| **`WS2_32.dll`** | 34 | `WSASocketW`、`WSASend`、**`WSARecvFrom`**、`WSAIoctl`、`inet_pton`、`inet_ntop`、`WSAAddressToStringW`、ordinal `#1 #2 #3 #4 #6 #7 #8 #9 #10 #11 #12 #13 #14 #15 #17 #18 #20 #21 #22 #23 #111 #112 #115 #116 #151` |
| `MSWSOCK.dll` | 2 | **`AcceptEx`**、`GetAcceptExSockaddrs`（高性能 TCP 服务端） |
| **`IPHLPAPI.DLL`** | 2 | `GetAdaptersAddresses`、`GetAdaptersInfo`（**网卡枚举**） |
| **`libcurl.dll`** | 5 | `curl_easy_init/setopt/perform/cleanup`、`curl_slist_append` |
| `gdiplus.dll` | 18 | `GdipLoadImageFromStream`、`GdipSaveImageToStream`、`GdipBitmapLockBits`… |
| `avcodec-57.dll` | 2 | `avpicture_fill`、`avpicture_get_size` |
| `avutil-55.dll` | 2 | `av_frame_alloc`、`av_free` |
| `swscale-4.dll` | 3 | `sws_getContext`、`sws_scale`、`sws_freeContext` |
| `VCRUNTIME140.dll` | 19 | 异常/RTTI |
| `api-ms-win-crt-*` | 7 组 73 | CRT |

**与 `Student.exe` 的关键差异**：

| 能力 | `Student.exe` | **`StudentLogic.dll`** |
|---|---|---|
| `SetWindowsHookExW` | ❌ | ✅ **有** |
| `SetThreadDesktop` / `SwitchDesktop` / `OpenInputDesktop` / `CloseDesktop` | ❌ | ✅ **全部有** |
| `WSARecvFrom`（UDP 收） | ❌ | ✅ |
| `AcceptEx`（IOCP 服务端） | ❌ | ✅ |
| `IPHLPAPI` 网卡枚举 | ❌（在 MultiClient 里） | ✅ **有** |
| `CryptGenRandom` | ❌ | ✅ |
| 直连 `libcurl` | ❌ | ✅ |

> **这推翻了早期结论**：`Student.exe` 里没有桌面切换 API，
> 但 **`StudentLogic.dll` 有完整的 `CreateDesktop`/`SwitchDesktop`/`SetThreadDesktop` 能力**。
> 学生端的"独立桌面"能力在 DLL 内，不在 exe 内。

### 13.9 导入缺失项（与 `Student.exe` 对照）

`StudentLogic.dll` **没有**导入：`WinExec`、`ShellExecuteW`、`CreateRemoteThread`、
`WriteProcessMemory`、`RegCreateKeyExW`（有 `RegSetValueExA`）、`MiniDumpWriteDump`。
→ 进程启动由 `Student.exe` 负责，DLL 只做 `CreateProcessA/W`。

### 13.10 内部类结构（RTTI 恢复）

REA 从 vftable 赋值语句（`*in_ECX = Xxx::vftable`）恢复了以下**应用自定义类**：

| 类名 | 构造器 | 基类 / 语义 |
|---|---|---|
| `IpAcqureInterface` | `0x10015bb0` | 抽象基类（IP 获取接口） |
| `MultiCastReciever` | `0x10015c70` | `: IpAcqureInterface` —— **组播接收器** |
| `RequestFromChannelRegister` | `0x10015ca0` | `: IpAcqureInterface` —— **从频道注册服务取 IP** |
| `ConfigRemoteIp` | `0x100159d0` | `: IpAcqureInterface` —— **从配置取远程 IP** |
| `NetWorkEvent` | `0x10067880` | 网络事件源（`Concurrency::ISource` 风格） |
| `IdpScreenClient` | `0x100653b0` / `0x1006e3b0` | **IDP 屏幕客户端**（含 lambda `DealSendLogic`） |
| `EnableWebSocket` | `0x100f7e30` | **WebSocket 服务端**（含 lambda `CreateWebConnect`） |
| `CurlImpl` | `0x1001d780` | libcurl 封装（`CurlImpl::PostData`） |
| `StudentImplDefines::Command` | `0x1002e340` | **`boost::signals2::signal<void(Command)>`** —— 命令信号 |
| `VeriyReceiver` | `0x1006c160` | 校验接收器（`VeriySenderCast` 对端） |
| `CMainLogic` | — | **仅在 `MainLogic.dll`**（教师端），不在本 DLL |

**工厂函数 `FUN_1001b890`**（2,305 B）按字符串选择实现：

```c
undefined4 FUN_1001b890(void) {
    if (strcmp(arg, "ConfigRemoteIp")        == 0) return new ConfigRemoteIp();
    if (strcmp(arg, <DAT_10234bf4>)          == 0) return new MultiCastReciever();
    if (strcmp(arg, "ChannelRegisterServer") == 0) return new RequestFromChannelRegister();
    ...
}
```

→ **IP 获取策略是三选一的策略模式**，由配置项决定。

### 13.11 线程模型

| 线程名（字符串） | 地址 | 语义 |
|---|---|---|
| `StudentLogic::InitIdpThread` | `0x1007e6d0` | 初始化 IDP 线程 |
| `StudentLogic::HandleIdpMsgThread` | （字符串存在于 `.rdata`，函数内联） | IDP 消息处理 |
| `StudentLogic::IdpRecordSoundThread` | （同上） | IDP 录音 |
| `StudentLogic::MultiClient_InitWebSocketServer` | `0x10082110` | **建 WebSocket 服务** |
| `StudentLogic::MultiClient_GetMsgs` | （同上） | 从 MultiClient 拉消息 |
| `StudentLogic::MultiClient_Data_Handle` | （同上） | 处理 MultiClient 数据 |
| `StudentLogic::CloseOnlineFunc` | （同上） | 关闭在线功能 |
| `ReadMemoryThread thread exit` | — | 读内存线程（屏幕抓取） |
| `Notify idp exit` | — | IDP 退出通知 |

**消息泵 `FUN_10081960`**（529 B）：

```c
void FUN_10081960(void) {
    DAT_102a8684 = SetWindowsHookExW(0x0e, FUN_10080190, GetModuleHandleW(NULL), 0);  // WH_GETMESSAGE
    while (DAT_1028d0ec == 0) {
        if (!PeekMessageA(&msg, NULL, 0, 0, PM_REMOVE)) Sleep(1);
        else { TranslateMessage(&msg); DispatchMessageW(&msg); }
    }
    UnhookWindowsHookEx(DAT_102a8684);
}
```

> **`SetWindowsHookExW(0x0e, …)` = `WH_GETMESSAGE` 全局消息钩子**，
> 挂在自己进程的 GUI 线程上以捕获消息队列。这是该 DLL 唯一的钩子使用，
> **不是** `WH_KEYBOARD_LL`/`WH_MOUSE_LL`（无键盘记录能力）。

### 13.12 定时器分派器 `FUN_10083d20`（52,907 B）

10 个定时器 ID 槽位（`+0x3d8/0x3dc/0x3e0/0x3e4/0x3ec/0x3f0/0x3f4/0x3f8/0x3fc/0x400`）
全部与 `param_1` 比较后进入不同分支：

| 槽位 | 语义 |
|---|---|
| `+0x3d8` | **10 ms 心跳**（`Load` 里 `SetTimer(NULL,1,10,FUN_1008d760)`）→ 调 `FUN_1002f290`/`FUN_10076160`/`FUN_10044420` |
| `+0x3f4` | **断网锁定轮询** → `FUN_1008f730` + 读 `DAT_102390fc` + `FUN_1008ac40`（黑屏）+ `FUN_1008d200`（投递） |
| `+0x3f0` | **`lockConfig.json` 轮询** → `FUN_1007c650`（读锁配置）+ `FUN_10089f00`（读 `BlackSlient.json`） |
| `+0x3dc`/`0x3e0`/`0x3e4` | 其余状态轮询（逐槽位未定） |
| `+0x3ec`/`0x3f8`/`0x3fc`/`0x400` | 同上 |

### 13.13 `SendToWeb` 的 GetProcAddress 链

```c
void FUN_100893c0(param_1) {
    std::string s = "SendToWeb";
    HMODULE h = FUN_100136c0(L"StudentLogic.dll");   // GetModuleHandleW("StudentLogic.dll")
    FUN_1007c500();
    code *f = (code *)FUN_10053060();                // GetProcAddress(h, s)
    if (f) f(param_1);
}
```

> 这是 **DLL 内部对自身导出做 `GetProcAddress` 的自反调用**，
> 用途是让内嵌的 Web 页面（通过 `SendMsgToWebClient`）能回调 `SendToWeb` 导出。

### 13.14 与 `Student.exe` 的职责划分（结论）

| 层 | `Student.exe`（2.16 MB） | `StudentLogic.dll`（2.89 MB） |
|---|---|---|
| UI | DuiLib + MFC 窗口、皮肤、登录框 | 无窗口（仅消息泵 + 钩子） |
| 配置 | `user.conf`/`student.conf`/`skin\core.conf` | `lockConfig.json`/`NetWorkBroken.json`/`BlackSlient.json` |
| 与 MultiClient 的 RPC | ✅ 6 条命令（§8） | ✅ **13 条命令，2 个端口**（§13.15） |
| 教师消息分派 | `FUN_004967c0`，27 个数字码 | **`FUN_10076160`，62 个数字码**（§13.16，REA 复核） |
| 屏幕抓取 | ❌ | ✅ GDI32 `BitBlt`/`GetDIBits` |
| 桌面切换 | ❌ | ✅ `CreateDesktop`/`SwitchDesktop`/`SetThreadDesktop` |
| 键盘/鼠标注入 | ❌ | ✅ `keybd_event`/`mouse_event`/`SendNotifyMessageW` |
| 全局消息钩子 | ❌ | ✅ `SetWindowsHookExW(WH_GETMESSAGE)` |
| 组播收发 | ❌（在 MultiClient） | ✅ `WSARecvFrom` + `IPHLPAPI` |
| WebSocket 服务 | ❌ | ✅ `EnableWebSocket` + `AcceptEx` |
| HTTP 客户端 | ✅ 3 个 URL | ✅ libcurl |
| 加密 | CryptoPP 3DES-EDE2 | CryptoPP 完整套件（RSA/DSA/ElGamal/BaseN/SHA） |
| 进程控制 | ✅ `CreateProcess`/`TerminateProcess` | ✅ `CreateProcessA/W`（无 `WinExec`） |

**结论：`Student.exe` 是外壳，`StudentLogic.dll` 是引擎。**
早期报告"学生端只有 12,090 个函数"低估了 20,562 个 —— **学生端真实规模是 32,652 个函数**。

### 13.15 `StudentLogic.dll` 自己的本地 RPC：13 条命令 / 2 个端口

> **这是本轮新发现，早期报告完全遗漏。**
> DLL 内部**也**向 `127.0.0.1` 发 JSON 命令，但用的是 **两个**端口：
> **9030（`0x2346`，`MMPC.exe` 系统控制服务）** 和 **8045（`0x1f6d`，`LissHelper.exe` LISS 策略服务）**。
>
> （后补修正：早期版本误把两者都归给 `MultiClient.exe`；实际监听方已由 MMPC / LissHelper 逆向确证。）

**证据方法**：全库扫描 `0x2346` / `0x1f6d` 立即数 → 13 个发送函数；
命令名从 `.data 0x1023ed00`–`0x1023ee80` 的字符串表逐字节读出（`read_bytes`）。

**完整 RPC 表**：

| # | 发送函数 | 端口 | 命令（`type` 值） | 附加字段 | 语义 |
|---:|---|---|---|---|---|
| 1 | `FUN_10082ad0` | **9030** | `npd-auto` | — | 自动网络策略（与 `Student.exe` 同名命令） |
| 2 | `FUN_100831b0` | **9030** | `set-teaAndStu-ip` | `teaIp`、`stuIp` | 设置教师/学生 IP |
| 3 | `FUN_10083310` | **9030** | `set-time` | `time` | **校时**（`Student.exe` 里也有，见 §11） |
| 4 | `FUN_100835d0` | **9030** | `start-multiclient` | — | 启动 MultiClient |
| 5 | `FUN_10083bb0` | **9030** | `desktop-type` | `assist`、`desktop` | **桌面类型切换**（协助/独立桌面） |
| 6 | `FUN_1007be60` | **9030** | `terminal-mac` | — | 上报终端 MAC |
| 7 | `FUN_1007d530` | **9030** | `terminal-mac` | — | 上报终端 MAC（第二调用点） |
| 8 | `FUN_100732c0` | **8045** | `can-broadcast` | — | 查询是否允许广播 |
| 9 | `FUN_10082ba0` | **8045** | `check-liss-sdk` | — | 查询 LISS SDK 可用性 |
| 10 | `FUN_10083060` | **8045** | `send-broadcast-type` | `broadcasttype`、`start` | **设置广播类型**（`pmgb`/`qygb`/`xsys`/`ykzb`…） |
| 11 | `FUN_10083430` | **8045** | `start-lissNet` | `ip`、`mac`、`filepath` | 启动 LISS 网络过滤（带关键字文件路径） |
| 12 | `FUN_100836a0` | **8045** | `stop-device-control` | `stopprocess`、`stopdevice`、`stopnetwork`、`stopnetworktraffic` | **停止设备管控**（4 个子开关） |
| 13 | `FUN_100838a0` | **8045** | `support-use-device-control` | `process`、`device`、`network`、`networktraffic` | **启动设备管控**（4 个子开关） |

**`.data` 字符串表原文**（`read_bytes 0x1023ed00`，偏移 → 内容）：

```
0x1023ed00 'st'                      0x1023ed04 'desktop'
0x1023ed0c 'set-teaAndStu-ip'        0x1023ed20 'teaIp'
0x1023ed28 'stuIp'                   0x1023ed30 'start-multiclient'
0x1023ed44 'set-time'                0x1023ed50 'time'
0x1023ed58 'send-broadcast-type'     0x1023ed6c 'broadcasttype'
0x1023ed7c 'start'                   0x1023ed84 'start-lissNet'
0x1023ed94 'mac'                     0x1023ed98 'filepath'
0x1023eda4 'desktop-type'            0x1023edb4 'terminal-mac'
0x1023edc4 'can-broadcast'           0x1023edd4 'support-use-device-control'
0x1023edf0 'networktraffic'          0x1023ee00 'network'
0x1023ee08 'device'                  0x1023ee10 'process'
0x1023ee18 'check-liss-sdk'          0x1023ee28 'stop-device-control'
0x1023ee3c 'stopnetworktraffic'      0x1023ee50 'stopnetwork'
0x1023ee5c 'stopdevice'              0x1023ee68 'stopprocess'
```

> **8045 端口的归属（已闭合）**：`MultiClient.exe` 内嵌 `0x1f6d` 立即数 ×2
> （`FUN_00415a30` = `can-broadcast` 发送者、`FUN_00418d80` = `send-broadcast-type` 发送者），
> 两者都是**发送端**，目标 `127.0.0.1`。
>
> 监听方已由后续轮次确证为 **`LissHelper.exe`**，且 **8045 是 UDP 不是 TCP**：
> 它 `bind [::]:8045`（`0x409be6 push 0x1f6d` → `htons` → `bind`），
> 导入表中**没有** `listen`/`accept`/`connect`；请求为裸 JSON、响应为纯文本 `success`/`failed`。
> 完整逆向见 [`../others/03_LISSHELPER_REVERSE.md`](../others/03_LISSHELPER_REVERSE.md)。
> 因此本节的 `FUN_1008e960(port, json)` 在传 `0x1f6d` 时发出的是 **UDP 数据报**（与 9030 的 TCP 语义不同）。

**RPC 传输实现**（`FUN_1008e960`，7,602 B）：

```c
void FUN_1008e960(short port, char *json) {
    int proto = GetConfigInt("IpProto");
    if (proto == 6) {
        if (json == "127.0.0.1") json = "::1";
        sa6.sin6_family = 0x17;              // AF_INET6
        sa6.sin6_port   = htons(port);
        inet_pton(AF_INET6, json, &sa6.sin6_addr);
        s = socket(AF_INET6, SOCK_STREAM, 0);
    } else {
        sa4.sin_family = 2;                  // AF_INET
        sa4.sin_port   = htons(port);
        sa4.sin_addr   = inet_addr(json);
        s = socket(AF_INET, SOCK_STREAM, 0);
    }
    if (s == INVALID_SOCKET) throw "socket INVALID_SOCKET";
    connect(s, …);
    send(s, json, len, 0);
    Sleep(10);
    closesocket(s);
}
```

> 与 `Student.exe` 的 `FUN_004ac470` **完全同构**（同样的 IPv4/IPv6 分支、同样的
> `IpProto` 配置键、同样的 `Sleep(10)`、同样的 `"socket INVALID_SOCKET"` 异常）。
> 说明两端共享同一份网络工具代码（源码级复用，非二进制复用）。

### 13.16 教师消息总调度器 `FUN_10076160`（110,626 B，291 个基本块）

> **这是 `StudentLogic.dll` 的核心。** 它是从教师端接收的所有消息的
> **唯一分派入口**，签名 `void FUN_10076160(int *param_1, int param_2)`
> （`param_1` = 消息缓冲区，`param_2` = 长度），
> 内部用 `iStack_3e51c`（从缓冲区解析出的消息码）做 **62 路 if-else 链**（REA 复核：`FUN_10076160` 伪码 110 626 code units，62 个唯一 cmd 比较，evidence `ev_63d6e7d9…`，parent `ev_317d318c…`）。

**62 个消息码**（REA 全量提取；伪码统计 62 个唯一 `cmd ==` 比较）：

```
0x0a 0x0b 0x0c 0x0d 0x10 0x13 0x15 0x17 0x18 0x19 0x1a 0x1b 0x1c
0x27 0x28 0x29 0x2d 0x2f 0x32 0x33 0x34 0x35 0x36 0x37 0x3a 0x3b
0x43 0x4d 0x4e 0x4f 0x51 0x52 0x56 0x57 0x59 0x5c 0x5f 0x61 0x63
0x65 0x67 0x68 0x69 0x6a 0x6d 0x6e 0x6f 0x70 0x71 0x72 0x73 0x74
0x75 0x77 0x78 0x79 0x7a 0x7b 0x7d 0x80 0x1f4
```

**已确认语义的分支**（按分支体特征 + 字符串 + 调用目标还原）：

| 码 | 十进制 | 分支特征 | 语义 |
|---|---:|---|---|
| `0x0a` | 10 | `memcpy` 到 `local_83c`（256 B）后 `FUN_1006f890` 转发 | **文本消息**（短，≤256 B） |
| `0x0b` | 11 | `FUN_10080740` + `FUN_10089a60` | 签到相关 |
| `0x0c` | 12 | `FUN_1008ac40`（**黑屏**）+ `FUN_10054a30` + `FUN_10086800` | **黑屏肃静**（`skin/StuLockWnd.xml` 的 `<Label name="LabelText" text="黑屏肃静">` 直接佐证） |
| `0x0d` | 13 | 空分支（`return`） | 占位/保留 |
| `0x10` | 16 | `memcpy` 到 `auStack_15664`（**20,480 B**）后转发 | **文本消息 / 收发消息**（UTF-16LE，≤20 KB 缓冲） |
| `0x13` | 19 | 字符串 **`xueshengyanshi_teacher`** + `FUN_1008b4d0` + `FUN_1008bca0` | **学生演示（教师观看）** |
| `0x15` | 21 | `FUN_101fc710`/`FUN_101fd440`/`FUN_102017b0` JSON 构造 | JSON 下发 |
| `0x17` | 23 | `memcpy` 到 `local_105c`（520 B） | 中消息（≤520 B） |
| `0x18` | 24 | `memcpy` 到 `local_6664`（**4,096 B**） | 大消息 |
| `0x19` | 25 | `FUN_10013040` + `FUN_10017760` + `FUN_1001a7c0` + `FUN_1002b150` + `FUN_10076020` + `FUN_100877b0` | **分配/分组**（`Assign` 对端） |
| `0x1a` | 26 | `memcpy` 到 `local_4e64`（2,048 B） | 中消息 |
| `0x1b` | 27 | `memcpy` 到 `local_5664`（2,048 B） | 中消息 |
| `0x1c` | 28 | `memcpy` 到 `local_2e64`（2,048 B） | 中消息 |
| `0x27`/`0x28`/`0x29` | 39/40/41 | — | 远程命令子类型（对端 `SetRemoteCommand`） |
| `0x2d` | 45 | 50 次调用，含 `FUN_1003f980`/`FUN_1003fb60`/`FUN_10043e30`/`FUN_100444f0` | **最复杂分支**（`SendKeyParams` 对端，含端口/质量配置） |
| `0x2f` | 47 | `FUN_1003cb40` + `FUN_10010210` | **发文件**（`SendFile`） |
| `0x32` | 50 | `FUN_1003cb40` | **开始考试** |
| `0x33` | 51 | `FUN_1003cb40` | **暂停考试** |
| `0x34` | 52 | `FUN_1003cb40` | **继续考试** |
| `0x35` | 53 | **`FindWindowW(NULL, L"收取试卷")` + `SendMessageW(hwnd, 0x4a, 0x271a, &buf)`** | **结束考试**（弹出"收取试卷"对话框） |
| `0x36` | 54 | `FUN_1003cb40` | **标准考试** |
| `0x37` | 55 | `memcpy` 后 `FUN_1003cb40` | 考试相关数据 |
| `0x3a` | 58 | `memcpy` 后 `FUN_1003cb40` | **延长考试时间** |
| `0x3b` | 59 | `FUN_1003cb40` | **重发试卷** |
| `0x43` | 67 | `FUN_1003cb40` | **教师端关闭**（`TcClose`） |
| `0x4d` | 77 | `FUN_1003cb40` + `FUN_10010210` | **设置时间服务器** |
| `0x4e` | 78 | `FUN_1003cb40` | **考试文件传输开始** |
| `0x4f` | 79 | `FUN_1003cb40` | **考试文件传输结束** |
| `0x51` | 81 | `FUN_100136c0` + `FUN_1006f890` | **音乐播放**（`StartMusical`） |
| `0x52` | 82 | `memcpy` 到 `local_4664`（4,096 B）+ `FUN_1006f890` | **电子答题** |
| `0x56` | 86 | 14 次调用：`FUN_10073d80`/`FUN_10089720`/`FUN_100899d0`/`FUN_10089cf0`/`FUN_1008c670`/`FUN_1008c770`/`FUN_1008c8d0` | **批量设备/网络操作** |
| `0x57` | 87 | `FUN_10012b30`+`FUN_100174d0`+`FUN_1001b650`（**自投递消息**）+ `FUN_1005c020`+`FUN_10074600`+`FUN_1007cb20`+`FUN_1007f820` | **文件路径类**（去尾 `\`） |
| `0x59` | 89 | `FUN_10014a30`+`FUN_100180a0`+`FUN_10029590` | **教师缩略图请求**（f1=边长；工作线程生成 JPEG 回 0x2b） |
| `0x5c` | 92 | `FUN_10080820` | **教师身份请求**（学生回 cmd 0x06 登录帧） |
| `0x5f` | 95 | `FUN_100678f0`+`FUN_10076020`+**`FUN_10088360`（`LockScreen`）**+`FUN_100a22c0` | **断网后锁定** |
| `0x61` | 97 | `FUN_100136c0`+`FUN_1006f890` | **接受文件提交请求** |
| `0x63` | 99 | `FUN_1003cb40`+`FUN_10010210` | — |
| `0x65` | 101 | `FUN_100136c0`+`FUN_1006f890` | **完成**（`Completed`） |
| `0x67` | 103 | `FUN_1003cb40` | **自动提交文件** |
| `0x68` | 104 | 19 次调用（同 `0x19` 家族） | 分组/分配 |
| `0x69` | 105 | `FUN_100136c0`+`FUN_1006f890` | — |
| `0x6a` | 106 | `FUN_100136c0`+`FUN_1006f890` | **接收文件失败** |
| `0x6d` | 109 | **最大分支（507 行）**：`udpSingle` + `FUN_100445d0`+`FUN_100735c0`+`FUN_1007c3e0`+`FUN_1007d2f0`+`FUN_10083aa0` | **音频对讲切换**（`PERMITTALK`/`AUTOTALK`/`LIMITTALK`/`EXITAUDIOTALK`） |
| `0x6e` | 110 | `udpSingle` + `FUN_10087d40`（`AudioRecordSender.exe`） | **录音开始** |
| `0x6f` | 111 | `FUN_1003cb40` | **发送固定位置** |
| `0x70` | 112 | `FUN_1006f890`+`FUN_1007fa80`+`FUN_100a97e0` | **键盘锁定**（`SetKeyBoardLock`） |
| `0x71` | 113 | `FUN_1003cb40`+`FUN_10010210` | **打开白板** |
| `0x72` | 114 | `FUN_1003cb40`+`FUN_10010210` | **发送图片文件** |
| `0x73` | 115 | `FUN_1003cb40`+`FUN_10010210` | **发布排行榜** |
| `0x74` | 116 | `FUN_1003cb40`+`FUN_10010210` | **奖励红花** |
| `0x75` | 117 | `udpSingle` + `FUN_1008c210` + `FUN_1008c6e0` | **录音停止** |
| `0x77` | **119** | `FUN_1003cb40`；**翻转 `p_Stack_3e518[0x340]`**；`FUN_1008d200` 投递 | **暂停考试**（切换暂停位 + 投递） |
| `0x78` | **120** | `FUN_1003cb40` + `FUN_1008d200`；**清 `p_Stack_3e518[0x340] = 0`** | **结束考试**（清暂停位） |
| `0x79` | **121** | `FUN_1003cb40` | 考试相关（无副作用） |
| `0x7a` | **122** | `memcpy` 后 `FUN_1003cb40` | **延长考试** |
| `0x7b` | 123 | `FUN_100136c0`+`FUN_1006f890` | **远程监视**（`RemoteWatch`） |
| `0x7d` | 125 | 95 行（最大分支之一） | 未定（复合操作） |
| `0x80` | 128 | 20 次调用：`FUN_1002d380`+`FUN_1006f7d0`+`FUN_10072b80`+`FUN_10082cc0`+`FUN_10089830`+`FUN_100a0040`+`FUN_100aacc0` | **TSpace 桌面切换**（含 `NetTeachingBlackDesktop`） |
| `0x1f4` | **500** | `FUN_1003cb40`+`FUN_1008e6c0`（**RPC 发送**） | **保留/扩展码**（500 = 0x1F4，非 8 位协议码） |

**与 `Student.exe` 的 `FUN_004967c0` 对照**（27 码 vs 62 码）：

| 关系 | 码 |
|---|---|
| **两端都有**（23 个） | `0x19 0x2f 0x32 0x33 0x34 0x35 0x36 0x3a 0x3b 0x43 0x4d 0x4e 0x4f 0x67 0x6f 0x72 0x73 0x74 0x77 0x78 0x79 0x7a 0x7d` |
| **仅 `Student.exe`**（2 个） | `0x4a`(74, `disconnted`)、`0x5b`(91, `connected`) |
| **仅 `StudentLogic.dll`**（35 个，原按 58 统计） | 其余全部 |

> **架构含义**：`Student.exe` 的调度器处理**连接生命周期**（`connected`/`disconnted`）
> 和少量考试码；`StudentLogic.dll` 的调度器处理**全部业务指令**（62 码）。
> 两者是**分层**关系，不是重复实现。

### 13.17 `FUN_10076160` 的分支模式（统一的 3 种形态）

**形态 A：短消息转发**（8 个分支）
```c
} else if (iStack_3e51c == 0x18) {
    memset(local_6664, 0, 0x1000);
    memcpy(local_6664, (void*)((int)param_1 + sStack_3e508 + 0x10),
           (param_2 - 0x10) - sStack_3e508);
    FUN_100136c0();          // 构造 wstring
    FUN_1006f890();          // 转发
}
```

**形态 B：考试命令**（12 个分支）
```c
} else if (iStack_3e51c == 0x35) {
    FUN_101fc820(); FUN_101fc7e0(); FUN_101fd440(); FUN_101fcd80();  // 建 JSON
    FUN_101fcc80(); FUN_102017b0();                                   // 取字符串
    uStack_3e74c = FUN_10021c30();                                    // 取宽字符
    uStack_3e750 = strlen(...);
    HWND h = FindWindowW(NULL, L"收取试卷");
    SendMessageW(h, 0x4a, 0x271a, (LPARAM)&uStack_3e754);             // 通知对话框
}
```

**形态 C：状态位翻转**（`0x77`/`0x78`）
```c
} else if (iStack_3e51c == 0x77) {
    FUN_1003cb40();
    uStack_3e590 = (p_Stack_3e518[0x340] == 0);      // 记旧值
    p_Stack_3e518[0x340] = !p_Stack_3e518[0x340];    // 翻转暂停位
    // 按新值构造不同 JSON 并投递
    FUN_1008d200();
}
```

### 13.18 参数缓冲区协议（`FUN_10076160` 的入参布局）

```c
void FUN_10076160(int *param_1, int param_2) {
    // 头部解析（从汇编 0x10076197 起）
    iStack_3e51c = param_1[0];      // ← 消息码（62 路分派依据）
    sStack_3e508 = param_1[1];      // ← 头部长度 / 数据偏移
    // 后续字段从 param_1[2..] 起
    …
}
```

**消息缓冲区布局**：

| 偏移 | 字段 | 说明 |
|---|---|---|
| `+0x00` | `uint32 msg_code` | 消息码（§13.16 的 62 个值） |
| `+0x04` | `uint32 header_len` | 头部长度（后续 payload 从此偏移开始） |
| `+0x08` | `…` | 其他头字段 |
| `+0x10` | `payload` | 实际数据（`memcpy(..., param_1 + 4, sStack_3e508)` 或 `+ header_len + 0x10`） |

**两种 payload 取法**（在分支中交替出现，说明协议有两种版本）：

```c
memcpy(dst, param_1 + 4, sStack_3e508);                              // 变体 1：从 +0x10 起
memcpy(dst, (void*)((int)param_1 + sStack_3e508 + 0x10),
       (param_2 - 0x10) - sStack_3e508);                             // 变体 2：跳过 header_len
```

### 13.19 `StudentLogic.dll` 的独立功能模块清单

| 模块 | 入口函数 | 字符串证据 |
|---|---|---|
| **TspaceDataHandle**（TSpace 数据总处理） | `FUN_1008d7a0`（35 个字符串） | `TspaceDataHandle type[%s]`、`ScreenShot`、`ScreenRender`、`Barrage`、`ReferenceBarrage`、`TopBarrage`、`LocalStuInfo`、`TSpaceConnected`、`DisabledAudioDevice`、`EnabledAudioDevice`、`AudioRecordSenderPause`、`OpenMirco`、`CloseMirco` |
| **教师消息总调度** | `FUN_10076160`（62 码，REA 复核） | §13.16 |
| **多播校验接收** | `FUN_10067130`（4,042 B） | `multicast`、`assist_ip`、`fileTransferPort`、`local_time`、`controller_port`、`waitseconds`、`general_education`、`ScreenUdpVerityPort`、`TransferType` |
| **UDP 校验接收器** | `FUN_10067ee0`（2,836 B） | `[Veriy]multicast ip:%s,port:%d` |
| **WebSocket 服务端** | `FUN_10082110` + `FUN_100e7330` | `Build WebSocket Server port:%d`、`StudentLogic::MultiClient_InitWebSocketServer`、`WebSocketServer error:%s`、`MircoWebSocket error:%s` |
| **IDP 屏幕客户端** | `FUN_100653b0` / `FUN_1006e3b0` | `IdpScreenClient::DealSendLogic::<lambda_…>`、`[%d] websocket connected`、`[%d] LocalIp:%s` |
| **LISS SDK 封装** | `FUN_100a0f50`（2,228 B） | 7 个 `LISS_SDK_*` 导出 + `LISSClientSDK.dll` |
| **设备管控** | `FUN_100812d0` / `FUN_1008ca10` / `FUN_10073480` | `[SupportUseDeviceControl] process:%d device:%d network:%d traffic%d`、`[StopDeviceControl] %d:%d:%d:%d`、`[CanUseDeviceControl] ret:%d,support:%d`、`[SendKeywordFilepath] Filepath:%s` |
| **键盘锁定** | `FUN_10074810` / `FUN_10074a10` | `LockKeyboard.dll` + `DisableKeyboard`/`EnableKeyboard` 导出名 |
| **黑屏/锁桌面** | `FUN_1008ac40`（3,117 B） | `NetTeachingBlackDesktop` |
| **断网锁定** | `FUN_10088360` / `FUN_10080230` | `LockScreen:%d`、`NetWorkBroken.json isExist true/false`、`bLockKeyborad:%d` |
| **锁配置** | `FUN_1007c650`（4,587 B） | `lockConfig.json isExist false/true` |
| **黑屏配置** | `FUN_10089f00` | `BlackSlient.json isExist true`、`BlackSlient` |
| **TSpace 环境检测** | `FUN_10073980` | `RegisterType`、`12345`、`C:\Program Files \SPICE Guest Tools`、`C:\Program Files (x86)\SPICE Guest Tools`、`\tspace_connect_status.ini`、`action`、`connect_status`、`connect_created`、`TSpace connected` |
| **TSpace 使用中** | `FUN_10090278` / `FUN_10078570` | `[UpdateTSpaceInUseConfig] error :%s!`、`TSpaceInUse` |
| **学生本地信息** | `FUN_1008f980` | `UpdateLocalStuInfo`、`LocalStuInfo enter/leave` |
| **弹幕** | `FUN_10072f00` | `BARRAGEMSG json error`、`Qt BARRAGEMSG Type:%s`、`TopBarrage`、`ReferenceBarrage` |
| **音频对讲** | `FUN_10083060` 周边 + `0x6d` 分支 | `PERMITTALK`/`AUTOTALK`/`LIMITTALK`/`EXITAUDIOTALK`、`AudioTalkingCmd`、`[StudentLogic][GetDataFromTeacher]_TalkbackClient.Start[local_ip:%s][remote_ip:%s][port:%d]` |
| **录音控制** | `FUN_10087d40` / `FUN_1008c6a0` | `AudioRecordSender.exe`、`AudioRecordSenderPause` |
| **音频渲染** | `FUN_10087b90` | `AudioPlayRender.exe` |
| **画板** | `FUN_1008b990` | `toolkits\bin\OePainter.exe`、`PainterBoard`、`whiteBoard.GetRuning() : %d` |
| **麦克风图标** | `FUN_10086a60` / `FUN_1008c770` | `toolkits\bin\MicrIcon.exe`、`MicrIcon.exe` |
| **文件传输** | `FUN_10089050` 周边 | `client_console.exe`、`Recv FILETRANSFER, start Client_console`、`Recv EXAMFILETRANSFER, start Client_console` |
| **多播渲染** | `FUN_1008b4d0` | `MultiRender.exe`、`teacher_ip`、`remote`、`local`、`decoderName`、`appType`、`verityPort`、`controler_port`、`controler_host`、`fullscreen` |
| **屏幕渲染** | `FUN_1008d7a0` | `ScreenRender`、`ScreenRender window not find`、`error ScreenRender:%s` |
| **截屏** | `FUN_1008d7a0` | `ScreenShot` |
| **停止多客户端守护** | `FUN_1007fb60` | `stop-deamon-multiclient`、`stop deamon multiclient`、`Multiclient.exe`、`stop:%d,m_bStopDeamonMulticlient:%d`、`oseasy.mmc.udp`、`mouseLockAll`、`vender_id` |
| **配置备份恢复** | `FUN_1007fb60` 周边 | `ConfBackupRestore.exe` |
| **LISS 网络嗅探** | `FUN_1007fb60` 周边 | `LISSNetInfoSniffer\LISSNetInfoSniffer.exe` |
| **多教师 IP** | `FUN_10076160` | `MutiTeacherIp`、`OnceConfigIp`、`IpProto`、`GeneralEducation`、`home_work_server_ip` |

### 13.20 `StudentLogic.dll` 的配置键（`RE` 全量提取，48 个）

| 键 | 读取函数 | 语义 |
|---|---|---|
| `IpProto` | `0x1001c610`, `0x1002f2b0`, `0x1002f580`, `0x1008e960` | IPv4/IPv6 选择（**6 = IPv6**） |
| `ForceIpv4` | `0x100754c0` | 强制 IPv4 |
| `GeneralEducation` / `general_education` | `FUN_10067130`、`FUN_10076160` | 普教模式 |
| `MutiTeacherIp` | `FUN_10076160` | 多教师 IP |
| `OnceConfigIp` | `FUN_10076160` | 一次性配置 IP |
| `home_work_server_ip` | `FUN_10076160` | 作业服务器 |
| `TransferType` | `FUN_10067130`、`FUN_10076160` | 传输类型 |
| `ScreenUdpVerityPort` / `screenUdpVerityPort` | `FUN_10067130`、`FUN_10076160` | 屏幕 UDP 校验端口 |
| `MtuCountWillWait` | `FUN_10066d10` | MTU 等待计数 |
| `assist_ip` | `FUN_10067130` | 协助 IP |
| `fileTransferPort` | `FUN_10067130` | 文件传输端口 |
| `local_time` | `FUN_10067130` | 本地时间 |
| `controller_port` | `FUN_10067130` | 控制端口（`UdpMessageControllerPort`，出厂 8040；随 `FUN_1008b4d0` 的 JSON 传给 `MultiRender.exe`，见 [`screenbroadcast/60`](../screenbroadcast/60_multirender_control_8040.md)） |
| `waitseconds` | `FUN_10067130` | 等待秒数 |
| `RegisterType` | `FUN_10067950` | 注册类型 |
| `RegisterServerIp` | `.rdata` | 注册服务器 IP |
| `ChannleScanPort` | `FUN_1001bac0`（配置读取） | 频道扫描端口（出厂 7777；`bind 0.0.0.0` 接收教师频道广播，见 [`../channelscan/01`](../channelscan/01_FULL_REVERSE.md)） |
| `InstallPath` | `FUN_1007c510` | 安装路径（从 `SOFTWARE\LISSClient\liss` 读） |
| `LockScreen` | `FUN_10075cb0` | 锁屏开关 |
| `NetworkBroken` | `FUN_10080230`、`FUN_100826c0` | 断网状态 |
| `bLockKeyborad` | `FUN_10080230` | 断网锁键盘 |
| `NetTeachingBlackDesktop` | `FUN_1008ac40` | 黑屏桌面 |
| `FtpServerCachePath` | `FUN_1001caf0` | FTP 缓存路径 |
| `LogLevel` | — | 日志级别 |
| `Ipv6Match` / `Ipv6Regex` / `MacMatch` / `NetMatchIp` | `.rdata` | 正则匹配（Boost.Xpressive） |
| `RemoteIp` | `0x100159d0`, `0x1001b890` | 远程 IP（策略对象） |
| `ConfigRemoteIp` | `0x1001b890` | 同上（工厂键） |
| `ChannelRegisterServer` | `0x1001b890` | 频道注册服务（工厂键） |
| `vender_id` | `FUN_1007fb60` | 厂商标识（**固定值 `oseasy.mmc.udp`**） |
| `mouseLockAll` / `keybroad` / `mouse` / `message` / `state` | `FUN_1007fb60` | 输入锁 JSON 字段 |
| `TransferType` / `transferType` | `FUN_10067130` | 传输类型 |
| `tsnum`/`shownum`/`pcname`/`autosign` | — | 学号/显示号/机器名/自动签到 |
| `WebSoundRecordPause.file` | `FUN_10086a90` | 录音暂停标记文件 |

### 13.21 内部 HTTP 端点（`RE` 提取）

| URL / 路径 | 函数 | 用途 |
|---|---|---|
| **`http://%s:%d/channel_match`** | `0x10234b4c` | **频道匹配**（新发现） |
| `channel=%d` | `0x10234b40` | 频道参数 |
| `http://%s:%d/channel_register` | 同族 | 频道注册 |
| `http://www.baidu.com` | — | 网络连通性探测（与 `Student.exe` 同） |
| `/login` | — | 登录 |

> `channel_match` 是 `StudentLogic.dll` 独有的新端点，`Student.exe` 里没有。
> 配合 `ChannelRegisterServer` 策略类 → **学生端先向频道服务注册，再匹配频道**。

### 13.22 加密能力（完整 CryptoPP 套件）

`StudentLogic.dll` 静态链接了**完整的 CryptoPP**，RTTI 恢复出：

| 类别 | 符号证据 |
|---|---|
| **对称** | `CBC_Encryption`/`CBC_Decryption`、`BlockCipherFinal<…,DES_EDE2>`、`StreamTransformationFilter`、`CipherModeBase`、`StolenIV` |
| **非对称** | `DL_ElgamalLikeSignatureAlgorithm`、`TF_SignerBase`、`PK_Signer`、`PK_DefaultEncryptionFilter`、`PK_MessageEncodingMethod`、`Integer`、`MontgomeryRepresentation`、`PolynomialMod2`、`SubgroupGenerator`/`SubgroupOrder`/`SubgroupOrderSize`、`Modulus`/`ModulusSize`、`PrivateExponent`/`PublicElement`、`PointerToPrimeSelector`、`MaurerRandomnessTest` |
| **哈希** | `IteratedHashBase`、`HashTransformation`、`TruncatedDigestSize`、`SHA-1`、`SHA-256` |
| **编码** | **`BaseN_Encoder`/`BaseN_Decoder`**（`Log2Base 1..7`）、`DecodingLookupArray`、`EncodingLookupArray`、`ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz` |
| **RNG** | `OS_Rng`、`NullRNG`、`X917RNG: Continuous random number generator test failed.`、`CryptGenRandom` |
| **BER/DER** | `BER decode error`、`BER decode error: unknown object identifier`、`OID`、`GroupOID` |
| **过滤器** | `FilterWithBufferedInput`、`SignatureVerificationFilterFlags`、`HashVerificationFilterFlags`、`HashVerifier`、`VerifierFilter`、`EqualityComparisonFilter` |
| **密钥材料** | `CryptoMaterial: this object does not support loading/saving/precomputation`、`GeneratableCryptoMaterial` |
| **自检** | `Cryptographic algorithms are disabled before the power-up self tests are performed.` / `after a power-up self test failed.` |

> **与 `Student.exe` 的差异**：`Student.exe` 只用到 3DES-EDE2/CBC + BaseN；
> `StudentLogic.dll` 含**完整公钥体系（ElGamal/DSA 家族）+ SHA-1/SHA-256**。
> 这说明**学生端的签名验证/密钥交换在 DLL 内**，exe 只做对称部分。

### 13.23 `StudentLogic.dll` 的 JSON 库

**两套 JSON 实现共存**：

| 库 | 特征字符串 | 函数 |
|---|---|---|
| **JsonCpp** | `in Json::Value::duplicateStringValue(): Failed to allocate string value buffer`、`assert json failed`、`Value is not convertible to Int.`、`Exceeded stackLimit in readValue().` | `0x10205xxx`–`0x1020axxx` |
| **nlohmann 风格**（`FUN_101fc*` 家族） | `type: `、`allowComments`/`allowNumericKeys`/`allowSingleQuotes`/`allowSpecialFloats`/`strictRoot`/`rejectDupKeys`/`failIfExtra`/`useSpecialFloats`/`dropNullPlaceholders`/`collectComments`/`commentStyle`/`indentation`/`precision` | `FUN_101fc820`（构造）、`FUN_101fc7e0`（设字符串）、`FUN_101fd440`（设键）、`FUN_101fcd80`（提交）、`FUN_101fcc80`（析构）、`FUN_101fc6a0`（取子值）、`FUN_101fc970`（设数字）、`FUN_102017b0`（取值）、`FUN_10202190`（解析） |

**JSON 值模型**（从 `FUN_101fc820` 的 `switch(param_1)` 还原）：

```c
// FUN_101fc820(value*, type)
*(char*)(v+4) = type;  *(uint*)(v+4) &= ~0x100;   // 清"拥有缓冲"位
*(uint*)(v+0xc) = 0;                              // 清长度
switch (type) {
  case 1: case 2:  v[0] = 0; v[1] = 0; break;     // null / bool
  case 3:          v[0] = 0; break;               // int
  case 4:          v[0] = 0; break;               // uint
  case 5:          *(char*)v = 0; break;          // double
  case 6: case 7:  p = malloc(8); …               // array / object（带 map 头）
}
```

`FUN_101fc7e0`（设字符串）确认了 **`type=4 | 0x100`** 的"字符串 + 拥有堆缓冲"标记：

```c
*(char*)(v+8) = 4;
v[2] |= 0x100;
v[3] = 0;
v[0] = FUN_101ff2e0(str, strlen(str));   // 拷贝到堆
```

> 与 `Student.exe` 的 `FUN_004d8150`/`FUN_004d8110` **完全同构**
> （同样的 `type=4|0x100`、同样的 `+0x0c` 长度槽）——
> 说明两端共用同一份 JSON 封装源码。

### 13.24 `StudentLogic.dll` 独有的安全相关能力

| 能力 | 函数 | 证据 |
|---|---|---|
| **全局消息钩子** | `FUN_10081960` | `SetWindowsHookExW(0x0e /*WH_GETMESSAGE*/, …)` |
| **桌面切换** | `0x1008ac40` 周边 | `SwitchDesktop`、`SetThreadDesktop`、`OpenInputDesktop`、`CloseDesktop` 导入 |
| **键盘/鼠标注入** | `FUN_10083060` 周边 | `keybd_event`、`mouse_event`、`SendNotifyMessageW` |
| **屏幕抓取** | `FUN_1008d7a0` 周边 | `BitBlt`、`GetDIBits`、`CreateCompatibleBitmap` |
| **网卡枚举** | `FUN_10067130` 周边 | `GetAdaptersAddresses`、`GetAdaptersInfo` |
| **加密随机数** | CryptoPP `OS_Rng` | `CryptGenRandom`、`CryptAcquireContextA` |
| **注册表写入** | — | `RegSetValueExA`（`Student.exe` 只有读） |
| **文件删除** | `MmcImplBase!OE_DeleteFile/64` | 通过 `MmcImplBase.dll` 间接删除 |
| **DLL 自反 GetProcAddress** | `FUN_100893c0` | `GetModuleHandleW(L"StudentLogic.dll")` + `GetProcAddress` |

**没有的能力**（静态证明缺失）：
`CreateRemoteThread`、`WriteProcessMemory`、`SetWindowsHookEx` 的键盘/鼠标低层变体
（只有 `WH_GETMESSAGE`）、`WinExec`、`ShellExecuteW`、`MiniDumpWriteDump`、`NtCreateThreadEx`。

### 13.25 函数规模与分类统计

| 指标 | 数值 |
|---|---|
| REA `binary_overview` procedure_count | **21,121** |
| 本地函数（`.text` 内） | **20,562** |
| 外部导入桩（`EXTERNAL:`） | **559** |
| **REA 反编译成功** | **20,562 / 20,562 = 100%**（0 失败） |
| 反编译伪代码总字节 | **11,739,183** |
| 中位数函数伪代码长度 | 203 B |
| 最大函数伪代码长度 | **110,626 B**（`FUN_10076160`，教师消息总调度器） |

**按符号来源分类**（20,562 个）：

| 类别 | 数量 | 占比 |
|---|---:|---:|
| `FUN_xxxxxxxx`（未恢复名字） | 13,160 | 64.0% |
| **SEH `Unwind@` 桩** | **5,679** | **27.6%** |
| 其他具名（含 C++ 修饰名） | 963 | 4.7% |
| MSVC STL/CRT | 411 | 2.0% |
| ConcRT | 220 | 1.1% |
| SEH `Catch@` 桩 | 69 | 0.3% |
| CxImage / CxFile 家族 | 30 | 0.15% |
| thunk | 24 | 0.12% |
| Boost / CryptoPP / Json | 6 | 0.03% |

> **`Unwind@` 占 27.6%** 是该 DLL 的显著特征（`/GS` + 大量 try/catch），
> 意味着**真实业务函数约 14,800 个**（20,562 − 5,679 − 69）。
>
> **皮肤 XML 的规模**：`Student.exe` 引用 **83 个 XML**（§13.26b），
> 其中考试族 35 个、电子答题 3 个、锁定/关机 3 个 —— 与 §13.19 的模块清单逐一对上。

### 13.26b 皮肤 XML：学生端标签的权威来源

> 与教师端同理（见 `teacher/01_FULL_REVERSE.md` §12.2）：
> `skin/*.xml` 是随程序发布的 DuiLib 皮肤资源，内含**控件 `name` 与显示中文 `text` 的配对**，
> 是厂商自书的权威字符串表。`Student.exe` 引用 **83 个 XML**。

**从学生端皮肤抽出的 `name → text` 对**（`skin/` 目录实测）：

| 文件 | name | 官方中文 |
|---|---|---|
| `StuLockWnd.xml` | `LabelText` | **黑屏肃静** ← 印证 §13.16 的 `0x0c` 语义 |
| `StuLockWnd.xml` | `LabelErorr` | 安全码错误 |
| `StudentMainDlg.xml` | `studentNo` | 学号：xxx |
| `StudentMainDlg.xml` | `studentName` | 姓名：xxx |
| `StudentMainDlg.xml` | `stuNoSignIn` | 未签到 |
| `StudentMainDlg.xml` | `localExe` | 学习辅助 |
| `StudentMainDlg.xml` | `function` | 常用功能 |
| `StudentMainDlg.xml` | `messageTip` | 消息提示 |
| `StuSetWnd.xml` | `text_channel_1` | 网络频道： |
| `StuSetWnd.xml` | `btn_config` | 设 置 |

**学生端 XML 清单**（83 个，按功能族）：

| 族 | 文件 |
|---|---|
| 主界面 | `StudentMainDlg.xml`、`StudentWnd.xml`、`StudentWnd_Right.xml`、`Student.xml`、`StudentPopuoMenu-GeneralEducation.xml`、`StudentPopuoMenu-HigherEducation.xml` |
| **考试**（35 个） | `exam.xml`、`ExamAddByType.xml`、`ExamAddMul.xml`、`ExamAddTitle.xml`、`ExamBtnSingle.xml`、`ExamBtnBlank.xml`、`ExamCorrectWnd.xml`、`ExamHistory*.xml`(11)、`ExamTableItem*.xml`(12)、`ExamPauseWnd.xml`、`ExamStuCallWnd.xml`、`ExamShowPic.xml`、`ExamFunctionMenu.xml`、`ExamListMenu.xml`、`ExamOrderMenu.xml` |
| **电子答题** | `StuElectronicAnswerWnd.xml`、`StuAnswerWnd.xml`、`StuAnswerResultWnd.xml` |
| **锁定/关机** | `StuLockWnd.xml`、`StuShutDownWnd.xml`、`StuSafePassWord.xml` |
| **文件/作业** | `StuSubmitFileWnd.xml`、`StuSubmitFileListElement.xml`、`StuRecvFileDesk.xml`、`FileTransferTipWnd.xml`、`CheckRecvFileWnd.xml` |
| **通信** | `StuChatSetMenu.xml`、`StuSendMsgWnd.xml` |
| **其他** | `StuSetWnd.xml`、`StuMusicalWnd.xml`、`StuSignWnd.xml`、`StudentRankingList.xml`、`ShowStudentMenu.xml`、`ShowStudentNum.xml`、`LocalExeDesk.xml`、`TestHistogramControl.xml`、`Congratulations.xml`、`CommMessageBox*.xml`(4)、`circleButton.xml`、`BaseDlg.xml`、`AboutWndStu-PC.xml`、`AboutWnd-VDI.xml` |

> **与 §13.19 模块清单的对应**：XML 族名与 DLL 内部模块一一对上 ——
> `exam.xml` ↔ 考试子系统；`StuElectronicAnswerWnd.xml` ↔ `0x52` 分支；
> `StuLockWnd.xml` ↔ `FUN_1008ac40` 黑屏肃静；`StuSubmitFileWnd.xml` ↔ `0x61`/`0x67`；
> `StuChatSetMenu.xml` ↔ `0x10` 消息；`StuMusicalWnd.xml` ↔ `0x51` 音乐。

### 13.27 三端协议码交叉表（`MainLogic.dll` ↔ `StudentLogic.dll` ↔ `Student.exe`）

> 本节把教师端 `MainLogic.dll` 的 **45 个消息发送端**与
> 学生端两个调度器的 **58 + 27 个分支码**逐码对齐。
> 这是本轮**跨模块验证**的核心：三份二进制独立编译，但码表一致，说明协议是稳定的接口契约。

**教师端发送端 → 码 → 学生端消费点**：

| 码 | 十进制 | `MainLogic.dll` 发送导出（函数） | `StudentLogic.dll` 分支 | `Student.exe` 分支 |
|---|---:|---|---|---|
| `0x0b` | 11 | `SendCallSignToNewStudent` (`0x1006c010`)、`SendToCallSign` (`0x1006e4e0`) | ✅ | — |
| `0x0c` | 12 | `BlackSilent` (`0x1005afb0`) | ✅（`FUN_1008ac40` 黑屏） | — |
| `0x0d` | 13 | `SetRemoteCommand` (`0x10075250`) | ✅（空分支=占位） | — |
| `0x10` | 16 | `Message` (`0x10066460`) | ✅（20 KB 缓冲，文本消息） | — |
| `0x12` | 18 | `FUN_1007cd80`（`AudioOrVideoBroadcast.exe`） | ❌ | — |
| `0x13` | 19 | `StopRemoteControlToAll` (`0x10075df0`) | ✅ | — |
| `0x18` | 24 | `NotifyFile` (`0x10067bc0`) | ✅（4 KB 缓冲） | — |
| `0x19` | 25 | `Assign` (`0x10059e40`) | ✅ | ✅ |
| `0x1c` | 28 | `SendStudentParaConfig` (`0x1006e160`) | ✅（2 KB 缓冲） | — |
| `0x1f` | 31 | `Quit` (`0x100691b0`) | ❌ | — |
| `0x27`/`0x28`/`0x29` | 39/40/41 | `SetRemoteCommand` (`0x10075250`，3 个子码) | ✅ | — |
| `0x2d` | 45 | `FUN_1006c8e0`（`SendKeyParams`） | ✅（最复杂分支） | — |
| `0x2f` | 47 | `ExamSendFile` (`0x10060c50`) | ✅ | ✅ |
| `0x32` | 50 | **`ExamTchStart`** (`0x10061550`) | ✅ | ✅ |
| `0x33` | 51 | **`ExamTchPause`** (`0x10061230`) | ✅ | ✅ |
| `0x34` | 52 | **`ExamTchContinue`** (`0x10060e10`) | ✅ | ✅ |
| `0x35` | 53 | **`ExamTchEnd`** (`0x10061130`) | ✅（"收取试卷"窗口） | ✅ |
| `0x36` | 54 | **`ExamTchStandard`** (`0x10061450`) | ✅ | ✅ |
| `0x3a` | 58 | **`ExamTchDelay`** (`0x10060f80`) | ✅ | ✅ |
| `0x3b` | 59 | **`ExamTchResend`** (`0x10061330`) | ✅ | ✅ |
| `0x43` | 67 | `TcClose` (`0x100772e0`) | ✅ | ✅ |
| `0x4d` | 77 | `SetTimeServerIP` (`0x10071ed0`) | ✅ | ✅ |
| `0x4e` | 78 | `ExamFileTransferStart` (`0x10060b30`) | ✅ | ✅ |
| `0x4f` | 79 | `ExamFileTransferEnd` (`0x10060a10`) | ✅ | ✅ |
| `0x51` | 81 | `StartMusical` (`0x10074e00`) | ✅ | — |
| `0x56` | 86 | `FUN_1009ea90` | ✅（批量设备/网络） | — |
| `0x57` | 87 | `FUN_100678c0` / `FUN_10067a40` / `FUN_10069d40` | ✅（文件路径） | — |
| `0x5f` | 95 | `SetLockAfterNetWorkBroken` (`0x10071b20`) | ✅（`LockScreen`） | — |
| `0x61` | 97 | `AcceptFileSubmitRequst` (`0x100597c0`) | ✅ | — |
| `0x65` | 101 | `Completed` (`0x1005e500`) | ✅ | — |
| `0x67` | 103 | `AutoSumbitFile` (`0x1005ad00`) | ✅ | ✅ |
| `0x6a` | 106 | `ReceiveFileFailed` (`0x10069c60`) | ✅ | — |
| `0x6f` | 111 | `SendFixedPosition` (`0x1006c300`) | ✅ | ✅ |
| `0x70` | 112 | `SetKeyBoardLock` (`0x10071a40`) | ✅ | — |
| `0x71` | 113 | `SwitchOnWhiteboard` (`0x10076ac0`) | ✅ | — |
| `0x72` | 114 | `SendImageFile` (`0x1006c710`) | ✅ | ✅ |
| `0x73` | 115 | `PublishRankingList` (`0x10069080`) | ✅ | ✅ |
| `0x74` | 116 | `RewardFlower` (`0x10069fa0`) | ✅ | ✅ |
| `0x7b` | 123 | `RemoteWatch` (`0x10069e40`) | ✅ | — |
| `0x7e` | 126 | `FUN_1006cc70` | ❌ | — |
| `0x80` | 128 | `FUN_100d2260` | ✅（TSpace 桌面） | — |
| `0x81` | 129 | `FUN_1006e620`（`barrage restart`/`shot restart`） | ❌ | — |

**统计**：

| 指标 | 数值 |
|---|---:|
| `MainLogic.dll` 发出的不同消息码 | **45** |
| 其中被 `StudentLogic.dll` 消费 | **41 / 45（91%）** |
| 其中被 `Student.exe` 消费 | **23 / 45（51%）** |
| `StudentLogic.dll` 有分支但 `MainLogic.dll` 不发送 | **16**（`0x15 0x17 0x1a 0x1b 0x37 0x52 0x68 0x69 0x6d 0x6e 0x75 0x77 0x78 0x79 0x7a 0x7d`；原列 0x59/0x5c 经 2026-11-10 抓包确认由教师端实际下发，不再归为孤儿码） |
| `Student.exe` 有分支但两端都不发送 | **2**（`0x4a` `disconnted`、`0x5b` `connected`） |

**18 个"孤儿码"的解释**（`StudentLogic` 有、`MainLogic` 无）：

- `0x77`/`0x78`/`0x79`/`0x7a`（暂停/结束/—/延长考试）→
  `MainLogic` 的 `ExamTchPause/End/—/Delay` 用的是 **`0x33`/`0x35`/`0x36`/`0x3a`**。
  **`0x77`–`0x7a` 是旧版协议遗留**（`Student.exe` 里也有这 4 码，且 `Student.exe` 的
  `§12` 已确认 `0x77`=exampause、`0x78`=examend、`0x7a`=examextend）。
  → **两代考试协议并存**：旧码 `0x77–0x7a`（`Student.exe` 直连 MultiClient 时用），
  新码 `0x32–0x3b`（`MainLogic` → `StudentLogic` 时用）。
- `0x6d`/`0x6e`/`0x75`（音频对讲/录音起停）→ 由 `MainLogic` 的
  `TalkbackServerCast`（`0x10076dc0`）经 **UDP 组播**直接下发，不走 TCP 消息码。
- `0x15`/`0x52`（电子答题）→ 由 `MainLogic` 的 `StartElectronicAnswer`（`0x10074240`）
  通过 **`ElectronicAnswer-*` 状态机字符串**驱动，非数字码。
- `0x37`/`0x68`/`0x69`/`0x7d` → 未定（见 §13.26）；0x59=缩略图请求、0x5c=身份请求已由现场抓包确认，详见 [`impersonation/02_FAKE_STUDENT_9003.md`](../impersonation/02_FAKE_STUDENT_9003.md)。

> **协议结论**：三端共用一套**数字消息码 + 定长头 + 变长 payload** 的二进制协议，
> 但 `MainLogic` 已迁移到新码表（`0x32`–`0x3b` 考试族），`Student.exe` 仍保留旧码表（`0x77`–`0x7a`），
> `StudentLogic.dll` **同时兼容两套**（62 个分支里两代码都在）。
> 这是**向后兼容设计**的静态证据。

### 13.26 `StudentLogic.dll` 残余未知项

| 未知 | 原因 |
|---|---|
| 消息码 `0x15 0x1a 0x1b 0x1c 0x27 0x28 0x29 0x37 0x51 0x59 0x5c 0x63 0x68 0x69 0x6f 0x71 0x75 0x7d` 的精确语义 | 分支体内只有 `memcpy` + 转发，无字符串锚点；需与 `MainLogic.dll` 发送端逐一配对（已在 §13.27 完成大部分） |
| 8045 端口的**监听进程** | 静态上 `MultiClient.exe`/`LissHelper.exe`/`StudentScreenHelper.exe` 都只内嵌该立即数，未定位 `bind`/`listen` 调用点 |
| `FUN_10067130` 中 `multicast` 组的完整字段 | 只读到前 6 个键（`assist_ip`…`general_education`），后续被截断 |
| `IdpScreenClient` 的 IDP 协议格式 | `FUN_100653b0`/`FUN_1006e3b0` 只暴露 lambda 名，包结构未解 |
| `FUN_10083d20` 中 `+0x3dc`/`0x3e0`/`0x3e4`/`0x3ec`/`0x3f8`/`0x3fc`/`0x400` 七个定时器槽 | 分支体无字符串，仅状态读写 |
| CryptoPP 密钥/证书的实际来源 | 只见到 `CryptoMaterial: does not support loading`，未见加载路径 |

---

## §14 加密与网络抓包组件

| 组件 | 证据 |
|---|---|
| **CryptoPP**（静态内联） | RTTI：`StringSinkTemplate`、`CipherModeFinalTemplate_CipherHolder`、`BlockCipherFinal<…,DES_EDE2>`、`CBC_Encryption`/`CBC_Decryption`、`AlgorithmImpl` … ⇒ **3DES-EDE2 + CBC** |
| **libpng** | `multiple IHDR`、`wrong channel count` |
| **stb_image** | `not BMP` / `unknown BMP` / `bad BMP` / `BMP RLE` / `invalid filter` / `outofmem` |
| **zlib**（Boost.Beast 版或独立） | `RoundUpToMultipleOf: integer overflow`、`StreamTransformationFilter: …`（CryptoPP 消息） |
| **Boost.Xpressive** | 正则错误消息族（`0x4f3550`, `0x4f4c10`, `0x504d30`, `0x506250`, `0x509b30` 等大函数） |
| **LISS SDK** | `LissHelper.exe`、`LISSNetInfoSniffer.exe`（LISS = 厂商网络信息嗅探组件） |
| **MiniDump** | `dbghelp!MiniDumpWriteDump`（2 个使用点） ⇒ 崩溃转储 |

**3DES-EDE2/CBC** 出现在 `Student.exe` 内说明：学生端自己持有对称加解密实现
（可能用于试卷/答案文件的静态加密）。

> **修正（§14 完成后）**：`EncryptImpLib.dll` **不是加密连接库**，而是 ET99 USB
> 加密狗授权模块（`FT_ET99_API.dll` + `vid_096e&pid_0303` + PIN `09189434`）。
> 它只决定"是否允许建立加密连接"（写 `TeaSide.ini [TeaSide] Flag = 0/1`），
> **不参与任何消息的加解密**，也**未导入任何 CryptoPP 符号**。
> 详见 [`reports/others/01_ENCRYPTIMPLIB_REVERSE.md`](../others/01_ENCRYPTIMPLIB_REVERSE.md)。

---

## §15 函数全量清单与分类

### 15.1 总量

| 指标 | 数值 |
|---|---|
| REA `binary_overview` procedure_count | **12,785** |
| 本地函数 | **12,090** |
| 外部导入桩（`EXTERNAL:`） | **695** |
| 本地 thunk | 6（`list_procedures` 标记 169 个 `thunk:true`，其中 6 个独立命名） |
| **REA 反编译成功** | **12,090 / 12,090 = 100%**（0 失败） |
| 反编译伪代码总字节 | **8,633,103** |
| 中位数函数伪代码长度 | 202 B |
| 最大函数伪代码长度 | 142,457 B（`0x442b00`） |

### 15.2 按符号来源分类（12,090 本地函数）

| 类别 | 数量 | 占比 |
|---|---:|---:|
| `FUN_xxxxxxxx`（未恢复名字） | 5,265 | 43.5% |
| 已恢复具名函数（含 C++ 修饰名） | 4,810 | 39.8% |
| `DuiLib::*` | 1,653 | 13.7% |
| MSVC STL/CRT（`std::` / `_`） | 210 | 1.7% |
| SEH `Catch_All@` 桩 | 87 | 0.7% |
| ConcRT（`Concurrency::details::*`） | 59 | 0.5% |
| thunk | 6 | 0.05% |

### 15.3 已恢复的代表性 C++ 符号（证明 Ghidra RTTI/符号恢复有效）

```
std::_Compressed_pair<…>          std::unique_ptr<std::_Facet_base,…>
std::basic_string<char,…>::_Reallocate_grow_by<…>
std::_Default_allocator_traits<std::allocator<char>>::construct<char*,…>
CMFCFontInfo::~CMFCFontInfo       CDialogTemplate::~CDialogTemplate
ATL::_ATL_BASE_MODULE70::~…       Concurrency::details::WorkQueue::~WorkQueue
boost::exception_detail::refcount_ptr<…>
Gdiplus::Image::Image             MSVCP140.DLL::std::basic_streambuf
```
⇒ 说明**无需 PDB**，仅靠 RTTI + 导入导出表 Ghidra 就恢复了近 40% 的真实函数名。

### 15.4 全量逐函数目录

- 机读：`outputs/student/decompiled.jsonl`（12,090 条，字段 `address/name/status/pseudocode`）
- 报告表：`reports/student/35_FUNCTION_CATALOG.md`（按地址分段，全部 12,090 条）

---

## §16 调用图与可达性

### 16.1 图规模（从 REA 伪代码解析 CALL 边）

| 指标 | 数值 |
|---|---:|
| 节点（本地函数） | 12,090 |
| 直接调用边 | **14,105** |
| 无调用者的根节点 | 7,965 |

产物：`outputs/student/callgraph.json`

### 16.2 扇入最高（被调用最多）

| 次数 | 地址 | 说明 |
|---:|---|---|
| 665 | `0x50ce5d` | `operator delete` 风格释放（`FUN_0050ce5d(ptr, size)`） |
| 309 | `0x405d80` | MSVC STL 分配器 |
| 276 | `0x403dd0` | `std::string` 构造 |
| 199 | `0x50ce2d` | 内存分配 |
| 178 | `0x4d84a0` | JSON 值析构（§8.2） |
| 164 | `0x4093e0` | `std::string` 取值 |
| 147 | `0x40bce0` | `std::string` 析构 |
| 126 | `0x405d60` | 释放 |
| 122 | `0x4084a0` | 字符串/宽字符转换 |
| 115 | `0x40f140` | 分派包装 |

### 16.3 扇出最高（调用最多）

| 次数 | 地址 | 说明 |
|---:|---|---|
| 98 | `0x493a80` | 桌面接管大函数（51,178 B） |
| 80 | `0x4bcc60` | **WinMain** |
| 72 | `0x442b00` | 主窗口消息处理（142,457 B，全程序最大） |
| 70 | `0x4967c0` | **教师命令处理**（29,724 B） |
| 68 | `0x49d230` | 学生端主业务分派（35,676 B） |
| 52 | `0x4c5d40` | 安全退出对话框（27,324 B） |
| 48 | `0x4ab410` | 文件提交对话框（16,020 B） |

### 16.4 从 WinMain 的可达性

`get_call_graph`/BFS（`WinMain 0x4bcc60` 出发，仅**直接调用边**）：

```
可达 1,057 / 12,090 = 8.7%
```

**这个数字不表示 8.7% 是"活代码"**，原因：

1. **间接调用不可见**：DuiLib 的 `INotifyUI::Notify`、`IMessageFilter`、
   `CWindowWnd::HandleMessage` 全部走 **vtable 间接调用**，静态直接边无法覆盖；
2. **窗口消息分派**：`WM_*` 处理函数由 `CWindowWnd::GetWindowClassName` +
   `CPaintManagerUI` 的消息映射表注册（函数指针数组），不在直接 CALL 图中；
3. **回调注册**：`std::function` 与 `SetTimer`/`SetWindowLongPtr(GWLP_WNDPROC)` 存储的是函数地址；
4. **插件回调**：`StudentLogic.dll` 的导出通过 `GetProcAddress` 返回，无法静态解析；
5. **`_initterm` 静态构造**：全局对象构造通过 `initterm` 函数表，不在 WinMain 直接边内。

⇒ **"某函数不在 WinMain 直接可达集内" ≠ "死代码"**。本报告不对任何函数判定为死代码。

---

## §17 字符串索引（权威 xref）

### 17.1 总量

| 指标 | 数值 |
|---|---:|
| REA `list_strings` 报告字符串 | **6,742** |
| 逐串 `xrefs` 查询（REA 权威引用） | **6,757** |
| 有至少 1 个引用的字符串 | **4,849**（71.9%） |
| 引用源位于 `.text`（代码侧）的引用 | 见下 |
| **有字符串引用的函数数** | **865** |

> **口径说明**：REA `xrefs` 同时返回**代码侧**与**数据侧**（`.rdata` 内的指针表）引用。
> 只有源地址落在 `.text`（`0x401000`–`0x573600`）的引用才能归给函数。
> 本报告的 `func_to_strings.json` 已按此过滤（丢弃 **2,076** 条数据侧引用）。
> 早期草稿未过滤，导致把 `.rdata` 地址错归到 `.text` 里最后一个函数上（已修正，见 §21.4）。

产物：`outputs/student/string_xrefs.jsonl`（每串→引用地址列表）、
`outputs/student/func_to_strings.json`（函数→字符串列表）

> 4,849 有引用 / 6,742 总数 = 71.8%。无引用的 1,893 个多为：
> XML 片段（DuiLib 布局模板的一部分）、RTTI 名、CryptoPP/Boost 错误消息、
> 以及 `.rdata` 中由偏移指针引用的子串（Ghidra 只在指针**精确指向串首**时给引用，
> 指向串中间字符的偏移引用不计，见 §21.5）。

### 17.2 引用密度最高的函数（业务函数首选探查入口）

| 字符串数 | 地址 | 反编译大小 | 语义 |
|---:|---|---:|---|
| 122 | `0x442b00` | 142,457 B | 主窗口 `HandleMessage`（`itemactivate`/`click`/`closebtn`/…） |
| 106 | `0x493a80` | 51,178 B | 桌面接管 / `GeneralEducation` / `home_work_server_ip` |
| 54 | `0x49d230` | 35,676 B | 学生端主业务分派（`TeaSide.ini`/`EncryptImpLib.dll`/各考试窗） |
| 54 | `0x549e04` | 27,269 B | DuiLib 控件工厂（`Button`/`VerticalLayout`/`Combo`…） |
| 44 | `0x4967c0` | 29,724 B | **教师命令处理**（§12.1） |
| 35 | `0x441320` | ~18 KB | 考试编辑窗口 |
| 32 | `0x4bcc60` | 24,891 B | **WinMain** |
| 23 | `0x4c5d40` | 27,324 B | 安全退出对话框 |
| 20 | `0x44ce60` | 16,422 B | 试卷导入/导出 |
| 19 | `0x46b0a0` | 18,953 B | 考试数据结构（§12.2） |
| 20 | `0x4bb820` | 785 B | 外部程序清单（§10.1） |
| 20 | `0x4a0050` | 785 B | 外部程序清单（重复） |
| 18 | `0x493a80` | — | s.a. |

---

## §18 Win32 API 使用画像

`outputs/student/api_usage.json` 记录被调用的具名符号（9,297 个唯一名，含 C++ 修饰名）。

重点 API（去重后调用点分布）：

| API | 使用函数数 | 用途 |
|---|---:|---|
| `SetTimer` | 21 | 定时轮询（桌面状态、连接状态） |
| `GetProcAddress` | 13 | **动态加载插件**（StudentLogic.dll / EncryptImpLib.dll / ntdll） |
| `LoadLibraryW` | 9 | 同上 |
| `CreateFileW` | 10 | 文件/试卷读写 |
| `Sleep` | 7 | 轮询等待 |
| `CreateToolhelp32Snapshot` | 4 | 进程枚举（§10.4） |
| `RegOpenKeyExW` | 3 | 注册表读取 |
| `WinExec` | 2 | 拉起 explorer（§10.2） |
| `CopyFileW` | 1 | 配置回写/备份（`ConfBackupRestore.exe` 配套） |
| `GetPrivateProfileStringW` | 1 | INI 读取（少量） |
| `WritePrivateProfileStringW` | 2 | INI 写入 |
| `GetAdaptersInfo` / `GetAdaptersAddresses` | 1 / 1 | 网卡枚举（配合 LISS） |
| `MiniDumpWriteDump` | 2 | 崩溃转储 |

**明确未出现的危险 API**：无 `CreateRemoteThread`、无 `WriteProcessMemory`、无 `SetWindowsHookEx`
（在字符串层面也没有对应名字）。学生端不做进程注入/全局钩子，而是通过
"杀进程 + 抢前台 + 桌面隐藏 + RPC 让 MultiClient 启动程序" 实现管控。

---

## §19 静态分析边界（不可达结论）

以下内容**静态无法确定**，不要在现代码里当事实用：

| 项 | 原因 |
|---|---|
| `http://%s:%d/client/...` 的实际 host/port | `%s`/`%d` 由运行时配置填充；`home_work_server_ip` 的值来自 `student.conf`（文件不在样本内） |
| ~~`EncryptImpLib!AddStudentEncryptConnect` 的加密算法~~ | **已解决（§14）**：它不是加密算法，是 ET99 加密狗授权校验（HMAC-MD5 + `et_SetKey`） |
| ~~`StudentLogic.dll` 7 个导出的具体行为~~ | **已在 §13 完整解决**（20 个导出、20,562 函数全部逆向） |
| `cmd1` / `cmd3` 两个字段的**实际取值** | 由调用者的栈参传入；静态只能确认它们是字符串，内容依赖运行时上下文 |
| `IpProto` 配置项与 IPv4/IPv6 选择的确切关系 | `FUN_00416e40()` 返回 6 → IPv6，但其内部未见读取 `IpProto`；同一函数里构造了该字符串，因果链未闭合 |
| ~~`FUN_004967c0` 中 17 个命令码的语义~~ | **已由 §13.27 交叉表解决**：与 `MainLogic.dll` 的 45 个发送端逐码配对，全部落实 |
| `EXAMCMD*` 字符串与数字命令码的**完整对应表** | 分类字符串存放在表中（不内联），Ghidra 只把 `0x58a3e8` 等地址作为栈参传递；6 个已由内联键名确认（§12.1），其余待定 |
| `daemon` vs `quit-daemon` 的触发条件 | 两分支由同一函数 `FUN_004a3990` 的参数决定，调用者分散在 UI 回调中 |
| `net time \\%s /set /y` 是否真的执行 | 仅见格式串；执行路径需动态验证 |
| `student.conf` / `user.conf` / `core.conf` 的键集合 | 文件不在样本内，仅知程序会打开它们 |
| 桌面接管是否在正常上课时启用 | 由教师端命令驱动（§12.1），静态只证明"能力存在" |
| ~~进程被保护的机制~~ | ✅ **已解决**：由 **`MMPC.exe`** 动态加载 `AntiHelper.dll` 并转发 `AddProcessPid`/`DelProcessPid`/`SetProtectDirectory` → 见 [`reports/mmpc/01_FULL_REVERSE.md`](../mmpc/01_FULL_REVERSE.md) §6 |

---

## §20 残余未知项

按重要性排序：

1. ~~**`StudentLogic.dll` 的业务逻辑**~~ —— ✅ **已完成**（§13，20,562 函数全量逆向）
2. ~~**`EncryptImpLib.dll` 加密协议**~~ —— ✅ **已完成**（见 [`others/01_ENCRYPTIMPLIB_REVERSE.md`](../others/01_ENCRYPTIMPLIB_REVERSE.md)）。
   结论：**不是加密协议，是 ET99 USB 加密狗授权**。4 个业务导出 / 13 个 ET99 API / 硬编码 PIN `09189434` /
   自研 Base32 字母表 `ABC1DF2GHI3JKL4MNPQR6STU7VWX8YZ9`。只写 `TeaSide.ini [TeaSide] Flag`。
3. **`MultiClient.exe` 对学生端 6 个 RPC 命令的响应体** —— 已有 MultiClient 侧分析（`0x0042b8c0`），但未与这 6 个 JSON 命令逐一对接。
4. **`student.conf` / `user.conf` / `skin\core.conf` 的实际内容** —— 样本目录中未提供（见 §19）。
5. **`TeaSide.ini` 在学生端的作用** —— xref 指向 `FUN_004b187d` / `FUN_0049d230`，语义未定。
6. ~~**`MmcImplBase.dll` 的 200 个导出**~~ —— ✅ **已完成**（见 [`others/02_MMCIMPLBASE_REVERSE.md`](../others/02_MMCIMPLBASE_REVERSE.md)）。
   202 个导出**全部逐条映射**（含函数体大小 + 实测 Win32 API）。定性：**纯基础设施工具库，零业务逻辑**。
   学生端确实只用 3 个：`?OE_PcNameStrCompare@@YAGPAD0@Z`、`OE_SafeLockSetBoolValue`、`OE_CreateLock`。
7. **`examTemp.7z` / `examStuEndTemp.7z` 的压缩包结构与密码**。
8. **`CWebBrowserUI` 加载的网页内容** —— 运行时由教师端下发。

---

## §21 方法论：本轮如何用 REA

### 21.1 为什么不能用 `rea` CLI 反复调用

REA CLI 每次调用都会**重新导入 + 全量分析**目标（Student.exe 实测 **350.8 s**）。
若要跑 12,090 次反编译，代价不可接受。

### 21.2 建立的持久会话方案

1. `tools/rea/rea_client.py` —— 自己 spawn `rea mcp`（stdio JSON-RPC），
   显式设置 `REA_GHIDRA_STARTUP_TIMEOUT_MS=2400000`、`GHIDRA_HEADLESS_MAXMEM=1800M`
   （默认启动上限 330 s 不够 2 MB 的 PE）；
2. `tools/rea/rea_daemon.py` —— 常驻进程持有唯一会话，通过文件队列收请求；
   首次 `binary_overview` 触发导入（实测 **350.8 s**），之后每次调用 **0.01–0.3 s**；
3. `tools/rea/bulk_decompile.py` / `bulk_decompile2.py` —— 批量 `batch_decompile`，
   25–100 个/批，可断点续跑；
4. `tools/rea/bulk_xrefs.py` —— 对**每个**字符串调 `xrefs`，拿 REA 权威引用（3.2 串/秒）。

**导入一次 → 12,090 次反编译 + 6,757 次 xref = 约 49 分钟**（批量），
而不是 12,090 × 350 s ≈ 49 天。

### 21.3 实际调用的 REA 工具

| REA 工具 | 用途 | 次数级 |
|---|---|---|
| `open_binary` | 建立会话 | 1 |
| `binary_overview` | 段表、函数数、字符串数 | 1 |
| `list_segments` / `list_documents` | 布局 | 各 1 |
| `list_procedures` | **12,785** 条函数清单 | 1 |
| `list_strings` | **6,742** 条字符串 | 1 |
| `batch_decompile` | **12,090** 个函数伪代码 | 484 批 |
| `xrefs` | **6,757** 个字符串的引用 | 6,757 |
| `procedure_assembly` | IAT 解析取证（`0x4ac470`、`0x4a0540`） | 2 |
| `analyze_function` | 入口/关键函数 dossier | 1 |
| `get_call_graph` | 入口调用图 | 1 |
| `search_procedures` | 符号检索 | 若干 |
| `inspect_with_objdump` | 节表 / 符号表 / DWARF | 3 |
| `inspect_pe_resources` | 资源清单 | 1 |
| `read_bytes` | 原始字节核对 | 1 |

**未使用自研反汇编**。全部结论的基础数据（函数边界、伪代码、引用关系）都来自 REA。

### 21.4 本轮实际纠正的错误

| 错误判断 | 纠正 | 依据 |
|---|---|---|
| `Ordinal_115` / `Ordinal_116` = `MmcImplBase!OE_KillProcessW` / `OE_KillThread`（即"杀进程"） | 实为 **`WS2_32.dll` 的 `WSAStartup` / `WSACleanup`** | 用 PE 导入表手工解析 IAT 槽 `0x57480c`/`0x574810`；`procedure_assembly 0x4a0540` 显示 `CALL [0x0057480c]` |
| `0x4a7473` 处是一段"乱码宽字符串"（Ghidra 伪代码如此渲染） | 该地址在 `.text` 内，是**代码字节**；真正的导出名在 `.rdata 0x58bc2c` 起 | 直接按节表映射读字节 |
| `Student.exe` 需要 Boost DLL | Boost 全部**头文件内联**，无任何 Boost DLL 导入 | 导入表 30 个 DLL 中无 boost |
| `Student.exe` 与 `MultiClient.exe` 共享 `mmc.cfg` | 学生端**不引用** `mmc.cfg`；两者通过 RPC 通信 | 字符串搜索 0 命中 + RPC 反编译 |
| RPC JSON 的首字段是 `"j"` | 实为 **`"type"`** | 按节表映射读 `.rdata 0x58b474` → `"type"`；并用 `FUN_004d8150/8110/8070/8940/8560` 的调用顺序还原出完整载荷 |
| `FUN_004a0050`/`FUN_004bb820` 是"20 个外部程序**注册**表" | 实为**终止清单**：`FUN_0049ff70` = `if (进程存在) { 日志; TerminateProcess }` | 逐层读 `FUN_0049ff70` → `FUN_004b1e90`（枚举返回 bool）→ `FUN_004b1f90`（`OpenProcess`+`TerminateProcess`） |
| 学生端自己启动那 20 个辅助程序 | 学生端只**终止**它们；**启动**由 MultiClient（RPC）或 StudentLogic.dll 负责 | 三条通道对照（§10.3）+ 无对应的 `CreateProcess(<name>)` 调用点 |
| 字符串→函数的归属直接用"最近的前一个函数" | 会把 `.rdata` 里的数据侧指针错归给 `.text` 的最后一个函数 | 加 `.text` 范围过滤（`tools/rea/map_strings.py`），丢弃 **2,076** 条数据侧引用；函数数 866 → **865** |
| `IpProto` 决定 IPv4/IPv6 | 只能说 `FUN_00416e40()==6` 时走 IPv6；未证实它读 `IpProto` | §8.4 + §19 |
| RPC 只连 `127.0.0.1` | 还有 **`::1`（IPv6 回环）** 分支 | `.rdata 0x58b458` = `"::1"`；`FUN_004ac470` 按 `FUN_00416e40()==6` 选 AF_INET6 |

### 21.5 已知的 REA / 静态边界

- **`xrefs` 只报精确指向串首的引用**。指向字符串中间字符的偏移指针
  （如 `MOV EAX, [0x589880+8]`）不会出现在 `xrefs` 结果里。
  这是 §17.1 中 28% 字符串"无引用"的主要原因，**不是** REA 遗漏。
- **`list_procedures` / `list_strings` 的响应可能超过 MCP 传输预算**
  （Teacher.exe 的 21,301 条就会超）。解决办法：`export_evidence_bundle`
  把完整会话证据落盘后本地解析（Teacher 端用此法）。
- **Ghidra 函数边界**：`__alloca_probe` / `__SEH_prolog4` 注入、
  `does not return` 假定可能截断函数体（本报告涉及的 3 个巨型函数均已核对 `body_len`）。

---

## §22 产物索引

### 报告

| 文件 | 内容 |
|---|---|
| `reports/student/01_FULL_REVERSE.md` | **本文件**，学生端主程序完整静态规格 |
| `reports/student/35_FUNCTION_CATALOG.md` | 全部 12,090 个函数逐条目录 |

### 机读数据（`outputs/student/`）

| 文件 | 内容 |
|---|---|
| `overview.json` | `binary_overview` 原始证据 |
| `segments.json` / `documents.json` | 段表 / 文档名 |
| `procedures.json` | 12,785 条函数（含 695 外部桩） |
| `names.json` | `list_names`（超出预算，记录了约束错误） |
| `strings.json` | 6,742 条字符串 |
| **`decompiled.jsonl`** | **12,090 条函数的 REA 伪代码**（8.63 MB 文本） |
| **`string_xrefs.jsonl`** | **6,757 条字符串的 REA 权威引用** |
| **`func_to_strings.json`** | 866 个函数 → 其引用的字符串 |
| **`callgraph.json`** | 12,090 节点 / 14,105 边 |
| `api_usage.json` | 9,297 个具名符号 → 使用函数 |
| `reachable_winmain.json` | 从 WinMain 直接可达的 1,057 个函数 |

### 代码

| 文件 | 用途 |
|---|---|
| `tools/rea/rea_client.py` | REA MCP stdio 客户端（可复用） |
| `tools/rea/rea_daemon.py` | 常驻 REA 会话守护进程（可复用） |
| `tools/rea/rea_call.py` | 向守护进程发单次请求 |
| `tools/rea/bulk_decompile.py` / `bulk_decompile2.py` | 批量反编译（可断点续跑） |
| `tools/rea/bulk_xrefs.py` | 批量字符串 xref |
| `tools/rea/index_decompiled.py` | 从伪代码建调用图 / 字符串 / API 索引 |

---

## 附：与 MultiClient / Teacher 的结构对比（速查）

| 维度 | `MultiClient.exe` | **`Student.exe`** | `Teacher.exe` |
|---|---|---|---|
| 大小 | 1,189,376 B | **2,161,152 B** | 3,732,480 B |
| 函数数 | 9,710 | **12,090** | 20,530 |
| 字符串数 | 1,917 | **6,742** | 11,737 |
| UI 框架 | 无（控制台/后台） | **DuiLib + MFC** | DuiLib + MFC |
| 网络 | Boost.Beast WS/HTTP，**9030** | **Winsock 直连 127.0.0.1:9030（发命令给 MultiClient）** | libcurl + Winsock |
| 业务通道 | **自身实现**（`0x42b8c0`） | 转发给 MultiClient | 自身实现 |
| 插件 | 无 | **StudentLogic.dll / EncryptImpLib.dll** | 待分析 |
| 加密 | Boost.Beast zlib | **CryptoPP 3DES-EDE2/CBC** | 待分析 |
| 桌面接管 | 有（`CreateDesktopA` NetTeachingDesktop） | 有（隐藏任务栏/ProgMan/Button） | 待分析 |

---

*本报告全部结论均标注了 REA 证据来源；未标注处为基于反编译的推断，已在正文用「推断」「静态只证明能力」等措辞区分。*
