# 解锁动作实现

解锁页将键盘/桌面、网络、USB、服务与驱动四类运行时恢复动作集中展示，按本机状态标记可用性，并支持逐项或批量执行。动作定义在 `domain/unlock_plan.py`，执行器在 `features/unlock/actions.py`，平台原语在 `platform/win/`。

## 界面截图

![解锁页](/assets/images/screenshot-unlock.png)

*解锁页。*


## 1. 代码入口

| 模块 | 职责 |
| --- | --- |
| `app/gui/pages/unlock/tab.py` | 动作分组、状态刷新、循环执行、日志 |
| `domain/unlock_plan.py` | 动作 key、分组、顺序、风险和默认勾选 |
| `features/unlock/actions.py` | 将动作分派到平台后端，汇总结果 |
| `features/unlock/engine.py` | 键盘解锁循环节奏与停止控制 |
| `platform/win/keyboard_unlock.py`、`desktop_unlock.py` | 键盘 IOCTL 与桌面切换 |
| `platform/win/netlimit_ctl.py`、`usbflt_ctl.py`、`procfw_ctl.py`、`scm.py` | 网络策略、USB 过滤器、进程防火墙与服务控制 |

## 2. 动作清单

| 分组 | 动作 | 实现 |
| --- | --- | --- |
| 输入与桌面 | 键盘放行一次 | 向键盘设备发送放行 IOCTL |
| 输入与桌面 | 清特殊键掩码 | 发送 32 字节零填充，清除特殊键状态 |
| 输入与桌面 | 切回默认桌面 | `OpenInputDesktop` 与 `SwitchDesktop` 返回输入桌面 |
| 输入与桌面 | 清理 Kbd 别名 | 删除 LockKeyboard 遗留的 DosDevice 别名 |
| 网络 | 网络限制整块清零 | 将 OeNetLimit 的网络策略块整体写 0，并回读验证 |
| USB | USB 管控关闭 | 将 easyusbflt 内部开关置 0，放行设备 |
| USB | USB 存储重新枚举 | 请求 PnP 重新扫描 USB 存储 |
| 服务与进阶 | 停止 ProcFireWall | 发送停止控制码，停止进程事件推送 |
| 服务与进阶 | 停止 ssdtTookit | `sc stop ssdtTookit`，服务重启后可能恢复 |
| 服务与进阶 | 卸载 mmcprotect | `fltmc unload mmcprotect`，过滤器失活但镜像仍可能驻留 |

## 3. 执行流程

`survey()` 逐项调用只读检查，返回当前环境是否允许执行；页面据此显示状态和禁用不适用项。`run_one()` 对动作异常进行折叠，单项失败不影响其它动作；`run_many()` 按注册表顺序执行，并可通过停止事件中断。

键盘循环由 `KeyboardUnlocker` 在后台线程运行，每周期调用一次放行和可选特殊键清理；停止时等待当前周期结束。所有 IOCTL、SCM 和桌面操作通过可注入后端调用，便于在非 Windows 环境测试。

## 4. 验证与限制

- 结果只依据接口返回值和回读验证；`usb_stop()` 会在写入后读取状态，确认值变为 0；网络策略清零也会报告写入前后计数。
- 中止或失败时只记录本次动作结果，不回滚已经生效的其它动作。
- 动作需要管理员或特定驱动版本；驱动、设备版本不符时返回明确错误。
- 动作改变运行中状态，不修改磁盘文件；服务重启或系统重启后状态可能恢复。
- 平台原语测试位于 `tests/cases/unlock.py`，界面测试位于 `tests/gui/unlock.py`。

## 5. 相关文档

- [输入锁链与解锁流程](../../oseasy/reports/drivers/40_INPUT_LOCK_CHAIN.md)
- [解锁方案比较](../../oseasy/reports/drivers/50_UNLOCK_COMPARE.md)
