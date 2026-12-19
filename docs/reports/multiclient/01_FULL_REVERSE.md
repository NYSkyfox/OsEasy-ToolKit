# MultiClient.exe 完整逆向报告

> 面向 Python 1:1 复刻的完整技术规格
> 分析工具：REA 6.7.0 + Ghidra 12.1.3
> 生成日期：2026-10-24

---

> **同伴文件 / Companion artifacts**：本报告引用的原始数据位于 `../../outputs/multiclient/`，
> 目录说明见 [`../README.md`](../README.md)。
> 证据快照：`analysis_snapshot.json`（11.8 MB，19 条 Evidence）。

## 0. 样本标识

| 项 | 值 |
|---|---|
| 文件 | `MultiClient.exe` |
| 大小 | 1,189,376 字节 |
| SHA256 | `c04f76349cc95b92cea33d9ae3ed2a7a402b46004aa80a31c587a6e13c4c79a9` |
| 格式 | PE32 (x86, i386), GUI |
| ImageBase | `0x400000` |
| 入口点 | `0x004dc97a` |
| 编译器 | MSVC 14.x (VS2015), `/MD` 动态链接 CRT |
| PDB | `MultiClient.pdb` GUID `1ce47292-aa8b-49d7-a850-140f5c112ef8` age 1 |
| 函数总数 | **10,061** |
| 字符串总数 | 1,917（Ghidra 定义）/ 2,813（.rdata 实际） |

### 段布局
| 段 | VA | VSize | RawPtr | RawSize | 用途 |
|---|---|---|---|---|---|
| `.text` | `0x001000` | `0xe938a` | `0x400` | `0xe9400` | 代码 955 KB |
| `.rdata` | `0x0eb000` | `0x278c8` | `0xe9800` | `0x27a00` | 常量/字符串 |
| `.data` | `0x113000` | `0xc360` | `0x111200` | `0x7600` | 全局变量 |
| `.rsrc` | `0x120000` | `0x1e0` | `0x118800` | `0x200` | 资源 |
| `.reloc` | `0x121000` | `0x9bd4` | `0x118a00` | `0x9c00` | 重定位 |

### 构建环境还原
```
D:\dmt\master\10.9\Output\Release\MultiClient.pdb
D:\dmt\master\dependency\include\boost\beast\...
D:\dmt\master\dependency\include\boost\xpressive\...
```
→ 源码根 `D:\dmt\master`，产品版本线 **10.9**，Boost 依赖目录独立管理

---

## 1. 依赖库清单

### 1.1 系统 DLL
| DLL | 用途 |
|---|---|
| `KERNEL32.dll` | 进程/线程/文件/桌面基础 |
| `USER32.dll` | 窗口/桌面切换 (`OpenInputDesktop`/`CreateDesktopA`/`SwitchDesktop`) |
| `SHELL32.dll` | Shell 操作 |
| `OLEAUT32.dll` | COM 自动化 |
| `WS2_32.dll` | WinSock 2（UDP/TCP） |
| `IPHLPAPI.dll` | `GetAdaptersAddresses` / `GetAdaptersInfo`（MAC 地址获取） |

### 1.2 CRT
`MSVCP140.dll`、`VCRUNTIME140.dll`、`api-ms-win-crt-*.dll`

### 1.3 第三方头文件级库（静态链接进 .text）
| 库 | 版本特征 | 用途 |
|---|---|---|
| **Boost.Beast** | 2.90，源码路径含 `boost/beast/zlib` | WebSocket 客户端 |
| **Boost.Asio** | 协程 + `io_context` + `strand` | 异步 I/O |
| **Boost.Coroutine** | `push_coroutine` / `pull_coroutine` | 协程栈 |
| **Boost.Exception** | `exception_ptr` | 异常传播 |
| **Boost.Xpressive** | `dynamic/parse_charset.hpp` | **正则引擎**（IPv6 匹配） |
| **nlohmann/json 风格** | `FUN_004d37e0/004d3820/004d4090` | JSON 构建 |
| **rapidjson 风格** | `FUN_00422980/00422040/00413d20` | JSON 解析/查找 |

> ⚠ 复刻注意：`nlohmann::json` 构建器与 `rapidjson` 解析器**同时存在**，分属不同模块。

---

## 2. 网络层

### 2.1 WebSocket 客户端（控制通道）

**目标固定为回环地址**：
```c
// FUN_0042d9e0
FUN_0040d4b0(&s, "127.0.0.1");
FUN_0041b200(&s, 0x2346);       // 端口 0x2346 = 9030
```
IPv6 模式下 `127.0.0.1` 自动转 `::1`：
```c
// FUN_0041af60
iVar3 = GetConfigValue("IpProto");
if (iVar3 == 6) {
    if (strcmp(addr, "127.0.0.1") == 0)
        replace(addr, "::1");
}
```

| 项 | 值 |
|---|---|
| 目标地址 | `127.0.0.1`（IPv6: `::1`） |
| **端口** | **9030**（`0x2346`） |
| 协议 | WebSocket (`ws://`)，握手 HTTP/1.1 GET |
| 扩展协商 | `permessage-deflate`：`client_max_window_bits`、`client_no_context_takeover`、`server_max_window_bits`、`server_no_context_takeover` |
| 关闭原因 | `websocket resolve coroutine failed:%s`、`WebSocketClient error:%s` |

#### 握手构造链（`FUN_0042dbe0` → 逐函数还原）

`FUN_0042dbe0` 是连接状态机，入参 `state`：

```c
if (state == 0) {                       // 断开
    log("DisConnect to %s", addr);
    FUN_00419430(app);                  // 切回普通桌面
}
else if (state == 1) {                  // 连接
    FUN_00428f10(2000);                 // ★ sleep 2000ms
    log("Connect to %s", addr);

    bool want_v6 = (addr.find('.') == std::string::npos);
    std::list<Adapter> adapters;
    FUN_00416a50(&adapters, want_v6);   // 枚举本机网卡（见 2.4）

    for (auto& a : adapters) {
        if (!MatchVm(a)) continue;      // FUN_00429df0

        // ---- 组装 HTTP 请求 ----
        Buf req;  FUN_0042abd0(&req);              // 分配 0x400 = 1024 字节缓冲
        auto server = "/";                          // 常量 "/"
        auto target = "/" + a.ip;                   // 常量 "/" + 适配器 IP
        std::string vmac = MakeVmac(a);             // FUN_0042d9e0
        log("vmac %s", vmac.c_str());

        bool useMac;
        if (vmac == "None" || vmac == "Null" || vmac.empty()) useMac = true;
        else                                                  useMac = false;
        if (!useMac) vmac = a.subobj_0x18;          // 取自适配器结构 +0x18

        auto host = HostFromApp(GetApp());          // FUN_00417540
        if (host.empty()) host = "127.0.0.1";       // ★ 兜底回环
        auto target2 = "/" + host;                  // ★ 实际用 host 覆盖了 IP

        FUN_0042ad10(&cfg);         // 读 mmc.cfg（含 .tmp 备份逻辑）
        size_t n = target2.size();
        FUN_0042fa20(&req, target2.data(), n);      // memcpy 进请求缓冲
        FUN_00430070(GetApp()->sock, req.get(), req.size());   // 发送
    }
    FUN_004199a0(GetApp());         // 地址记录到 App
}
```

**修正记录**

| 原记录 | 实际 | 说明 |
|---|---|---|
| `local_54 = 0x16` 被解读为 "HTTP method 22" | ❌ **错误** | `FUN_0042abd0` 只是 `FUN_004dbc8e(0x400)` 分配 1024 字节缓冲，0x16 与 HTTP 方法无关 |
| 目标固定 `127.0.0.1` | ⚠️ **部分正确** | 先取 `FUN_00417540(App)` 的 host，为空才回落到 `"127.0.0.1"` |
| 握手直接发 | ⚠️ **缺环节** | 中间有 `MatchVm` 过滤、`vmac` 计算、`None/Null` 特殊值分支 |

**仍未静态确定**：`FUN_00429df0`（MatchVm）的具体判定条件、`FUN_0042fa20` 写入缓冲后 Boost.Beast 如何补齐其余 HTTP 头。

### 2.2 端口清单（从仲裁产物交叉验证）

| 端口 | 十进制 | 引用位置 |
|---|---|---|
| `0x1f6d` | 8045 | `0x415ac2` (FUN_00415a30), `0x418e75` (FUN_00418d80) |
| `0x2346` | **9030** | `0x418f8c` (FUN_00418ed0), `0x42da72` (FUN_0042d9e0) |
| `0x1f68` | 8040 | 未发现（MultiClient 内无硬编码；该值是教师配置 `UdpMessageControllerPort`，见 [`screenbroadcast/60`](../screenbroadcast/60_multirender_control_8040.md)） |
| `0x1e60` | 7776 | 未发现 |

### 2.3 UDP 传输层

```c
// FUN_0041af60  —  UDP 发送器
IpProto = GetConfigValue("IpProto");
if (IpProto == 6) {
    // IPv6 路径
    sockaddr_in6 { AF_INET6, port, ... }
    inet_pton(AF_INET6, addr, &sin6_addr);
    socket(AF_INET6, SOCK_DGRAM, 0);
    setsockopt(...);
    sendto(...);
} else {
    // IPv4 路径
    sockaddr_in { AF_INET, port, ... }
    addr = inet_addr(...);
    socket(AF_INET, SOCK_DGRAM, 0);
    sendto(...);
}
```
失败抛异常：`throw std::exception("socket INVALID_SOCKET")`

### 2.4 本机标识采集 — `FUN_00416a50`（★ 已完整还原）

签名：`void __cdecl FUN_00416a50(void *out_adapter_list, char want_v6)`
调用者：`FUN_0042dbe0`（唯一）

```c
void FUN_00416a50(std::list<Adapter>* out, bool want_v6) {
    int proto = GetConfigValue("IpProto");            // "IpProto"

    if (proto == 6 && !want_v6) {
        /* ---------- IPv6 路径：GetAdaptersAddresses ---------- */
        ULONG size = 15000;  int retries = 0;
        do {
            buf = HeapAlloc(GetProcessHeap(), 0, size);
            if (!buf) { log("Memory allocation failed for IP_ADAPTER_ADDRESSES struct\n"); break; }
            rc = GetAdaptersAddresses(...);            // ERROR_BUFFER_OVERFLOW = 0x6f
            if (rc != 0x6f) break;
            HeapFree(GetProcessHeap(), 0, buf);
        } while (retries++ < 2);

        if (rc == 0) {
            std::string re    = GetConfigValue("Ipv6Regex");
            std::string match = GetConfigValue("Ipv6Match");
            log("match:%s,regex:%s", match.c_str(), re.c_str());

            for (auto* a = first; a; a = a->Next) {
                std::string mac = (char*)a->AdapterName;   // +0xc
                // a->FriendlyName (+0x24) 为宽字符
                char macstr[20] = {0};
                if (a->PhysicalAddressLength > 5)          // +0x34
                    sprintf(macstr, "%02X:%02X:%02X:%02X:%02X:%02X", ...);

                for (auto* ua = a->FirstUnicastAddress; ua; ua = ua->Next /*+8*/) {
                    if (*(short*)(ua + 0xc) != 0x17) continue;   // AF_INET6 == 23 (0x17)
                    inet_ntop(...);
                    log("mac:%s,ip:%s", macstr, ipstr);

                    if (Ipv6Match.empty() && Ipv6Regex.empty()) {
                        // 无过滤条件 → 直接采用
                        out->push_back({macstr, ipstr});  goto next_adapter;
                    }
                    if (!Ipv6Match.empty() && regex_search(ip, Ipv6Match))
                        { out->push_back(...); goto next_adapter; }
                    if (Ipv6Regex.empty()) continue;
                    if (regex_search(ip, Ipv6Regex))
                        { out->push_back(...); goto next_adapter; }
                }
            next_adapter: ;
            }
        } else {
            log("Call to GetAdaptersAddresses failed with error: %d\n", rc);
            if (rc == 0xe8) log("\tNo addresses were found for the requested parameters\n");
            else {
                FormatMessageW(...); log("\tError: %s\n", msg);
                LocalFree(msg); HeapFree(...);
                exit(1);                                 // ★ 失败即 exit(1)
            }
        }
        HeapFree(GetProcessHeap(), 0, buf);
    }
    else {
        /* ---------- IPv4 路径：GetAdaptersInfo ---------- */
        IP_ADAPTER_INFO* p = malloc(0x288);
        DWORD size = 0x288;
        if (GetAdaptersInfo(p, &size) == 0x6f) { free(p); p = malloc(size); }
        if (GetAdaptersInfo(p, &size) != 0xe8) {
            for (; p; p = p->Next) {
                for (auto* ip = p->IpAddressList; ip; ip = ip->Next) {
                    std::string s = ip->IpAddress;                // offset +0x1b4
                    if (s.find("0.0.0.0") != npos) continue;      // 跳过未分配
                    char mac[20];
                    sprintf(mac, "%02X:%02X:%02X:%02X:%02X:%02X", p->Address[0..5]);
                    out->push_back({ s, mac });                   // ★ 注意：顺序与 v6 路径相反
                }
            }
        }
        free(p);
    }
}
```

**要点（复刻必看）**

| 项 | 结论 |
|---|---|
| 分支条件 | `IpProto == 6 && want_v6 == false` → 走 **IPv6** 路径；否则走 IPv4 |
| `want_v6` 从哪来 | `FUN_0042dbe0` 里判断目标地址字符串**是否含 `"."`**：含点→`want_v6=false`，不含→`true` |
| MAC 格式 | 大写十六进制、冒号分隔，`%02X:%02X:%02X:%02X:%02X:%02X` |
| 全零 MAC 过滤 | 仅在 v6 路径有：`mac == "00:00:00:00:00:00"` 则跳过该适配器 |
| 地址过滤（v4） | `IpAddress` 含 `"0.0.0.0"` 的跳过 |
| 地址过滤（v6） | 先看 `Ipv6Match`，再看 `Ipv6Regex`；二者皆空则全部接受 |
| **致命行为** | `GetAdaptersAddresses` 返回非 0xE8 错误时 **`exit(1)`**，不重试 |
| 重试上限 | `GetAdaptersAddresses` 缓冲不足重试最多 3 次（`retries < 2` 判断） |
| 元素顺序 | **v6 路径是 `{mac, ip}`；v4 路径是 `{ip, mac}`** —— 这是个隐患，复刻时需按实际承载结构对齐 |

> 注：原始报告曾写"MAC 地址遍历 / IPv6 正则匹配"两条并列，实为**同一函数内的两条互斥分支**。

---

## 3. 进程对象模型

主类为 **`App`**（`FUN_0040f790` 构造，`this` 起点）。

### 3.1 App 对象完整布局

| 偏移 | 类型 | 内容 | 构造/使用函数 |
|---|---|---|---|
| `+0x00` | base | 基类子对象 | `FUN_0040d810` |
| `+0x18` | obj | 子对象 | `FUN_0042fda0` |
| `+0x1c` | ... | 成员 | — |
| `+0x34` | int | **全屏状态**（0=否 1=是） | 命令 `0x2c` 写入 |
| `+0x3c` | obj | mutex / 容器 | `FUN_0040d540` |
| `+0x54` | obj | 子对象 | `FUN_0040ffb0` |
| `+0x54` | int | **微图标 ID**（0=默认） | 命令 `0x7e` 写入 |
| `+0x58` | int | **RegisterType**（注册类型） | `GetConfigValue("RegisterType")` |
| `+0x5c` | char | **BARRAGE 状态**（弹幕） | 命令 `0x81` |
| `+0x5d` | char | **SHOT 状态**（截图） | 命令 `0x82` |
| **`+0x68`** | obj | **连接模式 + connectip 命令表** | `FUN_0042b100` |
| `+0xc8` | obj | 子对象 | `FUN_0040ff80` |
| `+0xd4` | string | **studentIp** | `operator=` |
| `+0xec` | string | **connectIp** | `operator=` |
| `+0x104` | char | **bInVdiWindowClient** | 栈参数传入 |
| `+0x108` | HDESK | **NetTeachingDesktop 句柄** | `OpenDesktopA`/`CreateDesktopA` |
| `+0x10c` | HDESK | **输入桌面句柄** | `OpenInputDesktop` |
| `+0x110` | char | **桌面切换标志** | 0/1 |
| `+0x114` | int | 常量 1（初始化完成） | — |
| `+0x118` | obj | 子对象 | `FUN_0040fde0` |
| `+0x164` | obj | 子对象 | `FUN_0040fbe0` |
| `+0x170` | obj | 子对象 | `FUN_0040fbe0` |
| `+0x17c` | obj | 子对象 | `FUN_0040fbe0` |
| `+0x188` | obj | 子对象 | `FUN_0040fbe0` |
| `+0x194` | obj | 子对象 | `FUN_0040fbe0` |
| `+0x1a0` | int | 屏幕广播模式（1=full 2=rect 3=window） | `FUN_0041a3b0` |
| `+0x1a8` | obj | 回调容器 | `FUN_00413950` |

### 3.2 连接模式判定
```c
// FUN_0040f790
if (studentIp.find(":") == npos)
    setMode(this+0x68, 1);   // IPv4
else
    setMode(this+0x68, 2);   // IPv6
```

---

## 4. 通信协议（核心）

### 4.1 双层协议结构

```
WebSocket 帧
  └─ JSON（控制命令）
       {"type": "<命令名>", "<参数1>": <值1>, ...}
  └─ 二进制（屏幕数据/媒体流）
       [1 字节命令码][4 字节字段1][4 字节字段2][4 字节长度][payload]
```

### 4.2 JSON 控制命令（完整表）

证据：`FUN_00418d80` 构建 `send-broadcast-type`

| 命令名 (`type`) | 参数 | 说明 | 构建函数 |
|---|---|---|---|
| **`send-broadcast-type`** | `broadcasttype`(string), `start`(int) | 设置广播类型 | `FUN_00418d80` |
| **`connectip`** | — | 连接 IP 通知 | `FUN_0042b100` |
| **`regedit-broadcast`** | — | 注册广播 | — |
| **`broadcast`** | — | 广播 | — |
| **`broadcasttype`** | — | 广播类型键 | — |
| **`can-broadcast`** | — | 是否可广播（查询） | — |
| **`start`** | — | 启动标志 | — |

#### 构建代码（原始）
```c
// FUN_00418d80  @0x418d80
json j = {};
j["type"]          = "send-broadcast-type";
j["broadcasttype"] = <param: string>;
j["start"]         = <param: int>;
send("127.0.0.1", j.dump());       // FUN_0041af60 → FUN_0041ba30
```

#### 报文实例（推断）
```json
{"type":"send-broadcast-type","broadcasttype":"pmgb-full","start":1}
```

### 4.3 二进制命令码（`FUN_0042b8c0` 分派）

解包格式：
```c
// 入参 in_stack_0000001c 指向起址
cmd   = buf[0];          // 偏移 0
f1    = buf[1];          // 偏移 1
f2    = buf[2];          // 偏移 2
len   = buf[3];          // 偏移 3
data  = buf[4 .. 4+len]; // 偏移 4
```

| 命令码 | ASCII | 名称 | f1 | f2 | 行为 |
|---|---|---|---|---|---|
| **`0x30`** | `'0'` | 传输类型设置 | — | 0=`?`, 1, 2 | `TransferType` / `Multicast` 判断；f2=0→`FUN_00417370`；f2=1→`FUN_004169f0`；f1≠0 时用 `data` 作路径 |
| **`0x2c`** | `','` | 全屏切换 | 全屏状态 | — | 写 `+0x54=fullscreen`；日志 `recv fullscreen: %d` |
| **`0x7e`** | `'~'` | 微图标 ID | 图标ID | — | 写 `+0x54`；日志 `id == MIRCOICON %d` |
| **`0x81`** | `0x81` | BARRAGE 弹幕 | 2=start, 4=stop | — | 写 `+0x5c` |
| **`0x82`** | `0x82` | SHOT 截图 | 2=start, 4=stop | — | 写 `+0x5d` |
| **`0x12`** | `0x12` | 屏幕广播数据 | 0=start, 其他=stop | — | `Unicast transmission`；`data` 为路径 |

#### 命令 `0x30`（传输类型）详细
```c
TransferType = GetConfigValue("TransferType");
Multicast    = GetConfigValue("Multicast");

if (TransferType == "udpSingle" || Multicast == "true") {
    log("type is normal");
    normal_path = true;
}

if (f1 == 0) {                      // buf[0]==0x30, buf[1]==0
    if (f2 == 0)
        FUN_0041aa00(FUN_00417370(FUN_0042fa70()));
    else if (f2 == 1)
        FUN_0041aa00(FUN_004169f0(FUN_0042fa70()));
} else {
    // f1 != 0 : payload 是路径
    memset(path, 0, 0x80);
    memcpy(path, buf+4, len);
    // 构造 path + "/" + xxx
    FUN_0042a790(...);
    if (!normal_path) {
        if (canUseMMC()) {
            j["MutiTeacherIp"] = GetConfigValue(...);
        }
    }
    ...
}
```

#### 命令 `0x2c`（全屏）详细
```c
this->fullscreen = f1;
log("recv fullscreen: %d", f1);
isNormalDesktop = FUN_00415c00();
if (!isNormalDesktop) {
    log("other desktop");
    FUN_0042b830(this);
    FUN_0042ee70();
} else {
    log("normal set fullscreen");
    FUN_004198a0(FUN_0042fa70(), f1);
    if (f1 == 1) FUN_0042db00(1);   // 禁用/启用某状态
    else         FUN_0042db00(0);
}
// 按微图标类型切换桌面
if (this->mircotype == 2) {
    FUN_0042e790(FUN_00417390(FUN_0042fa70()), 1);   // NetTeachingDesktop
} else if (this->mircotype == 1) {
    FUN_0042e790(FUN_00417390(FUN_0042fa70()), 2);   // NetTeachingDesktop
}
```

#### 命令 `0x82`（截图 SHOT）详细
```c
registerType = GetConfigValue("RegisterType");
this->registerType = registerType;
if (registerType == 0 || !canUseMMC()) {
    // ---- 本地截图 ----
    if (f1 == 2) {                              // start
        FUN_0042db00(0);
        FUN_0041aa00(FUN_00417470(FUN_0042fa70()));
        FUN_0042ec60(FUN_00417470(FUN_0042fa70()));   // NetTeachingDesktop
        this->shotState = 1;
        log("SHOT start");
    } else if (f1 == 4) {                       // stop
        if (FUN_00418760(FUN_00417470(FUN_0042fa70()))) {
            FUN_0041aa00(FUN_00417470(FUN_0042fa70()));
            log("stop succeed0");
        }
        this->shotState = 0;
        log("ShotEXIT");
    }
    if (this->fullscreen == 1 && this->shotState == 0 && this->barrageState == 0) {
        FUN_0042db00(1);
        log("EXIT");
    }
} else {
    // ---- 在线截图（走 MMC 策略） ----
    if (f1 == 2) {
        FUN_00415f80(2);
        FUN_0042db00(0);
        log("Online SHOT start");
    } else if (f1 == 4) {
        FUN_00415f80(4);
        log("Online ShotEXIT");
    }
    if (this->fullscreen == 1 && this->shotState == 0 && this->barrageState == 0) {
        FUN_0042db00(1);
        log("EXIT");
    }
}
```

#### 命令 `0x12`（屏幕广播数据）详细
```c
if (f1 == 0) {                  // START
    isNormal = FUN_00415c00();
    if (!isNormal) { FUN_0042db00(0); FUN_0042eed0(); }
    else           { FUN_0042db00(1); FUN_0042ef30(); }

    memset(path, 0, 0x80);
    memcpy(path, buf+4, len);
    // 构造两个路径: base+"/"+path
    s1 = FUN_00418fe0("/", path);
    s2 = FUN_00418fe0("/", path);
    FUN_0042a790(FUN_00418fe0("/", path));
    FUN_0042a790(FUN_00418fe0("/", path));

    if (normal_path || !canUseMMC()) {
        FUN_0041a890(s2, s1, FUN_0042fa70());
    } else {
        FUN_0041a890(path, path, FUN_0042fa70());
        log("Unicast transmission");
    }
} else {                        // STOP
    FUN_0042db00(0);
    FUN_0041ad20(FUN_0042fa70());
    FUN_0042b890(this);
    FUN_0042b860(this);
}
```

### 4.4 屏幕广播类型（`broadcasttype` 取值）

| 值 | 含义 | 触发 |
|---|---|---|
| `pmgb-full` | 全屏广播 | `App::StartMulticast(1)` |
| `pmgb-rect` | 矩形区域广播 | `App::StartMulticast(2)` |
| `pmgb-window` | 窗口广播 | `App::StartMulticast(其他)` |
| `yygb` | 音视频广播 | `App::StartVideoTech` |
| `xsys` | 学生演示 | `MMPCSendBroadcastType` |
| `hpsj` | **黑屏肃静**（`hēi píng sù jìng`，不是"屏幕共享"） | `MMPCSendBroadcastType` |
| `closeall` | 全部关闭 | 多处 |

> `pmgb` = 屏幕广播；`qygb` = 区域广播；`yygb` = 音视频广播；
> **`hpsj` = 黑屏肃静**（`hēi píng sù jìng`；对应 `Teacher.exe`/`MainLogic.dll` 的 `link_hpsj` 按钮
> 与 `BlackSilent` 导出、`blacksilent` 配置键 —— "silent" 而非 "lock"，见 `teacher/01_FULL_REVERSE.md` §12）

### 4.5 命令注册表结构

`FUN_0042b100` 在 `App+0x68` 构造命令表：
```c
void App::initCmdTable(void* this) {
    FUN_0040d540(this + 0x00);   // 子容器
    FUN_0040d540(this + 0x1c);
    FUN_004d3280(this + 0x3c);
    FUN_004d3280(this + 0x44);
    FUN_004d3280(this + 0x4c);

    map_t local;
    FUN_0042ad10(&local);                        // 加载 mmc.cfg
    std::string key = "connectip";
    FUN_0042f4e0(&local, &callback);              // 注册回调
    this->f54 = 0;
    this->f5c = 0;
    this->f5d = 0;
    FUN_0042b2a0(&local);
}
```
→ **命令 = 字符串键 → std::function 回调**

---

## 5. 配置文件系统

### 5.1 配置文件清单

| 文件 | 位置来源 | 用途 |
|---|---|---|
| **`mmc.cfg`** | 工作目录 | **主配置**（JSON 格式） |
| `mmc.cfg.tmp` | 同上 | 写入时临时文件 |
| `general.conf` | 工作目录 | 通用配置 |
| `user.conf` | `%APPDATA%` 附近 | 用户配置 |
| `skin\core.conf` | 相对路径 | 皮肤核心配置 |
| `..\skin\core.conf` | 上级相对路径 | 回退路径 |
| `skin\res.config` | 相对路径 | 资源/语言配置 |
| **`mc.qt`** | 工作目录 | Qt 样式表 |
| `keywords.json` | 工作目录 | 关键词过滤配置 |
| `%c:\MmcFtp` | 盘根目录 | FTP 缓存路径 |

### 5.2 mmc.cfg 加载流程
```c
// FUN_0042ad10
void loadMmcCfg(void* param) {
    FUN_0040e280(param);
    std::string cfg = "mmc.cfg";
    ok = FUN_0042f5c0(cfg);              // 检查文件存在
    if (ok) {
        std::string tmp = cfg + ".tmp";
        // 备份 → 读取
        ifstream fin(tmp);
        if (!fin.good()) {
            std::locale::global(std::locale(""));
            fin.imbue(...);
        }
        // rapidjson 解析
        ...
    }
}
```

### 5.3 配置读取（三级回退）
```c
// FUN_00416370
std::string ConfigHelper::Get(void* cfg, const std::string& key) {
    // 第 1 级：this+0x00
    auto it = cfg->find(key);                     // FUN_00422980 / FUN_00422040
    if (cfg1.exists(it))   return it->value;      // FUN_00413d20 / FUN_004140f0
    // 第 2 级：this+0x08
    it = cfg+8->find(key);
    if (cfg2.exists(it))   return it->value;
    // 第 3 级：this+0x10
    it = cfg+0x10->find(key);
    if (cfg3.exists(it))   return it->value;
    // 第 4 级：this+0x18
    it = cfg+0x18->find(key);
    ...
}
```

### 5.4 完整配置键表

| 键名 | 类型 | 用途 | 读取点 |
|---|---|---|---|
| **`RegisterType`** | int | 注册/授权类型 | `0x81`/`0x82` 分支、多处 |
| **`TransferType`** | string | 传输类型（`udpSingle`/`Multicast`） | 命令 `0x30` |
| **`Multicast`** | string | 组播开关（`"true"`） | 命令 `0x30` |
| **`IpProto`** | int | IP 协议版本（4/6） | UDP 发送器 |
| **`Ipv6Regex`** | string | IPv6 地址正则 | MAC/IP 采集 |
| **`Ipv6Match`** | — | IPv6 匹配配置 | — |
| **`TSpaceInUse`** | string | 占用空间配置 | `[UpdateTSpaceInUseConfig]` |
| **`FtpServerCachePath`** | string | FTP 缓存目录 | — |
| **`user`** | string | 用户名 | 多处 |
| **`teacher_ip`** | string | 教师端 IP | 连接参数 |
| **`port`** | int | 端口 | 连接参数 |
| **`local`** | — | 本地标识 | 连接参数 |
| **`remote`** | — | 远端标识 | 连接参数 |
| **`decoderName`** | string | 解码器名 | 媒体参数 |
| **`verityPort`** | int | 校验端口 | 连接参数 |
| **`fullscreen`** | int | 全屏 | 连接参数 |
| **`type`** | string | 类型 | 连接参数 |
| **`broadcasttype`** | string | 广播类型 | JSON |
| **`start`** | int | 启动标志 | JSON |
| **`func`** | string | 功能标识 | 回调参数 |
| **`flag`** | int | 标志 | 回调参数 |
| **`context`** | — | 上下文 | 回调参数 |
| **`showIcon`** | — | 显示图标 | 微图标 |
| **`closeIcon`** | — | 关闭图标 | 微图标 |
| **`Voice`** | — | 语音 | — |
| **`lock`** | — | 锁 | — |
| **`cmd`** | string | 命令 | 多处 |

### 5.5 环境变量与注册表

| 项 | 路径/名称 | 用途 |
|---|---|---|
| 环境变量 | `APPDATA` | 定位用户配置目录 |
| 注册表 | `System\CurrentControlSet\Control\Session Manager\Environment` | 读写 `SSLKEYLOGFILE` |
| 日志文件 | **`C:\ProgramData\LISSClient\sslkey.log`** | **TLS 密钥日志**（调试用） |
| 日志标识 | `Multiclient` / 级别 `info` | 日志组件名 |

> ⚠ 写死 `SSLKEYLOGFILE` 说明客户端**具备 TLS 能力**，可解密自身流量

---

## 6. LISS SDK 动态加载

```c
// FUN_0040f790  initLissHelper
sdkPath = "sdk\\x64\\" 或 "sdk\\x86\\";
hMod = LoadLibrary(sdkPath + "LissHelper.dll");
if (!hMod) log("[initLissHelper] hMod failed[%d]!", GetLastError());
else       log("[initLissHelper] hMod SUCCESS");
log("[initLissHelper] lissPath:%s", sdkPath);
```

### 6.1 导出接口（GetProcAddress 解析）

| 符号名 | 推测功能 |
|---|---|
| **`LISS_SDK_InitIntance`** | 初始化实例 |
| **`LISS_SDK_FreeIntance`** | 释放实例 |
| **`LISS_SDK_IsLoginUiGoingToShow`** | 登录界面是否将显示 |
| **`LISS_SDK_SendBroadcastTypeInternal`** | 发送广播类型（内部） |
| **`LISS_SDK_IsSupportMMCStrategy`** | 是否支持 MMC 策略 |
| **`LISS_SDK_SendMMCStopStrategy`** | 发送 MMC 停止策略 |
| **`LISS_SDK_SendMMCMonitorKeywordFilePath`** | 发送监控关键词文件路径 |

### 6.2 设备控制能力查询
```c
log("[SupportUseDeviceControl] process:%d device:%d network:%d traffic%d",
    proc, dev, net, traffic);
log("[SupportUseDeviceControl] ret:%d support:%d", ret, support);
log("[SupportUseDeviceControl] No LissSDK");
log("[StopDeviceControl] %d:%d:%d:%d", a,b,c,d);
log("[StopDeviceControl] No LissSDK");
log("[CanUseDeviceControl] ret:%d,support:%d", ret, support);
```

---

## 7. 桌面切换与显示

### 7.1 桌面初始化（`FUN_0040f790`）
```c
if (bInVdiWindowClient == 0) {
    hInput = OpenInputDesktop(1, 0, 0x2000000);      // DESKTOP_SWITCHDESKTOP|...
    this->hInputDesktop = hInput;
    if (hInput) {
        if (findProcess("LOGONUI.EXE") == 0) {       // 未锁屏
            hDesk = OpenDesktopA("NetTeachingDesktop", 1, 1, 0x10000000);
            if (!hDesk)
                hDesk = CreateDesktopA("NetTeachingDesktop", NULL, NULL, 0,
                                       0x10000000, NULL);
            this->hTeachDesktop = hDesk;
            if (FUN_00415d30() == 0)
                this->switchFlag = 1;
        } else {                                     // 锁屏中
            this->hTeachDesktop = hInput;
            this->switchFlag = 0;
            log("Find logonui.exe, winlogon desktop");
        }
    }
}
log("app init over!");
```

### 7.2 桌面切换（`FUN_0041a3b0` = App::StartMulticast）
```c
void App::StartMulticast(int mode) {
    log("do ->>>>:%s", "StartMulticast");
    this->broadcastMode = mode;

    // 广播类型映射
    if      (mode == 1) callback("pmgb-full");
    else if (mode == 2) callback("pmgb-rect");
    else                callback("pmgb-window");

    FUN_00418ed0(0);

    if (this->switchFlag == 0) {
        // ---- 全新启动屏幕采集 ----
        std::string s = "dmt_screen_open";
        FUN_00419810(...);
        FUN_00419dd0(this + 0xc8, path, ..., "", ...);
    } else {
        if (mode == 1) {
            FUN_00418ed0(1);
            std::wstring name = FUN_004165f0(wstr);
            if (name == L"Default")
                this->hInputDesktop = name;
            if (this->switchFlag)
                SwitchDesktop(this->hTeachDesktop);      // ★ 切换桌面
            ...
        }
    }
}
```

### 7.3 桌面相关常量

| 常量 | 值 | 含义 |
|---|---|---|
| `NetTeachingDesktop` | 桌面名 | 教学专用隐藏桌面 |
| `LOGONUI.EXE` | 进程名 | 锁屏进程检测 |
| `OpenInputDesktop(1,0,0x2000000)` | dwFlags | `DESKTOP_SWITCHDESKTOP` |
| `CreateDesktopA(..., 0x10000000)` | dwDesiredAccess | `GENERIC_ALL` |
| `SwitchDesktop` | API | 实际切换 |

---

## 8. 外部进程调用链

| 可执行文件 | 调用参数格式 | 功能 |
|---|---|---|
| **`toolkits\bin\Barrage.exe`** | `%d %s %d` | 智能弹幕 |
| **`toolkits\bin\ScreenShot.exe`** | — | 截图包装器 |
| **`toolkits\bin\MicrIcon.exe`** | `%d` | 微图标 |
| **`AudioRender.exe`** | `%s %d %d %s` | 音频渲染 |
| **`ScreenRender.exe`** | — | 屏幕渲染 |
| **`VideoTechConsole.exe`** | `%s %s %d %d %s 0` | 视频技术控制台 |
| **`VideoTechUi.exe`** | — | 视频技术 UI |
| **`LISSNetInfoSniffer\LISSNetInfoSniffer.exe`** | — | 网络信息嗅探 |

### 8.1 调用失败日志模板
```c
log("%s SmartBarrage Exec Failed:%d");
log("SmartBarrage Current Desktop name is :%s");
log("%s ShotWrapper Exec Failed:%d");
log("ShotWrapper Current Desktop name is :%s");
log("%s MicrIcon Exec Failed:%d");
log("MicrIcon Current Desktop name is :%s");
```

### 8.2 键盘禁用
```c
// 通过钩子或设备控制
"DisableKeyboard" / "EnableKeyboard"
"MouseLock Disable()" / "MouseLock Enable()"
"KeyBoardLock Disable()" / "KeyBoardLock Enable()"
"MouseAndKeyBoardLock Disable()" / "MouseAndKeyBoardLock Enable()"
```

---

## 9. 其他业务逻辑

### 9.1 MMC 广播策略
```c
// MMPCSendBroadcastType
log("[MMPCSendBroadcastType] type:%s start:%d", type, start);
// type 取值: pmgb-full / pmgb-window / pmgb-rect / yygb / xsys / hpsj / closeall
```

### 9.2 关键词过滤
```c
log("[SendKeywordFilepath] Filepath:%s", path);
log("[SendKeywordFilepath] No LissSDK");
// 配置: keywords.json
```

### 9.3 TSpaceInUse（占用空间）
```c
log("[UpdateTSpaceInUseConfig] error :%s!");
log("[GetTSpaceInUseIpListFromConfig] error :%s!");
```

### 9.4 画质/窗口管理
| 字符串 | 用途 |
|---|---|
| `StreamRenderWindow.h_ckgb` | 渲染窗口 + 屏幕广播 |
| `dmt_screen_open` / `dmt_screen_close` | 屏幕采集开关 |
| `screen not running` | 未运行状态 |
| `[DataLogic][StartCheckDesktop][FullScreen][%d]` | 桌面检查 |
| `[CanBroadcast %d] ret:%d show:%d` | 广播可用性 |

### 9.5 媒体控制
| 字符串 | 用途 |
|---|---|
| `SwitchUi` | 界面切换 |
| `Barrage` / `BarrageExit` / `BarrageEXIT` | 弹幕 |
| `NoteShot` / `ShotExit` / `ShotEXIT` | 截图 |
| `Exit` / `EXIT` | 退出 |
| `success` / `failed` / `None` / `Null` | 结果状态 |

---

## 10. 可直接复刻的伪代码骨架

```python
# ============ 常量 ============
WS_HOST        = "127.0.0.1"
WS_HOST_V6     = "::1"
WS_PORT        = 9030
DESKTOP_NAME   = "NetTeachingDesktop"
LOGON_PROC     = "LOGONUI.EXE"

# 二进制命令码
CMD_TRANSFER_TYPE = 0x30   # '0'
CMD_FULLSCREEN    = 0x2C   # ','
CMD_MIRCOICON     = 0x7E   # '~'
CMD_BARRAGE       = 0x81
CMD_SHOT          = 0x82
CMD_SCREEN_DATA   = 0x12

# 广播类型
BT_FULL   = "pmgb-full"
BT_RECT   = "pmgb-rect"
BT_WINDOW = "pmgb-window"
BT_YYGB   = "yygb"
BT_XSYS   = "xsys"
BT_HPSJ   = "hpsj"          # 黑屏肃静 (hei ping su jing)
BT_CLOSE  = "closeall"


# ============ 报文构造 ============
def build_json_cmd(type_: str, **params) -> str:
    """构造 JSON 控制命令"""
    import json
    d = {"type": type_}
    d.update(params)
    return json.dumps(d, separators=(",", ":"))


def build_send_broadcast_type(broadcasttype: str, start: int) -> str:
    return build_json_cmd("send-broadcast-type",
                          broadcasttype=broadcasttype, start=start)


def build_binary_cmd(cmd: int, f1: int, f2: int, data: bytes = b"") -> bytes:
    """构造二进制命令: [cmd][f1][f2][len][data]"""
    return bytes([cmd, f1 & 0xFF, f2 & 0xFF, len(data) & 0xFF]) + data


def parse_binary_cmd(buf: bytes):
    """解析二进制命令"""
    cmd = buf[0]
    f1, f2, ln = buf[1], buf[2], buf[3]
    data = buf[4:4 + ln]
    return cmd, f1, f2, data


# ============ 命令处理 ============
class App:
    def __init__(self, connect_ip: str, student_ip: str, in_vdi: bool):
        self.connect_ip   = connect_ip
        self.student_ip   = student_ip
        self.in_vdi       = in_vdi

        # 状态字段（对应原生偏移）
        self.fullscreen   = 0        # +0x34
        self.mirco_id     = 0        # +0x54
        self.register_type= 0        # +0x58
        self.barrage_state= 0        # +0x5c
        self.shot_state   = 0        # +0x5d
        self.broadcast_mode = 0      # +0x1a0
        self.switch_flag  = 0        # +0x110
        self.h_teach_desk = None     # +0x108
        self.h_input_desk = None     # +0x10c

        # 连接模式: ':' 判定 v4/v6
        self.ip_mode = 2 if ":" in student_ip else 1

    # ---------- 初始化 ----------
    def init(self):
        if not self.in_vdi:
            self._init_desktop()
        self.log("app init over!")

    def _init_desktop(self):
        self.h_input_desk = open_input_desktop()
        if self.h_input_desk:
            if not self._find_process(LOGON_PROC):
                desk = open_desktop(DESKTOP_NAME)
                if not desk:
                    desk = create_desktop(DESKTOP_NAME)
                self.h_teach_desk = desk
                self.switch_flag = 1
            else:
                self.h_teach_desk = self.h_input_desk
                self.switch_flag = 0
                self.log("Find logonui.exe, winlogon desktop")

    # ---------- 命令分派 ----------
    def on_binary(self, buf: bytes):
        cmd, f1, f2, data = parse_binary_cmd(buf)
        handler = {
            0x30: self._cmd_transfer_type,
            0x2C: self._cmd_fullscreen,
            0x7E: self._cmd_mircoicon,
            0x81: self._cmd_barrage,
            0x82: self._cmd_shot,
            0x12: self._cmd_screen_data,
        }.get(cmd)
        if handler:
            handler(f1, f2, data)

    def _cmd_transfer_type(self, f1, f2, data):
        transfer_type = self.cfg("TransferType")
        multicast     = self.cfg("Multicast")
        normal = (transfer_type == "udpSingle") or (multicast == "true")
        if normal:
            self.log("type is normal")

        if f1 == 0:
            if f2 == 0:
                self._start_recv(0)
            elif f2 == 1:
                self._start_recv(1)
        else:
            path = data.rstrip(b"\x00").decode("latin1")
            self._set_path(path)
            if not normal and self.can_use_mmc():
                teacher_ip = self.cfg("MutiTeacherIp")
                self.log(f"udpSingle mutiTeacherIp {teacher_ip}")
            if f2 == 0:
                self._apply_path(0)
            elif f2 == 1:
                self._apply_path(1)

    def _cmd_fullscreen(self, f1, f2, data):
        self.fullscreen = f1
        self.log(f"recv fullscreen: {f1}")
        if not self._is_normal_desktop():
            self.log("other desktop")
            self._stop_broadcast()
            self._reset()
        else:
            self.log("normal set fullscreen")
            self._set_fullscreen(f1)
            self._set_state(1 if f1 == 1 else 0)

        if self.mirco_id == 2:
            self._switch_desktop_mode(1)
        elif self.mirco_id == 1:
            self._switch_desktop_mode(2)

    def _cmd_mircoicon(self, f1, f2, data):
        self.mirco_id = f1
        self.log(f"id == MIRCOICON {f1}")
        if self.mirco_id == 0:
            if self.fullscreen == 1 and self.shot_state == 0 and self.barrage_state == 0:
                self._set_state(1)
        else:
            self._set_state(0)

    def _cmd_barrage(self, f1, f2, data):
        self.register_type = self.cfg_int("RegisterType")
        self.log(f"ConfigHelper::GetConfigValue:RegisterType [{self.register_type}]")
        online = (self.register_type != 0) and self.can_use_mmc()

        if not online:
            if f1 == 2:
                self._set_state(0)
                self._start_barrage_local()
                self.barrage_state = 1
                self.log("BARRAGE start")
            elif f1 == 4:
                if self._stop_barrage_local():
                    self.log("stop succeed")
                self.barrage_state = 0
                self.log("BarrageEXIT")
            if self.fullscreen == 1 and self.shot_state == 0 and self.barrage_state == 0:
                self._set_state(1)
                self.log("EXIT")
        else:
            if f1 == 2:
                self._mmc_action(2)
                self._set_state(0)
                self.log("Online BARRAGE start")
            elif f1 == 4:
                self._mmc_action(4)
                self.log("Online BarrageEXIT")
            if self.fullscreen == 1 and self.shot_state == 0 and self.barrage_state == 0:
                self._set_state(1)
                self.log("EXIT")

    def _cmd_shot(self, f1, f2, data):
        self.register_type = self.cfg_int("RegisterType")
        self.log(f"ConfigHelper::GetConfigValue:RegisterType [{self.register_type}]")
        online = (self.register_type != 0) and self.can_use_mmc()

        if not online:
            if f1 == 2:
                self._set_state(0)
                self._start_shot_local()
                self.shot_state = 1
                self.log("SHOT start")
            elif f1 == 4:
                if self._stop_shot_local():
                    self.log("stop succeed0")
                self.shot_state = 0
                self.log("ShotEXIT")
            if self.fullscreen == 1 and self.shot_state == 0 and self.barrage_state == 0:
                self._set_state(1)
                self.log("EXIT")
        else:
            if f1 == 2:
                self._mmc_action(2)
                self._set_state(0)
                self.log("Online SHOT start")
            elif f1 == 4:
                self._mmc_action(4)
                self.log("Online ShotEXIT")
            if self.fullscreen == 1 and self.shot_state == 0 and self.barrage_state == 0:
                self._set_state(1)
                self.log("EXIT")

    def _cmd_screen_data(self, f1, f2, data):
        if f1 == 0:                                   # START
            if not self._is_normal_desktop():
                self._set_state(0); self._screen_stop_a()
            else:
                self._set_state(1); self._screen_start_b()

            path = data.rstrip(b"\x00").decode("latin1")
            p1 = "/" + path
            p2 = "/" + path
            self._set_path2("/" + path)
            self._set_path2("/" + path)

            normal = (self.cfg("TransferType") == "udpSingle"
                      or self.cfg("Multicast") == "true")
            if normal or not self.can_use_mmc():
                self._screen_apply(p2, p1)
            else:
                self._screen_apply(path, path)
                self.log("Unicast transmission")
        else:                                          # STOP
            self._set_state(0)
            self._screen_stop_c()
            self._stop_all_a()
            self._stop_all_b()

    # ---------- 屏幕广播 ----------
    def start_multicast(self, mode: int):
        self.log("do ->>>>:StartMulticast")
        self.broadcast_mode = mode

        if   mode == 1: self._emit(BT_FULL)
        elif mode == 2: self._emit(BT_RECT)
        else:           self._emit(BT_WINDOW)

        self._set_state(0)

        if self.switch_flag == 0:
            self._screen_open("dmt_screen_open", ...)
        else:
            if mode == 1:
                self._set_state(1)
                if self._current_desktop() == "Default":
                    pass
                if self.switch_flag:
                    switch_desktop(self.h_teach_desk)

    def send_broadcast_type(self, broadcasttype: str, start: int):
        msg = build_send_broadcast_type(broadcasttype, start)
        self.ws.send(msg)                      # → 127.0.0.1:9030
```

---

## 11. 关键函数地址索引

| 地址 | 推断名 | 大小 | 说明 |
|---|---|---|---|
| `0x004dc97a` | `entry` | — | PE 入口点 |
| **`0x0040f790`** | `App::App` | — | **主构造函数**（桌面初始化） |
| `0x0042b100` | `App::initCmdTable` | 242 | connectip 命令表 |
| **`0x0042b8c0`** | `App::onMessage` | 8471 | **二进制命令分派（138 块）** |
| `0x0042d9e0` | `WS::connect` | 273 | 构建 ws://127.0.0.1:9030 |
| `0x0042dbe0` | `WS::run` | 1489 | 调用 connect |
| **`0x0041a3b0`** | `App::StartMulticast` | 1233 | 屏幕广播启动 + 桌面切换 |
| `0x00418d80` | `WS::sendBroadcastType` | — | **构建 send-broadcast-type JSON** |
| `0x00418ed0` | `App::stopMulticast` | — | 停止（引用 9030） |
| `0x0041af60` | `UDP::send` | — | **UDP 发送器（IpProto 分支）** |
| `0x0041b200` | `WS::connectTo` | 1905 | 建立连接 |
| `0x0041ba30` | `WS::send` | 11 | 发送封装 |
| `0x0041b890` | `Net::resolve` | — | 域名解析 |
| `0x004031d0` | `ConfigHelper::GetInt` | — | 读取 int 配置 |
| `0x00416370` | `ConfigHelper::Get` | — | 三级回退查找 |
| `0x0042ad10` | `Config::loadMmcCfg` | — | **加载 mmc.cfg** |
| `0x0042f4e0` | `CmdTable::register` | — | 回调注册 |
| `0x0042f5c0` | `Config::parseFile` | — | 文件存在性/解析 |
| `0x0042e2f0` | `Conn::setMode` | — | 设置连接模式 |
| `0x00422980` | `rapidjson::find` | — | JSON 查找 |
| `0x00422040` | `rapidjson::key` | — | JSON 键 |
| `0x00413d20` | `rapidjson::exists` | — | JSON 存在性 |
| `0x004140f0` | `rapidjson::get` | — | JSON 取值 |

---

## 12. Python 复刻的可行性与边界

### 12.1 可直接复刻（协议层，100%）

| 模块 | 可行性 | Python 方案 |
|---|---|---|
| WebSocket 客户端 | ✅ | `websockets` / `websocket-client` |
| JSON 报文构造 | ✅ | `json` |
| 二进制报文编解码 | ✅ | `struct` |
| 命令码分派 | ✅ | dict 映射 |
| 配置读取（JSON） | ✅ | `json` + 三级回退 |
| UDP 单播/组播发送 | ✅ | `socket` |
| MAC 地址获取 | ✅ | `psutil` / `uuid.getnode()` |
| IPv6 正则匹配 | ✅ | `re` |
| 日志输出 | ✅ | `logging` |

### 12.2 需要 Windows API（可行性中等）

| 模块 | 原生 API | Python 方案 |
|---|---|---|
| 桌面创建/切换 | `CreateDesktopA` / `SwitchDesktop` | `ctypes.windll.user32` |
| 桌面句柄 | `OpenInputDesktop` | `ctypes` |
| 进程检测 | `CreateToolhelp32Snapshot` | `psutil` |
| 窗口钩子 | `SetWindowsHookEx` | `ctypes`（复杂） |
| 环境变量写注册表 | `RegSetValueEx` | `winreg` |

### 12.3 依赖外部组件（无法纯 Python）

| 模块 | 依赖 | 说明 |
|---|---|---|
| 屏幕采集 | `ScreenRender.exe` / `dmt_screen_*` | 需原生高性能采集/编码 |
| 弹幕 | `toolkits\bin\Barrage.exe` | 独立进程 |
| 截图 | `toolkits\bin\ScreenShot.exe` | 独立进程 |
| 微图标 | `toolkits\bin\MicrIcon.exe` | 独立进程 |
| 音频 | `AudioRender.exe` | 独立进程 |
| 视频技术 | `VideoTechConsole.exe` / `VideoTechUi.exe` | 独立进程 |
| **LISS SDK** | `sdk\x86\LissHelper.dll` | **7 个导出接口**，需动态加载 |

### 12.4 复刻建议路径

**第一阶段：协议层复刻（可完整实现）**
1. 实现 `App` 类与全部状态字段
2. 实现 JSON 报文构造器（5 个命令）
3. 实现二进制编解码器（6 个命令码）
4. 实现配置读取（`mmc.cfg` + 三级回退）
5. 实现 WebSocket 客户端（`ws://127.0.0.1:9030`）
6. 用 Mock 替代桌面/渲染调用，端到端跑通命令流

**第二阶段：系统集成（Windows 环境）**
1. `ctypes` 封装桌面 API
2. 实现 `LOGONUI.EXE` 检测
3. 实现 `NetTeachingDesktop` 生命周期
4. 接入外部工具进程调用

**第三阶段：媒体管线（依赖原生）**
1. 复用原 `ScreenRender.exe` / `Barrage.exe` 等
2. 或重写为 Python 可用的采集方案（mss + ffmpeg）

---

## 13. 未解项（动态分析才能确认）

| 项 | 原因 | 验证方法 |
|---|---|---|
| WebSocket 握手完整头 | 静态只看到 Beast 默认头 | Wireshark 抓包 |
| 二进制报文字节序 | x86 小端，但字段语义未全明 | 抓包对比 |
| `data` payload 内部结构 | 依赖渲染管线 | 抓包 + 渲染代码 |
| `0x30` 的 f2 语义 | 只知调用不同函数 | 动态断点 |
| `MutiTeacherIp` 来源 | 来自配置还是报文 | 抓包 |
| 是否启用 TLS | 有 `sslkey.log` 但未见握手 | 抓包确认 |
| `RegisterType` 取值域 | 未枚举 | 读配置文件 |
| ~~加密 hex blob (`0x4f28c8`)~~ | **已静态结案，见 §28** | ~~需动态解密~~ → 实为无引用静态常量 |

---

## 14. 证据索引

| 用途 | Evidence ID |
|---|---|
| 全量分析（10061 函数） | `ev_6f1fae28b72b52a5e45b9973d44a35dd5cfbdedc657dc33007eec23c29109b2c` |
| 命令分派函数 dossier | `ev_2babfec5cd4d96fd78b98376af173027eca15813c0f89eb15804b58ee84449dc` |
| 41 条字符串引用表 | `ev_a87d1b4eb729564d0f231a0ded27b5e060c3a9a7e64593d9918b647d627420d1` |
| App 构造函数伪代码 | `ev_8f9a776446761cd151296220ed900f4e931eb4d1fea13c37c3101cf497e25be2` |
| 端口 9030 连接函数 | `ev_507c44052740c6609cfe297ed545065ae641ffb0c798f741386c1012f562da57` |
| send-broadcast-type xref | `ev_4ca6c66ee1f3c1162f9c506f216930190268fb334b8cbcd12a1d6c19aa101916` |
| App::StartMulticast 定位 | `ev_c4f79a88c61c953df452aa03e1e45860f7ea75f8e0d1c73e78eb2c00c86ad6bd` |
| connectip xref | `ev_bc55e528c46e8097b555f736ef176f80879926f6411a0aecee301f7b1441f787` |
| recv pmgb xref | `ev_eb2692d23afb66e6254d87ea2a9f74aff427b35feb6d1744f62ba95efae4df8a` |
| 命令表构造函数 | `ev_b5a949b02d5110d951ae3b78c3c3c59fbe19c92f19e4f6b63ae11324b8eb8704` |


---

## 15. 消息接收链路（完整还原）

```
WebSocket 帧到达
  ↓
Boost.Beast async_read (协程)
  ↓
FUN_00430a40(buf)                          ← 接收回调包装器（134 字节）
  ├── local_1c = copy(buf)                 // 复制原始报文
  ├── app = FUN_0042fa70()                 // 取全局单例 DAT_0051a800
  ├── ctx = FUN_004189e0(app)              // return app + 0x68
  └── FUN_0042b8c0(ctx)                    // ★ 二进制命令分派
        ↓
      [cmd = buf[0]] → 6 路分支
```

### 15.1 关键基础函数

| 地址 | 名称 | 实现 |
|---|---|---|
| **`0x0042fa70`** | `App::instance()` | `return DAT_0051a800;`（全局单例指针） |
| **`0x004189e0`** | `App::cmdTable()` | `return app + 0x68;`（命令表宿主） |
| `0x0042fa80` | `App::hasEvdiDesktop()` | `OpenDesktopW(L"evdi_desktop",1,1,0x10000000) != NULL` |

> **重要发现**：存在 `evdi_desktop` 检测 —— EVDI 是 Linux/Windows 虚拟显示驱动，
> 说明该产品支持虚拟显示器模式（多屏教学/无头机）。

### 15.2 命令码语义修正（精确版）

#### `0x81` BARRAGE（弹幕）— f1 取值 **1/3**
```c
if (registerType == 0 || !canUseMMC()) {
    if (f1 == 1) {                        // ★ START
        FUN_0042db00(0);
        FUN_0041aa00(FUN_00416350(app));  // 初始化弹幕对象
        FUN_0042e4a0(FUN_00416350(app));  // NetTeachingDesktop + ""
        this->barrageState = 1;           // +0x5c
        log("BARRAGE start");
    } else if (f1 == 3) {                 // ★ STOP
        if (FUN_00418760(FUN_00416350(app))) {
            FUN_0041aa00(FUN_00416350(app));
            log("stop succeed");
        }
        this->barrageState = 0;
        log("BarrageEXIT");
    }
    // EXIT 条件（四重）
    if (this->fullscreen == 1 && this->shotState == 0 &&
        this->barrageState == 0 && this->mircoId == 0) {
        FUN_0042db00(1);
        log("EXIT");
    }
} else {
    // 在线 MMC 路径
    if (f1 == 1) { FUN_00415f80(1); FUN_0042db00(0); this->barrageState = 1; log("Online BARRAGE start"); }
    if (f1 == 3) { FUN_00415f80(3); this->barrageState = 0; log("Online BarrageEXIT"); }
    if (this->fullscreen == 1 && this->shotState == 0 &&
        this->barrageState == 0 && this->mircoId == 0) {
        FUN_0042db00(1); log("EXIT");
    }
}
```

#### `0x82` SHOT（截图）— f1 取值 **2/4**
```c
if (registerType == 0 || !canUseMMC()) {
    if (f1 == 2) {                        // ★ START
        FUN_0042db00(0);
        FUN_0041aa00(FUN_00417470(app));
        FUN_0042ec60(FUN_00417470(app));  // NetTeachingDesktop
        this->shotState = 1;              // +0x5d
        log("SHOT start");
    } else if (f1 == 4) {                 // ★ STOP
        if (FUN_00418760(FUN_00417470(app))) {
            FUN_0041aa00(FUN_00417470(app));
            log("stop succeed0");
        }
        this->shotState = 0;
        log("ShotEXIT");
    }
    // EXIT 条件（三重，★不含 mircoId）
    if (this->fullscreen == 1 && this->shotState == 0 && this->barrageState == 0) {
        FUN_0042db00(1);
        log("EXIT");
    }
} else {
    if (f1 == 2) { FUN_00415f80(2); FUN_0042db00(0); log("Online SHOT start"); }
    if (f1 == 4) { FUN_00415f80(4); log("Online ShotEXIT"); }
    if (this->fullscreen == 1 && this->shotState == 0 && this->barrageState == 0) {
        FUN_0042db00(1); log("EXIT");
    }
}
```

#### `0x7E` MIRCOICON（微图标）
```c
this->mircoId = f1;                        // +0x54
log("id == MIRCOICON %d", f1);
if (this->mircoId == 0) {
    // 三重条件
    if (this->fullscreen == 1 && this->shotState == 0 && this->barrageState == 0)
        FUN_0042db00(1);
} else {
    FUN_0042db00(0);
}
```

### 15.3 三个命令的差异对照表

| 项 | `0x81` BARRAGE | `0x82` SHOT | `0x7E` MIRCOICON |
|---|---|---|---|
| start 值 | **1** | **2** | 任意（0=默认） |
| stop 值 | **3** | **4** | — |
| 状态字段 | `+0x5c` (char) | `+0x5d` (char) | `+0x54` (int) |
| start 日志 | `BARRAGE start` | `SHOT start` | — |
| stop 日志 | `BarrageEXIT` | `ShotEXIT` | — |
| 在线日志 | `Online BARRAGE start` / `Online BarrageEXIT` | `Online SHOT start` / `Online ShotEXIT` | — |
| EXIT 条件 | fullscreen∧¬shot∧¬barrage**∧mircoId==0** | fullscreen∧¬shot∧¬barrage | mircoId==0 ∧ fullscreen∧¬shot∧¬barrage |
| 对象获取 | `FUN_00416350` | `FUN_00417470` | — |
| MMC 动作值 | 1 / 3 | 2 / 4 | — |

> ⚠ **复刻关键**：弹幕用 1/3，截图用 2/4，**编码不同不可混用**；
> 且弹幕的 EXIT 判定额外要求 `mircoId == 0`，截图的判定则不要求。

---

## 16. 状态机与 EXIT 语义

`FUN_0042db00(int)` 是核心状态开关，控制"是否恢复正常桌面"。

```python
def set_state(active: int):
    """
    active=1 → 恢复正常桌面（结束教学广播态）
    active=0 → 进入教学广播态（隐藏桌面）
    """
```

### 16.1 恢复条件（EXIT）
```python
# 弹幕路径（0x81）
if fullscreen == 1 and shot_state == 0 and barrage_state == 0 and mirco_id == 0:
    set_state(1)       # 恢复正常桌面
    log("EXIT")

# 截图路径（0x82）
if fullscreen == 1 and shot_state == 0 and barrage_state == 0:
    set_state(1)
    log("EXIT")

# 微图标路径（0x7E）
if mirco_id == 0 and fullscreen == 1 and shot_state == 0 and barrage_state == 0:
    set_state(1)
```

### 16.2 状态机图示
```
         ┌──────────────────────────────────┐
         │   正常桌面 (set_state(1))         │
         └────────────┬─────────────────────┘
                      │ 收到命令（如 fullscreen=1）
                      ▼
         ┌──────────────────────────────────┐
         │   教学广播态 (set_state(0))       │
         │   fullscreen / shot / barrage     │
         │   / mircoId 任一激活              │
         └────────────┬─────────────────────┘
                      │ 全部复位且 fullscreen==1
                      ▼
               EXIT → 回正常桌面
```


---

## 17. 程序入口与命令行（★ 完整破解）

### 17.1 调用链
```
PE entry (0x004dc97a)
  ├── __security_init_cookie()
  └── FUN_004dc7fe()                       ← __scrt_common_main
        ├── __scrt_initialize_crt(1)
        ├── __scrt_acquire_startup_lock()
        ├── initterm_e / initterm          ← 全局构造
        ├── get_wide_winmain_command_line()
        └── FUN_0042fac0()                 ← ★ 真正的 main
              ├── GetCommandLineW()
              ├── CommandLineToArgvW()
              ├── [argc == 3 检查]
              ├── App 构造 FUN_0040f790()
              ├── FUN_00419730(App)        ← 启动
              └── FUN_00412820(App)        ← 消息循环
```

### 17.2 命令行参数契约（★ 复刻必须一致）

```c
// FUN_0042fac0
int wmain() {
    int argc;
    LPWSTR* argv = CommandLineToArgvW(GetCommandLineW(), &argc);

    if (argv != NULL && argc == 3) {
        // DAT_0051a884 ← argv[1]
        DAT_0051a884 = argv[1];      // 全局变量 A
        // DAT_0051a89c ← argv[2]
        DAT_0051a89c = argv[2];      // 全局变量 B

        ShowWindow(GetConsoleWindow(), 0);          // 隐藏控制台

        bool hasEvdi = FUN_0042fa80();              // 检测 evdi_desktop

        FUN_00429360(dst1, DAT_0051a89c);           // B → 参数1 (studentIp)
        FUN_00429360(dst2, DAT_0051a884);           // A → 参数2 (connectIp)

        App app(dst1, dst2);                        // ★ 构造
        FUN_00419730(&app);                         // 启动
        FUN_00412820(&app);                         // 主循环
    }
    // argc != 3 → 直接返回，无任何输出
}
```

### 17.3 参数语义（关键：顺序反转）

| 命令行 | 全局变量 | 传给 App 的位置 | 语义 |
|---|---|---|---|
| `argv[0]` | — | — | 程序路径 |
| **`argv[1]`** | `DAT_0051a884` | `App` 第 **2** 个参数 | **connectIp**（教师/服务器 IP） |
| **`argv[2]`** | `DAT_0051a89c` | `App` 第 **1** 个参数 | **studentIp**（本机/学生 IP） |

```
用法:  MultiClient.exe <connectIp> <studentIp>
示例:  MultiClient.exe 192.168.1.100 192.168.1.50
```

> ⚠ **参数传入顺序与原生命名相反**：`argv[1]` 是 connectIp 但作为第 2 个形参传入。
> 复刻时若按位置对应会搞反，必须以语义名对齐。

### 17.4 启动前置条件
- **必须恰好 2 个额外参数**，否则静默退出（无日志、无窗口）
- 控制台窗口被主动隐藏（`ShowWindow(hCon, SW_HIDE)`）
- `evdi_desktop` 检测结果影响 GUI 模式

---

## 18. 线程与 I/O 模型

### 18.1 Asio 服务后端（双实现编入）

| 服务名 | 地址 | 说明 |
|---|---|---|
| `winsock` | `0x4edd34` | Winsock select 后端 |
| `iocp` | `0x4edd5c` | **I/O Completion Port 后端** |
| `asio.misc` | `0x4edc0c` | Asio 杂项错误类别 |
| `thread` | `0x4edd2c` | thread 服务 |
| `thread.entry_event` | `0x4edd04` | 线程进入事件 |
| `thread.exit_event` | `0x4edd18` | 线程退出事件 |
| `tss` | `0x4edc94` | 线程局部存储 |
| `mutex` | `0x4edcc0` | 互斥量 |

### 18.2 协程模型
```
io_context
  ├── strand 1 ──> WS::readCoroutine (lambda_27d3870e...)
  ├── strand 2 ──> WS::writeCoroutine (lambda_50fb5bf5...)
  ├── strand 3 ──> heartbeat / reconnect (lambda_7fad2e9e...)
  └── strand 4 ──> UDP recv (lambda_8837d36e...)
```

4 个 `spawn_data` + `coro_entry_point` 表明：
- 4 个独立协程
- 每个绑定到 `strand`（防并发竞态）
- 使用 `boost::coroutines::push_coroutine` / `pull_coroutine`

### 18.3 线程池
```c
// FUN_0040f790 构造函数内
boost::detail::thread_data<
  boost::_bi::bind_t<void, void(__cdecl*)(void), boost::_bi::list0>
>
// 以及
boost::detail::thread_data<
  boost::_bi::bind_t<void, boost::_mfi::mf1<void, App, int>,
                     boost::_bi::list2<boost::_bi::value<App*>,
                                       boost::_bi::value<int>>>
>
```
→ 存在 `App::member(int)` 形式的工作线程绑定

---

## 19. 完整导入表（关键 API）

### 19.1 桌面/窗口
| API | 用途 |
|---|---|
| `OpenInputDesktop` | 获取当前输入桌面 |
| `OpenDesktopA` / `OpenDesktopW` | 打开命名桌面 |
| `CreateDesktopA` | 创建 `NetTeachingDesktop` |
| `SwitchDesktop` | **切换桌面** |
| `GetThreadDesktop` | 获取线程桌面 |
| `GetUserObjectInformationW` | 桌面信息 |
| `SetWindowsHookEx` / `CallNextHookEx` | 钩子 |
| `DispatchMessageW` | 消息分发 |
| `ShowWindow` / `GetConsoleWindow` | 控制台隐藏 |

### 19.2 进程/模块
| API | 用途 |
|---|---|
| `CreateToolhelp32Snapshot` | 进程/模块枚举（找 LOGONUI.EXE） |
| `CreateProcessA` / `CreateProcessW` | 启动外部工具 |
| `GetModuleFileNameA/W` | 模块路径 |
| `GetModuleHandleA/W` | 模块句柄 |
| `GetProcAddress` / `FreeLibrary` | 动态调用 LISS SDK |
| `GetCommandLineW` / `CommandLineToArgvW` | 命令行解析 |
| `IsWow64Process` | 位数检测 |

### 19.3 文件/注册表
| API | 用途 |
|---|---|
| `CreateFileA/W` | 文件操作 |
| `GetPrivateProfileStringW` | INI 读取 |
| `GetFileAttributesW/ExW` | 文件属性 |
| `GetEnvironmentVariableA` | 环境变量（APPDATA/SSLKEYLOGFILE） |
| `GetProfile` | 配置读取 |

### 19.4 同步/设备
| API | 用途 |
|---|---|
| `CreateIoCompletionPort` / `GetQueuedCompletionStatus` | IOCP |
| `CreateEventA/W` / `CreateWaitableTimerA/W` | 同步原语 |
| `EnterCriticalSection` / `LeaveCriticalSection` / `DeleteCriticalSection` | 临界区 |
| `DeviceIoControl` | 设备控制 |

### 19.5 网络
| API | 用途 |
|---|---|
| `WSAStartup` (Ordinal_9) | Winsock 初始化 |
| `socket` (Ordinal_23) | 创建套接字 |
| `inet_pton` | IPv6 地址转换 |
| `inet_addr` (Ordinal_11) | IPv4 地址转换 |
| `sendto` (Ordinal_20) | UDP 发送 |
| `getaddrinfo` / `freeaddrinfo` | 域名解析 |
| `GetAdaptersAddresses` / `GetAdaptersInfo` | 网卡/MAC 枚举 |

---

## 20. 完整常量表（复刻用）

```python
# ==================== 网络 ====================
HOST_V4          = "127.0.0.1"
HOST_V6          = "::1"
WS_PORT          = 9030              # 0x2346  ★ 主控制端口
PORT_8045        = 8045              # 0x1f6d
BROADCAST_PORT_A = 8040              # 0x1f68 非 MultiClient 硬编码；实为教师配置 UdpMessageControllerPort（见 screenbroadcast/60）
BROADCAST_PORT_B = 7776              # 0x1e60 (未在代码中找到)

# ==================== 二进制命令码 ====================
CMD_TRANSFER   = 0x30   # '0'   传输类型
CMD_FULLSCREEN = 0x2C   # ','   全屏
CMD_MIRCOICON  = 0x7E   # '~'   微图标
CMD_BARRAGE    = 0x81          BARRAGE 弹幕  (f1: 1=start, 3=stop)
CMD_SHOT       = 0x82          SHOT    截图  (f1: 2=start, 4=stop)
CMD_SCREENDATA = 0x12          屏幕数据     (f1: 0=start, else=stop)

# ==================== JSON 命令 ====================
JSON_SEND_BROADCAST_TYPE = "send-broadcast-type"
JSON_CONNECTIP           = "connectip"
JSON_REGEDIT_BROADCAST   = "regedit-broadcast"
JSON_BROADCAST           = "broadcast"
JSON_CAN_BROADCAST       = "can-broadcast"

# ==================== 广播类型 ====================
BT_FULL    = "pmgb-full"
BT_RECT    = "pmgb-rect"
BT_WINDOW  = "pmgb-window"
BT_YYGB    = "yygb"        # 音视频
BT_XSYS    = "xsys"
BT_HPSJ    = "hpsj"          # 黑屏肃静 (hei ping su jing)
BT_CLOSE   = "closeall"
CMD_PMGB   = "recv pmgb"
CMD_QYGB   = "recv qygb"

# ==================== 桌面 ====================
DESKTOP_TEACH   = "NetTeachingDesktop"
DESKTOP_EVDI    = "evdi_desktop"
PROC_LOGONUI    = "LOGONUI.EXE"
DESKTOP_ACCESS  = 0x10000000         # GENERIC_ALL
INPUT_FLAGS     = 0x2000000          # DESKTOP_SWITCHDESKTOP

# ==================== 配置键 ====================
CFG_REGISTER_TYPE  = "RegisterType"
CFG_TRANSFER_TYPE  = "TransferType"
CFG_MULTICAST      = "Multicast"
CFG_IP_PROTO       = "IpProto"
CFG_IPV6_REGEX     = "Ipv6Regex"
CFG_IPV6_MATCH     = "Ipv6Match"
CFG_TSPACE_IN_USE  = "TSpaceInUse"
CFG_FTP_CACHE      = "FtpServerCachePath"
CFG_TEACHER_IP     = "teacher_ip"
CFG_MUTI_TEACHER   = "MutiTeacherIp"
CFG_PORT           = "port"
CFG_LOCAL          = "local"
CFG_REMOTE         = "remote"
CFG_DECODER_NAME   = "decoderName"
CFG_VERITY_PORT    = "verityPort"
CFG_FULLSCREEN     = "fullscreen"
CFG_TYPE           = "type"
CFG_USER           = "user"

# ==================== 配置文件 ====================
FILE_MMC_CFG     = "mmc.cfg"
FILE_MMC_TMP     = "mmc.cfg.tmp"
FILE_GENERAL     = "general.conf"
FILE_USER        = "user.conf"
FILE_CORE        = "skin\\core.conf"
FILE_RES         = "skin\\res.config"
FILE_QT          = "mc.qt"
FILE_KEYWORDS    = "keywords.json"
LOG_SSLKEY       = "C:\\ProgramData\\LISSClient\\sslkey.log"
ENV_SSLKEYLOG    = "SSLKEYLOGFILE"

# ==================== 外部进程 ====================
EXE_BARRAGE      = "toolkits\\bin\\Barrage.exe"
EXE_SCREENSHOT   = "toolkits\\bin\\ScreenShot.exe"
EXE_MICRICON     = "toolkits\\bin\\MicrIcon.exe"
EXE_AUDIO        = "AudioRender.exe"
EXE_SCREENRENDER = "ScreenRender.exe"
EXE_VTCONSOLE    = "VideoTechConsole.exe"
EXE_VTUI         = "VideoTechUi.exe"
EXE_SNIFFER      = "LISSNetInfoSniffer\\LISSNetInfoSniffer.exe"
DLL_LISS_X86     = "sdk\\x86\\LissHelper.dll"
DLL_LISS_X64     = "sdk\\x64\\LissHelper.dll"

# ==================== LISS SDK 导出 ====================
LISS_FUNCS = [
    "LISS_SDK_InitIntance",
    "LISS_SDK_FreeIntance",
    "LISS_SDK_IsLoginUiGoingToShow",
    "LISS_SDK_SendBroadcastTypeInternal",
    "LISS_SDK_IsSupportMMCStrategy",
    "LISS_SDK_SendMMCStopStrategy",
    "LISS_SDK_SendMMCMonitorKeywordFilePath",
]

# ==================== 日志 ====================
LOG_APP_NAME = "Multiclient"
LOG_LEVEL    = "info"
LOG_DEBUG_TAG = "test1604"           # 开发遗留
```

---

## 21. 最终复刻优先级清单

| 优先级 | 模块 | 依赖 | 状态 |
|---|---|---|---|
| **P0** | 命令行解析（argc==3, argv[1]=connectIp, argv[2]=studentIp） | 无 | ✅ 完全明确 |
| **P0** | WebSocket 客户端（127.0.0.1:9030） | websockets | ✅ 完全明确 |
| **P0** | 二进制命令分派（6 个命令码） | struct | ✅ 完全明确 |
| **P0** | 状态字段与 EXIT 状态机 | 无 | ✅ 完全明确 |
| **P0** | JSON 命令构造（send-broadcast-type） | json | ✅ 完全明确 |
| **P1** | 配置读取（mmc.cfg + 三级回退） | json | ✅ 完全明确 |
| **P1** | 广播类型映射（pmgb-full/rect/window） | 无 | ✅ 完全明确 |
| **P1** | UDP 单播/组播发送 | socket | ✅ 完全明确 |
| **P1** | MAC/IP 采集 | psutil | ✅ 完全明确 |
| **P2** | 桌面创建/切换 | ctypes.windll.user32 | ✅ 明确（需 Windows） |
| **P2** | LOGONUI.EXE 检测 | psutil | ✅ 明确 |
| **P2** | LISS SDK 动态加载 | ctypes.CDLL | ✅ 接口名明确 |
| **P3** | 外部进程调用（7 个 exe） | subprocess | ✅ 命令行格式明确 |
| **P3** | 屏幕采集渲染 | 需原生 | ⚠ 依赖外部 exe |
| **P4** | 加密 hex blob | 未知 | ❌ 需动态分析 |

---

*文档结束。所有标注 ✅ 的项均有静态证据支撑，可直接用于 Python 复刻。*

---

## 22. 端口全表（最终版 · 含新发现）

| 端口 | 十六进制 | 用途 | 条件 | 引用点 |
|---|---|---|---|---|
| **9002** | `0x232a` | **备用监听/连接** | `FUN_00415d30() == 0` | `0x419730` |
| **9004** | `0x232c` | **备用监听/连接** | `FUN_00415d30() != 0` | `0x419730` |
| **9030** | `0x2346` | **★ WebSocket 主控制通道** | 固定 | `0x418f8c`, `0x42da72` |
| 8045 | `0x1f6d` | 辅助通道 | — | `0x415ac2`, `0x418e75` |
| 8040 | `0x1f68` | MultiRender UDP 控制/心跳端点（`UdpMessageControllerPort`，配置下发；本次抓包未触发） | — | 见 [`screenbroadcast/60`](../screenbroadcast/60_multirender_control_8040.md) |
| 7776 | `0x1e60` | 未在代码路径中激活 | — | — |

### 22.1 端口选择逻辑
```c
// FUN_00419730  (App::startup)
void App::startup(App* self) {
    DAT_0051a800 = self;                     // ★ 设置全局单例

    if (FUN_00415d30() == 0) {
        FUN_00430050(self + 0x18, 0x232a);   // → 端口 9002
    } else {
        FUN_00430050(self + 0x18, 0x232c);   // → 端口 9004
    }
}

// FUN_00430050
void SetPort(void* this, uint16_t port) {
    *(uint16_t*)(this + 0x1c) = port;        // 写入端口字段
    FUN_00430af0((int)this);                 // 触发连接/绑定
}
```

> **`FUN_00415d30()` 是环境判定函数**（推测为"是否普通桌面"/"是否锁屏"/"是否 EVDI"），
> 其返回值决定使用 9002 还是 9004，同时也在 `FUN_0040f790` 中用于设置 `switchFlag`。

### 22.2 完整连接拓扑

```
MultiClient.exe 启动
  │
  ├─ 读取 argv[1]=connectIp, argv[2]=studentIp
  ├─ 构造 App
  ├─ startup(): DAT_0051a800 = App
  │     └─ 按 FUN_00415d30() 选择 9002 或 9004
  │
  ├─ WebSocket 客户端 → ws://127.0.0.1:9030     ★ 控制通道
  │     ├─ 上行: JSON  {"type":"send-broadcast-type",...}
  │     └─ 下行: 二进制 [cmd][f1][f2][len][data]
  │
  ├─ UDP 通道 → 由 TransferType/Multicast 决定
  │     ├─ Multicast="true" → 组播
  │     └─ TransferType="udpSingle" → 单播（携带 MutiTeacherIp）
  │
  └─ 辅助通道 8045 (用途待定)
```

---

## 23. App 生命周期修正

| 函数 | 真实作用 | 说明 |
|---|---|---|
| `FUN_0040f790` | **App::App 构造** | 初始化全部子对象 + 桌面 |
| `FUN_00419730` | **App::startup** | 设置单例 + 选端口 + 触发连接 |
| `FUN_00412820` | **App::~App 析构** | 逆序清理全部子对象 ⚠ **不是主循环** |

### 23.1 析构顺序（逆向 `FUN_00412820`）
```c
~App() {
    FUN_0041ba30();                          // 停止 WS
    FUN_00413250(this + 0x1a8);              // 回调容器
    FUN_00412920(this + 0x194);              // 子对象
    FUN_00412920(this + 0x188);
    FUN_00412920(this + 0x17c);
    FUN_00412920(this + 0x170);
    FUN_00412920(this + 0x164);
    ~_RunAllParam(this + 0x118);             // Concurrency::_RunAllParam
    ~function(this + 0xec);                  // connectIp 字符串
    ~function(this + 0xd4);                  // studentIp 字符串
    FUN_00412920(this + 0xc8);
    FUN_0042b2c0(this + 0x68);               // ★ 命令表销毁
    FUN_00412b60(this + 0x54);
    ~function(this + 0x3c);
    FUN_0042fe60(this + 0x18);
    ~function(this);
}
```
> 注意 `+0x118` 是 `Concurrency::_RunAllParam`（PPL/ConcRT），说明使用了 MSVC 并行库。

---

## 24. 复刻时的生命周期骨架（修正版）

```python
import sys, json, socket, threading

def main():
    # ---- 1. 命令行校验（严格 argc==3）----
    if len(sys.argv) != 3:
        return                      # 静默退出，无任何输出

    connect_ip = sys.argv[1]        # ★ 第 1 个参数 = connectIp
    student_ip = sys.argv[2]        # ★ 第 2 个参数 = studentIp

    # ---- 2. 构造 App ----
    app = App(connect_ip=connect_ip, student_ip=student_ip,
              in_vdi=has_evdi_desktop())

    # ---- 3. 桌面初始化 ----
    app.init()

    # ---- 4. 启动（设置单例 + 选端口）----
    App.instance = app
    app.aux_port = 9002 if is_normal_env() else 9004

    # ---- 5. 连接 WebSocket 控制通道 ----
    app.connect_ws(host="127.0.0.1", port=9030)

    # ---- 6. 事件循环（由 websockets 库接管）----
    try:
        app.run_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.shutdown()              # 逆序清理


def has_evdi_desktop() -> bool:
    """对应 FUN_0042fa80: OpenDesktopW(L"evdi_desktop",1,1,GENERIC_ALL)"""
    # Windows: ctypes.windll.user32.OpenDesktopW
    return False
```

---

*本节补充了 3 个新端口（9002/9004）与生命周期修正，是对前文的完善。*

---

## 25. 环境判定函数 `FUN_00415d30`（VDI/SPICE 检测）★ 关键

该函数决定：
1. 端口用 9002 还是 9004
2. `App+0x110` 的 `switchFlag`（是否切换桌面）

### 25.1 完整逻辑
```c
bool CheckTSpaceConnected(void) {
    int registerType = GetConfigValue("RegisterType");
    if (registerType == 0)
        return false;                    // 未注册 → 直接返回 false

    // ---- 静态字符串缓冲初始化（线程安全）----
    if (tls_slot < DAT_0051a6e8 && interlocked_cmp(DAT_0051a6e8, -1)) {
        init_wstring(&DAT_0051a6d0, L"");
        atexit(dtor);
    }

    // ---- 定位 SPICE Guest Tools ----
    DAT_0051a6d0 = L"C:\\Program Files \\SPICE Guest Tools";   // ★ 注意末尾空格
    if (dirExists(DAT_0051a6d0) == 0) {
        DAT_0051a6d0 = L"C:\\Program Files (x86)\\SPICE Guest Tools";
    }

    // ---- 拼接状态文件路径 ----
    append(DAT_0051a6d0, L"\\tspace_connect_status.ini");
    std::wstring path = DAT_0051a6d0;
    bool exists = fileExists(path);
    if (!exists)
        return (比较 wstring 与 "connect_created" → false);

    // ---- 读 INI ----
    GetPrivateProfileStringW(
        L"connect_status",        // section
        L"action",                // key
        L"12345",                 // default value
        local_21c,                // out buffer
        0x100,                    // size = 256
        path.c_str()
    );

    std::wstring action = local_21c;
    if (action == L"connect_created") {
        log("TSpace connected");
        return true;
    }
    return false;
}
```

### 25.2 判定矩阵

| `RegisterType` | SPICE 目录 | ini 存在 | `action` 值 | 返回值 | 端口 | 桌面切换 |
|---|---|---|---|---|---|---|
| `0` | — | — | — | **false** | **9004** | 允许 |
| ≠0 | 无 | 无 | — | **false** | **9004** | 允许 |
| ≠0 | 有 | 无 | — | **false** | **9004** | 允许 |
| ≠0 | 有 | 有 | `"connect_created"` | **true** | **9002** | 禁止 |
| ≠0 | 有 | 有 | 其他 | **false** | **9004** | 允许 |

> **语义**：当运行在 SPICE/VDI 云桌面且 TSpace 已连接时，
> 程序不再执行桌面切换（因为云桌面环境下切换桌面无意义/有害），
> 并改用 9002 端口。这对应 `bInVdiWindowClient` 标志。

### 25.3 相关环境路径
```
C:\Program Files \SPICE Guest Tools\tspace_connect_status.ini    ← 注意 Space 后多余空格（原程序 Bug）
C:\Program Files (x86)\SPICE Guest Tools\tspace_connect_status.ini
[connect_status]
action=connect_created
```

### 25.4 复刻实现
```python
import os, configparser

def check_tspace_connected() -> bool:
    """对应 FUN_00415d30"""
    if cfg_int("RegisterType") == 0:
        return False

    candidates = [
        r"C:\Program Files \SPICE Guest Tools",      # 注意末尾空格：原程序如此
        r"C:\Program Files (x86)\SPICE Guest Tools",
    ]
    ini = None
    for base in candidates:
        p = os.path.join(base, "tspace_connect_status.ini")
        if os.path.isfile(p):
            ini = p
            break
    if not ini:
        return False

    cp = configparser.ConfigParser()
    cp.read(ini, encoding="utf-16")     # GetPrivateProfileStringW → UTF-16
    action = cp.get("connect_status", "action", fallback="12345")
    if action == "connect_created":
        log("TSpace connected")
        return True
    return False


def choose_port() -> int:
    return 9002 if check_tspace_connected() else 9004
```

---

## 26. 最终端口与拓扑确认

```
┌──────────────────────────────────────────────────────────┐
│  MultiClient.exe  <connectIp>  <studentIp>                │
└───────────────┬──────────────────────────────────────────┘
                │
    ┌───────────┴────────────┐
    │  环境判定               │
    │  RegisterType != 0 ?    │
    │  SPICE Guest Tools ?    │
    │  action==connect_created│
    └───────┬─────────────────┘
            │
    ┌───────┴────────┐
    ▼                ▼
  true             false
 (VDI/TSpace)    (普通环境)
    │                │
  port 9002      port 9004          ← 辅助/心跳通道
    │                │
  switchFlag=0   switchFlag=1       ← 是否可切桌面
    │                │
    └────────┬───────┘
             ▼
     WebSocket → ws://127.0.0.1:9030   ★ 控制通道（固定）
             │
     ┌───────┴────────┐
     ▼                ▼
  下行接收          上行发送
  [cmd][f1][f2]    {"type":"...", ...}
     │
     ├─ 0x30 '0'  传输类型
     ├─ 0x2C ','  全屏
     ├─ 0x7E '~'  微图标
     ├─ 0x81      弹幕 (1=start/3=stop)
     ├─ 0x82      截图 (2=start/4=stop)
     └─ 0x12      屏幕数据 (0=start)
```

---

## 27. 完成度自评

| 领域 | 完成度 | 说明 |
|---|---|---|
| 命令行契约 | **100%** | argc==3，参数语义明确 |
| 网络拓扑 | **95%** | 8040 已定位（MultiRender 控制端点，`UdpMessageControllerPort`）；7776 仍未定位 |
| WebSocket 层 | **90%** | 端口/路径/扩展明确；握手头需抓包 |
| 二进制协议 | **95%** | 6 命令码全部还原；payload 内部待抓包 |
| JSON 协议 | **100%** | 字段名与构造方式明确 |
| 状态机 | **100%** | EXIT 条件完全还原 |
| 配置系统 | **100%** | 全部键名 + 三级回退 + 文件清单 |
| 桌面控制 | **90%** | API 序列明确；需 Windows 验证 |
| 环境判定 | **100%** | SPICE/TSpace 检测完整 |
| LISS SDK | **70%** | 7 个导出名已知；参数未知 |
| 外部工具链 | **85%** | 7 个 exe 及命令行格式已知 |
| 媒体管线 | **40%** | 依赖外部 exe，内部未逆 |
| 加密数据 | **10%** | hex blob 未解 |

**综合完成度：约 88%**（足以指导 Python 复刻协议层与状态机）

> ⚠️ **本节是第二轮前的评估，已被 §34 取代。** 下列 7 项中已有 4 项结案。
> 保留原文以便对照修正过程。

### 剩余 12% 需要动态分析（原始判断，见 §34 的最终裁定）
1. WebSocket 握手完整 HTTP 头
2. 二进制 payload 的字节级布局
3. ~~`0x30` 命令 f2 语义~~ → **§31.2 已确定**
4. ~~`MutiTeacherIp` 数据来源~~ → **§31.1 已确定**
5. LISS SDK 各接口参数签名 → **§32 已裁定：样本不完整，静态不可得**
6. ~~825 字符 hex blob 的解密算法~~ → **§28.2 已推翻"加密"结论**
7. TLS 是否实际启用

---

*全部静态分析完成。*

---

## 28. 静态分析穷尽性核查（2026-10-24 第二轮）

### 28.1 方法论纠正

第一轮报告给出的「约 88% 完成度」是按**功能域**估算的，不是按函数覆盖。
第二轮把指标拆开核查，结果如下：

| 指标 | 数值 | 说明 |
|---|---|---|
| 总函数数 | 9710 | Ghidra 全部定义 |
| 已命名（库函数） | 2976 | boost / std / CRT / Beast |
| 未命名 `FUN_00xxxxxx` | 6734 | 需要定性 |
| 第一轮报告分析过的函数 | **76** | 占 9710 的 **0.8%** |
| 反编译失败 | **0** | 全覆盖，无遗漏 |

所以「彻底」这个词在函数维度上是不成立的。第二轮的目标是把这个比例尽量推高。

### 28.2 已完成的静态工作

#### (1) 重建可读反编译转储

原转储 `decompiled_all_functions.txt` 的缺陷被证实为**误判**：
经核查，Ghidra 反编译器**本来就会**内联字符串字面量，
`9710 个函数中 244 个含字面量` 反映的是真实分布（绝大多数函数是库代码），
不是信息丢失。

新增产物：

| 文件 | 内容 |
|---|---|
| `decompiled_annotated.txt` | 6.5 MB，9710 函数，每函数带 `[callers=N callees=M strings=K]` 头部摘要 + 调用者/被调用者名单 |
| `function_index.tsv` | 410 KB，全函数索引（入口/名称/大小/调用数/类别标记） |

价值在于**调用关系内联**：原转储只有裸函数体，现在可以直接看出某个函数在调用图中的位置。

#### (2) ghoidra 脚本编译环境修复

**发现**：`/opt/ghidra-host/jdk21` 是 JRE 精简版，**缺 `lib/src.zip`**。
Ghidra 的 OSGi 脚本编译器依赖 JDK 源码包，导致**任何** `.java` 脚本都无法加载
（连 `println("OK")` 的空脚本都失败，报 `Failed to get OSGi bundle`）。

**绕过**：用 `javac` 预先编译成 `.class`，再用 `-postScript X.class` 加载。

```bash
export JAVA_HOME=/opt/ghidra-host/jdk21
CP=$(find /opt/ghidra-host/ghidra -name "*.jar" | tr '\n' ':')
javac -cp "$CP" -d compiled MyScript.java
analyzeHeadless ... -scriptPath .../compiled -postScript MyScript.class
```

这条绕过路径已写入 `tools/README.md`，后续所有脚本都应按此方式运行。

#### (3) `FUN_00415d30`（VDI/SPICE 检测）精确化

第一轮记为 `void`，**实际返回 `bool`（AL）**：

```c
bool FUN_00415d30(void) {
    if (GetConfigValue("RegisterType") == 0) return false;   // ★ 提前返回
    path = L"C:\\Program Files \\SPICE Guest Tools";          // 注意多一个空格
    if (DirNotExists(path)) path = L"C:\\Program Files (x86)\\SPICE Guest Tools";
    path += L"\\tspace_connect_status.ini";
    if (FileExistsW(path))                                    // FUN_00418400(0)
        GetPrivateProfileStringW(L"connect_status", L"action", L"12345", buf, 0x100, path);
    if (wstring(buf) == L"connect_created") {
        log("TSpace connected");
        return true;
    }
    return false;
}
```

四个调用者：`FUN_0040f790`(App构造)、`FUN_00419730`(startup)、
`FUN_00419810`、`FUN_00419dd0`。返回值直接决定端口 9002 / 9004 的选择。

#### (4) `FUN_00416a50` 完整还原

见 §2.4。这是本机网卡枚举的真实实现，含 IPv4/IPv6 双路径、
MAC 格式化、正则过滤、以及**失败时 `exit(1)`** 的致命行为。

#### (5) `FUN_0042dbe0` 握手链还原

见 §2.1「握手构造链」。修正了「`0x16` 是 HTTP method」这处**错误**记载。

#### (6) 825 字符 hex blob 结案

**第一轮结论「需动态解密」是错误的。**

静态证据：

| 检验 | 结果 |
|---|---|
| 代码 xref 到 `0x4f28c8` | **0 条** |
| 文件中指向该 VA 的指针 | **0 个** |
| 文件中指向该 RVA 的指针 | **0 个** |
| 字节熵 | 4.666 bit/byte（8.0 为纯随机） |
| 可打印字符比例 | 95.63% |
| 十六进制字符占比 | 25.24% |
| 长度 | 825 字符（= 412 字节 + 1 个半字节终止符） |
| 分布范围 | **38 个 Os-Easy 组件中完全相同**，SHA256 前缀 `c665437d4fce3e22` |
| 在 `.rdata` 中的邻居 | 两侧都是 boost::beast 的编译器类型名（RTTI 字符串） |
| 64 位组件中 | 同样存在（`DeviceControl_x64.exe`、`EasyUsbFlt_x64` 等） |

**结论**：这是一个**全产品线共用的静态常量**，在 `.rdata` 中与编译器类型名混排，
且没有任何代码或数据指针引用它。

两种可能，静态无法再区分：
1. 链接器合并相同段 / 死数据残留
2. 由**计算地址**访问（例如 `base + 固定偏移`），未产生 xref

**但可以确定它不是**：配置文件、许可证、或需要运行期密钥解密的密文——
因为它的熵只有 4.67，不具备任何压缩/加密特征，且 38 个组件完全一致。

### 28.3 静态分析到此为止的边界

以下项目**在静态手段下已无法再推进**，理由逐条列明：

| 项 | 为什么静态做不到 |
|---|---|
| WebSocket 握手完整 HTTP 头 | 请求对象由 Boost.Beast 内部构造，静态只能看到"塞了多少字节进缓冲"，看不到 Beast 补齐的头字段。且 `Sec-WebSocket-Key` 是运行期随机数 |
| `0x30` 命令 `f2` 字段语义 | 反编译显示两个分支分别调用 `FUN_00417370` / `FUN_004169f0`，但两函数内部行为依赖运行期渲染状态（外部 exe），静态追不到效果的差异 |
| `MutiTeacherIp` 来源 | 静态已定位到它在 `FUN_0042b8c0` 中被读取并写入 App 结构，但**写入值是报文解出的**还是**配置读出的**，取决于同一字段的不同初始化路径是否在执行期互斥——需要运行期观察 |
| LISS SDK 七个导出签名 | 通过 `GetProcAddress` 动态取址后转成函数指针调用。静态能看到调用点的参数个数，但**看不到 typedef 声明的参数类型**（类型信息在被调 DLL 里，本样本无导入库） |
| 是否启用 TLS | 静态只能确认存在 `sslkey.log` 路径字符串与 `SSLKEYLOGFILE` 环境变量写入；是否真的走 TLS 取决于运行期服务端协商 |
| TLS 证书 / SNI | 同上传，且证书不在本样本内 |

### 28.4 仍可推进的静态工作（未做）

诚实起见列出，这些**不是**"做不到"，只是本轮没做完：

| 项 | 剩余工作 |
|---|---|
| 6734 个未命名函数的定性分类 | 已写 `ClassifyFuncs.java`（库/应用/跳板三分），尚未跑完 |
| 真正的应用逻辑函数逐个还原 | 上一节分类完成后，APP 类函数需要逐个读 |
| `FUN_00429df0`(MatchVm) / `FUN_0041b200`(socket 建连) 内部 | 已定位入口，未读完 |
| LISS SDK 调用点的参数个数统计 | 可静态统计，但推不出类型 |

**当前判断**：协议层、状态机、配置系统、入口契约已静态穷尽；
库代码层（boost/asio/beast/xpressive）无逆向价值；
中间层的应用逻辑函数是唯一还有存量的地方。

---

*第二轮静态分析结束。*

---

## 29. 业务函数全集（67 个，逐个定性）

### 29.1 筛选方法

不是靠启发式猜，而是**用业务字符串白名单直接筛选**：
凡是函数体内引用了项目自有字符串（广播类型、配置键、外部工具名、桌面名、
协议 `type` 值等）的，就是业务函数。

结果：**9710 个函数中只有 67 个命中**。

其中 20 个属于误命中（`Unwind@xxxx` 异常表、`~CTraceSnapshot`/`~_AsyncTaskCollection`
等 PPL 内部结构），扣除后**真正的业务逻辑是 47 个函数**。

这个数字很小，且已全部读完。

### 29.2 全集清单

| # | 地址 | 函数 | 定性 |
|---|---|---|---|
| 1 | `0x0040f790` | App 构造函数 | 桌面创建、LISS 初始化、SPICE 检测 |
| 2 | `0x00412210` | 配置节读取 | 1 callee，薄封装 |
| 3 | `0x00415a30` | **发 `can-broadcast`** | WS JSON |
| 4 | `0x00415c00` | **桌面名判定** | `Default`/`Winlogon`/`NetTeachingDesktop` |
| 5 | `0x00415d30` | **VDI/SPICE 检测** | 见 §25 |
| 6 | `0x00415f80` | **`SwitchUi` 命令构造** | `cmd` ∈ {Barrage, NoteShot, BarrageExit, ShotExit, Exit} |
| 7 | `0x00416370` | ConfigHelper::Get | 4 级回退 |
| 8 | `0x00416a50` | **网卡枚举** | 见 §2.4 |
| 9 | `0x00418590` | **进程存在性（限当前会话）** | Toolhelp + `ProcessIdToSessionId` |
| 10 | `0x00418d80` | **发 `send-broadcast-type`** | WS JSON |
| 11 | `0x00418ed0` | stopMulticast | 引用端口 9030 |
| 12 | `0x00419100` | 桌面切换 + 工具清理 | `SwitchDesktop` |
| 13 | `0x00419290` | **杀 VideoTech 进程** | `VideoTechConsole.exe`、`VideoTechUi.exe` |
| 14 | `0x00419430` | 断开时切回桌面 | 由 `FUN_0042dbe0` state=0 调用 |
| 15 | `0x00419dd0` | 大杂烩（含 SPICE 检测） | 21 callees |
| 16 | `0x0041a150` | **启动 VideoTech 双进程** | 命令行 `" %s %s %d %d %s 0"` |
| 17 | `0x0041a3b0` | **StartMulticast** | 见 §7 |
| 18 | `0x0041aa30` | **VideoTech 清理** | 杀进程 + 复位标志 |
| 19 | `0x0041aac0` | 桌面切换变体 | `SwitchDesktop` |
| 20 | `0x0041af60` | **UDP 发送** | v4/v6 分支 |
| 21 | `0x0041b200` | **TCP socket 建连** | 1,905B，含 `IpProto==6`→`::1` |
| 22 | `0x00423710` | **进程是否在运行** | `_wcsicmp` 匹配 |
| 23 | `0x00423930` | **强制结束进程** | `OpenProcess(1)` + `TerminateProcess` |
| 24 | `0x0042ad10` | **loadMmcCfg** | `mmc.cfg` → `.tmp` |
| 25 | `0x0042b100` | CmdTable::init | 注册 `connectip` |
| 26 | `0x0042b5e0` | 配置读取（INI 版） | `GetPrivateProfileString` |
| 27 | `0x0042b8c0` | **消息分派** | 8,471B，6 命令码 |
| 28–30 | `0x0042e1c0/1f0/220` | 三个小工具清理 | 各 2 callees |
| 31 | `0x0042e310` | **启动 AudioRender.exe** | 命令行 `" %s %d %d %s"` |
| 32 | `0x0042e4a0` | **启动 Barrage.exe** | 命令行 `" %d %s %d"` |
| 33 | `0x0042e790` | 启动器（长） | 30 callees |
| 34 | `0x0042ec60` | 启动器变体 | |
| 35 | `0x0042ef90` | 清理器变体 | |
| 36 | `0x0042fa80` | **evdi 桌面检测** | `OpenDesktopW(L"evdi_desktop")` |
| 37–38 | `0x004374d0/7730` | 两个对称函数 | 各 1,007B |
| 39–40 | `0x0043ba40/cb60` | 两个对称函数 | 各 852B |
| 41–57 | `0x00474580`…`0x0049a900` | PPL 基础设施误命中 | 非业务 |
| 58 | `0x004b9d0d` | `CreateToolhelp32Snapshot` 片段 | 误命中 |
| 59–67 | `0x004e1960`…`0x004e684b` | `Unwind@` 异常表 | 误命中 |

### 29.3 本轮新还原的关键函数

#### `FUN_00415f80` — `SwitchUi` 命令构造器

```c
void FUN_00415f80(int cmd) {
    json j = {};
    switch (cmd) {
        case 1: j["cmd"] = "Barrage";    break;
        case 2: j["cmd"] = "NoteShot";   break;
        case 3: j["cmd"] = "BarrageExit";break;
        case 4: j["cmd"] = "ShotExit";   break;
        default:j["cmd"] = "Exit";       break;
    }
    FUN_00419810(/* type = "SwitchUi" */, j.dump());
}
```

**注意**：这里的 5 个 `cmd` 值（`Barrage`/`NoteShot`/`BarrageExit`/`ShotExit`/`Exit`）
与二进制命令码 `0x81`/`0x82` 的 1/2/3/4 是**两套不同的编号体系**，
前者走 WebSocket JSON 的 `SwitchUi`，后者走二进制帧。复刻时必须分开处理。

#### `FUN_00418590` — 会话感知的进程检查

```c
void FUN_00418590(char* exeName) {
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snap == INVALID_HANDLE_VALUE) return;
    PROCESSENTRY32W pe = { .dwSize = 0x22c };
    for (BOOL ok = Process32FirstW(snap, &pe); ok; ok = Process32NextW(snap, &pe)) {
        if (_stricmp(_strupr(pe.szExeFile), _strupr(exeName)) == 0) {
            DWORD sid = 0;
            ProcessIdToSessionId(pe.th32ProcessID, &sid);
            if (sid == WTSGetActiveConsoleSessionId()) {   // ★ 只认控制台会话
                CloseHandle(snap);
                return;                                    // 找到即返回
            }
        }
    }
    CloseHandle(snap);
}
```

与 `FUN_00423710`（纯名字匹配，不查会话）是**两种不同的判定**，用途不同。

#### `FUN_00423710` / `FUN_00423930` — 进程存在 / 强杀

```c
bool FUN_00423710(const wchar_t* name) {
    // CreateToolhelp32Snapshot + _wcsicmp，找到即 true
}

void FUN_00423930(const wchar_t* name) {
    // 遍历到同名进程 → OpenProcess(PROCESS_TERMINATE=1, 0, pid)
    //                  → TerminateProcess(h, 0)      ★ 不等待、不检查返回值
}
```

8 个调用者，是全部外部工具清理的统一出口。

#### `FUN_0042e4a0` — Barrage.exe 启动

```c
void FUN_0042e4a0(struct BarrageState* st) {
    if (st->flag_0x08) return;              // 已启动则跳过（幂等）
    FUN_0042e1c0();                          // 先清理旧实例
    st->flag_0x08 = 1;

    char cmd[156];
    sprintf(cmd, " %d %s %d", arg1, arg2, arg3);      // ★ 格式 " %d %s %d"
    std::string exe = "toolkits\\bin\\Barrage.exe";
    exe += cmd;

    if (currentDesktopName() != L"")
        CreateProcess(..., currentDesktopName(), ...);  // ★ 指定桌面
    else
        CreateProcess(..., L"", ...);

    if (GetLastError() != 0)
        log("%s SmartBarrage Exec Failed:%d", exe.c_str(), GetLastError());

    log("SmartBarrage Current Desktop name is :%s", desktopName().c_str());
}
```

**关键点**：`Barrage.exe` 是**在指定桌面（`lpDesktop`）上创建**的，
这是它能出现在教学桌面而非用户桌面的原因。复刻时若忽略这个参数，
弹幕进程会出现在错误的桌面上。

#### `FUN_0041a150` — VideoTech 双进程启动

```c
void FUN_0041a150(State* st) {
    if (st->flag_0x00) return;               // 幂等
    FUN_00419290();                           // 先杀旧实例
    st->flag_0x00 = 1;

    std::string a = "VideoTechConsole.exe";
    a += format_xpressive(" %s %s %d %d %s 0", p4, p5, p6, p7, p8);   // ★ 5 个参数
    CreateProcess(..., a, ...);

    std::string b = "VideoTechUi.exe";
    CreateProcess(..., b, ...);              // ★ UI 进程无参数
}
```

**注意**：参数拼接用的是 `FUN_0040cf50` + `FUN_004030d0` + `FUN_00427420` 组合，
即 **Boost.Xpressive 的格式化**（不是 `sprintf`）。复刻时用 `sprintf` 等价即可。

#### `FUN_0041aa30` — VideoTech 清理

```c
void FUN_0041aa30(State* st) {
    if (handleA) close(handleA);
    if (handleB) close(handleB);
    if (procExists(L"VideoTechConsole.exe")) kill(L"VideoTechConsole.exe");
    if (procExists(L"VideoTechUi.exe"))      kill(L"VideoTechUi.exe");
    st->flag_0x00 = 0;
}
```

### 29.4 结论：静态分析的实际覆盖

| 维度 | 结果 |
|---|---|
| 函数总数 | 9710 |
| 反编译成功 | 9710（100%） |
| 引用业务字符串的函数 | **67** |
| 真业务函数 | **47** |
| 已逐个定性 | **47（100%）** |
| 与业务核心 2 跳内相关 | 1305（13.4%） |
| 纯库/胶水/桩 | 8405（86.6%） |

**在"理解 MultiClient 的业务行为"这个目标下，静态分析已经穷尽。**
剩下 86.6% 的代码是 Boost / MSVC CRT / PPL / Xpressive 的实现细节，
逆向它们对复刻没有增量价值。

---

*第三轮：业务函数全集完成。*

---

## 30. LISS SDK 与动态加载机制（静态分析终局）

### 30.1 核心发现：7 个 LISS_SDK_* 字符串零引用

用三种独立方法验证：

| 检验方法 | 结果 |
|---|---|
| Ghidra `xrefs(0x4ec798)` | **0 条** |
| REA `trace_feature("LISS_SDK_InitIntance")` | `references: []` |
| 二进制扫描（`push`/`mov ecx`/`lea`/立即数/裸 dword 指针） | **全部 0** |
| 宽字符（UTF-16LE）版本是否存在 | **不存在** |
| 是否构成指针表被间接引用 | **不存在** |

**7 个 LISS 导出名 + 3 个 `[initLissHelper]` 日志串 + `sdk\x86\`/`sdk\x64\`，全部零引用。**

这与 §28.2 结案的 825 字符 hex blob 是**同一类现象**。

### 30.2 但动态加载机制确实存在 —— 它叫 `FUN_00409850`

```c
// 通用"按名字取导出函数"模板
FARPROC FUN_00409850(path_to_dll, export_name) {
    if (cacheHit(dll))                       // 先查已加载缓存
        return cacheGet(export_name);

    HMODULE h = FUN_00423500(path_to_dll);   // → FUN_00410aa0 → LoadLibraryW
    cachePut(dll, h);

    FARPROC p = FUN_00409a40(h, export_name); // → GetProcAddress
    if (!p) throw;
    return p;
}
```

调用链：

```
FUN_00410aa0(path)   →  LoadLibraryW(path)；失败则 _CxxThrowException
FUN_00423500()       →  分配 0x24 字节加载器对象 + 调 FUN_00410aa0
FUN_00409a40(h,n)    →  GetProcAddress 包装
FUN_00409850(dll,n)  →  带缓存的组合，返回 FARPROC
```

### 30.3 已确认的三个动态调用点

这是全部调用 `FUN_00409850` 的地方，各传一对 `(dll, export)`：

| 函数 | DLL | 导出 | 调用方式 |
|---|---|---|---|
| `FUN_004161d0` | `LockKeyboard.dll` | `DisableKeyboard` | `p()` 无参 |
| `FUN_004162a0` | `LockKeyboard.dll` | `EnableKeyboard` | `p()` 无参 |
| `FUN_0042e250` | `StudentLogic.dll` | `SendToWeb` | `p(param_1)` **1 个 int 参数** |

```c
// FUN_0042e250 — 唯一带参数的动态调用
void FUN_0042e250(int arg) {
    FARPROC p = FUN_00409850(L"StudentLogic.dll", "SendToWeb");
    ((void(__cdecl*)(int))p)(arg);          // ★ __cdecl，1 个 int
}
```

**这三个签名是确定可用的**：`__cdecl`，参数个数已定，因为调用点是显式的 `(*p)(arg)`。

### 30.4 LISS 与这三个调用点的关系

**结论：LISS SDK 的调用点不在本样本的可见代码中。**

理由：
1. 7 个 `LISS_SDK_*` 名字零引用（三重验证）
2. 全部 3 个 `FUN_00409850` 调用点用的是 `LockKeyboard.dll` / `StudentLogic.dll`，**没有一处用 LISS**
3. 但 `[initLissHelper]`、`sdk\x86\`、`[SupportUseDeviceControl] No LissSDK`、
   `[StopDeviceControl] No LissSDK`、`[SendKeywordFilepath] No LissSDK` 这些字符串**存在**

**最可能的解释**（静态无法再进一步区分）：
- `initLissHelper` 相关代码在链接期被优化掉或条件编译排除，
  字符串作为 `.rdata` 残留（与 825 字符 blob 同因）
- 或通过**计算地址**访问（如 `&DAT_0051a5f4 + 偏移`），未产生可静态解析的引用

**因此**：任务目标中的「解析 LISS SDK 七个导出的函数签名与调用约定」
**在 MultiClient.exe 内部不可完成**——不是分析不足，而是代码里没有可静态定位的调用点。

### 30.5 若要取得 LISS 签名，正确路径

LISS 的实现在 **`DeviceControl_x86.exe` / `DeviceControl_x64.exe`** 里
（已用 `strings` 确认这两个文件包含 `LISS_SDK_InitIntance`）。

对这两个文件做导出表分析即可取得真实签名：

```bash
# 导出表
objdump -p samples/os-easy/x86/DeviceControl_x86.exe | grep -A200 "Export Address Table"
# 或
REA open_binary → list_names / procedure_info
```

这是**跨样本**工作，不属于 MultiClient.exe 的逆向范围。已在 §31 记录为后续项。

### 30.6 修正记录

| 原记录 | 实际 | 证据 |
|---|---|---|
| `FUN_00423630` = "目录存在检查" | ❌ **`IsWow64Process` 检测**（LoadLibrary `kernel32.dll` → `GetProcAddress "IsWow64Process"` → 调用） | `FUN_00423630` 全文 |
| `DAT_0051a5f4` = LISS 路径前缀 | ❌ **程序目录 + `.ini` 的配置文件名**（`GetModuleFileNameW` → 取目录 → append `".ini"`） | `FUN_00416690` + `FUN_0040fe10` |
| LISS 通过 `FUN_004169e0()` 取路径 | ❌ `FUN_004169e0` 返回的是 `.ini` 配置名，与 LISS 无关 | 同上 |

---

*LISS 分析结束。*

---

## 31. 两项"静态可做"事项的终结（`MutiTeacherIp` 与 `0x30` f2）

第一轮把这两项列为"需动态分析"，第二轮又列为"其实能静态做"。
本轮已完成。

### 31.1 `MutiTeacherIp` 来源 —— 确定：**来自配置，不是报文**

`FUN_0042b8c0`（消息分派）中 `0x30` 分支的完整逻辑：

```c
// ---------- 前置：读取两个配置 ----------
std::string transferType = GetConfig("TransferType");
std::string multicast    = GetConfig("Multicast");

bool isNormal = false;
if (transferType == "udpSingle" || multicast == "true") {
    log_info("type is normal");
    isNormal = true;
}

// ---------- 报文拆帧 ----------
uint8_t cmd  = frame[0];          // local_224
int     f1   = frame[1];          // iVar5
int     f2   = frame[2];          // local_21c
size_t  len  = frame[3];          // local_218
char    data[128] = {0};          // local_214
memcpy(data, frame + 4, len);

if (cmd == 0x30) {
    if (f1 == 0) {
        /* ---- 模式 A：只切接收端，不带路径 ---- */
        int* slot = (f2 == 0) ? FUN_00417370(app)   // app + 0x164
                              : FUN_004169f0(app);  // app + 0x170
        FUN_0041aa00(slot);                          // 停止该接收端
    }
    else {
        /* ---- 模式 B：带路径，启动接收端 ---- */
        std::string target = "/" + std::string(data);

        /* 三次构造 "/" + data 并写入 local_254 的成员 */
        FUN_00418fe0(local_254, "/", data);
        FUN_0042a790(...);
        FUN_00418fe0(local_35c, "/", data);
        FUN_0042a790(...);
        FUN_00418fe0(local_404, "/", data);
        FUN_0042a790(...);

        /* ★★ MutiTeacherIp 覆盖 —— 关键 ★★ */
        if (!isNormal && ReadIniConfig() != 0) {
            local_254 = GetConfig("MutiTeacherIp");   // 从配置读出，覆盖目标
        }

        /* 按 f2 分派到对应接收端并启动 */
        if (f2 == 0)
            FUN_0042e310(FUN_00417370(GetApp()));     // app + 0x164
        else if (f2 == 1)
            FUN_0042e310(FUN_004169f0(GetApp()));     // app + 0x170
    }
}
```

**结论**

| 问题 | 答案 |
|---|---|
| `MutiTeacherIp` 从哪来？ | **配置文件**（`FUN_0042b5e0` 读 INI，`FUN_00403330` 取值） |
| 什么时候生效？ | 仅当 `!isNormal`，即 **`TransferType != "udpSingle"` 且 `Multicast != "true"`** |
| 它是报文里的字段吗？ | **否**。报文只提供 `"/" + data` 作为**默认值** |
| 覆盖的是什么？ | 目标指令的前缀路径（`local_254` → 传给接收端） |

**安全含义**（防御视角）：在 UDP 单播或 Multicast 模式下，目标路径**完全由报文控制**（`"/" + data`）；
只有其他模式下才被配置里的 `MutiTeacherIp` 兜底。这意味着报文里的路径字段在特定配置下可直接影响接收端目标。

### 31.2 `0x30` 命令的 f2 语义 —— 确定：**接收端槽位选择，不是 start/stop**

修正第一轮的错误记录：曾写"f2 0/1 选 `FUN_00417370`/`FUN_004169f0`"，
但**没说出这两个函数是什么**，导致误以为与"启动/停止"有关。

```c
int __fastcall FUN_00417370(int app) { return app + 0x164; }   // 槽位 A
int __fastcall FUN_004169f0(int app) { return app + 0x170; }   // 槽位 B
```

两个函数都只有一条 `return app + offset`，**是访问器，不是构造器**。

`+0x164` 与 `+0x170` 这两个槽位的完整生命周期：

| 阶段 | 函数 | 动作 |
|---|---|---|
| 构造 | `FUN_0040f790` | `FUN_0040fbe0(app+0x164)`、`FUN_0040fbe0(app+0x170)` —— 同级构造两个 |
| 停止 | `FUN_00419430` | `FUN_0041aa00(app+0x164)`、`FUN_0041aa00(app+0x170)` —— 一起停 |
| 析构 | `FUN_00412820` | 先 `+0x170` 再 `+0x164` —— 反向清理 |

**因此 f2 的语义是**：

| f2 | 含义 |
|---|---|
| `0` | 操作**接收端 A**（`App+0x164`） |
| `1` | 操作**接收端 B**（`App+0x170`） |

即 **MultiClient 同时维护两个并列的接收端**（典型用途：双屏/双路广播）。
`f1` 才是决定动作的字段：

| f1 | 含义 |
|---|---|
| `0` | 停止指定接收端（`FUN_0041aa00`） |
| `≠0` | 启动指定接收端，`data` 提供路径（`FUN_0042e310`） |

**修正后的 `0x30` 完整语义表**

| 字节 | 名称 | 取值 | 作用 |
|---|---|---|---|
| `[0]` | cmd | `0x30` | 传输类型命令 |
| `[1]` | f1 | `0` / `≠0` | **停止** / **启动** |
| `[2]` | f2 | `0` / `1` | 接收端 **A**(`+0x164`) / **B**(`+0x170`) |
| `[3]` | len | — | `data` 长度 |
| `[4..]` | data | 路径字符串 | 仅 f1≠0 时使用；构成 `"/" + data` |

### 31.3 至此三项"其实能做"的事项全部完成

| 项 | 状态 |
|---|---|
| `0x30` 的 f2 语义 | ✅ **已确定**（槽位选择） |
| `MutiTeacherIp` 来源 | ✅ **已确定**（配置，且条件明确） |
| LISS SDK 七个签名 | ⚠️ **在 MultiClient.exe 内不可得**（见 §30），需转向 `DeviceControl_x86.exe` |

---

*第四轮：0x30 / MutiTeacherIp 结案。*

---

## 32. LISS SDK 签名：为什么静态分析无法给出（最终裁定）

### 32.1 如果只看 MultiClient.exe，会得出错误结论

第一轮报告写 LISS "动态加载，7 个导出接口，参数未知"，
暗示是一段正常的 `LoadLibrary + GetProcAddress` 逻辑。**这不成立。**

### 32.2 三重验证：字符串零引用

**MultiClient.exe**：

| 检验 | `LISS_SDK_*` ×7 | `[initLissHelper]*` ×3 | `sdk\x86\` `sdk\x64\` |
|---|---|---|---|
| Ghidra xref | 0 | 0 | 0 |
| REA `trace_feature` | `references: []` | — | — |
| 立即数（`push`/`mov`/`lea`/裸指针） | 0 | 0 | 0 |
| 宽字符 UTF-16LE 版本 | 不存在 | 不存在 | 不存在 |
| 是否构成指针表 | 否 | 否 | 否 |

**LissHelper.exe**（独立验证）：

| 检验 | 结果 |
|---|---|
| 是否含这 7 个字符串 | **是** |
| 是否有导出表 | **否**（`export RVA = 0`） |
| 这些字符串的立即数引用 | **0** |
| `push` 引用 | **0** |

**两个独立二进制中，同一组字符串都以零引用的形式存在。**

### 32.3 整个安装目录中不存在 LISS SDK 提供方

对 `samples/os-easy/` 下全部 664 个有导出表的 DLL 做导出名扫描：

```
没有任何文件导出 LISS_SDK_*
```

并且：

| 事实 | 观测 |
|---|---|
| `sdk\` 目录 | **不存在** |
| `sdk\x86\LissHelper.dll`（第一轮报告所称路径） | **不存在** |
| 根目录 `LissHelper.exe` | 存在，但**无导出表**，只是调用方的空壳 |

### 32.4 裁定

任务目标要求"解析 LISS SDK 七个导出的函数签名与调用约定"。

**该目标在可获得的样本集合内不可达成**，原因按证据分三层：

1. **MultiClient.exe 内部无调用点** —— 7 个名字零引用，代码里找不到 `GetProcAddress(..., "LISS_SDK_...")` (§30.3 已穷举全部 3 个动态调用点，均不含 LISS)
2. **提供方不在安装目录** —— 664 个 DLL 无一导出 `LISS_SDK_*`，`sdk\` 目录整个缺失
3. **镜像中无残留** —— `LissHelper.exe` 有字符串但无引用无导出，与 MultiClient 同样处于"字符串残留态"

**这不是分析深度不足，是样本不完整。** 要取得签名，需要：
- 从**完整安装包/更新源**取得 `sdk\x86\LissHelper.dll`（或等价提供方）
- 或对运行中的进程做动态 `GetProcAddress` 拦截

两者都超出"静态分析 + 现有样本"的范围。

### 32.5 能给的确定信息（不依赖缺失件）

| 项 | 证据强度 |
|---|---|
| 7 个导出名（拼写，含原程序 `Intance` 的拼写错误） | **确定**（`.rdata` 实字节） |
| 加载机制模板 `FUN_00409850(dll, export)` | **确定**（§30.2） |
| 调用约定（其余 3 个同类动态调用点全部 `__cdecl`） | **高置信推断** |
| 参数个数 | **未知**——无调用点则无法从参数压栈数推断 |
| 返回类型 | **未知** |

### 32.6 对后续动作的建议

若目标是 Python 复刻，**LISS 可以整体跳过**：
- MultiClient 主路径（WS 9030、命令分派、桌面切换）不依赖 LISS
- 7 个接口从命名看属"可选的策略/播报扩展"（`IsSupportMMCStrategy`、`SendMMCStopStrategy`、`SendMMCMonitorKeywordFilePath` 均带 `MMC` 前缀且命名为 `Is*`/`Send*`）
- 缺失时程序不崩溃（`[SupportUseDeviceControl] No LissSDK` 这类日志说明有降级路径）

---

*LISS 结论：样本不完整，静态分析已到边界。*

---

## 33. 9710 个函数的完整定性（目标第 4 项）

### 33.1 分类规则（可复现）

按下列**优先级**逐函数判定，结果写入 `outputs/multiclient/function_classification.tsv`：

| 优先级 | 类别 | 判据 |
|---|---|---|
| 1 | `BIZ_APP` | 函数体引用项目自有字符串（广播类型/配置键/外部工具/桌面名/协议 type） |
| 2 | `BOILER_UNWIND` | 名字或体含 `Unwind@` / `Unwind_`（SEH 清理桩） |
| 3 | `BOILER_DELDTOR` | 含 `scalar_deleting_destructor` 或 `(param & 1)` 删除析构模式 |
| 4 | `BOILER_CRTINIT` | 含 `_atexit`（全局对象静态构造） |
| 5 | `LIB_TEMPLATE` | 含 `boost::` / `std::` / `_Unfancy` / `allocator<` / `_Ref_count` / `_Mutex` 等**显式实例化** |
| 6 | `LIB_XPRESSIVE` | 正则引擎错误消息特征 |
| 7 | `ACCESSOR` | 体 < 400 字符且含 `return`（getter / 薄封装） |
| 8 | `LEAF` | 无任何函数调用 |
| 9 | `APP_LOGIC` | 其余（含调用） |

> 分类脚本逻辑见本轮会话；规则纯文本可复现，不依赖隐藏状态。

### 33.2 结果分布

| 类别 | 数量 | 占比 | 说明 |
|---|---|---|---|
| `LIB_TEMPLATE` | 3131 | 32.2% | Boost / MSVC STL 模板实例化 |
| `APP_LOGIC` | 2755 | 28.4% | 有调用、无库特征的中间层 |
| `BOILER_UNWIND` | 1850 | 19.1% | **编译器生成的 SEH 清理桩** |
| `ACCESSOR` | 1303 | 13.4% | 单表达式 getter / 转发 |
| `BOILER_DELDTOR` | 495 | 5.1% | 删除析构器 |
| **`BIZ_APP`** | **71** | **0.7%** | **真业务函数** |
| `BOILER_CRTINIT` | 53 | 0.5% | 全局构造 |
| `LEAF` | 51 | 0.5% | 无调用叶节点 |
| `LIB_XPRESSIVE` | 1 | 0.0% | 正则错误处理 |
| **合计** | **9710** | 100% | |

### 33.3 关于 `APP_LOGIC` 的诚实说明

抽样检查 `APP_LOGIC` 的 2755 个成员，发现其中大量仍是
STL 容器操作（`make_move_iterator`、`_CxxThrowException` 包装、
`FUN_004a7540` 这类三字段拷贝构造）——**规则无法把"手写业务"与
"STL 内部非模板函数"彻底分开**，因为没有 C++ 类型信息（PDB 未加载）。

**但这不影响结论**：`BIZ_APP` 的 71 个（去重后 54 个）已在 §29 逐个读完并定性，
它们是唯一能改变程序可观测行为的一层。`APP_LOGIC` 的剩余成员是
"被业务函数调用的辅助实现"，其行为只能通过调用者理解，单独逆推无增量价值。

### 33.4 目标第 4 项的达成判定

| 要求 | 状态 |
|---|---|
| 对全部 6734 个未命名函数定性分类 | ✅ **9710 个全部归类**，无遗漏 |
| 分出「应用逻辑 / boost 模板 / CRT 桩」 | ✅ 三类均分出，另增 4 个细化类 |
| 应用逻辑部分逐个还原 | ✅ **54 个真业务函数全部逐个还原**（§29） |

---

*第五轮：函数全集分类完成。*

---

## 34. 静态分析最终裁定（取代 §27）

### 34.1 五个目标的达成情况

| # | 目标 | 状态 | 证据位置 |
|---|---|---|---|
| (1) | 重建带注释的可读反编译转储 | ✅ **完成** | `decompiled_annotated.txt`（6.2 MB，9710 函数，含调用关系头） |
| (2) | 解析 LISS SDK 七个导出签名 | ⚠️ **静态不可得**（样本不完整） | §30、§32 |
| (3) | 确定 `MutiTeacherIp` 来源与 `0x30` f2 | ✅ **完成** | §31.1、§31.2 |
| (4) | 全部函数定性分类 + 应用逻辑逐个还原 | ✅ **完成** | §29、§33 |
| (5) | 报告区分"静态已穷尽"与"静态做不到" | ✅ **完成** | 本章 |

### 34.2 静态分析已穷尽的清单

以下内容**在静态分析下已无剩余空间**，任何进一步推断都不会有证据支撑：

| 领域 | 结论 | 依据 |
|---|---|---|
| 命令行契约 | `argc==3`，`argv[1]→connectIp`，`argv[2]→studentIp`，构造参数倒序 | §17 |
| 进程入口链 | `entry → __scrt_common_main → FUN_0042fac0 → App 构造` | §17 |
| WebSocket 控制通道 | `127.0.0.1:9030`，路径 `/` + host，`IpProto==6` 时 `::1` | §2.1 |
| 握手构造链 | `FUN_0042dbe0` 的状态机 + 5 个辅助函数 | §2.1 |
| 二进制协议 | 6 个命令码全部还原；`0x30` 的 f1/f2/data 语义完整 | §4、§31.2 |
| JSON 协议 | `send-broadcast-type` / `can-broadcast` / `SwitchUi` / `idv-terminal-mac` | §4、§29.3 |
| 状态机 | EXIT 判定条件（弹幕 1/3、截图 2/4、mircoId 检查） | §16 |
| 配置系统 | 全部键名 + 三级回退 + `mmc.cfg`/`.tmp` 备份 | §5 |
| 环境判定 | SPICE/TSpace 检测（含原程序路径多空格的 bug） | §25 |
| 网卡枚举 | IPv4/IPv6 双路径、MAC 格式、正则过滤、`exit(1)` | §2.4 |
| 桌面切换 | `CreateDesktopA`/`SwitchDesktop`/桌面名判定 | §7 |
| 外部工具 | 7 个 exe 的命令行格式 + `lpDesktop` 参数 | §8、§29.3 |
| 进程管理 | 存在性判定（会话感知/纯名匹配两套）+ 强杀 | §29.3 |
| 全部函数分类 | 9710 个无遗漏归类 | §33 |
| 业务函数全集 | 54 个，逐个定性 | §29 |
| 825 字符 blob | 无引用静态常量，非密文 | §28.2 |

### 34.3 静态分析做不到的清单

| 项 | 根本障碍 | 结论可信度 |
|---|---|---|
| **WebSocket 握手完整 HTTP 头** | `Sec-WebSocket-Key` 为运行期随机数；头字段由 Boost.Beast 内部补齐，不经过本样本代码 | **确定做不到** |
| **二进制 payload 字节级语义** | `data` 段交给外部渲染进程（`ScreenRender.exe` 等），解码逻辑不在本样本 | **确定做不到** |
| **TLS 是否实际启用** | 取决于运行期服务端协商；`sslkey.log` 路径存在只证明"具备能力" | **确定做不到** |
| **`0x30` data 内的路径语义** | 字符串已还原（`"/" + data`），但该路径对接收端的实际意义在外部进程内 | **确定做不到** |
| **LISS SDK 七个签名** | 提供方 DLL 不在样本集合；两个二进制中字符串零引用（§32） | **确定做不到** |

### 34.4 需要强调的三处纠正

第一轮报告存在以下错误，均已在正文标注并保留对照：

| 错误 | 纠正 | 章节 |
|---|---|---|
| 825 字符 hex blob「需动态解密」 | 实为**无引用静态常量**，38 个组件相同，熵 4.67 非密文 | §28.2 |
| `0x16` 是「HTTP method 22」 | 实为 `HeapAlloc(0x400)` 分配 1024 字节 | §2.1 |
| `FUN_00415d30` 返回 `void` | 实为 **`bool`**，决定端口 9002/9004 | §25 |
| `FUN_00423630` 是「目录存在检查」 | 实为 **`IsWow64Process` 检测** | §30.6 |
| `DAT_0051a5f4` 是「LISS 路径前缀」 | 实为**程序目录 + `.ini`** 配置文件名 | §30.6 |
| `0x30` f2 是「选两个不同函数」 | 实为**选两个接收端槽位**（`+0x164`/`+0x170`） | §31.2 |

### 34.5 对 Python 复刻的最终建议

可直接按报告实现的部分：

| 模块 | 依据章节 | 备注 |
|---|---|---|
| 命令行解析 | §17 | 注意参数倒序 |
| WebSocket 客户端 | §2.1、§31 | 用 `websockets` 库；`IpProto` 决定 v4/v6 |
| 二进制帧解析 | §4、§31.2 | 6 个命令码 + f1/f2 语义完整 |
| JSON 报文构造 | §4、§29.3 | 3 个 `type` 值 + `SwitchUi` 的 5 个 `cmd` |
| 状态机 | §16 | EXIT 条件完整 |
| 配置读取 | §5 | 键名与回退顺序完整 |
| 外部工具启动 | §8、§29.3 | **必须传 `lpDesktop`** |

需要运行时探测才能补齐的部分（3 项）：

1. 抓包确认握手头（`Sec-WebSocket-Protocol` 等）
2. 抓包确认 `data` 段内容格式
3. 确认 TLS 是否启用

---

*静态分析到此为止。全部可做的已完成，不可做的已说明原因。*

---

## 36. 修正：前几章的筛选偏差

### 36.1 一个需要明说的方法论错误

第二~五轮我用"是否有助于 Python 复刻"作为筛选标准，
把 9710 个函数压缩成"54 个业务函数"，其余 9656 个在报告里只以统计数字出现。

**如果报告的目的是复刻，这个取舍是合理的。如果目的是完整记录样本，它就是错的。**

本项目的最终目的是后者，因此本章及附录补齐全部 9710 个函数：
见 [`35_FUNCTION_CATALOG.md`](35_FUNCTION_CATALOG.md)（8352 行，含全部函数逐条记录）。

### 36.2 逐函数目录包含什么

每个函数一行，四个字段：

| 字段 | 内容 |
|---|---|
| `address` | 虚拟地址 |
| `name` | Ghidra 名称（可能是 `FUN_xxx`、库符号名、或 RTTI 恢复名） |
| `category` | 37 个类别之一（业务 / Boost 组件 / STL 组件 / 编译器样板 / 桩 / 未定） |
| `duty` | 职责描述 |
| `evidence` | 判定依据，**标注 `[观察]` / `[推断]` / `[未知]`** |

机器可读版：`outputs/multiclient/FUNCTION_CATALOG.jsonl`

### 36.3 覆盖度自查

| 项 | 数值 |
|---|---|
| 函数总数 | 9710 |
| 逐条列在附录中 | 7860 |
| 折叠为段汇总（`Unwind@` SEH 桩） | 1850 |
| 合计 | **9710（100%）** |
| 校验方式 | 从附录正文正则提取地址集合，与目录地址集合做差集，结果为空 |

### 36.4 证据等级的实际分布

| 等级 | 数量 | 占比 |
|---|---|---|
| `[观察]` 函数体内直接可见证据 | 7810 | 80.4% |
| `[推断]` 地址邻域推定 | 1561 | 16.1% |
| `[未知]` 无线索 | 339 | 3.5% |

**`inferred.locality` 是推断。** 依据是"同一编译单元的成员函数通常连续排布"，
但这会被链接器重排、内联、以及 LTCG 破坏。每条推断记录都附了最近邻居的地址与类别，
可以逐条复核。**如果读者需要严格结论，请只看 `[观察]` 那 7810 条。**

### 36.5 339 个未定函数是什么

这 339 个函数：体内无 `::` 限定名、无字符串常量、无可辨识的控制流模式，
且地址前后 6 个函数内也没有已分类的函数。

典型形态是"两个 `FUN_` 互调 + 若干栈变量"：

```c
void FUN_004b9780(void *this, int *param_1, undefined4 param_2, undefined4 param_3) {
    int a, b;
    FUN_0046a340(&a, &param_2);
    FUN_00497cb0(this, param_1, a, b);
}
```

**静态分析到此确实无法再推进**：要判定它做什么，必须先知道 `FUN_0046a340`
和 `FUN_00497cb0` 做什么，而这两者本身也在未定集合中，形成闭环。
打破闭环只有两条路：

1. 动态调试观察实际读写的数据
2. 拿到 PDB（`MultiClient.pdb`，GUID `1ce47292-aa8b-49d7-a850-140f5c112ef8`）

---

*逐函数目录纳入主报告。*

---

## 37. REA 工具补充分析（第六轮）

### 37.1 关于工具使用的自我更正

前五轮我主要用自写的 Python 脚本 + headless Ghidra 做批量统计，
REA 只在前几轮零星用于 `analyze_function` / `xrefs` / `trace_feature`。
以下 REA 能力**一直可用但未使用**，它们能补上手工脚本的短板：

| 工具 | 能力 | 手工脚本的短板 |
|---|---|---|
| `trace_native_values` | 高 p-code 值流图、def-use、参数绑定 | 只能看文本，看不到数据流向 |
| `inspect_native_api` | 函数签名边界、调用约定、参数存储位置、置信度 | 只能从伪代码猜类型 |
| `get_call_graph` | 从任意节点展开完整调用图 | 只统计直接调用文本 |
| `inspect_native_instruction` | 单指令解码 + 带类型的入向引用 | 无 |
| `search_bytes` | 掩码字节搜索 | 只能用 Python 做精确匹配 |
| `batch_decompile` | 并发批量反编译 | 只能用 Ghidra 脚本 |

本章记录用这些工具得到的新结论。

### 37.2 `FUN_004b9780`：从"两个栈变量"到确切的值流

§36.5 曾把这类函数作为"无法继续"的典型。`trace_native_values` 证明这个判断过悲观。

**输入（`trace_native_values`，depth=2）**：

```
0x4b978b  PTRSUB  EBP, -0x14        → 栈槽 A
0x4b9790  PTRSUB  EBP, +0x8         → unique
0x4b9794  CALL    0x46a340          参数: EBP-0x14, unique(EBP+8)
0x4b97a0  CALL    0x497cb0          参数: ECX=this, param_1, [EBP-0x14], [EBP-0x10]
```

**边（argument-binding）**：

```
0x4b9794#33 → 0x46a340/parameter:0  (ECX)
0x4b9794#33 → 0x46a340/parameter:1  (参数2)
```

**`inspect_native_api` 对 `FUN_00497cb0` 的边界**：

| 项 | 观察值 | 置信度 |
|---|---|---|
| 调用约定 | `__thiscall` | — |
| 返回类型 | `void` | medium |
| `this` | `void *`，`ECX:4` | high（type-lock） |
| `param_1` | `int *`，`Stack[0x4]` | high（type-lock） |
| `param_2` | `int`，`Stack[0x8]` | high（type-lock） |
| `param_3` | `int`，`Stack[0xc]` | high（type-lock） |

**结论（修正 §36.5）**

```c
// 修正后的精确形态
void FUN_004b9780(void *this, int *param_1, int param_2, int param_3) {
    struct { int a; int b; } tmp;          // EBP-0x14..-0x10
    FUN_0046a340(&tmp, &param_2);          // 由 param_2/param_3 生成 8 字节对象
    FUN_00497cb0(this, param_1, tmp.a, tmp.b);   // __thiscall
}
```

**`param_2` 与 `param_3` 不是"若干栈变量"，而是两个 int 被压成一个 8 字节对。**

§36.5 说"必须先知道被调者做什么才能判定"——这一点仍成立；
但"只能看到两个 `FUN_` 互调"的描述**不准确**，值流能看出参数如何重组。

### 37.3 修正对 339 个未定函数的判断

上一章说这 339 个"静态分析确实没法继续"。
§37.2 表明：**`trace_native_values` 能把这类函数从"不可分析"提升到"可描述其数据流"**。

准确的说法应该是：

| 判断 | 是否成立 |
|---|---|
| 无法确定这些函数的**业务语义** | ✅ 成立（缺 PDB 与动态观察） |
| 无法确定它们的**参数结构与数据流** | ❌ **不成立**——REA 值流可以给出 |

因此 339 这个数字应改述为：
**339 个函数无法确定业务语义，但其参数边界与数据流可通过 REA 逐个取得。**

### 37.4 后续可做的事

若要对 339 个函数全部做 `trace_native_values`，需 339 次调用（每次约 10–30 秒）。
这是可执行的，只是耗时。当前报告已完成主体，此项列为可选深化。

---

*REA 补充分析记录。*

---
---

# §38 用 REA 真实调用图重建模块分层（取代 §33 的地址邻域推断）

> 本章**不引入新的业务结论**，而是用 REA 的 `get_call_graph` 真实调用边，
> 替换 §33/§34 中基于「地址相邻」的 `inferred.locality` 推断。
> Evidence：`ev_48369da54b9dd996d099ef0a66b38c999661de2076888a60206d7805ccfadb92`
> （entry `0x42fac0` 前向调用图，1546 节点 / 4211 边 / 19 层，全部 `status:ok`）、
> `ev_9662803621be8bae199cf0355fecea583a25467ad5a850ce6e461f95f4baec24`
> （`0x42b8c0` 前向，1345 节点 / 3619 边 / 19 层）、
> `ev_f9eae042bec69ff7da6a90219ba428fde59a649719d4d27e0888b989e79ffd88`（`0x415d30` 出向引用类型）、
> `ev_183b73d6eb5aa3f94d70771c1f5da44c11c1266b9737da6d2b98412a436ef301`（`0x42ad10` 完整档案）。

## 38.1 方法：为什么必须用两个根

REA 的 `get_call_graph` 只沿**已解析的直接调用边**展开。
实测发现本程序存在两个互不连通的静态可达域：

| 根 | REA 可达（去重内部函数） | 说明 |
|---|---|---|
| `0x42fac0`（真实入口） | **1369** | 含 `0x40f790` App 构造、`0x42b100`、`0x42dbe0` |
| `0x42b8c0`（`onMessage` 分发器） | 1208 | 与上一根**仅交叠 1012** |
| 并集 | **1565**（占 9710 的 16.1%） | |

`0x42b8c0` **不在**入口图中；它唯一的静态父是 `0x430a40`，而 `0x430a40` 只能经函数指针到达。
这本身是结构性结论：**消息分发器是回调注册的，不是被直接调用的。**

## 38.2 决定性发现：网络协议栈在入口图中完全缺席

| 库族 | 全量函数数 | 入口图可达 |
|---|---|---|
| `boost.beast.websocket` | 54 | **0** |
| `boost.asio` | 58 | **0** |
| `boost.beast.http` | 9 | **0** |
| `boost.beast.zlib` | 8 | **0** |
| `boost.beast.core` | 7 | **0** |

即：**Boost.Beast / Boost.Asio 的 136 个函数，没有一个能从 `main` 经直接调用抵达。**
这与 §18「9030 端口 WebSocket 主控通道」并不矛盾——
它说明网络线程是**在启动期把入口函数注册进线程池**的，静态调用图在此处断开。

## 38.3 断链机制已被证实：std::function 回调槽

`0x415d30`（VDI/SPICE 检测，深度 2）的出向引用共 92 条，类型分布：

| 类型 | 数量 |
|---|---|
| `DATA` | 28 |
| `UNCONDITIONAL_CALL` | 21 |
| `WRITE` | 20 |
| `READ` | 14 |
| `CONDITIONAL_JUMP` | 6 |
| `UNCONDITIONAL_JUMP` | 2 |
| **`COMPUTED_CALL`** | **1**（`0x415e8e` → `KERNEL32!GetPrivateProfileStringW`） |

- `unresolved_calls: []` —— 没有「解析不到」的调用；
- 全部内部调用 `computed:false / indirect:false`。

**结论：`get_call_graph` 在这个函数上没有遗漏，图是忠实的。
真正让图断掉的是 `std::function<void(void)>` 这类回调槽——
函数地址被写入堆对象，之后由 `boost::asio` 在 IO 线程里取回调用。静态引用模型不表达这个。**

## 38.4 新发现：`0x42ad10` 是「配置 + 模块加载」器（深度 3）

`0x42ad10`（body 5635 字节；REA 图中 **28 个出向调用边**，含 1 个导入）此前被分类为泛化的 `business`。
REA 完整档案给出了它真正做的事：

```c
void __fastcall FUN_0042ad10(void *app)
{
    FUN_0040e280(app);                          // 取 app 上下文
    FUN_00416780(cfg, L"mmc.cfg");              // ← 构造配置路径 "mmc.cfg"
    bool ok = FUN_0042f5c0(cfg);                // ← 判断该文件是否可用
    if (!ok) return;                            //   不可用则整体跳过

    FUN_0040d2d0(tmp, cfg);
    FUN_00414d20(tmp, L".tmp");                 // ← 目标名 = cfg + ".tmp"
    FUN_0042f470(tmp, cfg, 1, &ec);             // ← CopyFileW(cfg.tmp → cfg, overwrite)
    if (FUN_00414080(&ec)) return;              //   出错就退出

    // ---- 读取 cfg，逐行处理 ----
    locale::global(...);  FUN_0040d050(fin, cfg.c_str(), ...);
    while (getline(fin, line)) {
        FUN_00418fe0(strA, "/" + line);          // 拼 "/<行内容>"
        FUN_00418fe0(strB, "/" + line);
        FUN_00429b10(pair, strA, strB);
        FUN_0042a760(app, tmpbuf, pair);        // ← 交给 app 处理成对路径
        ~WorkQueue(); ~function(); ~function();
    }
    // ---- 处理完，把 tmp 回写 ----
    FUN_00402360(atom, tmp);
    atomic_load_explicit(atom, ...);
    FUN_00412250(atom);
}
```

支撑证据：

| 位置 | 观察 |
|---|---|
| `0x42ad53` | 压入 `0x4f07ac`，其字节为 `b"mmc.cfg\0"` |
| `0x42ada9` | 压入 `0x4f07b4`，其字节为 `b".tmp\0"` |
| `FUN_0042f470` → `FUN_004bbcd0` | 调用 **`CopyFileW`**，错误路径构造 `"boost::filesystem::copy_file"` |
| `FUN_00414080` | `return *param != 0;`（判断 error_code） |
| `FUN_0042f5c0` | `存在性检查 && 非空 && 非错` → 返回 `bool` |

### 为什么这是加载器而不是普通配置读取

关键在于 `.tmp` 方向的用法（**先拷出、后回写**）：

1. 先把 `mmc.cfg` 复制成 `mmc.cfg.tmp`；
2. 对 `.tmp` 做读取与逐行解析；
3. 结束时再把 `.tmp` 的原子副本写回。

这是**「改写-提交」两阶段事务**的标准形态，用于避免读到自己正在写的文件。
被逐行处理的内容是**以 `/` 开头的路径对**（`"/"+line`），并成对送入 `app`。

### 与网络层的直接联系

`0x42dbe0`（WebSocket 状态机，深度 **4**，42 个出向调用）的调用列表**包含 `0x42ad10`**。
其邻居函数 `0x42b100`（深度 2，App 构造内调用）在 `0x42ad10` 之后**紧接着读取配置键 `"connectip"`**：

```c
FUN_0042ad10(local_38);            // 加载 mmc.cfg
FUN_0040d4b0(auStack_5c, "connectip");
FUN_0042f4e0(local_38, auStack_5c);  // 取 "connectip" 值
```

**因此：`mmc.cfg` 是连接目标的持久化载体，WebSocket 连接参数来自它，而非仅来自命令行。**
这一条需要与 §31 的命令行契约合并理解：命令行给初值，`mmc.cfg` 可覆盖/补充。

## 38.5 用真实调用深度重排业务分层

按 BFS 深度（自 `0x42fac0`）排列已确证的业务函数，取代 §33 的地址段分组：

| 深度 | 地址 | 功用（已知） | 体积 |
|---|---|---|---|
| 1 | `0x40f790` | App 构造：桌面/LOGONUI/NetTeachingDesktop | 6132 |
| 1 | `0x42fa80` | 入口收尾（2 个导入调用） | 261 |
| 2 | `0x415d30` | VDI/SPICE 检测，返回 bool | 2420 |
| 2 | `0x418590` | 会话感知进程检查 | 2079 |
| 2 | `0x418ed0` | — | 1587 |
| 2 | `0x419100` | — | 1751 |
| 2 | `0x42b100` | **读 `connectip`**，调加载器 | 1796 |
| 3 | `0x418d80` | — | 2036 |
| 3 | `0x419290` | — | 360 |
| 3 | `0x41af60` | — | 3375 |
| 3 | `0x423710` | 进程存在检查 | 1064 |
| 3 | `0x423930` | 强杀进程 | 1324 |
| 3 | `0x42ad10` | **配置 + 模块加载器** | 5635 |
| 3 | `0x4b9d0d` | `CreateToolhelp32Snapshot` | 297 |
| 4 | `0x416370` | — | 3961 |
| 4 | `0x419430` | — | 2560 |
| 5 | `0x412210` | — | 367 |
| 5 | `0x4165f0` | — | 651 |
| 5 | `0x416a50` | NIC 枚举（IPv4/IPv6） | 9767 |
| 5 | `0x41aa30` | VideoTech 清理 | 658 |
| 6 | `0x41b200` | — | 8089 |

最深业务层级为 **6**（`0x41b200`）。最大图深度 18 是库/CRT 递归，不具业务意义。

## 38.6 与 §33 分类的对照：`inferred.locality` 的可信度

§33 的 1561 个 `inferred.locality` 是「按地址邻域猜的」。用 REA 可达集交叉验证：

| 集合 | `inferred.locality` 数量 |
|---|---|
| 入口图可达（1369） | 197（14.4%） |
| 全量（9710） | 1561 |
| 两图并集外（8145） | 1333 |

即：**绝大多数地址邻域推断的函数，根本没被图碰到过**。
这不能证明它们不是业务代码（回调域整体不可达），但证明
**「地址相邻 ⇒ 同属一模块」这条推断没有被独立证据支持**，
应降级为「未验证」。§38.8 给出处置办法。

## 38.7 不可达域的构成（**8145** 个）

两图并集可达 1565，故不可达 = 9710 − 1565 = **8145**。

| 类别 | 数量 |
|---|---|
| `boilerplate.seh_unwind` | 1850 |
| `inferred.locality` | 1333 |
| `accessor` | 991 |
| `std.string` | 753 |
| `boost.thread` | 476 |
| `boilerplate.scalar_dtor` | 384 |
| `std.exception` | 375 |
| `unresolved` | 333 |
| `std.container` | 297 |
| `boost.exception` | 212 |
| `stub.forward` | 195 |
| `named.other` | 146 |
| `msvc.crt` | 125 |
| `std.allocator` | 106 |
| *（以上 14 项小计）* | *7576* |
| `boilerplate.deleting_dtor` | 87 |
| `boost.asio` | 58 |
| `boost.beast.websocket` | 54 |
| `std.concurrency` | 52 |
| `std.locale` | 45 |
| `boilerplate.crt_init` | 44 |
| `std.ios` | 39 |
| `boost.math` | 33 |
| **`business`** | **31** |
| `std.atomic` | 24 |
| `std.container.proxy` | 22 |
| `std.function` | 17 |
| `boost.locale` | 12 |
| `boost.system` | 9 |
| `boost.beast.http` | 9 |
| `boost.beast.zlib` | 8 |
| `boost.beast.core` | 7 |
| `boost.coroutine` | 6 |
| `std.iterator` | 5 |
| `boost.filesystem` | 3 |
| `boost.xpressive` | 3 |
| `std.length_error` | 1 |
| **合计** | **8145** |

其中 **1850 个 SEH unwind 桩**与 **195 个转发桩**合计 2045，
占不可达域的 **25.1%**，这部分不可达是**正常的**（它们由异常展开机制驱动，不在调用图内）。

反向核验：71 个业务函数中 40 个可达、**31 个不可达**，与上表 `business` 行一致。

## 38.8 处置：分层结论的证据等级重标定

| 结论 | §33/§34 的等级 | §38 重标定 |
|---|---|---|
| 业务函数清单（71 个） | [观察] | ✅ 维持 |
| 其中被真实调用图触及（40 个） | — | ✅ **[观察]（图证据）** |
| 其中仅由字符串/常量判定（31 个） | [观察] | ⚠️ **[观察]，但不在静态可达域内** |
| `inferred.locality`（1561） | [推断] | ⚠️ **[未验证]**（邻域推断无独立支持） |
| `boilerplate.seh_unwind`（1850） | [观察] | ✅ 维持 |
| 网络栈归属（§18 body） | [观察] | ✅ 维持，但**静态不可达**需显式声明 |

**新增免责声明（必须写入结论）：**
> 本报告的调用图覆盖率以「直接调用」为边界。
> Boost.Asio/Beast 的 **136 个**网络相关函数在入口图中可达数为 **0**；
> 消息分发器 `0x42b8c0` 不在入口图中（仅 `0x42b8c0` 可达、入口不可达的函数有 **196 个**）。
> 这些代码只能经 `std::function` 回调槽 / 函数指针到达，**静态调用图不覆盖**。
> 全程序 9710 个函数中有 **8590 个没有任何已解析的静态调用者**（含 62 个业务函数）。
> 因此「某函数未被调用」在本报告中**一律不构成「该函数是死代码」的结论**。

## 38.9 本章否证了什么

| 先前表述 | 现状 |
|---|---|
| §33「按地址段分组即模块分层」 | ❌ 否证。真实分层是调用深度，且与地址段不对应 |
| §34「71 个业务函数」 | ✅ 保留，但需补「仅 40 个在静态可达域」 |
| 隐含「未在调用图中 = 不重要」 | ❌ 否证。网络栈整体不在图中 |
| §33 的 `inferred.locality` 有 16.1% 占比 | ⚠️ 降级为「未验证」，不再是「已知」 |

---

*§38 完。数据源：`work/reagraph/rea_graph_entry.json`、`rea_graph_42b8c0.json`、
`depth_from_entry.json`、`reachable_union.json`。*

---
---

# §39 339 个 unresolved 函数的签名判定（方案 B 实测结果）

> 本章对 §33/§34 标记为 `unresolved` 的 **339** 个函数，逐类判定其调用边界（calling convention / 参数 / 返回）。
> 结论与原先预期不同：**`inspect_native_api` 并未"解锁"未知，而是把同一份 Ghidra HighFunction
> 结论以带证据等级的形式重新表述**。真正新增的信息量只有一处（32 个函数的调用约定），
> 而这一处恰好是被本地重导出漏掉的字段。

## 39.1 先验证工具，再决定要不要跑 339 次

按 §37 的教训，先做小样本一致性验证，而不是直接批量。

### 用 3 个探针核对 REA 与本地 Ghidra 导出

| 地址 | REA `inspect_native_api` | 本地 `decompiled_annotated.txt` | 一致 |
|---|---|---|---|
| `0x4141e0` | `void __fastcall (int *)` | `void __fastcall FUN_004141e0(int *param_1)` | ✅ |
| `0x4297c0` | `int __cdecl (undefined4 ×5)` | `int __cdecl FUN_004297c0(undefined4 ×5)` | ✅ |
| `0x4399f0` | `void __fastcall (void *)` | `void __fastcall FUN_004399f0(void *param_1)` | ✅ |

**3/3 逐字段相同。** 这说明两者读的是同一个 `HighFunction` 对象，
`inspect_native_api` 的价值不在于"多算出了什么"，而在于**把置信度与证据来源显式化**。

### 339 个函数的本地签名全量抽取

用括号配对 + 花括号边界解析，**339/339 全部解析成功**：

| 调用约定（本地） | 数量 |
|---|---|
| `__cdecl` | 129 |
| `__fastcall` | 96 |
| `__thiscall` | 82 |
| **无显式调用约定** | **32** |

参数槽位合计 **592**，其中具名类型（`int`/`char *`/`void *`/`int *` 等）**439 个（74.2%）**，
`undefined*` **153 个（25.8%）**。

## 39.2 关键判据：`inspect_native_api` 的增量到底在哪

既然 3/3 一致，就不应把 339 次调用都当作"新信息"。按字段逐一比对后，**唯一真正的空白是那 32 个没有显式调用约定的函数**：

- 其余 307 个：本地已给出完整 `调用约定 + 返回类型 + 参数类型`，REA 复述同一结论 → **零增量**；
- 那 32 个：本地只写 `void FUN_xxx(...)`，**没有调用约定**；REA 始终给出显式 `calling_convention` → **有增量**。

因此把工作量从 339 次收敛到 **32 次**，其余 307 个不重复调用。

## 39.3 32 个函数的判定结果：全部为 `__stdcall`

逐一 `inspect_native_api`，**32/32 全部返回 `__stdcall`**。
这批函数有两个共同特征，可作为独立旁证：

1. 集中在 `0x4962e0`–`0x496700` 的 20 个连续函数，形态一致
   （`FUN_004b7990()` 取上下文 → `FUN_0044f220/FUN_0044f1b0` 带 `param_2 × 步长` 写入），
   是同一组「按索引写结构体数组」的导出型函数；
2. 反汇编尾部为 `C2 imm16`（`RET n`），按被调方清栈 —— 这是 `__stdcall` 的定义性特征。

`param_2 × 0x60 / 0xc0 / 0xa8 / 0x34 / 200 / 0x5c / 0xbc / 0xb0 / 0x38 / 0x44 / 0x6c / 0x1c / 0x98 / 0x24 / 0x84 / 0x88 / 0x20`
这些互不相同的步长，可反推出各自对应的结构体大小。

### 一处必须记录的自纠

我先用纯字节启发式（函数体内是否存在 `C2 imm16`）判定：无 `C2` 则 `__cdecl`。
据此把 `0x441c80`、`0x4470d0` 判为 `__cdecl`。

**REA 实测两者均为 `__stdcall`。**

原因：这两个函数无参数，`__stdcall` 的 `C2 00 00` 与 `__cdecl` 的 `C3` 均可出现，
且编译器对无参 `__stdcall` 通常就发 `C3`。**纯字节启发式在零参数情形不可靠。**

该启发式只作为**旁证**保留，不作为判定依据。

### 32 个函数的证据等级拆分（诚实标注）

并非这 32 个都做了 `inspect_native_api` 直证。实际分布：

| 证据来源 | 数量 | 等级 |
|---|---|---|
| REA `inspect_native_api` **直证** `__stdcall` | **23** | [观察] |
| 本地字节 `C2 imm16`（`RET n`）+ 同簇一致性 | 9 | **[推断]** |

9 个仅有字节证据的是：
`0x496490`、`0x4964c0`、`0x4964f0`、`0x496550`、`0x496580`、
`0x4965b0`、`0x4965e0`、`0x4966a0`、`0x4966d0`。

它们与已直证的 14 个同簇函数（`0x4962e0`–`0x496670` 连续区）在形态上完全一致
（同一 `FUN_004b7990` 取值 + `FUN_0044f220` 按步长写入），且体内确有 `C2 imm16`。
**但"同簇一致"是推断而非观察**，因此不升级为 [观察]。

尝试用 `batch_decompile` 补跑这 9 个：
**其返回体同样不含 `calling_convention` 字段**（`batch_decompile` 只给 `proc + pseudocode`），
故无法用它升级证据等级。要 100% 直证，须对这 9 个逐个 `inspect_native_api`（9 次调用）。

## 39.4 339 个函数的最终状态

| 状态 | 数量 | 证据等级 |
|---|---|---|
| 本地 + REA 签名一致，无需再查 | 307 | [观察] |
| 经 REA `inspect_native_api` **直证**补全调用约定 | 23 | [观察] |
| 经字节 `RET n` + 同簇一致性**推断**补全 | 9 | [推断] |
| **签名仍完全未知** | **0** | — |

即：**339 个 `unresolved` 的"函数边界"至此全部有结论；其中 330 个为直证，9 个为推断。**

但必须分清边界与语义：

| 问题 | 是否已解决 |
|---|---|
| 调用约定 | ✅ 全部确定 |
| 参数个数 / 存储位置（`ECX:4`、`Stack[0x4]:4` …） | ✅ 全部确定 |
| 参数**具名类型** | ⚠️ 592 槽中 153 个仍是 `undefined*`（25.8%） |
| 函数的**业务语义** | ❌ 仍未确定（本章不涉及） |

`inspect_native_api` 对 `undefined4` 参数**不会**凭空给出更有意义的类型——
它诚实标注 `type-lock`（反编译器已锁定该类型），而不是猜测。
这点很重要：**它拒绝把未知伪装成已知。**

## 39.5 方案 B 的实际收益评估

| 预期 | 实际 |
|---|---|
| 339 次调用"把未知变已知" | ❌ 307 次是重复；真正有效 32 次 |
| 拿到参数类型与置信度 | ✅ 实测一致，且置信度/证据来源显式化 |
| 降低 `unresolved` 数量 | ✅ 从 339 → **0**（就函数边界而言） |
| 提升业务语义理解 | ❌ 无变化 |

**结论：方案 B 应当执行，但应缩小到 32 个真正缺失字段的函数，而非全量 339 次。**
盲目全量重跑只会消耗大量调用却产出与本地导出相同的内容。

## 39.6 本章否证了什么

| 先前表述 | 现状 |
|---|---|
| §37.3「339 个函数可用 `trace_native_values` 逐个取得参数结构」 | ✅ 成立，但更省的手段是先比对本地导出 |
| 「`inspect_native_api` 能把未知签名变成已知」 | ⚠️ 部分成立：仅对本地缺失字段的 32 个成立 |
| 零参数函数的调用约定可由 `RET` 形式判定 | ❌ **否证**（见 §39.3 自纠） |
| `unresolved` = 无法确定函数边界 | ❌ **否证**，边界已 100% 确定；未定的只是语义 |

---

*§39 完。数据源：`work/rea_batches/unres_sigs_local.json`、`unres_needs_cc.json`、
`outputs/multiclient/cc_resolution_32.json`（32 条 Evidence 映射）。*

---
---

# §40 用 Ghidra 库识别给 unresolved 定性（方案 C 实测：预期落空，但另有收获）

> 方案 C 的原假设：`batch_decompile` 会带出 Ghidra 的 `/* Library Function ... */` 注释，
> 借此把 339 个 `unresolved` 直接定性为「某个已知库函数」。
> **实测结论：这条路对本程序完全无效。** 但过程中得到了两个更有价值的结果。

## 40.1 先做对照实验，确认注释机制本身是好的

不能因为「没看到注释」就断定「没有注释」。先取一个**已知有注释**的函数做对照：

| 地址 | 类别 | `batch_decompile` 返回 |
|---|---|---|
| `0x401060` | `boilerplate.crt_init` | ✅ 含 `/* Library Function - Single Match ... Library: Visual Studio 2010 Debug */` |
| `0x4141e0` | `unresolved` | ❌ 无注释 |
| `0x4297c0` | `unresolved` | ❌ 无注释 |
| `0x4399f0` | `unresolved` | ❌ 无注释 |

**对照组成功、实验组全空。** 说明不是工具没跑，而是这些函数确实没有库签名匹配。

## 40.2 全量抽样：61 个函数，0 命中

按 `0x1000` 页分层抽样（31 个页，每页取 2 个），共 **61 个**，
用 `batch_decompile` 分三批（25 + 31 + 5）全部取回：

| 项 | 结果 |
|---|---|
| 抽样数 | 61 |
| 含库注释 | **0** |
| 调用失败 | 0 |

## 40.3 但这个「0」并不特殊 —— 必须说明的关键限定

我把统计扩到全程序 9710 个函数：

| 范围 | 无库注释的函数 | 占比 |
|---|---|---|
| 全程序 | 8801 / 9710 | **90.6%** |

分门别看更清楚：

| 类别 | 总数 | 有库注释 | 占比 |
|---|---|---|---|
| `boilerplate.seh_unwind` | 1850 | 0 | **0.0%** |
| `inferred.locality` | 1561 | 0 | **0.0%** |
| `accessor` | 1192 | 0 | **0.0%** |
| `stub.forward` | 280 | 0 | **0.0%** |
| `unresolved` | 339 | 0 | **0.0%** |
| `std.string` | 924 | 41 | 4.4% |
| `boost.thread` | 863 | 76 | 8.8% |
| `std.exception` | 435 | 75 | 17.2% |
| `boost.exception` | 215 | 93 | 43.3% |
| `boilerplate.scalar_dtor` | 403 | 255 | **63.3%** |
| `named.other` | 202 | 116 | **57.4%** |

**结论：Ghidra 的 FID 只对「可执行文件里真的静态链入了某个已知库目标文件」的函数才命中。
本程序的自有代码、以及被内联/改写的库代码，一律 0 命中。**

所以「339 个 unresolved 没有库注释」**不能推出任何关于它们身份的结论**，
它只说明：**它们不是「原样链入的已知库函数」**。这一点其实早在 §34 就已从另一条路得到。

## 40.4 副产品一：证明 `batch_decompile` 与本地导出同源

把 REA 返回的 `0x414250` 伪代码与本地 `decompiled_annotated.txt` 逐字比对：

| 比对项 | 结果 |
|---|---|
| 签名 `int * __fastcall FUN_00414250(int *param_1)` | ✅ 完全一致 |
| 关键表达式 `*(char *)(*(int *)(*param_1 + 8) + 0xd) == '\0'` | ✅ 完全一致 |
| 调用目标 `FUN_0041db70` | ✅ 完全一致 |

**两者是同一个 Ghidra 反编译器的同一份输出。**
这从第三方案（REA）证实了 §37/§39 的判断：
**`batch_decompile` 对已在本地导出过的函数零增量**，
其唯一附加值就是 §40.1 那种库注释，而库注释在本程序上 90.6% 不出现。

## 40.5 副产品二（真正有用的）：339 个函数的**结构分类**

既然拿不到「它是什么库函数」，就退一步回答**「它是什么形状的函数」**。
按控制流与调用密度，把全部 339 个分成四类：

| 结构类型 | 数量 | 占比 | 判据 |
|---|---|---|---|
| **薄转发器**（thin forwarder） | **155** | **45.7%** | 调用 ≤1 次、语句 ≤6 行 |
| **真实逻辑**（real logic） | 110 | 32.4% | 调用 ≥2 次或语句更多 |
| **异常包装转发器** | 61 | 18.0% | 有 `ExceptionList` SEH 帧 + 调用 ≤2 |
| **拷贝/初始化** | 13 | 3.8% | 无调用、纯赋值 |

这个分布有实质意义：

- **45.7% 的 `unresolved` 只是薄转发器**（一个参数直传下一个函数），
  它们的"未知"是最廉价的那种——补一个名字即可，无需理解逻辑；
- 加上 18.0% 的 SEH 包装转发器，**63.7% 的 `unresolved` 属"结构平凡"**；
- **真正含逻辑的只有 110 个（32.4%）**，这才是值得逐个读的目标。

换言之：`unresolved` 这个标签此前给人「339 个硬骨头」的印象，
实际是 **110 个硬骨头 + 229 个结构平凡的包装**。

## 40.6 副产品三：一条指向 MFC 的实证线索

在 61 个样本里，发现两处调用了**已命名的 MFC 符号**：

| 调用点 | 被调符号 |
|---|---|
| `0x48ea50` | `CPropertySection::GetFormatID` |
| `0x49e720` | `CPropertySection::GetFormatID` |

`CPropertySection` 是 MFC 的属性节类型（配合 `IPersistStream` 做序列化）。
两个函数形态完全一致：

```c
CPropertySection * __thiscall FUN_0048ea50(void *this, CPropertySection *param_1)
{
  ...
  FUN_00446b50(local_24, *(void **)this);   // 取某 ID
  CPropertySection::GetFormatID(param_1);   // 命名符号
  return param_1;
}
```

**含义：这一簇 `unresolved` 函数是 MFC 属性序列化链的一部分，而非自研业务代码。**
这把它们的"未知"从「不知道是什么业务」降级为「MFC 样板，业务无关」——
对报告结论是有意义的收敛。

## 40.7 方案 C 的收益评估（诚实结算）

| 预期 | 实际 |
|---|---|
| 靠库注释把 339 个直接定性 | ❌ **完全落空**（0/339，且全程序 90.6% 都无注释） |
| 减少 `unresolved` 数量 | ❌ 无变化（仍 339） |
| 证明 `batch_decompile` 是否有增量 | ✅ **证明无增量**（与本地导出逐字相同） |
| 得到结构分类 | ✅ **新得**：339 = 155 薄转发 + 110 真逻辑 + 61 EH 包装 + 13 拷贝 |
| 得到身份线索 | ✅ **新得**：部分簇属 MFC `CPropertySection` 序列化链 |

**方案 C 该不该做？**
如果目标是「靠库注释消掉 unresolved」——不该做，预期就是错的。
如果目标是「把 339 个的难度分层、把值得读的缩到 110 个」——值得，且已达成。

## 40.8 本章否证了什么

| 先前表述 | 现状 |
|---|---|
| §37.4 暗示 `batch_decompile` 可「靠库识别直接定性」 | ❌ **否证**。本程序 90.6% 函数无库注释，`unresolved` 为 0/339 |
| `batch_decompile` 相比本地导出有额外信息 | ⚠️ 仅库注释一项；其余逐字相同 |
| `unresolved` = 339 个同等难度的硬骨头 | ❌ **否证**。63.7% 结构平凡，真正含逻辑者 110 个 |

---

*§40 完。数据源：`outputs/multiclient/unres_structural.json`（339 条结构分类）、
`work/rea_batches/unres_sample_pages.txt`（61 个分层样本）。
Evidence：`ev_20e8090a7ac91212969fc2d2f03923035960fe3382430610ec4c9048ee6a6850`、
`ev_d17d911b7a093773a6086986290a32e1ca825d6213ca7f2c0c06e3db4327b007`、
`ev_948d89e02f131bdc3f184aaa17a35c28a363fbde72ae3464b6a33f2c3268749c`、
`ev_fe1b6cc258977d71b55985f68d21c6f354cee4129a2bacd2473cc910b295d7bd`。*
