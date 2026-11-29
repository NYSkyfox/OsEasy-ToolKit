# OeNetLimit 停掉后能否不重启重新打开

日期：2026-11-29 · 环境：GitHub Actions `windows-latest`（Windows Server 2025，管理员）
样本：`samples/os-easy/OeNetLimit.sys`（44,568 B，x64，签名 Valid）

## 1. 结论

**不能。** 停掉之后，用户态没有任何手段让它重新加载，唯一办法是重启。

| 尝试 | 结果 | 说明 |
|---|---|---|
| `sc stop OeNetLimit` | ✅ 成功 | `STATE: STOPPED`，网络限制立即失效 |
| 直接 `sc start` | ❌ **错误 2** | `STATUS_OBJECT_NAME_NOT_FOUND` 的映射 |
| 再试一次 `sc start` | ❌ 错误 2 | 持续失败 |
| 清掉残留 WFP callout 后 `sc start` | ❌ 错误 2 | 两个残留 callout 删除返回 0，WFP 命中归零，但仍失败 |
| 删服务 → 重新 `sc create` → `sc start` | ❌ 错误 2 | 残留不在服务项里 |
| **换映像文件名**（`OeNetLimitAlt.sys` + 新服务名）→ `sc start` | ❌ **错误 31** | 说明另有内核态残留 |
| 探测 `\??\GLOBALROOT\Device\OeNetLimit` | 打不开（err 2） | **不是**设备名泄漏 |

## 2. 被否掉的假设（避免以后重复踩）

| 假设 | 否证 |
|---|---|
| 残留 WFP callout 挡住 `FwpmCalloutAdd0` | `FwpmCalloutDeleteByKey0` 返回 0、`netsh wfp show state` 里 GUID 命中 4→2→0，重启仍失败 |
| `\Device\OeNetLimit` 设备名泄漏 | 用 `\??\GLOBALROOT\Device\OeNetLimit` 直接问对象管理器：打不开 |
| 服务项被标脏 | 删服务重建、换服务名都失败 |
| 是权限问题 | `1052`/`2`/`31` 都不是 `0xC0000022`(→5)；服务 DACL 里 BA 有 `RP` |
| 换了文件名就能起 | 换名后变成 **31**（`STATUS_UNSUCCESSFUL`，即 DriverEntry 的 `InitWfp failed` / `CreateDevice failed` 分支返回码）|

## 3. 为什么（静态 + 运行时能确定的）

DriverEntry（`0x19008`）的顺序是：

```
IoCreateDevice(\Device\OeNetLimit)  →  IoCreateSymbolicLink(\DosDevices\OeNetLimit)
  → InitWhiteProcessList（白名单）
  → InitWfp（FwpmEngineOpen0 → SubLayerAdd → CalloutAdd×N → FilterAdd×11）
  → PsSetCreateProcessNotifyRoutine
  → DriverUnload = 0x16694
```

两个失败分支都返回 **`0xC0000001`（Win32 31）**；只有 `PsSetCreateProcessNotifyRoutine` 失败时会把它的
NTSTATUS 原样上抛——**第一次重启出现的 2 (`0xC0000034`) 就是它**。

也就是说：第二次加载时，`PsSetCreateProcessNotifyRoutine` 报「对象名未找到」，
随后每次失败又在内核里留下状态（换名后变成 31 即 `CreateDevice failed` 或 `InitWfp failed`）。
**要精确定位是哪一个内核对象，必须用 WinDbg（`!drvobj OeNetLimit 2` + 在 0x19008 下断点）**，
CI 里做不到——驱动只用 `DbgPrint`，没有 WPP/ETW。

## 4. 实际建议

| 场景 | 做法 |
|---|---|
| 只想临时解除网络限制 | `sc stop OeNetLimit`，不要管恢复；**到下次重启前限制一直关着** |
| 必须保留限制功能 | **不要停它**；停之前就要接受「只能重启恢复」 |
| 机房有还原卡 | 重启会连驱动安装一起还原，等于回到初始状态——这点反而省事 |
| 需要频繁开关 | 不可行，改用厂商控制台（`NetLimitInterface.dll` 走的是设备 IOCTL，不是 SCM） |

## 5. 复现

```bash
GITHUB_TOKEN=*** python3 scripts/ci/push_arp_verify.py
# Actions → oenetlimit / reopen → Run workflow
```

脚本 `ci/oenetlimit_reopen.ps1` 会依次做：启动 → 停 → 直接重启（复现 2）→ 清理 WFP 残留 → 重启 →
换映像名重启（复现 31）→ 设备对象探测，并把每步的 WFP 状态 XML 一起留档。
