# -*- coding: utf-8 -*-
"""端到端自检：语法(3.8)、导入、协议字节、目录数据、补丁校验、9003/9030/8045 回环。

运行: python3 tests/smoke.py [--fast]

1.28.2 起本文件只负责「调度与报告」：常量、check()、注册表（main）留在这里，
109 个用例按主题搬进了 tests/cases/。加新用例时优先写进对应主题模块，再在
main() 的注册表里挂一行。
"""
from __future__ import annotations

from __future__ import annotations
import ast
import os
import socket
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # 仓库根：任何目录 clone 都能跑
SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")

#: 失败清单：check() 往里追加，main() 最后统一打印
failures = []


def check(name, fn):
    try:
        fn()
        print("[PASS] %s" % name)
    except Exception as exc:
        failures.append((name, exc))
        print("[FAIL] %s: %s" % (name, exc))


import os as _os
import sys as _sys

for _path in (_os.path.join(ROOT, "tests"), ROOT):
    if _path not in _sys.path:
        _sys.path.insert(0, _path)

from cases import *  # noqa: E402,F401,F403
from cases._shared import (_mount_domain, _mount_probe,  # noqa: E402
                           _mount_service_webdav, _mount_webclient_policy,
                           _mount_webdav, _mount_webdav_prefix)



def main():
    check("Python 3.8 语法", test_py38_syntax)
    check("包导入", test_imports)
    check("9003 协议字节", test_protocol)
    check("9030/8045 命令目录", test_catalogs)
    check("补丁数据表 + 样本校验", test_patch_tables)
    check("DES/密码算法", test_crypto)
    check("广播补丁方案", test_broadcast_table)
    check("ffmpeg 整窗刷补丁", test_ffmpeg_sdl_patch)
    check("其他-全局广播探测器", test_broadcast_watchdog)
    check("9003 教师/学生回环", test_9003_loopback)
    check("9003 伪教师端多学生连接", test_9003_multi_student)
    check("9003 教师业务映射(策略/命令)", test_teacher_policy_and_commands)
    check("9003 教师缩略图心跳(首拍3秒/周期5秒)", test_teacher_heartbeat_cadence)
    check("9003 收发消息(0x10 文本/定向)", test_9003_chat_messages)
    check("伪教师端简化(固定监听/无收起/无手动缩略图)", test_teacher_ui_simplified)
    check("9003 伪学生端(登录/缩略图/目录/重连)", test_student_9003_client)
    check("9003 伪学生端·断线自动重连", test_student_9003_reconnect)
    check("9003 伪学生端·抓屏优先级", test_student_9003_capture_priority)
    check("9030 UDP 回环", test_9030_loopback)
    check("批量目标解析/发送/CLI", test_batch_targets)
    check("局域网发现与勾选数据", test_discovery)
    check("扫描结果缓存", test_scan_cache)
    check("扫描模式(9030/8045 单探测)", test_scan_modes)
    check("批量并发发送保序", test_batch_concurrency)
    check("回包早退（不再空等超时）", test_reply_early_break)
    check("预设并发执行", test_preset_concurrency)
    check("9030 预设组合", test_presets)
    check("8045 UDP 回环", test_8045_loopback)
    check("GUI/CLI 接口完整性", test_gui_cli_api_surface)
    check("Agent 协议与传输", test_agent_channel)
    check("Agent 会话生命周期", test_agent_session)
    check("Agent Python 模式", test_agent_python_mode)
    check("投放判定·错误分类", test_error_kind)
    check("投放判定·失败即报错", test_deploy_blocker)
    check("投放判定·接收窗口", test_deploy_watch_window)
    check("投放判定·发送不阻塞", test_deploy_send_is_fast)
    check("投放判定·有监听不误判", test_deploy_listening_not_blocked)
    check("Agent 脚本·保活/清理/握手", test_agent_scripts_keepalive)
    check("Agent 握手·三形态解析", test_greeting_three_shapes)
    check("Agent 共享通道·单端口多目标", test_hub_shares_one_port)
    check("Agent 主动断开·BYEOK 回执", test_bye_handshake_and_cleanup)
    check("Agent 协议契约(两份模板+客户端对账)", test_agent_protocol_contract)
    check("共享通道·并发启动幂等", test_hub_start_is_idempotent)
    check("远端任务·执行与结果", test_remote_task_roundtrip)
    check("远端部署·精简包内容", test_remote_bundle_contents)
    check("执行方·本机模式", test_remote_executor_local)
    check("执行方·远端全链路", test_remote_executor_over_agent)
    check("补丁报告缓存", test_patch_report_cache)
    check("补丁备份与还原", test_patch_backup_and_restore)
    check("补丁 CLI 预设", test_patch_cli_presets)
    check("多写入点补丁", test_patch_multi_site)
    check("加密狗补丁站点", test_dongle_patch_sites)
    check("内存站点 rva/锚点一致", test_mem_site_rva_matches_anchor)
    check("ASLR 重定位感知", test_relocation_aware_patch)
    check("分层结构/循环依赖(tools/arch_check.py)", test_architecture)
    check("协议库字节快照", test_protocol_library)
    check("帧解析重同步/缓冲上限", test_frame_resync)
    check("假截图 payload 字节与门禁", test_shellcode_payload)
    check("扫描缓存清除语义", test_scan_cache_clear_semantics)
    check("8045 无回包即时返回", test_8045_no_wait_when_no_reply)
    check("报文上限单一来源", test_payload_limits_single_source)
    check("8045 构造器与旧实现等价", test_liss_build_payload_matches_legacy)
    check("扫描证据跟随教师端端口", test_scan_custom_teacher_port)
    check("进程枚举单一来源", test_platform_primitives_single_source)
    check("Win32 兼容层委托平台层", test_winapi_shim_delegates)
    check("CLI 互斥与退出码", test_cli_guards_and_exit_codes)
    check("Os-Easy 端口表", test_port_table)
    check("VOI 结构偏移", test_voi_layout_offsets)
    check("VOI 解析/改写/枚举", test_voi_parse_and_apply)
    check("VOI 还原方式文案", test_voi_mode_texts)
    check("VOI 补丁站点表", test_voi_patch_sites)
    check("VOI 补丁应用/还原", test_voi_patch_apply_revert)
    check("VOI 读写回滚链路", test_voi_restore_roundtrip)
    check("VOI 首页一行摘要", test_voi_home_row)
    check("VOI 页面登记一致", test_voi_page_registered)
    check("VOI 日志筛选键", test_voi_logs_keys)
    check("VOI 服务启动类型(1058 根因)", test_voi_service_config)
    check("VOI 进程与失败码翻译", test_voi_process_helpers)
    check("VOI 重启客户端", test_voi_restart_client)
    check("抓包载荷识别", test_capture_decoders)
    check("IP 解析与 pcap 写盘", test_capture_ip_parse_and_pcap)
    check("抓包引擎 listen 模式", test_capture_engine_listen)
    check("抓包模式门禁", test_capture_mode_guards)
    check("抓包批量上传", test_capture_uploader)
    check("上传不内置接收端地址", test_capture_no_default_endpoint)
    check("抓包 IP 过滤", test_ip_filter)
    check("抓包组播加入", test_capture_multicast_join)
    check("本机 IP 配置(netplan/netcfg)", test_netplan_and_netcfg)
    check("高级-崩溃载荷构造", test_crash_payload)
    check("高级-崩溃引擎(双包+探测)", test_crash_engine)
    check("高级-临时源地址(命令拼接/校验)", test_crash_source_address)
    check("高级-临时源地址(挑空闲/加/删)", test_crash_source_lifecycle)
    check("高级-临时源地址(DHCP共存/恢复)", test_crash_source_dhcp_coexistence)
    check("高级-崩溃源 IP 参数", test_crash_src_ip_option)
    check("教师机 IP 发现(7777)", test_teacher_finder)
    check("教师机多频道广播(掩码交集)", test_teacher_channel_intersection)
    check("解锁-键盘驱动与循环", test_unlock_driver_and_engine)
    check("其他-广播画面直连(收流/重组/TS)", test_livecast_protocol)
    check("其他-播放器命令与起停", test_player_module)
    check("其他-自带窗口(等比/贴图/解码管道)", test_cast_view_pipeline)
    check("中文 ping 延迟解析", test_ping_rtt_parsing)
    check("脚本分发双路径(py/ps1)", test_agent_script_routes)
    check("界面偏好与 python 绝对路径", test_prefs_and_pysession)
    check("cmd3 全 ASCII(bat 不能有中文)", test_all_cmd3_are_ascii)
    check("诊断报告自动回传", test_py_probe_roundtrip)
    check("诊断判读表(七种情形)", test_probe_interpret)
    check("打包脚本收录范围(latest 只含运行代码)", test_package_scope)
    check("文档结构(章节连续/截图存在/版本有记录)", test_doc_structure)
    check("内置 psutil(文件齐全/非Windows回落)", test_vendor_psutil)
    check("内置 psutil 优先(进程/服务/内存)", test_psutil_preferred)
    check("Agent 心跳只探空闲会话(忙/刚收发不打扰)", test_agent_heartbeat_idle_gate)
    check("Agent 脚本单实例+PowerShell 投放下发加固", test_agent_template_guard)
    check("Agent 在线去重(先探活再换人)", test_agent_route_dedupe)
    check("Agent 防重复投放(同地址复用/在线拒绝)", test_agent_duplicate_deploy_guard)
    check("Agent 首连状态竞态(倒计时/超时/部署回调)", test_agent_first_contact_state_race)
    check("Agent 会话0截图(用户会话 worker)", test_agent_user_session_shot)
    check("默认安装目录(Program Files x86 优先)", test_default_install_dir)
    check("core.conf 定位(skin/ 优先)", test_core_conf_path)
    check("PE32 ImageBase 偏移(VA 映射)", test_pe_image_base)
    check("core.conf 键值模型(往返/最小改动/重签)", test_core_conf_model)
    check("9030 命令目录带发送方/触发条件", test_mmpc_command_senders)
    check("OsEasy 配置键表(11 键/校验/门控/排序)", test_osconfig_schema)
    check("OsEasy 配置写盘(只改目标键/重签/不丢键)", test_osconfig_apply)
    check("TeaSide.ini 学生端标记(幂等/保留其它节)", test_osconfig_teaside)
    check("TeaSide.ini 角色读取(1=教师/其余=学生)", test_osconfig_teaside_read)
    check("MMPC 服务状态解析(sc query 多语言)", test_mmpc_service_parse)
    check("内存 patch 自动状态机(进程启停)", test_procwatch_plan)
    check("可调间隔(登记/校验/消费方生效)", test_timing_settings)
    check("勾选符号统一(不用[x])", test_no_cross_mark_checkboxes)
    check("README 截图与界面对应(改了要重拍)", test_screenshots_fresh)
    check("CLI 端到端(patch --list / mmpc 发包 / 密码读写)", test_cli_end_to_end)
    check("ARP 前置探测与邻居表解析", test_arp_helpers)
    check("Windows ARP 后端(wpcap 候选/位数)", test_arp_win_backend)
    check("Npcap 安装器定位(x64 优先)", test_npcap_installer_probe)
    check("Npcap 解包出 x64 三件套(wpcap/Packet/NPCAP.sys)", test_npcap_extract_payloads)
    check("Npcap 装驱动命令(start=demand 免重启/可逆)", test_npcap_driver_commands)
    check("ARP 场景计划(五场景/双向/缺信息报明确)", test_arp_plan_scenarios)
    check("ARP 本机地址不被当成受害机(自断网)", test_arp_self_poison_guard)
    check("解锁动作表(四组/顺序/未知键/默认勾选)", test_unlock_plan_registry)
    check("网络策略块(布局/整块清零判定)", test_unlock_netlimit_block)
    check("解锁执行器(假后端/单步失败不拖垮)", test_unlock_actions_with_fake_backend)
    check("unlock 子命令接口(list/status/run 分组)", test_unlock_cli_surface)
    check("解锁循环(周期校验/按轮执行/失败放弃)", test_unlock_loop_runner)
    check("菜单/快捷键表/诊断报告", test_gui_menu_and_diagnose)
    check("DPI 感知(非 Windows 不宣称/缩放换算/开关)", test_dpi_awareness)
    check("ARP 二层帧与网段解析", test_arp_frames_and_parsers)
    check("Windows 网卡/邻居/ipconfig 解析", test_arp_win_netinfo)
    check("arp 子命令接口(五动作/无示例默认值)", test_arp_cli_surface)
    check("CI 资产(工作流/脚本/推送)", test_ci_assets)
    check("反连后 agent 立即可用(时序)", test_agent_ready_after_wait)
    check("配置集中化(config 包/单一来源)", test_config_package)
    check("悬停说明表(页签/分组/兜底)", test_tooltips_tables)
    check("Agent 文件操作(失败报错/目录递归下载)", test_agent_file_ops)
    check("悬停说明表无歧义(重复键/按页覆盖)", test_tooltips_no_ambiguity)
    check("Python 版 Agent 文件操作(端到端/回环)", test_agent_python_script_ops)
    check("Agent 下载护栏(大小复核/跳过无权限目录)", test_agent_download_guards)
    check("屏幕广播·低延迟(解码参数/播放器缓存/队列丢旧)", test_cast_latency_tuning)
    check("广播·直连方案(裸H.264走stdin/不封TS不起HTTP)", test_cast_direct_pipeline)
    check("广播·取消监听不卡界面(stop只置位/probe可中断)", test_broadcast_watchdog_stop_is_fast)
    check("多目标·自动端口不撞(先绑定后生成/占用自动让开)", test_agent_multi_session_ports)
    check("拖放·路径只入队(窗口过程不碰 Tcl/非Windows明确不可用)", test_dropfiles_queue_behaviour)
    check("文件图标(PNG 编码/类型键/平台退化)", test_icon_pipeline)
    check("挂载三方案(命令构造/错误翻译/盘符)", _mount_domain)
    check("WebDAV 代理端点(PROPFIND/Range/PUT/LOCK/只读)", _mount_webdav)
    check("挂载前置体检(Agent/WebClient/目标校验)", _mount_probe)
    check("挂载·WebDAV 端点自检+诊断(根目录404/401分开)", _mount_service_webdav)
    check("挂载·BasicAuthLevel解析/ready三元组/1327策略", _mount_webclient_policy)
    check("挂载·WebDAV 子目录/dav + 67 回退根 + 代理探测", _mount_webdav_prefix)
    check("目录图标取法(不给目录传空路径)", test_folder_icon_strategy)
    check("上一层边界(盘根/UNC 共享幂等)", test_remote_parent_boundary)
    check("路径逻辑只有一份(两种模式共用)", test_path_logic_is_shared)
    check("多目标并存(独立服务/独立连接/停一个不影响另一个)", test_agent_multi_target)
    check("Agent 页拆分(外壳只装配/转发不缺/不反弹)", test_agent_panel_split)
    check("工作区页签(自绘 ✕/＋, 概览页固定不可关)", test_agent_tabbar_ui)
    check("预览图渲染(ffmpeg优先/Pillow-free)", test_preview_ffmpeg_render)
    check("ffmpeg 模块统一查找/安装目录缓存", test_ffmpeg_shared_lookup)
    check("自绘控件主题目录/页面复用", test_theme_widgets_shared)
    check("抓屏三处失败的提示(会话0/缺依赖/多屏)", test_agent_shot_hardening)
    check("CVE-2026-69451 构建号判定(受影响/已修复/缺UBR)", test_cve_2026_69451_gate)
    check("CVE-2026-69451 PoC 编排(命令拼接/输出判定/找不到提示)", test_fastprox_poc_pipeline)
    check("本工具提权到 SYSTEM(两阶段/命令拼接/dry-run)", test_local_system_elevation)
    check("本工具提权到 TrustedInstaller(令牌复制/会话/probe)", test_local_trusted_elevation)
    check("本工具提权到管理员(FodHelper/注册表清理)", test_fodhelper_admin_elevation)
    check("全部日志打包(一页一文件/索引/空页)", test_log_bundle_zip)
    check("日志面板探测(四种挂法/异常兜底)", test_log_panel_probe)
    check("README 截图按页分组(只重拍改动页/版本号不算)", test_shots_grouping)
    check("首页·版本/角色/频道(JSON三态/Flag/掩码)", test_home_version_and_mode)
    check("首页·频道与安装目录(skin下core.conf/缺失项)", test_home_channel_and_install)
    check("首页·进程与教师机(tasklist/收满窗口计数)", test_home_processes_and_teachers)
    check("首页·汇总与缓存(逐项回调/不扫网络/TTL)", test_home_collect_and_cache)
    check("首页·教师机缓存复用(全局读取/主动扫描真扫)", test_teacher_cache_shared)
    check("首页·安装目录定位/权限标签/屏幕广播", test_install_locate_and_broadcast)
    check("启动日志(阶段/耗时/显示宽度/开关/导入账本)", test_startup_log)
    check("启动只导入当前页(窗口模块不拉页面/包惰性)", test_startup_lazy_imports)
    check("无未定义全局名(漏 import)", test_no_undefined_globals)
    check("测试代码结构(调度文件短/用例分模块/单文件上限)", test_test_suite_layout)
    print()
    if failures:
        print("FAILED %d:" % len(failures))
        for name, exc in failures:
            print("  - %s: %r" % (name, exc))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
