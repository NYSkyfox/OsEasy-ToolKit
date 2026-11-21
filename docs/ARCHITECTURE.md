# 架构说明

## 分层

    gui  ──► services ──► core (protocol/net)
     │           │
     │           └──► catalog (纯数据)
     └──► patch / capture / analysis

- core：对字节的纯函数。9003 帧、payload、7777、8555/9100 TLV、主机信息。
- catalog：命令元数据。GUI 表单与 CLI 校验都从同一份数据生成，避免两处漂移。
- services：有状态、可启停的会话对象。构造函数接收 Options，运行期通过
  on_log/on_frame/on_session/on_state 回调外部；不 import tkinter。
- services/agent.py：Agent 通道本身——PowerShell 与 Python 两份目标端脚本模板、脚本 HTTP
  分发、反连监听、行协议客户端（含 STAT/PING）、端口挑选与 AgentSession 生命周期。9030 的 UDP
  投放仍在 mmpc9030.py，二者通过 deploy_agent_cmd3 衔接，GUI 与 CLI 共用同一份实现。
  Agent 侧的 HTTP「回传」端口已删除：两份模板都不会往它投递数据，保留只会让界面显示一个假端口。
- services/udp_bus.py：9030/8045 共用的 UDP 收发（单发/并发、回包早退、广播 socket），
  两个协议只在端口、包长上限与判定逻辑上有差异，收发实现不再各写一套。
- patch：数据（tables）+ 算法（engine/crypto/pe/memory/shellcode）。GUI 的补丁表
  与 CLI 的 --apply 调用同一 engine，因此状态文本与字节校验完全一致。
- patch/verify.py：体检报告的唯一来源。以每个目标文件的 (mtime, size) 为签名做进程内缓存，
  GUI 勾选/筛选不再重复读盘；文件变化或调用 invalidate() 即重算。报告中同时带出说明文案、
  备份状态与文件清单，界面不再自己拼字段。
- patch/pe.py：RVA 换算必须用 rva2off()（数据表存 RVA）。只保留实际用到的换算函数，
  历史上的 sec2off() 已随代码审查删除。
- gui：仅编排。所有耗时操作走 Background.submit，回调经队列回主线程。

## 线程模型

- 每个服务（教师/学生/Agent/HTTP）各自持有 daemon 线程与 Event 停止信号。
- AgentSession 统一持有脚本/回传/反连三个服务与心跳线程；start() 前先 stop() 回收旧端口，
  stop() 幂等，因此重复投放不会泄漏监听。
- TeacherServer.start() 在调用线程内完成 bind（端口占用立即报错），accept 在后台。
- GUI 的 Background 每 120 ms 泵一次队列；回调里只做 Tk 操作。

## 补丁执行链

1. verify.report(dir) 读取文件，对每个方案/目标计算状态。
2. 用户选中后调用 engine.apply_solution / apply_target / mmpc_file_patch。
3. 逐点：定位 → 原字节比对 → 备份 → 写入 → 回读 → 更新状态。
4. restore_* 从 .bak 恢复。

## 兼容 Python 3.8

- 不使用 match、X | Y 类型联合、list[str]、removeprefix/removesuffix。
- from __future__ import annotations 仅用于注解，运行期不依赖新语法。
- tests/smoke.py 用 ast.parse(feature_version=(3, 8)) 对全部源文件做硬校验。
