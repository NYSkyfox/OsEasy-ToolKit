# 屏幕广播链路（四）：教师端广播指令的产生与传输（链路起点）

> 组件：`Teacher.exe` + `MainLogic.dll`（14,313 函数，教师端业务核心）
> 角色：教师在 UI 点击「屏幕广播 / 区域广播」→ `Quit` 分派器 → 选广播类型（全屏/窗口/区域）→ `MMPCSendBroadcastType` 生成广播码 → 启动 `ScreenSender.exe`（携带区域 rect）推流，并把广播控制码下发给学生机。
> 下游见 `30_student_receive.md`（学生端接收）与 `10_multiclient_receive.md`（MultiClient 拉起）。

---

## 0. 结论速览

1. **按钮 → 分派器**：`Quit` 分派器 `FUN_100691b0` 以控件名匹配（`pmgb`/`link_pmgb`、`qygb`/`link_qygb`、`hpsj`/`link_hpsj`、`xsys`、`spjx`、`yyzb`…），屏幕广播按钮进一步在 **`pmgb-full` / `pmgb-rect` / `pmgb-window`** 三种模式中选择（分派器内三处 `FUN_10008b40(…,"pmgb-*")`）。
2. **广播码表 `MMPCSendBroadcastType` @ `FUN_10065860`**（已逐字节核对，与早期文档一致）：
   | 类型串 | start≠0（开始） | start==0（停止） |
   |---|---|---|
   | `pmgb-full` | 0 | 6 |
   | `pmgb-window` | 2 | 8 |
   | `pmgb-rect` | 1 | 7 |
   | `yygb` | 3 | 9 |
   | `xsys` | 4 | 10 |
   | `hpsj` | 5 | 11 |
   | `closeall` | 12 | 12 |
   结果写入全局 `DAT_10180000`，随后回调 `DAT_1019010c()` 下发。
3. **区域/窗口差异由 `ScreenSender.exe` 的启动 JSON 携带**：`FUN_10073280` 构造的 JSON 含 `remote/port/local/encoderType/dataSource/transferType/verfityPort/quality/mouse/outer_port/host/waitseconds/extendString/**left/top/width/height**`，再以 `"…"` 包裹拼到 `"ScreenSender.exe "` 后拉起。**`left/top/width/height` 即区域广播的矩形**——这是"全屏/窗口/区域"差异真正的数据来源。
4. **传输两级**：① 控制面——广播码（0–12）经教师端消息通道下发给学生（学生端 `FUN_10076160` 按 type 分发）；② 数据面——`ScreenSender.exe` 按 `IpProto`（`multicast`/`udpSingle`）把编码流推给组播/单播，学生端 `ScreenRender.exe` 接收渲染。

---

## 1. `Quit` 分派器 `FUN_100691b0`（按钮名 → 动作）

伪代码中的控件名字面量（`WideString` 比较）：
```
pmgb / link_pmgb      → 屏幕广播（再选 pmgb-full / pmgb-rect / pmgb-window）
qygb / link_qygb      → 区域广播（区域选择，见 §3）
ykjk / link_ykjk      → 遥控监看
fenzjx                → 分组教学
pmlz / link_pmlz      → 屏幕录制
yyzb / link_yyzb      → 视频直播
wjcs / link_wjcs      → 下发作业
xfsj                  → 下发试卷
hpsj / link_hpsj      → 黑屏肃静（blacksilent）
xsys                  → 学生演示
ykzb / yydj           → 遥控转播 / 语音对讲
spjx                  → 影音广播（内部通道 "yygb"）
```
关键分发：
```c
if (ctrl==L"pmgb") {
    FUN_10008b40(…,"pmgb-full");     // 或 "pmgb-rect" / "pmgb-window"
    …广播下发…
}
else if (ctrl==L"hpsj") {
    FUN_10008b40(…,"hpsj");
    FUN_10016740(…,L"blacksilent");  // 黑屏肃静专用
}
else if (ctrl==L"spjx") {
    FUN_10008b40(…,"yygb");          // 影音广播 → 内部通道 yygb
}
```
> 即「屏幕广播」按钮本身提供 **全屏 / 矩形 / 窗口** 三选一，选择结果作为 `pmgb-full/rect/window` 进入广播类型设置链。

---

## 2. 广播码表 `MMPCSendBroadcastType` @ `FUN_10065860`

```c
log("[MMPCSendBroadcastType] type:%s start:%d", type, start);
if      (type=="pmgb-full")   code = start? 0 : 6;
else if (type=="pmgb-window") code = start? 2 : 8;
else if (type=="pmgb-rect")   code = start? 1 : 7;
else if (type=="yygb")        code = start? 3 : 9;
else if (type=="xsys")        code = start? 4 : 10;
else if (type=="hpsj")        code = start? 5 : 11;
else if (type=="closeall")    code = 12;
DAT_10180000 = code;             // 全局"当前广播码"
if (DAT_1019010c) DAT_1019010c(); // 下发回调
```
- **开始**用 0–5，**停止**用 6–11（成对），`closeall`=12。
- 未命中任何串时**不改动** `DAT_10180000`（等价"复用上一次的码"——与旧文档一致）。
- `DAT_10180000` 是该进程内广播状态的单一真相；下发回调 `DAT_1019010c` 负责把码送到学生端（消息通道）。

---

## 3. `ScreenSender.exe` 启动器 `FUN_10073280`（数据面源头 + 区域 rect）

```c
json j;
j["remote"]       = <远端IP>;
j["port"]         = <端口>;
j["local"]        = <本地IP>;
j["encoderType"]  = <编码器类型>;
j["dataSource"]   = <数据源(全屏/窗口/区域)>;
j["transferType"] = <udpSingle/multicast>;
j["verfityPort"]  = <校验端口>;      // 注意拼写 verfityPort
j["quality"]      = <画质>;
j["mouse"]        = <是否含鼠标>;
j["outer_port"]   = <外层端口>;
j["host"]         = <主机>;
j["waitseconds"]  = <等待秒>;
j["extendString"] = <扩展串>;
j["left"]  = L;  j["top"]   = T;
j["width"] = W;  j["height"]= H;     // ★ 区域广播矩形
s = "\"" + j.dump() + "\"";
cmd = "ScreenSender.exe " + s;        // FUN_10061de0
CreateProcess(cmd, …);
```

- **`left/top/width/height`**：区域广播时 = 用户框选矩形；全屏时一般 = (0,0,屏宽,屏高)；窗口时 = 窗口矩形。`dataSource` 进一步标注源类型。
- 该 JSON 键集与 `ScreenSender.exe` 解析点（`verfityPort`、`IpProto`）**对得上**（见 `20_screen_subprocesses.md` §2）。
- 因此：**教师端决定"发什么、发多大区域"，学生端只按收到的流渲染**；全屏/窗口/区域的最终视觉差异 = 这里的 rect + 学生端 ScreenRender 的窗口模式共同决定。

---

## 4. 全屏 / 窗口 / 区域 三模式在教师端的差异

| 维度 | 全屏 pmgb-full | 窗口 pmgb-window | 区域 pmgb-rect |
|---|---|---|---|
| 广播码(开始/停止) | 0 / 6 | 2 / 8 | 1 / 7 |
| `dataSource` | 全屏 | 窗口句柄区域 | 框选矩形 |
| Sender JSON rect | 整屏 | 目标窗口 rect | 用户框选 left/top/width/height |
| 学生端 MultiClient mode | 1（切 NetTeachingDesktop） | 3（当前桌面） | 2（当前桌面） |
| 学生端屏幕窗口样式 | WS_POPUP 全屏 | 有边框比例窗 | 有边框固定比例窗 |

---

## 5. 停止路径

- 再次点击同一广播按钮，或“全部关闭”：→ `MMPCSendBroadcastType(type, start=0)` 产生 **停止码 6–11**；`closeall`→12。
- 学生端收到对应码/命令后：`MultiClient` 走 `0x1d/0x1f f1=1`（全停）或 `0x2c`（全屏复位），并结束 `ScreenRender.exe`（见 `10_...` §7）。
- 教师侧同时会结束 `ScreenSender.exe` 推流进程。

---

## 6. 证据索引

| 函数 | 地址 | 作用 |
|---|---|---|
| `Quit` 按钮分派器 | `0x100691b0` | 控件名→广播类型 |
| `MMPCSendBroadcastType` | `0x10065860` | 广播码表（0–12） |
| `ScreenSender` 启动器 | `0x10073280` | 构造 JSON（含 rect）+ CreateProcess |
| 屏幕广播类型设置封装 | `0x10008b40` | 设置 `pmgb-*`/`yygb`/`hpsj` |
| 黑屏肃静专用 | `0x10016740`（`blacksilent`） | hpsj |
| 遥控监看启动 | `0x1008bde0`（`StudentScreenHelper.exe`） | ykjk |

数据源：`outputs/mainlogic/decompiled.jsonl`（REA 生成，14,313 函数）+ `string_xrefs.jsonl` + `callgraph.json`；交叉 `outputs/teacher/decompiled.jsonl`。

---

## 7. REA 复核记录（REA 6.7.0 + Ghidra 12.1.3，target=`MainLogic.dll`）

| 函数 | 地址 | evidence_id |
|---|---|---|
| `MMPCSendBroadcastType` 广播码表 | `0x10065860` | `ev_54e7abe4eca6e1590efa42a4217565de721ed578355a847b64f7e7605f039045` |
| `ScreenSender` 启动器 | `0x10073280` | `ev_28c1d60b2c31cb74c1b4f5cbac80baf37333bd6d27307c61eba6441203e7db9b` |
| `Quit` 按钮分派器 | `0x100691b0` | `ev_c4af63f9d4d8cee165bd46a0e18a0889bf170597e6d8ea63eb85107bf3ba8c86` |

> Ghidra 静态反编译证据，**不代表运行期执行观察**。

---

## 8. 未解 / 待确认

- 广播**控制码**（`DAT_10180000`）经 `DAT_1019010c` 下发的**具体报文格式**（16 字节头 + 通道名 的 TSpace 消息构造）与目标（组播地址/端口）。
- `dataSource` 取值枚举与 UI 中"全屏/窗口/区域"三选一的精确绑定。
- 教师端是否也直接拉起 `MultiClient` 侧同名逻辑，还是仅由学生机本地处理（当前证据指向后者）。
