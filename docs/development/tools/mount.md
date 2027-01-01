# 挂载模块实现

挂载页把被控机目录映射为本机盘符，提供管理员共享、临时 SMB 共享和 WebDAV 代理三种方案。方案定义在 `domain/netdrive.py`，流程编排在 `features/mount/service.py`，平台命令在 `platform/win/netuse.py` 和 `webclient.py`。

## 界面截图

![挂载页](/assets/images/screenshot-mount.png)

*挂载页。*


## 1. 三种方案

| 方案 | 前置条件 | 对被控机的影响 | 实现 |
| --- | --- | --- | --- |
| 管理员共享 `admin_share` | 445 可达、管理员口令 | 无 | 直接 `net use` 连接 `\\host\C$` |
| 临时 SMB `smb_share` | 445、管理员口令、Agent 在线 | 新增共享，卸载时删除 | Agent 执行共享命令，再本机 `net use` |
| WebDAV `webdav` | Agent 在线、本机 WebClient 可用 | 无，不需要口令 | 本机 DAV 服务转给 Agent |

方案按“对被控机改动最少”排序；页面允许修改共享目录、只读权限、盘符和账号。WebDAV 端点只监听本机回环地址，使用随机用户名和口令，避免与本机其它 WebDAV 服务冲突。

## 2. 流程编排

`MountService` 统一处理检测、挂载、卸载与清理：

1. `probe()` 检查目标主机格式、端口、Agent 状态、本机 WebClient 准备情况和方案要求。
2. `diagnose()` 收集平台、管理员权限、目标 445/139 端口、已有 SMB 会话、盘符占用、WinHTTP 代理、Agent 状态等现场事实。
3. `mount()` 按方案建立共享或 DAV 端点，再调用 `net use` 建立盘符。
4. 任一步失败时，回滚已经创建的资源，例如临时共享、DAV 服务和认证策略。
5. `unmount()` 断开盘符，删除临时共享，关闭 DAV 服务并恢复被修改的 WebClient 配置。

`netdrive.py` 把常见 `net use` 错误码翻译成原因、下一步和是否可重试。例如 1219 表示同一目标存在另一个账号的会话，1327 表示空口令账号不能用于网络登录，1385 表示账号没有网络访问权限。

## 3. WebDAV 实现

`features/mount/webdav.py` 将 Agent 的文件能力封装成最小 WebDAV 后端：

- `DavBackend` 负责路径规范化、目录列表、属性、范围读取、写入、删除、重命名与复制。
- `DavHandler` 处理 OPTIONS、PROPFIND、GET、PUT、DELETE、MKCOL、MOVE、COPY。
- `DavServer` 在 `127.0.0.1` 的随机端口启动 HTTP 服务，卸载时停止。
- 所有远程文件操作都走同一条 Agent 连接，不额外在被控机开放端口。

WebClient 需要启动并允许本机回环访问；页面提供「准备 WebClient」处理相关服务与策略，并在卸载时尝试恢复原配置。

## 4. 界面与诊断

页面顶部选择方案、目标、盘符、账号、口令、共享目录和只读权限；中间提供检测、准备 WebClient、挂载、卸载、检查 Agent、诊断与复制报告；底部日志默认收起，有消息时自动展开。

诊断输出使用「原因 / 下一步 / 原始错误」的结构，WebDAV 与 SMB 的同号错误分别解释。挂载失败不会只显示原始错误码。

## 5. 限制

- 方案 1/2 依赖目标机 445 端口和有效的管理员凭据；Windows 默认禁止空口令账号网络登录。
- 方案 2 会在目标机留下一条临时共享，卸载前需确认它已删除。
- WebDAV 需要本机 WebClient；系统代理绕过列表不包含 `127.0.0.1` 时，DAV 访问可能被代理劫持。
- WebDAV 吞吐低于 SMB，适合不方便开共享或没有管理员口令的环境。
- 文件的复制、写入和删除权限取决于 Agent 身份与被控机文件系统权限。

## 6. 相关文档

- [使用教程](/guide/)
- [远程 Agent 实现](remote-agent.md)
