# ffmpeg.exe 的「整窗刷」补丁：定位、字节与 end-to-end 验证

对象：`<学生端安装目录>\ffmpeg.exe`，`FFmpeg version N-77953-gcc83177`（2016 年初，
`libavformat 57.21.101`，PE32 i386，35 506 688 字节，静态链 SDL 1.2）。

要修的现象：用 `ffmpeg -f sdl` 播放广播画面时，**把窗口拉大就花屏** —— 画面偏出中心，
周围留着上一帧的残影。原因见 [`cast-window-resize.md`](cast-window-resize.md)：
`sdl_write_packet()` 末尾的 `SDL_UpdateRect()` 只把「画面矩形」推上屏幕，
`SDL_FillRect()` 刷黑的四周永远上不去。

## 1. 定位过程（为什么能确定就是那一条 call）

这份 exe 是 strip 过的，没有符号。用「数据表 → 函数指针 → 反汇编」三步定位，全程只看文件：

| 步骤 | 做法 | 结果 |
| --- | --- | --- |
| 1 | PE 头取节表（`.text` va 0x1000 / raw 0x400 等），`ImageBase = 0x400000` | —— |
| 2 | 在 `.rdata` 找字符串 `SDL output device`（VA `0x1e1e8df`），再在 `.data` 找指向它的 4 字节指针 | 命中 VA `0x1dc5344` |
| 3 | 该指针是 `AVOutputFormat.long_name`（+4），故结构体基址 = `0x1dc5340`；读表得 `name → "sdl"`、`video_codec = 0x0e(RAWVIDEO)`、`flags = 0x481`（NOFILE\|VARIABLE_FPS\|NOTIMESTAMPS） | 与 `ff_sdl_muxer` 完全吻合 |
| 4 | 结构体 +48/+52/+56 = `write_header/write_packet/write_trailer` | `0x42dc30 / 0x42df10 / 0x42d5e0` |
| 5 | 反汇编 `0x42df10` | 先 `SDL_LockMutex` → `SDL_MapRGB` → `SDL_FillRect(surface,&clip_rect,黑)` → `SDL_LockYUVOverlay` → 拷 pixels/pitches → `SDL_DisplayYUVOverlay(overlay,&overlay_rect)` → 见下 |

`sdl_write_packet` 的尾部（VA `0x42e016`–`0x42e047`）：

```asm
42e016: 0f b7 43 26   movzwl 0x26(%ebx),%eax   ; overlay_rect.h
42e01a: 89 44 24 10   mov    %eax,0x10(%esp)
42e01e: 0f b7 43 24   movzwl 0x24(%ebx),%eax   ; overlay_rect.w
42e022: 89 44 24 0c   mov    %eax,0xc(%esp)
42e026: 0f bf 43 22   movswl 0x22(%ebx),%eax   ; overlay_rect.y
42e02a: 89 44 24 08   mov    %eax,0x8(%esp)
42e02e: 0f bf 43 20   movswl 0x20(%ebx),%eax   ; overlay_rect.x
42e032: 89 44 24 04   mov    %eax,0x4(%esp)
42e036: 8b 43 04      mov    0x4(%ebx),%eax    ; surface
42e039: 89 04 24      mov    %eax,(%esp)
42e03c: e8 75 0c b3 00  call  0xf5ecb6        ; SDL_UpdateRect(screen,x,y,w,h)
42e041: 8b 43 34      mov    0x34(%ebx),%eax   ; 收尾
42e047: e8 d4 37 b4 00  call  0xf71820        ; SDL_UnlockMutex
```

五个参数从 `(&screen, x, y, w, h)` 这么排，且 x/y 用 `movswl`（`Sint16`）、w/h 用 `movzwl`（`Uint16`）
—— 与 `SDL_Rect {Sint16 x,y; Uint16 w,h;}` 的类型宽度一致，可以确定不是别的东西。

## 2. 补丁：把四个参数压成 0

SDL 1.2 的 `SDL_UpdateRect(screen, x, y, w, h)`：**w/h 传 0 表示「一直刷到窗口边缘」**
（源码里就是 `if (w == 0) w = screen->w;`），所以 `(0,0,0,0)` 等于整窗刷。

四处「取字段」各 4 字节，改成 `xor eax,eax; nop; nop`（`31 c0 90 90`）；后面的 `mov %eax,xx(%esp)`
自然写入 0。文件长度不变、不移动任何地址、不动任何 call。

| 站点 | 文件偏移 | 原字节 | 新字节 |
| --- | --- | --- | --- |
| h 归零 | `0x2d416` | `0f b7 43 26` | `31 c0 90 90` |
| w 归零 | `0x2d41e` | `0f b7 43 24` | `31 c0 90 90` |
| y 归零 | `0x2d426` | `0f bf 43 22` | `31 c0 90 90` |
| x 归零 | `0x2d42e` | `0f bf 43 20` | `31 c0 90 90` |

实际只有 **16 个字节**变化（与原文件逐字节比对的差异集就是这 16 个偏移），其余 35 506 672 字节原样。

## 3. end-to-end 验证（wine 8.0 + Xvfb，真跑那份 exe）

```bash
Xvfb :99 -screen 0 1600x1000x24 & export DISPLAY=:99
SRC='color=c=navy:s=1024x768:r=10,drawgrid=w=128:h=96:t=2:c=white@0.8,\
  drawbox=x=0:y=0:w=1024:h=768:color=red:t=8'

wine ffmpeg.exe -f lavfi -i "$SRC" -f sdl -window_title TEST TEST &
WID=$(xdotool search --name TEST | head -1)
xdotool windowsize $WID 1400 420;  sleep 3;  import -window $WID wide.png
```

| 版本 | 1400×420 窗口 | 520×900 窗口 |
| --- | --- | --- |
| 原版 | 左边残留旧 4:3 画面、中间才是新画面、右边黑边（花屏） | 上方残留旧画面、下方新画面 |
| 打好补丁 | 画面 560×420 居中、左右干净黑边 | 画面 520×390 居中、上下干净黑边 |

证据：[`ffmpeg-sdlrect-before.png`](ffmpeg-sdlrect-before.png)、[`ffmpeg-sdlrect-before-tall.png`](ffmpeg-sdlrect-before-tall.png)、
[`ffmpeg-sdlrect-after.png`](ffmpeg-sdlrect-after.png)、[`ffmpeg-sdlrect-after-tall.png`](ffmpeg-sdlrect-after-tall.png)。

日志侧也对得上：两份都是 `[sdl @ ...] w:1024 h:768 fmt:yuv420p -> w:1024 h:768`（出画时矩形等于整窗），
差别只在打完补丁后每帧都整窗推一次。

## 4. 工具箱里的用法与风险

补丁页 → 支持页签「ffmpeg 补丁」：读入 `ffmpeg.exe`，写出 `ffmpeg.patched.exe`（**默认不改原文件**），
提供「仅校验(dry)」和「回滚校验」。站点校验按字节比对，换版本会直接拒绝而不是乱改。

| 风险 | 说明 |
| --- | --- |
| 改的是厂商文件 | 只有把产物替换回安装目录才生效；替换前请留 `.bak` |
| OsEasy 升级会覆盖 | 升级后重打一次；`dry` 能看出当前是 `clean` 还是 `patched` |
| 学校机还原卡 | 重启即丢，需在还原卡保护外或每次开机重打 |
| 与「自带窗口」无关 | 自带窗口只用 ffmpeg 解码（`-f rawvideo`），不走 SDL 窗口，不受影响 |

## 7. REA 复核与「原地改」的用法（1.28.22 补记）

1.28.22 起逆向分析改走 REA。可复核的部分：

| REA 调用 | 结果 |
| --- | --- |
| `inspect_pe_imports` | Evidence `ev_0e432b6596…`：PE32 / 32 位 / 35 506 688 字节 / sha256 `89716813…`，与 `ffmpeg_sdl.EXPECT_SHA256` 一致 |
| `open_binary` | 同一 digest；会话已打开该二进制（`format: pe`, `architecture: x86`） |
| Ghidra 指令级查询 | 这份 35 MB 静态链接构建在**默认自动分析完成前不返回任何结果**（`binary_session` 明示），需要更长的客户端截止时间；本版补丁定义沿用第 2 节的反汇编结论，未改动 |

补丁落地的两种入口共用同一份实现 `features/patch/ffmpeg_sdl.patch_file()`：

| 入口 | 行为 |
| --- | --- |
| 补丁页 → 「ffmpeg 补丁」 | 原地改 `ffmpeg.exe`，写前自动 `ffmpeg.exe.bak`；可「从 .bak 还原」 |
| 其他页 → 选「ffmpeg 原生窗口」后点「开始收流」 | 先问要不要修补；答「是」当场原地打（同一份代码、同样留 `.bak`），答「否」照常启动 |

`probe_state()` 只读四个站点，35 MB 也能瞬间判断「未打 / 已打 / 不认识」。
