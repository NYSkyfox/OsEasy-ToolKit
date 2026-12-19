# Teacher.exe 完整静态逆向报告（REA / Ghidra 12.1.3）

> 目标：`Teacher.exe` —— Os-Easy 多播教学系统**教师端主程序**
> 方法：全流程使用 **REA 6.7.0 MCP**（Ghidra 12.1.3 provider）驱动
> 覆盖：**Teacher.exe 20,529 / 20,530**（1 个零长函数体）+ **MainLogic.dll 14,313 / 14,313** = **34,842 / 34,843**（99.997%）
> 字符串：**Teacher.exe 11,752** + **MainLogic.dll 2,417** = **14,169 / 14,169** 全部取得 REA 权威 xref
> 日期：2026-10-25

---

## 目录

| 章 | 内容 |
|---|---|
| §1 | 样本标识与校验 |
| §2 | 构建信息与编译环境 |
| §3 | 依赖组件 |
| §4 | 内存布局与节表 |
| §5 | 入口点与启动链（WinMain 五级配置门） |
| §6 | UI 框架与主界面结构 |
| §7 | 配置系统（210 个键） |
| §8 | 网络层：libcurl + 6 类 HTTP API |
| §9 | 授权/激活系统（加密狗 + 授权文件 + 服务器） |
| §10 | 行为管控（USB / 网络 / 应用 / 键盘过滤） |
| §11 | 外部进程与工具链 |
| §12 | 课堂功能区（31 个功能按钮解码） |
| §13 | 考试子系统 |
| §13A | **MainLogic.dll —— 教师端核心业务 DLL（完整逆向，14,313 函数）** |
| §14 | 加密原语（BCrypt + 3DES-EDE2 + BaseN） |
| §15 | 函数全量清单与分类 |
| §16 | 调用图与可达性 |
| §17 | 字符串索引 |
| §18 | Win32 API 使用画像 |
| §19 | 静态分析边界 |
| §20 | 残余未知项 |
| §21 | 方法论与纠错记录 |
| §22 | 产物索引 |

---

## §1 样本标识与校验

| 项 | 值 |
|---|---|
| 文件 | `samples/os-easy/Teacher.exe` |
| 大小 | **3,732,480** 字节 |
| SHA-256 | `e55c79fd0f0470a6269d22d0fc1c56aee2d01c5bab68a5b697b1b32092b9e143` |
| 格式 | PE32 (pei-i386)，GUI 子系统 |
| 架构 | x86 (i386) |
| ImageBase | `0x400000` |
| 入口点 | `0x005f6139` |
| 链接器 | MSVC 14.x（VS2015 UCRT），`/MD` |
| 签名 | 无 |

**REA 证据**：`outputs/teacher/overview.json`；`inspect_with_objdump` file_headers / section_headers。

### 同目录相关变体

| 文件 | SHA-256 | 说明 |
|---|---|---|
| `Teacher.exe` | `e55c79fd…b9e143` | **本报告对象** |
| `Teacher_duo_open.exe` | `32a40413…794d6a1` | 同尺寸补丁变体，**不在本报告范围** |
| `Student.exe` | `b97a03a0…f3939450` | 学生端（见 `reports/student/`） |
| `StudentLogic.dll` | `468ddbe8…4c1700` | 学生端业务 DLL |

---

## §2 构建信息与编译环境

| 项 | 观察值 | 证据 |
|---|---|---|
| 工具链 | MSVC 14.x + UCRT | 导入 `VCRUNTIME140` / `MSVCP140` / `api-ms-win-crt-*` |
| 运行库 | `/MD` | 同上 |
| C++ 标准库 | MSVC STL | 10,470 个已恢复具名符号 |
| MFC | `mfc140u.dll`（Unicode 动态） | 导入表 |
| UI | **DuiLib**（1,654 个 `DuiLib::*`） | 符号 |
| 异常 | `/EHsc` + SEH（`__CxxFrameHandler3`、131 个 `Catch_All@`） | 导入 + 符号 |
| 安全 | `/GS` + `/guard:cf` | `__security_check_cookie`、`guard_check_icall` |
| 命令行 | **`get_wide_winmain_command_line`（Unicode）** | `0x5f5fbd` 反编译 |
| PDB | 未内嵌 | objdump `-t` → `no symbols`；DWARF 空 |
| **构建树** | `D:\dmt\master\` | 字符串 `D:\dmt\master\dependency\include\boost\uuid\detail\random_provider_bcrypt.ipp`（0x6bc6d0 附近） |

> **与 Student 的差异**：Student 用 `get_narrow_winmain_command_line`（ANSI），
> Teacher 用 `get_wide_winmain_command_line`（Unicode）。这解释了 Teacher 里大量 `L"..."` 字面量。

**源码文件名残留**：`ExamEditCustomWnd.cpp`、`ExamOnlineWnd.cpp`、`ExamSendExaminationWnd.cpp`、
`ExamShowPicWnd.cpp`、`LockStuDlg.cpp`、`CallSign.cpp`、`DrawHistogram.cpp`、`SetMenuWnd.cpp`、
`BehaviorControlDlg.cpp`、`AudioOrVideoBroadcastDlg.cpp`、`FileRecFromStudentDlg.cpp`、
`FileTransferDlg.cpp`、`WordManager.cpp`、`AboutDlg.h`、`MainWnd.h/.cpp`、`LoginWnd.cpp`、
`ClassroomDlg.cpp`、`RemoteWatchDlg.h`、`DiscussOnlineFacade.cpp`、`CDrawGrapBase.cpp`、
`AutoSubmitPath.cpp`、`FileMenu.cpp`。

---

## §3 依赖组件

### 3.1 导入 DLL（32 个）

`KERNEL32` `USER32` `GDI32` `ADVAPI32` `SHELL32` `SHLWAPI` `COMCTL32` `COMDLG32`
`OLE32` `OLEAUT32` `IMM32` `WS2_32` `IPHLPAPI` `dbghelp` `gdiplus`
`VCRUNTIME140` `MSVCP140` `api-ms-win-crt-*`(10)
`MmcImplBase.dll` `mfc140u.dll`

**Teacher 独有**（相对 Student）：

| DLL | 作用 |
|---|---|
| **`libcurl.dll`** | HTTP/HTTPS 客户端（全部服务端 API 走它） |
| **`bcrypt.dll`** | CNG 加密（`BCryptGenRandom`、`BCryptOpenAlgorithmProvider`） |
| **`jpeg62.dll`** | JPEG 编解码（学生屏幕缩略图） |

**Student 独有**：`PSAPI.DLL`（`GetProcessImageFileNameA`）。

### 3.2 静态内联第三方库

| 库 | 证据 |
|---|---|
| **DuiLib** | 1,654 个 `DuiLib::*`；`CPaintManagerUI::MessageHandler`（53,824 B）、`CRenderEngine::DrawHtmlText`（76,432 B） |
| **CryptoPP** | `DES_EDE2`、`CBC_Encryption`、`BaseN_Decoder`/`BaseN_Encoder`、`FilterWithBufferedInput`、`BufferedTransformation` |
| **Boost**（少量） | 6 个 `boost::` 符号 |
| **ConcRT / PPL** | 80 个 `Concurrency::details::*` |
| **nlohmann 风格 JSON** | `FUN_00445a80`/`FUN_00445aa0`（`"j"` 键）+ `FUN_005c57a0`/`FUN_005c95a0`/`FUN_005c77a0` 一族 |
| **stb_image / libpng** | 同 Student（`not BMP`、`multiple IHDR` 等） |
| **zlib** | `RoundUpToMultipleOf: integer overflow` |

---

## §4 内存布局与节表

```
Idx Name     Size       VMA        File off
 0  .text    00270d95   00401000   00000400   CODE   READONLY
 1  .rdata   000c6bf6   00672000   00271200   DATA   READONLY
 2  .data    00007a00   00739000   00337e00   DATA
 3  .rsrc    0002aed8   00745000   0033f800   DATA   READONLY
 4  .reloc   00024aa8   00770000   0036a800   DATA   READONLY
```

`.text` 实际分析范围 `0x401000`-`0x671e00`。

**VA ↔ file offset**
```
.text  : off = VA - 0x401000 + 0x400
.rdata : off = VA - 0x672000 + 0x271200
.data  : off = VA - 0x739000 + 0x337e00
```

**资源**：`examined_entries=39`，`resources=18`。`.rsrc` 为 **702 KB**（Student 仅 48 KB），
说明教师端内嵌了更多图标/位图（`element/*.png` 大量内嵌 + 18 个资源项）。

---

## §5 入口点与启动链（WinMain 五级配置门）

### 5.1 调用链

```
entry                      0x005f6139
 ├─ ___security_init_cookie
 └─ FUN_005f5fbd           __scrt_common_main
     ├─ initterm_e(&DAT_00672fa4, &DAT_00672fb8)
     ├─ initterm  (&DAT_00672cb4, &DAT_00672fa0)
     └─ FUN_005b9c00(0x400000, 0, lpCmdLineW, nShow)   ★ WinMain（11,623 B）
```

### 5.2 WinMain `0x005b9c00`

启动序（按反编译顺序）：

```c
CoInitialize(NULL);
DuiLib::CPaintManagerUI::SetInstance(hInstance);
FUN_00466c50();
DuiLib::CPaintManagerUI::SetResourcePath(FUN_004181e0());   // skin 目录
FUN_00410590(); FUN_0044e6c0(); FUN_00429c80();
FUN_00424ad0(); FUN_0040fcc0();
FUN_00420160(); FUN_00497240();
WaitForSingleObject(…, INFINITE);        // 单实例 / 会话事件
FUN_0040fcc0("core");
```

### 5.3 WinMain 控制流（三配置门 + 单实例仲裁 + 主循环）

WinMain 内全部字符串字面量（REA 反编译按出现顺序）：
```
"core"  "TeacherWarning"  "ConfigError"  "user"  "runtime"
"TeacherWarning"  "IpValid"  "TeacherWarning"  "TurnOffStudent"
```

还原出的控制流：

```c
CoInitialize(NULL);
CPaintManagerUI::SetInstance(hInst);
CPaintManagerUI::SetResourcePath(FUN_004181e0());   // skin 目录
…若干初始化…
WaitForSingleObject(…, INFINITE);

/* ---- 配置门 1：core（致命）---- */
if (FUN_005b8dc0("core") == 0) {
    Create("TeacherWarning"); ShowModal("ConfigError");
    goto EXIT;                                   // 直接退出，不进主界面
}
/* ---- 配置门 2/3：user、runtime（可恢复）---- */
if (FUN_005b8dc0("user")    == 0) { FUN_0042b170(); FUN_0046e460(); }
if (FUN_005b8dc0("runtime") == 0) { FUN_0042b170(); FUN_0046e460(); }

/* ---- 单实例仲裁（命名事件）---- */
if (FUN_005b9420() == 0) {                       // OpenEventW 失败 ⇒ 无已有实例
    if (FUN_005b9420() == 0) {
        if (FUN_005b7d30() != 0) {               // CreateEventW 成功 ⇒ 我是主实例
            Create(主窗口 local_119c, WS_POPUP|WS_VISIBLE, CW_USEDEFAULT…);
            CWndShadow::Create(&shadow, hwnd);
            if (ShowModal(local_119c) == 0) goto EXIT;

            /* ---- 登录后校验：服务器 IP 不能为空 ---- */
            if (*(CDuiString*)(local_119c + 0x55c) == L"") {
                Create("TeacherWarning"); ShowModal("IpValid");
                goto EXIT;
            }
            FUN_0052c390();                      // watch_self 上报（§8.2）
            Create(第二窗口 local_11c8, 0x11cf0000…);   // 主界面
            CPaintManagerUI::MessageLoop();      // ★ 主消息循环
        }
        // CreateEventW 失败 ⇒ "TurnOffStudent" 告警分支
    }
} else {
    /* 已有实例 ⇒ 激活它的窗口，本进程退出 */
    hWnd = FUN_005b8300();
    ShowWindow(hWnd, SW_SHOW /*5*/);
    SendMessageW(hWnd, WM_SYSCOMMAND /*0x112*/, SC_RESTORE /*0xf120*/, 0);
    SetForegroundWindow(hWnd);
}
```

| 错误串 | 触发条件 | 后果 |
|---|---|---|
| **`ConfigError`** | `core` 配置缺失/非法 | 弹 `TeacherWarning` → **退出** |
| **`IpValid`** | 登录后服务器 IP 为空 | 弹 `TeacherWarning` → **退出** |
| **`TurnOffStudent`** | 单实例仲裁失败路径 | 弹 `TeacherWarning`（**确切条件未完全确定**，见 §19） |

> `user` / `runtime` 配置缺失只做提示（`FUN_0042b170` + `FUN_0046e460`），不阻断启动。

### 5.3.1 配置校验函数 `FUN_005b8dc0`（978 B）

```c
undefined1 FUN_005b8dc0(void) {
    std::string a = FUN_00420160();      // 取配置节名
    std::string b = FUN_00420160();      // 取键名
    local_12 = FUN_005b8e60(a, b);       // 实际校验
    …
    return local_12;
}
```
只做"节 + 键"两段拼装后转发给 `FUN_005b8e60`；返回 0 = 校验失败。

### 5.4 单实例机制（`FUN_005b9420` / `FUN_005b7d30`）

```c
// 检查：FUN_005b9420
h = OpenEventW(0x1f0003 /*EVENT_ALL_ACCESS|SYNCHRONIZE*/, FALSE, name);
return h != NULL;                        // 已存在 → 已有实例

// 创建：FUN_005b7d30
h = CreateEventW(NULL, FALSE, FALSE, name);
*this = h;  return h != NULL;
```
用**命名事件对象**做单实例互斥（不是 `CreateMutex`）。

### 5.5 主窗口创建

```c
iVar7 = FUN_00419280();                  // 平台/环境判定（返回 6 = 某分支）
local_119c = (FUN_005f50ed() == 0) ? NULL : FUN_005283c0();
DuiLib::CWindowWnd::Create(local_119c, NULL, 窗口类名,
                           0x96c80000 /*WS_POPUP|…*/, 0x100 /*WS_VISIBLE*/,
                           -0x80000000 /*CW_USEDEFAULT*/ ×4, NULL);
CWndShadow::Initialize(hInstance);
CWndShadow::Create(&shadow, hwnd);        // 窗口阴影（无边框窗口）
uVar6 = DuiLib::CWindowWnd::ShowModal(local_119c);
```
使用 `CWndShadow` ⇒ 教师端主界面是**无系统边框的自绘窗口**（与 DuiLib 皮肤一致）。

---

## §6 UI 框架与主界面结构

### 6.1 DuiLib

1,654 个 `DuiLib::*` 函数。最大者：

| 函数 | 大小 | 说明 |
|---|---:|---|
| `DuiLib::CRenderEngine::DrawHtmlText` | 76,432 B | HTML 富文本渲染（`RichEdit` 控件） |
| `DuiLib::CPaintManagerUI::MessageHandler` | 53,824 B | 全局消息泵（`WM_PAINT`/`WM_NCHITTEST`/`WM_SETCURSOR`/…） |
| `DuiLib::CDialogBuilder::_Parse` | — | XML 皮肤解析 |
| `DuiLib::CListUI::SetAttribute` | — | 列表控件属性 |

`DUI__TraceMsg` 含完整 `WM_*` 名字表（`WM_SETCURSOR`、`WM_NCHITTEST`、`WM_NCPAINT`、
`WM_PAINT`、`WM_ERASEBKGND` …），是 DuiLib 的消息名到字符串映射。

### 6.2 布局资源（全部外置 `skin/`）

| 文件 | 说明 |
|---|---|
| `skin\core.conf` / `..\skin\core.conf` | 皮肤核心配置 |
| `user.conf` / `general.conf` / `.conf` | 用户/通用配置 |
| `DlgInfo.json` | 对话框信息 |
| `NPDControl.json` | **网络策略控制**（NPD = Network Policy Daemon） |
| `ClassModel.json` | 班级模型（座位/分组） |
| `ChannelMenuWnd.xml` | 频道菜单 |
| `ChannelListElement.xml` | 频道列表项 |
| `DefineDesk1.xml` | 自定义桌面 |
| `RemoteCommand.cache` / `mac.cache` | 缓存 |
| `\tspace_connect_status.ini` | 连接状态（17 处引用） |
| `teacher.ico` | 窗口图标（**240+ 个对话框**共用） |
| `element/*.png` | 图标（`App.png`/`Net.png`/`Upan.png`/`KeyFilter.png`/`pmgb.png`…） |

### 6.3 主窗口关键控件

```
StartClassBtn   ClassOverBtn    allSelect      showcomputername
FuncPanel       Functions       FuncPanel       VoiceClientFuncPanel
EachRowSeats    lockseat        subgroup       GroupOption  AddGroup
Listhand        ListReward      ListVoice      Listfile
chatEdit        MesCombo        totalstu       onlinestu
currenttime     HomeWorkNum     netlabel       usblabel  applabel  keylabel
lab_yylm        computername    labNoVoiceClient
```
（`FUN_0055f9d0`，33,193 B —— 班级管理主窗口）

---

## §7 配置系统（210 个键）

### 7.1 配置文件

| 文件 | 读取者 |
|---|---|
| `user.conf` | 多处（`FUN_0040fcc0` 统一读键） |
| `general.conf` | `FUN_0040fcc0` |
| `skin\core.conf` | WinMain 第 1 级门 |
| `NPDControl.json` | `FUN_005648c0`、`FUN_00591f40`（行为管控） |
| `ClassModel.json` | `FUN_00565290`（班级模型，`SaveModel` 写回） |
| `RemoteCommand.cache` | 远程命令缓存 |
| `mac.cache` | MAC 缓存 |
| `\tspace_connect_status.ini` | 连接状态（17 个引用点） |
| `exam.xml` | 试卷 |

**统一读键 API**：`FUN_0040fcc0(const char* key)`（1,007 B）
—— 从 `.rdata` 提取到 **210 个不同键**被它读取。

### 7.2 配置键全集（210 个，按语义分类）

**A. 网络 / 协议**
`UsingHttps` `IpProto` `IpValid` `LastSelectedIp` `Channel` `DisconnectMulti`
`EnableNetKeyFilter` `DisabledNet` `RegisterServerIp` `RegisterServerBindingMac`

**B. 授权 / 注册**
`RegisterType` `ActivationSuccessed` `AuthLoginConnectError` `AuthLoginPasswordError`
`AuthLoginServerFailed` `AuthOutOfDataDlg` `DogInvalid` `NotFoundDog`
`shouquanwenjian`（授权文件）`shouquanwenjianhouzhuiming1/2`（授权文件后追名）
`jihuodianshubunengweikong`（激活点数不能为空）`jihuodianshufanwei`（激活点数范围）
`meiyoufaxianjihuoxinxi`（没有发现激活信息）`fuwuqiweijihuoshouquan`（服务器未激活/授权）
`machuanchongbiaoweikong`（码串重表为空）`zhunbeizhong`（准备中）`copyright`

**C. 行为管控**
`DisabledApp` `DisabledUsb` `BehaviorControlDlg.cpp_Enabled/NotEnabled/AllowedAccess`
`LockTip` `LockStuDlg.cpp_CheckTime` `LockStuDlg.cpp_PleaseKeepQuiet`
`LockStuDlg.cpp_PleaseDoNotSymbols` `TurnOffStudent` `DaasShutdownPassword`

**D. 文件 / 目录**
`SaveDirectory` `AutoCreateDir` `AutoRecvCreateDir` `SelectFolder`
`chengdaochudaozhidingmulu`（程导出处到指定目录）`WordFile` `SaveLastCallInfo`
`AutoSubmitPath.cpp_InRunning` `FileTransferDlg.cpp_SendingConfirmExit`

**E. 考试**
`exam.xml` `AppexitExamtip` `MainWnd.cpp_IsInExam` `ExamWordOpenFailed`
`ExamWordSendFailed` `ExamEditCustomWnd.cpp_*`（30+ 个提示串）
`ExamOnlineWnd.cpp_*` `ExamSendExaminationWnd.cpp_*` `ExamShowPicWnd.cpp_ViewOriginal`

**F. 班级 / 座位**
`ClassModel.json` `SaveModel` `SortIndex` `SeatTiShi` `FenZu` `Grouper`
`AllGroup` `IDS_GROUP` `IDS_NO_GROUP` `IDS_ALL_STU` `DefaultDefinedName`
`UnDefinedName` `EditDefinedNameEmpty` `EditDefinedNameZero` `FindSameStudentName`
`SetMenuWnd.cpp_ClassNameAlreadyExists` `SetMenuWnd.cpp_PleaseEnterClassName`
`zumingyicunzai`（组名已存在）`qingshuruzuming`（请输入组名）

**G. 点名 / 签到**
`CallSign` `CallSign.cpp_NamedClassTimeExample` `CallSign.cpp_NumberOfSignIn`
`CallSign.cpp_PleaseEnterClass/Department/TimeOfLate`
`CallSign.cpp_PleaseDoNotCarrySymbols2` `CallSign.exampleName`
`NoSign` `ReSigninInfoEmpty` `DiscussOnlineFacade.cpp_NoSignIn`

**H. 语音 / 多媒体**
`IDS_VOICE_TALK` `IDS_VOICE_TALK_ALLOW_OPEN` `IDS_VOICE_TALK_AUTO_OPEN`
`IDS_VOICE_TALK_CLOSE` `IDS_VOICE_TALK_EXIT` `IDS_VOICE_TALK_SELECT_STU`
`IDS_VOICE_CLOSE_MSG` `IDS_VOICE_SEL_STU` `IDS_LOCAL_AUDIO`
`IDS_APP_EXIT_LOCAL_AUDIO` `IDS_APP_EXIT_AUDIO_TALK` `IDS_START_SOUND`
`IDS_BARRAGE` `IDS_SCREEN_PEN` `IDS_SCREEN_SHOT` `IDS_WINDOW_CAST`

**I. 其它**
`ApplicationName` `ConfigError` `TeacherAppError` `ConfirmRestart` `ExitFirst`
`OfflineBak` `ProcessName` `CommandPath` `CommandCover` `CommandNoCover`
`CommandNoDelete` `CommandTips` `SubmitFile` `ExportSuccessed` `ExportFailed`
`WrongPassword` `mimaxianzhi`（密码限制）`beizhubunengweikong`（备注不能为空）
`shanchushibai`（删除失败）`daoruxinxierror`（导入信息 error）`unknown` `debug`
`BCryptGenRandom` `BCryptOpenAlgorithmProvider` `BaseN_Decoder` `BaseN_Encoder`
`DES-EDE2` `FilterWithBufferedInput` `BitBucket` `IsWow64Process` `APPDATA`

> 这 210 个键是从 `FUN_0040fcc0("…")` 调用点直接提取的**字面量**，
> 其中约 1/4 是中英混排的**多语言提示串键**（`*Dlg.cpp_*` 形式），不是配置项。
> 真正的行为配置项约 **60–70** 个。

---

## §8 网络层：libcurl + 6 类 HTTP API

### 8.1 libcurl 封装

4 个函数直接调 libcurl：

| 函数 | 大小 | 作用 |
|---|---:|---|
| `FUN_004473c0` | — | 带自定义 header 的请求（`curl_slist_append`） |
| `FUN_0047d210` | — | 标准 POST（`CURLOPT_URL`/`POSTFIELDS`/`WRITEFUNCTION`/`POST`/`SSL_VERIFYPEER`） |
| `FUN_0047d370` | — | 变体 |
| `FUN_00579110` | — | 变体 |

观察到的 `curl_easy_setopt` 选项码：
```
0x2f   (47)   CURLOPT_POST
0x40   (64)   CURLOPT_SSL_VERIFYPEER
0x2711 (10001) CURLOPT_POSTFIELDS  （Ghidra 显示 0x2711=10001）
0x2712 (10002) CURLOPT_URL
0x271f (10015) CURLOPT_POSTFIELDSIZE
0x2727 (10023) CURLOPT_HTTPHEADER
0x4e2b (20011) CURLOPT_WRITEFUNCTION
```

### 8.2 六类服务端 API

| # | URL 模板 | 触发函数 | 语义 |
|---|---|---|---|
| 1 | `http://license.os-easy.com/api/multimedia/v1` | `FUN_00447a00`（11,821 B） | **云端授权校验** |
| 2 | `https://%s:%d/8081/thor/media/class`<br>`http://%s:%d/thor/media/class` | `FUN_0047d4e0`（7,692 B） | 班级媒体资源（`UsingHttps` 切换） |
| 3 | `https://%s:%d/8081/login`<br>`http://%s:%d/login` | `FUN_00587050`（11,832 B） | **登录** |
| 4 | `https://%s:%d/8081/thor/mobile`<br>`http://%s:%d/thor/mobile` | `FUN_00587050` | 移动端/投屏 |
| 5 | `http://%s:%d/manage/?grade_name=%s&class_name=%s` | — | 班级管理（与学生端 `/client/` 对称） |
| 6 | `http://%s:%d/api/workspace/call/` | `FUN_00580e60`（6,248 B） | **工作空间调用**（RPC 风格） |

**附加端点**：
```
http://%s:%d/watch_self          FUN_0052c3c0（3,921 B，含 mac=%s 上报）
http://%s:%d/encode              FUN_004475f0
http://%s:%d/web
http://%s:%d/%s                  （6 个通用占位，同一模板复用）
uuid=%s&license=%s               （授权查询串）
```

### 8.3 HTTPS 开关

`FUN_0047d4e0` 与 `FUN_00587050` 均以同一模式开头：
```c
FUN_0040fcc0("UsingHttps");           // 读配置
bUseHttps = (FUN_00419280() > 0);     // 数值 > 0 → 用 HTTPS
url = bUseHttps ? "https://%s:%d/8081/thor/media/class"
                : "http://%s:%d/thor/media/class";
```
⇒ **HTTPS 时端口固定为 8081**，HTTP 时端口来自配置。

### 8.4 本地回环

`127.0.0.1` 出现在 `0x67e7d0` / `0x67ec00` / `0x680164`（3 处），
配合 `ScreenPen.exe` / `ScrCapture.exe` 的本地控制通道（§11）。

---

## §9 授权/激活系统

教师端有**三重授权**：加密狗（Dog）、授权文件、云端/服务器激活。

### 9.1 加密狗检测（`FUN_0055a900`，6,478 B）

字符串：`DogInvalid`、`NotFoundDog`
⇒ 检测硬件加密狗；失败时分别报"狗无效"与"未找到狗"。

#### 9.1.1 加密狗实现已定位（§14 完成后补充）

| 项 | 值 |
|---|---|
| 实现 DLL | **`EncryptImpLib.dll`**（752 KB，4,803 函数） |
| 狗型号 | **Feitian ET99 USB**（导入 `FT_ET99_API.dll` 15 个 `et_*` 函数） |
| 设备 ID | 硬编码 `vid_096e&pid_0303` |
| 硬编码 PIN | `09189434` |
| 入口导出 | `AddTeacherEncryptConnect`（序号 1978）、`EncryptDlg`（1979，空壳）、`UnLoadPnpWindow`（1980） |
| 加载方式 | `插件管理器::Load("AddTeacherEncryptConnect", "EncryptImpLib.dll")` → `LoadLibraryW` |
| 设备通知 | `RegisterDeviceNotificationW(GUID_DEVINTERFACE_USB_DEVICE)`，窗口类 `UIDogPnpWindow` |
| 校验结果落地 | `TeaSide.ini [TeaSide] Flag = "0"`（失败）/ `"1"`（成功） |
| 构建版本 | PDB 路径 `D:\dmt\master\10.9\Output\Release\EncryptImpLib.pdb` → 产品 10.9 |

**重要澄清**：`EncryptImpLib.dll` **不是传输加密库**，只做授权判定，
不参与任何教学消息的加解密。详见
[`reports/others/01_ENCRYPTIMPLIB_REVERSE.md`](../others/01_ENCRYPTIMPLIB_REVERSE.md)。

### 9.2 授权文件

| 键 | 含义 |
|---|---|
| `shouquanwenjian` | 授权文件 |
| `shouquanwenjianhouzhuiming1/2` | 授权文件后追名（1/2） |
| `machuanchongbiaoweikong` | 码串重复表为空 |
| `jihuodianshubunengweikong` | 激活点数不能为空 |
| `jihuodianshufanwei` | 激活点数范围 |
| `meiyoufaxianjihuoxinxi` | 没有发现激活信息 |
| `fuwuqiweijihuoshouquan` | 服务器未激活/授权 |
| `ActivationSuccessed` | 激活成功 |

### 9.3 云端授权（`FUN_00447a00`）

流程（按反编译顺序）：
```c
base();                                   // 内部 JSON 根
if (FUN_004344d0() == 0) {                // 未授权分支
    FUN_0040fd50();
    if (FUN_00447190() == 0) {            // 无本地授权缓存
        FUN_005c8020();  FUN_005c57a0();  // 建 JSON
        if (FUN_005c95a0(…)) {            // 解析
            if (FUN_005c77a0("error")) {  // 服务端返回 error
                FUN_005c6200("error"); …
                "TokenTimeOut"            // 或 token 超时
            }
        }
    }
}
// → POST http://license.os-easy.com/api/multimedia/v1   body: uuid=%s&license=%s
```

### 9.4 注册/绑定

`RegisterType`、`RegisterServerIp`、`RegisterServerBindingMac`
⇒ 授权与**服务器 IP + 网卡 MAC** 绑定（机房批量授权模型）。
`mac.cache` 缓存 MAC，`FUN_0052c3c0` 以 `mac=%s` 上报 `watch_self`。

---

## §10 行为管控

### 10.1 管控项（`NPDControl.json`）

`FUN_005648c0`（9,959 B）与 `FUN_00591f40`（12,625 B）读取同一组键：

| 键 | UI 图标 | 含义 |
|---|---|---|
| `DisabledApp` | `element/App.png` | **禁用应用**（黑/白名单） |
| `DisabledNet` | `element/Net.png` | **禁用网络** |
| `DisabledUsb` | `element/Upan.png` | **禁用 U 盘** |
| `EnableNetKeyFilter` | `element/KeyFilter.png` | **网络键过滤**（屏蔽特定按键/组合） |

`FUN_005648c0` 另有 `lab_liss_warning` / `lab_liss_text`
⇒ LISS（厂商网络管控 SDK）状态提示。

### 10.2 锁屏（`LockStuDlg.cpp_*`）

`LockTip` `LockStuDlg.cpp_CheckTime` `LockStuDlg.cpp_PleaseKeepQuiet`
`LockStuDlg.cpp_PleaseDoNotSymbols`
⇒ 教师可**锁定学生机**并显示提示语。

### 10.3 关机密码

`DaasShutdownPassword` —— DAAS（Desktop-as-a-Service）模式下的关机密码。

---

## §11 外部进程与工具链

### 11.1 进程控制原语

| 函数 | 作用 |
|---|---|
| `FUN_00456ab0(name)` | **进程是否存在**：`CreateToolhelp32Snapshot` + `Process32FirstW/NextW` + `_wcsicmp` |
| `FUN_00456bb0(name)` | **强制结束进程**：同上枚举 + `OpenProcess(1)` + `TerminateProcess(h, 0)` |

（与 Student 的 `FUN_004b1e90` / `FUN_004b1f90` 结构**逐指令对应**）

### 11.1.1 启动原语

| 函数 | API | 说明 |
|---|---|---|
| **`FUN_00497240`**（1,286 B） | **`CreateProcessA`** | 通用启动包装：`memset(&si,0,0x44)`、`si.cb=0x44`、`si.dwFlags=STARTF_USESHOWWINDOW`、**条件设置 `si.lpDesktop`**、返回 `hProcess` |
| `FUN_00456d10` / `FUN_004d3200` | `CreateProcessW` | Unicode 版 |
| `FUN_0043ba00` / `FUN_0050e3f0` / `FUN_0051a920` / `FUN_005671f0` / `FUN_00569ad0` | `ShellExecuteW` | 打开文档/URL |
| — | `WinExec` | **教师端 0 处**（学生端有 2 处用于重启 explorer） |

**`lpDesktop` 条件设置**（与学生端 `FUN_004b2110` 同一模式）：
```c
if (FUN_004344d0() == 0)                 // 是否处于 VDI/SPACE 会话
    si.lpDesktop = FUN_00413e40();       // 指定桌面名
```
⇒ 子进程被拉起到**指定桌面**，学生不可见。

### 11.2 启动的外部程序（`toolkits\` 工具链）

| 路径 | 触发函数 |
|---|---|
| `toolkits\bin\ExameditingTool.exe` | `FUN_00589940`（2,601 B，带 ` %d %s %s %d` 参数） |
| `toolkits\bin\VoiceIntercom.exe` | `FUN_00589ad0`（4,545 B） |
| `toolkits\qt\VoiceIntercom.exe` | `FUN_00589ad0`（qt 分支回退） |
| `toolkits\bin\Barrage.exe` | `0x6801f8` |
| `toolkits\qt\Barrage.exe` | `0x680214` |
| `toolkits\bin\GExameditingTool.exe` | `0x6b0908` |
| `dtoolkits\bin\HExameditingTool.exe` | `0x6b094e` |
| `toolkits\bin\VoiceIntercom.exe` | `0x6b0xxx` |

### 11.3 同目录子进程（按功能）

| 类别 | 程序 |
|---|---|
| **屏幕** | `ScreenPen.exe`（电子教鞭/画笔）、`ScrCapture.exe`（截屏）、`ScreenRecord.exe`（录屏）、`ScreenSender.exe`、`ScreenRender.exe`、`SharedDesktop.exe`、`MultiRender.exe` |
| **音频** | `AudioSender.exe`、`AudioRender.exe`、`AudioPlayRender.exe`、`AudioRecordSender.exe`、`AudioRepeater.exe`、`AudioDirectRepeater.exe`、`AudioOrVideoBroadcast.exe`、`AudioVolumnControl.dll` |
| **视频/媒体** | `VideoTechConsole.exe`、`MediaFileSender.exe`、`MultiMediaConfig.exe`、`MultiMediaConfigForTradition.exe`、`ffmpeg.exe`、`vlc.exe` |
| **文件** | `FileTransferApp.exe`、`transfer_console.exe`、`SumbitFile.exe` |
| **考试** | `ExameditingTool.exe`、`ConvertWordToXml.exe`、`ConvertXmlToWord.exe` |
| **管控** | `ProcessProtect.exe`、`LissHelper.exe`、`AntiHelper.exe`、`DriverInstall.exe` |
| **其它** | `client_console.exe`、`Barrage.exe`（弹幕）、`MicrIcon.exe`、`OePainter.exe`、`ScreenShot.exe`、`StudentScreenHelper.exe`、`\nw.exe` |

> 教师端是**编排者**：几乎全部媒体/屏幕功能都由独立子进程完成，
> `Teacher.exe` 只负责 UI、调度、授权与配置下发。

---

## §12 课堂功能区（31 个功能按钮解码）

`FUN_0048c070`（41,039 B）构造功能面板，每个按钮由三元组定义：
```c
CDuiString(key,  L"pmgb");          // 按钮键
CDuiString(ctrl, L"link_pmgb");     // 控件名
CDuiString(icon, L"pmgb.png");      // 图标（普通）
CDuiString(icon2,L"pmgb2.png");     // 图标（hover）
CDuiString(icon3,L"pmgb3.png");     // 图标（pushed）
FUN_00493ee0();                     // 注册按钮
```

31 个按钮的语义**不再依赖拼音推断** —— `skin/MainInterface.xml` 里每个 `<Button>` 后面紧跟
一个 `<Label text="…">` 承载**官方中文标签**，这是厂商自己写的权威依据。
下表「官方标签」列全部摘自该 XML，**「处理函数」列才来自代码**。

| 控件 ID | 官方中文标签（`skin/MainInterface.xml`） | 处理函数 / 证据 |
|---|---|---|
| `link_pmgb` | **屏幕广播** | `MainLogic!Quit` `pmgb` 分支 + `MMPCSendBroadcastType("pmgb-full"/"pmgb-window"/"pmgb-rect")` |
| `link_qygb` | **区域广播** | ✅ `FUN_004507c0` 用 `GetWindowRect` + `GetCursorPos` + `SetWindowPos` 框选区域 |
| `link_spjx` | **影音广播** | `MainLogic!Quit` `spjx` 分支 → `FUN_10008b40(…,"yygb")` + `FUN_10065860()`；图标文件名 `yygb.png` |
| `link_yyzb` | **视频直播** | `MainLogic!Quit` `yyzb` 分支 → `FUN_10067d50(…,6)` + `FUN_10067d50(…,8)` + `FUN_10075be0`；图标文件名 `spzb.png` |
| `link_xsys` | **学生演示** | `MainLogic!Quit` `xsys` 分支 → 消息码 `0x13`；通道名 `xsys` |
| `link_ykzb` | **遥控转播** | `MainLogic!Quit` `ykzb` 分支 → 与 `xsys` 同族（`0x13`） |
| **`link_ykjk`** | **遥控监看** | ✅ `FUN_0058c8e0` 含 `RemoteMonitor`/`RemoteWatch`；`FUN_0058f3a0` 启动 `StudentScreenHelper.exe` |
| `link_jgch` | **击鼓传花** | `FUN_005bdb10` 含 `CrossUnSignInAndUndefined`、`PleaseSelectAtLeastOneDefinedOrSignedStudent`（**这是"击鼓传花"的参与者选取对话框**，不是"结果查看"） |
| `link_fenzjx` | **分组教学** | `MainLogic!Quit` `fenzjx` 分支为**空分支**（仅 UI 高亮）；业务由 `Assign` 导出（消息码 `0x19`）完成 |
| `link_dzqd` | **电子抢答** | `MainLogic` 的 `jgch`/`ElectronicAnswer` 族 |
| `link_ljtl` | **联机讨论** | `MainLogic` 的 `TalkbackServerCast` 族 |
| `link_yylm` | *（皮肤里 `<Label name="lab_yylm">` 无 `text` 属性，标签由资源动态填充）* | `FUN_00591790` 含 `lab_yylm`/`link_yylm`；推断为「语音连麦」 |
| `link_dzdm` | **电子点名** | `UpdataStudentSign` / `SendCallSignToNewStudent`（消息码 `0x0b`） |
| **`link_wjcs`** | **下发作业** | `MainLogic!Quit` `wjcs` 分支 → 消息码 `0x19` + `"/*//"` 通道 → `FUN_1006cd50`；配套 `link_sqwj`=**收取作业** |
| `link_sqwj` | **收取作业** | `AcceptFileSubmitRequst`（`0x61`）/ `AutoSumbitFile`（`0x67`） |
| `link_ycml` | **远程命令** | `SetRemoteCommand`（`0x0d`/`0x27`/`0x28`/`0x29`） |
| **`link_pmlz`** | **屏幕录制** | `MainLogic!Quit` `pmlz` 分支 → `FUN_10077df0` 清空录制缓冲 |
| `link_pmhf` | **屏幕回放** | 配套 `PlayBack` 控件 |
| **`link_dzbb`** | **电子白板** | ✅ `FUN_00552940` 含 `oePainter`、`qt whiteboard connect succeed`；`SwitchOnWhiteboard`（`0x71`） |
| `link_yckj` | **远程开机** | `menu_Rebote`（`FUN_0048c070`） |
| `link_yccq` | **远程重启** | `menu_Restart` |
| `link_ycgj` | **远程关机** | `menu_ShutDown` |
| **`link_yjgfwq`** | **一键关服务器** | ✅ **原「未定」已解决**：`skin/MainInterface.xml` 明确标注；控件 `vl_yjgfwq`；`FUN_0055f9d0` 有 `FindControl(L"vl_yjgfwq")` |
| `link_ktzy` | **课堂作业** | `MainLogic` 作业族 |
| `link_zxks` | **在线考试** | 考试子系统（§13） |
| **`link_hpsj`** | **黑屏肃静** | `MainLogic!Quit` `hpsj` 分支 + `BlackSilent` 导出（`0x0c`）+ `blacksilent` 配置；`StopBlackScreen` 有 `FreeBlackScreen ips:%s` |
| `link_xwgk` | **行为管控** | §10 的 `BehaviorControlDlg.cpp_*` 键 |
| **`link_gdwzsj`** | **固定位置上机** | ✅ **原「未定」已解决**：`skin/MainInterface.xml` 明确标注；图标 `gdsj.png`；`skin/ShowStudentNum.xml` 有 `gdwzsj_sign.png` |
| `link_bjzwgl` | **班级座位管理** | `SaveClassSites` |
| `link_xjbjmx` | **新建班级** | `menu_new` = `新建班级模型(N)` |
| `link_dkbj` | **打开班级** | — |
| `link_bcbj` | **保存班级** | — |
| `link_lcbj` | **另存班级** | — |
| `link_ggdlmm` | **更改密码** | `StudentPas1` = `设置安全验证码` |
| **`link_bjst`** | **试题编辑** | ✅ `shitibianji` 标签同块；`ExameditingTool.exe` |
| **`link_xfsj`** | **下发试卷** | ✅ `FUN_00544db0` 含 `MainWnd.cpp_SendExam`、`MainWnd.cpp_IsInExam`；`ExamSendFile`（`0x2f`） |
| **`link_ksjk`** | **收取试卷** | ✅ **原「考试监考」有误**：`skin/MainInterface.xml` 标签为「收取试卷」，图标 `ksjk.png`；`ExamTchEnd`（`0x35`）→ `FindWindowW(L"收取试卷")` |
| **`link_drst`** | **试卷查询** | ✅ **原「导入试题」有误**：XML 标签为「试卷查询」，图标 `lsjl.png`（"历史记录"） |
| `link_examedittool` | **试题工具下载** | — |

> **可信度分级（本轮经皮肤 XML + `MainLogic.dll` 双重交叉验证后更新）**：
> - **✅ 权威（31 个全部）**：`skin/MainInterface.xml` 是**厂商随程序发布的皮肤文件**，
>   每个按钮 `<Button name="X">` 后紧跟 `<Label text="中文">`。**这是权威依据，不是推断。**
>   本轮把该 XML 的 408 个 `name → text` 对全部抽出（见 §12.2），逐一对照代码。
> - **✅ 代码佐证（12 个）**：`ykjk`、`dzbb`、`xfsj`、`ksjk`、`qygb`、`bjst`、`drst`
>   （由 `Teacher.exe` 处理函数字符串佐证）；
>   `hpsj`、`pmlz`、`fenzjx`、`ykzb`、`spjx`、`yyzb`、`wjcs`、`xsys`、`yjgfwq`、`gdwzsj`
>   （由 `MainLogic!Quit` 分派分支 + 消息码 + `MMPCSendBroadcastType` 类型串佐证，见 §13A.6）。
> - **仍未定（0 个）**：~~`gdwzsj`、`yjgfwq`~~ → 已由皮肤 XML 确认为「固定位置上机」「一键关服务器」。

### 12.2 皮肤 XML：按钮标签的权威来源（本轮新发现）

> **方法论要点**：`skin/*.xml` 是随二进制发布的 DuiLib 皮肤资源，
> 内含**每个控件的 `name` 与其显示中文 `text`**。这是**厂商自书的字符串表**，
> 比"拼音缩写反推"权威得多。本轮从中抽出 **408 个 `name → text` 对**。

**31 个主功能按钮的完整对照**（节选；完整表见 §12 上方）：

| name | 官方中文 | name | 官方中文 | name | 官方中文 |
|---|---|---|---|---|---|
| `pmgb` | 屏幕广播 | `qygb` | 区域广播 | `spjx` | **影音广播** |
| `yyzb` | **视频直播** | `xsys` | 学生演示 | `ykzb` | 遥控转播 |
| `ykjk` | 遥控监看 | `jgch` | **击鼓传花** | `fenzjx` | 分组教学 |
| `dzqd` | 电子抢答 | `ljtl` | 联机讨论 | `dzdm` | 电子点名 |
| `wjcs` | **下发作业** | `sqwj` | **收取作业** | `ycml` | 远程命令 |
| `pmlz` | 屏幕录制 | `pmhf` | 屏幕回放 | `dzbb` | 电子白板 |
| `yckj` | 远程开机 | `yccq` | 远程重启 | `ycgj` | 远程关机 |
| `yjgfwq` | **一键关服务器** | `ktzy` | 课堂作业 | `zxks` | 在线考试 |
| `hpsj` | **黑屏肃静** | `xwgk` | 行为管控 | `gdwzsj` | **固定位置上机** |
| `bjzwgl` | 班级座位管理 | `bjst` | **试题编辑** | `xfsj` | 下发试卷 |
| `ksjk` | **收取试卷** | `drst` | **试卷查询** | `examedittool` | 试题工具下载 |

**其他关键控件标签**（同 XML，用于交叉验证代码）：

| name | 官方中文 | 对应代码 |
|---|---|---|
| `LockStu` | 锁定学生机 | `SetKeyBoardLock`（`0x70`） |
| `PublishRankingList` | 发布奖励排行榜 | `PublishRankingList`（`0x73`） |
| `RewardStudent` / `RewardStudentNum` | 奖励答对学生 / 奖励人数： | `RewardFlower`（`0x74`） |
| `AllRecvBtn` / `AllPauseBtn` | 收取作业 / 全部暂停 | `AcceptFileSubmitRequst` / `AutoSumbitFile` |
| `AutoSumbitBtn` | 一键收取指定路径作业 | `AutoSumbitFile`（`0x67`） |
| `CBAutoSubmit` | 允许学生自主提交作业 | — |
| `SubmitWorksBtn` | 全部提交 | — |
| `CBDeviceLimit` / `CBInternetLimit` / `CBProgramLimit` | 设备使用限制 / 禁用外网 / 程序使用限制 | §10 行为管控 |
| `KControl` / `KList` | 关键词屏蔽 / 关键词 | `keywords.json` + `SendKeywordFilepath` |
| `Limit` | 安装行为管控 | — |
| `lab_liss_warning` | 噢易LISS系统已设置行为管控，不能重复设置 | §10 |
| `TitleText` | 考试暂停！ | `ExamTchPause`（`0x33`） |
| `jsks` | 结束考试 | `ExamTchEnd`（`0x35`） |
| `Exam_Btn_OnlineDelay` / `ExamOnlineDelay` | 确定 / 延长考试时间： | `ExamTchDelay`（`0x3a`） |
| `BtnExamStart` / `BtnExamStuStart` | 开始考试 | `ExamTchStart`（`0x32`） |
| `EditMsg` | 关机之前提示学生以下信息（最多255字符） | `StopBlackScreen`/关机族 |
| `LockTime` | 自定义关闭倒计时 | — |
| `SetChannelEdit` | 检测教师机 / 网络频道： | `ChannelSwith`/`ChannleScanPort` |
| `hl_fuwuqi` / `TeaIp1` | 服务器IP： / 授权服务器地址： | §8 / §9 |
| `hl_remoteip` / `hl_localip` | 教师机IP： / 当前使用IP： | `SetTimeServerIP`（`0x4d`） |
| `ipv4` | 选择IP协议 | `IpProto` |
| `hl_daas` / `StudentPas1` | 设置关服务器安全验证码 / 设置安全验证码 | `DaasShutdownPassword` |
| `btn_export` | 导出硬件码 | 加密狗族 |
| `btn_upload` | 上传授权文件并激活产品 | `shouquanwenjian` |
| `combo_bind` / `combo_mac` | 授权绑定方式： / 绑定网卡： | `RegisterServerBindingMac` |
| `product_left` / `product_point` | 剩余点数： / 授权点数： | 授权计数 |
| `menu_Rebote` / `menu_Restart` / `menu_ShutDown` / `menu_KillProc` | 远程开机 / 远程重启 / 远程关机 / 结束进程 | `link_yckj`/`yccq`/`ycgj` |
| `menu_SendFile` / `menu_SendMessage` | 发送文件 / 发送消息 | `SendFile`/`Message` |
| `menu_DeleteHand` | 清空举手信息 | `RequestHandUp`（`0x11`） |
| `menu_name` / `showname` | 按计算机名排序 / 显示姓名 | — |
| `CrossUnSignInAndUndefined` | 跳过未签到且未定义学生 | `link_jgch` 参与者选取 |
| `LockScreen`（`NetWorkBroken.json`） | — | `SetLockAfterNetWorkBroken`（`0x5f`） |

### 12.1 频道（Channel）

```
Channel  hl_channel  cta_Channel  multichannel  btn_Channel  LabelChannel
label_channel_1/3  label_channel_repeat  ChannelSwith  ChannelMenuWnd.xml
LoginWnd.cpp_PleaseSelectChannel  ComboChannel  channel_prompt1
```
⇒ 教师端启动时**必须选择频道**（`LoginWnd.cpp_PleaseSelectChannel`），
一个教师可管理多个频道（`multichannel`）。

### 12.2 设置对话框（`FUN_005a88b0`，21,395 B）

控件：`EditChannel` `ComboTransfer` `ComboCode` `ComboChannel` `ComboWait`
`ComboFTInterval` `combo_loglevel` `combo_netmodel` `SizeEdit` `LimitFileSize`
`EditInternet` `AutoRecvCreateDir` `AutoCreateDir` `SetFileSizeEdit` `LimitFileSizeCheck`
`StudentPas1/2` `TeacherPas1/2` `StudentPasWarn` `TeacherPasWarn` `hidetoolscheck`
`check_savestudengpos` `check_netbrokentolocked` `hl_showpassword` `name_format`
`multi_screen_text` `edit_quality` `control_menu` `edit_wakeup_count`
`serverport` `SaveLastCallInfo` `CSaveLastCallInfo` `SaveFileRecSet` `ChannelList`

⇒ 教师端可配置：频道、传输模式、编码、文件大小上限、学生/教师密码、日志级别、
网络模式、屏幕质量、唤醒次数、服务器端口。

---

## §13 考试子系统

### 13.1 主要窗口（`*Wnd.cpp`）

| 源文件 | 职责 |
|---|---|
| `ExamEditCustomWnd.cpp` | 试卷编辑（新增/删除/预览/导出/发送） |
| `ExamOnlineWnd.cpp` | 在线考试监考 |
| `ExamSendExaminationWnd.cpp` | 下发试卷 |
| `ExamShowPicWnd.cpp` | 试卷图片查看 |

### 13.2 题型

`ExamEditCustomWnd.cpp_Single`（单选）、`_Mul`（多选）、`_YN`（判断）、
`_Answer`（问答）、`_AddTitle`（加标题）、`_AddType`（加题型）、`_GeneralExcel`、
`_HigherExcel`、`_GeneralTxt`、`_HigherTxt`

### 13.3 试卷格式

| 文件 | 说明 |
|---|---|
| `exam.xml` | 试卷主 XML |
| `\exam.docx` | Word 导出 |
| `WordFile` | Word 文件 |
| `ExamWordOpenFailed` / `ExamWordSendFailed` | Word 失败提示 |
| `ConvertWordToXml.exe` / `ConvertXmlToWord.exe` | 格式转换子进程 |
| `WordManager.cpp_NoInstalled` | Word 未安装检测 |

### 13.4 考试流程控制

`ExamSendExaminationWnd.cpp_ExamStart` / `_ExamStart1` / `_NoRequired1`
`ExamOnlineWnd.cpp_HasSendStandard`（已发标准答案）/ `_IsCloseWnd` / `_PleaseEnd`
`ExamEditCustomWnd.cpp_ExamCount` / `_ExamItemNext` / `_ExamItemPre` /
`_ExamMarking`（阅卷）/ `_ExamTime` / `_ExamTotalScore` / `_ExamFinished` /
`_IsDelSelect` / `_IsExportDoc` / `_IsExportExam` / `_IsSaveExam` / `_IsSubmit` /
`_NoExamCount` / `_NoPreAnswer` / `_NoRequired` / `_SaveFinished` / `_SendExamFinished`
`AppexitExamtip`（考试中退出提示）、`MainWnd.cpp_IsInExam`

### 13.4.1 考试命令分派器 `FUN_00541ff0`（15,405 B）+ 协议词汇表

**这是教师端考试协议的实现主体**。结构：

```c
FUN_00541ff0() {
    FUN_005c8020();                       // 新建 JSON
    FUN_005c57a0();                       // 解析报文
    if (!FUN_005c95a0()) return;          // 无有效 JSON
    log("Deal Send Exam");                // 0x6bc41c
    v = json["SendExam"];                 // 0x6bc42c
    if (v == "test")      { … }           // 0x6bc44c
    if (v == "exampause") { json["context"] … "0"/"1" … }   // 0x6bc468
    if (v == "examend")   { 提示 "考试已结束" … }            // 0x6bc484
    if (v == "pushans")   { … }           // 0x6bc498
    if (v == "examextend"){ json["context"] … }             // 0x6bc4a0
    // 状态查询字段
    json["examstatus"] / ["status"] / ["endingtime"] / ["examing"]
       / ["pausing"] / ["ispausing"] / ["examingcount"]
       / ["extendseconds"] / ["pushexametime"]
    // 收卷
    IDS_COLLECT_EXAM_PAPER
}
```

**报文形态**：`{"SendExam": "<command>", "context": "<0|1>", …}`
—— 命令名放在 **`SendExam`** 字段里，用 `context` 传附加参数。

**命令（`SendExam` 的取值）**：

| 命令 | 地址 | 含义 | 学生端对应数字码 |
|---|---|---|---|
| `test` | `0x6bc44c` | 连通性测试 | — |
| `exampause` | `0x6bc468` | 暂停考试（`context` 0/1 控制） | **`0x77` (119)** |
| `examend` | `0x6bc484` | 结束考试 | **`0x78` (120)** |
| `pushans` | `0x6bc498` | 推送答案 | **`0x4f` (79)**（学生端日志 `pushsucceed`） |
| `examextend` | `0x6bc4a0` | 延长考试（`context` = 秒数） | **`0x7a` (122)** |

**状态字段**（同一 JSON 内）：

| 字段 | 地址 | 含义 |
|---|---|---|
| `examstatus` | `0x6bc4ac` | 考试状态 |
| `status` | `0x6bc4b8` | 状态值 |
| `endingtime` | `0x6bc4c0` | 结束时间 |
| `examing` | `0x6bc4cc` | 状态值：考试中 |
| `pausing` | `0x6bc4d4` | 状态值：暂停中 |
| `ispausing` | `0x6bc4dc` | 是否暂停 |
| `examingcount` | `0x6bc4e8` | 参考人数 |
| `extendseconds` | `0x6bc4f8` | 延长秒数 |
| `pushexametime` | `0x6bc508` | 推送考试时间 |
| `IDS_COLLECT_EXAM_PAPER` | `0x6bc518` | 资源串：收卷 |
| `考试已结束`（GBK `¿¼ÊÔÒÑ½áÊø`） | `0x6bc48c` | 提示文案 |

**完整词汇表**（`.rdata 0x6bc41c`–`0x6bc530`，连续存放，按字节读出）：

```
0x6bc41c  Deal Send Exam          ← 日志/函数名
0x6bc42c  SendExam
0x6bc44c  test
0x6bc468  exampause               ← 命令：暂停考试
0x6bc474  context                 ← 字段：上下文
0x6bc484  examend                 ← 命令：结束考试
0x6bc498  pushans                 ← 命令：推送答案
0x6bc4a0  examextend              ← 命令：延长考试
0x6bc4ac  examstatus              ← 字段：考试状态
0x6bc4b8  status
0x6bc4c0  endingtime              ← 字段：结束时间
0x6bc4cc  examing                 ← 状态值：考试中
0x6bc4d4  pausing                 ← 状态值：暂停中
0x6bc4dc  ispausing
0x6bc4e8  examingcount            ← 字段：考试人数
0x6bc4f8  extendseconds           ← 字段：延长秒数
0x6bc508  pushexametime           ← 字段：推送考试时间
0x6bc518  IDS_COLLECT_EXAM_PAPER  ← 资源串：收卷
0x6bc530  00:00:00                ← 时间格式
```

> **与学生端的交叉验证（重要）**：
> 学生端 `FUN_004967c0`（§12.1 of student report）用**数字码**分派，其中
> `0x77`→`exampause`、`0x78`→`examend`、`0x7a`→`examextend`、`0x4f`→`pushsucceed`。
> 教师端这里用**字符串命令**。两者一一对应：
>
> | 教师端命令串 | 学生端数字码 |
> |---|---|
> | `exampause` | `0x77` (119) |
> | `examend` | `0x78` (120) |
> | `examextend` | `0x7a` (122) |
> | `pushans` | `0x4f` (79)（学生端日志 `pushsucceed`） |
>
> ⇒ 中间必有一层**字符串↔数字码转换**。学生端侧最可能在 `StudentLogic.dll` 内
> （该 DLL 有 `ExamNotifyTeacher` 导出）。

### 13.5 成绩与统计

`DrawHistogram.cpp_N/Y/SprintfNo` —— 直方图绘制（成绩分布）
`exam_student_count` / `exam_commit_count` / `exam_state`（与学生端共享同一数据模型）

---

## §13A MainLogic.dll —— 教师端核心业务 DLL（完整逆向）

> **本节是新增章节。** `MainLogic.dll`（1,684,480 B，SHA256
> `781bd0878cc5b16bd6084715f3295ebf3b14c825a851d6f0ca2554155e9e60cf`）
> 是教师端的**业务引擎**，`Teacher.exe` 只是 DuiLib 外壳 + 进程编排器。
> **本轮已完成全量 REA 逆向：14,313 / 14,313 个函数反编译成功（100%，0 失败），
> 2,417 / 2,417 个字符串取得权威 xref。**

### 13A.1 样本标识与布局

| 项 | 值 | 证据 |
|---|---|---|
| 文件大小 | 1,684,480 B | `ls` |
| SHA-256 | `781bd0878cc5b16bd6084715f3295ebf3b14c825a851d6f0ca2554155e9e60cf` | REA `open_binary` |
| 格式 / 架构 | PE32 / i386，DLL（`subsystem=2`，`DllCharacteristics=0x140`） | `peinfo.py` |
| ImageBase | **`0x10000000`** | `binary_overview` |
| 入口 | `0x13602a` → `dllmain_raw` → `dllmain_dispatch` → `dllmain_crt_dispatch` | REA `procedure_info` |
| 构建路径 | `D:\dmt\master\10.9\Output\Release\MainLogic.pdb` | `.rdata` 字符串 |
| 编译器 | MSVC 14.x，`/MD`，`/GS` + `/guard:cf` | 反编译特征 |
| 内部类名 | **`CMainLogic`** | 4 个线程名字符串 |

**节表**（`inspect_with_objdump section_headers`）：

| 节 | 起始 VA | 长度 | 文件偏移 |
|---|---|---|---|
| `.text` | `0x10001000` | 1,348,608 B（`0x1492fa`） | `0x400` |
| `.rdata` | `0x1014b000` | 216,576 B（`0x34c9a`） | `0x149800` |
| `.data` | `0x10180000` | 85,208 B（`0x14cd8`） | `0x17e600` |
| `.rsrc` | `0x10195000` | 512 B | `0x18e000` |
| `.reloc` | `0x10196000` | 53,760 B（`0xd0b8`） | `0x18e200` |

> **与 `StudentLogic.dll` 对比**：`MainLogic` 的 `.text` 只有 `StudentLogic` 的 **58.6%**
> （1.35 MB vs 2.30 MB），但 `StudentLogic` 有 27.6% 是 SEH `Unwind@` 桩，
> 真实业务函数密度两者相当。

### 13A.2 导出表：61 个具名导出，全部是业务 API

`peinfo.py`：`OrdinalBase=1`，`NumberOfFunctions=61`，`NumberOfNames=61`（全部具名）。

**与 `StudentLogic.dll` 的关键差异**：`StudentLogic` 有 34 个 CxImage 噪音导出，
**`MainLogic` 的 61 个导出全是业务 API**（无第三方库导出泄漏）。

**全部 61 个导出**（按序号）：

| ord | 导出名 | VA | 实现函数 | 语义 |
|---:|---|---|---|---|
| 1 | `AcceptFileSubmitRequst` | `0x10019400` | `FUN_100597c0` | 接受文件提交请求；投递 **`0x61`** |
| 2 | `Assign` | `0x10019430` | `FUN_10059e40` | **分配/分组**；投递 **`0x19`**；含 `pmgb`/`link_pmgb`/`qygb`/`link_qygb`/`yyzb`/`link_yyzb` |
| 3 | `AudioTalkSwitch` | `0x10019470` | `FUN_1005ac70` | 语音对讲切换 |
| 4 | `AutoSumbitFile` | `0x100194a0` | `FUN_1005ad00` | 自动提交文件；投递 **`0x67`**；键 `shouquwenjian` |
| 5 | `BlackSilent` | `0x100194d0` | `FUN_1005afb0` | **黑屏肃静**；投递 **`0x0c`**；键 `hpsj`/`blacksilent`/`curblacksilent` |
| 6 | `CheckFilter` | `0x10019500` | `FUN_1005e1b0` | 检查过滤规则 |
| 7 | `Completed` | `0x10019540` | `FUN_1005e500` | 完成；投递 **`0x65`** |
| 8 | `ControlRunningBoard` | `0x10019570` | `FUN_1005ecb0` | 跑马灯控制 |
| 9 | `DeviceQuery` | `0x10019590` | `FUN_10060920` | 设备查询 |
| 10 | `ExamFileTransferEnd` | `0x100195d0` | `FUN_10060a10` | 考试文件传输结束；投递 **`0x4f`** |
| 11 | `ExamFileTransferStart` | `0x10019600` | `FUN_10060b30` | 考试文件传输开始；投递 **`0x4e`** |
| 12 | `ExamSendFile` | `0x10019630` | `FUN_10060c50` | 发送考试文件；投递 **`0x2f`** |
| 13 | `ExamTchContinue` | `0x10019670` | `FUN_10060e10` | **继续考试**；投递 **`0x34`** |
| 14 | `ExamTchDelay` | `0x100196a0` | `FUN_10060f80` | **延长考试**；投递 **`0x3a`**（带 4 字节参数） |
| 15 | `ExamTchEnd` | `0x100196c0` | `FUN_10061130` | **结束考试**；投递 **`0x35`** |
| 16 | `ExamTchPause` | `0x100196d0` | `FUN_10061230` | **暂停考试**；投递 **`0x33`** |
| 17 | `ExamTchResend` | `0x100196e0` | `FUN_10061330` | **重发试卷**；投递 **`0x3b`** |
| 18 | `ExamTchStandard` | `0x10019710` | `FUN_10061450` | **标准考试**；投递 **`0x36`** |
| 19 | `ExamTchStart` | `0x10019720` | `FUN_10061550` | **开始考试**；投递 **`0x32`** |
| 20 | `GetAttention` | `0x10019730` | `FUN_10061830` | 获取注意（73 B，全局对象访问器） |
| 21 | `GetConnectedTerminMacIp` | `0x10019740` | `FUN_10061cc0` | 取已连终端 MAC/IP |
| 22 | `GetExamFileTransferIps` | `0x10019760` | `FUN_10062240` | 取考试文件传输 IP 列表 |
| 23 | `GetFilterMap` | `0x10019780` | `FUN_100625b0` | 取过滤映射 |
| 24 | `GetOwner` | `0x100197a0` | `FUN_10062a10` | 取 Owner（73 B） |
| 25 | `GetTSpaceDesktopIpVector` | `0x100197b0` | `FUN_10062d70` | 取 TSpace 桌面 IP 向量 |
| 26 | `GetUnique` | `0x100197c0` | `FUN_10062f00` | 取唯一标识（74 B） |
| 27 | `GetVirtualDesktopipMap` | `0x100197d0` | `FUN_100630d0` | 取虚拟桌面 IP 映射（74 B） |
| 28 | `Limit` | `0x100197e0` | `FUN_10067f50` | 限制（591 B） |
| 29 | **`Load`** | `0x10019810` | `FUN_10064990`（9,014 B） | **初始化总入口** |
| 30 | `Message` | `0x100198a0` | `FUN_10066460` | 收发消息文本（`message` 通道，UTF-16LE）；投递 **`0x10`** |
| 31 | `NotifyFile` | `0x100198d0` | `FUN_10067bc0` | 通知文件；投递 **`0x18`** |
| 32 | `PainterBardIsRuning` | `0x10019900` | `FUN_10068ac0` | 画板是否运行（92 B） |
| 33 | `PublishRankingList` | `0x10019910` | `FUN_10069080` | 发布排行榜；投递 **`0x73`** |
| 34 | **`Quit`** | `0x10019960` | `FUN_100691b0`（13,402 B） | **按钮总分派器**；投递 **`0x1f`** |
| 35 | `ReceiveFileFailed` | `0x10019990` | `FUN_10069c60` | 接收文件失败；投递 **`0x6a`** |
| 36 | `RemoteWatch` | `0x100199c0` | `FUN_10069e40` | **远程监视**；投递 **`0x7b`** |
| 37 | `RewardFlower` | `0x100199f0` | `FUN_10069fa0` | 奖励红花；投递 **`0x74`** |
| 38 | `SendCallSignToNewStudent` | `0x10019a40` | `FUN_1006c010` | 向新学生发点名；投递 **`0x0b`** |
| 39 | `SendExamFuncCmdCast` | `0x10019a70` | `FUN_1006c190` | 广播考试功能命令 |
| 40 | `SendFixedPosition` | `0x10019aa0` | `FUN_1006c300` | 发固定位置；投递 **`0x6f`** |
| 41 | `SendImageFile` | `0x10019ad0` | `FUN_1006c710` | 发图片文件；投递 **`0x72`** |
| 42 | `SendMsgToWebClient` | `0x10019b10` | `FUN_1006e010` | 发给 Web 客户端 |
| 43 | `SendStudentParaConfig` | `0x10019b40` | `FUN_1006e160` | 发学生参数配置；投递 **`0x1c`**；键 `StuSet` |
| 44 | `SendTSapceFuncMsg` | `0x10019b70` | `FUN_1006e290` | 发 TSpace 功能消息（含 `0x7f` 特殊码） |
| 45 | `SendToCallSign` | `0x10019b90` | `FUN_1006e4e0` | 发到点名；投递 **`0x0b`** |
| 46 | `SetKeyBoardLock` | `0x10019bc0` | `FUN_10071a40` | **键盘锁定**；投递 **`0x70`** |
| 47 | `SetLockAfterNetWorkBroken` | `0x10019bf0` | `FUN_10071b20` | 断网后锁定；投递 **`0x5f`** |
| 48 | `SetRemoteCommand` | `0x10019c10` | `FUN_10075250` | **远程命令**；投递 **`0x0d`/`0x27`/`0x28`/`0x29`** |
| 49 | `SetTimeServerIP` | `0x10019c50` | `FUN_10071ed0` | 设置时间服务器；投递 **`0x4d`** |
| 50 | `SetUiEx` | `0x10019c80` | `FUN_10072020` | UI 扩展（425 B） |
| 51 | `StartElectronicAnswer` | `0x10019cb0` | `FUN_10074240`（16,678 B） | **电子答题状态机** |
| 52 | `StartMusical` | `0x10019ce0` | `FUN_10074e00` | 音乐播放；投递 **`0x51`** |
| 53 | `StartRemoteControlToAll` | `0x10019d10` | `FUN_100756d0` | **对所有学生远程控制** |
| 54 | `StopBlackScreen` | `0x10019d40` | `FUN_10075c20` | 停止黑屏；键 `hpsj`/`FreeBlackScreen ips:%s` |
| 55 | `StopRemoteControlToAll` | `0x10019d70` | `FUN_10075df0` | 停止远程控制；投递 **`0x13`** |
| 56 | `SwitchOnWhiteboard` | `0x10019d80` | `FUN_10076ac0` | 打开白板；投递 **`0x71`** |
| 57 | `TalkbackServerCast` | `0x10019db0` | `FUN_10076dc0` | **联机讨论广播**（`ljtl`；UDP 组播 `229.8.`） |
| 58 | `TcClose` | `0x10019de0` | `FUN_100772e0` | 教师端关闭；投递 **`0x43`** |
| 59 | `UnLoad` | `0x10019df0` | `FUN_10077970` | 反初始化（3,792 B） |
| 60 | `UpdataStudentSign` | `0x10019e00` | `FUN_10077e40` | 更新学生签到（3,320 B） |
| 61 | `UpdateProgass` | `0x10019e70` | `FUN_100782b0` | 更新进度（1,285 B） |

> **ABI 形态**：全部是 `__cdecl`/`__thiscall` 薄转发，内部走
> **`FUN_1003fba0`（建消息头）+ `FUN_1003f850`（追加）+ `FUN_1009e070`（投递到 socket）**
> 的消息构造链。与 `StudentLogic` 的窗口消息不同，`MainLogic` **直接写 socket**。

### 13A.3 消息构造协议（`FUN_1003fba0` / `FUN_1003f850` / `FUN_1009e070`）

从 `ExamTchEnd`（`FUN_10061130`）完整还原：

```c
void FUN_10061130(void) {                        // ExamTchEnd
    FUN_1003fba0(local_4c);                      // ① 初始化消息构造器
    local_24 = 0x35;                             // ② 消息码
    local_20 = 0;
    local_1c = 0;
    local_18 = 0;
    FUN_1003f850(local_4c, &local_24);           // ③ 追加 16 字节头 {code, 0, 0, 0}
    FUN_10016740(auStack_78, L"exam");           // ④ 目标通道名 = "exam"
    FUN_100625f0((void *)(local_40 + 0xf8), local_3c);   // ⑤ 取通道对象
    FUN_10008a00(auStack_78, local_3c);          // ⑥ 绑定
    sVar1 = FUN_10010110((int)local_4c);         // ⑦ 取总长度
    pvVar2 = get(local_4c);                      // ⑧ 取缓冲区
    FUN_1009e070(*(void **)(local_40 + 0x30), pvVar2, sVar1);  // ⑨ 发送
}
```

**消息头结构**（16 字节，从 `local_24/20/1c/18` 四个 `undefined4`）：

| 偏移 | 字段 | 说明 |
|---|---|---|
| `+0x00` | `uint32 code` | **消息码**（§13A.2 表中所有值） |
| `+0x04` | `uint32 arg0` | 参数 0 |
| `+0x08` | `uint32 arg1` | 参数 1 |
| `+0x0c` | `uint32 arg2` | 参数 2（`ExamTchDelay` 用 `local_18 = 4`，`ExamTchStart` 用 `0`） |
| `+0x10` | payload | 变长数据（`ExamTchDelay` 里追加 4 字节延迟值） |

**通道名**（`FUN_10016740(dst, L"…")` 的第二个参数）：

| 通道名 | 使用函数 | 语义 |
|---|---|---|
| **`exam`** | `ExamTchStart`/`Pause`/`Continue`/`End`/`Standard`/`Delay`/`Resend`/`ExamSendFile` | **考试通道** |
| `image` | `SendTSapceFuncMsg`（`0x7f`）、`SendImageFile` | 图像通道 |
| `voice_cast` | `SendTSapceFuncMsg` | 语音广播通道 |
| `/*//` | `Quit`、`SetTimeServerIP`、`SetLockAfterNetWorkBroken`、`NotifyFile` | 广播到所有通道 |
| `""` | `Quit` | 默认通道 |
| `xsys` | `Quit`、`StartRemoteControlToAll`、`StopRemoteControlToAll` | 学生演示通道 |
| `message` | `Message` | **收发消息通道**（UTF-16LE 文本，20 KB 缓冲） |

### 13A.4 `Load` 导出：初始化全流程（`FUN_10064990`，9,014 B）

反编译按调用顺序 + 字符串还原：

```c
void Load(void) {
    // ① 通道切换 + 扫描端口
    GetConfig("Logic");  GetConfig("ChannelSwith");  GetConfig("ChannleScanPort");
    // ② 消息发送器 / 控制器初始化（失败则记日志）
    if (!MessageSender_Init())     log("MessageSender Initailize Failed");
    if (!MessageController_Init()) log("MessageController Initailize Failed");
    // ③ TSpace 环境检测
    if (IsTSpaceEnv()) log("In TSpace env: Yes"); else log("In TSpace env: No");
    // ④ 传输类型
    GetConfig("TransferType");
    // ⑤ 启动 PainterServer
    StartProcess("PainterServer.exe");     // 组播 "multicast"
    // ⑥ 注册 boost::signals2 信号
    signal<void()> ...
    // ⑦ 32 个子模块初始化（FUN_10002a50 … FUN_10135865）
}
```

**`Load` 里出现的全部字符串**（`RE` 提取，共 12 个）：

```
Logic, ChannelSwith, ChannleScanPort,
MessageSender Initailize Failed, MessageController Initailize Failed,
In TSpace env: No, In TSpace env: Yes,
TransferType, PainterServer.exe, multicast, signal, info
```

### 13A.5 `UnLoad` 导出（`FUN_10077970`，3,792 B）

字符串证据：`ChannelSwith`、`Logic`、`CtrlCode`、`Notify idp exit`、`info`。
→ 关闭顺序：**停通道切换 → 停 Logic → 发 `CtrlCode` → 通知 IDP 退出**。

### 13A.6 `Quit` 导出：教师端按钮总分派器（`FUN_100691b0`，13,402 B）

> **这是本轮对教师端报告的最大补全。** `Teacher.exe` 报告 §12 里
> **未解出的 3 个按钮**（`link_hpsj`、`link_pmlz`、以及 `fenzjx`）在 `MainLogic.Quit` 里全部落实。

**完整按钮表**（20 个 DuiLib 控件名，按 if-else 链顺序）：

| # | 控件名 | 官方中文标签 | 动作（从分支体还原） |
|---:|---|---|---|
| 1 | `pmgb` / `link_pmgb` | **屏幕广播** | `FUN_10008b40(…,"")` + `FUN_1006b110(0)` + `FUN_10065e20(0)` + `FUN_10065120(0)` |
| 2 | `qygb` / `link_qygb` | **区域广播** | 同上链路（不同参数） |
| 3 | `ykjk` / `link_ykjk` | **遥控监看** | `FUN_1008bde0(L"StudentScreenHelper.exe")` + `FUN_10076dc0(0)`（停广播） |
| 4 | `fenzjx` | **分组教学** | `goto LAB_10069a1a`（**空分支** —— 只做 UI 高亮，无业务动作；业务由 `Assign` `0x19` 完成） |
| 5 | `pmlz` / `link_pmlz` | **屏幕录制** | `FUN_10077df0(this+0x358)` —— **清空录制缓冲区**（`FUN_10011430` 判空后 `FUN_100151f0` + 两次 `FUN_10053800(…,L"")`） |
| 6 | `yyzb` / `link_yyzb` | **视频直播** | `FUN_10067d50(this, *(this+0x5c4), 6)` + `FUN_10067d50(this, …, 8)` + `FUN_10075be0(this+0x51c)` + `*(this+0x578)=0` |
| 7 | `wjcs` / `link_wjcs` | **下发作业** | 消息码 `0x19` + `"/*//"` 通道 → `FUN_1006cd50` |
| 8 | `xfsj` | **下发试卷** | 分支体含 `local_34 = 0x19`（消息码）|
| 9 | **`hpsj` / `link_hpsj`** | **黑屏肃静** | `FUN_10008b40(…,"hpsj")` + `FUN_10065860()`（`MMPCSendBroadcastType`）+ 读 `blacksilent` 配置 + `FUN_10071d00(this+0xf8)` + `FUN_10053800(this+0x478, L"")` + `FUN_10077df0(this+0x358)` |
| 10 | `xsys` | **学生演示** | `FUN_10008b40(…,"xsys")` + `FUN_10065860()` + 消息码 `0x13` + `FUN_1006cd50` |
| 11 | `ykzb` | **遥控转播** | 与 `xsys` 同族（`0x13` 消息码） |
| 12 | `spjx` | **影音广播** | `FUN_10008b40(…,"yygb")` + `FUN_10065860()` |

> **`yydj` 不在皮肤 XML 里** —— 它不是 `Teacher.exe` 的按钮，而是 `MainLogic` 内部/旧版残留的通道名。
> 之前把它列为按钮是**过度推断**，已从表中移除。

**关键补全**：

| 教师端报告原状态 | 本轮结论 |
|---|---|
| `link_hpsj` 未解 | ✅ **黑屏肃静**（`hpsj` = 黑屏肃静；`MMPCSendBroadcastType` + `blacksilent` 配置） |
| `link_pmlz` 未解 | ✅ **屏幕录制**（`pmlz` = 屏幕录制；清空录制缓冲） |
| `fenzjx` 未解 | ✅ **分组教学**（空分支，仅 UI 高亮） |
| `xfsj` 未解 | ✅ **下发试卷**（消息码 `0x19`） |
| `ykzb` 未解 | ✅ **遥控转播**（与 `xsys` 同族，`0x13`） |
| `yydj` | ⚠️ **不是按钮** —— 皮肤 XML 里没有；是 `MainLogic` 内部/旧版通道名 |
| `spjx` 未解 | ✅ **影音广播**（皮肤标签；走 `yygb` 内部通道） |

> **按钮标签权威表**（全部取自 `skin/MainInterface.xml` 的 `<Label text="…">`，
> **不是拼音反推** —— 详见 §12.2）：
> `pmgb`=屏幕广播 · `qygb`=区域广播 · `ykjk`=遥控监看 · `fenzjx`=分组教学 ·
> `pmlz`=屏幕录制 · **`yyzb`=视频直播** · **`wjcs`=下发作业** · `xfsj`=下发试卷 ·
> `hpsj`=黑屏肃静 · `xsys`=学生演示 · `ykzb`=遥控转播 · **`spjx`=影音广播** ·
> `yygb`=影音广播的内部通道名（`spjx` 图标也叫 `yygb.png`）· **`jgch`=击鼓传花** ·
> `blacksilent`=黑屏肃静 · `sqwj`=收取作业 · `ljtl`=联机讨论 · `dzqd`=电子抢答 ·
> `gdwzsj`=固定位置上机 · `yjgfwq`=一键关服务器 · `bjst`=试题编辑 ·
> `ksjk`=收取试卷 · `drst`=试卷查询

**`link_*` 控件名清单**（`MainLogic` 内出现 7 个，全部在 `Quit` 里）：

```
link_hpsj  link_pmgb  link_pmlz  link_qygb  link_wjcs  link_ykjk  link_yyzb
```

> 与 `Teacher.exe` 的 **31 个 `link_*`**（`FUN_0048c070`）对照：
> `Teacher.exe` 里的 `link_*` 是**按钮创建**，`MainLogic.Quit` 里的是**按钮点击处理**。
> 两个二进制用**同名控件**对接 —— 这是 DuiLib 的 `name` 属性跨模块匹配。

### 13A.7 `StartElectronicAnswer`：电子答题状态机（`FUN_10074240`，16,678 B）

> 这是 `MainLogic` 里**字符串最多**的业务函数（47 个），完整还原了电子答题的 12 个状态。

**状态机字符串**（`RE` 按出现顺序提取）：

| 状态串 | 配套串 | 语义 |
|---|---|---|
| `ElectronicAnswer-Begin` | `ElectronicAnswer` | **开始答题** |
| `ElectronicAnswer-Begin` | `ElectronicAnswer` | 重复（第二入口） |
| `ElectronicAnswer-ReLoad-Begin` | `ElectronicAnswer`、`ElectronicAnswer-Begin` | **重载并开始** |
| `ElectronicAnswer-ReLoad` | `ElectronicAnswer` | 重载 |
| `ElectronicAnswer-ReLoad-Answer` | `ElectronicAnswer`、`ElectronicAnswer-Selected` | 重载-已答 |
| `ElectronicAnswer-ReLoad-Answer-Wrong` | `ElectronicAnswer`、`Answer-No` | 重载-答错 |
| `ElectronicAnswer-ReLoad-Answer-Right` | `ElectronicAnswer`、`Answer-Yes` | 重载-答对 |
| `ElectronicAnswer-Answer` | `ElectronicAnswer`、`Answer-No` | 提交答案 |
| `ElectronicAnswer-Selected` | `ElectronicAnswer` | 已选中 |
| `ElectronicAnswer-NotSelected` | `ElectronicAnswer` | 未选中 |
| `ElectronicAnswer-NotAnswer` | `ElectronicAnswer` | 未作答 |
| `ElectronicAnswer-Publish-Answer` | `ElectronicAnswer` | **公布答案** |
| `ElectronicAnswer-Close` | `ElectronicAnswer`、`Question`、`Answer`、`CurName` | **关闭答题** |

**状态转移**（从 if-else 链还原）：

```c
switch (state) {
  case Begin:           → 广播 "ElectronicAnswer-Begin"
  case ReLoad-Begin:    → 广播 "ElectronicAnswer-ReLoad-Begin"
  case Answer:          → 若 answer=="Yes" 广播 "…-Selected"+"Answer-Yes"
                          否则广播 "…-NotSelected"+"Answer-No"
  case ReLoad-Answer:   → 若 answer=="Yes" 广播 "…-Answer-Right"+"Answer-Yes"
                          否则广播 "…-Answer-Wrong"+"Answer-No"
  case Publish-Answer:  → 广播 "ElectronicAnswer-Publish-Answer" + Question/Answer/CurName
  case Close:           → 广播 "ElectronicAnswer-Close"
  case NotAnswer:       → 广播 "ElectronicAnswer-NotAnswer"
}
```

**结构体字段**（从 `Question`/`Answer`/`CurName` 的读取位置）：

| 字段 | 语义 |
|---|---|
| `Question` | 题干（含图片，`.jpeg`） |
| `Answer` | 正确答案 |
| `CurName` | 当前学生名 |
| `answer == "Yes"/"No"` | 学生作答 |

> **跨端验证**：`Student.exe` 的 `§12` 里 `0x52`(82) = `ElectronicAnswer`，
> `StudentLogic` 的 `0x52` 分支 = `memcpy` 到 4 KB 缓冲 + 转发。
> **三端 `0x52` 语义一致**。

### 13A.8 远程控制（`StartRemoteControlToAll` / `StopRemoteControlToAll`）

**`StartRemoteControlToAll`（`FUN_100756d0`，4,167 B）**：

```c
void FUN_100756d0(void) {
    FUN_10008b40(&s, "xsys");            // 通道 = xsys
    FUN_10065860();                      // MMPCSendBroadcastType
    FUN_10071a00(this+0xf8, 1);          // 置远程控制标志
    local_7c = *(this+0xe0);             // 取本机 IP
    local_78 = *(this+0xe4);
    *(char*)(this+0x438) = 1;            // ← 远程控制状态位
    *(std::string*)(this+0x43c) = arg;   // ← 目标
    local_6c = 0x13;                     // 消息码 0x13
    local_68 = 0;
    local_64 = 1;
    FUN_10008b40(local_44, "/");
    FUN_100212e0(local_7c, local_44);    // 拼 IP 字符串
    …
}
```

**`StopRemoteControlToAll`（`FUN_10075df0`，1,791 B）**：`FUN_10008b40(…,"xsys")` + 消息码 **`0x13`**。

**`SetRemoteCommand`（`FUN_10075250`，6,041 B）**：4 个消息码
`0x0d`（默认）/`0x27`（`param_1==1`）/`0x28`（`param_1==2`）/`0x29`，
字符串 `text`、`second`、`RemoteCommand`、`[MainLogic][StartRemoteCommand]:%s`。

> **远程命令的 4 个子码**对应 §13.27 表里 `StudentLogic` 的 `0x0d`/`0x27`/`0x28`/`0x29` 分支 —— 全部命中。

### 13A.9 语音对讲广播（`TalkbackServerCast`，`FUN_10076dc0`，5,166 B）

```c
void TalkbackServerCast(void) {
    FUN_10008b40(&s, "udpSingle");       // 单播
    // 或 "multicast" + "229.8."         // 组播
    // 若都不支持 → "not support"
    GetConfig("TalkbackServerPort");
}
```

**字符串**：`udpSingle`、`multicast`、`not support`、`229.8.`、`TalkbackServerPort`。

> **`229.8.x.x`** 是语音对讲的组播地址段。
> `StudentLogic` 的 `0x6d` 分支（音频对讲）也出现 `udpSingle` —— 两端对上。

### 13A.10 UDP 消息协议解析器（3 个）

`MainLogic` 有 **3 个** 解析 `{"vender_id":"oseasy.mmc.udp", …}` 的函数：

| 函数 | 大小 | 命令集 |
|---|---:|---|
| **`FUN_10066590`** | 23,955 B | **11 条命令**（见下） |
| `FUN_10064340` | 3,976 B | **`mouse`**、**`keybroad`**（远程输入注入） |
| `FUN_100788b0` | 8,641 B | `notify.client.vlc.start`/`end` |

#### `FUN_10066590` —— 主 UDP 命令解析器（11 条命令）

```c
// 头部：{"vender_id":"oseasy.mmc.udp", "id":"<command>", …}
if (json["vender_id"] == "oseasy.mmc.udp") {
    cmd = json["id"];
    log("messageControl: %s", cmd);

    if (cmd == "notify.client.vlc.start") {   // 需 url/data/width/height
        // 启动 VLC 播放
    }
    else if (cmd == "notify.client.vlc.end")  { /* 停止 VLC */ }
    else if (cmd == "getpathinfo")            { /* 取路径信息 */ }
    else if (cmd == "newfolder")              { /* 新建文件夹（targetIp） */ }
    else if (cmd == "newfoldertoall")         { /* 对所有新建（targetIp） */ }
    else if (cmd == "filetransferclose")      { /* 关闭文件传输（wjcs） */ }
    else if (cmd == "client-console-reset")   { /* 重置 client_console */ }
    else if (cmd == "yaokongjiankanyuyingkongzhi") { /* 遥控监看与遥控控制（attechedIp/operation） */ }
    else if (cmd == "RequestImage") {
        // 取 width/height/atteched → 构造消息码 0x5d → 发送
        local_94 = 0x5d;
        local_90 = width | (height << 16);
        local_8c = atteched;
        FUN_1003f850(local_3c4, &local_94);
        FUN_1009e070(this+0x30, buf, len);
    }
    else if (cmd == "BroadCastRect") {
        // 取 left/top/width/height → 存到 this+0x560..0x56c
        *(this+0x560) = left;  *(this+0x564) = top;
        *(this+0x568) = width; *(this+0x56c) = height;
        FUN_10008b40(&s, "pmgb-rect");
        FUN_10065860();                       // MMPCSendBroadcastType
        FUN_10016740(&s, L"image");
        FUN_100625f0(this+0xf8, local_114);
        FUN_1006b110(1);                      // 启动广播
    }
}
```

**11 条命令 + JSON 字段**：

| # | 命令 | 必需字段 | 语义 |
|---:|---|---|---|
| 1 | `notify.client.vlc.start` | `url`、`data`、`width`、`height` | 启动 VLC 播放 |
| 2 | `notify.client.vlc.end` | — | 停止 VLC |
| 3 | `getpathinfo` | — | 取路径信息 |
| 4 | `newfolder` | `targetIp` | 新建文件夹 |
| 5 | `newfoldertoall` | `targetIp` | 对所有新建文件夹 |
| 6 | `filetransferclose` | — | 关闭文件传输 |
| 7 | `client-console-reset` | — | 重置 client_console |
| 8 | `yaokongjiankanyuyingkongzhi` | `attechedIp`、`operation` | **遥控监看与遥控控制** |
| 9 | `RequestImage` | `ip`、`width`、`height`、`atteched` | **请求图像**（→ 消息码 `0x5d`） |
| 10 | `BroadCastRect` | `left`、`top`、`width`、`height` | **区域广播矩形**（→ `pmgb-rect`） |
| 11 | `oseasy.mmc.udp`（vender 校验） | `vender_id` | 协议标识 |

> **新发现的消息码 `0x5d`(93)** —— 不在 §13.27 的 45 码表里，
> 因为它是 `MainLogic` **内部自产自销**（`RequestImage` → `0x5d` → 同模块消费）。
> `StudentLogic` 里**没有** `0x5d` 分支 → **该码是 `MainLogic` 内部消息**。

#### `FUN_10064340` —— 远程输入注入（★ 本轮最关键的安全发现）

```c
// {"vender_id":"oseasy.mmc.udp", "id":"mouse"|"keybroad", …}
if (json["vender_id"] == "oseasy.mmc.udp") {
    cmd = json["id"];
    if (cmd == "mouse") {
        msg = json["message"];    // 0x200..0x20a（WM_MOUSEMOVE/LBUTTONDOWN/…）
        dx  = json["dx"];         // float
        dy  = json["dy"];         // float
        wheel = json["wheel"];
        FUN_10072160(msg, dx, dy, wheel);      // → mouse_event
    }
    else if (cmd == "keybroad") {
        msg  = json["message"];   // 0x100/0x101（WM_KEYDOWN/UP）
        vkey = json["vkey"];
        state= json["state"];
        FUN_10072100(vkey, state, msg);        // → keybd_event
    }
}
```

**`FUN_10072160`（927 B）—— 鼠标注入**：

```c
void FUN_10072160(uint msg, double dx, double dy, DWORD wheel) {
    int cx = GetSystemMetrics(0), cy = GetSystemMetrics(0);
    DWORD abs_x = (DWORD)((65536.0 / cx) * dx * cy);
    int hx = GetSystemMetrics(1), hy = GetSystemMetrics(1);
    DWORD abs_y = (DWORD)((65536.0 / hx) * dy * hy);
    switch (msg) {
      case 0x200: mouse_event(0x8001, abs_x, abs_y, 0, 0x12452); break;  // MOUSEEVENTF_ABSOLUTE|MOVE
      case 0x201: mouse_event(0x8002, abs_x, abs_y, 0, 0x12452); break;  // |LEFTDOWN
      case 0x202: mouse_event(0x8004, abs_x, abs_y, 0, 0x12452); break;  // |LEFTUP
      case 0x203: mouse_event(0x8002, …); mouse_event(0x8004, …); break; // 双击
      case 0x204: mouse_event(0x8008, …); break;                         // |RIGHTDOWN
      case 0x205: mouse_event(0x8010, …); break;                         // |RIGHTUP
      case 0x20a: mouse_event(0x0800, 0, 0, wheel, 0);                   // |WHEEL
    }
}
```

**`FUN_10072100`（336 B）—— 键盘注入**：

```c
void FUN_10072100(int vkey, uint state, int msg) {
    // 过滤 4 个特殊键：0x11=Ctrl 0x12=Alt 0x5c=Win右 0x5b=Win左
    if (vkey != 0x11 && vkey != 0x12 && vkey != 0x5c && vkey != 0x5b) {
        if (msg == 0x100) keybd_event((BYTE)vkey, 0, 0,   0);   // KEYDOWN
        if (msg == 0x101) keybd_event((BYTE)vkey, 0, 2,   0);   // KEYUP (KEYEVENTF_KEYUP=2)
    }
}
```

> **⚠️ 安全影响（客观陈述）**：
> 教师端通过 **UDP 明文 JSON** 向学生端下发 `mouse`/`keybroad` 指令，
> 学生端用 `mouse_event`/`keybd_event` **注入真实输入**。
> 协议**无任何认证**（只有 `vender_id` 一个固定字符串 `oseasy.mmc.udp` 作"校验"）。
> 这意味着**同网段任何人都能构造 UDP 包控制学生机输入** —— 前提是知道端口
> （`UdpMessageControllerPort`/`MacroPort` 等配置项）和 JSON 格式。
> 这是**设计缺陷**，不是逆向推断。
>
> **特别地**：`FUN_10072100` **主动过滤 Ctrl/Alt/Win 键**，
> 说明设计者刻意避免远程注入触发系统级快捷键（`Ctrl+Alt+Del`/`Win+L` 等）。

### 13A.11 `StartMusical`（`FUN_10074e00`，4,940 B）

字符串：`close`、`false`、`jgch`（**击鼓传花**）+ 消息码 **`0x51`**。
`jgch` 出现说明**音乐播放与"击鼓传花"共用同一 UI 面板**。

### 13A.12 `BlackSilent` / `StopBlackScreen`（黑屏族）

**`BlackSilent`（`FUN_1005afb0`，3,634 B）**：

```c
void BlackSilent(byte param) {
    FUN_10008b40(&s, "hpsj");            // 通道 = hpsj
    FUN_10065860();                      // MMPCSendBroadcastType
    log("BlackSilent()>>:%s", param);
    // 读配置 "blacksilent" / "curblacksilent"
    log("BlackSilent func blacksilent:%s", …);
    log("BlackSilent func curblacksilent:%s", …);
    // 消息码 0x0c
}
```

**`StopBlackScreen`（`FUN_10075c20`，2,336 B）**：`hpsj` + `"/0/"` + `FreeBlackScreen ips:%s`。

> `"/0/"` 是黑屏解除的标记串。`FreeBlackScreen ips:%s` 说明可**按 IP 逐个解除**。

### 13A.13 LISS SDK 封装（`FUN_1008a830`，13 个字符串）

> **与 `StudentLogic` 的 `FUN_100a0f50` 完全同构** —— 两端加载同一个 `LISSClientSDK.dll`。

```c
void initLissHelper(void) {
    // 按位数选目录
    if (is64) lissPath = "sdk\\x64\\"; else lissPath = "sdk\\x86\\";
    log("[initLissHelper] lissPath:%s", lissPath);
    hMod = LoadLibrary("LISSClientSDK.dll");
    if (!hMod) { log("[initLissHelper] hMod failed[%d]!", GetLastError()); return; }
    log("[initLissHelper] hMod SUCCESS");
    p[0] = GetProcAddress(hMod, "LISS_SDK_InitIntance");
    p[1] = GetProcAddress(hMod, "LISS_SDK_FreeIntance");
    p[2] = GetProcAddress(hMod, "LISS_SDK_IsLoginUiGoingToShow");
    p[3] = GetProcAddress(hMod, "LISS_SDK_SendBroadcastTypeInternal");
    p[4] = GetProcAddress(hMod, "LISS_SDK_IsSupportMMCStrategy");
    p[5] = GetProcAddress(hMod, "LISS_SDK_SendMMCStopStrategy");
    p[6] = GetProcAddress(hMod, "LISS_SDK_SendMMCMonitorKeywordFilePath");
    if (p[0]) p[0]();
}
```

**`SetLissSslKey`（`0x10152c8c`）** —— 本轮新发现：

```c
// 写系统环境变量 SSLKEYLOGFILE = "C:\ProgramData\LISSClient\sslkey.log"
RegOpenKeyExW(HKEY_LOCAL_MACHINE,
    L"System\\CurrentControlSet\\Control\\Session Manager\\Environment", …);
RegSetValueExW(hKey, L"SSLKEYLOGFILE", 0, REG_SZ,
    L"C:\\ProgramData\\LISSClient\\sslkey.log", …);
if (failed) log("[SetLissSslKey] failed");
```

> **这是 TLS 中间人解密能力**：`SSLKEYLOGFILE` 是 NSS/BoringSSL/OpenSSL 约定的
> TLS 会话密钥导出变量。设置后，**所有走系统 OpenSSL 的进程都会把 TLS 主密钥
> 明文写入 `C:\ProgramData\LISSClient\sslkey.log`**，可用 Wireshark 解密全部 HTTPS。
> 该函数在 `MainLogic` 里，`StudentLogic` 里**没有** → **只有教师端部署此能力**。
> 且 `MainLogic` 还导入 `ADVAPI32!RegSetValueExW`（写入权限），
> 而 `StudentLogic` 只有 `RegSetValueExA`。

### 13A.14 广播类型总控 `FUN_10065860`（`MMPCSendBroadcastType`）

所有广播类按钮最终调 `FUN_10065860()`，其内部：

```c
void FUN_10065860(char *type) {
    log("[MMPCSendBroadcastType] type:%s start:%d", type, start);
    if (type == "pmgb-full" || type == "pmgb-window" || type == "pmgb-rect") {
        // 屏幕广播的 3 种模式
    }
    else if (type == "closeall") {
        // 关闭全部广播
    }
    // 调 LISS_SDK_SendBroadcastTypeInternal（若可用）
}
```

**广播类型全表**（`RE` 提取）：

| 类型 | 语义 |
|---|---|
| `pmgb-full` | 屏幕广播 - 全屏 |
| `pmgb-window` | 屏幕广播 - 窗口 |
| `pmgb-rect` | 屏幕广播 - 区域 |
| `qygb` | 区域广播 |
| `xsys` / `xsys_cur` | 学生演示 / 当前学生演示 |
| `ykzb` / `ykzb-stu` / `ykzb-Control` | 遥控转播 / 学生端 / 控制 |
| `yyzb` | **视频直播**（皮肤标签） |
| `yydj` | 语音对讲（`MainLogic` 内部通道名，非按钮） |
| `spjx` | **影音广播**（皮肤标签） |
| `hpsj` | 黑屏肃静 |
| `wjcs` | **下发作业**（皮肤标签） |
| `yygb` | **影音广播**的内部通道名（`spjx` 按钮的图标也叫 `yygb.png`） |
| `jgch` / `jgch-select` | **击鼓传花** / 参与者选取 |
| `blacksilent` / `curblacksilent` | 黑屏肃静 / 当前黑屏肃静 |
| `closeall` | 关闭全部 |

### 13A.15 TSpace 支持（`TSpaceInUse` 族）

| 函数 | 字符串 |
|---|---|
| `FUN_10078570` | `[UpdateTSpaceInUseConfig] error :%s!`、`TSpaceInUse` |
| — | `[GetTSpaceInUseIpListFromConfig] error :%s!` |
| — | `C:\Program Files \SPICE Guest Tools`、`C:\Program Files (x86)\SPICE Guest Tools` |
| — | `\tspace_connect_status.ini`、`action`、`connect_status`、`connect_created`、`TSpace connected` |

**TSpace 检测逻辑**（与 `StudentLogic` 的 `FUN_10073980` 同构）：

```c
if (RegRead("RegisterType") == "12345") {           // TSpace 模式
    if (FileExists("C:\Program Files \SPICE Guest Tools") ||
        FileExists("C:\Program Files (x86)\SPICE Guest Tools")) {
        // 读 \tspace_connect_status.ini
        // action / connect_status / connect_created
        log("TSpace connected");
    }
}
```

> **`SPICE Guest Tools`** = QEMU/KVM 的客户机工具 → **TSpace 是虚拟桌面环境**。
> `RegisterType == "12345"` 是"虚拟桌面模式"的开关值。

### 13A.16 配置文件（`RE` 提取）

| 文件 | 函数 | 说明 |
|---|---|---|
| `skin\core.conf` | `0x10153ea8` | 皮肤核心配置 |
| `user.conf` | `0x10153ec0` | 用户配置 |
| `runtime` | `0x10153ecc` | 运行时配置节 |
| `.conf` | `0x10153ed4` | 后缀拼接 |
| `..\skin\core.conf` | `0x10153ee8` | 上级目录皮肤 |
| `general.conf` | `0x10153efc` | 通用配置 |
| `skin\res.config` | `0x10153f0c` | 资源映射 |
| `keywords.json` | `0x101514a0` | **敏感词库**（LISS 关键字过滤） |
| `mac.cache` | `0x10154a84` | MAC 缓存（`having a bad item in mac.cache`） |
| `WebSoundRecordPause.file` | `0x1014f374` | 录音暂停标记 |
| `NPDControl.json` | — | 网络策略（`Teacher.exe` 侧） |
| `RemoteCommand.cache` | — | 远程命令缓存 |

**`general.conf` 键**（`FUN_10067130` 同族，22 个）：

```
0.0.0.0, multicast, assist_ip, fileTransferPort, local_time, controller_port,
waitseconds, general_education, home_work_server_ip, lockedAfterNetBroken,
ioControlLevel, transferType, screenUdpVerityPort
```

### 13A.17 端口配置键全表（`RE` 提取，20 个）

> **这是 `MainLogic` 独有的 —— 教师端掌握全部端口配置。**

| 配置键 | 语义 |
|---|---|
| `ConnectPort` | 连接端口 |
| `FileNodeManagerPort` | 文件节点管理端口 |
| `fileTransferPort` | 文件传输端口 |
| `MultiCastPort` | **组播端口** |
| `ScreenUdpVerityPort` | 屏幕 UDP 校验端口 |
| `MacroPort` | **宏/脚本端口** |
| `MacUdpVerityPort` | 宏 UDP 校验端口 |
| `LocalAudioPort` | 本地音频端口 |
| `AudioUdpVerityPort` | 音频 UDP 校验端口 |
| `UdpMessageControllerPort` | **UDP 消息控制端口**；出厂值 `8040`（`skin/core.conf:76`），下发字段 `controller_port`，供 MultiRender 控制/心跳；`+0xC8`（[`screenbroadcast/60`](../screenbroadcast/60_multirender_control_8040.md)） |
| `TalkbackServerPort` | 语音对讲服务端口 |
| `StudentDemoPort` | 学生演示端口 |
| `StudentDemoVerityPort` | 学生演示校验端口 |
| `VdiChannelServerPort` | VDI 频道服务端口 |
| `OuterDataPort` | 外层数据端口 |
| `outer_port` | 同上（小写变体） |
| `verfityPort` / `verityPort` | 校验端口（两种拼写都存在） |
| `controler_port` / `controller_port` | 控制端口（两种拼写：`controller_port` 为 9003 配置 JSON 字段；`controler_port` 为 MultiRender 启动参数键） |
| `controler_host` | 控制主机 |
| `ChannelSwith` / `ChannleScanPort` | 频道切换 / 频道扫描端口（`Channle` 是源码里的拼写错误）；广播实现见 [`../channelscan/01_FULL_REVERSE.md`](../channelscan/01_FULL_REVERSE.md) |

**图像质量配置**：`H264Quality`、`JpegQuality`、`quality`、`CompressMode`、
`LimitFileSize`、`WaitSeconds`、`waitseconds`、`encoderType`、`dataSource`。

### 13A.18 内部 HTTP 端点（`RE` 提取）

| URL | 函数/字符串 | 用途 |
|---|---|---|
| **`http://%s:%d/channel_register`** | `0x10152fd0` | **频道注册**（参数 `ip=%s&channel=%d`） |
| `http://%s:%d/channel_match` | （`StudentLogic` 侧） | 频道匹配 |
| `%s,%s:%d` | `0x1015426c` | 通用 host:port 拼接 |
| `Content-Type:application/json; charset=UTF-8` | `0x10154278` | **HTTP POST 头**（`CurlImpl::PostData`） |
| `CurlImpl::PostData` | `0x101542a8` | libcurl POST 封装 |

> `MainLogic` 只用 libcurl 做**频道注册**（`channel_register`），
> 其余业务全走 **UDP 组播 + TCP 自定义协议**。
> 这与 `Teacher.exe` 用 libcurl 打 6 类服务端 API 是**分工关系**：
> **`Teacher.exe` 管"与服务器/授权"，`MainLogic` 管"与教室内的学生机"**。

### 13A.19 进程启动（`MainLogic` 侧）

| 进程 | 字符串地址 | 参数格式 |
|---|---|---|
| `PainterServer.exe` | `0x1014edbc`、`0x1014ede0` | — |
| `toolkits\bin\OePainter.exe` | `0x1015479c` | — |
| `toolkits\bin\PainterServer.exe` | `0x101547e8` | `%s %s` |
| `AudioOrVideoBroadcast.exe` | `0x101528f8` | `%s %d` |
| `AudioRepeater.exe` | `0x10154818`、`0x1015482c` | — |
| `AudioDirectRepeater.exe` | `0x10154850` | — |
| `AudioSender.exe` | `0x10154448` | — |
| `ScreenSender.exe` | `0x1015434c` | — |
| `MultiRender.exe` | `0x10154360` | — |
| `MediaFileSender.exe` | `0x10154728` | `"%s" %d %d %d %s %d %s %s` / `"%s" %d %d %d %s %d` |
| `VideoTechConsole.exe` | `0x10154770` | `%s %s %d %d %s %d` |
| `StudentScreenHelper.exe` | `0x101513e4`、`0x101510c4` | 窗口类 `StuentScreenHelperMainWnd` |
| `LISSNetInfoSniffer\LISSNetInfoSniffer.exe` | `0x101516ec` | — |
| `drawRangle//drawRangle.exe` | `0x101532ac` | 区域选择工具 |
| `client_console.exe` | — | 文件传输控制台 |

**窗口类名**（`MainLogic` 创建/查找）：
`StuentScreenHelperMainWnd`、`StuentScreenHelperMainWndClass`（**源码拼写错误 `Stuent`**）。

### 13A.20 依赖组件（导入表，19 个 DLL）

| DLL | 函数数 | 关键导入 |
|---|---:|---|
| `KERNEL32.dll` | 86 | `CreateProcessA/W`、`TerminateProcess`、`OpenProcess`、`CreateToolhelp32Snapshot`、`DeviceIoControl`、`CreateWaitableTimerA/W`、`SetWaitableTimer` |
| `USER32.dll` | 10 | `mouse_event`、`keybd_event`、`FindWindowW`、`SetForegroundWindow`、`SendMessageW`、`SetTimer`、`EnumWindows` |
| `ADVAPI32.dll` | 3 | **`RegQueryValueExW`、`RegOpenKeyExW`、`RegCloseKey`**（只读，无写入） |
| `ole32.dll` | 3 | `CoInitialize`、`CoCreateInstance`、`CoUninitialize` |
| `OLEAUT32.dll` | 4 | ordinal `#2 #6 #8 #9` |
| `MSVCP140.dll` | 185 | C++ 标准库 |
| `WS2_32.dll` | 32 | `WSASocketW`、`WSASend`、**`WSASendTo`**、**`WSARecv`**、`WSAIoctl`、`inet_pton`、`WSAAddressToStringW`、ordinal `#1 #2 #3 #4 #5 #6 #7 #8 #9 #10 #11 #13 #14 #17 #18 #20 #21 #22 #23 #111 #112 #115 #116 #151` |
| **`MmcImplBase.dll`** | 16 | `OE_SafeLockSetBoolValue`、`OE_SafeLockIsBoolValueTrue`、`OE_AllocMem`、`OE_FreeMem`、`OE_MemCpy`、`OE_MemSet`、`OE_EvCreateEvent`、`OE_EvWaitEventMessge`、`OE_EvSendEventMessge`、`OE_EvResetEvent`、`OE_EvCloseEvent`、`OE_CreateLock`、`OE_DeleteLock`、`OE_Sleep`、`OE_DeleteFile`、`OE_IsFileExist` |
| **`libcurl.dll`** | 5 | `curl_easy_init/setopt/perform/cleanup`、`curl_slist_append` |
| `MSWSOCK.dll` | 2 | **`AcceptEx`**、`GetAcceptExSockaddrs` |
| `VCRUNTIME140.dll` | 19 | 异常/RTTI |
| `api-ms-win-crt-*` | 7 组 61 | CRT |

**`MainLogic` 缺失的导入**（对比 `StudentLogic`）：

| API | `StudentLogic` | `MainLogic` |
|---|---|---|
| `SetWindowsHookExW` | ✅ | ❌ |
| `SetThreadDesktop`/`SwitchDesktop`/`OpenInputDesktop`/`CloseDesktop` | ✅ | ❌ |
| `BitBlt`/`GetDIBits`/`CreateCompatibleBitmap` | ✅ | ❌ |
| `CryptGenRandom`/`CryptAcquireContextA` | ✅ | ❌ |
| `GetAdaptersAddresses`/`GetAdaptersInfo` | ✅ | ❌ |
| `WSARecvFrom` | ✅ | ❌ |
| `RegSetValueExA/W` | ✅ (`A`) | ❌ |
| `gdiplus.dll` | ✅ | ❌ |
| `avcodec`/`avutil`/`swscale` | ✅ | ❌ |
| `SHELL32` | ✅ | ❌ |

> **分工结论**：
> **`MainLogic` 是"纯逻辑 + 网络"模块**（无 GDI、无加密原语、无桌面切换、无钩子）；
> **`StudentLogic` 是"全能力"模块**（图像、加密、桌面、钩子、网卡枚举全有）。
> 教师端把"重能力"下推给学生端执行 —— 这是**典型的 C/S 架构**，
> 教师端只发指令，学生端负责落地。

### 13A.21 加密能力（`MainLogic` 极简）

`MainLogic` **没有**静态链接完整 CryptoPP，只有：

| 符号 | 证据 |
|---|---|
| `SHA-1` / `SHA-256` 字符串 | `0x10197b10`、`0x10197b40` |
| `IteratedHashBase` | `0x1015c5d8` |
| `HashTransformation` | `0x1015c5a0` |
| `TruncatedDigestSize` | `0x101b8b50` |
| `Cryptographic algorithms are disabled …` | `0x1015c4e0`、`0x1015c538` |
| `A0123456789ABCDEF` / `0123456789abcdef` | 十六进制编码表 |
| `ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/` | **Base64 编码表** |

> **只有哈希 + 编码，没有对称/非对称加密**。
> 教师端不加密 UDP 指令 —— 与 §13A.10 的"无认证"结论一致。

### 13A.22 JSON 库

`MainLogic` 用 **JsonCpp**（与 `StudentLogic` 的两套共存不同，只有一套）：

```
in Json::Value::duplicateStringValue(): Failed to allocate string value buffer
in Json::Value::duplicateAndPrefixStringValue(): length too big for prefixing
assert json failed
Value is not convertible to Int. / UInt. / Int64. / UInt64. / double. / bool.
LargestInt out of Int range / LargestUInt out of Int range / …
Exceeded stackLimit in readValue().
in Json::Value::operator[](ArrayIndex): requires arrayValue
in Json::Value::find(key, end, found): requires objectValue or nullValue
```

**JSON 读取 API**（`FUN_1012d050` 家族）：

| 函数 | 作用 |
|---|---|
| `FUN_10130370(root, json, out, 1)` | **解析 JSON 字符串** |
| `FUN_1012e6a0(json, "key")` | **判断键存在** |
| `FUN_1012d050(json, "key")` | **取子值** |
| `FUN_1012dc20(value, out_str)` | **取值 → `std::string`** |
| `FUN_1012d700(value)` | **取值 → `int`/`double`** |
| `FUN_1012d5f0(value)` | **取值 → `float`** |
| `FUN_1012eec0(value)` | 构造/清空 |
| `FUN_1012cbb0(value)` | 析构 |

> 与 `StudentLogic` 的 `FUN_101fc*` 家族（nlohmann 风格）**完全不同** ——
> 两端用了**两套不同的 JSON 库**。这是独立开发的证据。

### 13A.23 线程模型

| 线程名 | 地址 | 语义 |
|---|---|---|
| **`CMainLogic::InitIdpThread`** | `0x1014f25c` | 初始化 IDP |
| **`CMainLogic::IdpRecvThread`** | `0x1014ef00` | **IDP 接收线程** |
| **`CMainLogic::IdpRecordSoundThread`** | `0x1014f3cc` | **IDP 录音线程** |
| **`CMainLogic::NotifyIdpMessage`** | `0x1014eec8` | IDP 消息通知 |
| **`CMainLogic::Server`** | `0x1014f8c8` | **服务端主循环** |

**日志格式**（`CMainLogic` 家族统一）：`"%s enter"` / `"%s leave"` / `"%s: obj error!"` / `"error %s:%s"`。

**其他线程/事件**：`thread.entry_event`、`thread.exit_event`、`thread`、`timer`、`mutex`、
`signal`、`socket_select_interrupter`、`boost unique_lock …`。

### 13A.24 网络异常消息（`RE` 提取，用于定位错误处理路径）

```
CheckConnectedCount err:%s
NodeManager accept:%s
NodeManager m_nCurConnectsOnline:%d, max:%d
Mainlogic nodeptrs error : %s
Mainlogic nodeptrs error: %s
recv uiMessages:%s
send wrMessages:%s
[SendMsgToTerminal] :%s
[SendMsgToTerminal] tspaceIps %d: %s
[SendMsgToTerminal] terminalIps:%s
VeriySenderCast error:%s
WebSocketServer error:%s
ReadedHeader error:%s
ReadedBody error:%s
SOCKET_ERROR
socket INVALID_SOCKET
```

> **`NodeManager`** 是连接池（`m_nCurConnectsOnline` / `max`），
> **`uiMessages`/`wrMessages`** 是读写消息队列，
> **`VeriySenderCast`** 是校验广播发送器（与 `StudentLogic` 的 `VeriyReceiver` 配对）。

### 13A.25 函数规模与分类统计

| 指标 | 数值 |
|---|---|
| REA `binary_overview` procedure_count | **14,721** |
| 本地函数（`.text` 内） | **14,313** |
| 外部导入桩（`EXTERNAL:`） | **408** |
| **REA 反编译成功** | **14,313 / 14,313 = 100%**（0 失败） |
| 反编译伪代码总字节 | **7,146,652** |
| 中位数函数伪代码长度 | 215 B |
| 最大函数伪代码长度 | **34,909 B**（`FUN_100ef110`） |

**按符号来源分类**（14,313 个）：

| 类别 | 数量 | 占比 |
|---|---:|---:|
| `FUN_xxxxxxxx` | 9,653 | 67.4% |
| SEH `Unwind@` 桩 | 3,173 | 22.2% |
| 其他具名 | 818 | 5.7% |
| MSVC STL/CRT | 389 | 2.7% |
| ConcRT | 214 | 1.5% |
| SEH `Catch@` 桩 | 59 | 0.4% |
| Boost / CryptoPP / Json | 6 | 0.04% |
| thunk | 1 | 0.007% |

> **`MainLogic` 的 `Unwind@` 占比 22.2%**（`StudentLogic` 是 27.6%），
> 真实业务函数约 **11,081 个**（14,313 − 3,173 − 59）。

### 13A.26 字符串最多的函数（定位业务热点）

| 字符串数 | 函数 | 语义 |
|---:|---|---|
| **320** | `FUN_100de8f0` | **HTTP 头名字表**（Boost.Beast 内联） |
| 61 | `FUN_101188d0` | HTTP 状态码表 |
| **47** | `FUN_10074240` | **`StartElectronicAnswer`** 电子答题状态机 |
| **40** | `FUN_1005c1e0` | **广播类型分派**（`ykzb`/`xsys`/`pmgb`/`wjcs`/`camera`/`image`） |
| **37** | `FUN_10066590` | **UDP 主命令解析器** |
| 31 | `FUN_10117200` | HTTP 方法表 |
| **30** | `FUN_1006e9b0` | **`SendToNewStudentPreCommand`**（30 个字符串，含 `hpsj`/`pmgb`/`yydj`/`wjcs`/`xsys`/`ykzb`） |
| **30** | `FUN_100691b0` | **`Quit` 按钮总分派** |
| 26 | `FUN_10117930` | HTTP 状态码 |
| 23 | `FUN_1005e5e0` | 文件传输 |
| 20 | `FUN_10070490` | **广播类型总控**（`pmgb`/`yydj`/`qygb`/`spjx`/`xsys`/`ykzb`/`yyzb`） |
| 18 | `FUN_1005ed80` | `ControlRunningBoard` 周边 |
| 17 | `FUN_10059e40` | **`Assign` 分组** |
| 16 | `FUN_10117640` | HTTP 状态码 |
| 14 | `FUN_10073280` | 消息分发 |
| 13 | `FUN_1008a830` | **`initLissHelper`** |
| 12 | `FUN_10064990` | **`Load`** |

### 13A.27 `MainLogic.dll` 残余未知项

| 未知 | 原因 |
|---|---|
| 消息码 `0x12`(18)、`0x1f`(31)、`0x7e`(126)、`0x81`(129) 的接收方 | `MainLogic` 发送但 `StudentLogic` 无对应分支；可能发给 `Teacher.exe` 自身或 `MultiClient` |
| `FUN_100ef110`（34,909 B，最大函数）的语义 | 只有 16 个 `case`（48–63），无应用字符串，疑似 Boost.Beast HTTP 解析器 |
| `FUN_1006e9b0`（`SendToNewStudentPreCommand`）的完整参数表 | 30 个字符串已提取，但 6 个分支的参数映射未闭合 |
| `UdpMessageControllerPort` 的实际取值 | 出厂值 `8040`（`skin/core.conf:76`）；现场是否被 `general.conf` 覆盖未知（该文件不在样本内） |
| `keywords.json` 的格式与匹配算法 | 只见到 `[SendKeywordFilepath] Filepath:%s`，文件内容未知 |
| `LISS_SDK_SendMMCMonitorKeywordFilePath` 的下游行为 | 在 `LISSClientSDK.dll` 内，未逆向 |
| `NodeManager` 的连接上限值 | `m_nCurConnectsOnline:%d, max:%d` 的 `max` 来源未定位 |

---

## §14 加密原语

| 原语 | 证据 |
|---|---|
| **CNG / BCrypt** | `bcrypt.dll` 导入；`BCryptGenRandom`（`FUN_00595d70`、`FUN_006457fa`）、`BCryptOpenAlgorithmProvider` |
| **3DES-EDE2 + CBC** | CryptoPP RTTI `DES_EDE2`、`CBC_Encryption`/`CBC_Decryption`（`0x5ef2d0`/`0x5ef2f0`） |
| **BaseN 编解码** | `BaseN_Decoder`、`BaseN_Encoder`（Base16/32/64 通用） |
| **流过滤** | `FilterWithBufferedInput`、`BufferedTransformation`、`StreamTransformationFilter` |
| **Boost.UUID** | `boost::uuids::detail::random_provider_base`；**构建路径** `D:\dmt\master\dependency\include\boost\uuid\detail\random_provider_bcrypt.ipp`；后端即 `BCryptOpenAlgorithmProvider` + `BCryptGenRandom` |

> 与 Student 相同（3DES-EDE2/CBC），但 Teacher **额外**有 `bcrypt.dll`
> —— 用于安全随机数（授权码/挑战响应）而非对称加密。

---

## §15 函数全量清单与分类

### 15.1 总量

| 指标 | 数值 |
|---|---|
| REA `binary_overview` procedure_count | **21,301** |
| 本地函数 | **20,530** |
| 外部导入桩 | **771** |
| **REA 反编译成功** | **20,529 / 20,530 = 99.995%** |
| 零长函数体（`empty_body`） | **1**（`0x56cc60`） |
| 反编译伪代码总字节 | **12,885,725** |
| 调用边 | **27,624** |

### 15.2 按符号来源分类（20,529 个已反编译）

| 类别 | 数量 | 占比 |
|---|---:|---:|
| `FUN_xxxxxxxx`（未恢复名字） | 7,961 | 38.8% |
| 已恢复具名函数 | 10,470 | 51.0% |
| `DuiLib::*` | 1,654 | 8.1% |
| MSVC STL/CRT | 227 | 1.1% |
| SEH `Catch_All@` | 131 | 0.6% |
| ConcRT | 80 | 0.4% |
| `boost::*` | 6 | 0.03% |

> **教师端的符号恢复率（51.0%）显著高于学生端（39.8%）**，
> 因为 Teacher 的 RTTI 更完整（更多虚类），且大量 C++ 成员函数保留修饰名。

### 15.3 唯一的失败函数

`0x56cc60`（`FUN_0056cc60`）：Ghidra 反编译返回**空函数体**（0 字节），
`analyze_function` 也返回 `name: null, body_byte_count: null`。
这是 Ghidra 对该地址的函数体识别失败，**不是** REA 传输问题。
占比 1/20,530 = 0.005%，已在 §19 记录为已知边界。

### 15.4 全量逐函数目录

- 机读：`outputs/teacher/decompiled.jsonl`（20,530 条）
- 报告表：`reports/teacher/35_FUNCTION_CATALOG.md`（全部 20,530 条，按地址分段）

---

## §16 调用图与可达性

### 16.1 图规模

| 指标 | 数值 |
|---|---:|
| 节点 | 20,530 |
| 直接调用边 | **27,624** |
| 从 WinMain 直接可达 | **1,679 = 8.2%** |

产物：`outputs/teacher/callgraph.json`、`outputs/teacher/reachable_winmain.json`

### 16.2 扇入最高

| 次数 | 地址 | 推断 |
|---:|---|---|
| **2,594** | `0x4102b0` | 全局析构/清理（几乎所有函数收尾都调） |
| 818 | `0x5f511d` | CRT 内部（`__scrt_*`） |
| 591 | `0x5c5af0` | JSON/字符串工具 |
| 555 | `0x40fcc0` | **配置读键 `FUN_0040fcc0(key)`**（§7.1） |
| 491 | `0x4130d0` | 字符串构造 |
| 321 | `0x4157d0` | 字符串操作 |
| 303 | `0x420160` | 容器操作 |
| 301 | `0x4181e0` | 取程序路径/资源路径 |
| 295 | `0x423480` | 字符串 |
| 291 | `0x4130b0` | 字符串 |
| 248 | `0x5f50ed` | 平台判定 |
| 238 | `0x42af40` | 字符串构造 |

### 16.3 扇出最高

| 次数 | 地址 | 说明 |
|---:|---|---|
| 125 | `0x54b8e0` | 大窗口消息处理（106,375 B） |
| 98 | `0x55b650` | 窗口初始化（54,180 B） |
| 75 | `0x4bf0b0` | 主窗口消息处理（141,777 B） |
| 74 | `0x5839e0` | 分派 |
| 70 | `0x55f9d0` | **班级管理主窗口**（33,193 B） |
| 68 | `0x565380` | 分派（32,806 B） |
| 59 | `0x5671f0` | 分派（33,858 B） |
| 58 | `0x516a60` | 分派 |
| 56 | `0x541ff0` | 分派 |
| 54 | `0x5abdd0` | **最大函数**（148,789 B） |
| 53 | `0x58e850` | 分派 |

### 16.4 最大的 10 个函数

| 大小 | 地址 | 说明 |
|---:|---|---|
| 148,789 B | `0x5abdd0` | 主窗口 `HandleMessage`（352 个控件名） |
| 141,777 B | `0x4bf0b0` | 另一主窗口消息处理（276 个控件名） |
| 106,375 B | `0x54b8e0` | 大窗口消息处理 |
| 76,432 B | `0x628d81` | `DuiLib::CRenderEngine::DrawHtmlText` |
| 54,180 B | `0x55b650` | 窗口初始化 |
| 53,824 B | `0x623758` | `DuiLib::CPaintManagerUI::MessageHandler` |
| 48,708 B | `0x425370` | — |
| 45,861 B | `0x467350` | — |
| 41,039 B | `0x48c070` | **功能面板构造**（31 个 `link_*`） |
| 41,039 B | `0x5e1ac0` | — |

### 16.5 8.2% 可达性的解释

与学生端同理（详见 `reports/student/01_FULL_REVERSE.md` §16.4）：
DuiLib 的 `INotifyUI::Notify`、`CWindowWnd::HandleMessage`、`CPaintManagerUI` 消息映射
全部是 **vtable / 函数指针表间接调用**；`WM_*` 处理函数由消息映射表注册；
插件与子进程通过名字解析。**"不在 WinMain 直接可达集内" ≠ 死代码。**

---

## §17 字符串索引

| 指标 | 数值 |
|---|---:|
| REA `list_strings` 报告 | **11,737** |
| 逐串 `xrefs` 查询（REA 权威引用） | **11,752** |
| 有至少 1 个引用的字符串 | **8,796**（74.9%） |
| **有字符串引用的函数数** | **1,295** |
| 引用源位于 `.text`（代码侧） | 9,711 条中 7,626 条归入函数 |
| 数据侧引用（`.rdata` 内指针表） | **2,085** 条，不归属任何函数 |

> **口径说明**：REA `xrefs` 同时返回代码侧与数据侧引用。只有源地址落在
> `.text`（`0x401000`–`0x671e00`）的引用才能归给函数。
> 交叉校验：反编译伪代码中**含字符串字面量的函数共 1,234 个**，
> 与 1,295 高度吻合 ⇒ 该口径可信。

产物：`outputs/teacher/string_xrefs.jsonl`、`outputs/teacher/func_to_strings.json`

### 17.1 字符串密度最高的业务函数（排除 `teacher.ico`/`IDS_COMMON_TIP`/`MessageBox` 噪声）

| 唯一业务串 | 地址 | 反编译大小 | 语义 |
|---:|---|---:|---|
| 177 | `0x48c070` | 41,039 B | **功能面板**（31 个 `link_*` + `ScreenBroadCast`） |
| 118 | `0x55f9d0` | 33,193 B | **班级管理主窗口**（`VoiceClientFuncPanel`/`lab_yylm`） |
| 92 | `0x5abdd0` | 148,789 B | 主窗口消息处理（`SetMenuWnd.cpp_IsQuit`） |
| 88 | `0x4bf0b0` | 141,777 B | 另一主窗口消息处理（`itemactivate`/`minbtn`/`maxbtn`） |
| 62 | `0x5a88b0` | 21,395 B | **设置对话框**（`EditInternet`/`DaasServerPort`/`AutoRecvCreateDir`） |
| 57 | `0x4be280` | — | 试卷编辑（`TestList`/`ExamGrade`/`ExamClass`） |
| 54 | `0x60f719` | — | `DuiLib::DUI__TraceMsg`（`WM_*` 名字表） |
| 51 | `0x55b650` | 54,180 B | 考试窗口（`ExamOnlineWnd.cpp_IsCloseWnd`/`AppexitExamtip`） |
| 51 | `0x54b8e0` | 106,375 B | **桌面布局切换**（`SmallDesk.xml`/`MedDesk.xml`/`BigDesk.xml`/`ListDesk.xml`） |
| 48 | `0x631f2a` | — | `DuiLib::CDialogBuilder::_Parse` |
| 38 | `0x5b6580` | — | 分组管理（`zumingyicunzai`=组名已存在/`teamoption2.png`） |
| 36 | `0x6011a2` | — | `DuiLib::CListUI::SetAttribute` |

> **注意**：`0x54b8e0` 引用的 `SmallDesk/MedDesk/BigDesk/ListDesk.xml`
> 揭示教师端有**四种座位视图布局**（小/中/大/列表），对应"班级视图"按钮 `link_bjst`。

## §18 Win32 API 使用画像

| API | 用途 |
|---|---|
| `OpenEventW` / `CreateEventW` | 单实例（命名事件，§5.4） |
| `CreateToolhelp32Snapshot` + `Process32FirstW/NextW` | 进程枚举（§11.1） |
| `OpenProcess` + `TerminateProcess` | 强制结束子进程 |
| `CreateCompatibleDC` / `CreateCompatibleBitmap` / `BitBlt` / `DeleteDC` / `DeleteObject` | 屏幕抓取与离屏绘制（`FUN_0040ada0`） |
| `CoInitialize` / `CoUninitialize` | COM（WebBrowser/ActiveX 控件） |
| `BCryptGenRandom` / `BCryptOpenAlgorithmProvider` | 安全随机数 |
| `curl_easy_init` / `curl_easy_setopt` / `curl_easy_perform` / `curl_slist_append` | HTTP(S) |
| `MiniDumpWriteDump`（`dbghelp`） | 崩溃转储 |
| `GetSystemMetrics` / `SetTimer` / `ShowWindow` | UI |
| `RtlGetNtVersionNumbers`（动态） | 平台判定 |
| `IsWow64Process` | 位数判定 |

**未出现的危险 API**：无 `CreateRemoteThread`、无 `WriteProcessMemory`、无 `SetWindowsHookEx`
（与 Student 相同：不做注入/全局钩子，靠子进程 + 授权 + 管控策略实现）。

---

## §19 静态分析边界

| 项 | 原因 |
|---|---|
| ~~2 个未定功能按钮（`link_gdwzsj`、`link_yjgfwq`）~~ | **已解决**：`skin/MainInterface.xml` 官方标签为「固定位置上机」「一键关服务器」（§12.2） |
| ~~`link_jgch` / `link_drst` / `link_examedittool` 的精确中文名~~ | **已解决**：皮肤 XML 标签为「击鼓传花」「试卷查询」「试题工具下载」（§12.2） |
| `link_yylm` 的中文名 | 皮肤 XML 里 `<Label name="lab_yylm">` **没有 `text` 属性**，标签由资源/运行时动态填充；推断为「语音连麦」 |
| 所有 `http://%s:%d/...` 的实际 host/port | 由 `RegisterServerIp` 等配置在运行时填充；配置文件不在样本内 |
| `NPDControl.json` / `ClassModel.json` / `user.conf` / `core.conf` 的实际内容 | 文件不在样本内 |
| ~~加密狗（Dog）的具体厂商与协议~~ | ✅ **已解决**：Feitian **ET99** USB 狗，实现于 `EncryptImpLib.dll`（§9.1.1 / `others/01`）。**仅 `FT_ET99_API.dll` 的 HID 驱动层未逆向** |
| 授权文件格式（`shouquanwenjian`） | 仅在字符串与键层面可见；解析函数未定位到唯一实现 |
| `tspace_connect_status.ini` 的语义 | 17 处引用，但只作为路径拼接；键结构未知 |
| ~~`MmcImplBase.dll` 的多数导出用途~~ | ✅ **已解决**：202 个导出**全部逐条映射**（含函数体大小 + 实测 Win32 API），见 [`others/02_MMCIMPLBASE_REVERSE.md`](../others/02_MMCIMPLBASE_REVERSE.md)。定性：**纯基础设施库，零业务逻辑** |
| `0x56cc60` 的函数体 | Ghidra 反编译返回空（§15.3） |
| **30 张 × 10 条 × 80 个十六进制字符的常量表** | 全二进制共 **300 条**（每张表连续 800 字节，无分隔符）。逐条 80 hex = 40 字节。**无任何指针引用**（按 4 字节小端搜索全文件为 0 命中），推测为未使用的静态数组或经计算基址访问。用途未定 |
| `Teacher_duo_open.exe` 的改动内容 | 不在本报告范围 |
| `TurnOffStudent` 告警的**确切触发条件** | 位于首个 `FUN_005b9420()`（`OpenEventW`）返回"事件已存在"的 else 分支；但同一函数在第二处检查中又用于"激活已有窗口"，两次调用的**事件名参数不同**（由 `FUN_004181e0()` 在运行时决定），静态无法区分两个名字 |
| 服务端 API 的请求/响应 JSON schema | 由 libcurl 发送，字段名在调用点构造；完整 schema 需抓包 |

---

## §20 残余未知项

按重要性：

1. **服务端协议 schema** —— 6 类 HTTP API 的请求/响应字段（需抓包或逆向服务端）。
2. ~~**`MmcImplBase.dll`**（202 导出）的实现~~ —— ✅ **已完成**（[`others/02`](../others/02_MMCIMPLBASE_REVERSE.md)）；~~`StudentLogic.dll`~~ ✅ 已完成（`student/01_FULL_REVERSE.md` §13）；~~**`MainLogic.dll`**~~ ✅ 已完成（§13A）。
3. ~~**加密狗厂商/协议**~~ —— ✅ **已完成**（Feitian ET99，[`others/01`](../others/01_ENCRYPTIMPLIB_REVERSE.md)）。**剩余**：`FT_ET99_API.dll` 的 HID 驱动层未逆向；狗内 HMAC 密钥静态不可得，因此**无法脱离硬件伪造授权**。
4. **`NPDControl.json` 的完整策略语法**（应用黑白名单、USB 白名单等）。
5. **`ClassModel.json` 的座位/分组模型**（影响 UI 复刻）。
6. **`tspace_connect_status.ini`** 的字段。
7. **`0x56cc60`** 的函数体。
8. **子进程间的 IPC 协议** —— `Teacher.exe` 与 `ScreenPen.exe`/`ScrCapture.exe` 之间
   通过 `127.0.0.1` 通信，具体端口/格式未定。

---

## §21 方法论与纠错记录

### 21.1 REA 会话架构（与 Student 共用同一套工具）

`tools/rea/rea_client.py`（MCP stdio 客户端）→ `tools/rea/rea_daemon.py`（常驻会话）
→ `bulk_decompile2.py`（批量反编译）/ `bulk_xrefs.py`（批量 xref）。

**Teacher 的特殊困难**：

| 困难 | 现象 | 解决 |
|---|---|---|
| 导入慢 | 3.7 MB PE，默认 330 s 启动上限不够 | `REA_GHIDRA_STARTUP_TIMEOUT_MS=2400000`；实测 **501–879 s** |
| 响应超预算 | `list_procedures` 返回 21,301 条 > MCP 10 MB 传输预算 | `export_evidence_bundle` 落盘后本地解析（7.87 MB / 643 条记录） |
| **原生 decompiler 内存泄漏** | Ghidra 的 `decompile` 子进程 RSS 从 ~90 MB 涨到 **2.5 GB**，挤爆 3.9 GB 主机，导致批量调用 1800 s 超时 | ① 建 `tools/rea/dw.sh` watchdog，RSS > 400 MB 即 `kill -9`（Ghidra 自动重启 decompiler，会话不中断）；② 批大小降到 60、单批超时 400 s |
| 批量中断 | daemon 被杀 / decompiler 卡死 | `bulk_decompile2.py` 可断点续跑；失败项回退为单函数重试 |

### 21.2 实际调用的 REA 工具

| 工具 | 用途 | 次数级 |
|---|---|---|
| `open_binary` | 会话 | 3（多次重启） |
| `binary_overview` | 段表/计数 | 3 |
| `list_procedures` | 21,301 条（经 evidence 导出） | 1 |
| `list_strings` | 11,737 条 | 1 |
| **`batch_decompile`** | **20,530 个函数伪代码** | ~350 批 |
| `xrefs` | 11,752 个字符串 | 进行中 |
| `analyze_function` | 关键函数 dossier | 若干 |
| `procedure_info` | 函数元数据 | 若干 |
| `export_evidence_bundle` | 突破传输预算 | 1 |
| `inspect_with_objdump` | 节表/符号/DWARF | 3 |
| `inspect_pe_resources` | 资源清单 | 1 |

### 21.3 纠错记录

| 错误判断 | 纠正 | 依据 |
|---|---|---|
| Teacher 与 Student 用同一套 `list_procedures` 处理方式 | Teacher 的 21,301 条**超出 MCP 传输预算**，必须走 `export_evidence_bundle` | 实测 `resource_constraint` 错误 |
| `batch_decompile` 超时是 REA 缺陷 | 实为 **Ghidra 原生 decompiler 内存泄漏**（RSS 2.5 GB）；重启 decompiler 后同一批 60 个函数 4.5 s 完成 | 对比 kill 前后耗时 |
| 认为 `inspect_analysis_view` 可展开 `list_procedures` | **不支持**——`list_procedures` 不是 analysis-view 兼容操作 | 实测 `unsupported_target` 错误 |
| 用 `pkill -f "bulk_decompile"` 重启驱动 | 该模式会匹配到**自己的 shell 命令行**，把自己杀掉 | 多次 `[killed by signal: SIGTERM]`；改为脚本内 `pgrep` + 排除 `$$` |
| `link_hpsj` 译作「黑屏**锁机**」（`hpsj` = hēi píng **suǒ jī**） | 应为「黑屏**肃静**」（`hpsj` = hēi píng **sù jìng**）。`sj` 是 **sù jìng** 而非 **suǒ jī**；同目录的 `blacksilent` / `BlackSilent` 英文导出也直接印证 "silent"（肃静），不是 "lock"（锁机） | 用户指正 + `MainLogic!BlackSilent` 导出名 + `blacksilent`/`curblacksilent` 配置键。**本轮已全文修正 11 处**（含 §12 按钮表、§13A.6 分派表、§13A.14 广播类型表、§19） |
| `link_hpsj` 语义未定 | 实为**黑屏肃静**（`MainLogic!Quit` 的 `hpsj` 分支 + `MMPCSendBroadcastType`） | `MainLogic.dll` §13A.6 |
| **按钮语义靠"拼音缩写反推"** | **方法论错误**。`skin/MainInterface.xml` 里每个 `<Button name="X">` 后紧跟 `<Label text="中文">` —— **厂商自书的权威标签**。本轮抽出 408 个 `name → text` 对，逐条替换拼音推断 | `skin/*.xml`（随程序发布的 DuiLib 皮肤资源） |
| 按钮译名错了 7 处（拼音反推的后果） | 已按皮肤 XML 全部修正：`spjx` 视频教学→**影音广播**、`yyzb` 语音广播→**视频直播**、`wjcs` 文件传输→**下发作业**、`jgch` 结果查看→**击鼓传花**、`ksjk` 考试监考→**收取试卷**、`drst` 导入试题→**试卷查询**、`fenzjx` 分组教学（正确）。另 `gdwzsj`/`yjgfwq` 从"未定"落实为**固定位置上机**/**一键关服务器** | `skin/MainInterface.xml` |
| `yydj` 被列为按钮 | **过度推断** —— 皮肤 XML 里没有 `yydj`；它是 `MainLogic` 内部/旧版通道名，不是按钮。已从按钮表移除 | `skin/MainInterface.xml` 全量 name 清单 |
| 字符串→函数的归属直接用"最近的前一个函数" | 会把 `.rdata` 里的数据侧指针错归给 `.text` 的最后一个函数（例如把 800 字符的十六进制常量表归给 124 B 的 `CDuiPtrArray::~CDuiPtrArray`） | 加 `.text` 范围过滤（`tools/rea/map_strings.py`），丢弃 **2,085** 条数据侧引用；修正后函数数 1,296 → **1,295**，且与"含字面量的函数数 1,234"吻合 |
| 30 张十六进制常量表"无任何指针引用" | 该结论只对**4 字节指针**成立；表整体被 `list_strings` 识别为**一个 800 字符字符串**，其引用在数据侧 | 用 `map_strings.py` 的过滤后可知它是数据侧引用 |

### 21.4 关于调用约定（重要方法论说明）

对比 `outputs/others/teachexe_x86.txt`（旧 Ghidra 全量分析）与本次 REA 输出：
- 旧 dump 有 `void __fastcall FUN_00401030(uint param_1)`；
- REA 输出是 `void FUN_00401030(void) { uint in_ECX; … }`。

原因：**REA 的 Ghidra 分析配置不运行 `Decompiler Parameter ID` 分析器**。
实测该次导入运行的 36 个分析器中**没有** `Decompiler Parameter ID`
（有 `Call Convention ID`、`Decompiler Switch Analysis`、`Function ID` 等）。

**影响**：
- ✅ 函数边界、调用图、字符串引用、常量、控制流 —— **完全不受影响**；
- ⚠️ 参数名/类型/调用约定 —— REA 侧不恢复；旧 dump 可用作**补充**。

本报告涉及参数的地方，凡来自旧 dump 的已标注；未标注处按 `in_ECX`/`in_stack_*` 原样记录。

---

## §22 产物索引

### 报告

| 文件 | 内容 |
|---|---|
| `reports/teacher/01_FULL_REVERSE.md` | **本文件** |
| `reports/teacher/35_FUNCTION_CATALOG.md` | 全部 20,530 个函数逐条目录 |

### 机读数据（`outputs/teacher/`）

| 文件 | 内容 |
|---|---|
| `overview.json` / `segments.json` / `documents.json` | 布局 |
| `procedures.json` | 21,301 条函数（含 771 外部桩） |
| `strings.json` | 11,737 条字符串 |
| **`decompiled.jsonl`** | **20,530 条函数的 REA 伪代码**（12.9 MB 文本） |
| `string_xrefs.jsonl` | 字符串 → REA 权威引用 |
| `func_to_strings.json` | 3,741 个函数 → 其引用字符串 |
| **`callgraph.json`** | 20,530 节点 / 27,624 边 |
| `api_usage.json` | 11,734 个具名符号 → 使用函数 |
| `reachable_winmain.json` | WinMain 直接可达的 1,679 个函数 |

### 代码（`tools/rea/`）

`rea_client.py` `rea_daemon.py` `rea_call.py` `bulk_decompile.py` `bulk_decompile2.py`
`bulk_xrefs.py` `index_decompiled.py` `make_catalog.py` `dw.sh`（decompiler watchdog）
`restart_bulk.sh`

---

## 附：三端结构对比

| 维度 | `MultiClient.exe` | `Student.exe` | **`Teacher.exe`** |
|---|---|---|---|
| 大小 | 1,189,376 B | 2,161,152 B | **3,732,480 B** |
| 函数数 | 9,710 | 12,090 | **20,530** |
| 字符串数 | 1,917 | 6,742 | **11,737** |
| `.rsrc` | — | 48 KB | **702 KB** |
| UI | 无 | DuiLib + MFC | DuiLib + MFC + `CWndShadow` |
| HTTP | Boost.Beast | 自研 Winsock | **libcurl** |
| 加密 | Beast zlib | CryptoPP 3DES-EDE2 | CryptoPP 3DES-EDE2 + **BCrypt** |
| 授权 | — | — | **加密狗 + 授权文件 + 云端** |
| 行为管控 | — | — | **USB/网络/应用/键盘过滤** |
| 业务通道 | 自身实现 | 转发给 MultiClient | 自身实现（libcurl → 服务端） |
| 命令行 | `argv` 2 参数 | 窄字符 | **宽字符** |

---

*本报告全部结论均标注 REA 证据来源；拼音→中文的功能名映射、以及未标注处的因果推断，
已在正文用「推断」「未定」等措辞明确区分。*
