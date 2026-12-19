# 教师端 / 学生端「收发消息」专题（UI、发送链、接收链与抓包）

> 样本：`Teacher.exe`（md5 `7b999b972ea50b540c44800be1e4e465`，3,732,480 B，ImageBase `0x400000`）、`Student.exe`（2,161,152 B，ImageBase `0x400000`）、`MainLogic.dll`（md5 `022b8f1be58b9c02a0d4f0022d038f0f`，sha256 `781bd0878cc5b16bd6084715f3295ebf3b14c825a851d6f0ca2554155e9e60cf`，1,684,480 B，ImageBase `0x10000000`）、`StudentLogic.dll`（md5 `0b79c3f65fff8c74ca74776fc730af76`，sha256 `468ddbe85dccd0bf36bf2056bbce7e227e610e6d9ce5e9460306ab42324c1700`，2,887,680 B，ImageBase `0x10000000`）
> 配套资料：`../../samples/os-easy/skin/MainInterface.xml`、`StuSendMsgWnd.xml`、`StuChatSetMenu.xml`；静态伪代码导出 `../../outputs/{teacher,student,mainlogic,studentlogic}/decompiled.jsonl`；现场抓包 `../../outputs/pcap_analysis/{教师机抓包,学生机抓包}/9003_frames.jsonl`（2026-11-10，见 `../pcap/01_FIELD_CAPTURE_ANALYSIS.md`）
> 证据口径：✅ 静态字节/反汇编/抓包直证；「推断」逻辑成立但未动态验证；「未验证」尚无静态或抓包证据。

---

## 0. 摘要

| 项 | 结论 |
|---|---|
| 官方教师端消息栏位置 | `MainInterface.xml` 右侧 `State` 面板（宽 309px），顶部页签组第 2 项「收发消息」（`name="news"`，默认 `selected="true"`）；页内上方为消息历史控件 `<Wnd name="Send" menu="true"/>`，下方 94px 发送区含「发送到」`MesCombo`（默认「所有学生」，`userdata="*"`）、「消息内容」`chatEdit`、`sendmessage`、`clear`、`chatsetmenu` ✅ |
| 官方学生端消息窗 | `StuSendMsgWnd.xml`（430×345，标题「收发消息」）：上方历史区 `<Wnd/>`（高 230），下方 `chatEdit` 输入框（320×55）、`clear` / `sendmessage` / `chatsetmenu` 按钮；发送方式菜单 `StuChatSetMenu.xml` 提供「按Enter键发送消息」与「按Ctrl+Enter键发送消息」 ✅ |
| 线上命令与编码 | 双向均为 `cmd 0x10`，载荷为 UTF-16LE 文本；教师→学生 `f1=0 f2=0 f3=0`，学生→教师 `f1=0 f2=0 f3=载荷字节数`（抓包 30B / 20B 两帧逐字节解码） ✅ |
| 教师端发送链 | `Teacher.exe!FUN_0056cc60`（`sendmessage` 分支 `0x575e10`）→ `FUN_005813b0`（`0x576041`）→ `FUN_00567080`（动态加载 `MainLogic.dll!Message`）→ `MainLogic.dll!FUN_10066460` 构造 `{0x10,0,0,0}` + UTF-16LE 文本并走 `message` 通道发送 ✅ |
| 学生端发送链 | `Student.exe!FUN_004a24c0`（`sendmessage`）→ `FUN_004a7d50` → `FUN_004a0f50`（动态加载 `StudentLogic.dll!Message`）→ `StudentLogic.dll!FUN_10081490` 投递内部消息 `0x10`（`arg2 = 文本字节数`）→ 抓包上行 `cmd 0x10 f3=20` ✅ |
| 教师端接收 | `MainLogic.dll!FUN_1005ed80` 入站分派含 `cmd 0x10` 分支：0x5000 字节缓冲复制载荷 → 宽字符串 → `FUN_10056630(Logic+0x2f8, 0x10)` 经回调对象派发；该分派器中未见 `0x0A` 分支 ✅ |
| 学生端接收 | `StudentLogic.dll!FUN_10076160` 的 `0x0A` 分支用 `0x100` 缓冲区、`0x10` 分支用 `0x5000` 缓冲区，均复制载荷后调用 `FUN_100136c0` + `FUN_1006f890` 转发到界面层 ✅ |
| 文本消息码关系 | 官方「收发消息」使用 `0x10`（UTF-16LE，≤0x5000 字节缓冲）；`0x0A` 也是学生端文本分支（≤256 B），但教师端入站分派器 `FUN_1005ed80` 未见 `0x0A` 分支 |

---

## 1. 教师端右侧「收发消息」页布局（`MainInterface.xml`）

### 1.1 面板与页签

| 元素 | XML 位置/属性 | 说明 |
|---|---|---|
| 右侧面板 | `State` `width="309"` `bkcolor="#FFE5ECF6"` `inset="0,6,7,6"` | 教师端主窗口右侧状态/消息面板 |
| 功能页签 | `FuncPanel` 高 60，`Option` 组 `contenttab` | 依次为「奖励排行」`reward`、「收发消息」`news`（`selected="true"`）、「举手状态」`handup`、「查看作业」`homework`、「语音连麦」`btnVoice` |
| 未读计数 | `MsgNum` / `HandNum` / `HomeWorkNum`（`float="true"`，`visible="false"` 初值） | 各页签角标，默认隐藏 |
| 页内容栈 | `TabLayout name="Prompts"` | 第一页即「收发消息」页 |

### 1.2 「收发消息」页控件

| 控件 | XML 定义 | 对应界面元素 |
|---|---|---|
| 消息历史 | `<Wnd name="Send" menu="true"/>` | 上方历史区（高度自适应）；`Send` 为窗口/自定义控件占位 |
| 发送区 | `HorizontalLayout height="94" bkcolor="#FFE5ECF6"` | 下方发送控制区 |
| 发送目标标签/下拉 | `Label text="发送到："`；`Combo name="MesCombo" width="226" height="22" dropboxsize="226,80"` | 默认唯一列表项：`<ListLabelElement text="所有学生" selected="true" userdata="*"/>` |
| 消息内容标签/输入 | `Label text="消息内容："`；`RichEdit name="chatEdit" width="155" height="54" vscrollbar="true" autovscroll="true"` | 输入框，可多行（RichEdit） |
| 发送按钮 | `Button name="sendmessage" text="发 送" pos="233,67" width="60" height="26"` | 触发发送 |
| 清空按钮 | `Button name="clear" text="清 空" pos="233,37" width="60" height="26"` | 清空历史（与发送按钮上下排列） |
| 发送方式菜单 | `Button name="chatsetmenu" pos="278,76" width="8" height="8"` | 小箭头；`Teacher.exe` / `Student.exe` 均引用 `StuChatSetMenu.xml` |

控件文本的取值与发送入口在 `Teacher.exe!FUN_0055f9d0`（主窗口初始化）中绑定：

- `FindControl(L"MesCombo")` → `MainWnd + 0x85c`（发送目标下拉）
- `FindControl(L"chatEdit")` → `MainWnd + 0x594`（消息内容输入）
- `FindControl(L"Prompts")` → `MainWnd + 0x5cc`（右侧页签栈）

### 1.3 发送方式菜单（`StuChatSetMenu.xml`）

菜单窗口大小 180×64，含两项：

| `ListContainerElement name` | 文本 |
|---|---|
| `Enter` | 按Enter键发送消息 |
| `CtrlEnter` | 按Ctrl+Enter键发送消息 |

`ChoiceEnter` / `ChoiceCtrlEnter` 为勾选标记；默认显示 `ChoiceEnter`（选中 Enter 发送），`ChoiceCtrlEnter` 初始 `visible="false"`。`Teacher.exe` 字符串中有 `chatsetmenu`、`StuChatSetMenu.xml`（文件偏移 `0x2b1b2c`/`0x2b1b44` 附近），可确认教师端复用同一菜单资源 ✅；菜单勾选状态如何持久化/切换未逐指令验证（未验证）。

---

## 2. 学生端「收发消息」窗口（`StuSendMsgWnd.xml`）

| 元素 | XML 定义 | 说明 |
|---|---|---|
| 窗口 | `Window size="430,345" caption="0,0,0,25" roundcorner="3,3"` | 独立消息窗 |
| 标题栏 | `Text text="收发消息"` + `minbtn` / `btn_close` | 可最小化/关闭 |
| 历史区 | `<HorizontalLayout height="230"><Wnd /></HorizontalLayout>` | 上方消息显示区 |
| 输入框 | `RichEdit name="chatEdit" width="320" height="55"` | 位于下方 64px 区域 |
| 清空 | `Button name="clear" text="清 空" pos="335,1" width="70" height="25"` | 清空输入/历史（与发送按钮上下排列） |
| 发送 | `Button name="sendmessage" text="发 送" pos="335,31" width="70" height="25"` | 触发发送 |
| 发送方式菜单 | `Button name="chatsetmenu" pos="390,40" width="8" height="8"` | 复用 `StuChatSetMenu.xml` |

`Student.exe` 中 `chatEdit` 查找位于 `FUN_0049f770`（`FindControl(L"chatEdit")`，保存到对象 `+0x544`），`StuSendMsgWnd` 的点击分派位于 `FUN_004a24c0`（引用字符串 `sendmessage`、`chatsetmenu`、`clear`，函数内还处理 `btn_close`/`minbtn`）。

---

## 3. 协议与现场抓包实测

### 3.1 帧结构

9003 TCP 帧格式与既有报告一致：

```text
[u32 frameLen][u32 cmd][u32 f1][u32 f2][u32 f3][payload]
frameLen = 16 + len(payload)
```

### 3.2 实测两帧（双点抓包一致）

| 方向 | 文件/序号 | 时间(s) | cmd | f1 | f2 | f3 | payload_len | payload（十六进制） | UTF-16LE 解码 |
|---|---|---|---:|---:|---:|---:|---:|---|---|
| 教师→学生 | `教师机抓包/9003_frames.jsonl` idx 72；`学生机抓包` idx 72 | 282.0927 / 292.8109 | `0x10` | 0 | 0 | 0 | 30 | `5965085eef7a0cfff95b40620967665b1f75d1530190886d6f604b6dd58b` | `教师端，对所有学生发送消息测试` |
| 学生→教师 | `教师机抓包/9003_frames.jsonl` idx 162；`学生机抓包` idx 161 | 306.6771 / 317.395 | `0x10` | 0 | 0 | 20 | 20 | `665b1f75ef7a1affde56945e886d6f604b6dd58b` | `学生端：回应消息测试` |

两份抓包时间差约 10s，系采集起点不同；帧内容与相对方向一致。

### 3.3 字段语义

| 字段 | 教师→学生 | 学生→教师 | 依据 |
|---|---|---|---|
| `cmd` | `0x10` | `0x10` | 两帧实测 + 发送链 `Message` 构造码 ✅ |
| `f1` / `f2` | 0 / 0 | 0 / 0 | 两帧实测 ✅ |
| `f3` | 0 | 载荷字节数（20） | 教师端 `MainLogic!Message` 头中 `arg2=0`；学生端 `StudentLogic!Message` 入队 `arg2 = 字符数×2`，抓包一致 ✅ |
| payload | UTF-16LE 文本（无 BOM、无结尾 NUL） | 同左 | 抓包逐字节解码 ✅ |

---

## 4. 教师端发送链

### 4.1 UI 点击 → 发送入口

`Teacher.exe!FUN_0056cc60` 是主窗口点击分派（自 `0x56cc60` 起、下一函数 `0x578a20` 前，约 48KB；Ghidra 未能生成伪码，`35_FUNCTION_CATALOG.md` 记为 0 指令，本次用 objdump 直接反汇编核对）：

1. 函数顺序比较 `click`（`0x56ccdb`）、`clear`（`0x56ccf4`）、`maxbtn`（`0x56cd82`）、`restorebtn`（`0x56cdef`）、`closebtn`（`0x56ce5c`）等控件名。
2. `sendmessage` 分支：`0x575e10: push 0x6b3d6c` → 反查字符串为 `sendmessage`（UTF-16LE，文件偏移 `0x2b2f6c`）。
3. 分支内从主窗口控件读取 `MesCombo` 目标文本与 `chatEdit` 消息文本，构造字符串参数后于 `0x576041: call 0x5813b0`。
4. `FUN_005813b0` 进行目标/选中项整理后调用 `FUN_00567080`（伪码末尾 `FUN_00567080()`；函数内调用链可见 `FUN_0044dbe0` 构造宽字符串、`FUN_005854a0` 追加历史显示）。

### 4.2 动态调用 `MainLogic.dll!Message`

`Teacher.exe!FUN_00567080` 为薄包装：

```c
// 反编译要点（FUN_00567080）
FUN_0040fcc0("Message");             // 构造导出名
FUN_004157d0(L"MainLogic.dll");       // 构造模块名
FUN_004504a0();                        // 取插件管理器单例
FUN_0044b8c0();                        // 插件管理器取导出（内部 LoadLibraryW 加载）
FUN_0044dbe0();                        // 将宽字符串参数包装
(*local_18)();                         // 调用 MainLogic!Message(std::wstring)
```

`MainLogic.dll` 导出表第 30 项 `Message` 位于 VA `0x100198a0`（thunk），实现在 `FUN_10066460`：

```c
// 反编译要点（FUN_10066460）
FUN_1003fb20(local_4c);                // 初始化消息构造器
local_24 = 0x10; local_20 = 0;         // 16 字节消息头 {code=0x10, arg0=0, arg1=0, arg2=0}
local_1c = 0;  local_18 = 0;
FUN_10016740(auStack_78, L"message");   // 目标通道名 = "message"
FUN_100625f0(Logic + 0xf8, channel);   // 在 Logic+0xf8 的通道表取 message 通道对象
FUN_1003f850(local_4c, &local_24);     // 追加 16 字节头
// 取入参宽字符串长度 ×2，再追加 UTF-16LE 字节到构造器
FUN_10099650(local_4c, text_ptr, length_bytes);
FUN_1009e070(*(Logic + 0x30), buf, total_len);  // 经 socket/节点管理器发送
```

`Logic + 0x30` 是 `MainLogic` 会话/节点管理器对象（与 `03_9003_SESSION_MANAGEMENT.md` 中 NodeManager 实例 `+0x30/+0x34/+0x38` 对应）。上机抓包确认最终线缆帧为 `[frameLen=46][cmd=0x10][f1=0][f2=0][f3=0][30B UTF-16LE]`（`30 + 16 = 46`）✅。

### 4.3 发送目标与清空

- `MainInterface.xml` 中 `MesCombo` 仅声明一项 `所有学生`，`userdata="*"`；`FUN_005813b0` 内对目标与选中项的过滤细节未在静态侧完全还原（未验证）。
- `sendmessage` 分支同时有 `clear` 控件分支，`0x56ccf4` 附近比较 `clear` 并调用 `FUN_005575c0(...)`/窗口消息处理；其是否直接对应消息历史清空未单独验证（推断）。
- 历史区 `Wnd name="Send"` 与 `FUN_005854a0`（向控件 `+0x5e0` 追加文本、发送 RichEdit 消息 `0x437`/`0x444`/`0x461`/`0x115`）相关 ✅。

---

## 5. 学生端发送链

### 5.1 UI 点击 → 动态调用

`Student.exe!FUN_004a24c0` 为消息窗点击处理（`StuSendMsgWnd`）：

1. 比较 `click`，随后依次比较 `btn_close`、`minbtn`、`chatsetmenu`、`sendmessage`、`clear`。
2. `sendmessage` 分支调用 `FUN_004a7d50`；该函数从控件 `+0x544`（即 `chatEdit`）取文本，先本地刷新历史区/清空输入框，再调用 `FUN_004a0f50`。
3. `FUN_004a0f50` 动态加载 `StudentLogic.dll` 并 `GetProcAddress("Message")` 后调用：

```c
// 反编译要点（FUN_004a0f50）
FUN_00403dd0("Message");
FUN_004084a0(L"StudentLogic.dll");
FUN_0040c1f0();                 // 取模块句柄
FUN_0040b7e0();                 // GetProcAddress
FUN_0040bd80(...);
(*local_14)();                  // 调用 StudentLogic!Message
```

### 5.2 `StudentLogic.dll!Message`

导出表第 41 项 `Message` 位于 `0x1002ef90`，实现在 `FUN_10081490`：

```c
// 反编译要点（FUN_10081490）
FUN_1005bf60(local_14);
local_24 = 0x10; local_20 = 0; local_1c = 0;
local_18 = text_len_chars * 2;  // 载荷字节数
FUN_10012b30(&local_24);       // 投递内部消息（消息码 0x10）
FUN_1002d330(FUN_10021c80(local_18), local_18);  // 复制文本载荷
FUN_1001b650(FUN_100220d0(), ...);               // 窗口消息投递
```

与抓包对照：学生上行帧 `cmd=0x10`、`f3=20`、payload 20 字节（10 个 UTF-16LE 字符「学生端：回应消息测试」），与 `arg2 = 字符数×2` 一致 ✅。内部消息出队后由哪个函数写 socket 未逐指令定位（未验证）。

---

## 6. 接收链

### 6.1 教师端（`MainLogic.dll!FUN_1005ed80`）

`FUN_1005ed80`（31,671 B，字符串含 `src:%s,id:%d`、`Desktop disconnect`、`Terminal disconnect`）是教师端入站帧分派函数。其 `cmd` 比较链包含 `0x56`、`0x5e`、`0x06`、`0x52`、`0x2b`、`0x07`、`0x0b`、`0x10`、`0x7f`、`0x0d`、`0x2a`、`0x11`、`0x7c`、`0x7d`、`0x6d`、`0x58`、`0x16`、`0x2f`、`0x5a`、`0x60/0x62/0x64/0x66`、`0x6b`、`0x6c` 等；**未见 `0x0A` 分支** ✅。

`cmd == 0x10` 分支（伪码）：

```c
else if (iStack_14264 == 0x10) {
    memset(local_f094, 0, 0x5000);                  // 20,480 字节缓冲
    memcpy(local_f094, payload, payload_len);       // 入站帧载荷
    FUN_10016740(a_Stack_141a4, local_f094);        // 宽字符串
    FUN_10016600(auStack_14524, a_Stack_141a4);     // 包装参数
    FUN_10008a00(&stack_fffebac4, ...);
    FUN_10056630(Logic + 0x2f8, iStack_14264);      // 通知/回调派发（cmd=0x10）
}
```

`FUN_10056630(this, cmd)` 通过 `this` 上的回调/虚表（`FUN_100189e0(this)` 取表后调用 `+4` 槽）把 `cmd=0x10` 事件交给上层；后续 `Teacher.exe` 如何将文本追加到右侧 `Send` 历史区未逐指令闭合（未验证）。

### 6.2 学生端（`StudentLogic.dll!FUN_10076160`）

`FUN_10076160`（110,626 B，62 路 `cmd` 分派，见 `student/01_FULL_REVERSE.md` §13.16）中与文本相关的两个分支：

| 分支 | 缓冲 | 处理 | 说明 |
|---|---:|---|---|
| `cmd == 0x0A` | `0x100`（256 B） | `memset` → `memcpy` 载荷 → `FUN_100136c0()` + `FUN_1006f890()` | 短文本消息（≤256B） ✅ |
| `cmd == 0x10` | `0x5000`（20,480 B） | `memset` → `memcpy` 载荷 → `FUN_100136c0()` + `FUN_1006f890()` | 收发消息文本，支持长文本（≤20KB） ✅ |

两条分支走同一转发函数 `FUN_100136c0` + `FUN_1006f890`（`FUN_1006f890` 内按配置构造显示文本并调用 UI 回调）；即学生端对 `0x0A` 与 `0x10` 的文本处理路径同构，仅缓冲上限不同。

---

## 7. 残余未知

1. `Teacher.exe!FUN_005813b0` 对「发送到」`MesCombo` 其他目标项（非「所有学生」）的选择/过滤逻辑：XML 仅声明 `所有学生`（`userdata="*"`），静态侧未确认运行期是否动态添加学生/分组项及对应发送差异（未验证）。
2. `MainLogic.dll!FUN_10056630` 之后到 `Teacher.exe` 右侧 `Send` 历史区的具体 UI 调用/格式（“发送者：文本”如何拼接、是否含时间）未逐指令闭合（未验证）。
3. `StudentLogic.dll!FUN_10081490` 投递的内部消息出队后由哪个函数拼装 9003 帧并写 socket 未定位；抓包已证实最终线缆字段（`cmd=0x10 f3=len`）。
4. `cmd 0x0A` 的具体触发方与业务场景（可能为短文本弹窗/其他消息路径）未定位；教师端 `FUN_1005ed80` 无 `0x0A` 分支，故至少不是该分派器接收的路径（未验证）。
5. 文本超长（>0x5000 字节缓冲）时的截断或丢弃行为未验证。
6. 教师端「收发消息」页历史区 `Wnd name="Send"` 的窗口类/绘制实现（DuiLib 自定义控件或 RichEdit 宿主）未定位。

---

## 8. 证据索引

| 主题 | 证据位置 |
|---|---|
| 教师端右侧布局与控件 | `../../samples/os-easy/skin/MainInterface.xml` 第 646–685 行（`State` 宽 309，`news` 页签，`Send`/`MesCombo`/`chatEdit`/`sendmessage`/`clear`/`chatsetmenu`） |
| 学生端消息窗布局与发送方式菜单 | `../../samples/os-easy/skin/StuSendMsgWnd.xml`、`StuChatSetMenu.xml` |
| 教师端主窗口控件绑定 | `../../outputs/teacher/decompiled.jsonl` `FUN_0055f9d0`（`FindControl("MesCombo")`→`+0x85c`，`FindControl("chatEdit")`→`+0x594`） |
| 教师端点击分派与 `sendmessage` | `Teacher.exe` `0x56cc60` 起（下一函数 `0x578a20` 前）；`0x575e10` 引用 `sendmessage`；`0x576041 call 0x5813b0`；`FUN_00567080` 动态调用 `MainLogic.dll!Message` |
| 教师端发送构造 | `../../outputs/mainlogic/decompiled.jsonl` `FUN_10066460`（`0x10`、`message` 通道、`FUN_1003f850`/`FUN_10099650`/`FUN_1009e070`） |
| 学生端发送链 | `../../outputs/student/decompiled.jsonl` `FUN_004a24c0`/`FUN_004a7d50`/`FUN_004a0f50`；`../../outputs/studentlogic/decompiled.jsonl` `FUN_10081490` |
| 教师端入站 0x10 | `../../outputs/mainlogic/decompiled.jsonl` `FUN_1005ed80`（0x5000 缓冲 + `FUN_10056630(Logic+0x2f8,0x10)`） |
| 学生端入站 0x0A/0x10 | `../../outputs/studentlogic/decompiled.jsonl` `FUN_10076160`（0x100 与 0x5000 分支均调 `FUN_100136c0`/`FUN_1006f890`） |
| 抓包帧与解码 | `../../outputs/pcap_analysis/教师机抓包/9003_frames.jsonl` idx 72/162；`../../outputs/pcap_analysis/学生机抓包/9003_frames.jsonl` idx 72/161 |

---

## 9. 证据评级小结

| 结论 | 等级 |
|---|---|
| 教师端右侧有「收发消息」页及其控件布局 | ✅ XML 直证 |
| 学生端有独立「收发消息」窗口与 Enter/Ctrl+Enter 菜单 | ✅ XML + 字符串直证 |
| 收发消息双向使用 `cmd 0x10`、UTF-16LE，教师 `f3=0`、学生 `f3=len` | ✅ 双点抓包逐字节 + 静态调用链 |
| 教师端/学生端 UI 按钮到 `MainLogic!Message`/`StudentLogic!Message` 的调用链 | ✅ 静态反汇编 + 伪码 |
| 教师端入站 0x10 经 `FUN_1005ed80` 入 0x5000 缓冲并回调 | ✅ 伪码直证；下游 UI 未闭合 |
| 学生端入站 0x0A/0x10 同构转发、缓冲上限不同 | ✅ 伪码直证 |
| `MesCombo` 非默认目标行为、`clear` 语义、0x0A 触发方 | 未验证/推断 |
