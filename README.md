# Os-Easy 研究仓库

Os-Easy 多媒体教学系统的**程序样本留档** + **逆向验证脚本** + **GitHub Actions 复现工作流**。
全部内容用于对自有资产的授权测试：在 GitHub 托管的 Windows runner 上安装并运行真实组件，
把静态逆向结论用真实报文和真实进程行为验证一遍。

## 目录结构

```
.
├── README.md                       ← 本文件
├── run.bat                         ← Windows 双击入口（抓口令）
├── samples/os-easy/                ← 教学系统安装目录解包（2148 个文件，只读基线）
├── tools/
│   ├── frida/                      ← frida 挂钩与解密链
│   │   ├── agent.js  probe_api.js  probe_hook.js  hook_crypto.js
│   │   ├── hook_crypto.py
│   │   └── decrypt.py
│   ├── auto.py                     ← UI 自动化（开菜单、扫表格行、截图）
│   ├── portcheck.py                ← 监听 / 绑定地址 / 注入探测
│   ├── lisshelper8045_probe.py     ← 8045 UDP 实测探针
│   ├── mmpc9030_gui.py             ← 9030 报文测试台（GUI）
│   ├── mmpc_regress.py             ← 9030 全命令回归
│   ├── fake_teacher_9003.py        ← 假教师（9003 协议）
│   ├── fake_teacher_9003_gui.py
│   ├── fake_student_9003.py
│   ├── arp_lab_test.py  arp_teacher_poison.py
│   ├── mmpc9030_rce_demo.py  mmpc9030_rce_gui.py
│   ├── zero_file_cmd_9003.py       ← 9003 无落盘命令通道
│   ├── gui_capture.py
│   └── 9003_teacher_frames.json    ← 抓包得到的真实教师帧
├── ci/
│   ├── patch_check.py              ← 内存/文件补丁校验器（CI 与本地通用）
│   └── patch_spec.json             ← 补丁点清单（RVA + 原始字节 + 期望字节）
└── .github/workflows/              ← 16 个工作流，见其中的 README.md
```

## 我该去哪儿

| 想做的事 | 去哪儿 |
|---|---|
| 在真实 Windows 上复现某个结论 | `.github/workflows/`，按前缀找：`probe-*` 探测、`re-*` 抓解密、`ui-*` 界面、`verify-*` 校验 |
| 本地跑工具 | `python tools/mmpc9030_gui.py`、`python tools/mmpc_regress.py`、`python ci/patch_check.py --samples samples/os-easy` |
| 改补丁点 | 改 `ci/patch_spec.json`，再跑 `verify-mem-patch` 工作流 |
| 看某个报文的原始字段 | `tools/9003_teacher_frames.json`、`tools/fake_teacher_9003.py` |

## 约定

1. **`samples/os-easy/` 是只读基线**（2148 个文件）。要改就另存副本，不要就地改；
   基线指纹由外部 `baseline/verify.py` 做"远端树 SHA 单值比对"。
2. 工作流一律 `.github/workflows/<前缀>-<主题>.yml`，前缀只允许 `probe-` / `re-` / `ui-` / `verify-`。
   GitHub Actions **不支持工作流子目录**，分组只能靠前缀。
3. 脚本按域放 `tools/`（frida 相关放 `tools/frida/`），不要再散落在根目录。
4. 写进 `.bat` / PowerShell 的字符串必须是纯 ASCII，注释可以中文。
5. 提交前至少跑一次受影响的最小工作流，确认路径没写错。
6. 样本目录现在是两层 `samples/os-easy`，PowerShell 里访问整体加引号：`"samples/os-easy"`。

## 关联

交付给客户侧的图形化工具箱在另一个仓库 `OsEasy-ToolKit`，本仓库的结论会同步过去。
