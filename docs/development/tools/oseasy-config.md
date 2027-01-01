# OsEasy 配置页实现

OsEasy 配置页定位安装目录，读取并保存 `skin/core.conf`，同时提供 MMPC 服务控制、角色标签和学生端密码修改。页面只负责表单，文件、签名和密码算法放在 `features/oseasy_config` 与补丁密码模块。

## 界面截图

![OsEasy 配置子页](/assets/images/screenshot-oseasy-config.png)

*OsEasy 配置子页。*

![服务子页](/assets/images/screenshot-oseasy-config-service.png)

*服务子页。*


## 1. 代码入口

| 模块 | 职责 |
| --- | --- |
| `app/gui/pages/oseasy_config/tab.py` | 安装目录、子页占位、共用日志 |
| `oseasy_config/core_config.py`、`form.py`、`network.py`、`password.py` | 配置、网络、密码表单 |
| `oseasy_config/service.py` | MMPC 服务状态与操作按钮 |
| `features/oseasy_config/conf.py` | `core.conf` 按行模型与原子写 |
| `features/oseasy_config/schema.py` | 11 个写入键、取值域与联动规则 |
| `features/oseasy_config/apply.py` | 配置收集、角色标记与保存 |
| `features/oseasy_config/passwd.py` | 学生端密码读写 |
| `features/oseasy_config/locate.py`、`service.py` | 安装目录与服务控制 |

## 2. core.conf 模型

`core.conf` 不是标准 ini：每行形如 `/Key/Value/`，存在无值键、GBK 编码、CRLF 行尾，且 `/MD5/` 依赖文件顺序。`CoreConf` 采用“保留全部原始行、只替换目标键”的模型，避免重写时丢失未知键。

保存流程：

1. 读取文件，按行分类为键值、无值、MD5、其它和空行。
2. 按页面/接口值更新 11 个受管键，按键名 ASCII 升序排列；未识别的行保留在末尾。
3. 用新的完整文本计算 `/MD5/`。
4. 首次保存生成 `core.conf.bak`，再写同目录 `.tmp`、`fsync`、`os.replace`。
5. 返回变更列表、签名和错误；失败不改目标文件。

## 3. 受管字段与联动

配置表包含 11 个可写键：

- 网络：`SearchType`、`channel`、`RemoteIp`。自动检测与手动设置二选一，保存时只写被选中一组。
- 协议：`IpProto`，取值 `0`/`6`。
- 场景：`GeneralEducation`、`IpAddressFilter`。
- 管控：`Limit`。
- 学生机界面：`ShowStuMainDlg`、`StuAutoStart`、`StuNavPos`、`StuNavShow`。

另有只读展示项 `LogLevel`、`ChannelSwith`。校验规则包括频道 1–30、IPv4 格式、IPv6 长度和枚举值；`ShowStuMainDlg=0` 时保存会把 `StuAutoStart` 强制为 0，行为与官方配置工具一致。

网络组由 `NetworkSection` 单独渲染，避免同时展示自动/手动两套可填输入而造成误操作。

## 4. 学生端密码

`/Password/` 使用 Crypto++ 兼容格式：salt、密钥检查值和密文体；算法为 Mash 200 轮、DES-EDE2-CBC 与 HMAC-SHA1，密钥材料从 `Student.exe` 中提取。页面可自动读取当前密码、写入新密码并重算 `/MD5/`。

密码写盘与配置写盘共用原子替换；读取失败、缺少密钥材料或密文损坏时抛出错误，由界面转为日志提示。

## 5. 本机角色与服务

- `TeaSide.ini` 的 `[TeaSide] Flag` 表示本机角色：`1` 为教师端，其余按学生端处理。该值只在 MMPC 服务启动时读取，修改后需要重启服务。
- 服务按钮按 `sc query MMPC` 的状态联动：存在且已停止时可启动/重启/删除，运行时停止/删除可用，服务不存在时只能创建。
- 创建服务使用安装目录下的 `MMPC.exe`，执行 `sc create MMPC binpath= ... start= auto displayname= MMPC`；删除前先停止服务并等待状态变为不存在。
- 服务操作需要管理员；非 Windows 平台或查询失败时按钮置灰。

## 6. 界面与日志

外层页提供安装目录输入、目录浏览、配置/服务子页和共用日志。配置表单使用标准 ttk 控件并跟随全局主题；服务操作在后台线程执行，日志通过线程安全方式回到主线程。保存或修改密码前会提示影响范围，配置生效依赖对应进程重新读取。

## 7. 验证与限制

- 单元测试覆盖 `core.conf` 解析、排序、签名、字段联动、密码加解密与服务状态解析。
- 测试和文档以 V10.9.1.5145 样本为参考；不同版本的键表或服务名可能变化。
- 修改 `core.conf` 只改变配置，不负责结束所有学生端进程；角色与 `Limit` 需要重启 MMPC。
- 保存会生成备份但不会自动清理其它 `.bak`；还原时需确认备份对应版本。

## 8. 相关文档

- [OsEasy 配置工具分析](../../oseasy/analysis/os-easy-config-tool.md)
- [MultiMediaConfig 分析](../../oseasy/reports/others/09_MULTIMEDIACONFIG_REVERSE.md)
- [补丁模块实现](patch.md)
