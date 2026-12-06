# 「广播画面直连」窗口一拉大就花屏：为什么，以及 1.28.19 怎么修

先说结论：**不是流的问题，也不是解码的问题**，是 ffmpeg 的 SDL 输出设备（`-f sdl`）在
窗口尺寸变化后不重建渲染视口 —— 它按新窗口算出了目标矩形，却只清掉老视口范围，
于是画面偏出中心、新露出来的地方留着上一帧，看着就是花屏。

1.28.19 起工具箱把「呈现」从那份 ffmpeg 手里收回来：ffmpeg 只负责解码，画面由自己开的
窗口（或 VLC / ffplay）显示，等比与黑边由呈现层保证。

## 1. 学生端自带的那份 ffmpeg 是什么版本

| 项 | 实测（`ghidra/samples/os-easy/ffmpeg.exe`） |
| --- | --- |
| 版本 | `FFmpeg version N-77953-gcc83177`（2016 年初的 git 快照，早于 3.1） |
| libavformat | 57.21.101 |
| 文件 | PE32 i386，35 506 688 字节，静态链接了 SDL2 |
| `sdl` 输出设备的选项 | 只有 `window_title` / `window_size` / `window_fullscreen` |

只有三个选项，说明它是 `libavdevice/sdl2.c` 最早那一版：后来才补齐的
`window_x` / `window_y` / `window_borderless` / `window_enable_quit` 都没有，
「按窗口大小重算显示矩形」的逻辑更不会有。

## 2. ffmpeg 的 SDL 输出设备到底怎么画

以本机 ffmpeg 5.1.9 的 `libavdevice/sdl2.c` 对照（新版逻辑写得最全，**仍然能复现**）：

| 行 | 事实 |
| --- | --- |
| 200 | 窗口标志含 `SDL_WINDOW_RESIZABLE` —— 这个窗口天生可以被拖动缩放 |
| 266–273 | 收到 `SDL_WINDOWEVENT_RESIZED` / `SIZE_CHANGED` 后只更新 `window_width/height` 并重算 `texture_rect` |
| 110–134 | `compute_texture_rect()` 确实保持 DAR、居中 —— 所以「会加黑边」这段逻辑是有的 |
| 331–333 | 每帧 `SDL_RenderClear` + `SDL_RenderCopy(..., &texture_rect)` + `SDL_RenderPresent` |
| 288 / 324 | `av_image_fill_arrays(..., align=1)` 假定帧 stride 恰好等于 `width*bpp`，再据此塞进纹理 |

问题出在「清」和「画」用的坐标系不一致：它**从没调用过** `SDL_RenderSetViewport` 或
`SDL_RenderSetLogicalSize`，渲染视口停在窗口创建时的尺寸，而 `texture_rect` 已经按新窗口
算好了。结果是新矩形里的画面画得出来，老视口以外那片没人清（旧帧残留），起点也跟着视口走
（画面偏出中心）。2016 年那份更早的版本连 `texture_rect` 都没有，直接
`SDL_RenderCopy(..., NULL)` 把纹理铺满整窗 —— 连宽高比都不保。

## 3. 复现方法（Linux + Xvfb，十分钟）

本机 ffmpeg 编了 `--enable-sdl2`，所以这条路能原地验证：

```bash
Xvfb :99 -screen 0 1600x1000x24 &
export DISPLAY=:99

# 一段 1024x768 的测试图案：红框 + 网格，变形/错位一眼能看出来
ffmpeg -re -f lavfi -i "color=c=navy:s=1024x768:r=10,drawgrid=w=128:h=96:t=2:c=white@0.8,\
  drawbox=x=0:y=0:w=1024:h=768:color=red:t=8" \
  -f sdl -window_title CASTA "CASTA" &

WID=$(xdotool search --name CASTA | head -1)
xdotool windowsize $WID 1400 420      # 拉成宽扁
import -window $WID wide.png           # 截图看结果
```

同样的窗口尺寸下换三种呈现方式：

| 走法 | 结果 | 证据 |
| --- | --- | --- |
| `ffmpeg ... -f sdl` | 画面偏左、右下留着上一帧的阶梯状残影 | [`cast-resize-ffmpeg-sdl.png`](cast-resize-ffmpeg-sdl.png)、[`cast-resize-ffmpeg-sdl-tall.png`](cast-resize-ffmpeg-sdl-tall.png) |
| `ffplay` | 560×420 居中、左右黑边，内容一点不变形 | [`cast-resize-ffplay.png`](cast-resize-ffplay.png) |
| 工具箱自带窗口（1.28.19） | 560×420 居中、左右黑边；竖窗 520×390 上下黑边 | [`cast-resize-toolkit.png`](cast-resize-toolkit.png)、[`cast-resize-toolkit-tall.png`](cast-resize-toolkit-tall.png) |

自带窗口那两张是在 1400×420 与 520×900 两种窗口下截的，状态日志同时给出
`box=(1400,420) → target/pump=(560,420)`、`box=(520,900) → (520,390)`，
证明「窗口尺寸 → 等比矩形 → 重新起解码」这条链真的跑通了。

## 4. 为什么不能只靠改 ffmpeg 参数

| 想法 | 为什么不成立 |
| --- | --- |
| 加 `-vf scale/pad` 把黑边烘进画面 | 黑边按「某一个」窗口尺寸烘，窗口一拉，烘好的黑边跟着被拉伸，又变形了 |
| 用 `-window_size` 固定窗口 | 能止住花屏（1:1 显示时看不出问题），但用户就再也不能拉窗口 |
| 换 `ffplay` | ffplay 行为是对的，但学生端安装目录里**只有 ffmpeg.exe，没有 ffplay.exe** |
| 打补丁改 ffmpeg.exe | 学校机器上有还原卡，且这不是我们要解决的问题 |

`window_size` 这一档仍然保留（播放方式选「ffmpeg 的 SDL 窗口」时会把黑边烘进画面并把窗口
钉死），作为「三样都没有」时的兜底。

## 5. 1.28.19 的做法

把职责拆成三层：

| 层 | 模块 | 干什么 |
| --- | --- | --- |
| 解码 | `features/screencast/view.py` | 按「目标像素尺寸」让 ffmpeg 解成 rgb24 裸帧（`scale` 滤镜负责缩放），`FramePump` 管进程与重开 |
| 呈现 | `app/gui/cast_window.py` | 黑底画布，把裸帧当成 PPM 贴上去，按窗口大小算等比矩形并居中 |
| 选择 | `features/screencast/player.py` | 四种播放方式：自带窗口 / VLC / ffplay / ffmpeg-SDL，各自拼命令行 |

窗口尺寸变化时（`<Configure>`，去抖 250 ms）只需重开一路解码：`target` 变了才重启，
变化小于 4 像素就忽略，避免拖动时反复起进程。实测 960×540 贴图 91.8 fps、
1400×420 窗口下稳定 22 fps（受源帧率与 tk 事件循环限制），够用。

## 6. 复现这次修复

```bash
cd OsEasy-ToolKit
# 用循环出流的本地 TS 冒充教师机（真实环境是 229.1.x.y:7778 组播）
python3 -m http.server 18080 &        # 或任何能把 /live.ts 一直吐下去的服务
python3 -c "from oseasy_toolkit.app.gui import cast_window as W; print(W.RESIZE_DEBOUNCE_MS)"
```

`tests/smoke.py` 里的「其他-自带窗口(等比/贴图/解码管道)」覆盖等比计算、PPM 头、
解码命令与四种播放方式的命令行；`tests/gui_smoke.py` 里则直接断言 1400×420 窗口下
画面坐标是 `(420, 0)`、520×900 下是 `(0, 255)` —— 也就是「居中」这件事本身。
