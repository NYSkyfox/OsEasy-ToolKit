# 其他工具实现

「其他」页包含广播画面直连和本机 IP 配置。前者绕过官方 `ScreenRender.exe` 接收组播 H.264 并本地播放；后者按机房惯例生成 IP、掩码、网关和 DNS，并调用系统命令应用。

## 界面截图

![其他页](/assets/images/screenshot-other.png)

*其他页。*


## 1. 广播画面直连

代码入口为 `app/gui/pages/other/cast.py`、`features/screencast/live.py`、`view.py`、`player.py`、`watchdog.py` 与 `domain/castproto.py`。

### 收流与重组

1. 根据教师机 IP 推导组播组 `229.1.<IP 第 3 段>.<IP 第 4 段>`，默认 UDP 端口 7778；可手工指定组播组。
2. 接收组播分片，按 16 字节私有头提取分片信息，交给 `Reassembler` 重组成整帧 H.264 Annex-B。
3. 有两种输出方式：
   - 直连：整帧 H.264 通过管道交给 ffmpeg 解码，画面尺寸和居中由本地窗口控制。
   - TS：封装为 MPEG-TS，在 `http://127.0.0.1:<端口>/live.ts` 提供本地视频流，兼容外部播放器。
4. 页面维护收流线程、播放进程和看门狗；画面长时间无新帧或收流异常时结束当前播放。

直连模式避免官方旧版 ffmpeg 的 SDL 输出在窗口缩放后不重建视口导致的画面错位；TS 模式用于兼容 VLC 等外部播放器。页面可自动监听新广播、自动拉起播放器，并支持复制直播地址。

播放窗口相关代码在 `app/gui/cast_window.py`，使用 ffmpeg 解码为 rawvideo 后由 Tk 显示；播放器进程与收流进程分离，切换方案时重建相应组件。

### 边界

- 只处理屏幕广播数据面，不改变 MultiClient 的锁键鼠或桌面切换行为；这两件事发生在 MultiClient 侧。
- 组播需要网络与交换机允许加入，跨 VLAN 或未开启 IGMP 时收不到画面。
- 直连播放要求可用的 ffmpeg；找不到时页面提示指定路径或切换方案。
- 只播放收到的分片数据，不负责解密、鉴权或录屏。

## 2. 本机 IP 配置

代码入口为 `app/gui/pages/other/net.py`、`domain/netplan.py` 与 `platform/win/netcfg.py`。

- 网卡列表来自 `list_adapters()`，配置读取使用 `show_config()`；后台任务返回后更新摘要。
- 输入座位号与前三级网段，`ip_for_seat()` 生成末段地址；`plan()` 按默认 /24 推荐掩码、网关与 DNS，并检查 IP 冲突、网关是否可达等明显问题。
- 页面先「预览命令」，再「应用（手动）」或「恢复自动获取（DHCP）」。命令构造使用 `netsh interface ip`，执行前展示将要运行的参数。
- 未连接或虚拟网卡会在日志中标注；修改失败时保留系统返回信息，不自动猜测结果。

## 3. 界面与日志

广播区和 IP 区共用一个右侧日志面板；收流、解码、播放器启动与网络设置都经后台任务执行，结果回到主线程。关闭页面时停止收流、播放进程和看门狗。

## 4. 验证与限制

- `tests/gui/other.py` 覆盖页面构造和主要交互；预览与命令生成由纯逻辑测试覆盖。
- 组播组推导基于教师机 IP，和频道号无关；频道号与掩码的关系见 [频道扫描报告](../../oseasy/reports/channelscan/01_FULL_REVERSE.md)。
- 本机 IP 修改需要管理员权限；预览命令不等于实际执行成功。
- 广播播放与 IP 修改是独立能力，可以在同一页面操作，但不会互相触发。

## 5. 相关文档

- [广播画面直连与 ffmpeg 补丁](../../oseasy/analysis/cast-window-resize.md)
- [屏幕广播链](../../oseasy/reports/screenbroadcast/00_OVERVIEW.md)
- [补丁模块实现](patch.md)
