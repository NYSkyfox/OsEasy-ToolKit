# VOI 客户端“每次还原”状态窗逆向分析报告

- 报告日期：2026-12-14（Asia/Shanghai）
- 分析对象：`samples/VOI`（OS-Easy VOI 客户端发行目录），重点 `TrayClient.exe`、`HeartBeatHelper.dll`、`VoiOperSDK.dll`、`VkCtrl.dll`、`VoiClient.exe`
- 分析方式：字符串/配置静态扫描 + REA（Ghidra 12.1.4）静态反编译
- 执行边界：仅静态分析，未运行任何样本，未在真实终端或机房环境做动态验证
- 结论级别：还原方式取值链为“已观察”；窗口样式细节、其它插件角色、驱动写入授权为“推断/未知”，在正文中逐项标注
- 修订：2026-12-14 第二版，新增第 10 章（还原机制）、第 11 章（本机修改还原模式）及对应附录条目
- 维护方式：每完成一轮分析即更新本报告，不等待额外指示。

**修订记录**

| 版本 | 日期 | 变更 |
|---|---|---|
| v1 | 2026-12-14 | 第 1–9 章：窗口定位、字符串证据、取值链、配置落点 |
| v2 | 2026-12-14 | 新增第 10–11 章：qcow2 分层还原机制、本机修改还原模式 |
| v3 | 2026-12-15 | 补 10.6 用户态 MLD_* 编排、10.7 现场时间线 |
| v4 | 2026-12-15 | 新增第 12 章：联网策略链路、patch 点、服务端端口形态 |
| v5 | 2026-12-15 | 第 13 章：工具箱实现时的复核证据（SDK 契约/驱动校验/6 个写点） |

---

## 1. 摘要

机房电脑上那个“无边框、无任务栏图标、不在任务管理器已打开应用列表、点桌面就消失”的窗口，是 **VOI 客户端 `TrayClient.exe` 的客户端状态窗**（DuiLib 自绘，类 `CStatusInfoWnd`，布局 `skin/StatusInfo.xml`）。窗口里的“还原方式：还原模式（每次）”不是读本地 ini 或注册表，而是这条链路的终点：

```
TrayClient.exe  CStatusInfoWnd::InitWindow
  └ IPC clientBaseModule / clientGetStatusInfo
      └ VoiClient 进程内 HeartBeatHelper.dll 注册的处理器
          └ VH_GetCurOsInfo / VH_GetAllOsInfo（VoiOperSDK.dll）
              └ VK_GetOsInfoArray（VkCtrl.dll）
                  └ DeviceIoControl(\\.\VOiKernel, 0x222030)
```

还原类型是内核返回的每条 OS 记录中的一个字节（`VP_OS_INFO + 0xfd5`），由 VOI 管理台按桌面/镜像下发，客户端只读展示。**状态窗本身不支持修改还原设置**；`HKLM\SOFTWARE\VoiClient\bginfo\RestoreType` 只是水印信息的镜像写入，改它不影响真实还原行为。

---

## 2. 样本与环境

### 2.1 三个压缩包解压结果

| 压缩包 | 解出目录 | 文件数 | 子目录 | 大小 | 内容定性 |
|---|---|---:|---:|---:|---|
| HardVirtual.zip | `samples/HardVirtual` | 20 | 1 | 2.8M | 硬件信息模拟套件（驱动 + 配置 + 注册表模板） |
| OeDataRoaming.zip | `samples/OeDataRoaming` | 4 | 0 | 404K | 数据漫游重定向服务（驱动 + redirectSrv + 日志） |
| VOI.zip | `samples/VOI` | 155 | 19 | 44M | OS-Easy VOI 无盘/云桌面客户端全量 |

解压命令：`unzip -o <archive>.zip`（在原目录展开，未覆盖既有目录，原压缩包保留）。

### 2.2 重点分析文件与指纹（SHA-256）

| 文件 | SHA-256 | 位数/架构 | 角色 |
|---|---|---|---|
| `TrayClient.exe` | `742085d46455460b538e376bfe04dd8b110fc70c56e25c785127b34c29519911` | PE32+ x86-64 | 托盘客户端，状态窗宿主 |
| `VoiClient.exe` | `4080d92e2ac500fe0a61afcf23ac3061569c76ca70821a05e1016409e826e922` | PE32+ x86-64 | 主客户端，加载 helper 插件 |
| `plugin/HeartBeatHelper.dll` | `02996bbd4f7c1f2071df81c5ded56bf21c8357df49d59cb075bd601b6dc3b428` | PE32+ x86-64 | `clientBaseModule` 模块与状态处理器 |
| `VoiOperSDK.dll` | `2d4b36247552eaf6b8ddd20983b28ac63fbb93e5d6157e68b14fca134c0321a0` | PE32+ x86-64 | VH_* 高层 API（OS 信息/磁盘/快照） |
| `VkCtrl.dll` | `3f2dcf5caca77fee864f004ca26f0e70007306135f66c68dd9ad9d624a737ad4` | PE32+ x86-64 | VK_* 内核接口封装（IOCTL） |

映像基址：`TrayClient.exe`、`VoiClient.exe` 为 `0x140000000`；`HeartBeatHelper.dll`、`VoiOperSDK.dll`、`VkCtrl.dll` 为 `0x180000000`。文中地址均为 VA。

### 2.3 工具与方法

1. `strings`（ASCII / UTF-16LE）与 Python 字节模式扫描：三包全量搜索“还原/每次/Restore/RestoreType”。
2. `iconv -f UTF-16LE`：读取语言包、`bhkcfg.ini`、重定向日志等 UTF-16 文本。
3. REA 静态分析（Ghidra 12.1.4）：`open_binary` → `binary_overview` → `search_strings` / `xrefs` → `procedure_pseudo_code`，按调用链逐层下钻。
4. 字符串到函数的定位方法：先按字面量查地址，再 `xrefs` 取引用点，`resolve_containing_procedure` 得函数入口，最后反编译。

---

## 3. 现象定位：窗口属于谁

### 3.1 现场现象（用户描述）

- 窗口无 Windows 标准边框（自绘）。
- 打开后任务栏无图标；任务管理器“已打开的应用”最顶部列表里找不到。
- 打开后点击桌面空白处，窗口消失。
- 窗口内明确显示“每次还原”。

### 3.2 归属证据

`TrayClient.exe` 中可直接找到：

| 证据 | 内容 |
|---|---|
| RTTI 类名 | `.?AVCStatusInfoWnd@@` |
| 源文件 | `.\StatusInfoUI.cpp` |
| 布局文件 | `StatusInfo.xml` |
| 初始化符号 | `CStatusInfoWnd::InitWindow` |
| 日志点 | `TrayClient.log` 中 `[StatusInfoUI.cpp,InitWindow,0104]` |

对应日志（2024-06-30、2026-12-08 两次打开）：

```
[26-12-08 16:02:56][TrayClientMain.cpp,InitTray,2150]Desktop type[1], edit mode[0]
[26-12-08 17:22:51][StatusInfoUI.cpp,InitWindow,0104]InitWindow: Get REG_PATH_VOI_WIDNOWS_INFO registry szVer:5.5.3.7240!
```

`REG_PATH_VOI_WIDNOWS_INFO` 只用于读取 Windows 信息版本（5.5.3.7240），与还原方式无关；后文会说明真正的取值链。

### 3.3 状态窗布局（skin/StatusInfo.xml）

```xml
<Window size="460,446" caption="0,0,0,30" roundcorner="2,2">
  <VerticalLayout ... bkcolor="0xFFe8e9ea" bordercolor="0xFF142c50">
    <Label name="title" .../>
    <Button name="btn_close" .../>
    <!-- 以下成对出现：key 为字段名，val 为值 -->
    desktop_name_key / desktop_name_val
    computer_name_key / computer_name_val
    ip_addr_key / ip_addr_val
    mac_addr_key / mac_addr_val
    desktop_mode_key / desktop_mode_val   ← 还原方式
    up_ver_key / up_ver_val
  </VerticalLayout>
</Window>
```

`caption="0,0,0,30"` 与 `roundcorner` 表明标题栏区域完全由 DuiLib 自绘；窗口内只有 7 组 Label 和 1 个关闭按钮，**没有任何下拉框、单选按钮或“修改”控件**。

### 3.4 行为解释与证据边界

- 无系统边框：布局层已证实（自绘标题栏）；具体 `WS_POPUP`/`WS_EX_TOOLWINDOW` 样式位未在反编译中逐一核对，属**推断**。
- 任务栏无图标、任务管理器“应用”列表不显示：与工具窗口（`WS_EX_TOOLWINDOW`）行为一致，属**推断**，未做窗口句柄级验证。
- 点击桌面即消失：与“失焦自动隐藏”一致；`TrayClient.exe` 中存在 `QueryDesktopStatusInfo` 相关逻辑与定时/事件路径，但“隐藏”具体触发点未单步验证，属**推断**。
- 窗口确实显示还原方式：已由 `InitWindow` 的分支与语言包条目双向证实（第 5、6 节）。

---

## 4. 字符串层证据

### 4.1 三包“还原”扫描

扫描模式：UTF-16LE/UTF-8/GBK 的“还原”，以及 `Restore`、`restore`、`RestoreType`。

| 程序包 | “还原”命中 | 说明 |
|---|---|---|
| HardVirtual | 0 | 仅 5 处 ASCII `Restore`，均为通用 API 名（如注册表恢复类），与还原模式无关 |
| OeDataRoaming | 0 | 无相关字样 |
| VOI | 集中在语言包与客户端 | 见 4.2 / 4.3 |

结论：用户看到的“每次还原”只可能来自 VOI。

### 4.2 中文语言包条目

`Language/Language_zh-cn.ini`（UTF-16LE）第 126–134 行：

```
STATUS_RESTORE_TYPE="还原方式: "
STATUS_RESTORE_EVERYTIME="还原模式（每次）"
STATUS_RESTORE_EVERYWEEK="还原模式（每周）"
STATUS_RESTORE_EVERYMONTH="还原模式（每月）"
STATUS_RESTORE_EVERYDAY="还原模式（每天）"
STATUS_RESTORE_OPEN="还原模式（完全开放）"
STATUS_RESTORE_UNKNOWN="还原模式（未知）"
```

同段还有 `STATUS_DESKTOP_NAME`、`STATUS_COMPUTER_NAME`、`STATUS_IP_ADDRESS`、`STATUS_MAC_ADDRESS`、`STATUS_CLIENT_VER`，与状态窗 6 组字段严格对应。

### 4.3 各二进制引用关系

| 二进制 | STATUS_RESTORE_TYPE | EVERYTIME | 备注 |
|---|---|---|---|
| `TrayClient.exe` | ✔ | ✔（含每周/每月/每天/开放/未知） | 状态窗宿主 |
| `diskless_client.exe` | ✔ | ✔ | 无盘客户端，含同类状态逻辑 |
| `VoiClient.exe` | ✘ | ✔ | 主客户端，另有 `RestoreType` 字段名 |

---

## 5. 静态逆向：还原方式的取值链

### 5.1 调用链总览

```
[TrayClient.exe 0x140000000]
FUN_140031790  CStatusInfoWnd::InitWindow            (0x140031790–0x1400324F9, 3434 B)
  ├ FindControl("desktop_mode_key") → SetText(Language[STATUS_RESTORE_TYPE])
  ├ FUN_140044500(ipc, &status)                        (0x140044500, 230 B)
  │    └ vtable+0x10(module="clientBaseModule", func="clientGetStatusInfo")
  │         要求返回长度 == 0x198，否则视为失败
  └ 读 status+0x18F/0x190/0x191 → 选 STATUS_EDIT_MODEL / STATUS_RESTORE_*

[VoiClient 进程]
clientBaseModule（IPC 模块，宿主在 VoiClient）
  └ [HeartBeatHelper.dll 0x180000000]
     FUN_180001F30  模型加载，注册 clientNotifyHeart / clientIs3VLowClient / clientGetStatusInfo
       └ FUN_1800011F0  处理器：取 0x198 结构并回包
            └ FUN_180001C10  填充器
                 ├ clientModule/clientGetClientBaseInfo → 判断 VKernel 是否初始化
                 ├ VH_GetCurOsInfo(VP_OS_INFO)      [VoiOperSDK.dll 0x18001B780]
                 │    └ VH_GetAllOsInfo             [0x180019D20]
                 │         └ VK_GetOsInfoArray      [VkCtrl.dll 0x1740]
                 │              └ DeviceIoControl(\\.\VOiKernel, 0x222030)
                 └ VH_GetMachineInfo
```

### 5.2 TrayClient：状态结构与初始化

`FUN_140031790` 先 `FindControl` 取得 `btn_close`、四组 key 标签，然后为每个 key 设置语言包文本（`STATUS_DESKTOP_NAME`、`STATUS_COMPUTER_NAME`、`STATUS_IP_ADDRESS`、`STATUS_MAC_ADDRESS`、`STATUS_RESTORE_TYPE`、`STATUS_CLIENT_VER`），随后：

```c
puVar4 = (undefined8 *)FUN_140004670();       // 取 IPC 对象
FUN_140044500(puVar4, (longlong)&local_2c8); // 填充 0x198 状态结构
// 标题：在线/离线
if (local_2c8 == '\0')  title = STATUS_CLIENT_OFFLINE;
else                    title = STATUS_CLIENT_ONLINE;
// 各 val 标签
SetText(desktop_name_val,  local_219);   // 桌面名
SetText(computer_name_val, local_177);   // 计算机名
IPH_IpFromUlongToWString(local_21d, ...);  SetText(ip_addr_val, ...);
IPH_MacAddrFromArrToWString(local_2c7, ...); SetText(mac_addr_val, ...);

// 还原方式的控制流（关键）
if (local_139 == '\0') {
    if (local_138 == '\0')      SetText(desktop_mode_val, STATUS_RESTORE_OPEN);
    else if (local_138 == 1)    SetText(desktop_mode_val, STATUS_RESTORE_EVERYTIME);
    else if (local_138 == 2)    SetText(desktop_mode_val, STATUS_RESTORE_EVERYWEEK);
    else if (local_138 == 3)    SetText(desktop_mode_val, STATUS_RESTORE_EVERYMONTH);
    else if (local_138 == 4)    SetText(desktop_mode_val, STATUS_RESTORE_EVERYDAY);
    else                        SetText(desktop_mode_val, STATUS_RESTORE_UNKNOWN);
} else if (local_137 == 1) {
    SetText(desktop_mode_val, STATUS_EDIT_MODEL);   // 编辑模式优先显示
} else {
    SetText(desktop_mode_val, STATUS_RESTORE_OPEN);
}
```

结构偏移推算（基址 `local_2c8`）：`local_139 = base+0x18F`，`local_138 = base+0x190`，`local_137 = base+0x191`。

状态结构（0x198 字节）中已确认的字段：

| 偏移 | 类型 | 含义 | 来源（填充器） |
|---:|---|---|---|
| 0x00 | byte | 在线标志（VKernel 已初始化/客户端在线） | `clientGetClientBaseInfo` 返回值首字节 |
| 0x01–0x06 | 6 B | MAC 地址 | `VH_GetMachineInfo` 前 6 字节 |
| 0x07… | WCHAR[] | 桌面名 | `VP_OS_INFO + 0x00` |
| 0xAB | dword | IP 地址 | `VP_OS_INFO + 0x232` 或基础信息 +0x0A |
| 0x151 | WCHAR[] | 计算机名 | `VP_OS_INFO + 0x30C` |
| 0x18F | byte | 编辑模式标志 | `VP_OS_INFO + 0xAF8 == 1` |
| 0x190 | byte | **还原方式枚举** | `VP_OS_INFO + 0xFD5` |
| 0x191 | byte | 桌面模式（1/2，疑似普通/3V） | `VP_OS_INFO + 0x8101` |
| 0x192 | byte | 3V 子状态（按磁盘扫描） | `VP_OS_INFO + 0x8102`、`+0x80F6`、`+0xFD5 + i*0xC91` |
| 0x193 | byte | 未知标志 | `VP_OS_INFO + 0x8284` |
| 0x194 | dword | 未知（疑似时间/序号） | `VP_OS_INFO + 0x8786` |

> 0x191/0x192 的语义属**推断**：填充器在“桌面模式==2 且子标志非零”时遍历磁盘记录（步长 0xC91），任一磁盘还原类型为 0 则置 1。该字段未在状态窗中直接显示，不影响本次结论。

### 5.3 IPC 协议细节

`FUN_140044500`：

```c
in_RAX = (**(code **)(*(longlong *)*param_1 + 0x10))(
             *param_1,
             &DAT_1400f8da1,          // 接口/命名空间
             "clientBaseModule",
             "clientGetStatusInfo",
             0, 0, &local_res18, local_res10, 0xffffffff, 0);
if (返回 == 0 && local_res18 != 0 && local_res10[0] == 0x198) {
    OE_MemCpy(param_2, local_res18, 0x198);   // 拷贝到状态窗结构
    if (param_1[4] == 0) param_1[4] = OE_AllocMem(0x198);  // 缓存副本
    OE_MemCpy(param_1[4], local_res18, 0x198);
}
```

要点：

- 协议是“模块名 + 函数名 + 入参 + 出参缓冲 + 长度”，返回长度必须精确等于 `0x198`，否则状态窗显示离线。
- `clientBaseModule` 不是 `TrayClient` 自己实现，而是由 `VoiClient` 进程中的插件注册。

### 5.4 HeartBeatHelper：状态的生产者

模型加载 `FUN_180001F30`：

```c
OE_PublishLog(0x10, "%s: Model load.", "\"heart_model\"");
(**(code **)*param_2)(param_2, "clientBaseModule", "clientNotifyHeart",     FUN_1800010B0, FUN_180001090);
(**(code **)*param_2)(param_2, "clientBaseModule", "clientIs3VLowClient",  FUN_180001180, FUN_180001090);
(**(code **)*param_2)(param_2, "clientBaseModule", "clientGetStatusInfo",  FUN_1800011F0, FUN_180001090);
```

处理器 `FUN_1800011F0`：取模型对象 → `FUN_180001C10` 填充 0x198 → `OE_AllocMem(0x198)` 并回包；失败分别记录 `Get desktop status failed!` / `AllocMem failed!`。

填充器 `FUN_180001C10`（关键片段）：

```c
// 1) 基础信息：判断 VKernel 是否就绪
iVar3 = clientModule/clientGetClientBaseInfo(...);   // 返回 0x23 字节
if (iVar3 == 0 && len == 0x23 && buf != 0 && *buf != 0) {
    lVar4 = OE_AllocMem(0x8A5);    // VP_MACHINE_INFO
    lVar5 = OE_AllocMem(0x87D6);   // VP_OS_INFO
    VH_GetCurOsInfo(lVar5);
    VH_GetMachineInfo(lVar4);

    OE_MemCpy(status + 1,   lVar4, 6);            // MAC
    OE_WStrCpy(status + 0xAF, lVar5 + 0x00BA);    // 桌面名
    OE_WStrCpy(status + 0x151, lVar5 + 0x030C);   // 计算机名
    OE_WStrCpy(status + 0x07, lVar5);             // 另一份名称
    status[0x193] = *(byte *)(lVar5 + 0x8284);
    *(dword *)(status + 0x194) = *(dword *)(lVar5 + 0x8786);
    status[0x0AB] = (lVar5[0x246] ? base+0x0A : lVar5+0x232);  // IP

    // 2) 编辑模式
    if (*(int *)(lVar5 + 0xAF8) == 1) status[0x18F] = 1;
    else {
        status[0x18F] = 0;
        // 3) 还原方式：直接取 OS 记录 +0xFD5 的字节
        switch (*(char *)(lVar5 + 0xFD5)) {
            case 0: status[0x190] = 0; break;
            case 1: status[0x190] = 1; break;
            case 2: status[0x190] = 2; break;
            case 3: status[0x190] = 3; break;
            case 4: status[0x190] = 4; break;
            default: status[0x190] = 1; break;   // 异常一律按“每次还原”
        }
        // 4) 桌面模式与 3V 子状态
        status[0x191] = (lVar5[0x8101] == 1) ? 1 : (lVar5[0x8101] == 2) ? 2 : 0;
        if (lVar5[0x8101] == 2 && lVar5[0x8102] != 0) {
            for (i = 0; i < lVar5[0x80F6]; i++)
                if (*(char *)(lVar5 + 0xFD5 + i * 0xC91) == 0) { status[0x192] = 1; break; }
        }
    }
}
```

结论：**还原方式的唯一取值点是 `VP_OS_INFO + 0xFD5`**，没有任何文件/注册表读取。

### 5.5 VoiOperSDK：OS 信息聚合

`VH_GetCurOsInfo`（0x18001B780）：

```c
lVar2 = OE_AllocMem(0x43EBA5);
VH_GetAllOsInfo(lVar2, 0, 0, param_4);
VH_GetVpOsInfoByUUID(lVar2, lVar2, param_1);   // 按当前系统 UUID 取出 0x87D6 记录
```

`VH_GetAllOsInfo`（0x180019D20）：

```c
lVar3 = OE_AllocMem(0x7F0CB0);
VK_GetOsInfoArray(lVar3);                      // 驱动原始表
if (*(int *)(lVar3 + 0x7F0CA8) == 0) {
    for (i = 0; i < *(byte *)(lVar3 + 0x7F0C00); i++) {
        rec = lVar3 + 0x7E14 + i * 0xFE18;     // 每条原始记录
        // 过滤 imgType/osType 后，转换到 0x87D6 的 VP_OS_INFO
        FUN_180019730(out + 0xA4 + count * 0x87D6, lVar3 + i * 0xFE18, ...);
        out[0x43EBA4]++;
    }
}
```

数据布局：

| 层级 | 大小 | 说明 |
|---|---:|---|
| VK 原始缓冲 | 0x7F0CB0 | 驱动返回的完整 OS 表 |
| VK 表头状态 | +0x7F0CA8 | 0 表示成功（伪代码里非 0 走错误分支） |
| VK 记录数 | +0x7F0C00 (byte) | 原始记录条数 |
| VK 单条记录 | 0xFE18 | 原始记录，起始 +0x7E14 |
| 转换后单条 | 0x87D6 | `VP_OS_INFO` |
| 转换后数组 | 0x43EBA5 | 头部 0xA4 + N×0x87D6 + 计数 + 状态 |

### 5.6 VkCtrl：落到驱动 IOCTL

`VK_GetOsInfoArray`（0x1740）全文：

```c
void VK_GetOsInfoArray(LPVOID param_1) {
    *(undefined4 *)((char*)param_1 + 0x7F0CA8) = 5;             // 预设失败码
    FUN_180001010(0x222030, param_1, 0x7F0CB0, param_1, 0x7F0CB0);
}
```

`FUN_180001010`：

```c
if (g_handle == INVALID_HANDLE_VALUE) {
    g_handle = CreateFileW(L"\\\\.\\VOiKernel", 0xC0000000, 3, 0, 3, 0x80000000, 0);
    if (g_handle == INVALID_HANDLE_VALUE) { OutputDebugStringW(L"SafeIOCTL CreateFile failed"); return 0; }
}
return DeviceIoControl(g_handle, ioctl, in, inLen, out, outLen, &bytes, 0);
```

- 设备：`\\.\VOiKernel`（对应 `drivers/VOIKernel/VOiKernel.sys`）。
- IOCTL：`0x222030`。
- 输入/输出缓冲均为 0x7F0CB0，即驱动直接填充 OS 信息表。

`VkCtrl.dll` 同族导出（节选）：`VK_GetOsInfoArray`、`VK_AddOsInfo`、`VK_DelOsInfo`、`VK_UpdateOsInfo`、`VK_SetOsInstallTag`、`VK_CreateSnapshot`、`VK_RestoreSnapshot`、`VK_ProtectStore`、`VK_SetShareImg` 等。

### 5.7 枚举映射（汇总）

| 磁盘/驱动字节 (+0xFD5) | 状态结构 (+0x190) | 显示文本 |
|---:|---:|---|
| 0 | 0 | 还原模式（完全开放） |
| 1 | 1 | 还原模式（每次） |
| 2 | 2 | 还原模式（每周） |
| 3 | 3 | 还原模式（每月） |
| 4 | 4 | 还原模式（每天） |
| 其它 | 1 | 还原模式（每次）——异常回退 |

现场为 `RestoreType[1]`，因此窗口显示“每次”。

---

## 6. 配置落点与可修改性

### 6.1 真正的存储位置

还原方式是 **VOI 内核驱动维护的磁盘 OS 记录字段**，随镜像/桌面的元数据一起保存，由管理台（服务端）设置后下发。依据：

1. 取值链终点是 `DeviceIoControl(\\.\VOiKernel, 0x222030)`，没有 `RegOpenKey`/`CreateFile(.ini)`。
2. `VoiClient.log` 打印的镜像信息直接来自同一结构：

```
[ComFuncHelper.cpp,CFH_PrintOsInfo,0403]Image[0]: uuid[...] ImgType[0:SYS_IMG] RestoreType[1] RestoreDate[1]
Image[1]: ImgType[5:DRIVER_IMG] RestoreType[0]
Image[2]: ImgType[3:CLIENT_DATA_IMG] RestoreType[0]
```

3. `VOiKernel.sys` 中可见 `OE_VOI+_3VPRIMARY_PARTITION`、`OE_VOI+_3VWRITABLE_PARTITION`、`OE_VOI+_3VESP_PARTITION`、`OE_VOI+_PAGEFILE_PARTITION` 等分区标记，说明还原/分层信息附着在磁盘布局上。

### 6.2 注册表 `bginfo\RestoreType` 是什么

`VoiClient.exe` 的 `WriteBGInfoData`（`FUN_1400269D0`，源文件 `base_api.cpp`）会把桌面名、计算机名、还原方式等写入：

```c
OE_SetRegValueW(HKEY_LOCAL_MACHINE, L"SOFTWARE\\VoiClient\\bginfo", L"DesktopName",  ...);
OE_SetRegValueW(HKEY_LOCAL_MACHINE, L"SOFTWARE\\VoiClient\\bginfo", L"ComputerName", ...);
OE_SetRegValueW(HKEY_LOCAL_MACHINE, L"SOFTWARE\\VoiClient\\bginfo", L"RestoreType",  ...);
OE_SetRegValueW(HKEY_LOCAL_MACHINE, L"SOFTWARE\\VoiClient\\bginfo", L"FontSize",     ...);
OE_SetRegValueW(HKEY_LOCAL_MACHINE, L"SOFTWARE\\VoiClient\\bginfo", L"Opacity",      ...);
OE_SetRegValueW(HKEY_LOCAL_MACHINE, L"SOFTWARE\\VoiClient\\bginfo", L"TopMost",      ...);
```

这是给桌面水印/背景信息（bginfo）用的**镜像写入**，方向是“从 OS 信息 → 注册表”，不是状态窗的数据源。修改该键值只影响依赖 bginfo 的显示类功能，不会改变真实还原策略，重启后也会被重写。

### 6.3 状态窗是否支持更改

不支持。依据：

- 布局只有 Label 与关闭按钮，没有可提交的控件。
- `InitWindow` 只做 `FindControl` + `SetText`，没有写回 IPC 或驱动的调用。
- 处理器 `FUN_180001C10` 只读 `VH_GetCurOsInfo`/`VH_GetMachineInfo`，没有 setter。

### 6.4 本地强行修改的可行性（未验证）

- `VoiOperSDK.dll` 导出 `VH_UpdateOsInfo`、`VH_GetCurOsInfo`、`VH_CancelCurOsEditMode`、`VH_ExitEditModel`，`VkCtrl.dll` 导出 `VK_UpdateOsInfo`、`VK_AddOsInfo`、`VK_SetOsInstallTag`。这些是部署/维护路径，理论上具备改写 OS 记录的能力，但：
  - 未验证还原类型字段是否允许通过该路径修改；
  - 未验证驱动侧是否有管理端令牌/签名校验；
  - 机房处于“每次还原”，本地元数据改动会在重启还原时回滚，并可能与管理台下次同步冲突；
  - 直接改盘上元数据存在损坏引导/分层的风险。

因此：**终端侧没有受支持的修改入口；要改只能走管理台**。第 11 章补全了本机写入路径（`VH_UpdateOsInfo` → IOCTL `0x222038`）及其被策略覆盖的风险。

### 6.5 与“编辑模式”的区别

状态窗在编辑模式（`status+0x18F != 0` 且 `status+0x191 == 1`）时优先显示“编辑模式”，此时隐藏还原方式。编辑模式是临时进入可写层（`VH_CancelCurOsEditMode`/`VH_ExitEditModel`、`MirrorLayeredLock.exe`、编辑层相关 API），与“每次还原”的策略值是两件事。

---

## 7. 另外两个包为何排除

- `HardVirtual`：`HardWareSimulate.sys` 伪造 MAC/主机名/磁盘序列号，配置文件 `HardwareSimulation.dll` 实为文本白名单（ArcGIS、Ansys、Maya、KeyShot、License 服务等），与还原模式无关；全包无“还原”字样。
- `OeDataRoaming`：`OeDataRoaming.sys` + `redirectSrv.exe` 做用户数据重定向/锁屏提示，日志只有 `showLockWindow` 与服务启动记录；全包无“还原”字样。

---

## 8. 结论

1. 该窗口是 `TrayClient.exe` 的 `CStatusInfoWnd` 状态窗，自绘、工具窗口风格，只读展示。
2. “还原方式（每次）”由 `clientBaseModule/clientGetStatusInfo` 提供，最终取自 `VP_OS_INFO + 0xFD5`。
3. 该值来自 `VOiKernel.sys` 维护的 OS 信息记录（IOCTL `0x222030`），即磁盘元数据；管理台按桌面下发，客户端只读展示。
4. 注册表 `bginfo\RestoreType` 是水印镜像，不能用于修改策略。
5. 终端没有受支持的修改入口，但本机可用 `VH_UpdateOsInfo`（IOCTL `0x222038`）改写 OS 记录；改动会被服务端策略重新覆盖，详见第 11 章。
6. “还原”不是重装或整盘拷贝，而是 qcow2 分层盘（基镜像 + BackFile 写层）在启动时丢弃写层，详见第 10 章。

## 9. 后续可做

- 已完成：`VH_UpdateOsInfo`/`VK_UpdateOsInfo` 入参、IOCTL `0x222038` 与驱动 `FUN_0001cbbc` 校验/落盘路径（第 11 章）。
- 已完成：驱动 IOCTL 分发器 `FUN_000145bc` 与命令表（第 10.2 节）。
- 待做：定位“每次还原”在启动瞬间丢弃/新建写层的唯一调用点（客户端 or 驱动内部），需开机抓 IOCTL 与 DbgPrint。
- 待做：确认 `\\.\VOiKernel` 的设备 ACL，普通管理员是否可写、是否必须 SYSTEM。
- 待做：管理台策略下发协议与本地缓存位置，确认本地改动被覆盖的准确时机。
- 待做：运行时验证（测试机）：观察 `0x222038` 写入后的重启行为与状态窗变化。

---

## 10. 还原机制：qcow2 分层盘与写层丢弃

### 10.1 分层模型

VOI 把受保护的系统盘做成“基镜像 + 可写层”的分层盘，Windows 看到的是一个由驱动合成的虚拟盘：

```
基镜像（只读，保存原始系统）
   +
BackFile 写层（qcow2 overlay，保存自基线以来的差异）
   ↓
OE_CreateVDisk → Windows 看到的“物理盘”
```

证据：

- 驱动字符串含完整 qcow2 语义：`qcow2_get_disk_bitmapbuf`、`qcow2_snapshot_create`、`qcow2_snapshot_goto`、`qcow2_snapshot_delete`、`qcow2_defrag`、`qcow2_find_snapshot`。
- `CreateAllVDiskForOsIndex`（`FUN_0001f238`）按 OS 记录里的 BackFile 列表逐个 `IMGS_OpenImg`，再 `OE_CreateVDisk`；BackFile 数量为 0 直接 `KeBugCheck(0xE6111112)`。
- 日志中每条镜像都带 BackFile 列表，其中一个与基镜像同名、大小等于整盘，其余为 GUID/数字命名的覆盖层：

```
Image[0]: uuid[33444d2d-...] ImgType[0:SYS_IMG] RestoreType[1] RestoreDate[1]
Backfile[0]: FileName[33444d2d-...]  md5[a82e...] size[24641536000]
Backfile[1]: FileName[8180bd85-...]  md5[d801...] size[1258291200]
Backfile[2]: FileName[654168887052995073] md5[]     size[104857600]
```

### 10.2 写路径与驱动命令表

对受保护分区的写不会落到底层基线，而是由驱动写入 BackFile；读取时先查层、未命中再读基线。驱动 IOCTL 分发器为 `FUN_000145bc`，已确认的命令：

| IOCTL | 作用 | 处理函数 |
|---|---|---|
| `0x222004` | 取单条 OS/机器信息（输出 0x198） | `FUN_0001fd44` |
| `0x22200C` | 刷盘 `FlushDisks` | 内联循环 |
| `0x222014` | 创建 BackFile 写层 | `FUN_0001ffc8` |
| `0x222018` | 打开写层 | `FUN_0001ac24` |
| `0x22201C` | 取写层大小 | `FUN_00019ae0` |
| `0x222020` | 写写层 | `FUN_00019428` |
| `0x222024` | 读写层 | `FUN_00019114` |
| `0x222030` | 取 OS 信息表（0x7F0CB0） | `FUN_0001d05c` |
| `0x222038` | 更新单条 OS 信息（0xFE20） | `FUN_0001cbbc` |
| `0x222058` | 清理无用 BackFile | `FUN_0001b24c` |
| `0x2220D0` | 打开编辑层 | `FUN_000201bc` |
| `0x2220D8` | 读编辑层 | `FUN_0002853c` |
| `0x2220E8` | 创建快照 | `FUN_000202f8` |
| `0x2220EC` | 删除快照 | `FUN_000206ac` |
| `0x2220F0` | 快照回滚（`qcow2_snapshot_goto`） | `FUN_0002098c` |
| `0x2220F4` | 修改快照 | `FUN_00020d14` |
| `0x2220F8` | 列举快照 | `FUN_00021188` |

用户态封装：`VoiOperSDK.dll` 的 `BFH_CreateBackFile`/`BFH_CleanUselessBackfiles` 分别转调 `VK_CreateBackfile`/`VK_CleanUselessBackfiles`；`VkCtrl.dll` 的 `VK_*` 都是 `\\.\VOiKernel` 的薄 IOCTL 封装。

### 10.3 还原方式如何作用于层

还原类型与还原日期保存在每条磁盘记录的尾部 9 字节（见 5.2、11.2）：

- `0` 完全开放：不启用写层保护，写操作直接落基线。
- `1` 每次：本次开机不继承上一轮写层（等价于丢弃/新建空层），虚拟盘只剩基线。
- `2/3/4` 每周/每月/每天：写层保留到 `RestoreDate` 边界，到期后丢弃。

层的生命周期操作：

- 丢弃/清理：`CleanUselessBackfiles`（`0x222058`，`FUN_0001b24c`）删除不再被引用的写层文件；日志字符串 `CleanUselessBackfiles CollatingImgFileSystem failed`。
- 合并/持久化：编辑模式下通过 `OpenEditLayer`（`0x2220D0`）打开专用编辑层，保存时 `VerifyMergeInfo`、`ChangeBaseForImg` 把编辑层并入基镜像；`qcow2_defrag` 做整理。
- 还原点：`CreateSnapshot`/`RestoreSnapshot`（`0x2220E8`/`0x2220F0`）走 qcow2 快照，`RestoreSnapshot` 明确调用 `qcow2_snapshot_goto`。
- 3V 变体：`V3OSImgToDisk` / `V3PartRestore1..3` 会按分区直接回写镜像数据（`OE_DiskWrite_Direct1..3`），用于 3V 桌面/部署路径，比丢层慢。

### 10.4 为什么快、为什么彻底

- 丢层是元数据操作，不拷贝 20+GB 基线，因此重启后数秒恢复。
- 基线从未被写，系统看到的块从一开始就是原始内容，不存在“文件被改坏再修复”。
- 用户态（`VoiClient`/`ImageManageHelper`/`MLD_*`）只做策略与编排，真正让写操作消失的是 `VOiKernel.sys` 的层映射。

### 10.5 证据边界

“每次 = 启动时丢弃/新建写层”由层生命周期、`CleanUselessBackfiles`、qcow2 快照/位图、以及现场 BackFile 大小变化共同支持；**具体在开机瞬间执行丢弃的唯一调用点尚未钉死**（客户端调用还是驱动按 `RestoreType/RestoreDate` 内部判定）。需在测试机抓 `0x222014/0x222058/0x2220F0` 与驱动 DbgPrint 确认。

### 10.6 用户态编排：MLD_*（MirrorLayeredHelper）

驱动负责“层怎么映射”，用户态负责“什么时候准备层、什么时候锁盘”。相关导出都在 `VoiOperSDK.dll`，源文件为 `MirrorLayeredHelper.cpp`，日志写 `MirrorLayered.log`：

| 函数 | 地址 | 作用 |
|---|---:|---|
| `MLD_Init` | 0x1800127F0 | 枚举分层盘符（`vfs1111111`），初始化镜像/层信息 |
| `MLD_Restore` | 0x180013EB0 | 等待分层盘就绪（最多 0x77 次、每次 1 秒），枚举逻辑盘，修复/重建 mirror layout |
| `MLD_MirrorLayeredCtl` | 0x180015FD0 | 等 `explorer.exe` 就绪；锁定命令下以用户身份启动 `MirrorLayeredLock.exe` |
| `MLD_ExtendDiskPartition` | — | 扩容分区，结束时删除 `C:\diskpart.script` |

`MLD_Restore` 的关键行为（反编译）：

- 通过 `FUN_180010BC0("vfs1111111")` + `FUN_1800108C0` 取分层盘符索引，失败则记 `GetLayeredDriveLetterIndex failed` 并重试。
- 成功枚举逻辑盘后，若为 mirror 布局，则 `OE_RunProcessByUser` 启动 `C:\Program Files (x86)\SPICE Guest Tools\SyncBackup\driverConfig.exe`，日志 `Mirror layout success/failed`。
- `MLD_MirrorLayeredCtl` 在 `explorer.exe` 未就绪时直接返回；锁定命令（optype==1）拉起 `MirrorLayeredLock.exe`。

边界：这些函数是“盘符/布局/锁屏”的编排，不是丢弃写层本身；真正的层选择仍由 OS 记录 + 驱动完成。这也解释了 `MirrorLayered.log` 里开机只有 `MLD_ExtendDiskPartition ... remove C:\diskpart.script` 的记录。

### 10.7 现场时间线（日志互证）

| 时间 | 事件 | 关键数据 |
|---|---|---|
| 2024-06-30 12:39:56 | VoiClient 启动 | `Os Student-3309`、`RestoreType[1]`、Backfile[1] 100MB |
| 2024-06-30 12:45:41 | 重启（6 分钟后） | Backfile[1] 涨到 1.1GB（写层在吸收写操作） |
| 2024-10-09 19:35:45 | 再次启动 | Backfile[1] 1.25GB、Backfile[2] 100MB |
| 2024-10-09 19:36:58 | 紧接着重启 | Backfile[2] 变为 0.6GB |
| 2026-12-08 16:02:39 | 启动 | Backfile 6.29GB / 1.78GB / 0.63GB |
| 2026-12-08 17:22:51 | 状态窗打开 | `StatusInfoUI.cpp InitWindow` 读版本 5.5.3.7240 |

观察：BackFile 文件在多次重启后仍存在且尺寸变化，说明写层文件是本地磁盘上的实体文件；“每次还原”体现在**启动时不再引用旧层/换新层**，旧层随后由 `CleanUselessBackfiles` 清理，而不是开机瞬间物理删除整盘数据。这一点与 10.5 的待验证项一致。

---

## 11. 本机修改还原模式（可行性与方法）

### 11.1 写入链路

```
VH_UpdateOsInfo(VP_OS_INFO)                 VoiOperSDK.dll 0x18001A360
  └ FUN_180019f10：VP_OS_INFO(0x87D6) → 驱动结构(0xFE20)
      └ VK_UpdateOsInfo(0xFE20)             VkCtrl.dll 0x17C0
          └ DeviceIoControl(\\.\VOiKernel, 0x222038, buf, 0xFE20)
              └ VOiKernel FUN_0001cbbc
                   ├ FUN_0001b588 按 UUID 找 OS 记录
                   ├ FUN_0001bd44 VerifyOsInfo（镜像条目/BackFile 一致性）
                   ├ FUN_0001c118 VerifyIMgFilesAllInOne
                   └ FUN_0001b4f4 UpdateOsBaseInfoPadToDisk（UpdateCacheToDisk 落盘）
```

要点：

- `VH_GetCurOsInfo` 返回当前系统的 `VP_OS_INFO`（0x87D6 字节）；修改后原样交给 `VH_UpdateOsInfo`，驱动按 UUID 找到记录并整条写回。
- 驱动不校验还原类型本身，只校验镜像/BackFile 结构；因此“保持其余字段不变、只改一个字节”的通过概率最高。
- 成功后状态码 `+0xFE18 == 0`；失败原因写入 `VoiClient.log` 的 `VH_UpdateOsInfo` 行。

### 11.2 字段布局（VP_OS_INFO）

| 偏移 | 含义 |
|---:|---|
| `0x00..0xA3` | OS 头（名称、UUID 等） |
| `0xA4` (word) | 转驱动 `0x7DFA` |
| `0xA6` (dword) | 转驱动 `0x7E10` |
| `0xAA..0xB9` | 16 字节，转驱动 `0x7DFE` |
| `0x34C + i*0xC91` | 第 i 条磁盘记录（0xC91 字节） |
| `+0xC88..+0xC90` | 每条磁盘记录尾部 9 字节扩展：`[0]` 标志、`[1]` **RestoreType**、`[2]` **RestoreDate**、其余保留 |
| `0x80F6` | 磁盘记录数（byte） |
| `0x8101/0x8102` | 桌面模式 / 3V 标志 |

换算：系统盘 `RestoreType` 绝对偏移 `0xFD5`，第 i 条为 `0xFD5 + i*0xC91`；`RestoreDate` 为 `0xFD6 + i*0xC91`。改类型时客户端会同时清零 `0xFD7/0xFD9/0xFDB` 三个 word。

驱动结构（0xFE20）映射（`FUN_180019f10` 实测）：

| 驱动结构 | 来源 |
|---|---|
| `0x000..0x0A4` | `VP + 0x000..0x0A4` |
| word `0x7DFA` | word `VP+0xA4` |
| dword `0x7E10` | dword `VP+0xA6` |
| `0x7DFE..0x7E0E` | 16 字节 `VP+0xAA` |
| byte `0x7DF8` | `VP+0x80F6`（磁盘数） |
| `0xA8 + i*0xC88` | `VP + 0x34C + i*0xC91` 的前 0xC88 字节 |
| `0x7E14` 起 0x9CB | `VH_GetOsExtInfoFromOsInfo` 输出（含每盘 9 字节） |
| dword `0xFE18` | 状态（置 0） |

### 11.3 方法 A：调用厂商 DLL（推荐）

前提：x64 进程；管理员或 SYSTEM（`\\.\VOiKernel` 的 ACL 未验证）；`VoiOperSDK.dll` 及其依赖可被加载（建议在 `C:\\Program Files\\VOI\\Platform\\client` 下运行）。

C# 示例（`csc /platform:x64`）：

```csharp
using System;
using System.IO;
using System.Runtime.InteropServices;

class SetVoiRestore
{
    [DllImport("VoiOperSDK.dll", CallingConvention = CallingConvention.Cdecl)]
    static extern int VH_GetCurOsInfo(IntPtr buf, uint a, uint b, IntPtr c);
    [DllImport("VoiOperSDK.dll", CallingConvention = CallingConvention.Cdecl)]
    static extern int VH_UpdateOsInfo(IntPtr buf, uint a, uint b, IntPtr c);

    const int SZ = 0x87D6, STRIDE = 0xC91, CNT = 0x80F6, RTYPE = 0xFD5, RDATE = 0xFD6;

    static void Main(string[] args)
    {
        int mode = args.Length > 0 ? int.Parse(args[0]) : 0; // 0开/1每次/2每周/3每月/4每天
        IntPtr p = Marshal.AllocHGlobal(SZ);
        for (int i = 0; i < SZ; i++) Marshal.WriteByte(p, i, 0);

        if (VH_GetCurOsInfo(p, 0, 0, IntPtr.Zero) != 0) { Console.WriteLine("Get failed"); return; }
        byte[] bak = new byte[SZ]; Marshal.Copy(p, bak, 0, SZ);
        File.WriteAllBytes("VoiOsInfo.bak", bak);

        int disks = Marshal.ReadByte(p, CNT);
        for (int i = 0; i < disks; i++)
        {
            int off = RTYPE + i * STRIDE;
            Console.WriteLine($"disk{i}: type={Marshal.ReadByte(p, off)} date={Marshal.ReadByte(p, off + 1)}");
            Marshal.WriteByte(p, off, (byte)mode);
            Marshal.WriteByte(p, off + 1, 0);
            for (int k = 0; k < 6; k++) Marshal.WriteByte(p, off + 2 + k, 0);
        }
        Console.WriteLine("Update=" + VH_UpdateOsInfo(p, 0, 0, IntPtr.Zero) + " (0=成功)");
        Marshal.FreeHGlobal(p);
    }
}
```

执行：备份 → 运行 → 重启 → 状态窗确认 → 建测试文件再重启验证。

### 11.4 方法 B：直接 IOCTL

不想依赖 SDK 时，可按 11.2 的映射手工拼 0xFE20，然后：

```c
HANDLE h = CreateFileW(L"\\\\.\\VOiKernel", GENERIC_READ|GENERIC_WRITE, 3, 0, OPEN_EXISTING, 0, 0);
DWORD ret = 0;
DeviceIoControl(h, 0x222038, buf, 0xFE20, buf, 0xFE20, &ret, 0);
// 结果看 *(DWORD*)(buf + 0xFE18)
```

风险高于方法 A：扩展块与每盘 9 字节的排布一旦错位，`VerifyOsInfo` 会拒绝，严重时触发驱动 `KeBugCheck(0xE6111112..0xE6111118)`。

### 11.5 改动能否留住

客户端每次启动都会用策略覆盖 OS 记录。`IMM_ConvertTDesktopStrategyToOsInfo`（`ImageManageHelper.dll` 0x18004B330）中：

```c
if (OS[0xFD5 + i*0xC91] != strategy->restoreType) {
    OS[0xFD5 + i*0xC91] = strategy->restoreType;
    // 清零 RestoreDate
}
OS[0xFD6 + i*0xC91] = strategy->restoreDate;
```

策略来自服务端（`IMM_RequestTDesktopStrategy` / `IMM_UpdateTerminalStrategy`，日志“Request %s strategy from server”）。因此：

- 联网正常启动：本地写入大概率在下次启动/策略刷新时被改回“每次”。
- 离线启动（断网/阻断管理服务器）：不会被下发覆盖，改动可留住；但客户端会重试，且失去其他管理功能。
- 管理台修改：唯一受支持、稳定的方式。
- 状态窗、编辑模式、还原点都不能替代改策略。

补充：机房“每次还原”会回滚 C:，工具与备份不要只放在系统盘；放 U 盘/数据盘/网络。

### 11.6 风险与回滚

1. 驱动对 OS 信息一致性有硬校验，写坏可能开机蓝屏；先在测试机验证。
2. `\\.\VOiKernel` 的 ACL 未验证，普通管理员可能被拒；可尝试 `psexec -s` 以 SYSTEM 运行。
3. 改成 `0`（完全开放）等于关闭保护，写入直接落基线；改回前数据不再受还原保护。
4. 多盘/3V 要改每一条磁盘记录（步长 0xC91），只改第一条可能仅系统盘生效。
5. 回滚：用 `VH_UpdateOsInfo` 把 `VoiOsInfo.bak` 原样写回；蓝屏场景需 WinPE 恢复元数据或重装。

### 11.7 验证清单

1. 只读 dump：确认磁盘数、`0xFD5` 当前值（应为 1）。
2. 改为 0 → 重启 → 状态窗显示“还原模式（完全开放）”。
3. 在 C: 建文件 → 重启 → 文件仍在。
4. 再重启一次 → 仍生效说明未被策略覆盖；回到“每次”则是服务端覆盖。
5. 查 `VoiClient.log`：`System image ucRestore[0]`、`IsNonRestoredTerminalDiskExist RestoreType[0]`。

## 12. 联网策略、patch 可行性与服务端形态

### 12.1 先澄清：不是“校验”，是策略拉取

客户端启动后并不会对还原模式做完整性校验；它是向服务端**请求 T-Desktop 策略并应用**。链路：

```
IMM_RequestDesktopStrategy（ImageManageHelper 0x180034850）
  └ IPC vtable+0x10(module="voi_server", func="clientconfigmodel",
        sub="clientgetsceneconfig" | "clientgetpersonalconfig", timeout=30000)
      └ UriBinder（uribinder.dll）：读取 plugin.json 的 serveraddr
          └ ZeroMQ over TCP：tcp://<serveraddr>（样本为 192.168.3.241:678）
```

`IMM_RequestDesktopStrategy` 里还能看到返回长度校验：场景策略要求 `count*0xCA + 1 == len`；取回后由 `IMM_ConvertTDesktopStrategyToOsInfo` 写进 OS 记录。

因此“联网校验失效”的准确说法是：**让策略应用不再改写本机 OS 记录**。这比拦截网络更简单、副作用更小。

### 12.2 服务端与端口形态

| 项 | 观察值 | 说明 |
|---|---|---|
| 管理服务地址 | `plugin.json` → `192.168.3.241:678` | `UriBinder` 拼成 `tcp://<serveraddr>` 后 `zmq_connect` |
| 传输 | ZeroMQ 4.2.1 over TCP | `uribinder.dll` 同时含 Boost.Asio、内嵌 HTTP、`application/json`、`requestid` |
| 本地端点 | `tcp://127.0.0.1:678`（硬编码兜底） | UriBinder 本机绑定，供插件/组件调用 |
| 本地 HTTP | `ports.json` → `port_http = 60000` | `start_httpserver`，端口缺失时报 `get http port error` |
| 核心端口 | `ports.json` → `port_core = 567` | 参与本地/核心端点配置（具体绑定方向未逐行确认） |
| 镜像分发 | `config.json` → `btserver 192.168.3.241:20100` | BitTorrent/镜像传输，与策略 RPC 分离 |
| 协议层 | `oe_client_base.dll` | `PROTO_TAG`、`NET_COPY_BASE_VERSION`、`INTERNAL_CMD_LOGIN_REPLAY`、login id 校验 |

结论：管理端是 **OS-Easy VOI 管理服务（Windows 服务/管理台），在 TCP 678 上提供 ZMQ RPC**；567/60000 是客户端本地 IPC/HTTP 端口，20100 是镜像分发端口，三者不要混为一谈。

### 12.3 Patch 方案：跳过策略对还原类型的写入

系统盘分支（`VP_OS_INFO + 0xFD4 == 0`）的汇编：

```asm
0x18004BBAC  MOVZX EAX, byte ptr [RSI + 0x77]      ; 策略里的 restoreType
0x18004BBB0  CMP byte ptr [RBX + RDI + 0xFD5], AL
0x18004BBB7  JZ  0x18004BBDB
0x18004BBB9  MOV byte ptr [RBX + RDI + 0xFD5], AL  ; ← 覆盖还原类型
0x18004BBC0  MOV word ptr [RBX + RDI + 0xFD7], R12W
0x18004BBC9  MOV word ptr [RBX + RDI + 0xFD9], R12W
0x18004BBD2  MOV word ptr [RBX + RDI + 0xFDB], R12W
0x18004BBDB  MOVZX EAX, byte ptr [RSI + 0x78]
0x18004BBDF  MOV byte ptr [RBX + RDI + 0xFD6], AL  ; ← 覆盖 RestoreDate
```

补丁（`ImageManageHelper.dll`）：

| 位置 | 文件偏移 | 原字节 | 改为 | 作用 |
|---|---|---|---|---|
| `0x18004BBB9` | `0x4AFB9` | `88 84 3B D5 0F 00 00` | `90 90 90 90 90 90 90` | 禁止改写 RestoreType |
| `0x18004BBDF` | `0x4AFDF` | `88 84 3B D6 0F 00 00` | `90 90 90 90 90 90 90` | 禁止改写 RestoreDate |

数据盘分支同理：`0x18004BA26`（file offset `0x4AE26`）、`0x18004B7F9`（`0x4ABF9`）；多盘环境需要一并处理。

效果：策略仍会正常拉取，日志仍打印 `System image ucRestore[x]`，但策略值写不进 OS 记录；`VH_UpdateOsInfo` 设置的值得以保留。

**持久化问题**：`ImageManageHelper.dll` 位于 C:（受还原保护），文件补丁会在重启后消失。可选：

1. 把改过的 DLL 放到非还原盘（ToolsImg/数据盘），并让加载路径指向它（需确认插件是按绝对路径还是搜索路径加载，尚未验证）。
2. 每次开机在 `VoiClient` 加载插件前做内存补丁（需要非还原盘上的引导/服务，受“每次还原”限制）。
3. 不补客户端，改在服务端或网络侧（见 12.4）。

未观察到插件签名/哈希校验；驱动只校验 OS 信息结构一致性。但这不等于客户端不会做其他完整性检查，需动态验证。

### 12.4 官方路径评估

| 方案 | 可行性 | 说明 |
|---|---|---|
| 管理台改策略 | 高（推荐） | 唯一受支持、可持久；控制台把该桌面的还原方式改为“完全开放/每天”等 |
| `VH_UpdateOsInfo`（DLL） | 中 | 厂商导出 API，能写回 OS 记录；不 patch 就会被下次策略应用覆盖 |
| 本地模拟服务端 | 中低 | 需要实现 ZMQ RPC（帧格式、requestid、login id）；可用一台非还原机器冒充 `serveraddr`，返回 `count=1 + 1×0xCA` 的策略记录，把 `+0x77` 改为 0、`+0x78` 改为 0 |
| 拦截/阻断 678 | 低 | 客户端会重试；离线时是否仍应用缓存策略未验证 |

假服务端的关键：策略结构 `VOI_SCENE_STRATEGY` 大小 `0xCA`，`+0x77` 还原类型、`+0x78` 还原日期（由 `IMM_ConvertTDesktopStrategyToOsInfo` 的取值偏移反推）。响应包为 `1 字节 count + count×0xCA`。ZMQ 机制含 NULL/PLAIN/CURVE，样本未配置密钥，实际可能为 NULL/PLAIN；需抓一次真实请求确认。

### 12.5 建议的验证顺序

1. 只读验证：在测试机抓 `tcpdump -i any port 678 -w voi.pcap`，重启客户端，确认请求/响应与策略记录。
2. 先试 `VH_UpdateOsInfo` 改 0，联网重启，观察是否被改回（验证覆盖时机）。
3. 再试文件补丁（改好的 DLL 放非还原盘或临时替换），重启看状态窗与 `VoiClient.log`。
4. 最后试假服务端（独立机器，改 `plugin.json` 的 serveraddr 指向它），验证是否返回自定义策略。

### 12.6 风险

- 补丁错位会破坏 `ImageManageHelper` 加载，客户端可能无法登录/更新；保留原 DLL 与哈希。
- 假服务端若不实现完整握手，客户端会反复重试，可能影响正常管理。
- 改“完全开放”后系统盘不再受保护，测试机数据会真实落盘。
- 生产机房改动可能与管理台策略冲突，先隔离测试。

### 12.7 未决问题

- `plugin.json` 的 `serveraddr` 是否在每次登录时被管理台重写。
- ZMQ 实际 socket 类型（REQ/REP、DEALER/ROUTER）与握手字段。
- 策略请求是每次启动必发，还是仅在收到管理台通知时发；离线是否使用缓存。
- 567 与 678 的精确分工（本地核心 vs 管理服务）。

---

## 附录 A：函数与地址索引

| 模块 | 地址 | 名称/作用 |
|---|---|---|
| TrayClient.exe | 0x140031790 | `CStatusInfoWnd::InitWindow` |
| TrayClient.exe | 0x140044500 | `clientGetStatusInfo` IPC 包装 |
| TrayClient.exe | 0x140108690 | 字符串 `desktop_mode_val` |
| TrayClient.exe | 0x140108808 | 字符串 `desktop_mode_key` |
| TrayClient.exe | 0x14010C088 | 字符串 `clientGetStatusInfo` |
| HeartBeatHelper.dll | 0x180001F30 | 模型加载/注册 IPC 处理器 |
| HeartBeatHelper.dll | 0x1800011F0 | `clientGetStatusInfo` 处理器 |
| HeartBeatHelper.dll | 0x180001C10 | 状态结构填充器 |
| VoiOperSDK.dll | 0x18001B780 | `VH_GetCurOsInfo` |
| VoiOperSDK.dll | 0x180019D20 | `VH_GetAllOsInfo` |
| VoiOperSDK.dll | 0x180017880 | `VH_GetMachineInfo` |
| VkCtrl.dll | 0x1740 | `VK_GetOsInfoArray` |
| VkCtrl.dll | 0x180001010 | `SafeIOCTL`（CreateFile + DeviceIoControl） |
| VoiClient.exe | 0x1400269D0 | `WriteBGInfoData`（写 bginfo 注册表） |
| VoiClient.exe | 0x1400280E1 | `RestoreType` 字符串写入点 |
| VoiOperSDK.dll | 0x18001A360 | `VH_UpdateOsInfo`（写回 OS 记录） |
| VoiOperSDK.dll | 0x180019F10 | `CopyVpOsInfoToVkOsInfo`（0x87D6 → 0xFE20） |
| VoiOperSDK.dll | 0x180001150 | `BFH_CreateBackFile` |
| VoiOperSDK.dll | 0x180001D40 | `BFH_CleanUselessBackfiles` |
| VoiOperSDK.dll | 0x1800127F0 | `MLD_Init` |
| VoiOperSDK.dll | 0x180013EB0 | `MLD_Restore` |
| VoiOperSDK.dll | 0x180015FD0 | `MLD_MirrorLayeredCtl` |
| VkCtrl.dll | 0x17C0 | `VK_UpdateOsInfo`（IOCTL 0x222038） |
| VOiKernel.sys | 0x145BC | IOCTL 分发器 |
| VOiKernel.sys | 0x1CBBC | `UpdateOsInfo` 处理器（校验/落盘） |
| VOiKernel.sys | 0x1F238 | `CreateAllVDiskForOsIndex`（建虚拟盘） |
| VOiKernel.sys | 0x201BC | `OpenEditLayer` |
| VOiKernel.sys | 0x1FFC8 | `CreateBackfile` |
| VOiKernel.sys | 0x21768 | `V3PartRestore`（3V 直接回写） |
| ImageManageHelper.dll | 0x18004B330 | `IMM_ConvertTDesktopStrategyToOsInfo`（策略覆盖 0xFD5） |
| ImageManageHelper.dll | 0x180034850 | `IMM_RequestDesktopStrategy`（voi_server RPC） |
| ImageManageHelper.dll | 0x18004BBB9 | 系统盘 RestoreType 写入（patch 点） |
| ImageManageHelper.dll | 0x18004BBDF | 系统盘 RestoreDate 写入（patch 点） |
| uribinder.dll | 0x180034D90 | UriBinder 端点/配置加载（ZMQ/HTTP） |
| ImageManageHelper.dll | 0x180021D40 | 合并前 `BFH_CleanUselessBackfiles` |

## 附录 B：关键证据 ID（REA）

| Evidence | 内容 |
|---|---|
| `ev_7c88d126a14822ead54dbec6b0726a514e256a1544a3499195e91c0825d54d03` | TrayClient binary_overview |
| `ev_ce5d137d9b2118c9f56834baf6f4cdf1066ca51457bd1a2da3d32585b9ad3ef8` | VoiClient binary_overview |
| `ev_8469bd63fa7c0e1b9b488a5fbaf986ac79165128c4f8d9dcd1147f4d1fb44c54` | HeartBeatHelper binary_overview |
| `ev_3207b63b0b7c2c6908747bbde86a7c6a2841f94a7b204d7289cef8b234fa0554` | VoiOperSDK binary_overview |
| `ev_3ae4c74ff105767caf414239f8489cb92e0ea1e7d370c92b2c8cf997419cdc23` | TrayClient `desktop_mode` 字符串搜索 |
| `ev_6e9b9522ef554bcb18f25aa319cd74b2c4cfd971ea2af86b957e4ed7da467c53` | TrayClient StatusInfo 函数搜索（空结果；符号已剥离） |
| `ev_79089762f9ef894d99137cbd0bf827b6548599b9aedcdbfcc7f94c4732079c9c` | VOiKernel.sys binary_overview |

## 附录 C：复现命令（字符串层）

```bash
# 1) 定位“还原”字样（UTF-16LE / UTF-8 / GBK）
python3 - <<'PY'
import os
pats = {"u16":"还原".encode("utf-16-le"), "utf8":"还原".encode(), "gbk":"还原".encode("gbk")}
for dp,_,fs in os.walk("."):
    for f in fs:
        p=os.path.join(dp,f); b=open(p,"rb").read()
        h=[k for k,v in pats.items() if v in b]
        if h: print(p,h)
PY

# 2) 读取中文语言包
iconv -f UTF-16LE -t UTF-8 Language/Language_zh-cn.ini | sed -n '120,140p'

# 3) 查引用这些文案的二进制
grep -rlia 'STATUS_RESTORE_EVERYTIME' .
grep -rlia 'clientGetStatusInfo' .
grep -rlia 'clientBaseModule' .
```

## 附录 D：未知项与未验证项

1. 窗口样式位（`WS_EX_TOOLWINDOW`/`WS_POPUP`/`WS_EX_NOACTIVATE`）未在反编译中逐一确认；“点击桌面消失”的隐藏触发点未单步验证。
2. `ImageManageHelper.dll`、`DisklessSendLoginHelper.dll` 同样含 `clientGetStatusInfo`/`clientBaseModule` 字面量，其注册角色未逐个验证；本次确认的是 `HeartBeatHelper.dll` 的注册与实现。
3. 状态结构 0x191/0x192/0x193/0x194 的业务语义为推断。
4. 已展开：`VP_OS_INFO` 的磁盘记录步长 `0xC91`、尾部 9 字节扩展、`0xFD5/0xFD6` 字段与驱动 `0xFE20` 映射（第 10、11 章）；剩余未知是 9 字节扩展中其余字段的语义。
5. `\\.\VOiKernel` 的设备 ACL 未验证：普通管理员是否能打开、是否必须 SYSTEM，尚未确认。
6. “每次还原”在启动瞬间丢弃/新建写层的唯一调用点未定位（第 10.5 节），需开机抓 `0x222014/0x222058/0x2220F0` 与驱动 DbgPrint。
7. 管理台策略下发协议与本地缓存位置未分析；本地改动被覆盖的准确时机（启动/登录/策略推送）未动态验证。
8. 驱动 `UpdateOsInfo` 的持久化细节（`UpdateCacheToDisk` 的具体落盘位置与校验和）未展开。
9. 未做任何动态执行、未连接真实管理台，服务端存储结构未验证。

---

*报告结束。所有地址与偏移来自 REA 静态反编译结果；伪代码为 Ghidra 生成，变量名做了可读性整理，未改变控制流与常量。*

---

## 13. 落地复核：工具箱实现时重跑的证据

本节记录工具箱「VOI 还原」页实现过程中用 REA（Ghidra 12.1.4）重新核对过的结论；与前面各章冲突时以本节为准（前面章节为首次分析，本节为写入实现前的复核）。

### 13.1 SDK 调用契约（逐函数）

| 函数 | 缓冲 | 内部 IOCTL | 返回语义 |
|---|---|---|---|
| `VH_GetCurOsInfo(buf,0,0,0)` | 0x87D6 | 0x222030 @0x7F0CB0 | 0 成功 |
| `VH_UpdateOsInfo(buf,0,0,0)` | 内部转 0xFE20 | 0x222038 @0xFE20 | 0 成功、1 失败 |
| `VH_UpdateOsExtension(buf,0,0,0)` | 0x80A8 | 0x22203C @0x80A8 | 0 成功 |
| `VH_IsCurOsEditMode()` | 0x87D6 | 0x222030 | 1 = 编辑模式 |
| `VH_CancelCurOsEditMode()` | 0x87D6 + 0xC29 | 0x222030 + `VH_SetParam` | 1 成功 |
| `VH_ListSnapshot(a,b,out)` | out 0x150，内容 0x150+n*0x114 | 0x2220F8 | 0xD 表示要更大缓冲 |

要点：`VH_UpdateOsInfo` 把驱动失败码折叠成 1（`uVar4 = *(int *)(lVar1 + 0xfe18) != 0`），本地无法从返回值区分「结构不对」与「权限不足」，失败详情只在日志里。

`VK_*` 同族：`VK_ListSnapshot` 状态在 `+0x14C`、输入长度 0x150、输出 `0x150 + *(int *)(buf+0x148)*0x114`；`VK_OpenEditLayer` 0x2220D0 @0x158、`VK_CloseEditLayer` 0x2220DC @0x10、`VK_GetBackfileSize` 0x22201C @0x18。

### 13.2 驱动侧校验与数据结构

`UpdateOsInfo`（`VOiKernel.sys 0x1CBBC`）的顺序是：

1. `FUN_0001b588` 按 UUID 找记录，找不到返回状态 4（`VK_RET_NOTFIND`）；
2. `FUN_0001bd44 VerifyOsInfo`：要求 `buf+0x7DF8 < 0xB`（最多 10 条磁盘记录），逐条比对镜像标签（`TerminaImgTag` / `ToolsImgTag`），并检查共享盘的 backfile/base/merge 计数必须为 0；
3. `FUN_0001c118 VerifyIMgFilesAllInOne`；
4. `FUN_0001c460` 把 0xFE20 摊进 `OS_BASE_INFO_PAD`（每条 `0x163` 步长，含 `memcpy(... + 0x1000, param + 0x3F0A, 0x8000)`）后落盘。

关键结论：驱动不校验还原类型/日期的取值，只校验镜像结构。因此「只改扩展字节」是最安全的路径；真正的风险来自把 0xFE20 其他字段拼错（被 `VerifyOsInfo` 拒绝，或直接触发 bugcheck）。

### 13.3 策略覆盖写点（全字节扫描确认）

`ImageManageHelper.dll` 样本的 SHA-256 为 `df80e981a7f40a83084ac91d7c949626ad47dffc03876b764dea8d508ec5aa0c`。

该 DLL 中 `mov [rbx+rdi+0xFD5], al`（字节 `88 84 3B D5 0F 00 00`）与 `mov [rbx+rdi+0xFD6], al`（字节 `88 84 3B D6 0F 00 00`）各出现 3 次，共 6 个写点：

| 类型写入点 | 偏移 | 日期写入点 | 偏移 |
|---|---|---|---|
| 系统盘 | 0x4AFB9 | 系统盘 | 0x4AFDF |
| 数据盘 A | 0x4AE26 | 数据盘 A | 0x4AE4C |
| 数据盘 B | 0x4ABF9 | 数据盘 B | 0x4AC22 |

v4 只列了系统盘两点并提到数据盘两点；复核后确认数据盘有两组，且日期写入点同样需要处理。

策略字段偏移也在字节层复核：`0x4AFAC` 处 `0F B6 46 77` 即 `movzx eax,[rsi+0x77]`，`0x4AFDB` 处 `0F B6 46 78` 即 `movzx eax,[rsi+0x78]`，与第 12.3 节一致。

### 13.4 工具箱的实现取舍

| 决策 | 理由 |
|---|---|
| 只改 VP_OS_INFO 的扩展字节，再由厂商 `VH_UpdateOsInfo` 转 0xFE20 | 避免手拼 0xFE20 被 `VerifyOsInfo` 拒绝或触发 bugcheck |
| 写前必须生成原始二进制备份，写后回读逐盘比对 | SDK 把失败码折叠成 1，只能靠回读判断真实结果 |
| 比对只看目标字节，不比整块 | 驱动会按记录回填 `+0x7DFA` 等字段，整块必然不等 |
| 补丁要求 6 个站点全部为原字节才动手 | 有站点不符说明 DLL 版本不同，按偏移写等于随机破坏指令 |
| 抓策略包用本地 ZMQ 透明转发，不伪造响应 | 不改协议、不引入假数据，抓完立即还原 plugin.json |

### 13.5 仍未验证（与 12.7、附录 D 合并）

1. 控制设备 `VOiKernel` 的 ACL：普通管理员能否 `VH_UpdateOsInfo` 成功，仍需真机确认。
2. 真实管理端 678 端口的 ZMTP 握手形态（NULL / PLAIN / CURVE）与策略回包的实际分帧。
3. 「每次还原」在启动瞬间丢层的唯一调用点，以及 `RestoreDate` 的解释（每周 1-7 还是 0-6）。
4. `VH_UpdateOsExtension`（IOCTL 0x22203C）的业务语义，以及 9 字节扩展里其余字段的用途。

