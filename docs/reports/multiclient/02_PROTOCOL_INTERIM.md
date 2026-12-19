# MultiClient.exe — WebSocket 消息分派函数还原

**工具链**: REA 6.7.0 + Ghidra 12.1.3 (headless, /opt/ghidra-host)
**样本**: `/root/ghidra/samples/os-easy/MultiClient.exe`
**SHA256**: `c04f76349cc95b92cea33d9ae3ed2a7a402b46004aa80a31c587a6e13c4c79a9`
**日期**: 2026-10-24

---

> ⚠️ **中间版本（已被取代）**：本文是会话早期的协议阶段性记录，
> 完整、最终的技术规格请见 [`01_FULL_REVERSE.md`](01_FULL_REVERSE.md)。
> 保留本文仅为留存函数定位的推导过程。

## 1. 目标函数

| 项 | 值 |
|---|---|
| 入口 | `0x0042b8c0` |
| Ghidra 名 | `FUN_0042b8c0` |
| 调用约定 | `__thiscall`（C++ 成员函数） |
| 函数体 | `0x0042b8c0` – `0x0042d9d6` |
| 大小 | 8,471 字节（连续） |
| 基本块 | 138 |
| 引用字符串 | 41 条（已全部枚举） |

**判定**：这是 MultiClient 的 **WebSocket 消息主分派函数**。通过命令字符串做二级分派，
处理屏幕广播、弹幕、截图、桌面切换等教学控制指令。

---

## 2. 消息 / 命令字符串全表

按源地址排序（地址为字符串所在 `.rdata` 位置，source_address 为引用点）：

### 2.1 传输模式选择
| 字符串 | 字符串地址 | 引用点 |
|---|---|---|
| `TransferType` | `0x4efe28` | `0x42b904` |
| `Multicast` | `0x4efe38` | `0x42b932` |
| `udpSingle` | `0x4efe44` | `0x42b95c` |
| `type is normal` | `0x4efe58` | `0x42b99d` |

→ 传输层有三种模式：**组播 / UDP 单播 / 普通**
→ 对应 `PROJECT_SUMMARY.md` 中"多播教学系统"的架构假设

### 2.2 教师端 IP 与全屏
| 字符串 | 字符串地址 | 引用点 |
|---|---|---|
| `MutiTeacherIp` | `0x4efe7c` | `0x42bbdf` |
| `recv fullscreen: %d` | `0x4efe8c` | `0x42bdb8` |
| `normal set fullscreen` | `0x4efea8` | `0x42be0f` |
| `other desktop` | `0x4efec8` | `0x42be89` |
| `NetTeachingDesktop` | `0x4efee0` | `0x42bf0b` |
| `NetTeachingDesktop` | `0x4efef4` | `0x42bf71` |

### 2.3 注册类型 / 微图标
| 字符串 | 字符串地址 | 引用点 |
|---|---|---|
| `id == MIRCOICON %d` | `0x4eff08` | `0x42bfd4` |
| `RegisterType` | `0x4eff24` | `0x42c089` |
| `ConfigHelper::GetConfigValue:RegisterType [%d]` | `0x4eff34` | `0x42c0c5` |

→ 存在**客户端注册/授权类型**配置项，从配置文件读取

### 2.4 弹幕（BARRAGE）
| 字符串 | 字符串地址 | 引用点 |
|---|---|---|
| `Online BARRAGE start` | `0x4eff6c` | `0x42c157` |
| `Online BarrageEXIT` | `0x4eff8c` | `0x42c1ba` |
| `NetTeachingDesktop` | `0x4effb8` | `0x42c2ad` |
| `BARRAGE start` | `0x4effcc` | `0x42c318` |
| `stop succeed` | `0x4effe4` | `0x42c397` |
| `BarrageEXIT` | `0x4efffc` | `0x42c3e1` |

### 2.5 截图（SHOT）
| 字符串 | 字符串地址 | 引用点 |
|---|---|---|
| `RegisterType` | `0x4f0020` | `0x42c4c3` |
| `ConfigHelper::GetConfigValue:RegisterType [%d]` | `0x4f0030` | `0x42c4ff` |
| `Online SHOT start` | `0x4f0068` | `0x42c587` |
| `Online ShotEXIT` | `0x4f0084` | `0x42c5e0` |
| `NetTeachingDesktop` | `0x4f00ac` | `0x42c6c7` |
| `SHOT start` | `0x4f00c0` | `0x42c707` |
| `stop succeed0` | `0x4f00d4` | `0x42c786` |
| `ShotEXIT` | `0x4f00ec` | `0x42c7d0` |

### 2.6 屏幕广播：pmgb（屏幕广播）
| 字符串 | 字符串地址 | 引用点 |
|---|---|---|
| `Unicast transmission` | `0x4f0120` | `0x42cb66` |
| **`recv pmgb`** | `0x4f0140` | `0x42cc90` |
| `normal screen` | `0x4f0164` | `0x42cef4` |
| `udpSingle mutiTeacherIp %s` | `0x4f017c` | `0x42cff5` |
| `other desktop` | `0x4f01a0` | `0x42d0e2` |
| `NetTeachingDesktop` | `0x4f01b8` | `0x42d1ad` |
| `MircoStatus::OPENMIRCO == m_iMircoStatus` | `0x4f01cc` | `0x42d1fa` |
| `NetTeachingDesktop` | `0x4f0200` | `0x42d25a` |
| `NetTeachingDesktop` | `0x4f0214` | `0x42d36b` |
| `NetTeachingDesktop` | `0x4f0228` | `0x42d3c4` |

→ `pmgb` = 拼音首字母缩写，推测 **"屏幕广播"**（PingMuGuangBo）
→ 内含 `Unicast transmission` 分支，说明 pmgb 支持单播与组播两条路径

### 2.7 屏幕广播：qygb（区域广播）
| 字符串 | 字符串地址 | 引用点 |
|---|---|---|
| **`recv qygb`** | `0x4f023c` | `0x42d47d` |
| `qygb normal screen` | `0x4f0260` | `0x42d6e1` |
| `udpSingle mutiTeacherIp %s` | `0x4f027c` | `0x42d7e2` |
| `qygb other desktop` | `0x4f02a0` | `0x42d8cf` |

→ `qygb` 推测 **"区域广播"**（QuYuGuangBo）
→ 结构上 `qygb` 分支与 `pmgb` 高度对称，仅 "normal screen" 前多 `qygb ` 前缀

---

## 3. 协议结构推断

```
WebSocket 消息
  └─ 一级: TransferType 属性
       ├─ "Multicast"  → 组播路径
       ├─ "udpSingle"  → UDP 单播路径（携带 MutiTeacherIp）
       └─ "type is normal" → 普通 TCP 路径

  └─ 二级: 命令字符串（作为 map key 查注册表）
       ├─ "connectip"  → FUN_0042b100 注册（连接 IP）
       ├─ "recv pmgb"  → 屏幕广播接收
       ├─ "recv qygb"  → 区域广播接收
       ├─ "BARRAGE start"/"BarrageEXIT" → 弹幕开关
       └─ "SHOT start"/"ShotEXIT"       → 截图开关
```

### 命令注册机制
`FUN_0042b100`（242 字节）为注册表构造函数，模式：
```c
FUN_0040d4b0(&buf, "connectip");          // 构造 std::string 键
FUN_0042f4e0(&map, &callback);            // 注册回调到 map
```
对象偏移 `+0x54`, `+0x5c`, `+0x5d` 初始化为 0。

→ 证明存在 **字符串 → std::function 回调** 的注册表；
可在此结构上枚举全部命令处理器。

---

## 4. 安全评估要点

| 发现 | 说明 |
|---|---|
| **无鉴权字符串** | 41 条字符串中无 token / password / auth / session 相关项，通信层疑似**无应用层鉴权** |
| **WebSocket 明文** | Boost.Beast 2.90，未见 TLS（无 `ssl`/`wss` 证据） |
| **命令即字符串** | 命令以明文 map key 匹配，客户端可伪造任意命令 |
| **UDP 单播模式** | `MutiTeacherIp` 由报文中给出 → 存在**教师 IP 投毒/重定向**面 |
| **远程桌面控制** | `other desktop` / `NetTeachingDesktop` 反复出现 → 具备切换学生桌面的能力 |
| **截图能力** | SHOT 系列命令可远程触发学生端截屏 |

> 以上均为**受控环境内对自身部署的安全评估**。尚需动态验证（Wireshark 抓包 +
> 伪造帧测试）才能确认可利用性；静态证据只表明"缺乏鉴权设计"，不等于可直接利用。

---

## 5. 后续可做

1. **反查注册表**：`FUN_0042f4e0` 是注册 API，交叉引用它可枚举全部命令处理器入口
2. **`FUN_0042b8c0` 完整伪代码**：已保留为 Evidence，可分页读取
3. **协议字段格式**：需在 `TransferType` 字符串附近分析 JSON/自定义解析逻辑
4. **Teacher.exe 对照**：同一套命令表在服务端的处理逻辑，确认报文方向

---

## 附：证据 ID

| 用途 | Evidence ID |
|---|---|
| 分派函数完整 dossier | `ev_2babfec5cd4d96fd78b98376af173027eca15813c0f89eb15804b58ee84449dc` |
| 字符串引用视图（41 条） | `ev_a87d1b4eb729564d0f231a0ded27b5e060c3a9a7e64593d9918b647d627420d1` |
| `connectip` 字符串定位 | `ev_2f70f4c58cc085287a84ce11b9dbb213bd300205736d9de77581d472827722d5` |
| `recv pmgb` xref | `ev_eb2692d23afb66e6254d87ea2a9f74aff427b35feb6d1744f62ba95efae4df8a` |
| `connectip` xref | `ev_bc55e528c46e8097b555f736ef176f80879926f6411a0aecee301f7b1441f787` |
| `FUN_0042b8c0` 归属确认 | `ev_be8a0c3ccc1667b906777a9d50c5045fc9fa6a067facb3356309c1cd189ed726` |
| `FUN_0042b100` 归属确认 | `ev_bded1abd4ee28698059a8499e8243adbd533c24d247472735b2c86c6e6449a12` |
| `FUN_0042b100` 伪代码 | `ev_b5a949b02d5110d951ae3b78c3c3c59fbe19c92f19e4f6b63ae11324b8eb8704` |

---

## 6. 应用初始化函数 `FUN_0040f790`（主构造函数）

**证据**: `ev_8f9a776446761cd151296220ed900f4e931eb4d1fea13c37c3101cf497e25be2`

### 6.1 日志组件初始化
```c
FUN_0040d4b0(&s, "Multiclient");   FUN_00419d00();   // 日志器名
FUN_0040d4b0(&s, "info");          FUN_00418200();
FUN_004181e0('\0');
FUN_00418820(&s, "test1604 connectIp:%s, studentIp:%s,bInVdiWindowClient:%d");
```
→ 日志标识 `Multiclient`，级别 `info`，级别上限 `'\0'`
→ 调试字符串前缀 **`test1604`** —— 开发期遗留，说明该版本未做发布清理

### 6.2 传输方式自动判定（重要）
```c
uVar2 = std::string::find(&studentIp, ":", 0);
if (uVar2 == 0xffffffff)
    FUN_0042e2f0(this + 0x68, 1);   // 未找到 ':' → 模式 1
else
    FUN_0042e2f0(this + 0x68, 2);   // 找到 ':'    → 模式 2
```
→ 用 **IP 字符串中是否存在 `:`** 判定 IPv4 / IPv6（或 IPv6 字面量）
→ 模式值写入对象 `+0x68`（正是 §3 中 `connectip` 命令表的宿主对象）
→ 说明 `+0x68` 处对象同时持有 **连接模式 + 命令注册表**

### 6.3 桌面隐藏机制（安全关键）
```c
HDESK hInput = OpenInputDesktop(1, 0, 0x2000000);            // DESKTOP_READOBJECTS|...
if (hInput) {
    if (FUN_00418590("LOGONUI.EXE") == 0) {                   // 未发现 LOGONUI
        hDesk = OpenDesktopA("NetTeachingDesktop", 1, 1, 0x10000000);
        if (!hDesk)
            hDesk = CreateDesktopA("NetTeachingDesktop", 0, 0, 0, 0x10000000, 0);
        if (FUN_00415d30() == 0) this->flag_110 = 1;
    } else {                                                   // 已发现 LOGONUI
        this->hDesk_108 = hInput;
        this->flag_110  = 0;
        log("Find logonui.exe, winlogon desktop");
    }
}
FUN_00419100();
log("app init over!");
```

**行为解读**：
| 观察 | 含义 |
|---|---|
| `CreateDesktopA("NetTeachingDesktop", ...)` | 创建**独立隐藏桌面**，教学画面渲染于此，学生看不到真实桌面 |
| `FUN_00418590("LOGONUI.EXE")` 检测 | 主动探测**锁屏界面**，锁屏时改用输入桌面 |
| `OpenInputDesktop` | 获取当前输入桌面句柄，具备跨会话桌面访问能力 |
| `"closeall"` 字符串 + `FUN_004197a0` | 存在批量关闭的清理路径 |

→ 与 §2 中反复出现的 `NetTeachingDesktop` / `other desktop` 字符串完全吻合
→ 这是**桌面级隔离/劫持**设计，属教学软件的正常需求，但也是高风险面：
  未授权方若能下发桌面切换命令，即可操纵学生机显示内容

### 6.4 窗口钩子
```c
FUN_0040d4b0(&s, "StreamRenderWindow.h_ckgb");
local_38 = FUN_004173b0(local_2c);      // 构造 std::function
FID_conflict_operator_(this, local_38); // 注册
```
→ `h_ckgb` 推测为 **"窗口_屏幕广播"**（ckgb = ChuangKou GuangBo）回调
→ 通过 `std::function` 注册，与 §3 命令表机制一致

### 6.5 对象布局（已确认偏移）
| 偏移 | 内容 |
|---|---|
| `+0x18` | 子对象（`FUN_0042fda0` 构造） |
| `+0x3c` | mutex / 容器 |
| `+0x54` | 子对象（`FUN_0040ffb0` 构造） |
| **`+0x68`** | **连接模式 + connectip 命令表**（`FUN_0042b100` 构造） |
| `+0xc8` | 子对象（`FUN_0040ff80`） |
| `+0xd4`, `+0xec` | 两个 std::string（赋值为 studentIp / connectIp） |
| `+0x104` | `bInVdiWindowClient` 标志（来自栈参数） |
| `+0x108` | `NetTeachingDesktop` 句柄 |
| `+0x10c` | 输入桌面句柄 |
| `+0x110` | 桌面切换状态标志 |
| `+0x114` | 常量 1（初始化完成标记） |
| `+0x118` | 子对象（`FUN_0040fde0`） |
| `+0x164/170/17c/188/194` | 五个 `FUN_0040fbe0` 子对象 |
| `+0x1a8` | 回调容器（`FUN_00413950` 注册 handler） |

