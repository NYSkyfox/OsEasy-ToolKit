# 不重启能否停掉 OeNetLimit / easyusbflt

日期：2026-11-29 · 验证环境：GitHub Actions `windows-latest`（Windows Server 2025，管理员 + SYSTEM 双身份）

## 1. 一句话结论

| 服务 | 能否不重启停掉 | 依据 |
|---|---|---|
| **OeNetLimit**（WFP callout） | **能**（`sc stop` 成功） | 实测 `STATE: STOPPED`；只是之后**起不来** |
| **easyusbflt**（WDM 设备过滤器） | **不能** | SCM 1052 粘性 → 直接 `NtUnloadDriver` 被 `0xC0000061` 挡回 → 删服务也被 1072 卡住 |

## 2. OeNetLimit：本来就能停，别去 start 它

```
sc stop OeNetLimit      # 成功，STATE=STOPPED，网络限制立刻失效
sc start OeNetLimit     # 必然失败：ERROR 2（STATUS_OBJECT_NAME_NOT_FOUND 映射），
                        # 且失败后 \Device\OeNetLimit 泄漏，之后连启动都变 31
```

所以对 OeNetLimit：**停掉即可，不要再 start**；要恢复限制只能重启。

## 3. easyusbflt：三层都被堵死

### 3.1 SCM 层：1052 是粘性状态，不是权限

```
第一次 sc stop -> ControlService FAILED 1052
sc query        -> RUNNING (NOT_STOPPABLE, …)     ← 之后不再尝试
```

`1052` 不是任何 NTSTATUS 映射来的（runner 实测 `0xC0000010→1`、`0xC000004F→282`、
`0xC0000022→5`、`0xC0000120→995`，没有 1052），是 SCM 自己的「控制无效」。
服务 DACL 里 BA 有 `RP`（SERVICE_STOP），**不是拒绝访问**。

### 3.2 绕过 SCM 直调 NtUnloadDriver：被特权挡回

```
whoami: nt authority\system
AdjustTokenPrivileges(LUID=11, ENABLE) -> True, LastError=0
NtUnloadDriver -> 0xC0000061 (STATUS_PRIVILEGE_NOT_HELD, Win32 1314)
```

即使以 SYSTEM 身份、并确认 `SeLoadDriverPrivilege` 已启用，内核仍返回「特权未持有」。
（注意 LUID 是 **11**；写 10 是 `SeTakeOwnershipPrivilege`，会得到 1300 未指派 —— 这是排查中踩的坑。）

### 3.3 服务层：驱动还在跑时删不掉

```
sc delete easyusbflt -> DeleteService SUCCESS（标记为删除）
sc create easyusbflt -> ERROR 1072: The specified service has been marked for deletion.
sc start  easyusbflt -> ERROR 1058: … no enabled devices associated with it.
```

驱动对象仍在内核里，服务项被挂成 `DELETE_PENDING`，**重启前无法重建**。

## 4. 那还能做什么（按可靠度）

| 方案 | 效果 | 代价 |
|---|---|---|
| `sc config easyusbflt start= disabled` | 下次开机不再加载 | **需要一次重启**；还原卡环境下要用穿透/保护写入 |
| `sc stop OeNetLimit` | 网络限制立即失效 | 不能再 start，需重启恢复 |
| 禁用 USB 设备（`Disable-PnpDevice` / `devcon disable`） | 绕过 USB 管控 | 该 U 盘/设备不可用；不影响 easyusbflt 本身 |
| 用产品自己的 IOCTL 关闭管控 | 最干净 | 需要从 `easyusbflt` 的 `IRP_MJ_DEVICE_CONTROL`(0x167fc) 里逆出「放行」控制码 |
| 内核内存补丁 / 自写 unloader 驱动 | 能真正卸掉 | 需内核写原语，蓝屏风险，且违背驱动签名策略 |

**结论**：不重启的前提下，`easyusbflt` 只能「让它下次不启动」或「绕过它的功能」，
**无法卸下已加载的驱动对象**；`OeNetLimit` 可以直接 `sc stop`。

## 5. 还原卡场景的注意事项

1. 机房机器若启用了还原，`sc config … start= disabled` 这类改动**重启即被还原**；
   必须在还原卡的「保护/穿透」模式下写入，或改镜像。
2. 上表「需要一次重启」的方案，在不能重启的机器上等于不可用 —— 这也是为什么
   产品方把它做成「加载后不可停」是有意为之：管控不允许被管理员随手关掉。

## 6. 复现

```bash
GITHUB_TOKEN=*** python3 scripts/ci/push_arp_verify.py
# Actions → easyusbflt / force unload → Run workflow
```

脚本 `ci/force_unload.ps1` + `ci/unload_inner.ps1` 会：注册并启动驱动 → 以 SYSTEM 身份启用
`SeLoadDriverPrivilege`(LUID=11) → 直接调 `NtUnloadDriver` → 打印 NTSTATUS 与 `sc query` 状态。
