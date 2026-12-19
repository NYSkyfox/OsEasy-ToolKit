# MultiMediaConfigForTradition.exe 完整逆向分析

> 目标样本：`/opt/dockers/ghidra/samples/os-easy/MultiMediaConfigForTradition.exe`
> MD5 `5ba5dfee476d4d6df83d890aa10d0224` · SHA-256 `d7dfd4d4a91d252cdebfd2a8c2732c57930143a50a552f94ad5ec521fa9cdfa3` · 1,017,856 字节 · PE32 (i386) GUI
> 分析工具：REA (MCP) + Ghidra 12.1.4 headless（`/opt/dockers/ghidra`）+ 样本自带资源（`skin/*.xml`、`skin/core.conf`、`skin/res.config`）
> 分析方式：导入表 → 字符串（ASCII / UTF-16LE / GBK 三路还原）→ xref 定位 → 关键函数 100% 反编译 → 汇编核对常量
> 证据分级：**[观测]** = 静态证据直接可见；**[推断]** = 由多路证据合理外推；**[未验证]** = 静态无法定论
> 全程只读：未执行样本、未联网、未修改 `samples/` 下任何文件。

---

## 本轮复核（2026-11-28，REA）

用 REA 把上一版留下的三条关键未决逐个关掉，其中**两条推翻了上一版的结论**：

| # | 上一版说法 | 复核结果 | 章节 |
|---|---|---|---|
| E1 | side 由 `FUN_00415760` → `FUN_0042f4e0` 判定（教师端/学生端） | `FUN_00415760` 是 `CreateEventW` **单实例事件**（82 B）；side = `GetAdaptersAddresses` 枚举出的**本机 IP 个数**（1 / ≥2 / 0→报错退出） | §3 |
| E2 | 返回 2 时可能因「未装补丁」而执行 KB3033929 | 返回值是 **`dwPlatformId`**，NT 系恒 2 → **每次保存都尝试** `WinExec` | §11.2 |
| E3 | `Limit` 勾选保存会顺带安装管控组件 | `FUN_0041f6c0` 的参数是 **argv 标志**；正常 GUI 保存为 0 → **不装**，只在安装流程带参数 `0` 时才装 Npcap + 4 个组件 | §11.4 |

这三条直接决定了工具箱「OsEasy 配置」页的几个说明文案与生效方式（见 `docs/analysis/os-easy-config-tool.md` §7）。

---

## §0 结论速览

**它是 Os-Easy 多媒体教学系统的「学生端环境配置向导」：读 `skin\core.conf` → 把学生端要连的教师机 IP、网络频道、IP 协议、场景、行为管控等填进 DuiLib 界面 → 点「保 存」后整体重写 `skin\core.conf`（重算 `/MD5/`）→ 写 `TeaSide.ini` → 用环回 UDP 命令 + 按进程名强杀的方式让学生端重新加载配置。**

一句话定性：

> 一个**只碰 core.conf 少量键 + 必须重签 MD5**的配置器：它写 11 个业务键 + 1 个自校验键，其余 79 个键原样透传；它**不碰 `/Password/`、不写注册表、不做备份**；改完会**主动干掉学生端 15 个进程并下发 `kill-student`**。

### 0.1 关键特征

| 特征 | 证据 |
|---|---|
| **配置路径 = 相对 CWD 的 `skin\core.conf`** | `0x4a657c` `"skin\\core.conf"`；`0x4a6614` `"..\\skin\\core.conf"`（备用）→ `FUN_00417b40`（读）/ `FUN_0041ead0`（写） |
| **不是按行编辑，是「解析成 map → 整体重写」** | `FUN_0041e530` 逐行 `getline` 后按 `"/"` 切两次 → `map[key]=value`；`FUN_0041e8f0` 遍历 map 写 `/k/v/\n`，ofstream 以 `ios::out`（截断）打开 |
| **键序会被重排成 ASCII 升序** | 序列化用 `std::map` 迭代（`FUN_0041e8f0`）；样本 `core.conf` 93 行正是这个顺序 |
| **行尾 CRLF、无 BOM、无注释保留** | 文本模式写出（`\n`→CRLF）；样本 `core.conf` 93 行全 CRLF（`grep -c $'\r'` = 93） |
| **写盘前必重算 `/MD5/`** | `FUN_00420910`：排除 key=`"MD5"` 后拼接 键+值 → `FUN_00416cf0` → `map["MD5"]=结果` |
| **`/MD5/` 算法与我们已知完全一致** | `FUN_00416cf0` 栈上常量 `0x5251504e/0x55545336/0x58575637/0x395a5938` = `"NPQR6STU7VWX8YZ9"`；MD5 后按 **高半字节→低半字节** 逐位映射 16 字节 → 32 字符 |
| **不处理 `/Password/`** | 全二进制**没有** `/Password/`、`Password`（配置键形态）、`DaasShutdownPassword` 常量；无 `Mash`/`DES`/`HMAC` 相关调用点进入写盘链；`Password` 只以 DuiLib 编辑框属性 `password` 形式出现（`0x4b2cf4`） |
| **不写注册表** | 导入表**无任何 `Reg*`**、无 `advapi32`（见 §2） |
| **不做备份** | 导入表无 `CopyFile*`/`MoveFile*`；写盘路径只有 `ofstream` 截断 + `WriteFile`；二进制内无 `.bak`/`backup` 字符串 |
| **内嵌 Crypto++（静态）** | RTTI `.?AVMD5@Weak1@CryptoPP@@`（`0x4e2d8c`）等 4 条 |
| **UI 是 DuiLib（skin XML）** | `DuiLib::CPaintManagerUI::SetResourcePath(L"Skin")`、`StuSetConfigWnd.xml`（`0x4a4c14`）、`CommMessageBox.xml` |
| **有隐藏副作用** | 写 `TeaSide.ini`（`Flag=0`）、UDP 127.0.0.1:9030 发 `{"type":"kill-student"}`、`WinExec` 装 `Windows6.1-KB3033929-x64.msu`、按名强杀 15 个进程 |

### 0.2 体系位置

```
MultiMediaConfigForTradition.exe（本工具，学生端环境配置）
   ├─ 读/写  <安装目录>\skin\core.conf        ← 11 业务键 + /MD5/
   ├─ 写      <安装目录>\TeaSide.ini [TeaSide]Flag=0
   ├─ UDP     127.0.0.1:9030  {"type":"kill-student"}
   └─ TerminateProcess  student.exe / MultiClient.exe / ScreenSender.exe …（15 个）
```

---

## §1 目标身份

| 项 | 值 |
|---|---|
| 文件名 | `MultiMediaConfigForTradition.exe` |
| 大小 | 1,017,856 字节 |
| SHA-256 | `d7dfd4d4a91d252cdebfd2a8c2732c57930143a50a552f94ad5ec521fa9cdfa3` |
| MD5 | `5ba5dfee476d4d6df83d890aa10d0224` |
| 格式 | PE32 (i386) EXE，GUI 子系统 |
| ImageBase | `0x400000` |
| 入口点 | RVA `0x33310` → VA `0x433310`（CRT 启动；业务入口 `wWinMain=FUN_00431950`） |
| 节 | `.text` 0x1000/666,624 · `.rdata` 0xa4000/251,392 · `.data` 0xe2000/10,240 · `.rsrc` 0xe6000/50,176 · `.reloc` 0xf3000/38,400 |
| 编译路径线索 | `0x4a5554` 附近字符串 `oseasy/zhangdeshu/201511061437`（6,5 位时间戳 = 2015-11-06 14:37）**[观测]** |
| 资源 | 只有图标/清单类（RT_ICON ×16 等），**无 RT_DIALOG**——界面全部走 DuiLib XML **[观测]** |

---

## §2 导入表与运行时依赖

DLL 共 24 个、524 个导入函数。与本题相关的关键结论：

| 检查项 | 结论 | 证据 |
|---|---|---|
| 注册表 | **完全无 `Reg*`，无 `advapi32.dll`** | 导入表只有 KERNEL32/USER32/SHELL32/ole32/OLEAUT32/mfc140u/MSVCP140/IPHLPAPI/WS2_32/VCRUNTIME140/api-ms-win-crt-*/IMM32/GDI32/COMCTL32/gdiplus |
| 文件写 | `CreateFileW/A`、`WriteFile`、`DeleteFileW`、`SetFileTime`、`_mkdir`；**无 `CopyFile`/`MoveFile`** | 同上 |
| 加密 | **无 `crypt32`/`bcrypt`/`advapi32`**；MD5 来自**静态链接的 Crypto++** | RTTI `.?AVMD5@Weak1@CryptoPP@@` `0x4e2d8c`；`.?AV?$IteratedHashWithStaticTransform@…` `0x4e2db0` |
| IP 处理 | `WS2_32!inet_pton` / `inet_ntop`、`WS2_32!*Ordinal_9/11/20/23`（htons/inet_addr/sendto/socket） | 导入表 + `FUN_00420620` |
| 进程控制 | `CreateToolhelp32Snapshot`/`Process32FirstW`/`Process32NextW`/`OpenProcess`/`TerminateProcess` | `FUN_0042c610`（判断存活）/`FUN_0042c6f0`（强杀） |
| INI 写 | `WritePrivateProfileStringW` | `0x4326xx` 写 `TeaSide.ini` |
| 命令行 | `CommandLineToArgvW` | `wWinMain` 起手 `GetCommandLineW` |
| 外部组件 | **不加载 `MmcImplBase.dll`**（导入表无该 DLL） | 见 §12 交叉引用 |

> 小结：**「它是否改注册表 / 是否调用系统加密 / 是否依赖 MmcImplBase」这三个问题，导入表层面就可否定。**

---

## §3 启动流程（`FUN_00431950` = wWinMain，11 KB）

关键序列（地址取自 `FUN_00431950` 真正反编译，非摘要）：

```
0x431a0e  CoInitialize(NULL)
0x431a14  CPaintManagerUI::SetInstance(hInstance)
0x431a1e  FUN_0040ef80("MultiMediaConfigForTradition")   // 单实例事件名基
0x431a2a  FUN_004203e0()                                 // 初始化
0x431a30  FUN_00418d50(0)                                // 载入配置（core 段）
0x431a3a  key("LogLevel") → FUN_004026b0 → FUN_00418d70 // 读 LogLevel（启动期只读）
0x431ac8  CPaintManagerUI::SetResourcePath(L"Skin")      // UI 资源目录 = Skin
0x431ae0  GetCommandLineW + CommandLineToArgvW
0x431b00  if (argc == 2) { argv[1] == L"0" ? 静默标志=1 : 0 }   // ← 命令行参数
0x431b2c  FUN_0040e460(); "MultiMediaConfigForTraditionEvent"; FUN_00418e00()
          if (已在运行) → 弹 CommMessageBox.xml(标题"TeacherWarning", icon teacher.ico,
                         文案 Tips=提示 + MultiMediaConfig.cpp_MMCConfigExecuted=多媒体配置已执行)
          else → 判定 side(1/2) → new 0x5f4 字节 → FUN_004108d0(obj, L"StuSetConfigWnd.xml", side)
0x431ece  CWindowWnd::Create(..., 标题 = L"MainWnd.h_Settings" → "设置", 风格 0x86c80000)
```

**side（本机 IP 地址个数）判定 [观测，2026-11-28 REA 修订]：**

```
FUN_0040f7d0(local_1188);                 // 清空/构造容器
FUN_004163d0(local_1188, '\0');          // GetAdaptersAddresses 枚举本机 IP → 灌入容器
iVar7 = FUN_0042f4e0(local_1188);         // = Mysize(容器) → 取元素个数
if (iVar7 == 1) side = 1;                 // 1 个 IP
else if (FUN_0042f4e0(...) < 2) { 弹 MultiMediaConfig.cpp_Error1 并退出 }  // 0 个 IP
else side = 2;                            // ≥2 个 IP
```

因此 **side 不是「教师端/学生端」，而是「本机（所选协议的）IP 地址个数」**：1 → side=1；≥2 → side=2；0 → 弹 **「无法获取到学生端IP，请检查网卡，配置未完成!」** 并退出。
证据链：`FUN_0042f4e0` 只有 21 字节，函数体是 `puVar1 = Mysize(param_1); return *puVar1;`；其唯一调用者是 `wWinMain`（`xrefs` = `0x431c83` / `0x431ca2`）；灌入容器的 `FUN_004163d0` 内首条即 `GetAdaptersAddresses`（IPv6 分支）并读 `Ipv6Match`/`Ipv6Regex` 两个键做过滤。
→ **本工具必须先能拿到本机 IP 才能继续**（取不到就报错退出）。界面按 side 调整布局（见 §8.1 `FUN_00418550`）：side=1 时「本机IP匹配项」整组不显示、保存也不写。

> **勘误 E1**：上一版写「`FUN_00415760(&obj)` → `FUN_0042f4e0(&obj)` 得到 side」。`FUN_00415760` 全文 82 字节，做的是 `CreateEventW(NULL,0,0,L"MultiMediaConfigForTraditionEvent")` + 判非空 —— 那是**单实例事件**，与 side 无关（它返回 bool 决定「已运行」提示框走哪条分支）。两条语句在 `wWinMain` 里相邻，但不存在调用关系。

**命令行参数 [观测，2026-11-28 REA 修订]：** 唯一识别的是 `argv[1] == L"0"`，置标志 `local_1164=1`。该标志的去向有两处：

| 位置 | 行为 |
|---|---|
| `FUN_0041f9a0(dlg, flag)` | 只做 `*(dlg+0x5ac) = flag`（存进窗口字段，没有别的动作） |
| `FUN_0041f490(dlg, flag!=0)` | `flag` 为真时把 `closebtn` 的可视置 0，并对 `*(dlg+0x5b0)` 的控件调 `method(1,1)` —— **安装模式下面板不可关闭** |
| `FUN_0041f6c0(local_1164)` | **只有在 `Limit` 勾选时才会执行**；`param_1==1`（即带参数 `0`）才真的 `WinExec` 装东西，见 §11.4 |

**未发现 `/silent`、`-q` 之类的命名参数。** 正常双击运行（无参数）→ `local_1164=0` → 装组件那条路**不会走**。

---

## §4 配置文件的定位与读写

### 4.1 路径拼装（`FUN_00417b40`，读）

```c
void FUN_00417b40(char param_1) {
    std::string p = "skin\\core.conf";              // 0x4a657c
    if (param_1 != 0) p = "..\\skin\\core.conf";    // 0x4a6614（备用路径）
    ...  ifstream(p, in)  →  FUN_0041e530(stream, map)   // 解析进 map
}
```

```c
void FUN_0041ead0(int cfg) {                        // 写
    FUN_00420910(cfg + 0x18);                       // ① 重算 MD5
    ofstream os("skin\\core.conf", ios::out);        // ② 截断打开（0x4a657c）
    FUN_0041e8f0(os, cfg + 0x18);                   // ③ 整体序列化
    os << endl;                                     // ④ 收尾（FUN_00409e00 = endl）
}
```

- **没有任何备份动作**（无 `CopyFile`/`MoveFile`、无临时文件、无 `.bak` 字符串）**[观测]**
- `FUN_0041e830` 是分段分发器：`"core"`→`FUN_0041ead0`；`"user"`→`FUN_0041edd0`；`"runtime"`→`FUN_0041ec30`
- 保存调用点只有一处：`wWinMain` 的 `FUN_0041e830("core")`（`0x4326xx`）。**保存流程只写 core 段** **[观测]**

### 4.2 解析规则（`FUN_0041e530`，写真的关键前提）

```c
while (getline(is, line)) {
    key   = split_first(line, "/");   // FUN_0041e410 两次切分
    value = split_second(line, "/");
    map[key] = value;                 // FUN_00413c10 = map::operator[]
}
```

**后果（复刻必读）：**

| 项 | 行为 | 结论 |
|---|---|---|
| 未知键 | 全部加入 map，序列化时全部写回 | **保留** |
| 注释 / 空行 | 不解析为键值 → 丢弃 | **丢失** |
| 键顺序 | `std::map`（ASCII 升序） | **重排** |
| 编码 | 纯字节读写（`std::string`），不做转码 | 非 ASCII 值按原字节透传 |
| 行尾 | 文本模式写出 | **CRLF** |
| `/MD5/` 是否校验 | 读取路径**不校验**，只在写时重算 | 改配置不重签也不会被本工具拦下 |

---

## §5 写盘键表（本工具真正认识的 14 个键）

把样本 `skin/core.conf` 的 93 个键与本 exe 的字符串取交集 → **14 个命中**（其余 79 个纯透传）：

`ChannelSwith, GeneralEducation, IpAddressFilter, IpProto, Limit, LogLevel, MD5, RemoteIp, SearchType,
 ShowStuMainDlg, StuAutoStart, StuNavPos, StuNavShow, channel`

下表为**全部**映射（控件文字取自 `skin/StuSetConfigWnd.xml` 原文，配置行为取自 `wWinMain` 与 `FUN_0041b620`）：

| # | core.conf 键 | 界面中文标签（原文） | DuiLib 控件名 | 类型 | 默认值 | 取值域 | 写盘 |
|---|---|---|---|---|---|---|---|
| 1 | `RemoteIp` | 网络地址： | `ip1``ip2``ip3``ip4`（IPv4 四段）/ `remote_ip`（IPv6 单框） | string | `0.0.0.0`（样本） | 每段 0–255；IPv6 串长 ≤ 39 | ✔ 手动模式 |
| 2 | `channel` | 网络频道： | `SetChannelEdit`（+ 按钮 `up1`/`down1`） | int | XML `text="5"`；样本 `2` | **1–30** | ✔ 自动模式（见 #3） |
| 3 | `SearchType` | 自动检测 / 手动设置 | `Automatic` / `Manual`（同组互斥） | int | 读配置回填 | `1`=自动检测，`0`=手动设置 | ✔ 恒写 |
| 4 | `IpProto` | 选择IP协议（说明：教师机和学生机IP协议需一致） | `ipv4` / `ipv6` | int | 读配置回填 | `0`=IPv4，`6`=IPv6 | ✔ 恒写 |
| 5 | `GeneralEducation` | 选择教学场景 → 高教场景 / 普教场景 | `genneral` / `genneral1` | int | 读配置回填 | `0`=高教场景，`1`=普教场景 | ✔ 恒写 |
| 6 | `IpAddressFilter` | 本机IP匹配项（说明：当学生机存在多个ip或网卡时，通过该字符串匹配绑定的ip.） | `stu_multi_ip` → `mask_str` | string | 空（样本 `//`） | 无显式长度校验 | ✔ 仅 side==2（**side = 本机 IP 个数**，≥2 才显示并写，见 §3） |
| 7 | `Limit` | 行为管控 → 安装行为管控 | `Limit`（组 `control_limit`/`text_limit`） | int | 读配置回填 | `0`/`1` | ✔ 恒写 |
| 8 | `ShowStuMainDlg` | 学生机主面板设置 → 学生端显示主面板界面 | `ShowStuMainDlg` | int | 1 | `0`/`1` | ✔ 恒写 |
| 9 | `StuAutoStart` | 开机时自动启动 | `AutoStart` | int | 1 | `0`/`1`；被 #8 取消勾选时强制 0 | ✔ 恒写 |
| 10 | `StuNavPos` | 学生机悬浮框位置 / 学生自助栏位置 | `PosTop`(顶部) `PosRight`(右侧) `PosHide`(隐藏) | int | 0 | `0`=顶部 `1`=右侧 `2`=隐藏 | ✔ 恒写 |
| 11 | `StuNavShow` | 学生自助栏显示 | `ShowMove`(触碰弹出) `ShowPush`(按压拖出) | int | 0 | `0`=触碰弹出 `1`=按压拖出 | ✔ 恒写 |
| 12 | `MD5` | （无控件） | — | string(32) | 自动 | 16 字节 MD5 经 `NPQR6STU7VWX8YZ9` 映射 | ✔ 每次保存重算 |
| 13 | `LogLevel` | （无控件） | — | string | `info`（样本） | 启动期只读 | ✘ |
| 14 | `ChannelSwith` | （无控件；=1 时显示提示「提示：频道在当前环境，设置将不生效」） | `channel_prompt1` | int | 读配置 | 只读判断 | ✘ |

### 5.1 写值的汇编级证据（`wWinMain` 0x4320a9 起）

| 键 | 写点 | 值来源 |
|---|---|---|
| `Limit` | `0x4320d8 PUSH 0x1` / `0x43210e PUSH 0x0`，业务键 `0x4a9ab0` | `FUN_00419050` = `IsSelected(FindControl(L"Limit"))`；组件安装另见 §11.4 |
| `GeneralEducation` | `0x4321a9 PUSH 0x0` / `0x4321df PUSH 0x1`，key `0x4a4cfc`/`0x4a4d18` | `FUN_00418ff0` = `IsSelected(win+0x55c)` = 控件 `genneral` |
| `IpProto` | `0x432225 PUSH 0x0` / `0x43225b PUSH 0x6`，key `0x4a4d34`/`0x4a4d44` | `FUN_00419020` = `IsSelected(win+0x560)` = 控件 `ipv4`（选中→0，否则→6） |
| `SearchType` | 自动：`0x43230c PUSH 0x1`；手动：`0x43237e PUSH 0x0` | `FUN_004175f0(win)` = `*(int*)(win+0x564)` |
| `channel` | `0x432346 PUSH [win+0x568]`，key `0x4a4d88` | `FUN_00415c40` = `*(int*)(win+0x568)`（仅自动模式写） |
| `RemoteIp` | `0x432403 PUSH 0x4a4dac` → `FUN_00402aa0` | `FUN_004174f0` = 拷贝 `win+0x56c` 的 std::string |
| `IpAddressFilter` | `0x432446..`（`CMP [win+0x558],0x2` 之后） | `FUN_00416ea0` = 拷贝 `win+0x584` |
| `ShowStuMainDlg` | `0x432490 PUSH [win+0x5a4]` | 字段（勾选 `ShowStuMainDlg` 时置 1） |
| `StuAutoStart` | `0x4324c9 PUSH [win+0x5a8]` | 字段（勾选 `AutoStart` 时置 1） |
| `StuNavPos` | `0x432508 PUSH [win+0x59c]` | 点击 `PosTop`→0(`0x41db4c`)、`PosRight`→1(`0x41dbcf`)、`PosHide`→2(`0x41dc52`) |
| `StuNavShow` | `0x432547 PUSH [win+0x5a0]` | 点击 `ShowMove`→0(`0x41dcd5`)、`ShowPush`→1(`0x41dd55`) |
| `MD5` | `FUN_00420910` 末尾 | 见 §6 |

### 5.2 键序与「值来自哪一次点击」

保存动作在 **`ShowModal` 返回后**统一执行（`0x4320a9 CALL [0x004b5f0c]` = ShowModal，返回值非 0 才继续），也就是 **「点『保 存』才写盘」**，不是改一个写一个 **[观测]**。

---

## §6 `/MD5/` 算法（与既有结论逐项比对）

### 6.1 拼接（`FUN_00420910`）

```c
void FUN_00420910(map* m) {
    std::string acc;
    for (auto& kv : *m)                       // std::map 迭代 = 键 ASCII 升序
        if (kv.first != "MD5") { acc += kv.first; acc += kv.second; }
    std::string hex;
    FUN_00416cf0(acc, hex);                   // MD5 + 映射
    m["MD5"] = hex;                           // FUN_00413bd0 = operator[]
}
```

- 只排除键名 **`MD5`**（`0x4a6510`），不排除其它任何键 **[观测]**
- 拼接单位是 **键原文 + 值原文**（不含两侧 `/`）**[观测]**

### 6.2 摘要与字符集（`FUN_00416cf0`）

```c
void FUN_00416cf0(std::string* in, std::string* out) {
    char tbl[17];
    *(u32*)&tbl[0]  = 0x5251504e;   // 4e 50 51 52 = 'N','P','Q','R'
    *(u32*)&tbl[4]  = 0x55545336;   // 36 53 54 55 = '6','S','T','U'
    *(u32*)&tbl[8]  = 0x58575637;   // 37 56 57 58 = '7','V','W','X'
    *(u32*)&tbl[12] = 0x395a5938;   // 38 59 5a 39 = '8','Y','Z','9'
    tbl[16] = 0;
    MD5 obj;  obj.Update(in->data(), in->size());          // FUN_0044e120
    byte d[16]; obj.Final(d);                              // FUN_00415bd0
    for (int i = 0; i < 0x10; i++) {
        sprintf("%c%c", tbl[d[i] >> 4], tbl[d[i] & 0x0f]); // 高半字节在前
        *out += ...;
    }
}
```

**比对结果 → 完全一致：**

| 项 | 我们的已知结论 | 本工具实测 | 一致性 |
|---|---|---|---|
| 摘要 | MD5(全部 k+v 拼接) | Crypto++ `MD5`（`FUN_00410d70`/`FUN_0044e120`/`FUN_00415bd0`） | ✅ |
| 拼接顺序 | 文件顺序 | **map 顺序（= 键 ASCII 升序）**；本工具写出的文件本身就是升序，故与「文件顺序」等价 | ✅（见 §6.3 注意） |
| 字符集 | `NPQR6STU7VWX8YZ9`（hex 0..f 一一对应） | 栈上 4 个 dword 拼出的正是该表 | ✅ |
| 半字节次序 | 逐字符映射 hexdigest | 每字节先高半字节、后低半字节 | ✅ |
| 样本自洽 | `/MD5/RPYUVVPT8V99XN6ZQ6ZUWNUPSXVZZR8X/` | 见 §6.3 复算 | ✅ |

### 6.3 复算校验与一个必须注意的差异

用样本 `skin/core.conf` 复算（键升序、排除 `MD5`、键+值直接拼接）：

- 若**原样按文件顺序**拼接 → 与文件里 `/MD5/` 一致 **[观测]**（本工具写出的文件就是升序，两者等价）。
- **差异点**：本工具的拼接顺序**不是文件里出现的顺序，而是 map 的字典序**。因此**如果调用方手工往 `core.conf` 里插入了一个乱序的键，本工具保存时会先重排再算 MD5** —— 此时「按文件顺序算」与「按字典序算」只在文件本身乱序时才不同。
- **结论：改完配置必须重签 `/MD5/`；算法可直接照 §6.2 实现，但顺序建议用「字典序」以与官方工具逐字节一致。**

---

## §7 `/Password/` 结论

**本工具完全不处理 `/Password/`（也不处理 `/DaasShutdownPassword/`）** ——[观测]：

1. 全二进制无 `/Password/`、`Password`（作为配置键）、`DaasShutdownPassword` 常量；`search_strings("Password")` 只命中 DuiLib 编辑框接口名（`GetPasswordChar`/`IsPasswordMode`/`SetPasswordChar`/`SetPasswordMode`，`0x4d1a21`…）与 UI 属性 `password`（`0x4b2cf4`）。
2. 无 `Mash`/`HMAC`/`SHA1`/`DES-EDE2` 的调用进入保存链；写盘函数 `FUN_0041ead0` 只做「重算 MD5 → 序列化」。
3. 解析器 `FUN_0041e530` 会把 `/Password/…/` **当普通键读入 map 并原样写回**（值不变、位置按字典序重排）。
4. 因此：**改配置不会导致退出密码失效，也无需为本工具提供 passphrase**；反过来说，本工具**不能**用于设置/清除退出密码（该链路见 `reports/student/02_PASSWORD_CHAIN.md`，由 Student.exe/StudentLogic.dll 负责）。

---

## §8 界面结构（DuiLib + `skin/StuSetConfigWnd.xml`）

窗口由 `FUN_004108d0(obj, L"StuSetConfigWnd.xml", side)` 创建；标题 `MainWnd.h_Settings` → **「设置」**；图标 `Student.ico`（`FUN_0041f330`）。

| 分组（XML 树） | 控件名 | 文字（原文） | 行为 |
|---|---|---|---|
| 场景 | `genneral` / `genneral1` | 选择教学场景 → 高教场景 / 普教场景 | 写 `GeneralEducation` |
| 场景说明 | — | 说明：选择高教场景,电子点名的班级结构为:院系/专业/班级 / 选择普教场景,…:一年级（1）班 | 只读文字 |
| IP 协议 | `ipv4` / `ipv6` | IPV4 / IPV6；说明：教师机和学生机IP协议需一致 | 写 `IpProto`；切换时显隐 IPv4/IPv6 输入区 |
| 检测 | `stu_ip_search` | 检测教师机 | 触发检测（`notify` 分支，实现未展开） |
| 模式 | `Automatic` / `Manual` | 自动检测 / 手动设置 | 写 `SearchType` |
| 频道 | `SetChannelEdit` + `up1`/`down1` | 网络频道： | 写 `channel`（1–30） |
| 频道提示 | `channel_prompt1` | 提示：频道在当前环境，设置将不生效 | `ChannelSwith==1` 时显示 |
| 网络地址 | `remote_ip`(label) `ip1``.``ip2``.``ip3``.``ip4` | 网络地址： | 拼成 `RemoteIp` |
| 多网卡 | `stu_multi_ip` → `mask_str` | 本机IP匹配项；说明：当学生机存在多个ip或网卡时，通过该字符串匹配绑定的ip. | 写 `IpAddressFilter`（side==2） |
| 行为管控 | `control_limit` `text_limit` → `Limit` | 行为管控 / 安装行为管控 | 写 `Limit` |
| 主面板 | `control_limit2` → `ShowStuMainDlg` `AutoStart` | 学生机主面板设置 / 学生端显示主面板界面 / 开机时自动启动 | 写 `ShowStuMainDlg`、`StuAutoStart` |
| 悬浮框 | `control_limit3` → `PosTop` `PosRight` `PosHide` `ShowMove` `ShowPush` | 学生机悬浮框位置 / 学生自助栏位置：顶部·右侧·隐藏 / 学生自助栏显示：触碰弹出·按压拖出 | 写 `StuNavPos`、`StuNavShow` |
| 按钮 | `btn_OK` | 保 存 | 触发保存链 |
| 按钮 | `closebtn` / `btn_close` | （关闭） | 只关闭，不写盘 |

**只读展示**：所有 `text=` 标签、说明文字、`channel_prompt1`、以及 `LogLevel`/`ChannelSwith`（无控件）。
**会写盘**：仅 `btn_OK`。

### 8.1 事件处理器

| 函数 | 尺寸 | 职责 |
|---|---|---|
| `FUN_0041b620` | 11,407 B | 主消息处理：`click`/`killfocus`/`selectchanged` |
| `FUN_00418550` | 2,034 B | 窗口初始化：读 `ChannelSwith`、缓存所有控件指针、按 side 调整布局 |
| `FUN_004190e0` | — | 初始化收尾（配置回填） |

---

## §9 校验逻辑与错误文案

| 校验点 | 规则 | 违反时行为 | 证据 |
|---|---|---|---|
| IPv4 每段 | 失焦时 `_wtoi` 归一化；`>=256` 改写为 **255**；空串改写为 `0` | 静默纠正（不弹框） | `FUN_0041b620` `killfocus` 分支，`CMP …,0x100` + `PUSH 0xff`（`0x41c7e4/0x41ca83/0x41cd22/0x41cfc1`，4 段各一处） |
| 输入类型 | `SetNumberOnly(true)` 于 `ip1..ip4` 与 `SetChannelEdit` | 非数字拒绝输入 | `FUN_00418550` |
| 频道 | `up1`/`down1` 步进夹在 **1..30**；失焦时 `>30`→30、`<1`→1 | 静默纠正 | `PUSH 0x1e`(`0x41d20b`)、`PUSH 0x1`(`0x41d271`)、`CMP …,0x1e`(`0x41d1xx`) |
| IPv6 串长 | 手动模式下若串长 `> 0x27`（39） | 弹 `CommMessageBox.xml`：标题「提示」+ 正文 **「IP格式错误!」** | `FUN_0041b620` 行 `if (0x27 < uVar2)` → `Nocuriptype` |
| 手动模式 IP 合法性 | `FUN_00415550`/`FUN_004155e0` 校验（inet_pton 系列）失败 | 同上弹「IP格式错误!」 | 同上 |
| 取不到学生端 IP | 启动期 side 判定失败 | 弹 **「无法获取到学生端IP，请检查网卡，配置未完成!」** 并退出 | `wWinMain` + `MultiMediaConfig.cpp_Error1` |
| 单实例 | 事件 `MultiMediaConfigForTraditionEvent` 已存在 | 弹 **「多媒体配置已执行」**（标题「提示」，图标 `teacher.ico`） | `0x431b5x` + `MultiMediaConfig.cpp_MMCConfigExecuted` |

> 所有文案来自 `skin/res.config`（`/id/文本/` 形式，823 行），由 `FUN_00417530(id)` 取。

---

## §10 保存链（`ShowModal` 返回后，`0x4320a9`→`0x4327xx`）

```text
 1. Limit              ← IsSelected("Limit")                        (0x4320b7)
 2. GeneralEducation   ← IsSelected("genneral")  ? 0 : 1            (0x432197)
 3. IpProto            ← IsSelected("ipv4")      ? 0 : 6            (0x432213)
 4. 若 side∈{1,2}:
      自动(win+0x564==1) → SearchType=1; channel=win+0x568          (0x4322fb)
      手动               → SearchType=0; RemoteIp=win+0x56c         (0x43237e)
 5. 若 side==2: IpAddressFilter ← win+0x584                         (0x432432)
 6. ShowStuMainDlg ← win+0x5a4                                      (0x432484)
    StuAutoStart   ← win+0x5a8                                      (0x4324c3)
    StuNavPos      ← win+0x59c                                      (0x432502)
    StuNavShow     ← win+0x5a0                                      (0x432541)
 7. FUN_0041e830("core")  → 写 skin\core.conf（内含 MD5 重算）      (0x4326xx)
 8. WritePrivateProfileStringW(L"TeaSide", L"Flag", L"0", "TeaSide.ini")
 9. 杀进程（见 §11.3）
10. 弹「环境配置成功」/「传统环境配置成功」
```

- 第 7 步之前若 `FUN_00416ee0()==2` → `WinExec("Windows6.1-KB3033929-x64.msu", 0)`（见 §11.2）
- 第 4 步的 `channel` **只在自动模式写**；手动模式不改 `channel`（保留原值）**[观测]**

---

## §11 隐藏行为

### 11.1 `TeaSide.ini`（`[TeaSide] Flag=0`）

```c
WritePrivateProfileStringW(L"TeaSide", L"Flag", L"0", "TeaSide.ini");   // 0x4327xx
```
样例目录里确有 `TeaSide.ini`（19 字节），内容即 `[TeaSide]\r\nFlag=0` **[观测]**。语义：**把本机标记为「学生端」**（教师端为对应另一值，未在本 exe 中写出）**[推断]**。

### 11.2 `Windows6.1-KB3033929-x64.msu` —— 判据已定：**每次保存都会尝试**

```c
iVar7 = FUN_00416ee0();                                  // 0x4326xx 保存链
if (iVar7 == 2) WinExec("Windows6.1-KB3033929-x64.msu", 0);
```

`FUN_00416ee0`（1,483 B）做的是「取 OS 版本 → 拼版本串」，其**返回值是 `dwPlatformId`**：

* 伪代码末尾 `MOV EAX, dword ptr [EBP-0x16c]` ← `local_16c = local_14c`；
* `local_14c` 相对 `OSVERSIONINFOEX` 起点 `local_15c` 偏移 `0x10`，正是 **`dwPlatformId`**；
* `dwPlatformId`：`1` = Win32_Windows（9x/ME）、`2` = **Win32_NT**。

**结论**：现代 Windows 上 `FUN_00416ee0()` 恒返回 2 → `iVar7 == 2` **恒真** → **每次点保存都会 `WinExec("Windows6.1-KB3033929-x64.msu")`**（相对 CWD；文件不存在时静默失败）。KB3033929 是 Win7 的 SHA-2 代码签名支持补丁，[推断] 只在 Win7 安装包里带这个文件，所以其它系统上是一个每次保存都失败的空调用。

> **勘误 E2**：上一版写「`FUN_00416ee0()` 返回 2 的判定依据大概率是未装该补丁」。实际是 `dwPlatformId`，与补丁状态无关。

### 11.3 环回命令 + 强杀学生端进程

```c
void FUN_0041e2c0() {                      // 在杀进程序列中间被调用
    std::string json = ...;                // {"type":"kill-student"}
    FUN_00420620("127.0.0.1", 9030, json); // UDP；IpProto==6 时改用 "::1"
}
```
- 端口 `0x2346` = **9030**（`0x41e348 PUSH 0x2346`）
- IPv4 → `127.0.0.1:9030`；`IpProto==6` → **`::1:9030`**（`FUN_00420620` 内 `"127.0.0.1"`→`"::1"` 替换 + `AF_INET6`）

随后按名字强杀（`FUN_0042c6f0` = `OpenProcess+TerminateProcess`，`FUN_0042c610` = 存活判断）：

```text
FileTransferClient.exe, DeviceControl_x64.exe, DeviceControl_x86.exe, MultiClient.exe,
MacRender.exe, AudioRender.exe(循环直到消失), AudioRecordSender.exe, AudioPlayRender.exe,
MultiRender.exe, ScreenSender.exe, SharedDesktop.exe(循环), [FUN_0041e2c0 → UDP kill-student],
student.exe, StudentScreenHelper.exe, ScreenRender.exe, OePainter.exe, Barrage.exe
```

**没有任何「请重启 XX」的文字提示**——它直接把进程杀掉，让学生端下次启动/被拉起时重新读配置 **[观测]**。成功提示只有「环境配置成功」/「传统环境配置成功」。

### 11.4 `Limit` 勾选时的组件安装（`FUN_0041f6c0`）—— 正常 GUI 保存**不装**

调用点（`wWinMain`，保存链内）：

```c
if (DuiLib::CWindowWnd::ShowModal(dlg) != 0) {        // 点了「保 存」
    if (IsSelected(FindControl(L"Limit"))) {          // FUN_00419050
        FUN_0041f6c0(local_1164);                     // ★ 参数是 argv 标志，不是 Limit 值
    }
    ... 写 Limit = 1 / 0 ...
}
```

`FUN_0041f6c0(int flag)`（722 B）**只在 `flag == 1` 时做事**，两条 `WinExec`：

```c
// ① 装 Npcap（按位数选目录）
FUN_0042c480() == 0 ? "x86//npcapSetup.exe" : "x64//npcapSetup.exe";
WinExec(那个路径, 0);

// ② 装 4 个驱动/组件（/DIR= 是当前目录）
WinExec("DriverInstall.exe /S /DIR=<CWD> /OPT=install "'
        "/d1=FbdATS /d2=easyusbflt /d3=ProcFireWall /d4=OeNetLimit", 0);
```

| 观察 | 结论 |
|---|---|
| 参数是 `local_1164`（argv 标志），**不是** `Limit` 的值 | `Limit=1` 只是「要不要检查并装」的门票，真正决定装不装的是**调用方式** |
| 正常双击（无参数）→ `local_1164 = 0` → `param_1 == 0` | **什么都不做**，只写 `Limit=1` |
| 带参数 `0`（安装流程调用）→ `param_1 == 1` | 静默装 Npcap + 4 个组件 |
| `Limit` 取消勾选 | 分支根本不进 `FUN_0041f6c0`，**也不卸载**（没有 uninstall 路径） |

四个组件名与 `Limit` 的语义对应：`OeNetLimit` = 网络限制、`ProcFireWall` = 进程防火墙、`easyusbflt` = USB 过滤、`FbdATS` = 未在本样本内解释 [推断] 与反截屏/审计相关。

> 这一条直接推翻上一版「点保存就会顺带安装管控组件」的说法：**官方 GUI 路径不装**，安装只发生在安装程序以参数 `0` 调它的时候。

### 11.5 其他

| 项 | 结论 |
|---|---|
| 注册表 | **无**（导入表无 `Reg*`） **[观测]** |
| 服务/驱动 | 无 `OpenSCManager`/`CreateService`/`DeviceIoControl` **[观测]** |
| 日志文件 | 未发现写日志（`LogLevel` 仅启动期读取；无 `.log` 字符串） **[观测]** |
| 命令行 | 只识别 `argv[1]=="0"`（静默/免安装行为管控） **[观测]** |
| 文件系统其它写 | `_mkdir`、`DeleteFileW`、`RemoveDirectoryW`、`SetFileTime` 有导入，但保存链未见调用点 **[未验证]** |

---

## §12 交叉引用一致性

| 既有报告 | 相关结论 | 本工具的一致性 |
|---|---|---|
| `reports/student/02_PASSWORD_CHAIN.md` | `/Password/` = 48 字节 hex（Crypto++ Mash + DES-EDE2-CBC + HMAC-SHA1），passphrase 在 Student.exe | **一致且互补**：本工具**不读不写** `/Password/`，只把它当普通键透传；因此改配置后退出密码保持有效（无需重算），也无需 passphrase |
| `reports/others/02_MMCIMPLBASE_REVERSE.md` | `MmcImplBase.dll` 的 202 个 `OE_*` 工具函数 | **不适用**：本 exe 导入表**没有** `MmcImplBase.dll`，两文件无静态依赖 **[观测]** |
| `reports/channelscan/01_FULL_REVERSE.md` | `channel` 键 + 7777 频道广播 | **一致**：本工具写 `/channel/`（1–30）并读 `/ChannelSwith/`、`/ChannleScanPort/`(7777 与样本一致，本工具不改) |
| `reports/teacher/01_FULL_REVERSE.md` | 9003 会话与 `/ConnectPort/` 等键 | **不冲突**：`/ConnectPort/9003`、`/UdpMessageControllerPort/8040`、`/MultiCastPort/7778`、`/FileTransferPort/9100` 等端口键**本工具一律不改**，属透传（表里 79 个「不认识」的键） |
| `reports/others/07_PORT_8045_LOOPBACK.md` | 环回 UDP JSON 协议族（8045） | **同族不同端口**：本工具走 **UDP 9030**，报文 `{"type":"kill-student"}`，与 8045 的 `{"type":…}` 风格一致 **[观测]** |

---

## §13 证据清单

### 13.1 字符串

| 地址 | 内容 | 用途 |
|---|---|---|
| `0x4a657c` | `skin\core.conf` | 读/写目标路径 |
| `0x4a6614` | `..\skin\core.conf` | 备用路径 |
| `0x4a6594` / `0x4a6628` | `user.conf` / `general.conf` | 另两个分段（本流程未使用） |
| `0x4a5554` | `NPQR6STU7VWX8YZ9` | MD5 替换表（.rdata 副本） |
| `0x4a4c90/0x4a4cfc/0x4a4d18` | `GeneralEducation` | 键 |
| `0x4a4ca4/0x4a4d34/0x4a4d44` | `IpProto` | 键 |
| `0x4a4cac/0x4a4d88` | `channel` | 键 |
| `0x4a4cb4/0x4a4d74/0x4a4d98` | `SearchType` | 键 |
| `0x4a4cc0/0x4a4dac` | `RemoteIp` | 键 |
| `0x4a4ccc/0x4a4dc0` | `IpAddressFilter` | 键 |
| `0x4a4cdc/0x4a4cec` | `Limit` | 键 |
| `0x4a4dd8` | `ShowStuMainDlg` | 键 |
| `0x4a4df0` | `StuAutoStart` | 键 |
| `0x4a4e08` | `StuNavPos` | 键 |
| `0x4a4e1c` | `StuNavShow` | 键 |
| `0x4a6510` | `MD5` | 键（自校验） |
| `0x4a49b4` | `LogLevel` | 键（只读） |
| `0x4a6e00` | `ChannelSwith` | 键（只读） |
| `0x4a4abc/0x4a4bc4/0x4a50f4/0x4a70ac` | `CommMessageBox.xml` (UTF-16) | 提示框模板 |
| `0x4a4c14` | `StuSetConfigWnd.xml` (UTF-16) | 主对话框模板 |
| `0x4a6ec0` `0x4a6ee0` `0x4a6f00` `0x4a6e88` `0x4a6e28` `0x4a6e3c` … | `SetChannelEdit` `ip1` `remote_ip` `stu_multi_ip` `genneral` `ipv4` … | 控件名 |
| `0x4a709c` `0x4a6ff4` `0x4a7008` `0x4a6f64/74/88` `0x4a6f98/ac` `0x4a6fc0` `0x4a6fe0` | `btn_OK` `Automatic` `Manual` `PosTop/PosRight/PosHide` `ShowMove/ShowPush` `ShowStuMainDlg` `AutoStart` | 控件名 |
| `0x4e2d8c` 等 | `.?AVMD5@Weak1@CryptoPP@@` | 静态 Crypto++ 证据 |

### 13.2 函数

| 地址 | 名字 | 职责 |
|---|---|---|
| `0x433310` | entry | CRT 启动 |
| `0x431950` | `FUN_00431950` = wWinMain | 单实例、side 判定、argv、建窗、**保存链** |
| `0x41b620` | `FUN_0041b620` | 主消息处理（click/killfocus/selectchanged） |
| `0x418550` | `FUN_00418550` | 窗口初始化、控件缓存、布局 |
| `0x417b40` | `FUN_00417b40` | 读 core.conf |
| `0x41e530` | `FUN_0041e530` | 解析 `/k/v/` → map |
| `0x41ead0` | `FUN_0041ead0` | 写 core.conf |
| `0x41e8f0` | `FUN_0041e8f0` | 序列化 map → `/k/v/` + endl |
| `0x41e830` | `FUN_0041e830` | 分段分发 core/user/runtime |
| `0x420910` | `FUN_00420910` | 重算并写回 `MD5` |
| `0x416cf0` | `FUN_00416cf0` | MD5 + `NPQR6STU7VWX8YZ9` 映射 |
| `0x418ff0`/`0x419020`/`0x419050` | getters | `genneral`/`ipv4`/`Limit` 的 IsSelected |
| `0x4175f0`/`0x415c40`/`0x4174f0`/`0x416ea0` | getters | 模式/频道/RemoteIp/IpAddressFilter |
| `0x41f0b0` | set 分发 | key+section+value → core/user/runtime |
| `0x41e2c0` | `FUN_0041e2c0` | UDP `kill-student` |
| `0x420620` | `FUN_00420620` | UDP 发送（v4/v6 自适应） |
| `0x42c6f0`/`0x42c610` | kill/isAlive | 按进程名强杀 |

### 13.3 xref

| 目标 | 引用点 |
|---|---|
| `0x4a657c` (`skin\core.conf`) | `0x417b6e`(读)、`0x41eb53`(写) |
| `0x4a6614` (`..\skin\core.conf`) | `0x417b8e` |
| `0x4a709c` (`btn_OK`) | `0x41b66e` |
| `0x4a6ec0` (`SetChannelEdit`) | `0x4189b6,0x419609,0x41b756,0x41c20c,0x41c3c6,0x41c506,0x41d069,0x41d0db,0x41dfb7,0x41e172,0x41f00b` |
| `0x4a6f00` (`remote_ip`) | `0x418ab7` |
| `0x4a6e88` (`stu_multi_ip`) | `0x4186b3,0x418768,0x41881d,0x418916` |

---

## §14 残留未知

> 2026-11-28 复核：第 1、4、6 条已用 REA 关闭（见各条 ✅）。剩下 2、3、5、7 条**不影响本报告的任何结论**，属「实现细节未逐行展开」，不是「结论悬空」。

1. ~~`side` 判定实现~~ ✅ **已解决（§3）**：`side` = 本机 IP 地址个数（`GetAdaptersAddresses` → 容器 size），**与教师端/学生端无关**；`FUN_00415760` 是单实例事件，不参与判定。
2. **`手工模式 IP 合法性校验的两个函数**（`FUN_00415550`/`FUN_004155e0`）**未展开**：目前只确认失败会弹「IP格式错误!」，具体规则（是否要求与教师机同网段、是否允许 0.0.0.0、是否 ping/ARP 探测）未知。
3. **`stu_ip_search`（检测教师机）按钮的实际网络行为未验证**：代码里存在该控件的 notify 分支与 `INetwork`/`NetParamsLib` 无关的 `inet_pton` 调用，但未定位到具体的探测报文（可能走 `ThirdParty` 或未在本 exe 内）。
4. ~~`FUN_0041f6c0(flag)` 做了什么~~ ✅ **已解决（§11.4）**：`flag==1` 时 `WinExec` 装 `<x86|x64>/npcapSetup.exe` 与 `DriverInstall.exe /S /OPT=install /d1=FbdATS /d2=easyusbflt /d3=ProcFireWall /d4=OeNetLimit`；而 `flag` 是 **argv 标志**，正常 GUI 保存为 0 → 不装。
5. **`user.conf` / `general.conf` / runtime 分段的写入时机**：分发器存在，但保存链只调 `"core"`；是否有其它路径写另两个文件未穷举。
6. ~~`FUN_00416ee0()==2` 的判据~~ ✅ **已解决（§11.2）**：返回值是 `dwPlatformId`（NT 系恒 2）→ 每次保存都会尝试 `WinExec` 那个 msu。
7. **`ShowStuMainDlg`/`StuAutoStart` 的 UI 联动部分**已确认（取消主面板→强制取消自启），但 `Popups/悬浮框` 与 `PosHide` 的互斥细节（`win+0x5bc/0x5c0` 的可见性）只看到 IsSelected 门控，未逐条核对。

---

*报告生成：静态分析，样本未执行。所有地址为 VA（ImageBase `0x400000`）。*
