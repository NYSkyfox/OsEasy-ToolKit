# 「广播画面直连」窗口一拉大就花屏：为什么，以及怎么补

> 1.28.20 更正：1.28.19 的这份文档把原因写成「ffmpeg 从没调用 `SDL_RenderSetViewport`」，
> 那是照**新版** `sdl2.c` 推的；学生端那份 ffmpeg 压根不是 sdl2 设备。下面按重新核实的事实重写。
> 症状与修法不变，缺的那一步换了名字。

结论先说：**不是流的问题，也不是解码的问题**，而是 ffmpeg 的 SDL 输出设备算了黑边、却没把黑边那块
画到屏幕上。具体到一个函数：`sdl_write_packet()` 末尾的 `SDL_UpdateRect()` 只推「画面矩形」，
`SDL_FillRect()` 刷黑的四周从不被推上屏 —— 那块就留着窗口里原来的像素，看着就是花屏。

## 1. 学生端那份 ffmpeg 走的是哪个 SDL 设备

| 事实 | 证据（`ghidra/samples/os-easy/ffmpeg.exe`） |
| --- | --- |
| 版本 `N-77953-gcc83177`，`libavformat 57.21.101`（2016 年初） | 二进制版本串 |
| 注册名 **`sdl outdev`** | 二进制里有该字符串；`sdl outdev` 是 `libavdevice/sdl.c` 的 AVClass 名 |
| 有 `icon_title` 选项 | `set SDL iconified window title` —— **只有** `sdl.c` 有这个选项，`sdl2.c` 没有 |
| 没有任何 SDL2 渲染 API | 找不到 `sdl2 outdev` / `SDL_CreateTexture` / `SDL_RenderCopy` / `SDL_RenderPresent` |
| `sdl2.c` 首次出现于 n3.2（2016-10） | 上游 git；这份构建早于它，因此只能用 `sdl.c` |

所以它是 **SDL 1.2 的输出设备**（`window_title` / `icon_title` / `window_size` / `window_fullscreen`
四个选项正好对上），不是 1.28.19 文档里说的 sdl2 那条链路。

## 2. 黑边是算了、也搬了，只是没画出去

`libavdevice/sdl.c`（n3.0 版，与这份构建同期）里三处，逐段看：

| 位置 | 做了什么 |
| --- | --- |
| `compute_overlay_rect()` | 就是等比 + 居中：按 DAR 算出 `overlay_rect.w/h`，再 `x = (window_width - w) / 2` |
| `event_thread()` 的 `SDL_VIDEORESIZE` | 更新 `window_width/height` → `SDL_SetVideoMode()` 按新尺寸重建 surface → 重新 `compute_overlay_rect()` |
| `sdl_write_packet()` | `SDL_FillRect(surface, clip_rect, 黑)` → `SDL_DisplayYUVOverlay(overlay, &overlay_rect)` → `SDL_UpdateRect(surface, rect.x, rect.y, rect.w, rect.h)` |

最后那句 `SDL_UpdateRect` 是 SDL 1.2 软件 surface **唯一把内容推到屏幕**的动作，而它只推
`overlay_rect` 这一块。`SDL_FillRect` 刷黑的四周从来没被推上去，于是那块保留着窗口里原来的像素
（上一帧、旧尺寸）—— 画面本身位置是对的，周围是残影，这就是「拉大就花屏」。

## 3. 一行补丁

SDL 1.2 的 `SDL_UpdateRect(screen, x, y, w, h)` 里 **w/h 传 0 表示「一直刷到窗口边缘」**，
所以整窗刷就是四个 0：

```c
/* libavdevice/sdl.c, sdl_write_packet() 末尾 */
-    SDL_UpdateRect(sdl->surface,
-                   sdl->overlay_rect.x, sdl->overlay_rect.y,
-                   sdl->overlay_rect.w, sdl->overlay_rect.h);
+    /* w/h 传 0：把 FillRect 刷黑的背景也推上屏，否则黑边区域永远留着上一帧 */
+    SDL_UpdateRect(sdl->surface, 0, 0, 0, 0);
```

## 4. 为什么会有这么个小 bug

- `sdl.c` 是 2011 年写的「能把画面显示出来就行」的最小输出设备，作者按「surface 与屏幕同步」的
  直觉只推画面矩形；对**不缩放、窗口不变**的用法，这个假设成立，所以一直没暴露。
- SDL 1.2 的软件 surface 下，`SDL_UpdateRect` 是唯一上屏路径：只推矩形 = 只画了画面。
- 上游 2016 年重写成 `sdl2.c`、改用 `SDL_RenderPresent()` 整帧呈现，这一类残影随之消失；
  但新版另有自己的毛病：它只缓存 `window_width/height` 两个整数、从不回读渲染目标的真实尺寸
  （没有 `SDL_GetRendererOutputSize`），窗口与渲染目标一旦不同步就错位。本机 5.1.9 上能复现。

换句话说：两种实现各有各的缺陷，不值得押在 ffmpeg 的窗口上 —— 这正好是 1.28.19 换呈现层的理由。

## 5. 三条补法，为什么不选前两条

| 方案 | 做法 | 代价 | 结论 |
| --- | --- | --- | --- |
| 重编 ffmpeg | 打上面那一行（或直接用带 sdl2 设备的新版） | 35 MB 静态 exe；GPL 合规；学校机还原卡；OsEasy 升级后要重打 | 不推荐 |
| 二进制补丁那份 `ffmpeg.exe` | 把 `SDL_UpdateRect` 调用前的 4 个参数改成 0（每条 3–4 字节） | 改的是厂商文件；升级即被覆盖；与工具箱「只在内存里改、随时可回滚」的取向冲突 | 不做 |
| **不改 ffmpeg，让矩形等于整窗** | `-vf scale…,pad…` 预烘黑边 + `-window_size` 钉死窗口 | 窗口不能再拉伸 | **1.28.19 的 ffmpeg 兜底档正是这么做的**，于是这个 bug 不显形 |
| **换呈现层** | 工具箱自己画 / VLC / ffplay | 多一个窗口或进程 | **1.28.19 默认档**，可自由拉伸、等比加黑边 |

## 6. 能复现到哪一步（诚实说明）

本机 ffmpeg 只编了 sdl2 设备（5.1.9），**没法复现 SDL 1.2 那条 `SDL_UpdateRect` 路径**；
这里复现的是「同一症状、不同成因」：sdl2 设备在窗口尺寸与渲染目标不同步时同样错位、同样留残影。

```bash
Xvfb :99 -screen 0 1600x1000x24 &
export DISPLAY=:99

# 1024x768 的测试图案：红框 + 网格，变形/错位一眼能看出来
ffmpeg -re -f lavfi -i "color=c=navy:s=1024x768:r=10,drawgrid=w=128:h=96:t=2:c=white@0.8,\
  drawbox=x=0:y=0:w=1024:h=768:color=red:t=8" \
  -f sdl -window_title CASTA "CASTA" &

WID=$(xdotool search --name CASTA | head -1)
xdotool windowsize $WID 1400 420      # 拉成宽扁
import -window $WID wide.png           # 截图看结果
```

| 走法 | 结果 | 证据 |
| --- | --- | --- |
| `ffmpeg ... -f sdl`（本机 sdl2 设备） | 画面偏左、右下留着上一帧的阶梯残影 | [`cast-resize-ffmpeg-sdl.png`](cast-resize-ffmpeg-sdl.png)、[`cast-resize-ffmpeg-sdl-tall.png`](cast-resize-ffmpeg-sdl-tall.png) |
| `ffplay` | 560×420 居中、左右黑边 | [`cast-resize-ffplay.png`](cast-resize-ffplay.png) |
| 工具箱自带窗口（1.28.19） | 560×420 居中、左右黑边；竖窗 520×390 上下黑边 | [`cast-resize-toolkit.png`](cast-resize-toolkit.png)、[`cast-resize-toolkit-tall.png`](cast-resize-toolkit-tall.png) |

自带窗口那两张分别在 1400×420 与 520×900 两种窗口下截取，状态日志同时给出
`box=(1400,420) → target/pump=(560,420)`、`box=(520,900) → (520,390)`，
证明「窗口尺寸 → 等比矩形 → 重新起解码」这条链真的跑通了。

## 7. 1.28.19 的做法（结论不变）

| 层 | 模块 | 干什么 |
| --- | --- | --- |
| 解码 | `features/screencast/view.py` | 按「目标像素尺寸」让 ffmpeg 解成 rgb24 裸帧（`scale` 滤镜负责缩放），`FramePump` 管进程与重开 |
| 呈现 | `app/gui/cast_window.py` | 黑底画布，把裸帧当 PPM 贴上去，按窗口大小算等比矩形并居中 |
| 选择 | `features/screencast/player.py` | 四种播放方式：自带窗口 / VLC / ffplay / ffmpeg-SDL（后者预烘黑边 + 钉死窗口） |

窗口尺寸变化时（`<Configure>`，去抖 250 ms）只需重开一路解码：`target` 变了才重启，
变化小于 4 像素就忽略。实测 960×540 贴图 91.8 fps；1400×420 窗口下稳定 22 fps。
