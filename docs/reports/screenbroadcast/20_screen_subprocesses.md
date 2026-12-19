# 屏幕广播链路（三）：ScreenSender / ScreenRender 子进程（采集发送端 & 渲染拉起端）

> 两个独立进程构成屏幕广播的「数据面」：
> - **`ScreenSender.exe`**（教师机）：GDI 采屏 → avcodec 编码 → 组播/单播发送。是广播的数据**发送端**。
> - **`ScreenRender.exe`**（学生机）：加入组播/接收 → avcodec 解码 → 建窗渲染。是广播被"正式拉起"的**接收渲染端**，由 `MultiClient.exe` 的 `FUN_00419dd0` 拉起。
>
> 上游链路见 `10_multiclient_receive.md`（MultiClient 指令中枢）与 `40_teacher_originate.md`。

---

## 0. 结论速览

1. **ScreenRender 是"窗口"的最终决定者**：`MultiClient` 只传一段 JSON（含 `fullscreen` 字段），真正按模式建窗的是 ScreenRender 的 `FUN_0041e470`，它读取对象字段 `this+0x844 = m_nFullScreen`：
   - `==1` → **全屏**：`CreateWindowExW(0, "MultiRenderWindowClass", "ScreenRender", 0x80000000 /*WS_POPUP*/, 0,0, screenW, screenH, ...)` —— 无边框、覆盖全屏。
   - `==0` → **窗口化**：`WS 0x00C40000`（`WS_CAPTION|WS_THICKFRAME`，带标题栏可缩放），位置按屏幕比例计算（W/8,H/8,W·3/4,H·3/4，或 1/16、7/8 变体）。
   - `==2` → **矩形区域**：同样 `0x00C40000`，固定 `(W/8,H/8,W·3/4,H·3/4)`，无定时器微调。
   三种都先 `ShowWindow(hwnd,0)`（`SW_HIDE`）再 `UpdateWindow`，由后台定时器（`SetTimer` 500ms）再做最终定位/置顶。
2. **区域(rect)坐标**来自对象字段 `+0x85c(left)/+0x860(top)/+0x864(w)/+0x868(h)`，由 `WM_TIMER(id=0xc)` 处理器 `SetWindowPos` 应用（`FUN_004200c0`）。
3. **接收端**（`FUN_00420ef0`）：`inet_pton` + `setsockopt(IPPROTO_IP, IP_ADD_MEMBERSHIP /*optname=12*/)` 加入组播 → `recvfrom` 收帧 → `av_frame_alloc`/`avcodec_decode_video2`/`sws_scale` 解码 → 贴到渲染窗口（DirectX/SDL 路径 `SDL_SetWindowSize/Position`）。
4. **发送端**（`ScreenSender.exe`）：`CreateDCW`+`CreateCompatibleBitmap`+`BitBlt`+`GetDIBits` 采屏 → `avcodec_encode_video2` 编码 → 按 `IpProto`（`multicast`/`udpSingle`）发送。
5. `MultiRenderWindowClass` 是渲染窗口的专用窗口类（`RegisterClassExW`，`FUN_00420000` 附近），窗口标题固定 `"ScreenRender"`。

---

## 1. ScreenRender.exe

### 1.1 启动契约（入口 `FUN_00419280`）

```c
lpCmdLine = GetCommandLineW();
argv = CommandLineToArgvW(lpCmdLine, &nArgs);
if (argv == NULL || nArgs != 2) { /* 直接退出 */ }
else {
    JSON = argv[1];                          // 整段命令行第 2 个参数当 JSON
    ... 解析 ...
    ok = remote && local && port && decoderName && verityPort && fullscreen;  // 6 键必须齐全
    // 逐个取出：remote/local/decoderName→string，port/verityPort/fullscreen→number
    ...
}
```

**必需 JSON 键（6 个，缺一即失败）**：

| 键 | 类型 | 用途 |
|---|---|---|
| `remote` | string | 组播/发送端地址（`inet_pton` / `IP_ADD_MEMBERSHIP` 用） |
| `local` | string | 本地绑定地址（`bind` 用） |
| `port` | number | 本地端口 |
| `decoderName` | string | avcodec 解码器名 |
| `verityPort` | number | 校验端口（`ScreenUdpVerityPort`） |
| `fullscreen` | number | **模式整数**：1=全屏 / 0=窗口 / 2=矩形 |

> `MultiClient` 的 `FUN_00419dd0` 生成的 JSON 还多带 `teacher_ip`，ScreenRender 不读取该键（多余键忽略）。命令行形如：
> `ScreenRender.exe {"remote":"...","local":"...","port":9002,"decoderName":"h264","verityPort":... ,"fullscreen":1}`
> （`MultiClient` 会先把美化 JSON 里的 `\t` 去掉，得到紧凑串。）

### 1.2 窗口创建 `FUN_0041e470` —— 全屏 vs 窗口 vs 矩形

```c
nWidth  = GetSystemMetrics(SM_CXSCREEN);
nHeight = GetSystemMetrics(SM_CYSCREEN);
if (this->m_nFullScreen /*+0x844*/ == 1) {                 // 全屏
    h = CreateWindowExW(0, L"MultiRenderWindowClass", L"ScreenRender",
                        0x80000000 /*WS_POPUP*/,
                        0, 0, nWidth, nHeight, NULL,NULL,hInst,this);
    SetTimer(h, 10, 500, NULL);                            // 全屏保活定时器(+0x848)
} else if (this->m_nFullScreen == 0) {                     // 窗口化
    if (FUN_0041dcc0()==0)                                  // 普通窗口
        h = CreateWindowExW(0, CLASS, L"ScreenRender", 0x00C40000,
                            W/8, H/8, W*3/4, H*3/4, ...);
    else {                                                  // 大窗口（+0x889=1）
        this->f889 = 1;
        h = CreateWindowExW(0, CLASS, L"ScreenRender", 0x00C40000,
                            W/16, H/16, W*7/8, H*7/8, ...);
    }
    SetTimer(h, 0x0b, 500, NULL);                          // 窗口定位定时器(+0x84c)
    if (this->f889) SetTimer(h, 0x15, 500, NULL);          // SDL 全屏化定时器(+0x850)
} else if (this->m_nFullScreen == 2) {                     // 矩形区域
    h = CreateWindowExW(0, CLASS, L"ScreenRender", 0x00C40000,
                        W/8, H/8, W*3/4, H*3/4, ...);
}
if (h) { log("m_nFullScreen:%d", ...); ShowWindow(h, 0); UpdateWindow(h); }
```

- 窗口类名：**`MultiRenderWindowClass`**；标题：`"ScreenRender"`。
- 样式：全屏 `0x80000000 = WS_POPUP`（无标题无边框，配全屏尺寸）；窗口/矩形 `0x00C40000 = WS_CAPTION(0xC00000) | WS_THICKFRAME(0x40000)`（有标题栏、可缩放）。
- 初始 `ShowWindow(SW_HIDE)`，可见性/定位交给定时器。

### 1.3 定位与置顶（WM_TIMER 处理器 `FUN_004200c0`，msg=0x113）

| 定时器 id（句柄偏移） | 模式 | 动作 |
|---|---|---|
| 10（`+0x848`） | 全屏 | `SetWindowPos(h, HWND_TOPMOST/NOTOPMOST, 0,0, screenW, screenH, …)` 覆盖全屏并置顶，随后 `KillTimer` |
| `0x15`（`+0x850`） | 大窗口 SDL | `SDL_SetWindowSize/Position` + `SetWindowPos` 全屏尺寸 |
| `0x0b`（`+0x84c`） | 窗口化 | `SetWindowPos` 到 (W/8,H/8,W·3/4,H·3/4)；若 `+0x889` 则居中显示整屏窗口 |
| **`0xc`** | **矩形区域** | `SetWindowPos(h, …, this->+0x85c, +0x860, +0x864, +0x868, SWP_…)` —— **用对象里存的 rect 精确定位** |
| `99` | — | 检测 `Barrage.exe`/`MicrIcon.exe`/`ScreenShot.exe` 是否在跑（弹幕/微图标/截图叠加层） |

> `HWND_TOPMOST=0xffffffff` / `HWND_NOTOPMOST=0`（成对调用确保置顶生效）。**区域广播的矩形来源即 `+0x85c..+0x868`**。

### 1.4 接收 + 解码（`FUN_00420ef0`，另有 `FUN_0041c7d0` 解码初始化）

```c
// 建立 socket（WS2_32 ordinal）
s = WSASocket(...);
bind(s, local:port);
if (setsockopt(s, IPPROTO_IP, IP_ADD_MEMBERSHIP /*12*/, &mreq) == -1)
    log("joined membership Failed");
frame = av_frame_alloc();          // 解码帧
// ... 收帧 → avcodec_decode_video2 → sws_scale 转 RGB → 贴图 ...
```
- 组播加入：`inet_pton` 解析 `remote`，`setsockopt(0, 0xc)`（`IPPROTO_IP`,`IP_ADD_MEMBERSHIP`）。
- 分支含「unicast / multicast」（配置键 `IpProto`），对应 `MultiClient` 的 `TransferType/Multicast`。
- 解码链：`av_register_all`（`FUN_0041c7d0` 内）、`avcodec_find_decoder(decoderName)`、`avcodec_decode_video2`、`av_frame_alloc`、`sws_scale`；窗口绘制走 SDL（`SDL_SetWindowSize/Position/…`）或 GDI。
- 另有 `joined membership Failed` / `bind Failed` 日志用于排障。

---

## 2. ScreenSender.exe（教师机采集发送端）

- **采屏**：`CreateDCW(显示器)` → `CreateCompatibleBitmap` → `BitBlt`（把屏幕 DC 拷到内存位图）→ `GetDIBits`（取像素）。证据：`FUN_00421720`。
- **编码**：导入 `avcodec_encode_video2` / `avcodec_register_all` / `av_register_all`（编码器侧，区别于 ScreenRender 的解码器导入）。
- **参数/发送**：解析 JSON 键 `remote`、`verfityPort`（注意源码拼写为 `verfityPort`）、`IpProto`（取值 `multicast` / `udpSingle`），据 `ScreenUdpVerityPort` 配置决定校验端口，用 IOCP（`CreateIoCompletionPort`）+ WSASendTo 发送组播/单播。证据：`FUN_0042eb70`、`FUN_004364f0`。
- **角色定位**：教师机侧的"抓屏+压缩+推流"进程，与 ScreenRender（学生机"收流+解压+显示"）**严格对偶**。

> 分工总览：
> `Teacher.exe/MainLogic` 发起广播 → `ScreenSender.exe`（教师机，采+编+发）→ **[网络 组播/UDP]** → `ScreenRender.exe`（学生机，收+解+显），后者由 `MultiClient.exe` 按 `StartMulticast(mode)` 拉起。

---

## 3. 三种广播模式的端到端差异

| 环节 | 全屏(full) | 窗口(window) | 区域(rect) |
|---|---|---|---|
| MultiClient `mode` | 1 | 3 | 2 |
| MultiClient 桌面 | 切 `NetTeachingDesktop` | 当前桌面 | 当前桌面 |
| JSON `fullscreen` | 1 | 0 | 2 |
| ScreenRender 窗口样式 | `WS_POPUP` 覆盖全屏 | `WS_CAPTION\|WS_THICKFRAME` 比例窗 | 同左，固定 (W/8,H/8,3W/4,3H/4) |
| 定位定时器 | 10（置顶全屏） | 0x0b（比例定位） | 0xc（按 `+0x85c..868` rect） |
| 覆盖范围 | 整屏 | 屏中部约 56% | 屏中部约 56%（可被 rect 字段覆盖） |

---

## 4. 证据索引（REA/Ghidra 12.1.3 复核）

### ScreenRender.exe
| 函数 | 地址 | 作用 | evidence_id |
|---|---|---|---|
| 入口（argv[1]=JSON, nArgs==2） | `0x00419280` | 解析 6 键 | `ev_7a125c26323ee9fa8e3854bc510982d5d341d24a1424b7172413eafdd98991c5` |
| 建窗（m_nFullScreen 分支） | `0x0041e470` | 全屏/窗口/矩形三种 CreateWindowExW | `ev_839138fb78305ff1f77e40a7ad2498ffa42165b5d0c5ca1bbe32a060fb1f0dab` |
| WM_TIMER 定位/置顶 | `0x004200c0` | SetWindowPos 各模式 | `ev_4bc822b780a6038a31d17accfe764476f3fded2eb48aa7007d2b458b2a46510d` |
| 组播接收+解码 | `0x00420ef0` | inet_pton/IP_ADD_MEMBERSHIP/av_frame_alloc | `ev_6102a6e853bd9148e7755795162c18c8c1101c49085708309698677e763bc404` |

### ScreenSender.exe
| 函数 | 地址 | 作用 | evidence_id |
|---|---|---|---|
| BitBlt/GetDIBits 采屏 | `0x00421720` | 屏幕抓取 | `ev_273feb1159d2b1eed20400d97b0a5f1c606be28d09af05192620955ffcef0059` |
| JSON 解析 + IpProto 分流 | `0x0042eb70` | remote/verfityPort/multicast\|udpSingle | `ev_7aa60228211cf5efb2a7021de5133e0b15eb509f92917bb99a0176a8013f56a2` |
| IpProto/ScreenUdpVerityPort | `0x004364f0` | 配置读取 | `ev_5b77946bd81a8431211615ed92600cc917e6e89fdbe11290a8e764d110f17434` |

---

## 5. REA 复核记录（ScreenSender）

三个关键函数均以 `analyze_function`（detail=summary）复核，evidence_id 见 §4 表；伪代码与 §2 描述一致（BitBlt/GetDIBits 采屏、avcodec_encode_video2 编码、IpProto 组播/单播分流）。静态反编译证据，**不代表运行期执行观察**。

---

## 6. 未解 / 待确认

- `fullscreen` 字段与 `m_nFullScreen` 的精确赋值链（MultiClient 传 1/2/0 还是 1/2/3 需在 `FUN_00419dd0` 调用点确认 arg 计算）。
- `FUN_0041dcc0()` 判定（决定窗口用 3/4 还是 7/8 尺寸）。
- `verityPort`（`ScreenUdpVerityPort`）校验协议细节。
- ScreenSender 的启动者（Teacher/MainLogic 哪个函数 CreateProcess）——见 `40_teacher_originate.md`。
