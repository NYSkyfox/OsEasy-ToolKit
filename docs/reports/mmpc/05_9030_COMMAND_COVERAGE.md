# MMPC.exe — UDP 9030 命令面专项补挖：穷尽性 / 发送方 / TeaSide 正反两向

> **目标样本**：`/opt/dockers/ghidra/ghidra/samples/os-easy/MMPC.exe`
> 551,424 字节 · PE32 (i386) · MD5 `4ea4493c99b2ecb52f6ecce57048be97` · SHA-256 `2588ef277a114f035e09d415d95ca8dd2038b8014696e82a2577cf0e7ee5437d`
> **语料**：同目录全部 **792 个 PE**（只作为「谁在发 9030」的发送方语料，未执行、未改动）
> **分析工具**：REA (MCP) + Ghidra 12.1.4 headless；复用既有批量反编译缓存
> （`outputs/{mmpc,student,studentlogic,teacher,mainlogic,lisshelper}/decompiled*.jsonl`）；
> 字节级判据（`push imm32` 立即数、IAT 槽位解析、PE 节映射）用自写只读脚本完成
> **结论分级**：**[观测]** 静态证据直接可见；**[推断]** 多路证据合理外推；**[未验证]** 静态无法定论
> **纪律**：只读样本；每条结论可追到地址/字符串/xref；推不出就写「未确认」

---

## §0 结论速览（三个问题的直接答案）

| 问题 | 结论 | 置信 |
|---|---|---|
| **A. 9030 命令面是不是 19 条** | **是。19 级 `std::string::operator==` 链，逐级枚举完毕；19 个字面量各有且仅有 1 个 xref，全部落在 `FUN_00438b70` 内且地址单调（`0x438c5d`→`0x439826`）。无第二字符串分派、无整数/位掩码分派、无未公开第 20 条。** | [观测] |
| **B. 每条命令谁在发** | **19 条全部定位到发送方二进制 + 发送函数地址。旧报告标注「发送方未定位」的 8 条（`vdi`/`quit`/`uninstall`/`regedit-broadcast`/`desktop-type`/`terminal-mac`/`idv-terminal-mac`/`kill-student`）全部闭合。** | [观测] |
| **C. 有没有「教师端→学生端」的远程命令** | **静态不存在，即 (b)。MMPC 内唯一写 `TeaSide.ini [TeaSide] Flag` 的代码是 `FUN_0043b930`（`start-teacher` 处理体），且只写 `L"1"`；19 条处理函数无一条写 `Flag=0`，也没有第 20 条命令做这件事。`Flag=0` 只能由本机工具或 `Student.exe` 的狗失败分支写。** | [观测] |

**2026-12-18 专项（§10）**：`multi-config` 的发送链、参数与实际令牌已闭合 —— `FUN_0043afa0` 实际以**活动会话 winlogon 的 SYSTEM 主令牌**启动（explorer 令牌仅环境块，`WTSQueryUserToken` 未用，勘误 E14）；`Student` 侧为 `StuSetWnd`「设置」→`StuSafePassWord`/`MainWnd.h_SafeExit` 确认→按 `RegisterType` 选 `MultiMediaConfig[ForTradition].exe` + `" 1"`（勘误 E15）；`" 1"` 置 `local_f58=0`，跳过附加环境/Npcap 安装动作。

**2026-11-28 收尾（§8）**：**本报告已无影响结论的未决项** —— A 证明 `killallproc` 不属菜单面（判定量 `param_1==0x29`）、菜单全表闭合；B 证明 `Limit` 与角色切换**有关**（`Limit!=0` 且「学生→教师」→ 发 9030 `npd-auto`）且 `FUN_0041f6c0` **不存在**；C 证明 `MultiClient` 的 WS 代码只是 HTTP 头名注册表；D 完成 §6 清零。新增勘误 **E11/E12/E13**。

**2026-11-28 补挖（§7）**：§6 的三项残余未知**全部闭合** —— ① `MultiMediaConfig.exe` 的「第三处 TeaSide 写入」实为**读**（`GetPrivateProfileIntW`，真写入只有 2 处）；② 六条命令的发送方已追到**控件名/回调来源**（`multi-config`=「安全退出」`MainWnd.h_SafeExit`、`start-teacher`=狗成功回调 `FUN_004b1680`、`killallproc`=`FUN_0049d230` 内回调登记）；③ `MultiClient!0x42d9e0` 是**裸 UDP 9030**（`sendto/recvfrom`），旧「WebSocket 客户端」读法作废。→ 新勘误 **E9/E10**。

一句话版本：

> **19 条 = MMPC 通过 9030 能执行的全部动作**。9030 是一个**只升不降**的角色开关面 —— 它能被远程推到教师端，但不能被远程推回学生端。

---

## §1 分派器逐级枚举（`FUN_00438b70`）

### 1.1 分级数量与判据

| 判据 | 结果 | 来源 |
|---|---|---|
| 比较调用总数 | **19**，全部是 `FUN_0041dc60(std::string*, const char*)`（`std::string::operator==`） | 反编译：`FUN_0041dc60(local_2c,"<字面量>")` 出现 19 次，无其它比较辅助函数 |
| 每个字面量的 xref 数 | **各 1 个**，全部落在 `0x438b70`–`0x439dee` | REA `xrefs` 逐条查（见下表 `cmp@` 列） |
| 链式结构 | 嵌套 else-if；«不等于» 落入下一级（`JZ` 跳到下一比较），«等于» 是该级处理体 | 汇编：每级 `PUSH <字面量VA>` → `CALL 0x0041dc60` → `MOVZX/TEST` → `JZ <下一级>` |
| 入口校验 | `FUN_0044ac60`(Json::Reader::parse) 成功且存在 `"type"` 且 `"type"` 是 string | `FUN_00448880(v,"type")` + `FUN_004488c0` |
| 日志 | `FUN_00415720("receive type:%s")` @ `0x46b6bc` | 反编译 |

### 1.2 19 级全表（type 字面量地址 + 原文 + 比较点 + 等值处理体）

| # | `type` 原文 | 字面量 VA | 比较点 `cmp@` | 等值处理体入口 | 处理函数 | 语义（已核） |
|---|---|---|---|---|---|---|
| 1 | `npd-auto` | `0x46b6cc` | `0x438c5d` | `0x438c79` | 内联 | 启动 `x86/x64\DeviceControl_x*.exe` → 取 PID → `AntiHelper!AddProcessPid`；日志 `start npd`(0x46b6d6) / `start protect devicecontrol pid:%d`(宽串) |
| 2 | `quit-daemon` | `0x46b714` | `0x438cfc` | `0x438d14` | `FUN_0043ab00(ctx,0)` | 守护开关 **0**（见 §5 勘误 E2） |
| 3 | `daemon` | `0x46b768` | `0x438d26` | `0x438d3e` | `FUN_0043ab00(ctx,1)` | 守护开关 **1**，并写 `ctx+0x120 = 0`（见 §5 勘误 E2/E3） |
| 4 | `multi-config` | `0x46b770` | `0x438d60` | `0x438d7c` | `FUN_0043afa0` | 取 `exePath`(0x46b780) → 以**活动会话 winlogon 的 SYSTEM 令牌**启动任意命令行（§10 / 勘误 E14）；日志 `multiConfigPath:%s`(0x46b788) |
| 5 | `vdi` | `0x46b79c` | `0x438e1a` | `0x438e36` | 内联 + `FUN_0043f080` | **需 `assist` + `desktop` 两字段**；内部以 `"kvm"`(0x46b7c0) 取 handler 对象 → 走 multimedia 命名管道；日志 `result:%s,client_ip:%s`(0x46b7c4) |
| 6 | `quit` | `0x46b7dc` | `0x438fb3` | `0x438fcb` | `FUN_00444170(ctx)` | 让 asio io_context 退出 → 服务主体返回 |
| 7 | `uninstall` | `0x46b7e4` | `0x438fdd` | `0x438ff5` | 置 `ctx+0x120=1` + `FUN_00406230` | 读 `add.map` 逐条删 `MMC_*` 防火墙规则；日志 `FireWall Uninstall` |
| 8 | `start-teacher` | `0x46b7f0` | `0x43900f` | `0x439027` | `FUN_0043b930` | **写 `TeaSide.ini [TeaSide] Flag="1"`** 后以 SYSTEM（同一 `FUN_0043afa0`，§10/E14）启动 `Teacher.exe`；日志 `start path:%s` |
| 9 | `killallproc` | `0x46b800` | `0x439037` | `0x439053` | `FUN_0043a010` | 取 `cmd1`(0x46b809)/`cmd3`(0x46b80e) 写 `kill1.bat`/`kill3.bat` 并执行 |
| 10 | `set-teaAndStu-ip` | `0x46b81c` | `0x439101` | `0x43911d` | 内联 | 取 `teaIp`(0x46b830)/`stuIp`(0x46b837) 存会话；若在 winlogon 桌面 → 发 UDP `stop-deamon-multiclient` + `FUN_00439fb0` 杀 4 个多媒体进程；日志 `teaIp:%s,stuIp:%s` |
| 11 | `start-multiclient` | `0x46b878` | `0x4392ad` | `0x4392c9` | `FUN_0043b510` | 拼 `MultiClient.exe <teaIp> <stuIp>`（格式串 ` %s %s`@0x46b8ac）在 **winlogon 桌面**启动；日志 `start multiclient:%s` / `in winlogon desktop` |
| 12 | `regedit-broadcast` | `0x46b8e8` | `0x439469` | `0x439481` | `FUN_0043c460` | 写 `HKLM\SOFTWARE\OCloud\Broadcasting`(DWORD)；日志 `broadcast state:%d` |
| 13 | `desktop-type` | `0x46b930` | `0x4394c9` | `0x4394e5` | 内联（响应） | 按 `ctx+0x15a` 回填 `non-vdi`(0x46b940) / `vdi`(0x46b948) |
| 14 | `terminal-mac` | `0x46b94c` | `0x4395a5` | `0x4395c1` | 内联（响应） | 回填本机 MAC |
| 15 | `idv-terminal-mac` | `0x46b95c` | `0x439660` | `0x43967c` | 内联（响应，`FUN_00438800`） | 回填 IDV MAC（与 #14 走不同取值函数） |
| 16 | `set-time` | `0x46b970` | `0x439709` | `0x439721` | `FUN_0043ba00` + `SetLocalTime` | 改系统时间（依赖 IAT `0x4680d8`） |
| 17 | `kill-deviceControl` | `0x46b984` | `0x43979b` | `0x4397b3` | `FUN_00437f80` + `FUN_004413b0` | 从保护表移除 + 杀 `DeviceControl_x64/x86.exe` |
| 18 | `kill-student` | `0x46b9f0` | `0x4397e7` | `0x4397ff` | `FUN_00437f80` + `FUN_004413b0` | 从保护表移除 + 杀 `Student.exe` |
| 19 | `start-lissNet` | `0x46ba18` | `0x439826` | `0x439842` | `FUN_0043b3a0` | 取 `ip`/`mac`/`filepath` → 启动 `x86|x64\LISSNetInfoSniffer.exe`；日志 `start-lissNet:%s` |

> 链尾兜底：`start-lissNet` 的 `JZ 0x439a57` 就是函数收尾（`FUN_004368d0`/`FUN_00446db0`），即 **无第 20 个比较**。

### 1.3 旧报告「6 个内联常量」的定位结果（勘误 E1）

旧报告 §4.2 注 + §13.2 未知 #1 声称这 6 条的 `type` 字符串「未出现在 `.rdata` 字符串表、为内联常量、精确 VA 待补」。实际核查：

| 命令 | 真实字面量 VA | 在 Ghidra 字符串表里？ | 结论 |
|---|---|---|---|
| `multi-config` | `0x46b770` | 在 | 旧结论**错**（当时漏查） |
| `uninstall` | `0x46b7e4` | 在 | 旧结论**错** |
| `start-teacher` | `0x46b7f0` | 在 | 旧结论**错** |
| `killallproc` | `0x46b800` | 在 | 旧结论**错** |
| `vdi` | **`0x46b79c`** | 不在（3 字符，低于 Ghidra 默认最小长度） | 字符串**确实存在**于 `.rdata`，只是未被 Ghidra 收进字符串表；xref 来自 `0x438e1b` |
| `quit` | **`0x46b7dc`** | 不在（4 字符） | 同上；xref 来自 `0x438fb4` |

定位方法与原始字节（`.rdata` 中 19 条 `type` 字面量是**连续排布**的一段）：

```
0x46b6bc  receive type:%s\0
0x46b6cc  npd-auto\0
0x46b6d6  start npd\0
0x46b6e4  DEVICECONTROL_X64.EXE\0
0x46b6f8  DEVICECONTROL_X86.EXE\0
0x46b714  quit-daemon\0
0x46b720  L"start protect devicecontrol pid:%d"
0x46b768  daemon\0
0x46b770  multi-config\0
0x46b780  exePath\0   0x46b788  multiConfigPath:%s\0
0x46b79c  vdi\0              <-- 旧报告缺失项 #1
0x46b7a2  assist\0   0x46b7aa desktop\0   0x46b7b2 assist\0   0x46b7ba desktop\0
0x46b7c0  kvm\0               <-- vdi 分支的内部 handler 键
0x46b7c4  result:%s,client_ip:%s\0
0x46b7dc  quit\0             <-- 旧报告缺失项 #2
0x46b7e4  uninstall\0   0x46b7f0 start-teacher\0   0x46b800 killallproc\0
0x46b809  cmd1\0   0x46b80e cmd3\0   0x46b81c set-teaAndStu-ip\0
0x46b830  teaIp\0  0x46b837 stuIp\0   0x46b840 L"teaIp:%s,stuIp:%s"
```

> **[观测]** 用 `push <VA>` 的 4 字节立即数在 `.text` 里反查，`0x46b79c` 的唯一引用点是 `0x438e1b`、`0x46b7dc` 的唯一引用点是 `0x438fb4` —— 与 §1.2 表完全对应，证明二者确实是分派器的命令字面量，而非巧合子串。

---

## §2 是否存在第二条分派路径

### 2.1 字符串分派之外：无整数 / 前缀 / 位掩码分派

| 检查项 | 结果 | 判据 |
|---|---|---|
| 其它字符串比较辅助 | **无** | `FUN_00438b70` 内只有 `FUN_0041dc60`；`FUN_00448880`/`FUN_004488c0` 仅用于取 `type` 键与判类型 |
| `switch`/跳表 | **无** | 反编译无 switch 结构；分派全靠 else-if 链 |
| 读其它 JSON 字段做二次分派 | **无** | 除 `vdi` 的 `assist`+`desktop` 是「必填字段」，其余字段（`exePath`/`time`/`broadcast`/`teaIp`/`stuIp`/`cmd1`/`cmd3`/`ip`/`mac`/`filepath`）只作参数 |
| 数值 `cmd`/`action` 字段 | **无** | 全函数无 `FUN_00447ae0`(asInt) 之外的整数取值，且只用于 `broadcast` |

### 2.2 `vdi` 的二次分派键（唯一的多键命令）

`vdi` 分支除了 `assist` + `desktop` 两个必填字段外，内部还有第三条键 **`"kvm"`**（`0x46b7c0`）：

```c
// 0x438e36 起
if (!has("assist") || !has("desktop")) { /* 整条命令静默跳过 */ }
obj = FUN_0043f080();          // 0x43f080: 把 "kvm" 与入参比较，相等才 new + FUN_00435140
if (obj) {
    FUN_0043aec0(obj, ctx);    // 0x43aec0: *(obj+4) = ctx
    (*obj->vtable[1])();       // 0x43ab20: 构造 multimedia 管道请求
    log("result:%s,client_ip:%s");
}
```

`FUN_0043ab20`（`0x43ab20`）负责真正的线上动作：

```
{"method":"multimedia","args":{"teacher_ip":"<..>","student_ip":"<..>"},"msg_id":"","extras":{}}
  → \\.\Global\com.morningcloud.tcloud.multimedia  （管道，请求体 = [u32 长度][JSON]）
```

> 结论：`vdi` 不是「VDI 模式判定」（旧报告措辞），而是「**通过第三方 multimedia broker 建立 KVM/多媒体通道**」。它仍是 19 条之一，不构成新命令。

### 2.3 其它入口是否各自有独立命令集

| 入口 | 方向 | 自己的命令/动作集 | 与 19 条重叠 | 证据 |
|---|---|---|---|---|
| **命名管道** `\\.\Global\com.morningcloud.tcloud.multimedia` | MMPC 是**客户端** | MMPC 只发 `method:"multimedia"`（`0x43ab20`）；管道服务端是第三方组件（样本内无对应可执行文件），其自身命令集**不在本样本内** | 无重叠；由 `vdi` 命令触发 | `FUN_0043ab20` 唯一字符串；`FUN_00439b60` 只做 `CreateFileW` 探测 |
| **UDP `oseasy.mmc.udp`** | MMPC 只**发** | 仅 `{"vender_id":"oseasy.mmc.udp","id":"stop-deamon-multiclient","stop":<int>}`（`0x43a660`） | **MMPC 从不校验 `vender_id`**：全二进制只有 `FUN_0043a660` 出现该串，无接收/比较点 → **该 UDP 协议不是 MMPC 的入站命令面** | 全量伪代码 grep `vender_id`/`oseasy.mmc.udp` 仅命中 1 个函数 |
| **UDP 8045 (LISS)** | 由 `LissHelper.exe` 监听 | 6 条：`can-broadcast`/`check-liss-sdk`/`send-broadcast-type`/`start-lissNet`/`stop-device-control`/`support-use-device-control` | 9030/8045 仅 `start-lissNet` **同名**，payload 同为 `{ip,mac,filepath}`；两者是**两个进程各自实现** | MMPC 内 `0x2346` 仅 2 处（`0x43526d` bind、`0x42639f` 自连），**无 8045 端口** |
| **管道/`0x65` 内部消息** | 内部 | `FUN_00429ba0(str,0x65,0)` = 把管道回包写进消息串（`FUN_0041fba0`），**不是命令分派** | 无关 | 反编译 540 B，无比较/跳转 |

### 2.4 A 的最终判定

> **[观测] 19 条 = MMPC 通过 9030 能执行的全部动作。**
> 「MMPC 能做的动作」确实多于 19 条（另有 UDP 外发、管道外发、LISS SDK 7 导出、9 个内部函数），但那些**都不是 9030 的入站命令**，也不存在第 20 条隐藏命令。
> 反向亦成立：`0x438b70` 之外**没有**任何函数读取 `type` 字段（全二进制只有 `FUN_00439ab0` 调用 `FUN_00438b70`）。

---

## §3 全部命令的「发送方 + 触发条件」矩阵

### 3.1 判据（三级，避免通用词误报）

1. **字面量必须是独立 NUL 结尾串**，且不在 `.text` 内，且前一字节非标识符字符（排除 `quit` 命中 `quit-daemon`、`terminal-mac` 命中 `idv-terminal-mac` 这类子串）；
2. **该串的 VA 必须作为 `PUSH imm32` 的立即数出现在 `.text` 里**（证明真的被当参数传）；
3. **在引用点 ±1,600 字节内存在 `PUSH 0x2346`**（端口 9030），且（多数）存在 `PUSH <"type">`。

对 792 个 PE 全量执行上述三级判据（`vdi`/`terminal-mac` 另加 UTF-16 形态）。

### 3.2 矩阵

| # | `type` | 发送方二进制 | 发送点（push 站点） | 所属函数 | 触发条件 | 判据 |
|---|---|---|---|---|---|---|
| 1 | `npd-auto` | `Student.exe` | `0x4bb5ac` | `FUN_004bb570`(1.4 KB) | ← `FUN_004bcc60`（含 UI 资源串 `TeacherWarning`/`TurnOffTeacher`，24.9 KB） | [观测] 串+push+端口(76 B) |
| 1 | `npd-auto` | `StudentLogic.dll` | `0x10082b0c` | `FUN_10082ad0`(1.5 KB) | ← `FUN_10080230`（含 `NetworkBroken`、`bLockKeyborad:%d`）→ **网络断开/重连后重新拉起 DeviceControl 保护** [推断] | [观测] 串+push+端口(76 B) |
| 1 | `npd-auto` | `MultiMediaConfig.exe` | `0x4261ec` | ~`0x4261b0` | 保存配置流程（同函数组另发 `daemon`/`kill-student`） | [观测] 串+push+端口(76 B) |
| 2 | `quit-daemon` | `Student.exe` | `0x4a3a6d` | `FUN_004a3990`(2.5 KB) | ← `FUN_0049d230`（学生端主窗口初始化，35.6 KB，含 `AddStudentEncryptConnect`/`TeaSide`/`Flag`）、`FUN_00493280`、`FUN_004bcc60` | [观测] 串+push+端口(76 B) |
| 2 | `quit-daemon` | `UnInstall.exe` | `0x413d6d` | ~`0x413c90` | 卸载器流程 | [观测] 串+push+端口(76 B) |
| 2 | `quit-daemon` | `MultiMediaConfig.exe` | `0x42642d` | ~`0x426350` | 保存配置流程 | [观测] 串+push+端口(76 B) |
| 3 | `daemon` | `Student.exe` | `0x4a39d8` | `FUN_004a3990` | 同 #2（同一函数发两条） | [观测] |
| 3 | `daemon` | `UnInstall.exe` | `0x413cd8` | ~`0x413c90` | 卸载器流程 | [观测] |
| 3 | `daemon` | `MultiMediaConfig.exe` | `0x426398` | ~`0x426350` | 保存配置流程 | [观测] |
| 4 | `multi-config` | `Student.exe` | `0x4a3b40` | `FUN_004a3b00`(2.0 KB) | ← `FUN_004a2980`（`StuSetWnd.xml` 的 `btn_config`=设 置 → `StuSafePassWord.xml` / `MainWnd.h_SafeExit` 确认 → `RegisterType` 选 exe + `" 1"`） | [观测] 串+push+端口(128 B)，详见 §10 |
| 5 | `vdi` | `StudentLogic.dll` | `0x10083bf0` | ~`0x10083b..` | 与 `set-teaAndStu-ip`/`set-time` 同一簇（`0x10083xxx`） | [观测] 串+push+端口(180 B) |
| 5 | `vdi` | `MMPC.exe`（自用） | `0x438e1b` | `FUN_00438b70` | 分派器自身比较 | [观测] |
| 5 | `vdi` | `Teacher.exe` | `0x47c713` | — | **不是 9030 发送**（±1.6 KB 内 0 处 `push 0x2346`） | [观测] 负判据 |
| 6 | `quit` | **`MMPC.exe` 自己** | `0x426353` | `FUN_00426300`（Service Handler） | **`SERVICE_CONTROL_STOP(1)` / `SHUTDOWN(5)` 时**：`FUN_00446930` 造 JSON → `FUN_004468f0(v,"quit")` → `FUN_00446e70(v["type"],"quit")` → `FUN_00426c40` 发往 `127.0.0.1:9030` → 日志 `Notify Service Stop` | [观测] 串+push+端口(76 B)+唯一 `push "type"` 点 |
| 7 | `uninstall` | `UnInstall.exe` | `0x413e3c` | ~`0x413e00` | 卸载器流程 | [观测] 串+push+端口(131 B) |
| 8 | `start-teacher` | `Student.exe` | `0x4a3c5c` | `FUN_004a3c20`(1.5 KB) | ← `FUN_004a5950`(157 B 包装)、`FUN_004bcc60` | [观测] 串+push+端口(156 B) |
| 9 | `killallproc` | `Student.exe` | `0x4a37b0` | `FUN_004a3770`(2.6 KB) | ← `FUN_00493a80`(51.2 KB，构造 `cmd1`/`cmd3`，含 `qiangdashibai`) | [观测] 串+push+端口(180 B) |
| 10 | `set-teaAndStu-ip` | `StudentLogic.dll` | `0x100831f0` | `FUN_100831b0`(2.5 KB) | ← `FUN_10076160`（110.6 KB，含 `收取试卷`/`udpSingle`）= 上课/收卷会话流程 | [观测] 串+push+端口(180 B) |
| 11 | `start-multiclient` | `StudentLogic.dll` | `0x1008360c` | `FUN_100835d0`(1.5 KB) | ← `FUN_1007fb60`(4 KB，含 `debug`) | [观测] 串+push+端口(76 B) |
| 12 | `regedit-broadcast` | **`MultiClient.exe`** | `0x418f0c` | ~`0x418ed0` | 广播开关状态变化时同步给服务 | [观测] 串+push+端口(128 B)+`type`(×2) |
| 13 | `desktop-type` | `StudentLogic.dll` | `0x1007bea6` | `FUN_1007be60`(2.2 KB) | ← `FUN_100740f0`、`FUN_10083d20`(52.9 KB) | [观测] 串+push+端口(76 B) |
| 14 | `terminal-mac` | `StudentLogic.dll` | `0x1007d576` | `FUN_1007d530`(2.2 KB) | ← `FUN_10080820`（含 `login ip %s,%s`、`GetTerminalMac:%s`、`card Mac:%s`）= 登录/取终端标识 | [观测] 串+push+端口(76 B) |
| 15 | `idv-terminal-mac` | **`MultiClient.exe`** | `0x42da26` | ~`0x42d9e0` | 即旧报告 §3.4.1 提到的 `WS::connect`(0x42d9e0)；IDV 终端标识上报 | [观测] 串+push+端口(76 B)+`type` |
| 16 | `set-time` | `StudentLogic.dll` | `0x10083350` | `FUN_10083310`(2.0 KB) | ← `FUN_10076160`（同上，会话建立时校时） | [观测] 串+push+端口(128 B) |
| 17 | `kill-deviceControl` | **`UnInstall.exe`** | `0x413b2c` | ~`0x413af0` | 卸载器流程（先解除保护再杀） | [观测] 串+push+端口(76 B) |
| 18 | `kill-student` | **`UnInstall.exe`** | `0x413bfc` | ~`0x413bc0` | 卸载器流程 | [观测] 串+push+端口(76 B) |
| 18 | `kill-student` | `MultiMediaConfig.exe` | `0x4262bc` | ~`0x426280` | 保存配置后让学生端重载 | [观测] 串+push+端口(76 B) |
| 18 | `kill-student` | `MultiMediaConfigForTradition.exe` | `0x41e2fc` | `FUN_0041e2c0` | 保存配置后（既有报告 09 §11.3 已记述） | [观测] 串+push+端口(76 B) |
| 19 | `start-lissNet` | `StudentLogic.dll` | `0x10083470` | `FUN_10083430`(3.1 KB) | ← `FUN_1007c1c0`(1.4 KB) | [观测] 串+push+端口(160 B) |
| 19 | `start-lissNet` | `LissHelper.exe` | `0x40c575` | `FUN_0040c000` | **8045 侧同名命令**，非 9030（无 `0x2346`） | [观测] 负判据 |
| 19 | `start-lissNet` | `x86/DeviceControl_x86.exe` | `0x41e8e0` | — | 本地直接拉起 sniffer，非 9030（无 `0x2346`、无 `type`） | [观测] 负判据 |

### 3.3 覆盖情况（回答「已扫过哪些二进制、用的什么判据」）

| 项 | 值 |
|---|---|
| 扫描范围 | `samples/os-easy/` 下 **792 个 PE**（`MZ` 魔数判定，含 DLL/EXE/子目录） |
| 判据 | §3.1 三级；另对 `vdi`/`terminal-mac` 增加 UTF-16LE 形态 |
| 命中二进制 | **11 个**：`MMPC.exe`、`Student.exe`、`StudentLogic.dll`、`MultiClient.exe`、`UnInstall.exe`、`MultiMediaConfig.exe`、`MultiMediaConfigForTradition.exe`、`LissHelper.exe`、`x86/DeviceControl_x86.exe`、`Teacher.exe`（负判据）、`MultiRender.exe`/`Qt5Network.dll`/`nw.exe` 等（`quit` 通名误报，已用判据 2/3 排除） |
| **无命中**（明确不是 9030 客户端） | `MainLogic.dll`、`Teacher.exe`（仅一处 `vdi` 且无端口）、`ScreenRender.exe`、`ScreenSender.exe`、`MultiRender.exe`、`OePainter.exe`、`Barrage.exe`、`SharedDesktop.exe`、`AntiHelper.dll`、`EncryptImpLib.dll`、`AssistHelper.exe`、`ModifyLimitConfig.exe`（样本内不存在该文件） |

> **注意**：`MainLogic.dll` / `Teacher.exe` 的反编译缓存里**一个命令字面量都没有**（`teacher/decompiled.jsonl`、`mainlogic/decompiled.jsonl` 全量 grep 结果为空），因此「教师端通过 9030 指挥学生端」这一路径**不成立**。

### 3.4 MMPC 自己作为 9030 客户端（§3.2 的 `FUN_00426c40`）

| 项 | 值 |
|---|---|
| 发送函数 | `FUN_00426300`（Service Handler，1,461 B）→ `FUN_00426c40`（客户端，2,779 B） |
| 唯一 `type` | **`quit`** —— 全二进制 `push <"type">`(0x469520) 只有 **1 处** `0x426368` |
| JSON | `{"type":"quit"}`（`FUN_00446930` 建对象 → `FUN_004468f0(v,"quit")` → `FUN_00446e70(v["type"], …)`） |
| 目标 | `127.0.0.1:9030`（`IpProto==6` 时改 `::1`）；端口常量 `0x2346` 在 `0x42639f` |
| 触发 | `SERVICE_CONTROL_STOP(1)` 或 `SERVICE_CONTROL_SHUTDOWN(5)`；发完日志 `Notify Service Stop` 并把 `DAT_00481c54` 置 1、`SetServiceStatus` |
| 语义 | **自连让分派器走 `quit` 分支退出 io_context** —— 即停服务是「自己给自己发一条命令」 |

> 因此 19 条里有 1 条（`quit`）的正常发送方就是 MMPC 本身；这也解释了为什么样本里找不到外部 `quit` 发送者。

---

## §4 TeaSide 写入者与正反两向结论

### 4.1 `TeaSide.ini` 全部引用点（读/写分流）

字符串是 **UTF-16 宽串**（`WritePrivateProfileStringW` / `GetPrivateProfileIntW`），因此按 ASCII 扫描会全部漏掉 —— 这是本轮的一个方法学要点。

| 二进制 | TeaSide 串 VA | push 站点 | 紧随的 IAT 槽 | API | 性质 | 值 |
|---|---|---|---|---|---|---|
| `MMPC.exe` | `0x46b0cc` | `0x43539d` | `0x4680e8` | `GetPrivateProfileIntW` | **读** | — |
| `MMPC.exe` | `0x46b10c` | `0x4353ea` | `0x4680e8` | `GetPrivateProfileIntW` | **读**（WaitSeconds 同簇） | — |
| `MMPC.exe` | `0x46b620` | `0x43b983` | `0x4680ec` | `WritePrivateProfileStringW` | **写** | **`L"1"`**(`0x46b610`) |
| `Student.exe` | `0x5870fc` | `0x4b18ae` | `0x57413c` | `WritePrivateProfileStringW` | **写** | **`L"1"`**(`0x5870ec`) |
| `Student.exe` | `0x58719c` | `0x49d444` | `0x57413c` | `WritePrivateProfileStringW` | **写** | **`L"0"`**(`0x58718c`) |
| `Student.exe` | `0x5871d4` | `0x49d49f` | `0x57413c` | `WritePrivateProfileStringW` | **写** | **`L"0"`**(`0x5871c4`) |
| `MultiMediaConfig.exe` | `0x4a9848` | `0x43bc73` | `0x4a7170` | `GetPrivateProfileIntW` | **读** | — |
| `MultiMediaConfig.exe` | `0x4a9a3c` | `0x43c650` | `0x4a716c` | `WritePrivateProfileStringW` | **写** | **`L"1"`**(`0x4a9a2c`) |
| `MultiMediaConfig.exe` | `0x4a9a74` | `0x43c68e` | `0x4a716c` | `WritePrivateProfileStringW` | **写** | **`L"0"`**(`0x4a9a64`) |
| `MultiMediaConfig.exe` | `0x4ab4ec` | `0x41e5ca` | `0x4a716c` | `GetPrivateProfileIntW` | **读** ❗（勘误 E9） | 默认值 0，非写入 → 见 §7.1 |
| `MultiMediaConfigForTradition.exe` | `0x4a4e60` | `0x4325c6` | `0x4a4160` | `WritePrivateProfileStringW` | **写** | **`L"0"`**(`0x4a4e50`) |
| `UnInstall.exe` | `0x488980` | `0x413655` | `0x4851a8` | `GetPrivateProfileStringW` | **读**（第三参默认值 `L"0"`） | — |
| `VideoTechConsole.exe` | `0x43fc6c` | `0x421723` | `0x43f07c` | `GetPrivateProfileIntW` | **读** | — |

### 4.2 写入者汇总（含触发条件）

| # | 二进制 | 函数 | 写点 | 值 | 触发条件 | 置信 |
|---|---|---|---|---|---|---|
| W1 | `MMPC.exe` | `FUN_0043b930` | `0x43b983` | **1** | **接收到 9030 `start-teacher`**；写完立即经 `FUN_0043afa0` 以 SYSTEM 启动 `Teacher.exe`（§10/E14）；日志 `start path:%s` | [观测] |
| W2 | `Student.exe` | 含 `AddStudentEncryptConnect` 成功回调（`FUN_004b1680`） | `0x4b18ae` | **1** | 加密狗校验/连接成功 | [观测] 值；[推断] 触发（承既有报告 01_ENCRYPTIMPLIB §7.2） |
| W3 | `Student.exe` | `FUN_0049d230`（主窗口初始化） | `0x49d444` | **0** | `AddStudentEncryptConnect` 取不到（插件加载失败） | [观测] 值；[推断] 触发 |
| W4 | `Student.exe` | `FUN_0049d230` | `0x49d49f` | **0** | 同上，狗句柄返回 0 的二次检查分支 | [观测] 值；[推断] 触发 |
| W5 | `MultiMediaConfig.exe` | 保存流程 | `0x43c650` | **1** | 保存配置（该分支 → 教师端语义） | [观测] 值；[推断] 触发 |
| W6 | `MultiMediaConfig.exe` | 保存流程 | `0x43c68e` | **0** | 保存配置（该分支 → 学生端语义） | [观测] 值；[推断] 触发 |
| ~~W7~~ | ~~`MultiMediaConfig.exe`~~ | — | `0x41e5ca` | — | ~~保存配置的行为管控分支~~ | ✅ **作废（勘误 E9）**：该处是 `GetPrivateProfileIntW` **读取**，不是写入；`MultiMediaConfig` 实际写入只有 W5("1")/W6("0") |
| W8 | `MultiMediaConfigForTradition.exe` | `wWinMain` 保存尾段 | `0x4325c6` | **0** | 点「保存」 | [观测]（与 09 报告一致） |

> **重要澄清（勘误 E4）**：`Student.exe` 写 `Flag` 的语义**不是**「角色」，而是「加密连接是否可用」；`MMPC` 把同一个值解读为「本机是教师端」。二者能并存的原因：这套系统里**狗 = 教师机授权**。因此 `Flag` 的双重语义是设计上的耦合，不是两个不同的键。

### 4.3 核心问题：有没有「教师端 → 学生端」的远程命令

**逐个检查 19 条处理体的写入面**（对每个等值分支做了 CALL 目标全枚举，见 §1.2 与汇编切片）：

| 命令 | 处理体是否触及 `TeaSide`/`Flag` | 是否写 `Flag=0` | 是否拉起 `Student.exe` |
|---|---|---|---|
| `uninstall` | 否（只有 `FUN_00406230` 删防火墙规则） | 否 | 否 |
| `quit` | 否（`FUN_00444170` 只让 io_context 停） | 否 | 否 |
| `daemon` / `quit-daemon` | 否（只写 `ctx+0x120` 与守护参数） | 否 | 否 |
| `npd-auto` | 否（DeviceControl 启动 + 加保护） | 否 | 否 |
| `vdi` | 否（multimedia 管道） | 否 | 否 |
| `set-teaAndStu-ip` | 否（存 IP + 发 UDP + 杀 4 进程） | 否 | 否 |
| `start-teacher` | **是（唯一）** | **否，写 1** | 否（拉 `Teacher.exe`） |
| 其余 12 条 | 否 | 否 | 否 |

补充负判据：

1. MMPC 全二进制只有 **2 个函数**触及 `PrivateProfile*`（`FUN_00435230` 读、`FUN_0043b930` 写 1），**不存在**第三个写点；
2. 不存在写 `Flag=0` 的代码路径 —— 连 `InstallServer.exe` 那种「初始化」都不写 `Flag`；
3. 唯一会拉起 `Student.exe` 的是 `FUN_00437df0`（登录钩子），它由 `FUN_00435230` 通过 `FUN_00430470` 注册为异步处理器，**不是任何 9030 命令的分支**（19 条处理体的 CALL 集合里没有 `0x437df0`）；
4. `start-lissNet` 确实调用 `FUN_0043b3a0`（同一套「explorer 令牌启动」），但传入的是 `LISSNetInfoSniffer.exe`，不是 `Student.exe`。

**结论（三选一）：(b)**

> **静态不存在「教师端 → 学生端」的远程命令。要把一台机器改回学生端，只能在本机执行 `MultiMediaConfig*.exe`（W5/W6/W8）或依赖 `Student.exe` 的狗失败分支（W3/W4）写 `Flag=0`，随后还必须让 MMPC 重启（见 §4.4）。**

> 另有一条**非远程、非 Flag** 的「教师端退场」路径存在：`Student.exe!FUN_004bcc60`（含 UI 资源串 `TurnOffTeacher`）会发 `quit-daemon`/`start-teacher`/`npd-auto`，但**不发任何写 Flag 的命令**；真正的「关掉教师端」是客户端本地杀 `Teacher.exe`，与 9030 无关。

### 4.4 只写 `Flag=0` 而不重启，角色什么时候真正切换

**答案是：不会切换，直到 MMPC 服务重启。**

| 证据 | 内容 |
|---|---|
| 读取点唯一 | `FUN_00435230`（服务主体，7,187 B）里的两次 `GetPrivateProfileIntW`（`Flag` @`0x43539d`、`WaitSeconds` @`0x4353ea`） |
| 调用者唯一 | 反编译缓存全量检索：`FUN_00435230` 只被 **`FUN_004268d0`（ServiceMain）** 调用 1 次 |
| 无周期重读 | 全二进制无 `SetTimer`/`deadline_timer` 与 `GetPrivateProfile*` 的组合；`WaitSeconds` 亦无使用点 |
| 分支后果 | `flag==1` → 日志 `Teacher Side.`，`ctx+0x118/0x11c = 0`（不做自我保护）；否则 → 日志 `Student Side.`，`ctx+0x118 = 1` 且 `FUN_0043a7b0`（Open AntiFunc：保护自身 PID + 安装目录） |

> 所以：写 `Flag=0` 之后，「学生端」行为（反杀保护、AntiFunc）**要等 `sc stop MMPC && sc start MMPC` 或重启**才生效；反之 `start-teacher` 也一样 —— **它写 Flag=1 但当场只启动 `Teacher.exe`，MMPC 自己本次运行仍是启动时的角色**。这是很容易被误读的一点，旧报告未点明。

---

## §5 与旧报告的勘误

| # | 旧结论（`01_FULL_REVERSE.md` 等） | 新证据 | 结论 |
|---|---|---|---|
| **E1** | §4.2 注 / §13.2 未知#1：`start-teacher`/`multi-config`/`uninstall`/`quit`/`vdi`/`killallproc` **6 条**的 `type` 字符串「未出现在 `.rdata` 字符串表、为内联常量」 | 只有 `vdi`(`0x46b79c`) 与 `quit`(`0x46b7dc`) 未进 Ghidra 字符串表（3/4 字符，低于默认最小长度），但**字节确实在 `.rdata`**；另 4 条一直在表里（`0x46b770`/`0x46b7e4`/`0x46b7f0`/`0x46b800`） | 旧结论**夸大且失准**，6 条全部给出精确 VA（§1.3） |
| **E2** | §4.2 表：#2 `quit-daemon` → `FUN_0043ab00(ctx,1)`「守护开关置 1」；#3 `daemon` → `FUN_0043ab00(ctx,0)`「置 0」 | 汇编：`quit-daemon` 等值分支 `0x438d14 PUSH 0x0` → `FUN_0043ab00(ctx,0)`；`daemon` 等值分支 `0x438d4e PUSH 0x1` → `FUN_0043ab00(ctx,1)` | **两条极性写反了** |
| **E3** | §4.2 表 #2/#7 用 `ctx[0x48]` 指代字段 | 实际是**字节偏移** `ctx+0x120`（`MOV dword ptr [ECX+0x120],0x0`）；Ghidra 把它渲染成 `local_3d4[0x48]` 是 `int*` 索引换算的结果 | 字段偏移应写 `+0x120` |
| **E4** | §3.3 把 `Flag` 的语义整体解释为「教师端/学生端」 | `Student.exe` 写同一键的语义是「加密狗连接可用」（`01_ENCRYPTIMPLIB_REVERSE.md` §7.2）；`MultiMediaConfig` 也写 1/0 | 语义是**双重耦合**：狗授权 = 教师机授权 |
| **E5** | §3.4：「`MultiClient.exe`（无任何 MMPC 命令），0」 | `MultiClient.exe` 含 `regedit-broadcast`(`0x4eddf0`，push@`0x418f0c`) 与 `idv-terminal-mac`(`0x4f07bc`，push@`0x42da26`)，两处 ±1.6 KB 内均有 `push 0x2346` 且有 `push "type"` | `MultiClient.exe` **是** 9030 客户端（2 条） |
| **E6** | §3.4：「剩余 8 条发送方未在样本中定位，可能来自服务端下发、`Teacher.exe` 或运维工具」 | 8 条全部定位（§3.2）：`vdi`→`StudentLogic.dll`、`quit`→**MMPC 自身**、`uninstall`/`kill-deviceControl`/`kill-student`→`UnInstall.exe` 等、`regedit-broadcast`/`idv-terminal-mac`→`MultiClient.exe`、`desktop-type`/`terminal-mac`→`StudentLogic.dll` | 且 **`Teacher.exe` 不是发送方** |
| **E7** | §4.2 表 #5：`vdi` 语义写作「VDI 模式判定」 | 反编译：`assist`+`desktop` 必填 → `"kvm"` 取 handler → `FUN_0043ab20` 构造 `{"method":"multimedia",...}` 走第三方管道，回填 `result`/`client_ip` | 应为「**KVM/multimedia 通道查询**」 |
| **E8** | §10.4 / §13.2 未知#5：`FUN_00429ba0(msg, 0x65, 0)` 的 `0x65`「可能是内部消息码，未追」 | `FUN_00429ba0` 只有 540 B：`Myptr(std::string)` + `FUN_0041fba0(ptr,len,0x65)` —— 把管道回包**写进消息字符串**，无任何比较/分派 | 不是命令分派，`0x65` 无命令语义 |
| **E9** | 本报告上一轮 §4.1 表：`MultiMediaConfig.exe` `0x41e5ca` 为「**写** `[TeaSide] Flag`，值来自一次函数调用返回，「未验证」」 | `objdump`：`0x41e5ce: ff 15 70 71 4a 00` → IAT `0x4a7170` = **`GetPrivateProfileIntW`**，压栈 `push 0`(default) / `"Flag"` / `"TeaSide"` → 是**读取**（带默认值 0）。真写入只有 `0x43c654`(="1")、`0x43c692`(="0")，均在 `0x43b910` 内 | 该行**作废**；`MultiMediaConfig.exe` 的 TeaSide 触点为 2 写 + 2 读（§7.1） |
| **E10** | `01_FULL_REVERSE.md` §3.4.1 / §13.2#10：`MultiClient.exe!0x42d9e0` 是 **WebSocket 客户端**，构建 `ws://127.0.0.1:9030`；并用 4 个假设解释与 UDP 9030 的共存 | ① 全二进制**无 `ws://` 字面量**；② 从 `0x42d9e0` 起的函数级可达集（606 个函数）只触及 `sendto`(`0x4eb464`)/`recvfrom`(`0x4eb45c`)/`bind`(`0x4eb448`)，**不含** `connect`/`WSASend`/`WSARecv`/`WSASocketW`/`listen`；③ 函数体为 `push "idv-terminal-mac"` + `push "type"` + `push 0x2346` + `push "127.0.0.1"`；④ `Sec-WebSocket-Key` 的唯一引用点 `0x47172c` 不在可达集内 | 它**是裸 UDP 9030 客户端**；「WS 与 UDP 抢同端口」的假设**全部不需要**（§7.3） |
| **E11** | 本报告 §7.2 及任务假设：「弹出菜单 11 项的控件名比较在 `FUN_00493a80` 内」「`killallproc` 由某个菜单项触发」 | REA：`resolve_containing_procedure(0x49a0fd)`=`FUN_0049a0c0`（**控件名分发在另一个函数**）；`procedure_callees(FUN_0049a0c0)` 48 项中**无** `0x493a80`；`FUN_00493a80` 的 `killallproc` 分支判定量是 **`param_1==0x29`**（整数动作码），且该函数仅以回调形式注册（`xrefs`= `0x49ec03`/`0x49ecbc`，均在 `FUN_0049d230`） | **`killallproc` 不由菜单项触发**；「菜单项原文」在静态上不存在（§8.A） |
| **E12** | 本报告 §7.3 末尾：`Sec-WebSocket-Key` 的引用点 `0x47172c` 是「WS 客户端」目标线索，其目标/用途待定 | REA：`xrefs(0x4f681c)`=`0x47172b` → 属 **`FUN_004705a0`**；该函数 26 KB、353 个标准 HTTP 头名字面量，逐个 `FUN_004623e0(slot,name)` 填表；唯一调用者 `FUN_004a32d0` 是 `call_once` 懒初始化（TLS guard + `DAT_0051dcc8`） | 那是**头名注册表初始化**，不是连接点；`MultiClient` 内未发现业务侧 WS 连接（§8.C） |
| **E13** | 本报告 §7.1.3 / 任务假设：`Limit` 与 `TeaSide` 角色选择「无直接关系」；`Limit` 键地址 `0x4a4cdc` | REA：`search_bytes` 得 `Limit` 业务键 = **`0x4a9ab0`**（`0x4a4cdc` 不在该簇）；`xrefs(0x4a9ab0)`=`0x43c845` ∈ **`FUN_0043b910`**（与两处 `Flag` 写同函数）。`FUN_0043b910` 伪代码：「学生→教师」分支（`local_f4d==0 && local_f41!=0`）内读 `Limit`，`!=0` 时调 `FUN_004261b0()` —— 该函数组 `{"type":"npd-auto"}` 发往 MMPC | **两者有关**（单向条件依赖）；`Limit!=0` 时切教师端会顺带启动 DeviceControl（§8.B.5） |
| **E14** | `01_FULL_REVERSE.md` §4.2 #4/#8、本报告 §1.2/§3.2/W1：`FUN_0043afa0`「以登录用户身份」启动 `Teacher.exe` / 任意程序 | REA `procedure_pseudo_code(0x43afa0)` + `procedure_assembly(0x43afa0)`：① `WTSQueryUserToken(activeSession,&local_274)` 的句柄末尾仅 `CloseHandle`，**未用于建进程**；② `FUN_00438550(&local_260,"EXPLORER.EXE")` 的 explorer 令牌只传给 `CreateEnvironmentBlock(&local_24c,local_260,1)`；③ 建进程令牌是 `OpenProcess(0x2000000,0,local_270)`（`local_270`=活动会话 `winlogon.exe` 的 PID）→`OpenProcessToken(0x201eb)`→`DuplicateTokenEx(SecurityIdentification,TokenPrimary)`→`SetTokenInformation(TokenSessionId,activeSession,4)`→`CreateProcessAsUserW(local_248,...)` | **子进程是活动控制台会话中的 SYSTEM（winlogon 主令牌）**，不是登录用户；`explorer` 只提供环境块。修正 §3.2/W1 的旧措辞（§10.1） |
| **E15** | 本报告 §8.A.5 的「弹出菜单 `quit` → `FUN_0049a0c0` quit 分支 → `FUN_004a2980` 行 90 → `FUN_004a3b00`」最短链 | REA：`FUN_004a2980`（801 B）实际是 `StuSetWnd.xml` 的 Notify 处理体（比较 `btn_config`=`设 置`、`btn_OK`=`退 出`；`btn_config` 分支构造 `StuSafePassWord.xml` + `MainWnd.h_SafeExit`，`ShowModal()==1` 后读 `RegisterType`、选 exe、追加 `" 1"` 并调 `FUN_004a3b00`）。`FUN_0049a0c0` 的 `procedure_callees` 48 项中**无 `0x4a3b00`/`0x4a2980`**；菜单 `quit` 分支自身不直接发 `multi-config` | `multi-config` 的**确定发送链**是 `StuSetWnd` `btn_config`（设置）→安全验证/确认→`FUN_004a2980`→`FUN_004a3b00`；旧 §8.A.5 的菜单 `quit` 触发关系需修正，见 §10.2 |

> 每条勘误都已在 `01_FULL_REVERSE.md` 对应小节顶部加「⚠️ 见 05 报告勘误」，正文未改动。

---

## §6 残余未知（**零未决**）

**整表状态：✅ 全部闭合。** 本节保留历史编号与原始措辞（不删记录），每行给出闭合位置与结论。

| # | 原未决项（历史原文保留） | 闭合结论 | 位置 |
|---|---|---|---|
| 1 | ~~`MultiMediaConfig.exe` 第三处写入（`0x41e5ca`）的实际值~~ | ✅ 该处**不是写入**，是 `GetPrivateProfileIntW(L"TeaSide",L"Flag",0,path)`（IAT `0x4a7170`，REA/objdump 双证）；真写入只有 `0x43c654`(="1")、`0x43c692`(="0") | §7.1 |
| 2 | ~~各发送方的精确 UI 事件名~~ | ✅ 菜单 11/13 项全表（XML 原文 + `res.config` 文案）已给出；**`killallproc` 经 REA 证明不属菜单面**，其判定量是主窗口动作码 `param_1==0x29`；`multi-config` 链在 §10.2 重建（`StuSetWnd` 设置→确认）并修正 E15 | §7.2 + §8.A + §10.2 |
| 3 | ~~`MultiClient.exe` 0x42d9e0 的传输层~~ | ✅ 裸 **UDP**（可达集只含 `sendto`/`recvfrom`/`bind`）；无 `ws://` 字面量 | §7.3 |
| 4 | ~~`Limit` 与角色选择的关系~~ | ✅ **有关**：同函数 `FUN_0043b910`；`Limit!=0` 且「学生→教师」时发 9030 `npd-auto` | §8.B |
| 5 | ~~`FUN_0041f6c0(flag)` 是否存在~~ | ✅ **不存在**：`procedure_address(0x41f6c0)`→`0x41f110`，是 `FUN_0041f110` 的内部地址 | §8.B.2 |
| 6 | ~~`MultiClient` 内 WS 客户端的目标~~ | ✅ 该线索**不成立**：`0x47172b`∈`FUN_004705a0`（HTTP 头名注册表，`call_once` 懒初始化），非连接点 | §8.C |
| 7 | `0x29` 动作码的投递者（唯一「静态不可判定」） | ⚠️ **静态不可判定**：投递点在 `std::function` 间接调用之后；已给可执行动态实验 | §8.A.4 |
| 8 | ~~`multi-config` 的实际令牌/触发链/`" 1"` 语义~~ | ✅ **闭合 → §10**：令牌=活动会话 winlogon SYSTEM（E14）；发送链=`StuSetWnd` `btn_config`→确认→`RegisterType` 选 exe + `" 1"`（E15）；`" 1"` 令 `local_f58=0`，跳过附加环境/Npcap 动作 | §10 |

> **本报告已无影响 19 条结论的未决项。** 第 7 行是唯一「静态不可判定」，它不改变：19 条穷尽性、19 条发送方归属、TeaSide 只能单向（教师端）这三条主结论。
> 另：`vdi`/`quit` 字面量 VA、8 条发送方、`MultiClient` 客户端身份、`0x65` 语义均已在 §1/§3/§7 闭合。

---

## §7 残余未知补挖（三项）

> 本轮只闭合 §6 的三项，未重做 §1–§4 的 19 条结论。方法：`objdump -Mintel` 定向反汇编（从函数入口起以保持指令对齐）+ 自写 PE 工具（节映射 / IAT 解析 / `E8` 调用图 / `FF 15` IAT 调用点）+ 既有批量反编译缓存 + `skin/res.config` 资源文案。
> **方法学教训**：上一轮用「`push <TeaSide VA>` 之后第 6 字节」读 IAT 槽，偏移算错一位，把一**读**误判成**写**。本轮一律用 `objdump` 直接读 `FF 15 <slot>` 原文并用导入表反查符号名，读/写判定以本节为准。

### 7.1 MultiMediaConfig.exe 第三处 `TeaSide` 触点是**读**，不是写（推翻上一轮）

#### 7.1.1 决定性证据：IAT 槽是 `GetPrivateProfileIntW`

```asm
0041e5c2:  6a 00                 push   0x0                  ; nDefault = 0
0041e5c4:  68 e0 b4 4a 00        push   0x4ab4e0             ; L"Flag"
0041e5c9:  68 ec b4 4a 00        push   0x4ab4ec             ; L"TeaSide"
0041e5ce:  ff 15 70 71 4a 00     call   DWORD PTR ds:0x4a7170 ; == KERNEL32!GetPrivateProfileIntW
```

| 项 | 值 | 判据 |
|---|---|---|
| IAT 槽 | `0x4a7170` | `objdump` 原文 `ff 15 70 71 4a 00` |
| 符号 | **`KERNEL32.dll!GetPrivateProfileIntW`** | 解析 `MultiMediaConfig.exe` 导入表（同表 `0x4a716c` = `WritePrivateProfileStringW`） |
| 参数 | `(L"TeaSide", L"Flag", 0, iniPath)` | 压栈顺序：file←`0x432a90()` 返回、default=0、key、app |
| 结论 | **读，且默认值 0** | [观测] |

> 因此上一轮 §4.1 表中 `0x41e5ca` 一行（「写 / 值来自运行时 / 「未验证」」）**作废** → 勘误 **E9**。`MultiMediaConfig.exe` 真实写入点只有 **2 处**（`0x43c654` 写 `"1"`、`0x43c692` 写 `"0"`）。

#### 7.1.2 读取点所在函数与用途

| 项 | 值 |
|---|---|
| 函数入口 | **`0x41e3d0`** |
| 函数大小 | **1,360 B**（下一入口 `0x41e920`；prologue 判据 `55 8B EC` 且前一字节为 `C3/CC/90/C2`） [推断] |
| 调用者 | **`0x41c9c7`**（唯一，`E8 rel32` 全 `.text` 扫描命中） [观测] |
| 读取结果存放 | `[ebp-0x94]`（`0x41e5d4: mov [ebp-0x94],eax`） |
| 结果消费 | `0x41e65c: cmp DWORD PTR [ebp-0x94],0x1` → `jne 0x41e685`；**==1** 走 `0x41e665`（`push 1,1` + 虚调用 `[eax+0x158]` → `0x4271a0`），**≠1** 走 `0x41e685`（另一窗口对象同族虚槽） [观测] |

> 定性：这是一个**按「本机是否教师端」二选一驱动 UI 的构造/初始化函数**（两条分支各操作一个窗口对象，`[eax+0x158]`/`[edx+0x158]` 为同族虚函数槽）。`Flag` 在此**被读来选界面**，不写配置。

#### 7.1.3 真正的两处写入：函数、调用者、分支条件

| 项 | 值 |
|---|---|
| 函数入口 | **`0x43b910`** |
| 函数大小 | **4,736 B**（下一入口 `0x43cb90`） [推断] |
| 调用者 | **`0x43d4e4`**（唯一） [观测] |
| 写 `"1"` | `0x43c654`（`push 0x4a9a2c`="1" → `push 0x4a9a30`="Flag" → `push 0x4a9a3c`="TeaSide" → `call ds:0x4a716c`） |
| 写 `"0"` | `0x43c692`（`push 0x4a9a64`="0" → 同 key/app） |

分支判据（全部来自指令流，非伪代码推测）：

```asm
43bc31: call 0x417ef0                ; 前置函数
43bc3b: je   0x43cb39               ; 返回 0 → 整段跳过（不写盘）
43bc41: mov BYTE [ebp-0xf3d],0      ; flag3d = 0
43bc48: mov BYTE [ebp-0xf49],0      ; flag49 = 0
43bc77: call ds:0x4a7170            ; old = GetPrivateProfileIntW("TeaSide","Flag",0,path)
43bc8e: cmp  DWORD [ebp-0xfac],1    ; old == 1 ?
43bc97: mov  BYTE [ebp-0xf49],1     ; → flag49 = 1（记住“进来时已是教师端”）
43bfbb: mov  BYTE [ebp-0xf3d],1     ; → flag3d = 1（本次判定为教师端）
43c61e: movzx eax,BYTE [ebp-0xf3d]
43c627: je   0x43c667               ; flag3d==0 → 写 "0"
43c654: call ds:0x4a716c            ; flag3d!=0 → 写 "1"
43c665: jmp  0x43c6a3
43c692: call ds:0x4a716c            ; 写 "0"
43c6a3: test BYTE [ebp-0xf49] ; jne 0x43c86d  ; 旧值是否为 1 决定后续分支
```

| 问题 | 结论 | 置信 |
|---|---|---|
| 「第三个参数是哪个函数的返回值」 | **前提不成立**：该调用是 `GetPrivateProfileIntW`，第三参是常量 `0`（default），不是函数返回值 | [观测] |
| 什么分支写 `"1"` / `"0"` | `[ebp-0xf3d] != 0` → `"1"`；`== 0` → `"0"` | [观测] |
| `[ebp-0xf3d]` 从哪来 | 初始 0（`0x43bc41`），在 `0x43bfbb` 置 1；该语句紧跟 `0x43bf32–0x43bfb8` 连续指令，无独立 jcc 守卫 → 在其所在分支内无条件 | [观测] |
| 是否还有别的值 | 否：只可能是 `"1"` 或 `"0"`；全函数仅这 2 个 `WritePrivateProfileStringW` 调用点 | [观测] |
| 与 `Limit` / `RegisterType` 的关系 | ✅ **已闭合（§8.B）**：`Limit` 的真实地址是 `0x4a9ab0`（不是 `0x4a4cdc`），其引用点 `0x43c845` 就在**本函数**内；`RegisterType` 属另一个函数（`FUN_004a2980`，用于选 `MultiMediaConfig(.ForTradition).exe`）。本函数判定量是 `[ebp-0xf3d]`（=本次界面路径）与 `[ebp-0xf49]`（=旧 Flag==1） | [观测] |
| 前置条件 | `FUN_00417ef0()` 必须返回非 0（`0x43bc3b je 0x43cb39`） | [观测] |

#### 7.1.4 一句话定性

> **[观测+推断] 不是「装管控组件时把本机标为教师端」。** `0x43b910` 是「保存/应用配置」动作的写入体：先读旧 `Flag`，再按本次判定（`flag3d`）写 `"1"` 或 `"0"`，并用旧值（`flag49`）决定后续是否走「本来就是教师端」的收尾分支 —— 即**把当前界面上选定的角色落到 `TeaSide.ini`**。

### 7.2 发送方的 UI 事件名

#### 7.2.1 方法

- `Student.exe` **没有 MFC 消息映射**：以目标函数地址为 `pfn` 扫 `AFX_MSGMAP_ENTRY`（6×DWORD）候选，命中 **0** 条。它是 DuiLib：分发靠 `Notify(TNotifyUI&)` 比较 `pMsg->sType`（`"click"`/`"quit"` 等）与控件名。
- 因此改用两条可判定链路：**(i)** 控件名字符串的 `push` 点 → 所属 `Notify` 函数；**(ii)** `skin/res.config` 的「控件名/文案」映射给出用户可见文字。

#### 7.2.2 命令 → UI 动作

| 命令 | 触发链（观测级） | 用户可见动作 | 置信 |
|---|---|---|---|
| `multi-config` | 控件名 `MainWnd.h_SafeExit`(`0x586d7c`，`push@0x49a187`) 位于 `FUN_0049a0c0`(12.3 KB) 的 `"quit"` 分支：`0x49a0fc push 0x586d48`(L"quit") → `call 0x477ed0`(比较) → 相等后置 `[ctx+0x599]=1` → `push 0x586d7c` + `call 0x40e9e0` 弹对话框；发送方父函数 `FUN_004a2980`（含 `"click"`+该控件名）仅被 `.rdata 0x58c90c` 引用（成员函数指针表，旁邻 `CStuSettingDlg`/`CShutDownDlg` 的 RTTI 描述符 `0x5ec2ec`） | **点窗口关闭(X) → 弹「安全退出」对话框 → 在对话框内确认 → 下发 `multi-config`（`exePath`）** | [观测] 字符串/调用/表引用；[推断] 确认按钮那一步 |
| `start-teacher` | 发送方 `FUN_004a3c20` ← `FUN_004a5950`(157 B) ← **`FUN_004b1680`**（加密狗连接成功回调，唯一调用者）；另有 `FUN_004bcc60`(24.9 KB，含 `TurnOffTeacher`) 也调 `FUN_004a3c20` | **插入/校验合法教师加密狗，连接成功后自动切教师端**（`res.config:128` `/TurnOffStudent/请先手动关闭学生端程序后，再开启教师端/` 为对应提示） | [观测] 调用链与文案；[推断] 是否需点确认 |
| `killallproc` | 父函数 `FUN_00493a80`(51.2 KB) 在 `FUN_0049d230`(35.7 KB) 内被登记为回调：`0x49ec03 mov DWORD [ebp-0x40c],0x493a80` + `0x49ec5a call 0x480850`（同批登记 `0x498a70`）；`FUN_0049d230` 同时构建 `StudentPopuoMenu-HigherEducation.xml` / `-GeneralEducation.xml` | **不是菜单项**（§8.A 已推翻）：判定量是 `FUN_00493a80` 的 `param_1 == 0x29` 动作码，语义「退出并清理」（先 `GetUserNameW` 拼 `cmd1` 杀本用户 `explorer.exe`，再下发 `cmd1`/`cmd3`） | [观测] REA 反编译 + `procedure_callees`（`FUN_0049a0c0` 被调者不含 `0x493a80`） |
| `set-teaAndStu-ip` / `set-time` | 发送方 `FUN_100831b0` / `FUN_10083310` ← `FUN_10076160`(110.6 KB，含 `收取试卷`、`udpSingle`) ← `FUN_10083d20`(52.9 KB) ← `FUN_1008d760` | **登录后进入上课会话**：会话建立即下发教师/学生 IP 与校时（收卷 `udpSingle` 同函数内） | [观测] 调用链与串；[推断] 阶段顺序 |
| `desktop-type` / `terminal-mac` | `desktop-type` 发送方 `FUN_1007be60` ← {`FUN_100740f0`, `FUN_10083d20`}；`terminal-mac` 发送方 `FUN_1007d530` ← `FUN_10080820`(含 `login ip %s,%s`、`GetTerminalMac:%s`、`card Mac:%s`) ← `FUN_10076160` | **登录/上线阶段**：先取终端标识（MAC/卡 MAC），再问 `desktop-type` 决定 VDI 或非 VDI 界面 | [观测] 调用链与串 |

#### 7.2.3 `skin/res.config` 实证文案（用户可见）

| 资源键 | 文案 | 位置 |
|---|---|---|
| `MainWnd.h_SafeExit` | **安全退出** | `skin/res.config:368` |
| `TurnOffStudent` | **请先手动关闭学生端程序后，再开启教师端** | `skin/res.config:128` |
| `TurnOffTeacher` | **请先关闭老师端程序后，再开启学生端** | `skin/res.config:132` |

> `TurnOffTeacher` 这句文案同时**反向佐证 §4.3**：切回学生端的路径是「**请先关闭老师端程序**」，即本地人工动作，不是远程命令。

#### 7.2.4 本轮覆盖到哪里

| 优先 | 命令 | 状态 |
|---|---|---|
| 高 | `multi-config` | **已到控件名与对话框**（`MainWnd.h_SafeExit`=「安全退出」）；确认按钮的具体控件名未解 |
| 高 | `start-teacher` | **已到触发函数与回调来源**（狗成功回调 `FUN_004b1680`）+ 文案 |
| 高 | `killallproc` | ✅ **已闭合（§8.A）**：**不属菜单面**；判定量是 `FUN_00493a80` 的 `param_1==0x29`，该函数仅以回调注册（`0x49ec03`/`0x49ecbc` in `FUN_0049d230`）。菜单 11 项由 `FUN_0049a0c0` 分发，其被调者不含 `0x493a80` |
| 中 | `set-teaAndStu-ip` / `set-time` | 已到会话管道（`FUN_1008d760 → FUN_10083d20 → FUN_10076160`）+ 串 |
| 中 | `desktop-type` / `terminal-mac` | 已到登录阶段调用链 + 串 |

### 7.3 `MultiClient.exe!0x42d9e0` 的传输层：**裸 UDP 9030**，WS 读法作废

#### 7.3.1 函数级可达性（决定性）

自 `0x42d9e0` 起按 `E8` 直接调用建函数级调用图（7,228 个入口，深度 10），可达 **606** 个函数；再取全部 `FF 15 <slot>` IAT 调用点与可达集的交集：

| API | IAT 槽 | 可达？ | 说明 |
|---|---|---|---|
| **`sendto` (#20)** | `0x4eb464` | ✅ **`0x41b200`** | UDP 发 |
| **`recvfrom` (#17)** | `0x4eb45c` | ✅ **`0x41b200`** | UDP 收（请求/应答） |
| `bind` (#2) | `0x4eb448` | ✅ `0x41b200` | 该 helper 兼客户端/绑定 |
| `connect` (#4) | `0x4eb47c` | ❌ 不可达 | — |
| `WSASend` | `0x4eb4c0` | ❌ 不可达 | — |
| `WSARecv` | `0x4eb4bc` | ❌ 不可达 | — |
| `WSASocketW` | `0x4eb4b8` | ❌ 不可达 | — |
| `listen` (#13) | `0x4eb4ac` | ❌ 不可达 | — |

> `MultiClient.exe` 的 `WS2_32` 多为**序号导入**（`#1 accept`/`#2 bind`/`#4 connect`/`#13 listen`/`#16 recv`/`#17 recvfrom`/`#19 send`/`#20 sendto`/`#23 socket`）；序号按 ws2_32 标准导出表对应 [推断]。

> **结论：`0x42d9e0` 走 UDP（`sendto`/`recvfrom`），不是 TCP/WebSocket。** → 第 3 项判定 **(b) 它其实是裸 UDP 9030（此前误读）**。

#### 7.3.2 函数体自证 + 关键否证

```asm
0042da25:  push 0x4f07bc       ; "idv-terminal-mac"
0042da2d:  call 0x4d37e0       ; 构造 wstring
0042da3a:  push 0x4edbe4       ; "type"
0042da42:  call 0x4d4090       ; Json 赋值 → {"type":"idv-terminal-mac"}
0042da72:  push 0x2346         ; ★ 端口 9030
0042da7f:  push 0x4eddc4       ; "127.0.0.1"
0042da84:  call 0x40d4b0       ; → 0x41b200 (sendto/recvfrom)，在可达集内
```

| 检查项 | 结果 |
|---|---|
| `0x42d9e0` 是否发 `{"type":"idv-terminal-mac"}` | 是：`"idv-terminal-mac"`(`0x4f07bc`) + `"type"`(`0x4edbe4`) + 端口 `0x2346` + `"127.0.0.1"`(`0x4eddc4`) [观测] |
| 另一条命令 `regedit-broadcast` | 自 `0x418ed0` 起可达 609 函数，socket 层同样只有 `sendto`(`0x41af60`)，无 `connect`/`WSASend` → 同为 UDP [观测] |
| **二进制内有 `ws://` 字面量吗** | **没有**（全文件检索 `ws://` = 未命中）→ 旧报告「构建 `ws://127.0.0.1:9030`」**无据** [观测] |
| 有 WebSocket 实现吗 | **有，但不在本命令路径**：`Sec-WebSocket-Key`(`0x4f681c`) 的唯一 `push` 点是 `0x47172c`，而 `0x47172c` ∉ `0x42d9e0` 可达集；另有 `The WebSocket handshake was not HTTP/1.1`(`0x4f7490`)、`upgrade`/`websocket`、`boost::asio` 相关串 [观测] |

#### 7.3.3 端口共存问题的最终答案

> **不存在「WebSocket 与 UDP 抢 9030」这回事。** MultiClient 的两条命令都经 `sendto` 发往 `127.0.0.1:9030`，与 MMPC 的 UDP 9030 服务端同层同端口，天然一致。
> 旧报告 §3.4.1 的 4 个假设（`SO_REUSEADDR` 双绑 / 目标另有其人 / 不同时运行 / 端口不是监听）与 §13.2#10 的「两种传输层各自使用」**全部不需要**：前提（WS 客户端）本身不成立。
> MultiClient 内那套 WS 代码**已闭合（§8.C / 勘误 E12）**：`Sec-WebSocket-Key` 的引用点是 `FUN_004705a0`（HTTP 头名注册表，353 个头名，`call_once` 懒初始化），**不是连接点**；全二进制无 `ws://`，未发现业务侧 WS 连接。不影响 9030 结论。

---

## §8 最终清零（A/B/C/D 四项）

> 方法：**主线全部用 REA**（`open_binary` → `procedure_pseudo_code` / `xrefs` / `resolve_containing_procedure` / `procedure_callees` / `procedure_callers` / `procedure_address` / `search_bytes`）。
> 少数需要「某一两个字节」的地方已明确标注 **字节级交叉验证**。

### 8.A `killallproc` 的触发：不是菜单项，而是主窗口动作码 `0x29`（推翻原假设）

#### A.1 菜单 XML 的位置与内容（`res.config` 文案已对齐）

**[观测] XML 不在 `.rsrc`**：`Student.exe` 资源树只有 3 类 —— `#3`(RT_ICON)、`#14`(RT_GROUP_ICON)、`#24`(RT_MANIFEST)，**无 RCDATA/自定义类型**。菜单 XML 是安装目录 `skin/` 下的外部文件（`FUN_0049d230` 内的 `L"StudentPopuoMenu-HigherEducation.xml"` / `L"StudentPopuoMenu-GeneralEducation.xml"` 即其加载名）。

`skin/StudentPopuoMenu.xml` 原文片段（`ListContainerElement` 的 `name` 即控件名，`Label@text` 即显示文案）：

```xml
<ListContainerElement name="sendmsg" height="28"><Label text="收发消息" .../></ListContainerElement>
<ListContainerElement name="stuhomework" height="28"><Label text="学生作业" .../></ListContainerElement>
<ListContainerElement name="submitfile" height="28"><Label text="提交作业" .../></ListContainerElement>
<ListContainerElement name="handsup"  height="28"><Label text="电子举手" .../></ListContainerElement>
<ListContainerElement name="screen"  height="28"><Label text="屏幕录制" .../></ListContainerElement>
<ListContainerElement name="Whiteboard"  height="28"><Label text="电子白板" .../></ListContainerElement>
<ListContainerElement name="surfInternet"  height="28"><Label text="访问因特网" .../></ListContainerElement>
<ListContainerElement name="openfile"  height="28"><Label text="打开接收作业" .../></ListContainerElement>
<ListContainerElement name="openfloder"  height="28"><Label text="打开接收作业目录" .../></ListContainerElement>
<ListContainerElement name="setting"  height="28"><Label text="设置" .../></ListContainerElement>
<ListContainerElement name="quit"  height="28"><Label text="退出" .../></ListContainerElement>
```

两个变体另加 `openMainDlg`(打开主界面) / `about`(关于)，并把 `openfile/openfloder` 文案改为「打开接收文件 / 打开接收文件目录」。**文本是 XML 内联中文，不是占位 id**，因此不需要 id→资源串映射。

#### A.2 分发函数：控件名比较在 `FUN_0049a0c0`，**不在** `FUN_00493a80`

| 查询（REA） | 结果 |
|---|---|
| `resolve_containing_procedure(0x49a0fd)` | **`0x49a0c0`**（即 `quit` 名比较属于 `FUN_0049a0c0`） |
| `resolve_containing_procedure(0x495405)` | **`0x493a80`**（killallproc 发送点） |
| `procedure_callees(0x49a0c0)` | 48 项，含 `EXTERNAL:0x111`(WM_COMMAND)、`0x493280`、`0x4a3b00`… **不含 `0x493a80`** |

> 因此：**11 个菜单项都走 `FUN_0049a0c0`，而 `FUN_0049a0c0` 的调用图里没有 `FUN_00493a80`** —— 菜单项与 `killallproc` 之间**不存在调用边**。（这也更正了「控件名比较在 `FUN_00493a80` 内」的说法，见勘误 **E11**。）

#### A.3 `FUN_00493a80` 里 killallproc 的判定量

REA `procedure_pseudo_code(0x493a80)`（51,178 B 伪代码）中该分支的原文：

```c
  ...
  else if (param_1 == 0x29) {
    ...
    GetUserNameW(local_a34,&local_20c8);      // 取当前登录用户名
    FUN_004084a0();  FUN_0040a850();          // 组 cmd1 = taskkill /F /FI "USERNAME eq <user>" /IM explorer.exe
    ...
    FUN_004a3770();                           // ← killallproc 发送（0x495405）
    iVar6 = FUN_0049fc50();
    if (iVar6 == 0) { Sleep(5000); ... }
```

| 项 | 结论 |
|---|---|
| 判定量 | **整数 `param_1 == 0x29`**（动作码）。**不是** `msg.sType`，**不是** `pSender->GetName()` 控件名 |
| 为什么早于控件名比较链 | 因为二者在不同函数：动作码分发在 `FUN_00493a80`，控件名分发在更后面的 `FUN_0049a0c0`（地址更大但独立入口） |
| 该动作的语义 | 「退出并清理」：先杀本用户 `explorer.exe`，再由 `killallproc` 下发 `cmd1`/`cmd3`（SYSTEM 批量杀进程） |

#### A.4 谁用 `0x29` 调用它：注册点已知，投递点在 `std::function` 内

| 查询（REA） | 结果 |
|---|---|
| `xrefs(0x493a80)` | `["0x49ec03","0x49ecbc"]` —— **仅 2 处，且都在 `FUN_0049d230`** |
| `FUN_0049d230` 伪代码 | `local_410 = FUN_00493a80; local_40c = 0;` → `puVar2 = FUN_00480850(local_598, local_410, local_40c, local_258, 0,0,0);` → `FUN_00477300(*puVar2,…)` |
| 性质 | **回调注册**（`std::function` 模板构造 + 绑定到主对话框对象 `local_258`），注册时**不带消息号、不带控件名**（后 3 个参数均为 0） |
| `procedure_pseudo_code(0x480850)` | 485 B 模板封装：`FUN_004879e0(&param_4)` → `FUN_00486ee0(…)` → `FUN_00487130(param_2,param_3)` → `FUN_00486670(*puVar3,…)` —— 是 `std::function`/委托的构造，无消息常量 |

> **结论（A）**：`killallproc` 由主对话框注册的回调在收到**动作码 `0x29`** 时发出，对应「退出并清理」；**它不由任何弹出菜单项触发**，因此「killallproc 的菜单项中文原文」**静态不存在**。
> 破坏性最小的动态判定（可执行）：在 `Student.exe` 上对 `0x4a3770`(killallproc 发送包装) 下硬件断点（x32dbg/x64dbg «硬件执行断点»），然后依次操作：① 托盘/悬浮菜单 →「退出」(密码框) → 确认；② 菜单其余 10 项各点一次。判据：命中且调用栈中出现 `FUN_00493a80`+`param_1==0x29` → 归属「退出」流程；全程未命中 → 该动作码由**服务端/内部消息**投递（此时观察 MMPC 或 9030 报文即可定位上游）。

#### A.5 菜单项 → 9030 命令 的完整映射（本轮闭合）

| 菜单项（XML `name`） | 中文原文 | 点击后动作（REA 反编译） | 是否发 9030 命令 |
|---|---|---|---|
| `quit` | **退出** | `FUN_0049a0c0` `quit` 分支（`0x49a0fc` 比较）→ 置 `[ctx+0x599]=1` → 弹 `StuSafePassWord.xml`（退出密码）→ 再弹 `MainWnd.h_SafeExit` → `ShowModal()==1` 时 `FUN_004a2980` 行 90 调 **`FUN_004a3b00()`** | ✅ **`multi-config`** |
| `surfInternet` | 访问因特网 | 组 `explorer.exe <URL>`（URL 取 `[ctx+0x59c]`，空则 `http://www.baidu.com`）→ `call ds:0x57414c`（ShellExecute 类） | ❌ |
| `submitfile` | 提交作业 | 加载 `CheckRecvFileWnd.xml` | ❌ |
| `openfile` / `openfloder` | 打开接收作业(目录) | 构造路径 + `ShellExecute("open")` | ❌ |
| `setting` / `about` / `openMainDlg` / `handsup` / `sendmsg` / `screen` / `Whiteboard` / `stuhomework` | 设置/关于/打开主界面/电子举手/收发消息/屏幕录制/电子白板/学生作业 | 各自弹窗或本地动作（`CommMessageBox.xml`、`nw.exe` 等） | ❌ |

> ⚠️ **见 E15 / §10.2**：`multi-config` 的确定发送链是 `StuSetWnd.xml` 的 `btn_config`（设 置）→安全密码/安全退出确认（`FUN_004a2980`）→`FUN_004a3b00`；`FUN_0049a0c0` 的菜单 `quit` 分支虽构造同类对话框，但没有到 `0x4a3b00`/`0x4a2980` 的直接调用（`procedure_callees` 48 项）。本句「菜单退出→`multi-config`」已修正。`killallproc` 仍不在菜单面上。

### 8.B `MultiMediaConfig.exe` 的 `Limit` 链与角色选择的关系（推翻「无关」）

#### B.1 `Limit` 的引用点：与 `TeaSide` 写**同一个函数**

| 查询（REA） | 结果 |
|---|---|
| `search_bytes("4c 69 6d 69 74")` | `Limit` 在 `.rdata` 共 11 处，业务键为 **`0x4a9ab0`**（旧报告写的 `0x4a4cdc` 并不在该簇内 → 勘误 **E13** 附注） |
| `xrefs(0x4a9ab0)` | **`["0x43c845"]`** |
| 所属函数 | **`FUN_0043b910`**（与 `TeaSide` 两处写入同函数）；`0x43b910` 起、下一入口 `0x43cb90`（4,736 B） |

#### B.2 `FUN_0041f6c0` 不存在

| 查询（REA） | 结果 |
|---|---|
| `procedure_address("0x41f6c0")` | 解析为 **`0x41f110`** —— 即 `0x41f6c0` 是 `FUN_0041f110` 的**内部地址**，不是函数入口 |
| 结论 | **`FUN_0041f6c0(flag)` 这一「函数」不存在**；旧报告把它当独立函数是误读（它只是 `FUN_0041f110` 体内一处地址） |

#### B.3 保存流程的两个分支（`FUN_0043b910` 伪代码逐段）

```c
// 1) 单实例判定，决定走哪套界面
FUN_00410700(...,"MultiMediaConfigEvent");
bVar2 = FUN_00417ef0(&DAT_004ecb50);      // = CreateEventW(name) 是否成功（FUN_00417ef0 全文仅此）
if (bVar2) {                              // 学生端界面路径
    local_f41 = 0;  local_f4d = 0;
    UVar6 = GetPrivateProfileIntW(L"TeaSide",L"Flag",0,path);   // 旧值
    if (UVar6 == 1) local_f4d = 1;         // 旧值==1 → f4d=1
    ... Create("MultiMediaConfigDlg1.xml") ...
} else {                                   // 教师端界面路径
    ... 建另一对话框 + ShowModal ...
    local_f41 = 1;                          // ← 教师端界面
}
// 2) 对话框结束后统一写盘
FUN_00410430(...,"core");  FUN_00426a90(0x4ecb58);   // 写 skin\core.conf（含 /MD5/ 重算）
if (local_f41 == 0) WritePrivateProfileStringW(L"TeaSide",L"Flag",L"0",path);
else                WritePrivateProfileStringW(L"TeaSide",L"Flag",L"1",path);
// 3) 角色切换的附加动作
if (local_f4d == 0 && local_f41 != 0) {                 // 学生 → 教师
    if (local_f54 != 1) {
        SHGetSpecialFolderPathW(0,local_210,0x10,0);    // CSIDL_DESKTOP
        FUN_00410430(...,"MmcTcSuff");                  // 拼后缀
        FUN_0041a2d0(local_2e8,L"Teacher.exe");
        FUN_004183a0();                                 // ★ 启动 Teacher.exe
    }
    FUN_00426350(0);
    FUN_00410430(...,"Limit");  iVar10 = FUN_004028c0();   // 读 Limit
    if (iVar10 != 0) FUN_004261b0();                    // ★ Limit!=0 → 发 9030 npd-auto
} else if (local_f4d != 0 && local_f41 == 0) {          // 教师 → 学生
    FUN_00418df0();                                     // 桌面快捷方式相关处理
}
// 4) 无论哪条分支，最后按名强杀一长串进程
FUN_00435c50(L"FileTransferClient.exe"); FUN_00435c50(L"DeviceControl_x64.exe");
FUN_00435c50(L"DeviceControl_x86.exe");  FUN_00435c50(L"MultiClient.exe");
FUN_00435c50(L"MacRender.exe"); ... AudioRender/AudioRecordSender/AudioPlayRender/
MultiRender/ScreenRender/Barrage/ScreenSender/SharedDesktop.exe ...
```

| 问题 | 结论 |
|---|---|
| `Limit` 读来干什么 | `FUN_004028c0()` 取整数值；**仅在「学生→教师」切换时为真**才读 |
| `Limit != 0` 的动作 | 调 **`FUN_004261b0()`**；REA 反编译该函数：`FUN_00496420(local_3c,"npd-auto")` + `FUN_00496d80(local_2c,"type")` → 组 `{"type":"npd-auto"}` 并发送 → **即让 MMPC 启动 DeviceControl（行为管控）** |
| `Limit == 0` | 跳过该调用（不启动管控），但 `Teacher.exe` 仍已被启动 |
| 两者各写哪些键 | **写盘键完全相同**（`core.conf` 段 + `TeaSide.ini Flag`），`Limit` **不是**由本函数写，而是在对话框保存路径写入（`0x4320b7` 区域，见 `09_MULTIMEDIACONFIG_REVERSE.md` §5.1） |

#### B.4 `[ebp-0xf3d]` / `[ebp-0xf49]` 的跨函数语义

| 变量（伪代码名 / 栈偏移） | 写入点 | 语义（本轮定论） |
|---|---|---|
| `local_f41` = `[ebp-0xf3d]` | `0x43bc41` 置 0（学生端界面路径）；`0x43bfbb` 置 1（教师端界面路径） | **本次运行使用的是哪套界面**：由 `FUN_00417ef0(&DAT_004ecb50)`（`CreateEventW("MultiMediaConfigEvent")` 是否成功）选择路径决定。**不是用户在对话框里点的角色**，也**不是** `RegisterType` |
| `local_f4d` = `[ebp-0xf49]` | `0x43bc48` 置 0；`0x43bc97` 置 1 | **进来时 `TeaSide.ini Flag` 是否已为 1**（旧角色） |

> 补充（`RegisterType` 的真实归属）：它出现在 **`FUN_004a2980`**（安全退出密码框处理器）里，用于在 `MultiMediaConfig.exe` 与 `MultiMediaConfigForTradition.exe` 之间二选一，**与 `FUN_0043b910` 的两个局部字节无关**。

#### B.5 `Limit` 与 `TeaSide` 角色选择是否无关 → **有关**（推翻上一轮「未发现直接关系」）

| 证据 | 内容 |
|---|---|
| 同函数 | 两者都在 `FUN_0043b910` 内被处理（`Limit` 读点 `0x43c845`、`Flag` 写点 `0x43c654`/`0x43c692`） |
| 条件耦合 | `Limit` 的读取被放在**「学生→教师」切换分支**（`local_f4d==0 && local_f41!=0`）内部；学生端路径与「教师→学生」路径都**不会**读它 |
| 后果耦合 | `Limit!=0` 时本工具会往 MMPC 发 **`npd-auto`**（拉起 DeviceControl）。即：**把一台机器切成教师端、且 `Limit` 打开时，会顺带让服务启动设备管控** |

> 结论：**不是无关，而是单向条件依赖** —— `Limit` 只在「变教师端」这一条路上生效，不影响 `Flag` 的取值（`Flag` 由 `local_f41` 决定），但会改变切换时触发的 9030 命令。

### 8.C `MultiClient.exe` 里的 WebSocket 代码：库级头名表，不是业务连接点（推翻线索）

| 查询（REA） | 结果 |
|---|---|
| `xrefs(0x4f681c)`（`Sec-WebSocket-Key`） | **`["0x47172b"]`**（注意：`0x47172b`，比上一轮记的 `0x47172c` 早 1 字节 —— 立即数首字节） |
| `resolve_containing_procedure(0x47172b)` | **`FUN_004705a0`** |
| `procedure_pseudo_code(0x4705a0)` | 26,220 B；**353 个字符串字面量**，全部是标准 HTTP 头名（`Accept`/`Accept-Encoding`/`Origin`/`Proxy-Connection`/`Sec-WebSocket-Accept`/`-Extensions`/`-Key`/`-Protocol`/`-Version`/`Upgrade`/`Connection`/`Strict-Transport-Security` …），逐个 `FUN_004623e0(slot,"<header>")` 填表 |
| `procedure_callers(0x4705a0)` | **唯一 `0x4a32d0`**；其伪代码是 **`call_once` 懒初始化**（TLS `_tls_index` + `DAT_0051dcc8` 原子 guard，`if (DAT_0051dcc8 == -1) { FUN_004705a0(&DAT_0051a978); … }`），返回静态表 `&DAT_0051a978` |

> **结论（C）**：上一轮把 `0x47172c` 当作「WS 客户端目标线索」**不成立** —— 它只是**头名字符串表的一次性初始化**（勘误 **E12**）。`MultiClient.exe` 内**没有 `ws://` 字面量**，WS 相关错误串（`The WebSocket handshake was not HTTP/1.1` 等）属**内嵌 HTTP/WS 库**的通用代码；本轮**未发现任何业务侧 WS 连接点**（无主机串、无端口串、无 URL 模板）。
> 一句话：这套 WS 代码是**库基础设施**，与 9030 完全无关；它不服务任何已识别的业务链路（若要证否「完全未启用」，动态手段：在 `MultiClient.exe` 上抓 TCP 连接，若运行期无任何出站 TCP（除已记录的 9030/UDP 与 WebSocket 之外）即证明未启用）。

### 8.D §6 清零结果

| 原编号 | 原未决项 | 现状 |
|---|---|---|
| 1 | `MultiMediaConfig` 第三处 TeaSide 写入值 | ✅ 闭合 → §7.1（实为读） |
| 2 | 各发送方 UI 事件名 | ✅ 闭合 → §7.2 + §8.A（菜单全表 + 「退出→multi-config」；`killallproc` 证明不属菜单面） |
| 3 | `MultiClient!0x42d9e0` 传输层 | ✅ 闭合 → §7.3（裸 UDP 9030） |

> **本报告已无影响 19 条结论的未决项。** 唯一「静态不可判定」项是 **`0x29` 动作码的投递者**（位于 `std::function` 间接调用之后），已给出可执行动态实验（§8.A.4），且**不影响** 19 条命令的穷尽性、发送方归属与 TeaSide 单向结论。

---

## §9 复现方法（供后续轮次）

---

## §10 multi-config 专项深挖（2026-12-18，REA 主线）

> 目标：确认 `multi-config` 的正常用途、完整触发链、`FUN_0043afa0` 的实际令牌/桌面/显示、`exePath` 形态与 `" 1"` 参数、远程滥用表现及需修正的旧结论。
> 证据来自 REA `procedure_pseudo_code` / `procedure_assembly` / `procedure_info` / `procedure_callees` / `xrefs` / `read_bytes`；未执行样本。

### 10.1 MMPC 端：`multi-config` → `FUN_0043afa0`（4,380 B）

#### 10.1.1 分派分支与 `exePath` 入口

`FUN_00438b70` 的 `multi-config` 分支（`type` `0x46b770`，比较点 `0x438d60`，处理体 `0x438d7c`）：

```c
pvVar4 = (void *)FUN_00447250(local_3e8,"exePath");
FUN_00448000(pvVar4,pbVar11);              // Json value -> std::string
local_434 = FUN_0041be10(local_204,local_8c); // char string -> std::wstring
pWVar5 = (LPWSTR)FUN_00407db0(local_434);  // wstring::c_str
FUN_0043afa0(pWVar5);                      // 原样作为 lpCommandLine
FUN_00415720("multiConfigPath:%s");
```

- **`exePath` 无校验、无拆分、无 trim**：`FUN_0041be10` 仅做 char→wide 转换后交给 `FUN_0043afa0`。
- **`lpApplicationName = NULL`、`lpCommandLine = param_1`**：Windows 按命令行规则解析；`exePath` 可带任意参数，能表示任意可执行文件/命令。
- 旧报告「`exePath` 任意路径以登录用户身份执行」前半句成立，**身份描述错误**（见下）。

#### 10.1.2 `FUN_0043afa0` 完整调用链（逐段）

| 步骤 | 代码/地址（REA 伪代码与汇编） | 说明 |
|---|---|---|
| 1 | `WTSGetActiveConsoleSessionId()` → `local_254` | 取活动控制台会话 ID |
| 2 | `CreateToolhelp32Snapshot(2,0)` + `Process32FirstW`/`NextW`；找 `L"winlogon.exe"`；`ProcessIdToSessionId(local_23c,&local_25c)==local_254` → `local_270=local_23c` | 找**活动会话中的 winlogon.exe**（PID 存 `local_270`） |
| 3 | `WTSQueryUserToken(local_254,&local_274)` | **结果未用于建进程**；`local_274` 只在末尾 `CloseHandle` |
| 4 | `FUN_00438550(&local_260,"EXPLORER.EXE")` | 枚举进程、在活动会话中找 explorer.exe，`OpenProcess(0x400)` + `OpenProcessToken(0xf01ff)` → explorer 令牌 `local_260` |
| 5 | `CreateEnvironmentBlock(&local_24c,local_260,1)` | **只用 explorer 令牌生成环境块**；成功则 `dwCreationFlags OR 0x400`（`CREATE_UNICODE_ENVIRONMENT`） |
| 6 | `OpenProcess(0x2000000,0,local_270)` → `OpenProcessToken(0x201eb,&local_26c)` | 打开 **winlogon.exe** 并取其令牌；`0x2000000=MAXIMUM_ALLOWED`，`0x201eb` 含 `TOKEN_ASSIGN_PRIMARY/DUPLICATE/QUERY/ADJUST_*` |
| 7 | `LookupPrivilegeValueW(NULL,L"SeDebugPrivilege",&local_27c)`；`AdjustTokenPrivileges(...,0x10,...)` | 在重复后的令牌上启用 `SeDebugPrivilege` |
| 8 | `DuplicateTokenEx(local_26c,0x2000000,NULL,SecurityIdentification,TokenPrimary,&local_248)` | 得到主令牌 `local_248`，**来源是 winlogon 令牌** |
| 9 | `SetTokenInformation(local_248,TokenSessionId,local_254,4)` | 把主令牌会话 ID 设为活动控制台会话 |
| 10 | `local_2dc.cb=0x44`；`lpDesktop=L"winsta0\default"`；`dwFlags=1`（`STARTF_USESHOWWINDOW`）；`wShowWindow=0`（`SW_HIDE`）；`local_258=0x30`（`CREATE_NEW_CONSOLE(0x10)|NORMAL_PRIORITY_CLASS(0x20)`），env 成功再 `OR 0x400` | STARTUPINFO / CreationFlags |
| 11 | `CreateProcessAsUserW(local_248,NULL,param_1,NULL,NULL,FALSE,local_258,local_24c,NULL,&local_2dc,&local_28c)` | 以 **winlogon SYSTEM 主令牌**在活动会话默认桌面启动 `param_1` |
| 12 | 日志：入口 `start path:%s`；成功 `CreateProcessAsUser ok!`；失败 `CreateProcessAsUser errorCode: %d`；另有 token/privilege 错误日志 | [观测] |

**判定**：

- **[观测]** 实际用于 `CreateProcessAsUserW` 的令牌 `local_248` 来自 `local_26c` → `local_268` → `OpenProcess(...local_270)` → 活动会话 `winlogon.exe`。`explorer.exe` 令牌 `local_260` 只进 `CreateEnvironmentBlock`；`WTSQueryUserToken` 的 `local_274` 在末尾仅 `CloseHandle`。
- **[推断]** winlogon.exe 运行于 `NT AUTHORITY\SYSTEM`，因此 `multi-config` 子进程是**活动控制台会话里的 SYSTEM 进程**（交互会话、`winsta0\default` 桌面、初始 `SW_HIDE`、新控制台、普通优先级），不是「登录用户身份」。这修正 `01_FULL_REVERSE.md` §4.2 #4/#8 与 05 报告 §1.2/§3.2/W1 的旧措辞（**勘误 E14**）。
- `start-teacher` 的 `FUN_0043b930` 也调 `FUN_0043afa0` 启动 `Teacher.exe`，同样受 E14 影响。
- 因 `lpApplicationName=NULL` 且 `lpCommandLine` 原样，**9030 任意能发包者可让 SYSTEM 在交互会话执行任意命令行**；`CREATE_UNICODE_ENVIRONMENT` 与 `SW_HIDE` 不构成限制。

### 10.2 Student 端发送链：`FUN_004a2980` → `FUN_004a3b00`

#### 10.2.1 `FUN_004a3b00`（0x4a3b00，1,962 B）

```c
// 组装 JSON 并发送到 127.0.0.1:9030
// 关键字： "type" -> "multi-config"; "exePath" -> <宽字符串入参>
// 端口 0x2346（9030），目标 "127.0.0.1"
```

- REA 伪代码可见 `FUN_004d8150`/`FUN_004d8110`/`FUN_004d8940` 组 Json 对象、`FUN_004d84a0` 组字符串；`FUN_004ac470` 走 9030 客户端。`exePath` 来自其宽字符串参数。

#### 10.2.2 `FUN_004a2980`（0x4a2980，801 B）与 UI 控件

REA `procedure_assembly` 给出的关键字符串：

| VA | 原文 | 含义 |
|---|---|---|
| `0x58c990` | `btn_OK`（宽） | `StuSetWnd.xml` 的「退 出」按钮 |
| `0x58c9a0` | `btn_config`（宽） | `StuSetWnd.xml` 的「设 置」按钮 |
| `0x58c9b8` | `StuSafePassWord.xml`（宽） | 「安全密码验证」对话框 |
| `0x58c9e0` | `MainWnd.h_SafeExit`（ANSI） | 资源键；`res.config:368` 映射「安全退出」 |
| `0x58b770` | `RegisterType`（ANSI） | 选择配置工具版本的配置键 |
| `0x58c9f8` | `MultiMediaConfigForTradition.exe`（宽） | `RegisterType` 返回 0 时 |
| `0x58ca3c` | `MultiMediaConfig.exe`（宽） | `RegisterType` 返回非 0 时 |
| `0x58ca68` | ` 1`（宽，前导空格） | 追加到命令行的参数 |

流程：

1. `FUN_004a2980` 是点击 `click` 的 Notify 处理：取得控件名并比较。
2. `btn_OK`（`StuSetWnd.xml` 的「退 出」）→ 隐藏/关闭设置窗口（`ShowWindow` 路径）；**不发 9030**。
3. `btn_config`（「设 置」）→ `FUN_004b5390`/`CWindowWnd::Create` 构造 `StuSafePassWord.xml` + `MainWnd.h_SafeExit`（安全退出/安全密码验证 UI）；`ShowModal()==1` 后：
   - 调 `FUN_00409a80`，构造 ANSI 字符串 `"RegisterType"`，调 `FUN_00416e40` 读该配置；
   - `FUN_00416e40` 返回 0 → `FUN_0043df50(...,"MultiMediaConfigForTradition.exe")`；非 0 → `FUN_0043df50(...,"MultiMediaConfig.exe")`；
   - `FUN_0043df50`：`GetModuleFileNameW(NULL,buf,0x104)`，以 `FUN_0045e0d0(buf,0x5c)` 找最后一个反斜杠，截断并追加 exe 文件名 → **安装目录 + 文件名**；
   - `FUN_00409e10` 将宽字符串 `L" 1"` 追加到路径后；
   - `FUN_0040a850` 包装宽字符串，`FUN_004a3b00` 发送 `{"type":"multi-config","exePath":"<dir>\MultiMediaConfig[ForTradition].exe 1"}`；
   - 返回后销毁局部对象，无 `ExitProcess`/`TerminateProcess`；Student 主程序继续运行。

> **触发语义**：`btn_config`（「设 置」）不是点击一次直接退出；它是「设置」窗口进入安全密码/安全退出确认后启动配置器。`StuSetWnd.xml` 的 `btn_config`/`btn_OK` 与 `StuSafePassWord.xml` 的「安全密码验证」共同构成该 UI 门。**`FUN_0049a0c0` 的 `quit` 菜单分支虽然也构造 `StuSafePassWord.xml`/`MainWnd.h_SafeExit`，但其 `procedure_callees` 48 项中没有 `0x4a3b00`/`0x4a2980`，不能把它当作 `multi-config` 的直接发送路径**（旧 §8.A.5 的「菜单退出→multi-config」应修正；见 E15）。

### 10.3 `MultiMediaConfig.exe` 的 `" 1"` 参数与安全退出表现

REA `procedure_pseudo_code(0x43b910)`（窗口主函数，20,688 B 伪代码）命令行解析：

```c
lpCmdLine = GetCommandLineW(); local_fa8 = CommandLineToArgvW(lpCmdLine,&local_fac);
local_f58 = 1; local_f54 = 0;
if (local_fac == 2) {
  if (argv[1] == "0") local_f54 = 1;
  else if (argv[1] == "1") local_f58 = 0;
}
```

| 调用方式 | `local_f58` | `local_f54` | 影响 |
|---|---|---|---|
| 无参数（默认） | 1 | 0 | 进入 `if (local_f58==1)` 的附加环境/文件动作 |
| `" 0"` | 1 | 1 | 设置 `local_f54=1`；保存后 `FUN_004285c0(1)`（该函数首先处理 `npcapSetup.exe`） |
| `" 1"`（安全退出实际传入） | **0** | 0 | 跳过 `if (local_f58==1)` 的附加动作；`FUN_004280c0(Dlg4,0)` 设置 `Dlg4+0x594=0` |

**`" 1"` 的具体语义（观测级的代码效果）**：

- `MultiMediaConfigDlg3.xml` `ShowModal()==1` 后的 `if (local_f58==1) { FUN_00438860(...); FUN_00418740(); }` 被跳过（`FUN_00418740` 是 `CFileFind` 遍历目录的文件动作；`FUN_00438860` 包装字符串/参数）。
- `MultiMediaConfigDlg4.xml` 保存后 `if ((local_f58==1) && (FUN_0041ccc0(...) & 0xff)) FUN_004285c0(local_f54)` 被跳过；`FUN_004285c0(param_1==1)` 的分支包含 `npcapSetup.exe`。
- `local_f54` 仍为 0，`FUN_004288a0(Dlg, local_f54)` / `FUN_004280c0` 也得到 0；**不是** `argv=="0"` 的「安装 Npcap/完整环境」模式。
- **仍会**调用各 `DuiLib::CWindowWnd::ShowModal` 显示配置对话框；保存时写 `core.conf`、写 `TeaSide.ini Flag`、按角色启动 `Teacher.exe`/`npd-auto`、执行 `FUN_00435c50` 的 19 个进程清理列表（`FileTransferClient.exe`、`DeviceControl_x64/x86.exe`、`MultiClient.exe`、`MacRender.exe`、`AudioRender.exe`、`AudioRecordSender.exe`、`AudioPlayRender.exe`、`MultiRender.exe`、`ScreenRender.exe`、`Barrage.exe`、`ScreenSender.exe`、`SharedDesktop.exe`、`student.exe`、`StudentScreenHelper.exe`、`VideoTechConsole.exe`、`VideoTechUi.exe`、`OePainter.exe` 等）。
- **可见窗口**：`FUN_0043afa0` 给子进程 `STARTF_USESHOWWINDOW` + `wShowWindow=SW_HIDE`；MMPC 自身日志 `CreateProcessAsUser ok!`；`MultiMediaConfig` 内部用 `ShowModal` 主动显示对话框（`FUN_0043b910`），所以通常仍弹出配置向导 **[推断]**；若要确认初始窗口是否闪烁，按 §10.4 动态实验。
- `MultiMediaConfigForTradition.exe`（`RegisterType==0` 分支）按既有 `09_MULTIMEDIACONFIG_REVERSE.md`：保存后写 `TeaSide.ini Flag=0` 并发 `kill-student`、强杀 15 个进程；与 `MultiMediaConfig.exe` 的差异来自所选 exe。

> **业务结论**：`" 1"` 是安全退出/设置确认链专用的「**快速配置**」标志：跳过附加环境/文件动作（避免重复安装 `npcapSetup.exe`），但仍执行配置保存、角色切换和进程清理。它不等同于静默无窗口，也不等同于 `"0"` 的 Npcap 安装模式。

### 10.4 可验证判据（动态实验）

1. **抓 9030 报文**：在运行 Student 的机器上用 `tshark -i <iface> -f "udp port 9030" -V` 观察用户触发设置/安全确认后是否出现 `{"type":"multi-config","exePath":"...MultiMediaConfig...exe 1"}`；`exePath` 应与 §10.2 的 `RegisterType` 分支与安装目录一致。
2. **确认 SYSTEM 令牌**：在 MMPC 进程上设断点 `kernel32!CreateProcessAsUserW` 或用 Process Hacker 查看由 MMPC 创建的子进程，检查 `TokenUser = NT AUTHORITY\SYSTEM`、SessionId = 当前控制台会话、Desktop=`winsta0\default`；同时 `WTSQueryUserToken` 返回值未被用于建进程。
3. **确认 `" 1"` 跳过**：用 Process Monitor 过滤 `Process/Start`，分别从安全退出（传入 `" 1"`）与直接运行 `MultiMediaConfig.exe`、`MultiMediaConfig.exe 0` 对比：前者不出现 `npcapSetup.exe`，`0` 模式出现 `npcapSetup.exe`；`Dlg3/Dlg4` 成功后的 `FUN_00438860`/`FUN_00418740` 文件动作也仅在 `local_f58==1` 出现。
4. **确认窗口初始隐藏**：调试器在 `CreateProcessAsUserW` 返回后检查子进程 `STARTUPINFO.dwFlags==STARTF_USESHOWWINDOW`、`wShowWindow==0`；随后观察 `MultiMediaConfig` 的 `ShowModal` 是否使窗口显示。

> **未决项**：无新增影响结论的未决项。`StuSetWnd` 窗口由哪个上层面板打开的最短 UI 文字路径未单独复验（不影响 `multi-config` 发送方/参数/令牌结论）；如需要，动态实验以实际点击记录确认。
