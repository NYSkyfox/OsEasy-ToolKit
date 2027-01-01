# -*- coding: utf-8 -*-
"""补丁数据表（由既有工具导出，勿手改；新增补丁请改本文件或提供 JSON）。"""
from __future__ import annotations

from oseasy_toolkit.core import ospaths as OSPATHS

DEFAULT_DIRS = OSPATHS.DEFAULT_INSTALL_DIRS  # 默认 C:\Program Files (x86)\Os-Easy\...

SOLUTIONS = [{'key': 'max_connect', 'name': '解除学生机连接数上限', 'tag': '[治本·推荐]', 'target': 'MainLogic.dll', 'loc_type': 'anchor', 'anchor': bytes.fromhex("3b91b00000000f8da6000000"), 'anchor_off': 6, 'orig': bytes.fromhex("0f8da6000000"), 'new': bytes.fromhex("909090909090"), 'md5': '022b8f1be58b9c02a0d4f0022d038f0f', 'size': 1684480, 'desc': 'NOP 掉 MainLogic.dll 中『当前连接数 ≥ 授权点数则拒绝』的判定（NodeManager m_nCurConnectsOnline 判定）。直接命中『无狗最多 5 台』的根因，学生机可连任意多台，且独立于加密狗逻辑。'}, {'key': 'nodog_dialog', 'name': '消除“未找到加密狗”启动弹窗', 'tag': '[Teacher.exe]', 'target': 'Teacher.exe', 'loc_type': 'anchor', 'anchor': bytes.fromhex("558bec6aff687f18"), 'anchor_off': 0, 'orig': bytes.fromhex("558bec"), 'new': bytes.fromhex("31c0c3"), 'md5': '7b999b972ea50b540c44800be1e4e465', 'size': 3732480, 'desc': 'NOP 掉启动时按狗状态弹窗的分发函数。仅消除弹窗表象，不解除点数限制，建议配合方案1使用。'}, {'key': 'stu_exit_pwd', 'name': '学生端退出密码恒通过', 'tag': '[Student.exe]', 'target': 'Student.exe', 'loc_type': 'multi', 'md5': '326a77edb4b5d03eaeeb7dafa2d9e08e', 'size': 2161152, 'desc': '【学生端】托盘/主页『退出』时要求输入密码（与 core.conf 里 Crypto++ 加密的密文比对）。本 patch 把总校验函数 FUN_004b5460 改为恒返回『密码正确』，随便输什么都能退出。锚点含该函数独有 SEH 地址，全文件唯一。', 'patches': [{'label': '退出密码恒正确', 'anchor': bytes.fromhex("558bec6aff681caf5600"), 'anchor_off': 0, 'orig': bytes.fromhex("558bec6aff68"), 'new': bytes.fromhex("b801000000c3")}]}]

MEM_PATCHES = [{'key': 'mmpc', 'num': '⑥', 'group': 'stu', 'btn': '⑥ 行为管控(MMPC)', 'title': '禁用行为管控', 'proc': 'MMPC.exe', 'module': 'MMPC.exe', 'rva': 112992, 'anchor': bytes.fromhex("558bec51894dfc8b450850e8"), 'anchor_off': 0, 'orig': bytes.fromhex("558bec"), 'new': bytes.fromhex("31c0c3"), 'label': 'MMPC 管控分发', 'effect': '教师端下发的管控指令(断网/USB/应用限制)不再执行', 'miss': 'MMPC 服务未运行？', 'note': '服务重启/系统重启后 patch 丢失'}, {'key': 'maxconnect', 'num': '⑦', 'group': 'tch', 'btn': '⑦ 连接数(MainLogic)', 'title': '解除连接数限制', 'proc': 'Teacher.exe', 'module': 'MainLogic.dll', 'rva': 652576, 'anchor': bytes.fromhex("3b91b00000000f8da6000000"), 'anchor_off': 6, 'orig': bytes.fromhex("0f8da6000000"), 'new': bytes.fromhex("909090909090"), 'label': 'MainLogic 连接数上限', 'effect': '第 6、7、8…台学生机不再被拒', 'miss': '教师端未运行？', 'note': '教师端/系统重启后 patch 丢失'}, {'key': 'stupwd', 'num': '⑧', 'group': 'stu', 'btn': '⑧ 退出密码(Student)', 'title': '退出密码恒通过', 'proc': 'Student.exe', 'module': 'Student.exe', 'rva': 742496, 'anchor': bytes.fromhex("558bec6aff681caf5600"), 'anchor_off': 0, 'orig': bytes.fromhex("558bec6aff68"), 'new': bytes.fromhex("b801000000c3"), 'label': 'Student 退出密码', 'effect': '学生端退出时随便输什么密码都能通过', 'miss': '学生端未运行？', 'note': '学生端/系统重启后 patch 丢失'}, {'key': 'noshutdown', 'num': '⑨', 'group': 'stu', 'btn': '⑨ 关机拦截(Student)', 'title': '拦截远程关机/重启', 'proc': 'Student.exe', 'module': 'Student.exe', 'rva': 693856, 'anchor': bytes.fromhex("558bec"), 'anchor_off': 0, 'orig': bytes.fromhex("558bec"), 'new': bytes.fromhex("31c0c3"), 'sanity': [64, bytes.fromhex("ff15")], 'label': 'Student 关机/重启', 'effect': '教师端远程关机 / 远程重启指令失效（一个点封两个动作）', 'miss': '学生端未运行？', 'note': '学生端/系统重启后 patch 丢失'}, {'key': 'screencap_nop', 'num': '⑩', 'group': 'stu', 'btn': '⑩ 停止截屏(StudentLogic)', 'title': '停止截屏发送', 'proc': 'Student.exe', 'module': 'StudentLogic.dll', 'rva': 513616, 'anchor': bytes.fromhex("558bec"), 'anchor_off': 0, 'orig': bytes.fromhex("558bec"), 'new': bytes.fromhex("31c0c3"), 'label': 'StudentLogic 截图流水线', 'effect': '截屏发送立即停止（教师端画面定格、状态灯仍在线），无需重启学生端', 'miss': '学生端未运行？', 'note': '学生端/系统重启后 patch 丢失；需持久请用「文件 Patch」第 9 项'}, {'key': 'mc_screen', 'num': '⑬', 'group': 'stu', 'btn': '⑬ 屏幕广播(MultiClient)', 'title': '禁用屏幕广播', 'proc': 'MultiClient.exe', 'module': 'MultiClient.exe', 'rva': 182406, 'anchor': bytes.fromhex("83bddcfbffff120f85d6030000"), 'anchor_off': 7, 'orig': bytes.fromhex("0f85d6030000"), 'new': bytes.fromhex("e90311000090"), 'label': 'MultiClient 广播帧分派：直接丢弃', 'effect': '教师端任何形式的屏幕广播在本机被整体丢弃：不显示画面、不锁键鼠、不切换桌面', 'miss': 'MultiClient 未运行？', 'note': '进程/系统重启后 patch 丢失；需持久请用「修补」第 5 项'}, {'key': 'mouse_lock', 'num': '⑭', 'group': 'stu', 'btn': '⑭ 键鼠锁(MultiClient)', 'title': '不锁键鼠', 'proc': 'MultiClient.exe', 'module': 'MultiClient.exe', 'rva': 107024, 'anchor': bytes.fromhex("558bec6aff68c6f74d0064a1000000005081ec98000000a16433510033c58945f0508d45f464a300"), 'anchor_off': 0, 'orig': bytes.fromhex("558bec"), 'new': bytes.fromhex("31c0c3"), 'label': 'MultiClient 键鼠锁总控', 'effect': '屏幕广播启动时不再锁键盘与鼠标（FUN_0041ae10 是 {"lock":N} 的唯一解析点，其下游 FUN_00418c90 只被它调用）', 'miss': 'MultiClient 未运行？', 'note': '进程/系统重启后 patch 丢失'}, {'key': 'broadcast_as_window', 'num': '⑯', 'group': 'stu', 'btn': '⑯ 屏幕广播窗口化(MultiClient)', 'title': '屏幕广播窗口化（参数级）', 'proc': 'MultiClient.exe', 'module': 'MultiClient.exe', 'rva': 103383, 'anchor': bytes.fromhex("8b4520508d8d14ffffffe8"), 'anchor_off': 0, 'orig': bytes.fromhex("8b4520"), 'new': bytes.fromhex("31c090"), 'label': 'ScreenRender 启动参数 fullscreen 恒 0', 'effect': '全屏广播拉起 ScreenRender 时 fullscreen 由 1 变 0 → 建带边框比例窗口，不再 WS_POPUP 全屏；对区域/窗口广播无任何影响', 'miss': 'MultiClient 未运行？', 'note': '进程/系统重启后 patch 丢失；需持久请用「修补」第 6 项。可配合 ⑭(不锁键鼠) 与 ⑰(不切黑桌面) 自由组合'}, {'key': 'fullscreen_desktop', 'num': '⑰', 'group': 'stu', 'btn': '⑰ 不切换新桌面(MultiClient)', 'title': '广播不切换桌面', 'proc': 'MultiClient.exe', 'module': 'MultiClient.exe', 'rva': 61274, 'anchor': bytes.fromhex("750a8b45d4c6801001000001"), 'anchor_off': 0, 'orig': bytes.fromhex("750a8b45d4c6801001000001"), 'new': bytes.fromhex("750a8b45d4c6801001000000"), 'label': 'MultiClient 桌面切换开关 switchFlag', 'effect': '全屏广播不再切换任何桌面（含 NetTeachingDesktop 与真实桌面）', 'miss': 'MultiClient 未运行？', 'note': '本项是 ⑯「屏幕广播窗口化」的可选子项之一，可单独勾选。进程/系统重启后 patch 丢失。'}]

MMPC_FILE = {'target': 'MMPC.exe', 'expected_size': 551424, 'md5': '4ea4493c99b2ecb52f6ecce57048be97', 'anchor': bytes.fromhex("558bec51894dfc8b450850e8d068"), 'orig': bytes.fromhex("558bec"), 'new': bytes.fromhex("31c0c3")}

EXTRA_TARGETS = [{'key': 'mc_behavior', 'name': '禁用行为管控（MultiClient）', 'tag': '[学生端]', 'desc': 'patch MultiClient.exe 行为管控入口 0x18BA0，教师端下发的网络/USB/程序管控在学生机失效。屏幕广播与键鼠锁保留。', 'files': [{'name': 'MultiClient.exe', 'loc_type': 'offset', 'md5': 'b8bb9b809e8f45918f6759d4cb51f5b0', 'size': 1189376, 'points': [{'label': '行为管控转发', 'offset': 101280, 'orig': bytes.fromhex("558bec"), 'new': bytes.fromhex("31c0c3")}]}]}, {'key': 'mc_screen', 'name': '禁用屏幕广播（MultiClient 分发点丢弃）', 'tag': '[学生端]', 'desc': 'patch MultiClient.exe 的广播帧分派 FUN_0042b8c0：把 cmd=0x1D/0x1F 的广播帧直接 JMP 到函数返回点（0x42D98E），整帧丢弃。效果：教师端任何形式的屏幕广播（全屏/区域/窗口）在本机都不显示、不锁键鼠、不切换桌面。与「窗口化」类方案互斥（二选一）。', 'files': [{'name': 'MultiClient.exe', 'loc_type': 'anchor', 'md5': 'b8bb9b809e8f45918f6759d4cb51f5b0', 'size': 1189376, 'points': [{'label': '广播帧分派 → 直接丢弃', 'anchor': bytes.fromhex("83bddcfbffff120f85d6030000"), 'anchor_off': 7, 'orig': bytes.fromhex("0f85d6030000"), 'new': bytes.fromhex("e90311000090")}]}]}, {'key': 'sr_windowed', 'name': '屏幕广播窗口化（MultiClient 参数级·自动联动子项）', 'tag': '[学生端·推荐]', 'desc': 'patch MultiClient.exe 的 ScreenRender 启动参数序列化点 FUN_00419dd0 (0x419FD7)：把 fullscreen 的取值从「mode 原值」改为恒定 0。全屏广播时 mode=1 会被写进 JSON 的 fullscreen，ScreenRender 收到 1 就建 WS_POPUP 全屏窗；改成 0 后 ScreenRender 建 WS_CAPTION|WS_THICKFRAME 比例窗口（与真·窗口广播完全一致）。\n  ▸ 子项「不锁键盘鼠标」：patch FUN_0041ae10（{"lock":N} 唯一解析点），键鼠两条链路一并放开。\n  ▸ 子项「不切换黑桌面」：patch switchFlag(+0x110) 恒 0，两处 SwitchDesktop 均被跳过。\n  两个子项默认勾选，可单独取消。均作用于常驻进程 MultiClient，无需改 ScreenRender.exe。', 'files': [{'name': 'MultiClient.exe', 'loc_type': 'anchor', 'md5': 'b8bb9b809e8f45918f6759d4cb51f5b0', 'size': 1189376, 'points': [{'label': 'fullscreen 恒 0', 'anchor': bytes.fromhex("8b4520508d8d14ffffffe8"), 'anchor_off': 0, 'orig': bytes.fromhex("8b4520"), 'new': bytes.fromhex("31c090")}, {'label': '不锁键鼠', 'toggle_key': 'nokbd', 'toggle_desc': '不锁定键盘鼠标（放开 FUN_0041ae10 键鼠锁总控）', 'anchor': bytes.fromhex("558bec6aff68c6"), 'anchor_off': 0, 'orig': bytes.fromhex("558bec"), 'new': bytes.fromhex("31c0c3")}, {'label': '不切黑桌面', 'toggle_key': 'nodesk', 'toggle_desc': '不切换黑桌面（switchFlag 恒 0，跳过两处 SwitchDesktop）', 'anchor': bytes.fromhex("750a8b45d4c6801001000001"), 'anchor_off': 0, 'orig': bytes.fromhex("750a8b45d4c6801001000001"), 'new': bytes.fromhex("750a8b45d4c6801001000000")}]}]}, {'key': 'mc_broadcast_as_window', 'name': '屏幕广播统一窗口化（MultiClient 分发点改判）', 'tag': '[学生端·推荐]', 'desc': 'patch MultiClient.exe 广播命令分发函数 FUN_0042b8c0 的 pmgb 分支入口：用 JMP 覆盖 5 字节，直接跳进 qygb（区域/窗口）处理块 0x42D472。教师端无论发全屏/窗口/矩形广播，学生端整块复用区域广播逻辑 —— 不切 NetTeachingDesktop、ScreenRender 建带边框窗口(fullscreen=2)、且 qygb 块末尾 PUSH 0 会抵消加锁 → 不锁键鼠。从『命令分发点』一处根治，不残留全屏状态(+0x34/mode/锁/桌面均由 qygb 块自行收尾)。注意：cmd=0x2C 的全屏切换命令走独立分支，不受本项影响。', 'files': [{'name': 'MultiClient.exe', 'loc_type': 'anchor', 'md5': 'b8bb9b809e8f45918f6759d4cb51f5b0', 'size': 1189376, 'points': [{'label': 'pmgb 分支入口 JMP → qygb 块体', 'anchor': bytes.fromhex("83ec188bcc89a5d0f9ffff"), 'anchor_off': 0, 'orig': bytes.fromhex("83ec188bcc"), 'new': bytes.fromhex("e9e8070000")}]}]}, {'key': 'mc_fullscreen_desktop', 'name': '广播不切换桌面（switchFlag 恒 0·第6项子项等价）', 'tag': '[学生端]', 'desc': 'patch MultiClient.exe 桌面句柄初始化 FUN_0040f790：把 this+0x110（switchFlag）的赋值从 1 改为 0。StartMulticast 内两处 SwitchDesktop 均受该标志守卫（0x41A617 / 0x41A711 的 TEST+JZ），标志恒 0 即两处全部跳过 —— 全屏广播不再切换任何桌面，且不触碰 +0x108/+0x10C 的语义。相比旧方案（+0x108→+0x10C）更可靠：+0x10C 在全屏分支中仅在桌面名为 Default 时才赋值，否则为陈旧/未初始化句柄，导致时灵时不灵。可与「窗口化」「不锁键鼠」自由组合。', 'files': [{'name': 'MultiClient.exe', 'loc_type': 'anchor', 'md5': 'b8bb9b809e8f45918f6759d4cb51f5b0', 'size': 1189376, 'points': [{'label': 'switchFlag +0x110 1→0', 'anchor': bytes.fromhex("750a8b45d4c6801001000001"), 'anchor_off': 0, 'orig': bytes.fromhex("750a8b45d4c6801001000001"), 'new': bytes.fromhex("750a8b45d4c6801001000000")}]}]}, {'key': 'mc_keyblock', 'name': '不锁键鼠（MultiClient·第6项子项等价）', 'tag': '[学生端]', 'desc': 'patch MultiClient.exe 键鼠锁总控 FUN_0041ae10 入口（0x1A210），屏幕广播启动时键盘与鼠标都不再被锁。该函数是 {"lock":N} 的唯一解析点，其下游 FUN_00418c90（0x418c90）只被它调用，故一处即可覆盖键鼠两条链路。独立于「禁用/窗口化」，均可搭配。', 'files': [{'name': 'MultiClient.exe', 'loc_type': 'anchor', 'md5': 'b8bb9b809e8f45918f6759d4cb51f5b0', 'size': 1189376, 'points': [{'label': '键鼠锁指令', 'anchor': bytes.fromhex("558bec6aff68c6"), 'anchor_off': 0, 'orig': bytes.fromhex("558bec"), 'new': bytes.fromhex("31c0c3")}]}]}, {'key': 'duo_open', 'name': '双开教师端 / 学生端', 'tag': '[双端]', 'desc': 'patch Teacher.exe 0x5B9420 与 Student.exe 0x4BB0B0 的互斥检测原语（OpenEventW 恒返回 0），解除「检测到另一端已启动即退出」。', 'files': [{'name': 'Teacher.exe', 'loc_type': 'anchor', 'backup_ext': '.duo_open.bak', 'points': [{'label': 'Teacher 互斥检测', 'anchor': bytes.fromhex("558bec83ec0c894df48d"), 'anchor_off': 0, 'orig': bytes.fromhex("558bec"), 'new': bytes.fromhex("31c0c3"), 'sanity': [64, bytes.fromhex("ff15")]}]}, {'name': 'Student.exe', 'loc_type': 'anchor', 'backup_ext': '.duo_open.bak', 'points': [{'label': 'Student 互斥检测', 'anchor': bytes.fromhex("558bec83ec0c894df48d4d"), 'anchor_off': 0, 'orig': bytes.fromhex("558bec"), 'new': bytes.fromhex("31c0c3"), 'sanity': [64, bytes.fromhex("ff15")]}]}]}, {'key': 'noshutdown', 'name': '拦截远程关机 / 重启', 'tag': '[学生端]', 'desc': 'patch Student.exe 0x4A9660（ExitWindowsEx 调用函数）入口，教师端远程关机/重启指令在学生机失效。一个点封两个动作。', 'files': [{'name': 'Student.exe', 'loc_type': 'anchor', 'md5': '326a77edb4b5d03eaeeb7dafa2d9e08e', 'size': 2161152, 'backup_ext': '.noshutdown.bak', 'points': [{'label': '关机/重启', 'anchor': bytes.fromhex("558bec81ec2c010000"), 'anchor_off': 0, 'orig': bytes.fromhex("558bec"), 'new': bytes.fromhex("31c0c3")}]}]}, {'key': 'screencap_nop', 'name': '停止截屏发送（StudentLogic）', 'tag': '[学生端]', 'desc': 'patch StudentLogic.dll 截图流水线 0x1007D650，截屏发送完全停止（教师端画面定格、状态灯仍在线）。', 'files': [{'name': 'StudentLogic.dll', 'loc_type': 'anchor', 'md5': '0b79c3f65fff8c74ca74776fc730af76', 'size': 2887680, 'points': [{'label': '截图流水线', 'anchor': bytes.fromhex("558bec6aff688b92"), 'anchor_off': 0, 'orig': bytes.fromhex("558bec"), 'new': bytes.fromhex("31c0c3")}]}]}, {'key': 'screencap_fake', 'name': '假截图（本地 BMP）', 'tag': '[学生端·需 BMP]', 'desc': '把 StudentLogic.dll FUN_1008CB70 整个函数体（352B）替换为 shellcode：从本地 32bpp BMP 读像素上报，教师端看到固定假画面。', 'custom': 'fake_screen', 'files': [{'name': 'StudentLogic.dll', 'loc_type': 'anchor', 'md5': '0b79c3f65fff8c74ca74776fc730af76', 'size': 2887680, 'points': [{'label': 'BitBlt 替换', 'anchor': bytes.fromhex("558bec83ec44a104d6281033c58945fc894dd0"), 'anchor_off': 0, 'orig': bytes.fromhex("558bec"), 'new': bytes.fromhex("558bec"), 'func_size': 352}]}]}]


# ---------------------------------------------------------------------------
# 多写入点扩展（工具维护；上方原始导出数据保持不变）
#
# 逆向结论见 docs/oseasy/analysis/maxconnect.md 与 docs/oseasy/analysis/noshutdown.md：
#  - ⑦ 连接数上限是"状态型"限制：接受链 jge 与拒绝泵 jnz 必须成对修改，
#    否则运行期已进入拒绝泵的进程只改 jge 不会恢复。
#  - ⑨ 远程关机由 shutdown.exe 执行（systemoper!SYS_RunCommand），
#    ExitWindowsEx 包装只覆盖"重启/本地电源动作"，两条链都要封。
# ---------------------------------------------------------------------------
MAXCONNECT_SITES = [
    {"label": "接受链 jge → NOP(原站点)", "rva": 0x9F520,
     "anchor": bytes.fromhex("3b91b00000000f8da6000000"), "anchor_off": 6,
     "orig": bytes.fromhex("0f8da6000000"), "new": bytes.fromhex("909090909090")},
    {"label": "拒绝泵 jnz→jmp 接受块", "rva": 0x9E22B,
     "anchor": bytes.fromhex("3b82b00000007560"), "anchor_off": 6,
     "orig": bytes.fromhex("7560"), "new": bytes.fromhex("eb74")},
]

NOSHUTDOWN_SITES = [
    {"label": "ExitWindowsEx 包装入口(原站点)", "rva": 0xA9660,
     "anchor": bytes.fromhex("558bec81ec2c010000"), "anchor_off": 0,
     "orig": bytes.fromhex("558bec"), "new": bytes.fromhex("31c0c3")},
    # 第二站点用 call rel32（相对位移，不随 ASLR 变化），锚点即 call 指令本身；
    # rva 0xA9784 是 call 指令起点（原 0xA977F 是文件偏移/错位地址，运行时锚点不匹配）。
    {"label": "shutdown.exe 调用点 call→NOP", "rva": 0xA9784,
     "anchor": bytes.fromhex("e847ddffff"), "anchor_off": 0,
     "orig": bytes.fromhex("e847ddffff"), "new": bytes.fromhex("9090909090")},
]


# ---------------------------------------------------------------------------
# 加密狗（Feitian ET99）相关补丁
#
# 结论来源：docs/oseasy/analysis/dongle-teacher-flow.md、dongle-auth-state.md
#  - Teacher 读不到 AddTeacherEncryptConnect 的返回值，狗状态是"回调"进来的：
#    Teacher.exe 0x58437B 的 mov [ebp-0x81C], 0x0055A900 把 FUN_0055a900 注册为回调。
#  - FUN_0055a900(state)：state==3 → 弹 "加密狗授权无效" 后 call TerminateProcess 自杀；
#    state==0 → "未找到加密狗"；state==1 → 试用；state==2 → 静默放行。
#  - 弹窗本身还会 EnableWindow(主窗口, FALSE)，所以"跳过回调"比"杀掉进程"更可用。
# ---------------------------------------------------------------------------
DOG_CALLBACK_ANCHOR = bytes.fromhex("c785e4f7ffff00a95500")
DOG_SELFKILL_ANCHOR = bytes.fromhex("e85f8c0000c645fc008d8dec")

SOLUTIONS.append({
    "key": "dog_callback_stub",
    "name": "加密狗状态回调改指空桩（不弹窗/不禁用主窗口）",
    "tag": "[Teacher.exe·推荐]",
    "target": "Teacher.exe",
    "loc_type": "anchor",
    "anchor": DOG_CALLBACK_ANCHOR,
    "anchor_off": 6,
    "orig": bytes.fromhex("00a95500"),
    "new": bytes.fromhex("40da5c00"),
    "desc": ("把 Teacher 注册给 EncryptImpLib 的状态回调从 FUN_0055a900 改指到文件里已有的 "
             "xor eax,eax; ret 桩（VA 0x5CDA40）。效果：不再弹 '未找到加密狗/授权无效'，"
             "主窗口也不会被 EnableWindow(FALSE) 禁用；狗检测函数本身保持原样。"),
})

SOLUTIONS.append({
    "key": "dog_no_selfkill",
    "name": "去掉加密狗无效时的自我终止（兜底）",
    "tag": "[Teacher.exe·兜底]",
    "target": "Teacher.exe",
    "loc_type": "anchor",
    "anchor": DOG_SELFKILL_ANCHOR,
    "anchor_off": 0,
    "orig": bytes.fromhex("e85f8c0000"),
    "new": bytes.fromhex("9090909090"),
    "desc": ("FUN_0055a900 里 state==3 分支的 call TerminateProcess(GetCurrentProcess(),0) 改成 NOP："
             "仍会提示 '加密狗授权无效'，但进程不再自杀。适合与 dog_callback_stub 搭配排查。"),
})

MEM_PATCHES.append({
    "key": "dog_callback_stub", "num": "⑱", "group": "tch",
    "btn": "⑱ 狗状态回调(Teacher)",
    "title": "狗状态回调改指空桩",
    "proc": "Teacher.exe", "module": "Teacher.exe",
    "rva": 0x18437B,
    "anchor": DOG_CALLBACK_ANCHOR, "anchor_off": 6,
    "orig": bytes.fromhex("00a95500"), "new": bytes.fromhex("40da5c00"),
    "label": "Teacher 狗状态回调指针",
    "effect": "加密狗检测结果不再回调进 Teacher：无弹窗、主窗口不被禁用",
    "miss": "教师端未运行？",
    "note": "运行时生效；重启 Teacher 后需重新应用",
})

MEM_PATCHES.append({
    "key": "dog_no_selfkill", "num": "⑲", "group": "tch",
    "btn": "⑲ 狗无效不自杀(Teacher)",
    "title": "去掉 DogInvalid 自杀",
    "proc": "Teacher.exe", "module": "Teacher.exe",
    "rva": 0x15AB4C,
    "anchor": DOG_SELFKILL_ANCHOR, "anchor_off": 0,
    "orig": bytes.fromhex("e85f8c0000"), "new": bytes.fromhex("9090909090"),
    "label": "FUN_0055a900 state==3 自杀点",
    "effect": "狗被判授权无效时不再自我终止（弹窗可能仍出现）",
    "miss": "教师端未运行？",
    "note": "运行时生效；仅作为兜底，优先用 ⑱",
})

# ⑮ 与文件方案「消除未找到加密狗弹窗」（SOLUTIONS 里的 nodog_dialog）等价的运行时版本：
#    同一个函数头，磁盘上改成 return 0 是永久生效，内存里改是打上就生效、Teacher 重启后消失。
#    锚点只取到 push 操作码为止（558bec6aff68）——后面的 imm32 是 SEH 处理器地址，
#    加载时会被重定位改写，整段拿来比对在真机上必然「锚点不匹配」（见下方 ASLR 修正）。
MEM_PATCHES.append({
    "key": "nodog_dialog_mem", "num": "⑮", "group": "tch",
    "btn": "⑮ 狗弹窗(Teacher·内存)",
    "title": "消除「未找到加密狗」弹窗（运行时）",
    "proc": "Teacher.exe", "module": "Teacher.exe",
    "rva": 0x15A900,
    "anchor": bytes.fromhex("558bec6aff68"), "anchor_off": 0,
    "orig": bytes.fromhex("558bec"), "new": bytes.fromhex("31c0c3"),
    "label": "Teacher 狗状态弹窗分发",
    "effect": "启动时按狗状态弹窗的分发函数直接返回 0：不再弹「未找到加密狗」，"
              "主界面照常可用；不解除连接数限制（要治本用 ⑦）",
    "miss": "教师端未运行？",
    "note": ("运行时生效，Teacher 重启后需重新应用（可勾「自动 Patch」常驻）。"
             "弹窗发生在启动期：进程已在跑时打上只影响之后的判定；"
             "若弹窗已经出现，关掉即可，不会再次弹出。要彻底不弹请用文件方案（改盘上字节）。"),
})

# ---------------------------------------------------------------------------
# 修正：以下 4 条内存补丁的单点 rva 原本写错（把文件偏移当 RVA，或取成了锚点内部的
# jnz 地址），导致运行时"锚点不匹配"，这些内存补丁从未真正生效过。
# 修正依据：MultiClient.exe 的节映射 + 锚点唯一性（各锚点在文件内均只出现 1 次）。
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# ASLR 修正：锚点里不能含"绝对地址立即数"
#
# CI（Windows runner，真实进程读取）证明：
#   stupwd    : 文件 68 1c af 56 00 → 运行时 68 52 af 56 00（push 字符串地址被重定位）
#   noshutdown: 文件 68 c8 7c 58 00 → 运行时 68 c8 7c 54 00（同上，差 imagebase 偏移）
#   dog_callback_stub: 文件 00 a9 55 00 → 运行时 00 a9 df 00（mov imm32 回调地址被重定位）
# 这些站点在真机上必然"锚点不匹配"。修法：内存补丁改用**不含绝对地址**的锚点
# （函数头 / call rel32 / 寄存器寻址指令），文件补丁的锚点保持原样（磁盘字节不受重定位影响）。
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# 导入期一次性定型（R62）
#
# 旧实现用 7 轮 `for _spec in MEM_PATCHES` 就地改写（sites 注入、第二站点、
# maxconnect 文案、RVA 修正、锚点修正、relocs），正确性依赖各轮的执行顺序，
# 新增补丁极易漏改；另有一处 `[t for t in EXTRA_TARGETS ...][0]` 键改名即 IndexError。
# 现在统一成：先建 key → 条目 的索引，再按 key 一次性赋值/update，
# 不再依赖书写顺序，键写错会立刻抛出明确错误。最终数据与改造前逐字段一致。
# ---------------------------------------------------------------------------
def _index_by_key(items, table):
    """把数据表建成 key → 条目 的索引；key 缺失/重复都直接报错。"""
    out = {}
    for item in items:
        key = item.get("key")
        if not key:
            raise ValueError("%s 中存在缺少 key 的条目: %r" % (table, item))
        if key in out:
            raise ValueError("%s 中存在重复 key: %s" % (table, key))
        out[key] = item
    return out


def _need(index, key, table):
    """按键取条目；缺失时给出明确错误。"""
    item = index.get(key)
    if item is None:
        raise ValueError("%s 中不存在 key=%s（数据表被改名了？）" % (table, key))
    return item


# ⓪ 展示顺序：按编号排（⑥…⑳ 的字符码点连续），避免后追加的条目跑到列表末尾。
#    只影响界面/报告的排列，不改变任何补丁行为；非编号形式的 num 排到最后。
MEM_PATCHES.sort(key=lambda s: (len(str(s.get("num", ""))), str(s.get("num", ""))))

_MEM_BY_KEY = _index_by_key(MEM_PATCHES, "MEM_PATCHES")
_SOLUTION_BY_KEY = _index_by_key(SOLUTIONS, "SOLUTIONS")
_EXTRA_BY_KEY = _index_by_key(EXTRA_TARGETS, "EXTRA_TARGETS")

# ① 多写入点：⑦ 接受链 + 拒绝泵、⑨ ExitWindowsEx + shutdown 命令链，必须成对修改
_MEM_BY_KEY["maxconnect"]["sites"] = MAXCONNECT_SITES
_MEM_BY_KEY["noshutdown"]["sites"] = NOSHUTDOWN_SITES

# ② 多写入点的使用说明（界面/CLI 直接展示 note 字段）
_MEM_BY_KEY["maxconnect"]["effect"] = (
    "解除连接数上限：接受链不再走拒绝分支，且已陷入拒绝泵的进程改回接受泵；"
    "两个写入点必须同时生效")
_MEM_BY_KEY["maxconnect"]["note"] = "状态型限制：应用后新连接立即生效；教师端重启后需重新应用"
_MEM_BY_KEY["noshutdown"]["effect"] = (
    "拦截远程关机/重启：ExitWindowsEx 包装与 shutdown.exe 命令链同时封锁")
_MEM_BY_KEY["noshutdown"]["note"] = "学生端/系统重启后 patch 丢失；文件 patch 已同步覆盖两条链"

# ③ 文件 patch：⑨ 追加 shutdown.exe 调用点（原有 ExitWindowsEx 点保留）
_NOSHUTDOWN_FS = _need(_EXTRA_BY_KEY, "noshutdown", "EXTRA_TARGETS")["files"][0]
if not any(p.get("label", "").startswith("shutdown.exe")
           for p in _NOSHUTDOWN_FS["points"]):
    _NOSHUTDOWN_FS["points"].append({
        "label": "shutdown.exe 调用点(call→NOP)",
        "anchor": bytes.fromhex("68c87c5800e847ddffff"),
        "anchor_off": 5,
        "orig": bytes.fromhex("e847ddffff"),
        "new": bytes.fromhex("9090909090"),
    })

# ④ RVA 修正：以下 4 条内存补丁的单点 rva 原本写错（把文件偏移当 RVA，或取成了锚点
#    内部的 jnz 地址），导致运行时「锚点不匹配」，从未真正生效过。
#    修正依据：MultiClient.exe 的节映射 + 锚点唯一性（各锚点在文件内均只出现 1 次）。
_MEM_BY_KEY["mc_screen"]["rva"] = 0x2C87F             # 原 0x2C886 —— 锚点内 jnz 位置
_MEM_BY_KEY["mouse_lock"]["rva"] = 0x1AE10            # 原 0x1A210 —— 文件偏移，非 RVA
_MEM_BY_KEY["broadcast_as_window"]["rva"] = 0x19FD7   # 原 0x193D7 —— 文件偏移，非 RVA
_MEM_BY_KEY["fullscreen_desktop"]["rva"] = 0xFB5A     # 原 0xEF5A  —— 文件偏移，非 RVA

# ⑤ ASLR 修正：内存补丁的锚点里不能含「绝对地址立即数」
#
# CI（Windows runner，真实进程读取）证明：
#   stupwd    : 文件 68 1c af 56 00 → 运行时 68 52 af 56 00（push 字符串地址被重定位）
#   noshutdown: 文件 68 c8 7c 58 00 → 运行时 68 c8 7c 54 00（同上，差 imagebase 偏移）
#   dog_callback_stub: 文件 00 a9 55 00 → 运行时 00 a9 df 00（mov imm32 回调地址被重定位）
# 这些站点在真机上必然「锚点不匹配」。修法：内存补丁改用**不含绝对地址**的锚点
# （函数头 / call rel32 / 寄存器寻址指令），文件补丁的锚点保持原样（磁盘字节不受重定位影响）。
_MEM_BY_KEY["stupwd"].update({
    "rva": 0xB5460,
    "anchor": bytes.fromhex("558bec6aff68"),      # 函数头，不含绝对地址
    "anchor_off": 0,
    "orig": bytes.fromhex("558bec6aff68"),
    "new": bytes.fromhex("b801000000c3"),         # mov eax,1; ret（恒返回「密码正确」）
})

# ⑥ 加密狗回调：立即数是绝对地址（回调指针），必须重定位感知 —— 运行时按
#    base - preferred_imagebase 调整 anchor/orig/new，否则写入的指针是错的。
#    anchor_off=6 处的 imm32 就是回调地址；锚点保持完整 10 字节
#    （c785e4f7ffff00a95500），这样「启用」比对的 anchor 与「还原」比对的
#    patched 长度一致（R41：旧表把锚点截成 6 字节，anchor_off=6 + orig 4 字节
#    已越界，真正要写的 4 字节从未与原文比对）。
_MEM_BY_KEY["dog_callback_stub"]["relocs"] = [[0, 4]]
