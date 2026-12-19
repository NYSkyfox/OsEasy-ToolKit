# 50 · 解锁方案实测对比：直连 IOCTL（我方）vs 原厂 DLL

> 2026-11-29 在 GitHub Actions `windows-latest`（Windows Server 2025）上真机执行，两个工作流各自独立跑一遍。
> 工作流：`win-unlock-ioctl`（run 46280309427）、`win-unlock-vendor`（run 46280309465）。
> 判据不是返回值，而是每一步之后**真实外网能不能通**（`http://www.msftconnecttest.com/connecttest.txt`）。

## §1 结论先行

| 问题 | 结论 |
|---|---|
| 我们的方案能不能关网/开网？ | **能**。`SET 0x122048` 只置 `+0x3F=1` → 外网立即断；整块 0xF534 全 0 → 立即恢复并回读全 0。 |
| 原厂方案能不能关网/开网？ | **能**。`OeNetlimit.dll!DisableInternet()` → 断；`!EnableNet()` → 恢复。`RC`/`Err` 与副作用无关。 |
| 两者内核侧是不是同一件事？ | **是**。原厂写进去的也是 `+0x3F=1`，我们写的也是 `+0x3F=1`。差别只在原厂多写了几个字节。 |
| 该不该改用 DLL？ | 单纯「临时放开/临时断网」不必；要**只放开外网而保留白名单**或**限速**时才需要 DL​L。 |

## §2 方案 A：直连 IOCTL（我方）

```
sc create OeNetLimit type= kernel start= demand binPath= System32\drivers\OeNetLimit.sys
sc start  OeNetLimit                 -> rc=0  STATE: 4 RUNNING
CreateFile("\\.\OeNetLimit")        -> ok
DeviceIoControl(0x122044, out=0xF534) -> 62772 字节，全 0，table_a_used=0
探测外网 -> HTTP 200 'Microsoft Connect Test' 0.3s        ← 基线
SET 0x122048 ← 全 0 但 +0x3F=0x01
探测外网 -> urlopen timed out / curl rc=28                ← 断网生效
断网瞬间 GET 回读 -> ['0x3f=0x1']                          ← 驱动里就这一个字节
SET 0x122048 ← 全 0
GET 回读 -> 全 0（nonzero_bytes=0）
探测外网 -> HTTP 200 0.0s                                  ← 恢复
```

## §3 方案 B：原厂 DLL

```
sc create / start OeNetLimit          -> 同上，RUNNING
LoadLibrary("OeNetlimit.dll")          -> 导出全部命中：
   EnableNet / DisableNet / DisableInternet / SetSpeed / GetSpeed /
   GetLimitSpeed / SetWhiteIP / SetBlackIP（另有 SetWhitePort/SetWhiteUrl/
   SetBlackPort/SetBlackUrl / EnableAntiArp / DisableAntiArp，未逐个试）
DisableInternet()        （0 参数，实测 argc=0 正确）
探测外网 -> 断（curl rc=28）
断网瞬间 GET -> 0x3f=0x1, 0x41=0x1, 0x45..0x48=0xFF×4
EnableNet()              （0 参数）
探测外网 -> 恢复（curl ok）
恢复后 GET -> 0x0b=0x4, 0x0f=0x0d, 0x41=0x1, 0x45..0x48=0xFF×4（0x3F 归 0）
```

## §4 逐项对比

| 维度 | 方案 A 直连 IOCTL | 方案 B 原厂 DLL |
|---|---|---|
| 驱动装卸 | `sc create` + `sc start` 即可，**不需要 INF**（实测 RUNNING） | 同左（DLL 也依赖驱动先起来） |
| 关网 | `+0x3F=1` → 断网（实测） | `DisableInternet()` → 断网（实测） |
| 开网 | 整块 0xF534 全 0 → 恢复，回读全 0（实测） | `EnableNet()` → 恢复，但**留下** `0x41=1` 与 `0x45..48=0xFF` |
| 写进驱动的差异 | 只写 `0x3F` 一个字节（断网）/ 全 0（放开） | 断网时额外写 `0x41=1` + IP 掩码全 FF（=一条「全 IP」黑名单）；放开时**不清**这两处 |
| 返回值可信度 | `DeviceIoControl` 返回 TRUE/FALSE + `GetLastError`，**明确** | 返回 `0x1_80055901` / `0x1_8006AC01`，`GetLastError`=0 —— **不能当状态用** |
| 依赖 | 只要 `\\.\OeNetLimit` 能打开 | 要 `OeNetlimit.dll` 在位、位数匹配（x64 进程只能加载 x64） |
| 参数形态 | 自备 0xF534 结构 | `DisableInternet()` / `EnableNet()` **0 参数**（实测 argc=0 正确，argc=1 未被采用） |
| 能表达「只放开外网、保留教师机白名单」 | ❌ 只能全放开 | ✅ `SetWhiteIP/SetBlackIP/SetWhitePort/SetWhiteUrl` |
| 能限速 | ❌ | ✅ `SetSpeed/GetSpeed/GetLimitSpeed` |
| 驱动升级后是否跟得上 | 结构变了就失效 | 跟驱动同版本更新，自动对 |

## §5 USB 侧（同一次实测）

```
sc create / start easyusbflt -> RUNNING
CreateFile("\\.\EasyUsbflt")  -> err=2（设备不存在）
easyusbctrl.dll 导出命中：EasyUsb_StopWorking / StartWorking / IsWorking /
                          IsIntall / IsDriverLoading
EasyUsb_StopWorking()      -> RC 576（非 0，同样因为设备没建起来）
sc stop easyusbflt         -> 1052 ERROR_INVALID_SERVICE_CONTROL
```

两条结论：

1. **两边都停在同一个前提上**：`easyusbflt` 的控制设备是**按需创建**的，runner 上没有受管 USB 设备，设备根本没建 → 谁都打不开。要真正比出高下，得插一个 U 盘（或让 PnP 造一个受管设备）。
2. 差别只在错误表达：我们拿到 `err=2`（打开就失败），DLL 拿到 `RC 576`（它自己封装过的码）。

## §6 本轮推翻/修正的三条旧结论

| # | 旧说法 | 实测 | 影响 |
|---|---|---|---|
| 1 | 「`+0x3F`/`+0x40` 是选表开关，清 0 会走表 A 并 DROP」 | **错**。全 0 状态 = **放行**（实测恢复上网）；`+0x3F=1` 单独即断网 | 文档与 `runtime_unlock` 注释已改；「整块清零」这个做法不变（更稳，能连黑白名单一起清） |
| 2 | 「`easyusbflt` 的 1052 是因为 StartType=1（system）」 | **不成立**。本次用 `start= demand` 建服务，`sc stop` 仍 1052 | 原因仍未定，见 `00_START_STOP_MATRIX.md` §4.1 已改为「未定」 |
| 3 | 「原厂 DLL 的返回值可以判断成败」 | **不行**。返回 `0x1_80055901` 这类值，`GetLastError()=0`，而副作用是真的 | 以后调 DLL 不能靠返回值，只能靠回读驱动状态或实测网络 |

## §7 对我们的选择意味着什么

- **保持现状是对的**：临时放开网络/USB 用直连 IOCTL，零依赖、错误明确、驱动升级也不怕结构变化（因为我们只写「全 0」这种最保守的形态）。
- **要补的不是「换成 DLL」，而是「补 DLL 能表达而我们不能表达的能力」**：限速上限、只放开指定 IP/端口/URL、反 ARP。
- 如果将来接 DLL，必须：① 位数匹配（x64 进程加载 x64 的 `OeNetlimit.dll`）；② 不信返回值，改回读 `0x122044` 或用真实探测确认；③ DLL 缺失时回落到现在的 IOCTL 路径。

## §8 复现方式

```
# 推送（含驱动与 DLL 二进制，走 Blobs API）
GITHUB_TOKEN=*** python3 scripts/ci/push_unlock_probe.py

# 或手动触发
gh workflow run win-unlock-ioctl.yml
gh workflow run win-unlock-vendor.yml
```

载荷：`ci/payload/`（`OeNetLimit.sys` 44568 B、`OeNetlimit.dll` 488592 B、`easyusbflt.sys` 51736 B、`easyusbctrl.dll` 72416 B）。
