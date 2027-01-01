# VOI 还原模块实现

VOI 页读取并修改客户端驱动维护的磁盘还原元数据，提供策略补丁、客户端重启与日志查看。还原数据不在 ini 或注册表中，而是驱动返回的二进制结构，因此实现重点是偏移校验、写入前备份和回读确认。

## 界面截图

![VOI 概览](/assets/images/screenshot-voi.png)

*VOI 概览。*

![VOI 还原模式](/assets/images/screenshot-voi-mode.png)

*VOI 还原模式。*


## 1. 模块分工

| 模块 | 职责 |
| --- | --- |
| `app/gui/pages/voi/` | 概览、还原模式、策略与补丁、组件与日志四个子页 |
| `domain/voi_os.py` | `VP_OS_INFO` 字节结构与还原类型解析 |
| `platform/win/voi_ctl.py` | 设备 IOCTL、服务状态、客户端目录与重启 |
| `features/voi/restore.py` | 读取、备份、写入、回读与失败回灌 |
| `features/voi/patch.py` | ImageManageHelper 6 个策略写入点补丁 |
| `features/voi/state.py` | 首页摘要与整页快照 |
| `features/voi/logs.py` | 日志定位、尾部读取与关键词筛选 |

## 2. 数据结构与读取

`VP_OS_INFO` 大小为 `0x87D6`，磁盘数组从 `0x34C` 开始，每条记录步长 `0xC91`，最多 10 条。第 i 条记录的还原类型位于 `+0xFD5 + i*0xC91`，还原日期位于 `+0xFD6 + i*0xC91`。字段一旦错位，驱动可能校验失败并触发蓝屏，因此解析代码集中在 `domain/voi_os.py`，由单元测试覆盖偏移。

读取链路：`VH_GetCurOsInfo` → `VkCtrl!VK_GetOsInfoArray` → `DeviceIoControl(\\.\VOiKernel, 0x222030)`。编辑模式读取同一设备的 `0x222030`；写入使用 `0x222038`。

## 3. 写入与回滚

`restore.apply()` 的顺序固定：

1. 读取当前结构并检查管理员权限。
2. 计算目标磁盘的类型与日期，生成差异预览。
3. 先把原始 `0x87D6` 字节写入 `outputs/voi`，同时保存解析结果 JSON；备份失败即停止。
4. 调用 `VH_UpdateOsInfo` 写入。
5. 回读并逐盘比较目标字节；不一致时用备份原样写回，并报告两次结果。

比较只针对目标字段，不比较整块：驱动会回填部分内部字段，整块比较会误判并触发回滚。`rollback()` 使用已有备份的原始字节写入，不根据当前值推算。

## 4. 策略补丁

客户端获取服务端策略后会通过 `ImageManageHelper.dll` 把还原类型与日期写入 OS 记录。`features/voi/patch.py` 在 DLL 中定位 6 个 7 字节写入指令，并替换为 NOP：系统盘与两个数据盘各有一条类型写入和一条日期写入。只补类型不补日期会留下半个补丁，因此两类站点必须同时处理。

补丁只影响用户态 DLL，不修改驱动；该 DLL 位于受还原保护的磁盘，重启还原后补丁可能消失，需要重新应用。补丁前需要核对 DLL 哈希，未知版本按偏移写入会被拒绝。

## 5. 客户端重启与日志

- VoiClient 服务在部分环境中不接受停止控制，页面的重启流程先结束 VoiClient 进程树，再尝试 `sc start`；服务被禁用时按登记的可执行路径直接拉起。
- 日志页只读取末尾 512 KiB，支持按还原、策略关键词筛选，并单独提取 `ImageManage.log` 中的策略请求和还原结果。
- 概览页提供 dump 导出、退出编辑模式和复制信息；所有操作结果写入右侧日志。

## 6. 验证与限制

- 单元测试位于 `tests/cases/voi.py`，覆盖结构偏移、写入回滚、补丁站点和状态摘要。
- 真实写入依赖 VOI 驱动与管理员权限；非 Windows 环境只能验证解析与补丁逻辑。
- 还原类型最终受服务端策略控制；服务端在线时修改可能被覆盖。
- 策略补丁与驱动写入都有系统级风险，必须在虚拟机或可恢复环境中验证。

## 7. 相关文档

- [VOI 还原模式分析](../../oseasy/analysis/voi-restore-mode.md)
