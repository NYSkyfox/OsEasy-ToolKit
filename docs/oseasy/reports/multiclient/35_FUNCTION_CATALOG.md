# MultiClient 函数目录

## 35. 全部 9710 个函数的逐函数目录

前几章按"重要性"筛选，只覆盖了 54 个业务函数。**本章不筛选**，
把 9710 个函数全部列出并给出定性结论。

机器可读版本：`outputs/multiclient/FUNCTION_CATALOG.jsonl`（9710 行，字段：
`address / name / category / duty / evidence / key_facts / body_len`）

### 35.1 证据等级的定义

| 等级 | 含义 | 数量 | 占比 |
|---|---|---|---|
| **[观察]** | 函数体内直接可见的证据（类型名、字符串、调用结构） | 7810 | 80.4% |
| **[推断]** | 由地址邻近性推得，附最近已分类邻居作依据 | 1561 | 16.1% |
| **[未知]** | 无任何可辨识线索 | 339 | 3.5% |

**读者必须注意**：`inferred.locality` 是推断，不是观察。
同一源文件的函数通常连续排布，故用地址邻域归因；但链接器重排或内联会破坏这个假设。
每条 `inferred.locality` 记录都写明了最近邻居的地址与类别，可逐条复核。

### 35.2 完整分类分布

| 类别 | 数量 | 占比 | 说明 |
|---|---|---|---|
| `boilerplate.seh_unwind` | 1850 | 19.1% | MSVC 编译器生成的 SEH 异常清理桩（`Unwind@...`），非手写代码 |
| `inferred.locality` | 1561 | 16.1% | 地址邻域推断，见 35.1 警告 |
| `accessor` | 1192 | 12.3% | 单表达式 getter/转发（体 < 400B 且单 return） |
| `std.string` | 924 | 9.5% | MSVC STL 字符串实现（`basic_string`/`_Unfancy`/`_String_alloc`） |
| `boost.thread` | 863 | 8.9% | Boost.Thread / std::mutex 同步原语（`_Mutex`/`_Mtx_internal`） |
| `std.exception` | 435 | 4.5% | STL 异常机制（`_CxxThrowException`/`__ExceptionPtr`） |
| `boilerplate.scalar_dtor` | 403 | 4.2% | 标量删除析构器（`scalar_deleting_destructor`） |
| `unresolved` | 339 | 3.5% | 无任何可辨识特征（见 35.4） |
| `std.container` | 320 | 3.3% | STL 容器实现（vector/list/map/hash） |
| `stub.forward` | 280 | 2.9% | 单跳参数转发桩 |
| `boost.exception` | 215 | 2.2% | Boost.Exception（`error_info_*`/`clone_impl`） |
| `named.other` | 202 | 2.1% | Ghidra 恢复出符号名但未匹配已知库 |
| `std.allocator` | 176 | 1.8% | STL 分配器 |
| `msvc.crt` | 171 | 1.8% | MSVC C 运行库 |
| `boilerplate.deleting_dtor` | 92 | 0.9% | 删除析构器（`(param & 1)` 模式） |
| `std.ios` | 81 | 0.8% | STL 流缓冲（`basic_streambuf`/`fpos`/`char_traits`） |
| `business` | 71 | 0.7% | **项目业务逻辑**（引用项目自有字符串） |
| `std.concurrency` | 60 | 0.6% | MSVC PPL 并发库（`Concurrency::`） |
| `boost.asio` | 58 | 0.6% | Boost.Asio 异步 I/O |
| `boost.beast.websocket` | 54 | 0.6% | Boost.Beast WebSocket |
| `boilerplate.crt_init` | 53 | 0.5% | 全局对象静态构造（`_atexit` 注册） |
| `std.locale` | 51 | 0.5% | STL locale/facet |
| `std.container.proxy` | 45 | 0.5% | STL 容器内部辅助（`_Container_proxy` 等） |
| `boost.math` | 41 | 0.4% | Boost.Math 错误类型 |
| `std.atomic` | 33 | 0.3% | STL 原子操作 |
| `boost.locale` | 26 | 0.3% | Boost.Locale |
| `std.function` | 26 | 0.3% | `std::function` 实现 |
| `std.length_error` | 15 | 0.2% | STL 长度/越界异常 |
| `boost.system` | 15 | 0.2% | Boost.System 错误码 |
| `boost.filesystem` | 11 | 0.1% | Boost.Filesystem |
| `boost.beast.http` | 9 | 0.1% | Boost.Beast HTTP 消息 |
| `std.iterator` | 9 | 0.1% | STL 迭代器适配器（`move_iterator` 等） |
| `boost.beast.zlib` | 8 | 0.1% | Boost.Beast zlib 压缩 |
| `boost.xpressive` | 8 | 0.1% | Boost.Xpressive 正则 |
| `boost.beast.core` | 7 | 0.1% | Boost.Beast 核心（`static_string`/`string_view`） |
| `boost.coroutine` | 6 | 0.1% | Boost.Coroutine |
| **合计** | **9710** | 100% | |

### 35.3 逐函数清单（按地址分段，完整展开）

**全部 9710 个函数都在下表**，无省略。`boilerplate.seh_unwind` 因归属由
`Unwind@` 名字唯一确定，折叠为该段一行汇总；其余逐条列出。

#### 段 `0x00400000`–`0x0040ffff` — 610 个函数

| 地址 | 名称 | 类别 | 职责 | 证据 |
|---|---|---|---|---|
| `0x00401000` | `FUN_00401000` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401020` | `FUN_00401020` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401040` | `FUN_00401040` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401060` | `dynamic_initializer_for_'STATIC_CREAT` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401080` | `dynamic_initializer_for_'STATIC_CREAT` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004010a0` | `dynamic_initializer_for_'STATIC_CREAT` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004010c0` | `dynamic_initializer_for_'STATIC_CREAT` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004010e0` | `dynamic_initializer_for_'STATIC_CREAT` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401100` | `dynamic_initializer_for_'STATIC_CREAT` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401120` | `FUN_00401120` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401150` | `FUN_00401150` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401180` | `FUN_00401180` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004011b0` | `FUN_004011b0` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004011d0` | `dynamic_initializer_for_'STATIC_CREAT` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004011f0` | `dynamic_initializer_for_'STATIC_CREAT` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401210` | `dynamic_initializer_for_'STATIC_CREAT` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401230` | `dynamic_initializer_for_'STATIC_CREAT` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401250` | `FUN_00401250` | inferred.locality | 地址相邻于 `dynamic_initializer_for_'STATIC_CREATOR''（类别 boilerplate. | [推断] 最近已分类邻居 = `dynamic_initializer_for_'STATIC_CREATOR'' @0x00401230 |
| `0x00401260` | `FUN_00401260` | inferred.locality | 地址相邻于 `dynamic_initializer_for_'STATIC_CREATOR''（类别 boilerplate. | [推断] 最近已分类邻居 = `dynamic_initializer_for_'STATIC_CREATOR'' @0x00401230 |
| `0x00401270` | `FUN_00401270` | inferred.locality | 地址相邻于 `dynamic_initializer_for_'STATIC_CREATOR''（类别 boilerplate. | [推断] 最近已分类邻居 = `dynamic_initializer_for_'STATIC_CREATOR'' @0x00401230 |
| `0x00401280` | `FUN_00401280` | inferred.locality | 地址相邻于 FUN_004012a0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004012a0 @0x004012a0 |
| `0x00401290` | `FUN_00401290` | inferred.locality | 地址相邻于 FUN_004012a0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004012a0 @0x004012a0 |
| `0x004012a0` | `FUN_004012a0` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004012c0` | `FUN_004012c0` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004012f0` | `FUN_004012f0` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401310` | `FUN_00401310` | inferred.locality | 地址相邻于 FUN_004012f0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004012f0 @0x004012f0 |
| `0x00401320` | `FUN_00401320` | inferred.locality | 地址相邻于 FUN_004012f0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004012f0 @0x004012f0 |
| `0x00401330` | `FUN_00401330` | inferred.locality | 地址相邻于 FUN_004012f0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004012f0 @0x004012f0 |
| `0x00401350` | `FUN_00401350` | inferred.locality | 地址相邻于 FUN_00401380（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401380 @0x00401380 |
| `0x00401360` | `FUN_00401360` | inferred.locality | 地址相邻于 FUN_00401380（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401380 @0x00401380 |
| `0x00401370` | `FUN_00401370` | inferred.locality | 地址相邻于 FUN_00401380（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401380 @0x00401380 |
| `0x00401380` | `FUN_00401380` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004013b0` | `FUN_004013b0` | inferred.locality | 地址相邻于 FUN_00401380（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401380 @0x00401380 |
| `0x004013c0` | `FUN_004013c0` | inferred.locality | 地址相邻于 FUN_00401380（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401380 @0x00401380 |
| `0x004013d0` | `FUN_004013d0` | inferred.locality | 地址相邻于 FUN_00401380（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401380 @0x00401380 |
| `0x004013e0` | `FUN_004013e0` | inferred.locality | 地址相邻于 FUN_00401400（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401400 @0x00401400 |
| `0x004013f0` | `FUN_004013f0` | inferred.locality | 地址相邻于 FUN_00401400（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401400 @0x00401400 |
| `0x00401400` | `FUN_00401400` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401420` | `FUN_00401420` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401440` | `FUN_00401440` | inferred.locality | 地址相邻于 FUN_00401420（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401420 @0x00401420 |
| `0x00401450` | `FUN_00401450` | inferred.locality | 地址相邻于 FUN_00401420（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401420 @0x00401420 |
| `0x00401460` | `FUN_00401460` | inferred.locality | 地址相邻于 FUN_00401420（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401420 @0x00401420 |
| `0x00401480` | `FUN_00401480` | inferred.locality | 地址相邻于 FUN_004014b0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004014b0 @0x004014b0 |
| `0x00401490` | `FUN_00401490` | inferred.locality | 地址相邻于 FUN_004014b0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004014b0 @0x004014b0 |
| `0x004014a0` | `FUN_004014a0` | inferred.locality | 地址相邻于 FUN_004014b0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004014b0 @0x004014b0 |
| `0x004014b0` | `FUN_004014b0` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004014e0` | `FUN_004014e0` | inferred.locality | 地址相邻于 FUN_004014b0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004014b0 @0x004014b0 |
| `0x004014f0` | `FUN_004014f0` | inferred.locality | 地址相邻于 FUN_004014b0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004014b0 @0x004014b0 |
| `0x00401500` | `FUN_00401500` | inferred.locality | 地址相邻于 FUN_004014b0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004014b0 @0x004014b0 |
| `0x00401510` | `FUN_00401510` | inferred.locality | 地址相邻于 FUN_00401530（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401530 @0x00401530 |
| `0x00401520` | `FUN_00401520` | inferred.locality | 地址相邻于 FUN_00401530（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401530 @0x00401530 |
| `0x00401530` | `FUN_00401530` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401550` | `FUN_00401550` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401570` | `FUN_00401570` | inferred.locality | 地址相邻于 FUN_00401550（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401550 @0x00401550 |
| `0x00401580` | `FUN_00401580` | inferred.locality | 地址相邻于 FUN_00401550（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401550 @0x00401550 |
| `0x00401590` | `FUN_00401590` | inferred.locality | 地址相邻于 FUN_00401550（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401550 @0x00401550 |
| `0x004015b0` | `FUN_004015b0` | inferred.locality | 地址相邻于 FUN_004015e0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004015e0 @0x004015e0 |
| `0x004015c0` | `FUN_004015c0` | inferred.locality | 地址相邻于 FUN_004015e0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004015e0 @0x004015e0 |
| `0x004015d0` | `FUN_004015d0` | inferred.locality | 地址相邻于 FUN_004015e0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004015e0 @0x004015e0 |
| `0x004015e0` | `FUN_004015e0` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401610` | `FUN_00401610` | inferred.locality | 地址相邻于 FUN_004015e0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004015e0 @0x004015e0 |
| `0x00401620` | `FUN_00401620` | inferred.locality | 地址相邻于 FUN_00401630（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401630 @0x00401630 |
| `0x00401630` | `FUN_00401630` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401650` | `FUN_00401650` | inferred.locality | 地址相邻于 FUN_00401630（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401630 @0x00401630 |
| `0x00401660` | `FUN_00401660` | inferred.locality | 地址相邻于 FUN_00401670（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401670 @0x00401670 |
| `0x00401670` | `FUN_00401670` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401690` | `FUN_00401690` | inferred.locality | 地址相邻于 FUN_00401670（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401670 @0x00401670 |
| `0x004016a0` | `FUN_004016a0` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004016c0` | `FUN_004016c0` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004016e0` | `FUN_004016e0` | inferred.locality | 地址相邻于 FUN_004016c0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004016c0 @0x004016c0 |
| `0x004016f0` | `FUN_004016f0` | inferred.locality | 地址相邻于 FUN_004016c0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004016c0 @0x004016c0 |
| `0x00401700` | `FUN_00401700` | inferred.locality | 地址相邻于 FUN_004016c0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004016c0 @0x004016c0 |
| `0x00401720` | `FUN_00401720` | inferred.locality | 地址相邻于 FUN_00401750（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401750 @0x00401750 |
| `0x00401730` | `FUN_00401730` | inferred.locality | 地址相邻于 FUN_00401750（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401750 @0x00401750 |
| `0x00401740` | `FUN_00401740` | inferred.locality | 地址相邻于 FUN_00401750（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401750 @0x00401750 |
| `0x00401750` | `FUN_00401750` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401780` | `FUN_00401780` | stub.forward | 单跳转发到 FUN_00401780 | [观察] 唯一调用，0 个实参 |
| `0x00401790` | `FUN_00401790` | inferred.locality | 地址相邻于 FUN_00401750（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401750 @0x00401750 |
| `0x004017b0` | `FUN_004017b0` | inferred.locality | 地址相邻于 FUN_00401750（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401750 @0x00401750 |
| `0x004017d0` | `FUN_004017d0` | inferred.locality | 地址相邻于 FUN_00401750（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401750 @0x00401750 |
| `0x004017f0` | `FUN_004017f0` | stub.forward | 单跳转发到 FUN_004017f0 | [观察] 唯一调用，0 个实参 |
| `0x00401800` | `FUN_00401800` | stub.forward | 单跳转发到 FUN_00401800 | [观察] 唯一调用，0 个实参 |
| `0x00401810` | `FUN_00401810` | stub.forward | 单跳转发到 FUN_00401810 | [观察] 唯一调用，0 个实参 |
| `0x00401820` | `FUN_00401820` | inferred.locality | 地址相邻于 FUN_00401870（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401870 @0x00401870 |
| `0x00401830` | `FUN_00401830` | inferred.locality | 地址相邻于 FUN_00401870（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401870 @0x00401870 |
| `0x00401840` | `FUN_00401840` | inferred.locality | 地址相邻于 FUN_00401870（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401870 @0x00401870 |
| `0x00401850` | `FUN_00401850` | inferred.locality | 地址相邻于 FUN_00401870（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401870 @0x00401870 |
| `0x00401860` | `FUN_00401860` | inferred.locality | 地址相邻于 FUN_00401870（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401870 @0x00401870 |
| `0x00401870` | `FUN_00401870` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401890` | `FUN_00401890` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004018b0` | `FUN_004018b0` | inferred.locality | 地址相邻于 FUN_00401890（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401890 @0x00401890 |
| `0x004018c0` | `FUN_004018c0` | inferred.locality | 地址相邻于 FUN_00401890（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401890 @0x00401890 |
| `0x004018d0` | `FUN_004018d0` | inferred.locality | 地址相邻于 FUN_00401890（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401890 @0x00401890 |
| `0x004018f0` | `FUN_004018f0` | inferred.locality | 地址相邻于 FUN_00401920（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401920 @0x00401920 |
| `0x00401900` | `FUN_00401900` | inferred.locality | 地址相邻于 FUN_00401920（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401920 @0x00401920 |
| `0x00401910` | `FUN_00401910` | inferred.locality | 地址相邻于 FUN_00401920（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401920 @0x00401920 |
| `0x00401920` | `FUN_00401920` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401950` | `dynamic_initializer_for_'STATIC_CREAT` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401970` | `dynamic_initializer_for_'STATIC_CREAT` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401990` | `dynamic_initializer_for_'STATIC_CREAT` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004019b0` | `dynamic_initializer_for_'STATIC_CREAT` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004019d0` | `FUN_004019d0` | inferred.locality | 地址相邻于 `dynamic_initializer_for_'STATIC_CREATOR''（类别 boilerplate. | [推断] 最近已分类邻居 = `dynamic_initializer_for_'STATIC_CREATOR'' @0x004019b0 |
| `0x004019e0` | `FUN_004019e0` | inferred.locality | 地址相邻于 `dynamic_initializer_for_'STATIC_CREATOR''（类别 boilerplate. | [推断] 最近已分类邻居 = `dynamic_initializer_for_'STATIC_CREATOR'' @0x004019b0 |
| `0x004019f0` | `FUN_004019f0` | inferred.locality | 地址相邻于 `dynamic_initializer_for_'STATIC_CREATOR''（类别 boilerplate. | [推断] 最近已分类邻居 = `dynamic_initializer_for_'STATIC_CREATOR'' @0x004019b0 |
| `0x00401a00` | `FUN_00401a00` | inferred.locality | 地址相邻于 `dynamic_initializer_for_'STATIC_CREATOR''（类别 boilerplate. | [推断] 最近已分类邻居 = `dynamic_initializer_for_'STATIC_CREATOR'' @0x004019b0 |
| `0x00401a10` | `FUN_00401a10` | inferred.locality | 地址相邻于 `dynamic_initializer_for_'STATIC_CREATOR''（类别 boilerplate. | [推断] 最近已分类邻居 = `dynamic_initializer_for_'STATIC_CREATOR'' @0x004019b0 |
| `0x00401a30` | `FUN_00401a30` | inferred.locality | 地址相邻于 `dynamic_initializer_for_'STATIC_CREATOR''（类别 boilerplate. | [推断] 最近已分类邻居 = `dynamic_initializer_for_'STATIC_CREATOR'' @0x004019b0 |
| `0x00401a40` | `FUN_00401a40` | inferred.locality | 地址相邻于 FUN_00401ab0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401ab0 @0x00401ab0 |
| `0x00401a50` | `FUN_00401a50` | inferred.locality | 地址相邻于 FUN_00401ab0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401ab0 @0x00401ab0 |
| `0x00401a60` | `FUN_00401a60` | inferred.locality | 地址相邻于 FUN_00401ab0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401ab0 @0x00401ab0 |
| `0x00401a80` | `FUN_00401a80` | inferred.locality | 地址相邻于 FUN_00401ab0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401ab0 @0x00401ab0 |
| `0x00401a90` | `FUN_00401a90` | inferred.locality | 地址相邻于 FUN_00401ab0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401ab0 @0x00401ab0 |
| `0x00401aa0` | `FUN_00401aa0` | inferred.locality | 地址相邻于 FUN_00401ab0（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401ab0 @0x00401ab0 |
| `0x00401ab0` | `FUN_00401ab0` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00401b80` | `FUN_00401b80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 235B |
| `0x00401bb0` | `FUN_00401bb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 235B |
| `0x00401be0` | `FUN_00401be0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 235B |
| `0x00401c10` | `FUN_00401c10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 159B |
| `0x00401c40` | `_Compressed_pair<><>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00401c60` | `_Compressed_pair<><>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00401c80` | `_Compressed_pair<><>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00401ca0` | `FUN_00401ca0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 171B |
| `0x00401cd0` | `_Compressed_pair<std::default_delete<s` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00401d00` | `FUN_00401d00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00401d40` | `FUN_00401d40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00401d80` | `FUN_00401d80` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00401dc0` | `FUN_00401dc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00401e00` | `FUN_00401e00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00401e40` | `FID_conflict:_Compressed_pair<std::all` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00401e70` | `FUN_00401e70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00401ea0` | `FUN_00401ea0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 159B |
| `0x00401ed0` | `FUN_00401ed0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 159B |
| `0x00401f00` | `FUN_00401f00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 370B |
| `0x00401f60` | `FUN_00401f60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00401f90` | `FUN_00401f90` | inferred.locality | 地址相邻于 FUN_00401f60（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00401f60 @0x00401f60 |
| `0x00402022` | `Catch_All@00402022` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040203d` | `FUN_0040203d` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x00402070` | `FUN_00402070` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 82B |
| `0x00402080` | `FUN_00402080` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×15 |
| `0x004020b0` | `FUN_004020b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00402110` | `unique_ptr<std::_Facet_base,std::defau` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×18 |
| `0x00402160` | `FUN_00402160` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004021a0` | `FUN_004021a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00402250` | `SafeRWList<>` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×28 |
| `0x00402280` | `FUN_00402280` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00402300` | `FUN_00402300` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00402360` | `FUN_00402360` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004023c0` | `FUN_004023c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00402400` | `FUN_00402400` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00402440` | `FUN_00402440` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004024c0` | `FUN_004024c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00402540` | `FUN_00402540` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004025e0` | `FUN_004025e0` | inferred.locality | 地址相邻于 FUN_00402540（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00402540 @0x00402540 |
| `0x0040266e` | `Catch_All@0040266e` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00402689` | `FUN_00402689` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x004026b0` | `FUN_004026b0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00402750` | `FUN_00402750` | inferred.locality | 地址相邻于 FUN_004026b0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004026b0 @0x004026b0 |
| `0x004027de` | `Catch_All@004027de` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004027f9` | `FUN_004027f9` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x00402820` | `FUN_00402820` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00402860` | `FUN_00402860` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004028a0` | `FUN_004028a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004028e0` | `FUN_004028e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00402910` | `FUN_00402910` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00402b72` | `Catch_All@00402b72` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00402b8f` | `FUN_00402b8f` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00402c00` | `FUN_00402c00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00402c40` | `FUN_00402c40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00402c60` | `FUN_00402c60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00402c80` | `FUN_00402c80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00402ca0` | `operator==<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×20 |
| `0x00402cc0` | `operator==<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×20 |
| `0x00402ce0` | `operator!=<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×20 |
| `0x00402d20` | `FUN_00402d20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00402d40` | `FUN_00402d40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00402e00` | `FUN_00402e00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00402ed0` | `FUN_00402ed0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00402f80` | `FUN_00402f80` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00402fc0` | `FUN_00402fc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00403090` | `FUN_00403090` | inferred.locality | 地址相邻于 FUN_00402fc0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00402fc0 @0x00402fc0 |
| `0x004030b0` | `FUN_004030b0` | inferred.locality | 地址相邻于 FUN_00402fc0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00402fc0 @0x00402fc0 |
| `0x004030d0` | `FUN_004030d0` | inferred.locality | 地址相邻于 FUN_004030f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004030f0 @0x004030f0 |
| `0x004030f0` | `FUN_004030f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00403120` | `FUN_00403120` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00403150` | `FUN_00403150` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00403170` | `FUN_00403170` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 127B |
| `0x00403180` | `FUN_00403180` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004031d0` | `FUN_004031d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040329e` | `Catch@0040329e` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00403313` | `FUN_00403313` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00403330` | `FUN_00403330` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00403413` | `Catch@00403413` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00403488` | `FUN_00403488` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004034b0` | `FUN_004034b0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00403520` | `Catch@00403520` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@00403520 |
| `0x00403526` | `FUN_00403526` | stub.forward | 单跳转发到 FUN_00403526 | [观察] 唯一调用，0 个实参 |
| `0x00403550` | `destroy<char*>` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00403560` | `_Allocate<8,std::_Default_allocate_tra` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x004035a0` | `FUN_004035a0` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00403610` | `FUN_00403610` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 135B |
| `0x00403620` | `FUN_00403620` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004036b0` | `FUN_004036b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00403740` | `FUN_00403740` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004037d0` | `FUN_004037d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00403820` | `FUN_00403820` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00403870` | `FUN_00403870` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004038c0` | `FUN_004038c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00403900` | `FUN_00403900` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00403940` | `FUN_00403940` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00403a60` | `FUN_00403a60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00403b80` | `FUN_00403b80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00403c80` | `FUN_00403c80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00403da0` | `FUN_00403da0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00403ea0` | `_Unfancy<>` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00403eb0` | `FUN_00403eb0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00403ef0` | `FUN_00403ef0` | inferred.locality | 地址相邻于 FUN_00403eb0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00403eb0 @0x00403eb0 |
| `0x00403f60` | `_Deallocate<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Deallocate&lt;&gt; |
| `0x00403fc0` | `_Deallocate_plain<std::allocator<std::` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00404010` | `FUN_00404010` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00404070` | `FUN_00404070` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004040d0` | `FUN_004040d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00404130` | `FUN_00404130` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00404190` | `FUN_00404190` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004041e0` | `FUN_004041e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00404230` | `FUN_00404230` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00404280` | `FUN_00404280` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004042d0` | `FUN_004042d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00404360` | `FUN_00404360` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004044c1` | `Catch_All@004044c1` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004044f0` | `FUN_004044f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00404540` | `FUN_00404540` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00404580` | `FUN_00404580` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004045c0` | `FUN_004045c0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00404600` | `FUN_00404600` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00404640` | `FUN_00404640` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004046c0` | `FUN_004046c0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00404740` | `FUN_00404740` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004047c0` | `FUN_004047c0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00404840` | `FUN_00404840` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 275B |
| `0x00404870` | `FUN_00404870` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 129B |
| `0x00404880` | `_Destroy_range<>` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004048b0` | `FUN_004048b0` | inferred.locality | 地址相邻于 _Destroy_range&lt;&gt;（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = _Destroy_range&lt;&gt; @0x00404880 |
| `0x00404900` | `FUN_00404900` | inferred.locality | 地址相邻于 _Destroy_range&lt;&gt;（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = _Destroy_range&lt;&gt; @0x00404880 |
| `0x00404940` | `FUN_00404940` | inferred.locality | 地址相邻于 FUN_004049c0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004049c0 @0x004049c0 |
| `0x00404980` | `FUN_00404980` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 177B |
| `0x004049c0` | `FUN_004049c0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00404a10` | `FUN_00404a10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00404a90` | `FUN_00404a90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00404b30` | `FUN_00404b30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00404bd0` | `FUN_00404bd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00404c70` | `FUN_00404c70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00404cd0` | `FUN_00404cd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00404d30` | `FUN_00404d30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00404d90` | `FUN_00404d90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00404df0` | `FUN_00404df0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00404e50` | `_Get_size_of_n<2>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Get_size_of_n&lt;2&gt; |
| `0x00404e80` | `_Get_size_of_n<8>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Get_size_of_n&lt;8&gt; |
| `0x00404eb0` | `_Get_size_of_n<8>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Get_size_of_n&lt;8&gt; |
| `0x00404ee0` | `_Get_size_of_n<8>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Get_size_of_n&lt;8&gt; |
| `0x00404f10` | `FUN_00404f10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 188B |
| `0x00404f40` | `_Get_size_of_n<8>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Get_size_of_n&lt;8&gt; |
| `0x00404f70` | `FUN_00404f70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 188B |
| `0x00404fa0` | `FUN_00404fa0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 188B |
| `0x00404fd0` | `FUN_00404fd0` | stub.forward | 单跳转发到 FUN_00404fd0 | [观察] 唯一调用，1 个实参 |
| `0x00404fe0` | `FUN_00404fe0` | inferred.locality | 地址相邻于 _Getvals&lt;char&gt;（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = _Getvals&lt;char&gt; @0x00404ff0 |
| `0x00404ff0` | `_Getvals<char>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Getvals&lt;char&gt; |
| `0x00405050` | `FUN_00405050` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 118B |
| `0x00405070` | `FUN_00405070` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 122B |
| `0x00405090` | `FUN_00405090` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 132B |
| `0x004050b0` | `FUN_004050b0` | inferred.locality | 地址相邻于 FUN_004050d0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004050d0 @0x004050d0 |
| `0x004050d0` | `FUN_004050d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00405200` | `FUN_00405200` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00405490` | `FUN_00405490` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00405720` | `FUN_00405720` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004059b0` | `FUN_004059b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×14 |
| `0x00405d95` | `Catch_All@00405d95` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00405db0` | `FUN_00405db0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00405e00` | `FUN_00405e00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×14 |
| `0x004061e5` | `Catch_All@004061e5` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00406200` | `FUN_00406200` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00406250` | `FUN_00406250` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x004064b9` | `Catch_All@004064b9` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004064e4` | `FUN_004064e4` | stub.forward | 单跳转发到 FUN_004064e4 | [观察] 唯一调用，0 个实参 |
| `0x00406500` | `FUN_00406500` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00406769` | `Catch_All@00406769` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00406794` | `FUN_00406794` | stub.forward | 单跳转发到 FUN_00406794 | [观察] 唯一调用，0 个实参 |
| `0x004067b0` | `FUN_004067b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00406a19` | `Catch_All@00406a19` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00406a44` | `FUN_00406a44` | stub.forward | 单跳转发到 FUN_00406a44 | [观察] 唯一调用，0 个实参 |
| `0x00406a60` | `FUN_00406a60` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00406cc3` | `Catch_All@00406cc3` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00406ce0` | `FUN_00406ce0` | inferred.locality | 地址相邻于 Catch_All@00406cc3（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@00406cc3 @0x00406cc3 |
| `0x00406cf0` | `FUN_00406cf0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00406d40` | `FUN_00406d40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00406db0` | `FUN_00406db0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00406e20` | `_Maklocchr<char>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Maklocchr&lt;char&gt; |
| `0x00406e30` | `FUN_00406e30` | std.length_error | std.length_error 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00406ed0` | `_Max_value<unsigned_int>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Max_value&lt;unsigned_int&gt; |
| `0x00406f00` | `_Max_value<unsigned_int>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Max_value&lt;unsigned_int&gt; |
| `0x00406f30` | `FUN_00406f30` | inferred.locality | 地址相邻于 _Max_value&lt;unsigned_int&gt;（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = _Max_value&lt;unsigned_int&gt; @0x00406f00 |
| `0x00406f50` | `FUN_00406f50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 145B |
| `0x00406f70` | `FUN_00406f70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00406f90` | `_Reallocate_for<>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00407070` | `_Reallocate_for<<lambda_9366063389c5f4` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00407150` | `_Reallocate_for<<lambda_c6753c90be971f` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00407230` | `FUN_00407230` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00407370` | `_Reallocate_grow_by<<lambda_15711c68e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004074a0` | `_Reallocate_grow_by<>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004075d0` | `FUN_004075d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004076f0` | `FUN_004076f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00407810` | `_Reallocate_grow_by<<lambda_ab246b20b9` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00407940` | `_Reallocate_grow_by<<lambda_c1b8c41cb4` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00407a70` | `_Reallocate_grow_by<<lambda_f4fd5ca790` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00407bb0` | `FUN_00407bb0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00407c00` | `FUN_00407c00` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00407ce0` | `FUN_00407ce0` | inferred.locality | 地址相邻于 FUN_00407c00（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00407c00 @0x00407c00 |
| `0x00407dc0` | `FUN_00407dc0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00407e8e` | `Catch_All@00407e8e` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00407ec4` | `FUN_00407ec4` | inferred.locality | 地址相邻于 Catch_All@00407e8e（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@00407e8e @0x00407e8e |
| `0x00407f10` | `FUN_00407f10` | inferred.locality | 地址相邻于 Catch_All@00407fdc（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@00407fdc @0x00407fdc |
| `0x00407fdc` | `Catch_All@00407fdc` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00408012` | `FUN_00408012` | inferred.locality | 地址相邻于 Catch_All@00407fdc（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@00407fdc @0x00407fdc |
| `0x00408050` | `FUN_00408050` | stub.forward | 单跳转发到 FUN_00408050 | [观察] 唯一调用，2 个实参 |
| `0x00408060` | `FUN_00408060` | inferred.locality | 地址相邻于 Catch_All@00407fdc（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@00407fdc @0x00407fdc |
| `0x00408080` | `FUN_00408080` | stub.forward | 单跳转发到 FUN_00408080 | [观察] 唯一调用，2 个实参 |
| `0x004080a0` | `FUN_004080a0` | stub.forward | 单跳转发到 FUN_004080a0 | [观察] 唯一调用，4 个实参 |
| `0x00408100` | `FUN_00408100` | inferred.locality | 地址相邻于 _Traits_find<std::char_traits&lt;char&gt;_>（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = _Traits_find<std::char_traits&lt;char&gt;_> @0x004081e0 |
| `0x00408160` | `FUN_00408160` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 315B |
| `0x004081a0` | `FUN_004081a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x004081e0` | `_Traits_find<std::char_traits<char>_>` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00408280` | `FUN_00408280` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 324B |
| `0x004082c0` | `FUN_004082c0` | stub.forward | 单跳转发到 FUN_004082c0 | [观察] 唯一调用，2 个实参 |
| `0x00408330` | `FUN_00408330` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00408410` | `FUN_00408410` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004084f0` | `FUN_004084f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004085d0` | `FUN_004085d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 182B |
| `0x00408610` | `FUN_00408610` | inferred.locality | 地址相邻于 FUN_004084f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004084f0 @0x004084f0 |
| `0x004086a0` | `FUN_004086a0` | inferred.locality | 地址相邻于 _Debug_range&lt;&gt;（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = _Debug_range&lt;&gt; @0x00408730 |
| `0x00408730` | `_Debug_range<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Debug_range&lt;&gt; |
| `0x00408760` | `_Debug_range<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Debug_range&lt;&gt; |
| `0x00408790` | `FUN_00408790` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00408810` | `FUN_00408810` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004088f0` | `FUN_004088f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004089d0` | `FUN_004089d0` | inferred.locality | 地址相邻于 FUN_004088f0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004088f0 @0x004088f0 |
| `0x004089f0` | `FUN_004089f0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00408a30` | `assign<>` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00408a80` | `FUN_00408a80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00408ad0` | `FUN_00408ad0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00408b10` | `FUN_00408b10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 119B |
| `0x00408b20` | `FUN_00408b20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x00408b50` | `FUN_00408b50` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00408b70` | `FUN_00408b70` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00408bc0` | `FUN_00408bc0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00408be0` | `FUN_00408be0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00408c00` | `FUN_00408c00` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00408c20` | `FUN_00408c20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00408c40` | `_InternalDeleteHelper<>` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00408c80` | `FID_conflict:StaticDelete` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00408cc0` | `construct<char*,char*_const&>` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00408cf0` | `FUN_00408cf0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00408d20` | `FUN_00408d20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00408d50` | `FUN_00408d50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00408dc0` | `FUN_00408dc0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00408e30` | `FUN_00408e30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00408e60` | `FUN_00408e60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00408ed0` | `FUN_00408ed0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00408f00` | `construct<std::_Container_proxy,std::_` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00408f40` | `FUN_00408f40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00408f70` | `FUN_00408f70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00409030` | `FUN_00409030` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00409110` | `FUN_00409110` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00409140` | `FUN_00409140` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00409170` | `__ExceptionPtrDestroy` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00409180` | `__ExceptionPtrDestroy` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00409190` | `__ExceptionPtrDestroy` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004091a0` | `__ExceptionPtrDestroy` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004091b0` | `__ExceptionPtrDestroy` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004091c0` | `__ExceptionPtrDestroy` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004091d0` | `__ExceptionPtrDestroy` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004091e0` | `__ExceptionPtrDestroy` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004091f0` | `FUN_004091f0` | inferred.locality | 地址相邻于 __ExceptionPtrDestroy（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = __ExceptionPtrDestroy @0x004091e0 |
| `0x00409200` | `FUN_00409200` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00409260` | `FUN_00409260` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00409370` | `FUN_00409370` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004093c0` | `FUN_004093c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00409410` | `FUN_00409410` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00409470` | `FUN_00409470` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004094d0` | `FUN_004094d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00409530` | `FUN_00409530` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00409590` | `FUN_00409590` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 179B |
| `0x004095c0` | `exchange<std::_Facet_base*,std::_Facet` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x004095e0` | `FUN_004095e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00409610` | `FUN_00409610` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00409640` | `FUN_00409640` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00409670` | `FUN_00409670` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00409710` | `FUN_00409710` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00409760` | `FUN_00409760` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004097e0` | `FUN_004097e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004097f0` | `FUN_004097f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00409810` | `FUN_00409810` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00409830` | `FUN_00409830` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00409850` | `FUN_00409850` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004099bc` | `Catch@004099bc` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@004099bc |
| `0x00409a16` | `FUN_00409a16` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00409a40` | `FUN_00409a40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00409cf0` | `FUN_00409cf0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 51B |
| `0x00409d00` | `FUN_00409d00` | inferred.locality | 地址相邻于 FUN_00409d10（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00409d10 @0x00409d10 |
| `0x00409d10` | `FUN_00409d10` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00409ec0` | `FUN_00409ec0` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0040a070` | `FUN_0040a070` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040a1ed` | `Catch_All@0040a1ed` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0040a208` | `FUN_0040a208` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0040a270` | `FUN_0040a270` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0040a2b0` | `FUN_0040a2b0` | inferred.locality | 地址相邻于 FUN_0040a270（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0040a270 @0x0040a270 |
| `0x0040a2d0` | `FUN_0040a2d0` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0040a33b` | `Catch_All@0040a33b` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040a366` | `FUN_0040a366` | stub.forward | 单跳转发到 FUN_0040a366 | [观察] 唯一调用，0 个实参 |
| `0x0040a380` | `FUN_0040a380` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0040a3eb` | `Catch_All@0040a3eb` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040a416` | `FUN_0040a416` | stub.forward | 单跳转发到 FUN_0040a416 | [观察] 唯一调用，0 个实参 |
| `0x0040a430` | `FUN_0040a430` | inferred.locality | 地址相邻于 FUN_0040a450（类别 boost.asio），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0040a450 @0x0040a450 |
| `0x0040a450` | `FUN_0040a450` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040a470` | `FUN_0040a470` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040a4a0` | `FUN_0040a4a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040a4d0` | `FUN_0040a4d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040a500` | `FUN_0040a500` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040a5a0` | `FUN_0040a5a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040a5e0` | `FUN_0040a5e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040a620` | `FUN_0040a620` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 218B |
| `0x0040a640` | `FUN_0040a640` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 140B |
| `0x0040a660` | `FUN_0040a660` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0040a7f0` | `FUN_0040a7f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 118B |
| `0x0040a800` | `FUN_0040a800` | stub.forward | 单跳转发到 FUN_0040a800 | [观察] 唯一调用，2 个实参 |
| `0x0040a810` | `FUN_0040a810` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x0040b3a0` | `FUN_0040b3a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0040b430` | `FUN_0040b430` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0040ba30` | `FUN_0040ba30` | stub.forward | 单跳转发到 FUN_0040ba30 | [观察] 唯一调用，2 个实参 |
| `0x0040ba50` | `FUN_0040ba50` | stub.forward | 单跳转发到 FUN_0040ba50 | [观察] 唯一调用，2 个实参 |
| `0x0040ba70` | `FUN_0040ba70` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0040ba90` | `FUN_0040ba90` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0040bab0` | `FUN_0040bab0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040bad0` | `FUN_0040bad0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0040bb80` | `FUN_0040bb80` | inferred.locality | 地址相邻于 FUN_0040bad0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0040bad0 @0x0040bad0 |
| `0x0040bc10` | `FUN_0040bc10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040bce0` | `FUN_0040bce0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040bd40` | `FUN_0040bd40` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040bdb0` | `FUN_0040bdb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 152B |
| `0x0040bdd0` | `FUN_0040bdd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 150B |
| `0x0040bdf0` | `FUN_0040bdf0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 153B |
| `0x0040be10` | `FUN_0040be10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040be30` | `FUN_0040be30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040be50` | `FUN_0040be50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040be70` | `FUN_0040be70` | inferred.locality | 地址相邻于 FUN_0040be50（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0040be50 @0x0040be50 |
| `0x0040bf90` | `FUN_0040bf90` | inferred.locality | 地址相邻于 FUN_0040bfd0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0040bfd0 @0x0040bfd0 |
| `0x0040bfd0` | `FUN_0040bfd0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040bff0` | `FUN_0040bff0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040c040` | `FUN_0040c040` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040c090` | `FUN_0040c090` | inferred.locality | 地址相邻于 FUN_0040c040（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0040c040 @0x0040c040 |
| `0x0040c140` | `FUN_0040c140` | inferred.locality | 地址相邻于 swap&lt;char,void&gt;（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;char,void&gt; @0x0040c210 |
| `0x0040c210` | `swap<char,void>` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0040c250` | `FUN_0040c250` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040c2c0` | `FUN_0040c2c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040c330` | `FUN_0040c330` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040c360` | `FUN_0040c360` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040c390` | `FUN_0040c390` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040c3c0` | `FUN_0040c3c0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040c3f0` | `FUN_0040c3f0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040c420` | `FUN_0040c420` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040c450` | `FUN_0040c450` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040c480` | `FUN_0040c480` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040c4b0` | `FUN_0040c4b0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040c4e0` | `FUN_0040c4e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040c500` | `FUN_0040c500` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040c530` | `FUN_0040c530` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040c550` | `FUN_0040c550` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040c570` | `FUN_0040c570` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040c590` | `FUN_0040c590` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040c5b0` | `FUN_0040c5b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0040c750` | `FUN_0040c750` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040c870` | `FUN_0040c870` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040c990` | `FUN_0040c990` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040cab0` | `FUN_0040cab0` | stub.forward | 单跳转发到 FUN_0040cab0 | [观察] 唯一调用，2 个实参 |
| `0x0040cad0` | `FUN_0040cad0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040cb00` | `FUN_0040cb00` | inferred.locality | 地址相邻于 FUN_0040cad0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0040cad0 @0x0040cad0 |
| `0x0040cb50` | `FUN_0040cb50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0040cb80` | `_String_iterator<std::_String_val<std:` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0040cba0` | `FUN_0040cba0` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0040cbc0` | `FID_conflict:_Vector_const_iterator<st` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0040cbf0` | `_Ptr_base<__ExceptionPtr>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0040cc20` | `FUN_0040cc20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 101B |
| `0x0040cc40` | `_String_val<>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0040cc70` | `FUN_0040cc70` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040cca0` | `FUN_0040cca0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040ccd0` | `FUN_0040ccd0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040cd00` | `FUN_0040cd00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 196B |
| `0x0040cd20` | `FUN_0040cd20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 338B |
| `0x0040cd50` | `FUN_0040cd50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 162B |
| `0x0040cd80` | `FUN_0040cd80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 264B |
| `0x0040cdb0` | `FUN_0040cdb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 160B |
| `0x0040cdd0` | `FUN_0040cdd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 205B |
| `0x0040ce00` | `FUN_0040ce00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040ce30` | `FUN_0040ce30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 181B |
| `0x0040ce60` | `_Mymtx` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0040ce70` | `move_iterator<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x0040ce90` | `FUN_0040ce90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040cee0` | `FUN_0040cee0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x0040cf50` | `FUN_0040cf50` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040d050` | `FUN_0040d050` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×27 |
| `0x0040d160` | `FUN_0040d160` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040d240` | `FUN_0040d240` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040d2d0` | `FUN_0040d2d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040d370` | `FUN_0040d370` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040d410` | `FUN_0040d410` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040d4b0` | `FUN_0040d4b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040d540` | `FUN_0040d540` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040d5b0` | `FUN_0040d5b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040d640` | `FUN_0040d640` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040d6e0` | `FUN_0040d6e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040d780` | `FUN_0040d780` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040d810` | `FUN_0040d810` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040d880` | `FUN_0040d880` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 147B |
| `0x0040d8a0` | `FUN_0040d8a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 299B |
| `0x0040d8d0` | `FUN_0040d8d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 175B |
| `0x0040d8f0` | `FUN_0040d8f0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0040d9d0` | `FUN_0040d9d0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0040dab0` | `FUN_0040dab0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0040db80` | `FUN_0040db80` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0040dc60` | `FUN_0040dc60` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0040dd40` | `FUN_0040dd40` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0040de10` | `FUN_0040de10` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040de40` | `FUN_0040de40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040deb0` | `FUN_0040deb0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040df60` | `FUN_0040df60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040e000` | `fpos<_Mbstatet>` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0040e040` | `fpos<_Mbstatet>` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0040e080` | `FUN_0040e080` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040e0b0` | `FUN_0040e0b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 213B |
| `0x0040e0e0` | `FUN_0040e0e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 303B |
| `0x0040e120` | `FUN_0040e120` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 354B |
| `0x0040e160` | `FUN_0040e160` | inferred.locality | 地址相邻于 FUN_0040e210（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0040e210 @0x0040e210 |
| `0x0040e1c0` | `FUN_0040e1c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 188B |
| `0x0040e1f0` | `FUN_0040e1f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 187B |
| `0x0040e210` | `FUN_0040e210` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040e240` | `FUN_0040e240` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 176B |
| `0x0040e260` | `FUN_0040e260` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 274B |
| `0x0040e280` | `FUN_0040e280` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 190B |
| `0x0040e2a0` | `FUN_0040e2a0` | inferred.locality | 地址相邻于 FUN_0040e330（类别 boost.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0040e330 @0x0040e330 |
| `0x0040e330` | `FUN_0040e330` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040e3a0` | `FUN_0040e3a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0040e3d0` | `FUN_0040e3d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x0040e3f0` | `FUN_0040e3f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x0040e410` | `FUN_0040e410` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 340B |
| `0x0040e450` | `FUN_0040e450` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040e4c0` | `FUN_0040e4c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 334B |
| `0x0040e500` | `FUN_0040e500` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 101B |
| `0x0040e520` | `FUN_0040e520` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040e620` | `refcount_ptr<boost::exception_detail::` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×19 |
| `0x0040e650` | `FUN_0040e650` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 344B |
| `0x0040e6a0` | `FUN_0040e6a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040e710` | `FUN_0040e710` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040e730` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x0040e760` | `FUN_0040e760` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 230B |
| `0x0040e790` | `FUN_0040e790` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0040e7c0` | `FUN_0040e7c0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0040e7f0` | `FUN_0040e7f0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040e820` | `FUN_0040e820` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040e850` | `FUN_0040e850` | inferred.locality | 地址相邻于 FUN_0040e820（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0040e820 @0x0040e820 |
| `0x0040e8d0` | `FUN_0040e8d0` | inferred.locality | 地址相邻于 FUN_0040e820（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0040e820 @0x0040e820 |
| `0x0040e950` | `FUN_0040e950` | inferred.locality | 地址相邻于 FUN_0040e9d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0040e9d0 @0x0040e9d0 |
| `0x0040e9b0` | `FUN_0040e9b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 190B |
| `0x0040e9d0` | `FUN_0040e9d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040ea10` | `FUN_0040ea10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040ea60` | `FUN_0040ea60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040ea80` | `FUN_0040ea80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 235B |
| `0x0040eab0` | `FUN_0040eab0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 127B |
| `0x0040ead0` | `FUN_0040ead0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040eb30` | `FUN_0040eb30` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040eb90` | `FUN_0040eb90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040ebb0` | `FUN_0040ebb0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0040ec10` | `FUN_0040ec10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 321B |
| `0x0040ec50` | `FUN_0040ec50` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040ecf0` | `FUN_0040ecf0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0040ed90` | `FUN_0040ed90` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040ee30` | `FUN_0040ee30` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0040eed0` | `FUN_0040eed0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040ef70` | `FUN_0040ef70` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0040f010` | `FUN_0040f010` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040f0b0` | `FUN_0040f0b0` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040f150` | `FUN_0040f150` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040f1f0` | `FUN_0040f1f0` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040f290` | `FUN_0040f290` | boost.system | boost.system 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0040f330` | `FUN_0040f330` | boost.system | boost.system 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0040f3d0` | `FUN_0040f3d0` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040f470` | `FUN_0040f470` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040f510` | `FUN_0040f510` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040f5b0` | `FUN_0040f5b0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0040f650` | `FUN_0040f650` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040f6f0` | `FUN_0040f6f0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0040f790` | `FUN_0040f790` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: Desktop,NetTeaching,connectIp,desktop,studentIp |
| `0x0040fbe0` | `FUN_0040fbe0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 190B |
| `0x0040fc00` | `FUN_0040fc00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 309B |
| `0x0040fc40` | `FUN_0040fc40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 383B |
| `0x0040fc90` | `FUN_0040fc90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040fde0` | `FUN_0040fde0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040fe10` | `FUN_0040fe10` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040feb0` | `FUN_0040feb0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0040ff30` | `FUN_0040ff30` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0040ff60` | `FUN_0040ff60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 187B |
| `0x0040ff80` | `FUN_0040ff80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 231B |
| `0x0040ffb0` | `FUN_0040ffb0` | inferred.locality | 地址相邻于 FUN_00410030（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00410030 @0x00410030 |

#### 段 `0x00410000`–`0x0041ffff` — 677 个函数

| 地址 | 名称 | 类别 | 职责 | 证据 |
|---|---|---|---|---|
| `0x00410020` | `FUN_00410020` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 82B |
| `0x00410030` | `FUN_00410030` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x00410090` | `FUN_00410090` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00410130` | `FUN_00410130` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004101d0` | `FUN_004101d0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00410200` | `FID_conflict:bad_cast` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x00410230` | `FUN_00410230` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00410280` | `FUN_00410280` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004102c0` | `FUN_004102c0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004102f0` | `FID_conflict:bad_cast` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x00410320` | `FUN_00410320` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00410350` | `FID_conflict:bad_cast` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00410380` | `FUN_00410380` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004103d0` | `FUN_004103d0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00410410` | `FUN_00410410` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00410450` | `pcharNode<1>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00410490` | `FUN_00410490` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004104d0` | `pcharNode<1>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00410510` | `FUN_00410510` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00410530` | `FUN_00410530` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00410550` | `FUN_00410550` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004105d0` | `FUN_004105d0` | boost.system | boost.system 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00410600` | `FUN_00410600` | inferred.locality | 地址相邻于 FUN_004105d0（类别 boost.system），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004105d0 @0x004105d0 |
| `0x00410670` | `FUN_00410670` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 237B |
| `0x004106a0` | `exception` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004106e0` | `FUN_004106e0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x00410730` | `exception` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x00410770` | `exception` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x004107c0` | `exception` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004107f0` | `exception` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00410820` | `FUN_00410820` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 205B |
| `0x00410840` | `FUN_00410840` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004108e0` | `FUN_004108e0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00410910` | `FUN_00410910` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00410930` | `FUN_00410930` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00410950` | `FUN_00410950` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00410970` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004109a0` | `FUN_004109a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 237B |
| `0x004109d0` | `FUN_004109d0` | inferred.locality | 地址相邻于 FUN_00410aa0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00410aa0 @0x00410aa0 |
| `0x00410aa0` | `FUN_00410aa0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x00410bd0` | `FUN_00410bd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 260B |
| `0x00410c00` | `FUN_00410c00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00410ca0` | `locale` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00410cf0` | `FUN_00410cf0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00410d20` | `FUN_00410d20` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00410d50` | `FUN_00410d50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 219B |
| `0x00410d70` | `FUN_00410d70` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00410d90` | `FUN_00410d90` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00410dc0` | `FUN_00410dc0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00410df0` | `FUN_00410df0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00410e70` | `FUN_00410e70` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00410ee0` | `FUN_00410ee0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×24 |
| `0x00410fb0` | `FUN_00410fb0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00411030` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411060` | `FUN_00411060` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 239B |
| `0x00411090` | `FUN_00411090` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411100` | `FUN_00411100` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 231B |
| `0x00411130` | `FUN_00411130` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00411170` | `FID_conflict:runtime_error` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004111e0` | `FUN_004111e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00411270` | `FUN_00411270` | boost.system | boost.system 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411300` | `FUN_00411300` | boost.system | boost.system 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411350` | `FUN_00411350` | boost.system | boost.system 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004113a0` | `FUN_004113a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00411470` | `FUN_00411470` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004114a0` | `FUN_004114a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004114f0` | `FUN_004114f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00411530` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411560` | `FUN_00411560` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00411590` | `FUN_00411590` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004115d0` | `pcharNode<1>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411610` | `FUN_00411610` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411650` | `pcharNode<1>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411690` | `FUN_00411690` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411870` | `FUN_00411870` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00411890` | `FUN_00411890` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00411910` | `FUN_00411910` | inferred.locality | 地址相邻于 FUN_00411890（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00411890 @0x00411890 |
| `0x00411970` | `FUN_00411970` | inferred.locality | 地址相邻于 FUN_00411890（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00411890 @0x00411890 |
| `0x004119d0` | `FUN_004119d0` | inferred.locality | 地址相邻于 FUN_00411890（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00411890 @0x00411890 |
| `0x00411a30` | `FUN_00411a30` | inferred.locality | 地址相邻于 FUN_00411a90（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00411a90 @0x00411a90 |
| `0x00411a50` | `FUN_00411a50` | inferred.locality | 地址相邻于 FUN_00411a90（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00411a90 @0x00411a90 |
| `0x00411a70` | `FUN_00411a70` | inferred.locality | 地址相邻于 FUN_00411a90（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00411a90 @0x00411a90 |
| `0x00411a90` | `FUN_00411a90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411ac0` | `FUN_00411ac0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411af0` | `FUN_00411af0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411b20` | `FUN_00411b20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411b50` | `FUN_00411b50` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00411b80` | `FUN_00411b80` | inferred.locality | 地址相邻于 FUN_00411b50（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00411b50 @0x00411b50 |
| `0x00411bb0` | `FUN_00411bb0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411bd0` | `FUN_00411bd0` | inferred.locality | 地址相邻于 FUN_00411bb0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00411bb0 @0x00411bb0 |
| `0x00411bf0` | `FUN_00411bf0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411c40` | `FUN_00411c40` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x00411cb0` | `FUN_00411cb0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411d00` | `FUN_00411d00` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x00411d60` | `FUN_00411d60` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00411d90` | `~function<void___cdecl(void)>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411db0` | `~function<void___cdecl(void)>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411dd0` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00411e30` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00411e90` | `FUN_00411e90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00411f10` | `FUN_00411f10` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00411f90` | `FUN_00411f90` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00411fb0` | `FUN_00411fb0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00411fe0` | `FUN_00411fe0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00412000` | `FUN_00412000` | inferred.locality | 地址相邻于 FUN_00411fe0（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00411fe0 @0x00411fe0 |
| `0x00412050` | `FUN_00412050` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412070` | `FUN_00412070` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412090` | `FUN_00412090` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004120b0` | `FUN_004120b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004120d0` | `FUN_004120d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004120f0` | `~WorkQueue` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412110` | `FUN_00412110` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412140` | `FUN_00412140` | inferred.locality | 地址相邻于 FUN_00412110（类别 boost.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412110 @0x00412110 |
| `0x004121b0` | `FUN_004121b0` | inferred.locality | 地址相邻于 FUN_00412110（类别 boost.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412110 @0x00412110 |
| `0x004121d0` | `FUN_004121d0` | inferred.locality | 地址相邻于 FUN_00412210（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412210 @0x00412210 |
| `0x00412210` | `FUN_00412210` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x00412230` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00412250` | `FUN_00412250` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412270` | `FUN_00412270` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004122a0` | `FUN_004122a0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004122c0` | `~refcount_ptr<boost::exception_detail:` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x00412300` | `FUN_00412300` | stub.forward | 单跳转发到 FUN_00412300 | [观察] 唯一调用，1 个实参 |
| `0x00412330` | `FUN_00412330` | inferred.locality | 地址相邻于 ~refcount_ptr<boost::exception_detail::error_info_containe | [推断] 最近已分类邻居 = ~refcount_ptr&lt;boost::exception_detail::error_info_container&gt; |
| `0x00412390` | `FUN_00412390` | inferred.locality | 地址相邻于 ~refcount_ptr<boost::exception_detail::error_info_containe | [推断] 最近已分类邻居 = ~refcount_ptr&lt;boost::exception_detail::error_info_container&gt; |
| `0x004123b0` | `FUN_004123b0` | stub.forward | 单跳转发到 FUN_004123b0 | [观察] 唯一调用，1 个实参 |
| `0x004123f0` | `FUN_004123f0` | inferred.locality | 地址相邻于 FUN_00412450（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412450 @0x00412450 |
| `0x00412430` | `FUN_00412430` | inferred.locality | 地址相邻于 FUN_00412450（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412450 @0x00412450 |
| `0x00412450` | `FUN_00412450` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00412470` | `FUN_00412470` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412490` | `~_ATL_WIN_MODULE70` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ~_ATL_WIN_MODULE70 |
| `0x004124b0` | `FUN_004124b0` | inferred.locality | 地址相邻于 ~_ATL_WIN_MODULE70（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ~_ATL_WIN_MODULE70 @0x00412490 |
| `0x004124d0` | `FUN_004124d0` | inferred.locality | 地址相邻于 ~_ATL_WIN_MODULE70（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ~_ATL_WIN_MODULE70 @0x00412490 |
| `0x004124f0` | `FUN_004124f0` | inferred.locality | 地址相邻于 FUN_00412540（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412540 @0x00412540 |
| `0x00412540` | `FUN_00412540` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412570` | `FUN_00412570` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412590` | `FUN_00412590` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004125b0` | `FUN_004125b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004125d0` | `FUN_004125d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004125f0` | `FUN_004125f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412610` | `FUN_00412610` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412630` | `FUN_00412630` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412650` | `FUN_00412650` | inferred.locality | 地址相邻于 FUN_00412630（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412630 @0x00412630 |
| `0x00412690` | `FUN_00412690` | inferred.locality | 地址相邻于 FUN_00412630（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412630 @0x00412630 |
| `0x004126b0` | `FUN_004126b0` | inferred.locality | 地址相邻于 ~CMFCFontInfo（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = ~CMFCFontInfo @0x00412700 |
| `0x00412700` | `~CMFCFontInfo` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00412730` | `~CMFCFontInfo` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00412760` | `~CMFCFontInfo` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00412790` | `~CMFCFontInfo` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004127c0` | `~CMFCFontInfo` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004127f0` | `~CMFCFontInfo` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00412820` | `FUN_00412820` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00412920` | `FUN_00412920` | inferred.locality | 地址相邻于 FUN_00412820（类别 std.function），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412820 @0x00412820 |
| `0x00412940` | `FUN_00412940` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00412960` | `FUN_00412960` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412980` | `FUN_00412980` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412a10` | `~_RunAllParam<unsigned_char>` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00412a40` | `FID_conflict:~_String_alloc<std::_Stri` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412a90` | `~_RunAllParam<unsigned_char>` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00412ac0` | `FUN_00412ac0` | inferred.locality | 地址相邻于 ~_RunAllParam&lt;unsigned_char&gt;（类别 std.function），推断同属该模块 | [推断] 最近已分类邻居 = ~_RunAllParam&lt;unsigned_char&gt; @0x00412a90 |
| `0x00412b20` | `FUN_00412b20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412b60` | `FUN_00412b60` | inferred.locality | 地址相邻于 FUN_00412b20（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412b20 @0x00412b20 |
| `0x00412b90` | `FUN_00412b90` | stub.forward | 单跳转发到 FUN_00412b90 | [观察] 唯一调用，0 个实参 |
| `0x00412ba0` | `FUN_00412ba0` | stub.forward | 单跳转发到 FUN_00412ba0 | [观察] 唯一调用，1 个实参 |
| `0x00412bf0` | `FUN_00412bf0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x00412c70` | `FUN_00412c70` | inferred.locality | 地址相邻于 FUN_00412bf0（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412bf0 @0x00412bf0 |
| `0x00412c90` | `FUN_00412c90` | inferred.locality | 地址相邻于 FUN_00412cb0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412cb0 @0x00412cb0 |
| `0x00412cb0` | `FUN_00412cb0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00412cd0` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00412d10` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00412d50` | `FUN_00412d50` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412d70` | `FUN_00412d70` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412d90` | `FUN_00412d90` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00412db0` | `FUN_00412db0` | inferred.locality | 地址相邻于 FUN_00412d90（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412d90 @0x00412d90 |
| `0x00412e00` | `FUN_00412e00` | stub.forward | 单跳转发到 FUN_00412e00 | [观察] 唯一调用，1 个实参 |
| `0x00412e40` | `~exception` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00412e60` | `~exception` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x00412e90` | `FUN_00412e90` | inferred.locality | 地址相邻于 ~exception（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = ~exception @0x00412e60 |
| `0x00412f10` | `FUN_00412f10` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00412f30` | `FUN_00412f30` | inferred.locality | 地址相邻于 FUN_00412f10（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412f10 @0x00412f10 |
| `0x00412f70` | `FUN_00412f70` | inferred.locality | 地址相邻于 FUN_00412f90（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412f90 @0x00412f90 |
| `0x00412f90` | `FUN_00412f90` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00412fb0` | `FUN_00412fb0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00413000` | `FUN_00413000` | inferred.locality | 地址相邻于 FUN_00412fb0（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00412fb0 @0x00412fb0 |
| `0x00413020` | `FUN_00413020` | stub.forward | 单跳转发到 FUN_00413020 | [观察] 唯一调用，1 个实参 |
| `0x00413080` | `FUN_00413080` | inferred.locality | 地址相邻于 FUN_004130a0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004130a0 @0x004130a0 |
| `0x004130a0` | `FUN_004130a0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00413100` | `~VirtualProcessorRoot` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00413120` | `PreSubclassWindow` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = PreSubclassWindow |
| `0x00413140` | `FUN_00413140` | inferred.locality | 地址相邻于 PreSubclassWindow（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = PreSubclassWindow @0x00413120 |
| `0x00413160` | `FUN_00413160` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00413180` | `FUN_00413180` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004131b0` | `FUN_004131b0` | inferred.locality | 地址相邻于 FUN_00413180（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00413180 @0x00413180 |
| `0x00413220` | `FUN_00413220` | boost.system | boost.system 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00413250` | `FUN_00413250` | inferred.locality | 地址相邻于 FUN_00413220（类别 boost.system），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00413220 @0x00413220 |
| `0x004132a0` | `FUN_004132a0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004132c0` | `FUN_004132c0` | inferred.locality | 地址相邻于 FUN_004132a0（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004132a0 @0x004132a0 |
| `0x00413300` | `FUN_00413300` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00413350` | `FUN_00413350` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00413370` | `FUN_00413370` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00413430` | `FUN_00413430` | inferred.locality | 地址相邻于 FUN_00413370（类别 boost.asio），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00413370 @0x00413370 |
| `0x00413450` | `FUN_00413450` | inferred.locality | 地址相邻于 FUN_00413370（类别 boost.asio），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00413370 @0x00413370 |
| `0x00413470` | `FUN_00413470` | inferred.locality | 地址相邻于 forward&lt;std::_Container_proxy&gt;（类别 std.container.proxy），推断同 | [推断] 最近已分类邻居 = forward&lt;std::_Container_proxy&gt; @0x004134d0 |
| `0x00413490` | `FUN_00413490` | inferred.locality | 地址相邻于 forward&lt;std::_Container_proxy&gt;（类别 std.container.proxy），推断同 | [推断] 最近已分类邻居 = forward&lt;std::_Container_proxy&gt; @0x004134d0 |
| `0x004134d0` | `forward<std::_Container_proxy>` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x004134e0` | `_Allocate` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00413500` | `FUN_00413500` | inferred.locality | 地址相邻于 _Allocate（类别 std.container.proxy），推断同属该模块 | [推断] 最近已分类邻居 = _Allocate @0x004134e0 |
| `0x00413530` | `FUN_00413530` | inferred.locality | 地址相邻于 FID_conflict:operator=（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FID_conflict:operator= @0x004135c0 |
| `0x004135c0` | `FID_conflict:operator=` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00413600` | `FID_conflict:operator=` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00413640` | `FUN_00413640` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00413660` | `FID_conflict:operator=` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004136a0` | `FID_conflict:operator=` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004136e0` | `FUN_004136e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00413700` | `FUN_00413700` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00413770` | `FUN_00413770` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x004137b0` | `FUN_004137b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x004137d0` | `FUN_004137d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x004137f0` | `operator=` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×21 |
| `0x00413810` | `FUN_00413810` | inferred.locality | 地址相邻于 operator=（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = operator= @0x004137f0 |
| `0x00413890` | `FUN_00413890` | inferred.locality | 地址相邻于 operator=（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = operator= @0x004137f0 |
| `0x004138b0` | `FUN_004138b0` | inferred.locality | 地址相邻于 operator=（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = operator= @0x004137f0 |
| `0x004138d0` | `FUN_004138d0` | stub.forward | 单跳转发到 FUN_004138d0 | [观察] 唯一调用，1 个实参 |
| `0x00413950` | `FUN_00413950` | inferred.locality | 地址相邻于 FID_conflict:operator==（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FID_conflict:operator== @0x00413a30 |
| `0x004139b0` | `FUN_004139b0` | inferred.locality | 地址相邻于 FID_conflict:operator==（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FID_conflict:operator== @0x00413a30 |
| `0x004139d0` | `FUN_004139d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 191B |
| `0x00413a00` | `FUN_00413a00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 98B |
| `0x00413a30` | `FID_conflict:operator==` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00413a70` | `FUN_00413a70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 384B |
| `0x00413ac0` | `FUN_00413ac0` | stub.forward | 单跳转发到 FUN_00413ac0 | [观察] 唯一调用，1 个实参 |
| `0x00413b50` | `FUN_00413b50` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00413ca0` | `FUN_00413ca0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 233B |
| `0x00413ce0` | `operator==` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = operator== |
| `0x00413d20` | `FUN_00413d20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 184B |
| `0x00413d60` | `FID_conflict:operator!=` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00413da0` | `FUN_00413da0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 234B |
| `0x00413de0` | `FUN_00413de0` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00413e10` | `FUN_00413e10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00413e50` | `FUN_00413e50` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00413e80` | `FUN_00413e80` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00413eb0` | `FUN_00413eb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 221B |
| `0x00413ed0` | `FUN_00413ed0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 266B |
| `0x00413ef0` | `FUN_00413ef0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 346B |
| `0x00413f30` | `FUN_00413f30` | inferred.locality | 地址相邻于 FUN_00413e80（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00413e80 @0x00413e80 |
| `0x00413fa0` | `FUN_00413fa0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 214B |
| `0x00413fd0` | `FUN_00413fd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 211B |
| `0x00414000` | `FUN_00414000` | inferred.locality | 地址相邻于 FUN_00414050（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00414050 @0x00414050 |
| `0x00414020` | `FUN_00414020` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 254B |
| `0x00414050` | `FUN_00414050` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00414080` | `FUN_00414080` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 76B |
| `0x004140b0` | `FUN_004140b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 96B |
| `0x004140d0` | `FUN_004140d0` | inferred.locality | 地址相邻于 get（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = get @0x00414110 |
| `0x004140f0` | `FUN_004140f0` | inferred.locality | 地址相邻于 get（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = get @0x00414110 |
| `0x00414110` | `get` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00414120` | `FUN_00414120` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 74B |
| `0x00414140` | `FUN_00414140` | inferred.locality | 地址相邻于 get（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = get @0x00414110 |
| `0x00414160` | `FUN_00414160` | stub.forward | 单跳转发到 FUN_00414160 | [观察] 唯一调用，1 个实参 |
| `0x00414180` | `FUN_00414180` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 113B |
| `0x004141a0` | `FUN_004141a0` | inferred.locality | 地址相邻于 get（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = get @0x00414110 |
| `0x004141c0` | `FUN_004141c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x004141e0` | `FUN_004141e0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 271B，3 处调用 |
| `0x00414210` | `FUN_00414210` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 190B |
| `0x00414230` | `FUN_00414230` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 224B |
| `0x00414250` | `FUN_00414250` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 479B，2 处调用 |
| `0x004142c0` | `FUN_004142c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 140B |
| `0x004142e0` | `FUN_004142e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 154B |
| `0x00414300` | `FUN_00414300` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 121B |
| `0x00414320` | `FUN_00414320` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 140B |
| `0x00414340` | `FUN_00414340` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 182B |
| `0x00414360` | `FUN_00414360` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 182B |
| `0x00414380` | `FUN_00414380` | inferred.locality | 地址相邻于 FUN_00414460（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00414460 @0x00414460 |
| `0x00414420` | `FUN_00414420` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 140B |
| `0x00414440` | `FUN_00414440` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 140B |
| `0x00414460` | `FUN_00414460` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00414480` | `operator-` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x004144b0` | `FUN_004144b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 241B |
| `0x004144f0` | `FUN_004144f0` | inferred.locality | 地址相邻于 operator+（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = operator+ @0x00414510 |
| `0x00414510` | `operator+` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00414540` | `FID_conflict:operator-` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×16 |
| `0x00414570` | `FUN_00414570` | inferred.locality | 地址相邻于 FID_conflict:operator-（类别 std.container.proxy），推断同属该模块 | [推断] 最近已分类邻居 = FID_conflict:operator- @0x00414540 |
| `0x004145b0` | `FID_conflict:operator-` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×16 |
| `0x004145e0` | `FUN_004145e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 204B |
| `0x00414620` | `FUN_00414620` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 193B |
| `0x00414660` | `FID_conflict:operator()` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = FID_conflict:operator() |
| `0x004146a0` | `FUN_004146a0` | stub.forward | 单跳转发到 FUN_004146a0 | [观察] 唯一调用，6 个实参 |
| `0x00414710` | `operator()` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00414770` | `FID_conflict:operator()` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = FID_conflict:operator() |
| `0x004147d0` | `FUN_004147d0` | stub.forward | 单跳转发到 FUN_004147d0 | [观察] 唯一调用，3 个实参 |
| `0x00414800` | `FUN_00414800` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00414830` | `operator()` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00414870` | `operator()` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004148d0` | `operator()` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00414930` | `operator()` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00414970` | `operator()` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004149e0` | `FUN_004149e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00414a10` | `FUN_00414a10` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00414a40` | `FUN_00414a40` | inferred.locality | 地址相邻于 FUN_00414a10（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00414a10 @0x00414a10 |
| `0x00414a60` | `FUN_00414a60` | stub.forward | 单跳转发到 FUN_00414a60 | [观察] 唯一调用，1 个实参 |
| `0x00414aa0` | `FUN_00414aa0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 139B |
| `0x00414ae0` | `FUN_00414ae0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00414b00` | `FUN_00414b00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00414b20` | `FUN_00414b20` | stub.forward | 单跳转发到 FUN_00414b20 | [观察] 唯一调用，2 个实参 |
| `0x00414b40` | `FUN_00414b40` | inferred.locality | 地址相邻于 FUN_00414b00（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00414b00 @0x00414b00 |
| `0x00414b70` | `FUN_00414b70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 112B |
| `0x00414b80` | `operator+=` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00414ba0` | `FUN_00414ba0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00414bc0` | `FUN_00414bc0` | stub.forward | 单跳转发到 FUN_00414bc0 | [观察] 唯一调用，1 个实参 |
| `0x00414c70` | `FUN_00414c70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 167B |
| `0x00414c90` | `FUN_00414c90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 185B |
| `0x00414cc0` | `FUN_00414cc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x00414ce0` | `FUN_00414ce0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00414d00` | `operator+=` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00414d20` | `FUN_00414d20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00414d40` | `FUN_00414d40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00414d60` | `FUN_00414d60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00414d80` | `FUN_00414d80` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00414db0` | `FUN_00414db0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00414de0` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414e00` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414e1e` | `FUN_00414e1e` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414e26` | `FUN_00414e26` | inferred.locality | 地址相邻于 FUN_00414e1e（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00414e1e @0x00414e1e |
| `0x00414e2e` | `FUN_00414e2e` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414e39` | `FUN_00414e39` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414e41` | `FUN_00414e41` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414e4c` | `FUN_00414e4c` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414e54` | `FUN_00414e54` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414e5c` | `FUN_00414e5c` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414e64` | `FUN_00414e64` | inferred.locality | 地址相邻于 FUN_00414e5c（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00414e5c @0x00414e5c |
| `0x00414e6c` | `FUN_00414e6c` | inferred.locality | 地址相邻于 FUN_00414e5c（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00414e5c @0x00414e5c |
| `0x00414e74` | `FUN_00414e74` | inferred.locality | 地址相邻于 FUN_00414e84（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00414e84 @0x00414e84 |
| `0x00414e7c` | `FUN_00414e7c` | inferred.locality | 地址相邻于 FUN_00414e84（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00414e84 @0x00414e84 |
| `0x00414e84` | `FUN_00414e84` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414e8c` | `FUN_00414e8c` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414e94` | `FUN_00414e94` | inferred.locality | 地址相邻于 FUN_00414e8c（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00414e8c @0x00414e8c |
| `0x00414e9c` | `FUN_00414e9c` | inferred.locality | 地址相邻于 FUN_00414e8c（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00414e8c @0x00414e8c |
| `0x00414ea4` | `FUN_00414ea4` | inferred.locality | 地址相邻于 FUN_00414eb4（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00414eb4 @0x00414eb4 |
| `0x00414eac` | `FUN_00414eac` | inferred.locality | 地址相邻于 FUN_00414eb4（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00414eb4 @0x00414eb4 |
| `0x00414eb4` | `FUN_00414eb4` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414ebc` | `FUN_00414ebc` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414ed0` | `FUN_00414ed0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414f00` | `FUN_00414f00` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414f30` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414f70` | `FUN_00414f70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 262B |
| `0x00414fb0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00414fe0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415010` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415040` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415070` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004150a0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004150d0` | `FUN_004150d0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415100` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415130` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415160` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415190` | `FUN_00415190` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004151c0` | `FUN_004151c0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004151f0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415220` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415250` | `FUN_00415250` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415280` | `FUN_00415280` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004152b0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004152e0` | `FUN_004152e0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415310` | `FUN_00415310` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415340` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415370` | `FUN_00415370` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004153a0` | `FUN_004153a0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004153d0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415400` | `FUN_00415400` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415430` | `FUN_00415430` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415460` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415490` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004154c0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004154f0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415520` | `FUN_00415520` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415550` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415580` | `FUN_00415580` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004155b0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004155e0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415610` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415640` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415670` | `FUN_00415670` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004156a0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004156d0` | `FUN_004156d0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415700` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415730` | `FUN_00415730` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415760` | `FUN_00415760` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415790` | `FUN_00415790` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004157c0` | `FUN_004157c0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004157f0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415820` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415850` | `FUN_00415850` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00415880` | `FUN_00415880` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004158b0` | `FUN_004158b0` | stub.forward | 单跳转发到 FUN_004158b0 | [观察] 唯一调用，4 个实参 |
| `0x004158e0` | `FUN_004158e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00415a30` | `FUN_00415a30` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: broadcast |
| `0x00415b50` | `FUN_00415b50` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00415bf0` | `FUN_00415bf0` | inferred.locality | 地址相邻于 FUN_00415b50（类别 std.function），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00415b50 @0x00415b50 |
| `0x00415c00` | `FUN_00415c00` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: Desktop,NetTeaching |
| `0x00415d30` | `FUN_00415d30` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: RegisterType,TSpace,tspace |
| `0x00415f80` | `FUN_00415f80` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: Barrage,Shot |
| `0x004161b0` | `FUN_004161b0` | inferred.locality | 地址相邻于 FUN_00415f80（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00415f80 @0x00415f80 |
| `0x004161d0` | `FUN_004161d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00416260` | `FUN_00416260` | inferred.locality | 地址相邻于 FUN_004161d0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004161d0 @0x004161d0 |
| `0x004162a0` | `FUN_004162a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00416330` | `FUN_00416330` | stub.forward | 单跳转发到 FUN_00416330 | [观察] 唯一调用，0 个实参 |
| `0x00416350` | `FUN_00416350` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 98B |
| `0x00416370` | `FUN_00416370` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: FtpServer |
| `0x004165f0` | `FUN_004165f0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: Desktop |
| `0x00416690` | `FUN_00416690` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00416780` | `FUN_00416780` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004168b0` | `FUN_004168b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004169a0` | `FUN_004169a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004169e0` | `FUN_004169e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 114B |
| `0x004169f0` | `FUN_004169f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 98B |
| `0x00416a10` | `FUN_00416a10` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00416a50` | `FUN_00416a50` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: IpProto,Ipv6 |
| `0x00417370` | `FUN_00417370` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 98B |
| `0x00417390` | `FUN_00417390` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 98B |
| `0x004173b0` | `FUN_004173b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00417470` | `FUN_00417470` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 98B |
| `0x00417490` | `FUN_00417490` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00417510` | `FUN_00417510` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 263B |
| `0x00417540` | `FUN_00417540` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00417580` | `FUN_00417580` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 97B |
| `0x004175a0` | `FUN_004175a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004176c0` | `FUN_004176c0` | inferred.locality | 地址相邻于 FUN_004175a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004175a0 @0x004175a0 |
| `0x00417700` | `FUN_00417700` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004178a0` | `FUN_004178a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004179f0` | `FUN_004179f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00417b30` | `FUN_00417b30` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00417d20` | `FUN_00417d20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00417ee0` | `FUN_00417ee0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00418060` | `FUN_00418060` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041814d` | `Catch@0041814d` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@0041814d |
| `0x0041819c` | `FUN_0041819c` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004181e0` | `FUN_004181e0` | inferred.locality | 地址相邻于 FUN_0041819c（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041819c @0x0041819c |
| `0x00418200` | `FUN_00418200` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00418270` | `FUN_00418270` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00418400` | `FUN_00418400` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00418590` | `FUN_00418590` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x00418760` | `FUN_00418760` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 174B |
| `0x00418780` | `FUN_00418780` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 293B |
| `0x004187d0` | `FUN_004187d0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00418820` | `FUN_00418820` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00418900` | `FUN_00418900` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004189e0` | `FUN_004189e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 139B |
| `0x00418a00` | `FUN_00418a00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 148B |
| `0x00418a20` | `FUN_00418a20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00418ae0` | `FUN_00418ae0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00418c10` | `FUN_00418c10` | inferred.locality | 地址相邻于 FUN_00418ae0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00418ae0 @0x00418ae0 |
| `0x00418c90` | `FUN_00418c90` | inferred.locality | 地址相邻于 FUN_00418d80（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00418d80 @0x00418d80 |
| `0x00418d80` | `FUN_00418d80` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: broadcast |
| `0x00418ed0` | `FUN_00418ed0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: broadcast |
| `0x00418fe0` | `FUN_00418fe0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00419100` | `FUN_00419100` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: AudioRender,Desktop |
| `0x00419260` | `FUN_00419260` | inferred.locality | 地址相邻于 FUN_00419100（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00419100 @0x00419100 |
| `0x00419290` | `FUN_00419290` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: VideoTech |
| `0x004192e0` | `FUN_004192e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00419430` | `FUN_00419430` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: Desktop,NetTeaching |
| `0x00419600` | `FUN_00419600` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00419650` | `FUN_00419650` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004196b0` | `FUN_004196b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00419730` | `FUN_00419730` | inferred.locality | 地址相邻于 FUN_004196b0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004196b0 @0x004196b0 |
| `0x00419780` | `FUN_00419780` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004197a0` | `FUN_004197a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00419810` | `FUN_00419810` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004198a0` | `FUN_004198a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004199a0` | `FUN_004199a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00419a00` | `FUN_00419a00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00419a90` | `FUN_00419a90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00419b60` | `FUN_00419b60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00419d00` | `FUN_00419d00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00419d70` | `FUN_00419d70` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00419dd0` | `FUN_00419dd0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: fullscreen,teacher_ip,verityPort |
| `0x0041a150` | `FUN_0041a150` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: VideoTech |
| `0x0041a3b0` | `FUN_0041a3b0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: Desktop,NetTeaching,pmgb |
| `0x0041a890` | `FUN_0041a890` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x0041aa00` | `FUN_0041aa00` | inferred.locality | 地址相邻于 FUN_0041a890（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041a890 @0x0041a890 |
| `0x0041aa30` | `FUN_0041aa30` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: VideoTech |
| `0x0041aac0` | `FUN_0041aac0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: Desktop,Multicast,NetTeaching,pmgb |
| `0x0041ad20` | `FUN_0041ad20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041ae10` | `FUN_0041ae10` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041af60` | `FUN_0041af60` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: IpProto |
| `0x0041b200` | `FUN_0041b200` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: IpProto |
| `0x0041b980` | `FUN_0041b980` | inferred.locality | 地址相邻于 FUN_0041b200（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041b200 @0x0041b200 |
| `0x0041b9f0` | `FUN_0041b9f0` | inferred.locality | 地址相邻于 FUN_0041b200（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041b200 @0x0041b200 |
| `0x0041ba30` | `FUN_0041ba30` | inferred.locality | 地址相邻于 FUN_0041b200（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041b200 @0x0041b200 |
| `0x0041ba40` | `FUN_0041ba40` | stub.forward | 单跳转发到 FUN_0041ba40 | [观察] 唯一调用，2 个实参 |
| `0x0041bab0` | `FUN_0041bab0` | stub.forward | 单跳转发到 FUN_0041bab0 | [观察] 唯一调用，0 个实参 |
| `0x0041bac0` | `FUN_0041bac0` | stub.forward | 单跳转发到 FUN_0041bac0 | [观察] 唯一调用，1 个实参 |
| `0x0041bb10` | `FUN_0041bb10` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041bb60` | `FUN_0041bb60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041bbb0` | `FUN_0041bbb0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041bc00` | `FUN_0041bc00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041bca0` | `FUN_0041bca0` | stub.forward | 单跳转发到 FUN_0041bca0 | [观察] 唯一调用，1 个实参 |
| `0x0041bcd0` | `FUN_0041bcd0` | stub.forward | 单跳转发到 FUN_0041bcd0 | [观察] 唯一调用，1 个实参 |
| `0x0041bd00` | `FUN_0041bd00` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041bd30` | `FUN_0041bd30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041bdb0` | `_Atomic_exchange_4` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0041be30` | `FUN_0041be30` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0041be50` | `FUN_0041be50` | stub.forward | 单跳转发到 FUN_0041be50 | [观察] 唯一调用，1 个实参 |
| `0x0041bee0` | `_Become_small` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041bf70` | `_Become_small` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041c000` | `FUN_0041c000` | inferred.locality | 地址相邻于 _Become_small（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = _Become_small @0x0041bf70 |
| `0x0041c050` | `FID_conflict:_Calculate_growth` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041c0d0` | `FID_conflict:_Calculate_growth` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041c150` | `FUN_0041c150` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 392B |
| `0x0041c1a0` | `FUN_0041c1a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 392B |
| `0x0041c1f0` | `FUN_0041c1f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 392B |
| `0x0041c240` | `FUN_0041c240` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041c2e0` | `FUN_0041c2e0` | inferred.locality | 地址相邻于 FUN_0041c240（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041c240 @0x0041c240 |
| `0x0041c380` | `FUN_0041c380` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041c420` | `_Check_offset` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0041c440` | `_Clamp_suffix_size` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0041c470` | `FUN_0041c470` | inferred.locality | 地址相邻于 _Clamp_suffix_size（类别 std.container.proxy），推断同属该模块 | [推断] 最近已分类邻居 = _Clamp_suffix_size @0x0041c440 |
| `0x0041c520` | `FUN_0041c520` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041c550` | `FUN_0041c550` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041c580` | `FUN_0041c580` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041c6d0` | `FID_conflict:_Construct_lv_contents` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041c7d0` | `FID_conflict:_Construct_lv_contents` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041c8d0` | `FUN_0041c8d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041c920` | `FUN_0041c920` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041c970` | `FUN_0041c970` | stub.forward | 单跳转发到 FUN_0041c970 | [观察] 唯一调用，1 个实参 |
| `0x0041c9b0` | `FUN_0041c9b0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041c9e0` | `FUN_0041c9e0` | inferred.locality | 地址相邻于 FUN_0041c9b0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041c9b0 @0x0041c9b0 |
| `0x0041ca10` | `FUN_0041ca10` | inferred.locality | 地址相邻于 FUN_0041c9b0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041c9b0 @0x0041c9b0 |
| `0x0041ca40` | `FUN_0041ca40` | inferred.locality | 地址相邻于 FUN_0041ca70（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041ca70 @0x0041ca70 |
| `0x0041ca70` | `FUN_0041ca70` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041caa0` | `FUN_0041caa0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041cad0` | `FUN_0041cad0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041cb00` | `FUN_0041cb00` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0041cc20` | `_Eos` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041cc60` | `FUN_0041cc60` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041ccd0` | `FUN_0041ccd0` | inferred.locality | 地址相邻于 FUN_0041cc60（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041cc60 @0x0041cc60 |
| `0x0041cd40` | `FUN_0041cd40` | inferred.locality | 地址相邻于 FUN_0041d180（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041d180 @0x0041d180 |
| `0x0041d180` | `FUN_0041d180` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041d190` | `FUN_0041d190` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041d1f0` | `Clear` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041d220` | `FUN_0041d220` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0041d240` | `FUN_0041d240` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041d260` | `FUN_0041d260` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 139B |
| `0x0041d280` | `FUN_0041d280` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 134B |
| `0x0041d2a0` | `FUN_0041d2a0` | inferred.locality | 地址相邻于 FUN_0041d240（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041d240 @0x0041d240 |
| `0x0041d2c0` | `FUN_0041d2c0` | inferred.locality | 地址相邻于 _Getfacet（类别 boost.locale），推断同属该模块 | [推断] 最近已分类邻居 = _Getfacet @0x0041d3e0 |
| `0x0041d2e0` | `FUN_0041d2e0` | inferred.locality | 地址相邻于 _Getfacet（类别 boost.locale），推断同属该模块 | [推断] 最近已分类邻居 = _Getfacet @0x0041d3e0 |
| `0x0041d3d0` | `FUN_0041d3d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 101B |
| `0x0041d3e0` | `_Getfacet` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0041d470` | `FUN_0041d470` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041d4b0` | `FUN_0041d4b0` | stub.forward | 单跳转发到 FUN_0041d4b0 | [观察] 唯一调用，1 个实参 |
| `0x0041d4f0` | `FUN_0041d4f0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0041d5c0` | `FUN_0041d5c0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041d730` | `FUN_0041d730` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041d780` | `FUN_0041d780` | inferred.locality | 地址相邻于 FUN_0041d730（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041d730 @0x0041d730 |
| `0x0041d800` | `FUN_0041d800` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041d910` | `FUN_0041d910` | inferred.locality | 地址相邻于 FUN_0041d800（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041d800 @0x0041d800 |
| `0x0041d930` | `FUN_0041d930` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041d950` | `_Large_string_engaged` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0041d980` | `Large_string_engaged` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0041d9b0` | `FUN_0041d9b0` | stub.forward | 单跳转发到 FUN_0041d9b0 | [观察] 唯一调用，1 个实参 |
| `0x0041d9e0` | `FUN_0041d9e0` | stub.forward | 单跳转发到 FUN_0041d9e0 | [观察] 唯一调用，1 个实参 |
| `0x0041da80` | `FUN_0041da80` | inferred.locality | 地址相邻于 Mysize（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = Mysize @0x0041dae0 |
| `0x0041dae0` | `Mysize` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041db00` | `FUN_0041db00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041db20` | `FUN_0041db20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 145B |
| `0x0041db40` | `FUN_0041db40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 201B |
| `0x0041db70` | `FUN_0041db70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 181B |
| `0x0041db90` | `FUN_0041db90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041dbe0` | `FUN_0041dbe0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041dc30` | `FUN_0041dc30` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041dc50` | `FUN_0041dc50` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041dc70` | `_Myptr` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041dcb0` | `Myptr` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041dcf0` | `Mysize` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041dd10` | `FUN_0041dd10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 115B |
| `0x0041dd20` | `FUN_0041dd20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041dd40` | `FUN_0041dd40` | stub.forward | 单跳转发到 FUN_0041dd40 | [观察] 唯一调用，0 个实参 |
| `0x0041dd50` | `FUN_0041dd50` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x0041ddb0` | `FUN_0041ddb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 217B |
| `0x0041ddd0` | `FUN_0041ddd0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x0041de10` | `FUN_0041de10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 166B |
| `0x0041de30` | `FUN_0041de30` | stub.forward | 单跳转发到 FUN_0041de30 | [观察] 唯一调用，1 个实参 |
| `0x0041ded0` | `FUN_0041ded0` | stub.forward | 单跳转发到 FUN_0041ded0 | [观察] 唯一调用，1 个实参 |
| `0x0041def0` | `FUN_0041def0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×14 |
| `0x0041df50` | `FUN_0041df50` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041dfc0` | `FUN_0041dfc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041e030` | `FUN_0041e030` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041e160` | `FUN_0041e160` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041e290` | `FUN_0041e290` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041e2e0` | `FUN_0041e2e0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0041e320` | `FUN_0041e320` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041e3d0` | `FUN_0041e3d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041e480` | `FUN_0041e480` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041e530` | `FUN_0041e530` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041e5e0` | `FUN_0041e5e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041e690` | `FUN_0041e690` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041e740` | `FUN_0041e740` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041e810` | `FUN_0041e810` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041e8e0` | `_Tidy_init` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041e930` | `FID_conflict:_Tidy_init` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041e980` | `FUN_0041e980` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041ea50` | `FUN_0041ea50` | inferred.locality | 地址相邻于 FUN_0041e980（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041e980 @0x0041e980 |
| `0x0041ea80` | `FUN_0041ea80` | inferred.locality | 地址相邻于 FUN_0041e980（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041e980 @0x0041e980 |
| `0x0041eab0` | `FUN_0041eab0` | inferred.locality | 地址相邻于 FUN_0041e980（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041e980 @0x0041e980 |
| `0x0041eae0` | `FUN_0041eae0` | inferred.locality | 地址相邻于 FUN_0041e980（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041e980 @0x0041e980 |
| `0x0041eb10` | `FUN_0041eb10` | inferred.locality | 地址相邻于 FUN_0041e980（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041e980 @0x0041e980 |
| `0x0041eb40` | `FUN_0041eb40` | inferred.locality | 地址相邻于 FUN_0041ec00（类别 std.container.proxy），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041ec00 @0x0041ec00 |
| `0x0041eb70` | `FUN_0041eb70` | inferred.locality | 地址相邻于 FUN_0041ec00（类别 std.container.proxy），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041ec00 @0x0041ec00 |
| `0x0041eba0` | `FUN_0041eba0` | inferred.locality | 地址相邻于 FUN_0041ec00（类别 std.container.proxy），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041ec00 @0x0041ec00 |
| `0x0041ebd0` | `FUN_0041ebd0` | inferred.locality | 地址相邻于 FUN_0041ec00（类别 std.container.proxy），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041ec00 @0x0041ec00 |
| `0x0041ec00` | `FUN_0041ec00` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x0041ec30` | `FUN_0041ec30` | stub.forward | 单跳转发到 FUN_0041ec30 | [观察] 唯一调用，1 个实参 |
| `0x0041ec60` | `FUN_0041ec60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041ec80` | `FUN_0041ec80` | std.length_error | std.length_error 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041ec90` | `FUN_0041ec90` | std.length_error | std.length_error 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041ecb0` | `FUN_0041ecb0` | std.length_error | std.length_error 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041ecc0` | `FUN_0041ecc0` | std.length_error | std.length_error 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041ecd0` | `FUN_0041ecd0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041ed50` | `FUN_0041ed50` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041ed80` | `FUN_0041ed80` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041eda0` | `adopt` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x0041edd0` | `allocate` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041ee00` | `FUN_0041ee00` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041ee20` | `allocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0041ee50` | `allocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0041ee80` | `allocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0041eeb0` | `allocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0041eee0` | `allocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0041ef10` | `allocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0041ef40` | `allocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0041ef70` | `allocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041efa0` | `FUN_0041efa0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041f030` | `FUN_0041f030` | stub.forward | 单跳转发到 FUN_0041f030 | [观察] 唯一调用，0 个实参 |
| `0x0041f040` | `append` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041f080` | `append` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041f120` | `append` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0041f150` | `append` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041f1f0` | `FID_conflict:append` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041f230` | `append` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0041f260` | `append` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041f310` | `FUN_0041f310` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041f420` | `assign` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = assign |
| `0x0041f440` | `FUN_0041f440` | inferred.locality | 地址相邻于 assign（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = assign @0x0041f420 |
| `0x0041f470` | `FUN_0041f470` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041f4d0` | `assign` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041f560` | `assign` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x0041f590` | `assign` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041f620` | `FUN_0041f620` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041f680` | `assign` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041f6b0` | `FID_conflict:assign` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041f740` | `assign` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041f760` | `FUN_0041f760` | stub.forward | 单跳转发到 FUN_0041f760 | [观察] 唯一调用，2 个实参 |
| `0x0041f770` | `FUN_0041f770` | inferred.locality | 地址相邻于 assign（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = assign @0x0041f740 |
| `0x0041f7e0` | `FUN_0041f7e0` | inferred.locality | 地址相邻于 FUN_0041f8f0（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041f8f0 @0x0041f8f0 |
| `0x0041f8d0` | `FUN_0041f8d0` | inferred.locality | 地址相邻于 FUN_0041f8f0（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041f8f0 @0x0041f8f0 |
| `0x0041f8f0` | `FUN_0041f8f0` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041f910` | `atomic_exchange_explicit` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x0041f960` | `atomic_store` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0041f980` | `atomic_exchange_explicit` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0041f9d0` | `FUN_0041f9d0` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041f9f0` | `FUN_0041f9f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041fa60` | `FID_conflict:begin` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0041fad0` | `FID_conflict:begin` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0041fb40` | `FUN_0041fb40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041fbb0` | `FUN_0041fbb0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0041fc10` | `FUN_0041fc10` | inferred.locality | 地址相邻于 FUN_0041fbb0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041fbb0 @0x0041fbb0 |
| `0x0041fc60` | `FUN_0041fc60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041fcb0` | `FUN_0041fcb0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041fd00` | `FUN_0041fd00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 285B |
| `0x0041fd40` | `FUN_0041fd40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041fd60` | `FUN_0041fd60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041fd90` | `FUN_0041fd90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041fdc0` | `FUN_0041fdc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0041fdf0` | `FUN_0041fdf0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 96B |
| `0x0041fe10` | `FUN_0041fe10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 170B |
| `0x0041fe30` | `FUN_0041fe30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 96B |
| `0x0041fe50` | `FUN_0041fe50` | inferred.locality | 地址相邻于 FUN_0041fea0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041fea0 @0x0041fea0 |
| `0x0041fe80` | `FUN_0041fe80` | inferred.locality | 地址相邻于 FUN_0041fea0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0041fea0 @0x0041fea0 |
| `0x0041fea0` | `FUN_0041fea0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0041ffa0` | `FUN_0041ffa0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×18 |

#### 段 `0x00420000`–`0x0042ffff` — 489 个函数

| 地址 | 名称 | 类别 | 职责 | 证据 |
|---|---|---|---|---|
| `0x0042003b` | `FUN_0042003b` | stub.forward | 单跳转发到 FUN_0042003b | [观察] 唯一调用，1 个实参 |
| `0x00420050` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×15 |
| `0x004200fb` | `FUN_004200fb` | stub.forward | 单跳转发到 FUN_004200fb | [观察] 唯一调用，1 个实参 |
| `0x00420110` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×15 |
| `0x004201c0` | `FUN_004201c0` | inferred.locality | 地址相邻于 clone（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = clone @0x00420110 |
| `0x004202b0` | `FUN_004202b0` | inferred.locality | 地址相邻于 clone（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = clone @0x00420110 |
| `0x004203a0` | `FUN_004203a0` | inferred.locality | 地址相邻于 clone（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = clone @0x00420110 |
| `0x00420490` | `FUN_00420490` | inferred.locality | 地址相邻于 clone（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = clone @0x00420110 |
| `0x00420580` | `FUN_00420580` | inferred.locality | 地址相邻于 clone（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = clone @0x00420110 |
| `0x00420670` | `FUN_00420670` | inferred.locality | 地址相邻于 FUN_00420aa0（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00420aa0 @0x00420aa0 |
| `0x00420760` | `FUN_00420760` | inferred.locality | 地址相邻于 FUN_00420aa0（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00420aa0 @0x00420aa0 |
| `0x00420850` | `FUN_00420850` | inferred.locality | 地址相邻于 FUN_00420aa0（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00420aa0 @0x00420aa0 |
| `0x00420940` | `FUN_00420940` | inferred.locality | 地址相邻于 FUN_00420aa0（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00420aa0 @0x00420aa0 |
| `0x00420a30` | `FUN_00420a30` | inferred.locality | 地址相邻于 FUN_00420aa0（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00420aa0 @0x00420aa0 |
| `0x00420aa0` | `FUN_00420aa0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00420ae0` | `FUN_00420ae0` | stub.forward | 单跳转发到 FUN_00420ae0 | [观察] 唯一调用，3 个实参 |
| `0x00420b00` | `FUN_00420b00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00420b80` | `FUN_00420b80` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00420bf0` | `FUN_00420bf0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00420c70` | `compare` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00420ca0` | `FUN_00420ca0` | stub.forward | 单跳转发到 FUN_00420ca0 | [观察] 唯一调用，3 个实参 |
| `0x00420cd0` | `FUN_00420cd0` | stub.forward | 单跳转发到 FUN_00420cd0 | [观察] 唯一调用，1 个实参 |
| `0x00420d60` | `FUN_00420d60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00420db0` | `FUN_00420db0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00420df0` | `FUN_00420df0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 190B |
| `0x00420e10` | `FUN_00420e10` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004210f0` | `FUN_004210f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00421110` | `copy` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = copy |
| `0x00421130` | `move` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00421150` | `FUN_00421150` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×32 |
| `0x00421220` | `FUN_00421220` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004212b0` | `FUN_004212b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 242B |
| `0x004212e0` | `FUN_004212e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00421330` | `FUN_00421330` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004213c0` | `FUN_004213c0` | stub.forward | 单跳转发到 FUN_004213c0 | [观察] 唯一调用，3 个实参 |
| `0x004213e0` | `FUN_004213e0` | stub.forward | 单跳转发到 FUN_004213e0 | [观察] 唯一调用，3 个实参 |
| `0x00421400` | `FUN_00421400` | stub.forward | 单跳转发到 FUN_00421400 | [观察] 唯一调用，3 个实参 |
| `0x00421420` | `FUN_00421420` | stub.forward | 单跳转发到 FUN_00421420 | [观察] 唯一调用，3 个实参 |
| `0x00421440` | `deallocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00421460` | `deallocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00421480` | `FUN_00421480` | stub.forward | 单跳转发到 FUN_00421480 | [观察] 唯一调用，2 个实参 |
| `0x004214a0` | `FUN_004214a0` | stub.forward | 单跳转发到 FUN_004214a0 | [观察] 唯一调用，2 个实参 |
| `0x004214c0` | `FUN_004214c0` | stub.forward | 单跳转发到 FUN_004214c0 | [观察] 唯一调用，2 个实参 |
| `0x004214e0` | `FUN_004214e0` | stub.forward | 单跳转发到 FUN_004214e0 | [观察] 唯一调用，2 个实参 |
| `0x00421500` | `FUN_00421500` | stub.forward | 单跳转发到 FUN_00421500 | [观察] 唯一调用，2 个实参 |
| `0x00421520` | `FUN_00421520` | stub.forward | 单跳转发到 FUN_00421520 | [观察] 唯一调用，2 个实参 |
| `0x00421540` | `FUN_00421540` | stub.forward | 单跳转发到 FUN_00421540 | [观察] 唯一调用，2 个实参 |
| `0x00421560` | `FUN_00421560` | stub.forward | 单跳转发到 FUN_00421560 | [观察] 唯一调用，2 个实参 |
| `0x00421580` | `FUN_00421580` | stub.forward | 单跳转发到 FUN_00421580 | [观察] 唯一调用，2 个实参 |
| `0x004215a0` | `deallocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004215c0` | `FUN_004215c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 156B |
| `0x004215e0` | `FUN_004215e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 130B |
| `0x00421600` | `FUN_00421600` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004216c0` | `FUN_004216c0` | inferred.locality | 地址相邻于 FUN_00421600（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00421600 @0x00421600 |
| `0x004216e0` | `FUN_004216e0` | inferred.locality | 地址相邻于 Destroy（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = Destroy @0x00421700 |
| `0x00421700` | `Destroy` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00421740` | `FUN_00421740` | inferred.locality | 地址相邻于 Destroy（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = Destroy @0x00421700 |
| `0x00421770` | `FUN_00421770` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004217a0` | `FUN_004217a0` | stub.forward | 单跳转发到 FUN_004217a0 | [观察] 唯一调用，1 个实参 |
| `0x004217e0` | `FUN_004217e0` | stub.forward | 单跳转发到 FUN_004217e0 | [观察] 唯一调用，1 个实参 |
| `0x00421800` | `FUN_00421800` | inferred.locality | 地址相邻于 FUN_00421850（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00421850 @0x00421850 |
| `0x00421850` | `FUN_00421850` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00421970` | `FUN_00421970` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 190B |
| `0x00421990` | `FUN_00421990` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 160B |
| `0x004219d0` | `do_grouping` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00421a10` | `FUN_00421a10` | inferred.locality | 地址相邻于 do_grouping（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = do_grouping @0x004219d0 |
| `0x00421ae0` | `FUN_00421ae0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00421e10` | `FUN_00421e10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 98B |
| `0x00421e30` | `FUN_00421e30` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00421eb0` | `FUN_00421eb0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00421f40` | `FUN_00421f40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 160B |
| `0x00421f80` | `FUN_00421f80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00421fb0` | `FUN_00421fb0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00421fe0` | `FUN_00421fe0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 76B |
| `0x00422010` | `FUN_00422010` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 165B |
| `0x00422040` | `FUN_00422040` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004220b0` | `end` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00422130` | `end` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004221b0` | `FUN_004221b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00422210` | `FUN_00422210` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00422270` | `FUN_00422270` | inferred.locality | 地址相邻于 FUN_00422210（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00422210 @0x00422210 |
| `0x004222d0` | `max_size` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004222e0` | `eq_int_type` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00422310` | `eq` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00422340` | `eq_int_type` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00422370` | `equivalent` | boost.system | boost.system 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004223c0` | `FUN_004223c0` | inferred.locality | 地址相邻于 equivalent（类别 boost.system），推断同属该模块 | [推断] 最近已分类邻居 = equivalent @0x00422370 |
| `0x00422400` | `FUN_00422400` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00422480` | `FUN_00422480` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004224f0` | `FID_conflict:erase` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00422530` | `erase` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004225c0` | `FUN_004225c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00422660` | `FUN_00422660` | inferred.locality | 地址相邻于 FUN_004225c0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004225c0 @0x004225c0 |
| `0x00422730` | `FUN_00422730` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 149B |
| `0x00422750` | `FUN_00422750` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00422780` | `FUN_00422780` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 250B |
| `0x004227c0` | `FUN_004227c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 63B |
| `0x004227f0` | `FUN_004227f0` | inferred.locality | 地址相邻于 exchange（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = exchange @0x00422850 |
| `0x00422850` | `exchange` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00422880` | `exchange` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004228b0` | `atomic_load_explicit` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00422900` | `FUN_00422900` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00422980` | `FUN_00422980` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00422a20` | `FUN_00422a20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00422ac0` | `FUN_00422ac0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00422b40` | `FUN_00422b40` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00422bb0` | `find` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00422c30` | `find` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00422c60` | `FUN_00422c60` | inferred.locality | 地址相邻于 find（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = find @0x00422c30 |
| `0x00422c80` | `FUN_00422c80` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00422ca0` | `FUN_00422ca0` | boost.system | boost.system 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00422cb0` | `FUN_00422cb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 287B |
| `0x00422d00` | `FUN_00422d00` | stub.forward | 单跳转发到 FUN_00422d00 | [观察] 唯一调用，3 个实参 |
| `0x00422d70` | `FUN_00422d70` | stub.forward | 单跳转发到 FUN_00422d70 | [观察] 唯一调用，1 个实参 |
| `0x00422d90` | `FUN_00422d90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00422e20` | `FUN_00422e20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00422eb0` | `get` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00422ed0` | `FUN_00422ed0` | inferred.locality | 地址相邻于 get（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = get @0x00422eb0 |
| `0x00422ee0` | `FUN_00422ee0` | stub.forward | 单跳转发到 FUN_00422ee0 | [观察] 唯一调用，1 个实参 |
| `0x00422f20` | `FUN_00422f20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 173B |
| `0x00422f40` | `FUN_00422f40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 51B |
| `0x00422f50` | `_Get_deleter` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00422f90` | `FUN_00422f90` | inferred.locality | 地址相邻于 _Get_deleter（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = _Get_deleter @0x00422f50 |
| `0x00423000` | `FUN_00423000` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00423090` | `~<>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004230b0` | `FUN_004230b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00423100` | `FUN_00423100` | inferred.locality | 地址相邻于 FUN_004230b0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004230b0 @0x004230b0 |
| `0x00423160` | `FUN_00423160` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 230B |
| `0x00423190` | `~<>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004231b0` | `FUN_004231b0` | stub.forward | 单跳转发到 FUN_004231b0 | [观察] 唯一调用，1 个实参 |
| `0x004231f0` | `FUN_004231f0` | inferred.locality | 地址相邻于 ~&lt;&gt;（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = ~&lt;&gt; @0x00423190 |
| `0x00423200` | `FUN_00423200` | inferred.locality | 地址相邻于 ~&lt;&gt;（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = ~&lt;&gt; @0x00423190 |
| `0x00423220` | `FUN_00423220` | stub.forward | 单跳转发到 FUN_00423220 | [观察] 唯一调用，1 个实参 |
| `0x00423240` | `FUN_00423240` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 125B |
| `0x00423260` | `FUN_00423260` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00423320` | `grouping` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00423360` | `FUN_00423360` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00423390` | `FUN_00423390` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004233d0` | `FUN_004233d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00423500` | `FUN_00423500` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004235a0` | `FUN_004235a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 314B |
| `0x004235d0` | `_Load_seq_cst_4` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004235f0` | `FUN_004235f0` | inferred.locality | 地址相邻于 _Load_seq_cst_4（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = _Load_seq_cst_4 @0x004235d0 |
| `0x00423600` | `FUN_00423600` | inferred.locality | 地址相邻于 _Load_seq_cst_4（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = _Load_seq_cst_4 @0x004235d0 |
| `0x00423630` | `FUN_00423630` | inferred.locality | 地址相邻于 FUN_004236a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004236a0 @0x004236a0 |
| `0x004236a0` | `FUN_004236a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004236d0` | `FUN_004236d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 152B |
| `0x00423700` | `FUN_00423700` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 204B |
| `0x00423710` | `FUN_00423710` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004237f0` | `FUN_004237f0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00423850` | `FUN_00423850` | inferred.locality | 地址相邻于 FUN_004237f0（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004237f0 @0x004237f0 |
| `0x004238d0` | `FUN_004238d0` | inferred.locality | 地址相邻于 FUN_00423930（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00423930 @0x00423930 |
| `0x00423930` | `FUN_00423930` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x00423a70` | `length` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = length |
| `0x00423ab0` | `size` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00423ad0` | `length` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00423b10` | `FUN_00423b10` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: Desktop |
| `0x00423ba0` | `FUN_00423ba0` | inferred.locality | 地址相邻于 FUN_00423b10（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00423b10 @0x00423b10 |
| `0x00423bc0` | `FUN_00423bc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00423c00` | `FUN_00423c00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00423c40` | `FUN_00423c40` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00423d20` | `FUN_00423d20` | inferred.locality | 地址相邻于 FUN_00423c40（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00423c40 @0x00423c40 |
| `0x00423d70` | `make_error_code` | boost.system | boost.system 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00423d90` | `FUN_00423d90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00423f80` | `FID_conflict:max_size` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00423f90` | `FUN_00423f90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 90B |
| `0x00423fa0` | `FUN_00423fa0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 82B |
| `0x00423fb0` | `FUN_00423fb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 81B |
| `0x00423fc0` | `FUN_00423fc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 81B |
| `0x00423fd0` | `FUN_00423fd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 81B |
| `0x00423fe0` | `FUN_00423fe0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 81B |
| `0x00423ff0` | `FUN_00423ff0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 96B |
| `0x00424000` | `FUN_00424000` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00424020` | `FUN_00424020` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00424040` | `FID_conflict:max_size` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004240a0` | `FID_conflict:max_size` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00424100` | `FUN_00424100` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00424120` | `FUN_00424120` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00424160` | `FUN_00424160` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004241a0` | `FUN_004241a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004241e0` | `FUN_004241e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00424220` | `FUN_00424220` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 176B |
| `0x00424230` | `FUN_00424230` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004242b0` | `FUN_004242b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00424360` | `Catch_All@00424360` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@00424360 |
| `0x00424386` | `FUN_00424386` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004243b0` | `FUN_004243b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 361B |
| `0x00424400` | `FUN_00424400` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 129B |
| `0x00424440` | `FUN_00424440` | inferred.locality | 地址相邻于 FUN_00424386（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00424386 @0x00424386 |
| `0x00424470` | `FUN_00424470` | inferred.locality | 地址相邻于 move（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = move @0x004245a0 |
| `0x00424530` | `FUN_00424530` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 131B |
| `0x00424570` | `FUN_00424570` | inferred.locality | 地址相邻于 move（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = move @0x004245a0 |
| `0x004245a0` | `move` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = move |
| `0x004245c0` | `move` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004245e0` | `FUN_004245e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 55B |
| `0x004245f0` | `FUN_004245f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004246f0` | `FUN_004246f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 57B |
| `0x00424700` | `FUN_00424700` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 54B |
| `0x00424710` | `not_eof` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00424760` | `FUN_00424760` | inferred.locality | 地址相邻于 not_eof（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = not_eof @0x00424710 |
| `0x00424790` | `FUN_00424790` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00424850` | `FUN_00424850` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00424b30` | `FUN_00424b30` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00424d10` | `FUN_00424d10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×16 |
| `0x00425340` | `FUN_00425340` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00425440` | `FUN_00425440` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004255a0` | `FUN_004255a0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004255d0` | `FUN_004255d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004255f0` | `FUN_004255f0` | inferred.locality | 地址相邻于 FUN_004255d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004255d0 @0x004255d0 |
| `0x00425640` | `FUN_00425640` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004256f0` | `FUN_004256f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004257a0` | `FUN_004257a0` | inferred.locality | 地址相邻于 FUN_004256f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004256f0 @0x004256f0 |
| `0x00425870` | `FUN_00425870` | inferred.locality | 地址相邻于 push_back（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = push_back @0x004258d0 |
| `0x004258d0` | `push_back` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00425960` | `FUN_00425960` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00425990` | `FUN_00425990` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004259c0` | `FUN_004259c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00425a20` | `FUN_00425a20` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00425a60` | `detach` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = detach |
| `0x00425a90` | `release` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00425ac0` | `FUN_00425ac0` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00425b00` | `atomic_load_explicit` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00425b50` | `replace` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00425d30` | `FUN_00425d30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00425dc0` | `FUN_00425dc0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00425e50` | `FUN_00425e50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00425eb0` | `FUN_00425eb0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00425ee0` | `FUN_00425ee0` | inferred.locality | 地址相邻于 FUN_00425eb0（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00425eb0 @0x00425eb0 |
| `0x00425f30` | `FUN_00425f30` | stub.forward | 单跳转发到 FUN_00425f30 | [观察] 唯一调用，1 个实参 |
| `0x00425f90` | `resize` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00425fe0` | `FUN_00425fe0` | inferred.locality | 地址相邻于 resize（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = resize @0x00425f90 |
| `0x00426000` | `FUN_00426000` | inferred.locality | 地址相邻于 resize（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = resize @0x00425f90 |
| `0x00426020` | `FUN_00426020` | inferred.locality | 地址相邻于 FUN_004260f0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004260f0 @0x004260f0 |
| `0x004260e1` | `FUN_004260e1` | inferred.locality | 地址相邻于 FUN_004260f0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004260f0 @0x004260f0 |
| `0x004260f0` | `FUN_004260f0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042611c` | `FUN_0042611c` | inferred.locality | 地址相邻于 FUN_004260f0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004260f0 @0x004260f0 |
| `0x00426130` | `FUN_00426130` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00426160` | `FUN_00426160` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00426190` | `FUN_00426190` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004261c0` | `FUN_004261c0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004261f0` | `FUN_004261f0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00426220` | `FUN_00426220` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00426250` | `FUN_00426250` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00426290` | `FUN_00426290` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004262d0` | `FUN_004262d0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00426300` | `FUN_00426300` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00426330` | `FUN_00426330` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004263a0` | `FUN_004263a0` | inferred.locality | 地址相邻于 FUN_00426330（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00426330 @0x00426330 |
| `0x004263c0` | `FUN_004263c0` | inferred.locality | 地址相邻于 FUN_00426330（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00426330 @0x00426330 |
| `0x004263e0` | `FUN_004263e0` | inferred.locality | 地址相邻于 FUN_00426440（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00426440 @0x00426440 |
| `0x00426400` | `FUN_00426400` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x00426440` | `FUN_00426440` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00426540` | `FUN_00426540` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004265f0` | `FUN_004265f0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×55 |
| `0x00426840` | `FUN_00426840` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x00426920` | `FUN_00426920` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×41 |
| `0x00426b10` | `FUN_00426b10` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x00426bb0` | `FUN_00426bb0` | inferred.locality | 地址相邻于 FUN_00426b10（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00426b10 @0x00426b10 |
| `0x00426c20` | `FUN_00426c20` | inferred.locality | 地址相邻于 FUN_00426c40（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00426c40 @0x00426c40 |
| `0x00426c40` | `FUN_00426c40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00426e00` | `FUN_00426e00` | stub.forward | 单跳转发到 FUN_00426e00 | [观察] 唯一调用，1 个实参 |
| `0x00426e40` | `FUN_00426e40` | inferred.locality | 地址相邻于 FUN_00426e70（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00426e70 @0x00426e70 |
| `0x00426e70` | `FUN_00426e70` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00426e90` | `FUN_00426e90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00426f30` | `FUN_00426f30` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00426f60` | `FUN_00426f60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00426f90` | `FUN_00426f90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00426fc0` | `FUN_00426fc0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00427050` | `FUN_00427050` | inferred.locality | 地址相邻于 FUN_00426fc0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00426fc0 @0x00426fc0 |
| `0x00427230` | `FUN_00427230` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004272b0` | `state` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004272e0` | `FUN_004272e0` | inferred.locality | 地址相邻于 state（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = state @0x004272b0 |
| `0x00427350` | `FUN_00427350` | inferred.locality | 地址相邻于 state（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = state @0x004272b0 |
| `0x004273d0` | `FUN_004273d0` | inferred.locality | 地址相邻于 FUN_00427420（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00427420 @0x00427420 |
| `0x00427420` | `FUN_00427420` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004275e0` | `FUN_004275e0` | stub.forward | 单跳转发到 FUN_004275e0 | [观察] 唯一调用，2 个实参 |
| `0x00427600` | `FUN_00427600` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 318B |
| `0x00427650` | `FUN_00427650` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 318B |
| `0x004276a0` | `Swap` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×13 |
| `0x004276d0` | `Swap` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×13 |
| `0x00427700` | `FUN_00427700` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00427780` | `FUN_00427780` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 179B |
| `0x00427790` | `FUN_00427790` | boost.system | boost.system 组件实现 | [观察] 命名空间/类型名命中 ×77 |
| `0x004281b0` | `FUN_004281b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004283f0` | `FUN_004283f0` | inferred.locality | 地址相邻于 FUN_004281b0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004281b0 @0x004281b0 |
| `0x00428590` | `FUN_00428590` | inferred.locality | 地址相邻于 FUN_004281b0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004281b0 @0x004281b0 |
| `0x004285c0` | `FUN_004285c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 153B |
| `0x004285f0` | `FUN_004285f0` | stub.forward | 单跳转发到 FUN_004285f0 | [观察] 唯一调用，1 个实参 |
| `0x00428610` | `FUN_00428610` | inferred.locality | 地址相邻于 FUN_004281b0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004281b0 @0x004281b0 |
| `0x00428630` | `FUN_00428630` | inferred.locality | 地址相邻于 FUN_00428700（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00428700 @0x00428700 |
| `0x00428660` | `FUN_00428660` | inferred.locality | 地址相邻于 FUN_00428700（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00428700 @0x00428700 |
| `0x004286b0` | `FUN_004286b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 187B |
| `0x004286c0` | `FUN_004286c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 173B |
| `0x004286d0` | `FUN_004286d0` | inferred.locality | 地址相邻于 FUN_00428700（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00428700 @0x00428700 |
| `0x00428700` | `FUN_00428700` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00428770` | `FUN_00428770` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004289f0` | `FUN_004289f0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00428b00` | `FUN_00428b00` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00428ba0` | `FUN_00428ba0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00428bf0` | `FUN_00428bf0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 229B |
| `0x00428c20` | `FUN_00428c20` | inferred.locality | 地址相邻于 FUN_00428ba0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00428ba0 @0x00428ba0 |
| `0x00428c80` | `FUN_00428c80` | inferred.locality | 地址相邻于 FUN_00428d20（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00428d20 @0x00428d20 |
| `0x00428ca0` | `FUN_00428ca0` | inferred.locality | 地址相邻于 FUN_00428d20（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00428d20 @0x00428d20 |
| `0x00428d20` | `FUN_00428d20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00428e50` | `FUN_00428e50` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00428eb0` | `FUN_00428eb0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00428f10` | `FUN_00428f10` | inferred.locality | 地址相邻于 FUN_00428eb0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00428eb0 @0x00428eb0 |
| `0x00428f20` | `FUN_00428f20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 335B |
| `0x00428f70` | `FUN_00428f70` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00428ff0` | `FUN_00428ff0` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00429020` | `FUN_00429020` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 101B |
| `0x00429030` | `FUN_00429030` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 118B |
| `0x00429040` | `what` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00429070` | `FUN_00429070` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 91B |
| `0x00429080` | `FUN_00429080` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004290a0` | `FUN_004290a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00429164` | `Catch_All@00429164` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042917b` | `FUN_0042917b` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004291c0` | `FUN_004291c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 126B |
| `0x004291d0` | `FUN_004291d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 128B |
| `0x004291e0` | `FUN_004291e0` | inferred.locality | 地址相邻于 FUN_00429300（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00429300 @0x00429300 |
| `0x004292b0` | `FUN_004292b0` | inferred.locality | 地址相邻于 FUN_00429300（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00429300 @0x00429300 |
| `0x00429300` | `FUN_00429300` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00429330` | `FUN_00429330` | inferred.locality | 地址相邻于 FUN_00429300（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00429300 @0x00429300 |
| `0x00429360` | `FUN_00429360` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00429410` | `FUN_00429410` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x00429580` | `FUN_00429580` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x004296a0` | `FUN_004296a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 64B |
| `0x004296b0` | `FUN_004296b0` | inferred.locality | 地址相邻于 FUN_00429580（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00429580 @0x00429580 |
| `0x004296e0` | `FUN_004296e0` | inferred.locality | 地址相邻于 FUN_00429580（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00429580 @0x00429580 |
| `0x00429700` | `FUN_00429700` | inferred.locality | 地址相邻于 FUN_00429580（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00429580 @0x00429580 |
| `0x00429750` | `FUN_00429750` | inferred.locality | 地址相邻于 FUN_00429580（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00429580 @0x00429580 |
| `0x00429770` | `FUN_00429770` | inferred.locality | 地址相邻于 FUN_00429580（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00429580 @0x00429580 |
| `0x004297c0` | `FUN_004297c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 442B，2 处调用 |
| `0x00429820` | `FUN_00429820` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 226B，2 处调用 |
| `0x00429840` | `FUN_00429840` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 217B，2 处调用 |
| `0x00429860` | `FUN_00429860` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 454B，2 处调用 |
| `0x004298b0` | `FUN_004298b0` | inferred.locality | 地址相邻于 _wmemcmp（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = _wmemcmp @0x00429a30 |
| `0x004298d0` | `FUN_004298d0` | inferred.locality | 地址相邻于 _wmemcmp（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = _wmemcmp @0x00429a30 |
| `0x00429920` | `FUN_00429920` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 327B |
| `0x00429960` | `FUN_00429960` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 234B |
| `0x004299a0` | `FUN_004299a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 251B |
| `0x004299e0` | `FUN_004299e0` | inferred.locality | 地址相邻于 _wmemcmp（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = _wmemcmp @0x00429a30 |
| `0x00429a30` | `_wmemcmp` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _wmemcmp |
| `0x00429aa0` | `FUN_00429aa0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00429ac0` | `FUN_00429ac0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00429ae0` | `FUN_00429ae0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 235B |
| `0x00429b10` | `FUN_00429b10` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00429b90` | `FUN_00429b90` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00429bb0` | `_Vector_iterator<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x00429bd0` | `_Vector_iterator<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x00429bf0` | `FUN_00429bf0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00429c70` | `FUN_00429c70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00429cf0` | `FUN_00429cf0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00429d70` | `FUN_00429d70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00429db0` | `FUN_00429db0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00429df0` | `FUN_00429df0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00429e10` | `operator!=<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×20 |
| `0x00429e50` | `FUN_00429e50` | inferred.locality | 地址相邻于 operator!=&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = operator!=&lt;&gt; @0x00429e10 |
| `0x00429e70` | `FUN_00429e70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 283B |
| `0x00429ed0` | `FUN_00429ed0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00429f4d` | `Catch@00429f4d` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00429f6c` | `FUN_00429f6c` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00429fc0` | `FUN_00429fc0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042a018` | `Catch@0042a018` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@0042a018 |
| `0x0042a01e` | `FUN_0042a01e` | stub.forward | 单跳转发到 FUN_0042a01e | [观察] 唯一调用，0 个实参 |
| `0x0042a040` | `FUN_0042a040` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042a080` | `FUN_0042a080` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0042a180` | `FUN_0042a180` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x0042a1a0` | `FUN_0042a1a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042a1c0` | `FUN_0042a1c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 193B |
| `0x0042a1f0` | `FUN_0042a1f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042a220` | `FUN_0042a220` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x0042a240` | `FUN_0042a240` | inferred.locality | 地址相邻于 FUN_0042a1f0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042a1f0 @0x0042a1f0 |
| `0x0042a260` | `FUN_0042a260` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 173B |
| `0x0042a280` | `FUN_0042a280` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042a2a0` | `FUN_0042a2a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042a2d0` | `FUN_0042a2d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042a2f0` | `FUN_0042a2f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042a340` | `FUN_0042a340` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042a360` | `FUN_0042a360` | inferred.locality | 地址相邻于 FUN_0042a340（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042a340 @0x0042a340 |
| `0x0042a380` | `FUN_0042a380` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 173B |
| `0x0042a3a0` | `FUN_0042a3a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042a4e0` | `FUN_0042a4e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042a510` | `FUN_0042a510` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0042a57b` | `Catch_All@0042a57b` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042a5a6` | `FUN_0042a5a6` | stub.forward | 单跳转发到 FUN_0042a5a6 | [观察] 唯一调用，0 个实参 |
| `0x0042a5c0` | `FUN_0042a5c0` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0042a62b` | `Catch_All@0042a62b` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042a656` | `FUN_0042a656` | stub.forward | 单跳转发到 FUN_0042a656 | [观察] 唯一调用，0 个实参 |
| `0x0042a670` | `FUN_0042a670` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0042a6db` | `Catch_All@0042a6db` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042a706` | `FUN_0042a706` | stub.forward | 单跳转发到 FUN_0042a706 | [观察] 唯一调用，0 个实参 |
| `0x0042a720` | `FUN_0042a720` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042a760` | `FUN_0042a760` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042a790` | `FUN_0042a790` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042a7c0` | `FUN_0042a7c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042a7e0` | `FUN_0042a7e0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042a810` | `FUN_0042a810` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042a830` | `FUN_0042a830` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042a870` | `FUN_0042a870` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042a8b0` | `FUN_0042a8b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042a8f0` | `FUN_0042a8f0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0042a910` | `FUN_0042a910` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 173B |
| `0x0042a930` | `FUN_0042a930` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 157B |
| `0x0042a950` | `FUN_0042a950` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042a970` | `FUN_0042a970` | inferred.locality | 地址相邻于 FUN_0042a950（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042a950 @0x0042a950 |
| `0x0042a980` | `FUN_0042a980` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 173B |
| `0x0042a9a0` | `FUN_0042a9a0` | inferred.locality | 地址相邻于 FUN_0042aad0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042aad0 @0x0042aad0 |
| `0x0042aad0` | `FUN_0042aad0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042ab40` | `FUN_0042ab40` | inferred.locality | 地址相邻于 FUN_0042aad0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042aad0 @0x0042aad0 |
| `0x0042ab60` | `FUN_0042ab60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042ab80` | `FUN_0042ab80` | stub.forward | 单跳转发到 FUN_0042ab80 | [观察] 唯一调用，1 个实参 |
| `0x0042abd0` | `FUN_0042abd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 246B |
| `0x0042ac10` | `FUN_0042ac10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 351B |
| `0x0042ac50` | `FUN_0042ac50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042ac90` | `FUN_0042ac90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042acd0` | `FUN_0042acd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042ad10` | `FUN_0042ad10` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: mmc.cfg |
| `0x0042b100` | `FUN_0042b100` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: connectip |
| `0x0042b200` | `FUN_0042b200` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 153B |
| `0x0042b220` | `FUN_0042b220` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042b250` | `FUN_0042b250` | inferred.locality | 地址相邻于 FUN_0042b220（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042b220 @0x0042b220 |
| `0x0042b2a0` | `FUN_0042b2a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042b2c0` | `FUN_0042b2c0` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042b300` | `FUN_0042b300` | inferred.locality | 地址相邻于 FUN_0042b2c0（类别 std.function），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042b2c0 @0x0042b2c0 |
| `0x0042b320` | `FUN_0042b320` | inferred.locality | 地址相邻于 FUN_0042b2c0（类别 std.function），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042b2c0 @0x0042b2c0 |
| `0x0042b340` | `FUN_0042b340` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 159B |
| `0x0042b360` | `FUN_0042b360` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 224B |
| `0x0042b380` | `FUN_0042b380` | inferred.locality | 地址相邻于 FUN_0042b3d0（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042b3d0 @0x0042b3d0 |
| `0x0042b3d0` | `FUN_0042b3d0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: Desktop,FullScreen |
| `0x0042b560` | `FUN_0042b560` | inferred.locality | 地址相邻于 FUN_0042b3d0（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042b3d0 @0x0042b3d0 |
| `0x0042b5b0` | `FUN_0042b5b0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0042b5e0` | `FUN_0042b5e0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: RegisterType,TSpace,tspace |
| `0x0042b830` | `FUN_0042b830` | inferred.locality | 地址相邻于 FUN_0042b5e0（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042b5e0 @0x0042b5e0 |
| `0x0042b860` | `FUN_0042b860` | inferred.locality | 地址相邻于 FUN_0042b5e0（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042b5e0 @0x0042b5e0 |
| `0x0042b890` | `FUN_0042b890` | inferred.locality | 地址相邻于 FUN_0042b8c0（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042b8c0 @0x0042b8c0 |
| `0x0042b8c0` | `FUN_0042b8c0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: BARRAGE,Barrage,Desktop,MIRCO,Mirco,Multicast |
| `0x0042d9e0` | `FUN_0042d9e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042db00` | `FUN_0042db00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042dbe0` | `FUN_0042dbe0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x0042e1c0` | `FUN_0042e1c0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: Barrage |
| `0x0042e1f0` | `FUN_0042e1f0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: MicrIcon |
| `0x0042e220` | `FUN_0042e220` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: ScreenShot |
| `0x0042e250` | `FUN_0042e250` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042e2f0` | `FUN_0042e2f0` | stub.forward | 单跳转发到 FUN_0042e2f0 | [观察] 唯一调用，1 个实参 |
| `0x0042e310` | `FUN_0042e310` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: AudioRender |
| `0x0042e4a0` | `FUN_0042e4a0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: Barrage,Desktop,toolkits |
| `0x0042e790` | `FUN_0042e790` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: Desktop,MicrIcon,toolkits |
| `0x0042ec60` | `FUN_0042ec60` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: Desktop,ScreenShot,Shot,toolkits |
| `0x0042ee70` | `FUN_0042ee70` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042eed0` | `FUN_0042eed0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042ef30` | `FUN_0042ef30` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042ef90` | `FUN_0042ef90` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: MicrIcon |
| `0x0042f0f0` | `FUN_0042f0f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042f170` | `base` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x0042f190` | `FUN_0042f190` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042f470` | `FUN_0042f470` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042f4c0` | `FUN_0042f4c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0042f4e0` | `FUN_0042f4e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042f5b0` | `FUN_0042f5b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 87B |
| `0x0042f5c0` | `FUN_0042f5c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042f6a0` | `FUN_0042f6a0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0042f750` | `FUN_0042f750` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: Desktop |
| `0x0042f7e0` | `FUN_0042f7e0` | inferred.locality | 地址相邻于 FUN_0042f750（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042f750 @0x0042f750 |
| `0x0042f8e0` | `FUN_0042f8e0` | inferred.locality | 地址相邻于 FUN_0042f750（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042f750 @0x0042f750 |
| `0x0042f930` | `FUN_0042f930` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 78B |
| `0x0042f940` | `FUN_0042f940` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 92B |
| `0x0042f950` | `FUN_0042f950` | inferred.locality | 地址相邻于 FUN_0042f9b0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042f9b0 @0x0042f9b0 |
| `0x0042f970` | `FUN_0042f970` | inferred.locality | 地址相邻于 FUN_0042f9b0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042f9b0 @0x0042f9b0 |
| `0x0042f990` | `FUN_0042f990` | inferred.locality | 地址相邻于 FUN_0042f9b0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042f9b0 @0x0042f9b0 |
| `0x0042f9b0` | `FUN_0042f9b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042fa20` | `FUN_0042fa20` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042fa70` | `FUN_0042fa70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 62B |
| `0x0042fa80` | `FUN_0042fa80` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: Desktop,desktop |
| `0x0042fac0` | `FUN_0042fac0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042fc00` | `FUN_0042fc00` | inferred.locality | 地址相邻于 FUN_0042fac0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042fac0 @0x0042fac0 |
| `0x0042fc5a` | `Catch@0042fc5a` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@0042fc5a |
| `0x0042fc60` | `FUN_0042fc60` | stub.forward | 单跳转发到 FUN_0042fc60 | [观察] 唯一调用，0 个实参 |
| `0x0042fc90` | `FUN_0042fc90` | inferred.locality | 地址相邻于 Catch@0042fd00（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@0042fd00 @0x0042fd00 |
| `0x0042fd00` | `Catch@0042fd00` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@0042fd00 |
| `0x0042fd06` | `FUN_0042fd06` | stub.forward | 单跳转发到 FUN_0042fd06 | [观察] 唯一调用，0 个实参 |
| `0x0042fd30` | `FUN_0042fd30` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0042fda0` | `FUN_0042fda0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042fe10` | `FUN_0042fe10` | inferred.locality | 地址相邻于 FUN_0042fda0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042fda0 @0x0042fda0 |
| `0x0042fe60` | `FUN_0042fe60` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0042fe80` | `FUN_0042fe80` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0042feb0` | `FUN_0042feb0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0042ff70` | `FUN_0042ff70` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |

#### 段 `0x00430000`–`0x0043ffff` — 624 个函数

| 地址 | 名称 | 类别 | 职责 | 证据 |
|---|---|---|---|---|
| `0x00430050` | `FUN_00430050` | inferred.locality | 地址相邻于 FUN_0042ff70（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042ff70 @0x0042ff70 |
| `0x00430070` | `FUN_00430070` | inferred.locality | 地址相邻于 FUN_0042ff70（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0042ff70 @0x0042ff70 |
| `0x00430130` | `FUN_00430130` | inferred.locality | 地址相邻于 FUN_004301e0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004301e0 @0x004301e0 |
| `0x004301e0` | `FUN_004301e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x00430a40` | `FUN_00430a40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00430ad0` | `FUN_00430ad0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 72B |
| `0x00430af0` | `FUN_00430af0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00430de0` | `FUN_00430de0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00430e60` | `FUN_00430e60` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00430ee0` | `FUN_00430ee0` | inferred.locality | 地址相邻于 FUN_00430e60（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00430e60 @0x00430e60 |
| `0x00430f6e` | `Catch_All@00430f6e` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00430f89` | `FUN_00430f89` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x00430fb0` | `_Compressed_pair<><>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00430fd0` | `FUN_00430fd0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00431030` | `FUN_00431030` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00431090` | `FUN_00431090` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00431110` | `FUN_00431110` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x00431130` | `FUN_00431130` | inferred.locality | 地址相邻于 FUN_00431180（类别 boost.beast.http），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00431180 @0x00431180 |
| `0x00431180` | `FUN_00431180` | boost.beast.http | boost.beast.http 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00431210` | `FUN_00431210` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00431250` | `FUN_00431250` | inferred.locality | 地址相邻于 FUN_00431210（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00431210 @0x00431210 |
| `0x004312b0` | `FUN_004312b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004312f0` | `FUN_004312f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00431390` | `FUN_00431390` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00431430` | `FUN_00431430` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004314d0` | `FUN_004314d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00431570` | `FUN_00431570` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004315a0` | `FUN_004315a0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004315d0` | `FUN_004315d0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00431600` | `FUN_00431600` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00431630` | `FID_conflict:_Callable_obj<<lambda_9ab` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00431660` | `FID_conflict:_Callable_base<<lambda_9a` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00431690` | `FUN_00431690` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004316d0` | `FUN_004316d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00431710` | `FUN_00431710` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00431750` | `FUN_00431750` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00431790` | `_Callable_base<bool_(__cdecl*const)(Co` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004317c0` | `FUN_004317c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004317e0` | `FUN_004317e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 159B |
| `0x00431810` | `FUN_00431810` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00431850` | `FUN_00431850` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00431870` | `FUN_00431870` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00431890` | `FUN_00431890` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x00431920` | `FUN_00431920` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x00431a00` | `FUN_00431a00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x00431ad0` | `FUN_00431ad0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x00431bf0` | `FUN_00431bf0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00431c30` | `FUN_00431c30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00431c70` | `FUN_00431c70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00431cd0` | `FUN_00431cd0` | boost.beast.http | boost.beast.http 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00431d60` | `FUN_00431d60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 228B |
| `0x00431d90` | `FUN_00431d90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00431e10` | `FUN_00431e10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00431ed0` | `FUN_00431ed0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00431f90` | `FUN_00431f90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x004320a0` | `FUN_004320a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00432100` | `FUN_00432100` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00432160` | `FUN_00432160` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004321e0` | `FUN_004321e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00432270` | `FUN_00432270` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004322d0` | `FUN_004322d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00432300` | `FUN_00432300` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 365B |
| `0x00432340` | `FUN_00432340` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004323b0` | `FUN_004323b0` | inferred.locality | 地址相邻于 FUN_00432340（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00432340 @0x00432340 |
| `0x00432420` | `FUN_00432420` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00432460` | `FUN_00432460` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004324a0` | `FUN_004324a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004324e0` | `FUN_004324e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00432520` | `FUN_00432520` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00432560` | `FUN_00432560` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004325a0` | `FUN_004325a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 218B |
| `0x004325c0` | `FUN_004325c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00432630` | `CXMLNode<>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00432660` | `FUN_00432660` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00432730` | `FUN_00432730` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00432820` | `FUN_00432820` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 229B |
| `0x00432850` | `FUN_00432850` | inferred.locality | 地址相邻于 FUN_004328d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004328d0 @0x004328d0 |
| `0x004328d0` | `FUN_004328d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00432930` | `FUN_00432930` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004329f0` | `FUN_004329f0` | inferred.locality | 地址相邻于 FUN_00432930（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00432930 @0x00432930 |
| `0x00432a81` | `Catch_All@00432a81` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00432a9c` | `FUN_00432a9c` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x00432ad0` | `FUN_00432ad0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00432b00` | `FUN_00432b00` | inferred.locality | 地址相邻于 FUN_00432ad0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00432ad0 @0x00432ad0 |
| `0x00432b60` | `FUN_00432b60` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00432bb0` | `FUN_00432bb0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00432be0` | `FUN_00432be0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00432c10` | `FUN_00432c10` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00432c40` | `FUN_00432c40` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00432c70` | `FUN_00432c70` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00432ca0` | `FUN_00432ca0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00432cf0` | `FUN_00432cf0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00432d50` | `FUN_00432d50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00432da0` | `FUN_00432da0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00432de0` | `FUN_00432de0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 257B |
| `0x00432e10` | `FUN_00432e10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 352B |
| `0x00432e60` | `FUN_00432e60` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00432ea0` | `FUN_00432ea0` | inferred.locality | 地址相邻于 FUN_00432e60（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00432e60 @0x00432e60 |
| `0x00432f20` | `FUN_00432f20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00432fd0` | `FUN_00432fd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00433010` | `FUN_00433010` | inferred.locality | 地址相邻于 FUN_00432fd0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00432fd0 @0x00432fd0 |
| `0x00433090` | `FUN_00433090` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004331b0` | `FUN_004331b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004331f0` | `FUN_004331f0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00433230` | `FUN_00433230` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00433270` | `FUN_00433270` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00433380` | `FUN_00433380` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004333c0` | `FUN_004333c0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00433400` | `FUN_00433400` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00433440` | `FUN_00433440` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00433480` | `FUN_00433480` | inferred.locality | 地址相邻于 FUN_00433440（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00433440 @0x00433440 |
| `0x004334d0` | `FUN_004334d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00433500` | `FUN_00433500` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00433590` | `FID_conflict:_Callable_obj<<lambda_9ab` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004335c0` | `FUN_004335c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004335f0` | `FUN_004335f0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00433960` | `FUN_00433960` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004339d0` | `SafeRWList<>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x00433a00` | `FUN_00433a00` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00433a30` | `FUN_00433a30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x00433a60` | `FUN_00433a60` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00433a90` | `FUN_00433a90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 214B |
| `0x00433ac0` | `FUN_00433ac0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00433b30` | `FUN_00433b30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00433bf0` | `FUN_00433bf0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00433c60` | `FUN_00433c60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00433d20` | `FUN_00433d20` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00433d90` | `FUN_00433d90` | inferred.locality | 地址相邻于 FUN_00433d20（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00433d20 @0x00433d20 |
| `0x00433e10` | `FUN_00433e10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00433ed0` | `FUN_00433ed0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00433f40` | `FUN_00433f40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434000` | `FUN_00434000` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434070` | `FUN_00434070` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434130` | `FUN_00434130` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004341a0` | `FUN_004341a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434260` | `FUN_00434260` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004342d0` | `FUN_004342d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434390` | `FUN_00434390` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434400` | `FUN_00434400` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004344c0` | `FUN_004344c0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434530` | `FUN_00434530` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004345f0` | `FUN_004345f0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434660` | `FUN_00434660` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434720` | `FUN_00434720` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434790` | `FUN_00434790` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434850` | `FUN_00434850` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004348c0` | `FUN_004348c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434980` | `FUN_00434980` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004349f0` | `FUN_004349f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434ab0` | `FUN_00434ab0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434b20` | `FUN_00434b20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434be0` | `FUN_00434be0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434c50` | `FUN_00434c50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434d10` | `FUN_00434d10` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434d80` | `FUN_00434d80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434e40` | `FUN_00434e40` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434eb0` | `FUN_00434eb0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434f70` | `FUN_00434f70` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00434fe0` | `FUN_00434fe0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004350a0` | `FUN_004350a0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00435110` | `FUN_00435110` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004351d0` | `FUN_004351d0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00435240` | `FUN_00435240` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00435300` | `FUN_00435300` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00435360` | `FUN_00435360` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x00435440` | `FUN_00435440` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x00435540` | `FUN_00435540` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004355b0` | `FUN_004355b0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00435620` | `FUN_00435620` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004356f0` | `FUN_004356f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00435730` | `FUN_00435730` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004357f0` | `FUN_004357f0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00435830` | `FUN_00435830` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00435950` | `FUN_00435950` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00435c00` | `FUN_00435c00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00435c90` | `FUN_00435c90` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00435cd0` | `FUN_00435cd0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00435d50` | `FUN_00435d50` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00435d90` | `FUN_00435d90` | inferred.locality | 地址相邻于 FUN_00435d50（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00435d50 @0x00435d50 |
| `0x00435e1e` | `Catch_All@00435e1e` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00435e39` | `FUN_00435e39` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x00435e60` | `FUN_00435e60` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00435ee0` | `FUN_00435ee0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00435f60` | `FUN_00435f60` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00435fd0` | `FUN_00435fd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00436090` | `FUN_00436090` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00436100` | `FUN_00436100` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004361c0` | `FUN_004361c0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00436230` | `FUN_00436230` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004362f0` | `FUN_004362f0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00436360` | `FUN_00436360` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00436420` | `FUN_00436420` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004364e0` | `FUN_004364e0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004365d0` | `FUN_004365d0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004366c0` | `FUN_004366c0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00436700` | `FUN_00436700` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00436740` | `FUN_00436740` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00436770` | `FUN_00436770` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004367e0` | `FUN_004367e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 363B |
| `0x00436830` | `FUN_00436830` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00436870` | `FUN_00436870` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00436930` | `FUN_00436930` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004369a0` | `FUN_004369a0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00436a10` | `FUN_00436a10` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00436aa0` | `FUN_00436aa0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00436ad0` | `shared_ptr<__ExceptionPtr>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x00436b20` | `FUN_00436b20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 231B |
| `0x00436b50` | `FUN_00436b50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 231B |
| `0x00436b80` | `FUN_00436b80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 231B |
| `0x00436bb0` | `FUN_00436bb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 231B |
| `0x00436be0` | `FUN_00436be0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00436d10` | `FUN_00436d10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00436da0` | `FUN_00436da0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00436de0` | `FUN_00436de0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00436e50` | `FUN_00436e50` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00436ec0` | `FUN_00436ec0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00436f90` | `FUN_00436f90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00436fd0` | `FUN_00436fd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00437090` | `FUN_00437090` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004370e0` | `FUN_004370e0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00437160` | `FUN_00437160` | inferred.locality | 地址相邻于 FUN_004370e0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004370e0 @0x004370e0 |
| `0x004371d0` | `FUN_004371d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 228B |
| `0x00437200` | `FUN_00437200` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 341B |
| `0x00437240` | `FUN_00437240` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004372c0` | `FUN_004372c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00437340` | `FUN_00437340` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00437380` | `FUN_00437380` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004373c0` | `FUN_004373c0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004373f0` | `FUN_004373f0` | inferred.locality | 地址相邻于 FUN_004373c0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004373c0 @0x004373c0 |
| `0x00437460` | `FUN_00437460` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004374d0` | `FUN_004374d0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x00437590` | `FUN_00437590` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00437600` | `FUN_00437600` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004376c0` | `FUN_004376c0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00437730` | `FUN_00437730` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004377f0` | `FUN_004377f0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004378c0` | `FUN_004378c0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00437900` | `FUN_00437900` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00437970` | `FUN_00437970` | inferred.locality | 地址相邻于 FUN_00437900（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00437900 @0x00437900 |
| `0x004379f0` | `FUN_004379f0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00437aa0` | `FUN_00437aa0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00437b60` | `FUN_00437b60` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00437bb0` | `FUN_00437bb0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00437c20` | `FUN_00437c20` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00437c90` | `FUN_00437c90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00437cd0` | `FUN_00437cd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00437d90` | `FUN_00437d90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00437e20` | `FUN_00437e20` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00437ea0` | `FUN_00437ea0` | inferred.locality | 地址相邻于 FUN_00437e20（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00437e20 @0x00437e20 |
| `0x00437f2e` | `Catch_All@00437f2e` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00437f49` | `FUN_00437f49` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x00437f70` | `FUN_00437f70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 237B |
| `0x00437fa0` | `FUN_00437fa0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 383B |
| `0x00437fe0` | `FUN_00437fe0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00438050` | `FUN_00438050` | inferred.locality | 地址相邻于 FUN_00437fe0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00437fe0 @0x00437fe0 |
| `0x004380c0` | `FUN_004380c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 260B |
| `0x004380f0` | `FUN_004380f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 270B |
| `0x00438120` | `FUN_00438120` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 271B |
| `0x00438150` | `FUN_00438150` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x00438190` | `FUN_00438190` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004381d0` | `FUN_004381d0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00438230` | `FUN_00438230` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00438290` | `FUN_00438290` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004382b0` | `FUN_004382b0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004382d0` | `FUN_004382d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00438380` | `FUN_00438380` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00438430` | `FUN_00438430` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x004384e0` | `FUN_004384e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 282B |
| `0x00438520` | `FUN_00438520` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00438550` | `FUN_00438550` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00438600` | `FUN_00438600` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004386b0` | `FUN_004386b0` | inferred.locality | 地址相邻于 FUN_00438600（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00438600 @0x00438600 |
| `0x00438710` | `FUN_00438710` | inferred.locality | 地址相邻于 FUN_00438600（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00438600 @0x00438600 |
| `0x00438770` | `FUN_00438770` | inferred.locality | 地址相邻于 FUN_00438600（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00438600 @0x00438600 |
| `0x004387d0` | `FUN_004387d0` | inferred.locality | 地址相邻于 FUN_00438600（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00438600 @0x00438600 |
| `0x00438830` | `FUN_00438830` | inferred.locality | 地址相邻于 FUN_004389b0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004389b0 @0x004389b0 |
| `0x00438890` | `FUN_00438890` | inferred.locality | 地址相邻于 FUN_004389b0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004389b0 @0x004389b0 |
| `0x004388f0` | `FUN_004388f0` | inferred.locality | 地址相邻于 FUN_004389b0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004389b0 @0x004389b0 |
| `0x00438950` | `FUN_00438950` | inferred.locality | 地址相邻于 FUN_004389b0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004389b0 @0x004389b0 |
| `0x004389b0` | `FUN_004389b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004389f0` | `FUN_004389f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 336B |
| `0x00438a30` | `FUN_00438a30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 336B |
| `0x00438a70` | `FUN_00438a70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 174B |
| `0x00438a90` | `FUN_00438a90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00438ac0` | `FUN_00438ac0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00438b10` | `FUN_00438b10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00438b50` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x00438b80` | `operator=` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×14 |
| `0x00438bc0` | `FUN_00438bc0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00438c00` | `FUN_00438c00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00438c30` | `FUN_00438c30` | inferred.locality | 地址相邻于 FUN_00438c00（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00438c00 @0x00438c00 |
| `0x00438c90` | `FUN_00438c90` | inferred.locality | 地址相邻于 FUN_00438c00（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00438c00 @0x00438c00 |
| `0x00438cf0` | `FUN_00438cf0` | inferred.locality | 地址相邻于 FUN_00438c00（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00438c00 @0x00438c00 |
| `0x00438d50` | `FUN_00438d50` | inferred.locality | 地址相邻于 FUN_00438c00（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00438c00 @0x00438c00 |
| `0x00438db0` | `FUN_00438db0` | inferred.locality | 地址相邻于 FUN_00438ea0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00438ea0 @0x00438ea0 |
| `0x00438e10` | `FUN_00438e10` | inferred.locality | 地址相邻于 FUN_00438ea0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00438ea0 @0x00438ea0 |
| `0x00438e70` | `FUN_00438e70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 194B |
| `0x00438ea0` | `FUN_00438ea0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0043915a` | `Catch_All@0043915a` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00439177` | `FUN_00439177` | inferred.locality | 地址相邻于 Catch_All@0043915a（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@0043915a @0x0043915a |
| `0x00439187` | `FUN_00439187` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004391d0` | `FUN_004391d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004391f0` | `FUN_004391f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00439210` | `FUN_00439210` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00439230` | `operator==<>` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00439260` | `FUN_00439260` | inferred.locality | 地址相邻于 operator==&lt;&gt;（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = operator==&lt;&gt; @0x00439230 |
| `0x00439290` | `FUN_00439290` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004392c0` | `operator==<>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00439300` | `FUN_00439300` | inferred.locality | 地址相邻于 operator==&lt;&gt;（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = operator==&lt;&gt; @0x004392c0 |
| `0x00439330` | `FUN_00439330` | inferred.locality | 地址相邻于 operator!=&lt;&gt;（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = operator!=&lt;&gt; @0x004393a0 |
| `0x004393a0` | `operator!=<>` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004393e0` | `operator!=<>` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00439420` | `FUN_00439420` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00439470` | `FUN_00439470` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 213B |
| `0x004394b0` | `operator!=<>` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004394f0` | `operator!=<>` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00439530` | `FUN_00439530` | stub.forward | 单跳转发到 FUN_00439530 | [观察] 唯一调用，1 个实参 |
| `0x00439550` | `FUN_00439550` | inferred.locality | 地址相邻于 operator!=&lt;&gt;（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = operator!=&lt;&gt; @0x004394f0 |
| `0x00439590` | `FUN_00439590` | inferred.locality | 地址相邻于 FUN_004395f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004395f0 @0x004395f0 |
| `0x004395f0` | `FUN_004395f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00439630` | `FUN_00439630` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00439670` | `FUN_00439670` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x004396b0` | `FUN_004396b0` | inferred.locality | 地址相邻于 FUN_00439630（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00439630 @0x00439630 |
| `0x00439710` | `FUN_00439710` | inferred.locality | 地址相邻于 FUN_00439630（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00439630 @0x00439630 |
| `0x00439760` | `FUN_00439760` | inferred.locality | 地址相邻于 operator!=（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = operator!= @0x00439830 |
| `0x00439790` | `FUN_00439790` | inferred.locality | 地址相邻于 operator!=（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = operator!= @0x00439830 |
| `0x004397c0` | `FUN_004397c0` | inferred.locality | 地址相邻于 operator!=（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = operator!= @0x00439830 |
| `0x00439830` | `operator!=` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = operator!= |
| `0x00439870` | `FUN_00439870` | inferred.locality | 地址相邻于 operator!=（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = operator!= @0x00439830 |
| `0x00439890` | `operator!=<>` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004398d0` | `FUN_004398d0` | inferred.locality | 地址相邻于 operator!=&lt;&gt;（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = operator!=&lt;&gt; @0x00439890 |
| `0x00439900` | `FUN_00439900` | inferred.locality | 地址相邻于 operator!=&lt;&gt;（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = operator!=&lt;&gt; @0x00439890 |
| `0x00439930` | `FUN_00439930` | inferred.locality | 地址相邻于 operator!=&lt;&gt;（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = operator!=&lt;&gt; @0x00439890 |
| `0x00439960` | `FUN_00439960` | inferred.locality | 地址相邻于 operator!=&lt;&gt;（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = operator!=&lt;&gt; @0x00439890 |
| `0x00439990` | `FUN_00439990` | inferred.locality | 地址相邻于 operator!=&lt;&gt;（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = operator!=&lt;&gt; @0x00439890 |
| `0x004399c0` | `FUN_004399c0` | inferred.locality | 地址相邻于 operator!=&lt;&gt;（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = operator!=&lt;&gt; @0x00439890 |
| `0x004399f0` | `FUN_004399f0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 146B，2 处调用 |
| `0x00439a20` | `FUN_00439a20` | stub.forward | 单跳转发到 FUN_00439a20 | [观察] 唯一调用，1 个实参 |
| `0x00439a40` | `FUN_00439a40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 143B，2 处调用 |
| `0x00439a60` | `FUN_00439a60` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 134B，2 处调用 |
| `0x00439a80` | `FUN_00439a80` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 144B，2 处调用 |
| `0x00439aa0` | `FUN_00439aa0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 144B，2 处调用 |
| `0x00439ac0` | `FUN_00439ac0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 236B，4 处调用 |
| `0x00439b00` | `FUN_00439b00` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 236B，4 处调用 |
| `0x00439b40` | `FUN_00439b40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 236B，4 处调用 |
| `0x00439b80` | `FUN_00439b80` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439bc0` | `FUN_00439bc0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439c00` | `FUN_00439c00` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439c40` | `FUN_00439c40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439c80` | `FUN_00439c80` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439cc0` | `FUN_00439cc0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439d00` | `FUN_00439d00` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439d40` | `FUN_00439d40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 119B，2 处调用 |
| `0x00439d60` | `FUN_00439d60` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439da0` | `FUN_00439da0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439de0` | `FUN_00439de0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439e20` | `FUN_00439e20` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439e60` | `FUN_00439e60` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439ea0` | `FUN_00439ea0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439ee0` | `FUN_00439ee0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439f20` | `FUN_00439f20` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439f60` | `FUN_00439f60` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439fa0` | `FUN_00439fa0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00439fe0` | `FUN_00439fe0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x0043a020` | `FUN_0043a020` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x0043a060` | `FUN_0043a060` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x0043a0a0` | `FUN_0043a0a0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x0043a0e0` | `FUN_0043a0e0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x0043a120` | `FUN_0043a120` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 261B，4 处调用 |
| `0x0043a160` | `FUN_0043a160` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x0043a1a0` | `FUN_0043a1a0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x0043a1e0` | `FUN_0043a1e0` | inferred.locality | 地址相邻于 FUN_0043a360（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043a360 @0x0043a360 |
| `0x0043a220` | `FUN_0043a220` | inferred.locality | 地址相邻于 FUN_0043a360（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043a360 @0x0043a360 |
| `0x0043a260` | `FUN_0043a260` | inferred.locality | 地址相邻于 FUN_0043a360（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043a360 @0x0043a360 |
| `0x0043a2a0` | `FUN_0043a2a0` | inferred.locality | 地址相邻于 FUN_0043a360（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043a360 @0x0043a360 |
| `0x0043a2e0` | `FUN_0043a2e0` | inferred.locality | 地址相邻于 FUN_0043a360（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043a360 @0x0043a360 |
| `0x0043a320` | `FUN_0043a320` | inferred.locality | 地址相邻于 FUN_0043a360（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043a360 @0x0043a360 |
| `0x0043a360` | `FUN_0043a360` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043a3c0` | `FUN_0043a3c0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043a3f0` | `FUN_0043a3f0` | inferred.locality | 地址相邻于 FUN_0043a3c0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043a3c0 @0x0043a3c0 |
| `0x0043a430` | `FUN_0043a430` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043a480` | `FUN_0043a480` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043a4d0` | `FUN_0043a4d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043a520` | `FUN_0043a520` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043a570` | `FUN_0043a570` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 328B |
| `0x0043a5a0` | `FUN_0043a5a0` | inferred.locality | 地址相邻于 FUN_0043a520（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043a520 @0x0043a520 |
| `0x0043a5d0` | `FUN_0043a5d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 285B |
| `0x0043a600` | `FUN_0043a600` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043a650` | `FUN_0043a650` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043a6a0` | `FUN_0043a6a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043a6f0` | `FUN_0043a6f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043a740` | `FUN_0043a740` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043a790` | `FUN_0043a790` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043a7d0` | `FUN_0043a7d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043a820` | `FUN_0043a820` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043a880` | `FUN_0043a880` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043a8d0` | `FUN_0043a8d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043a920` | `FUN_0043a920` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 300B |
| `0x0043a950` | `FUN_0043a950` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 300B |
| `0x0043a980` | `FUN_0043a980` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0043a9d0` | `FUN_0043a9d0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0043aa20` | `FUN_0043aa20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043aa60` | `FUN_0043aa60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043aaa0` | `FUN_0043aaa0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043aaf0` | `FUN_0043aaf0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043ab40` | `FUN_0043ab40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043ab90` | `FUN_0043ab90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043abe0` | `FUN_0043abe0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043ac30` | `FUN_0043ac30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043ac80` | `FUN_0043ac80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 266B |
| `0x0043acc0` | `FUN_0043acc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 203B |
| `0x0043acf0` | `FUN_0043acf0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043ad50` | `FUN_0043ad50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043ada0` | `FUN_0043ada0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043adf0` | `FUN_0043adf0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043ae40` | `FUN_0043ae40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043ae90` | `FUN_0043ae90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 282B |
| `0x0043aec0` | `FUN_0043aec0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0043af10` | `FUN_0043af10` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0043af60` | `FUN_0043af60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043afa0` | `FUN_0043afa0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043aff0` | `FUN_0043aff0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b040` | `FUN_0043b040` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0043b090` | `FUN_0043b090` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b0e0` | `FUN_0043b0e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b130` | `FUN_0043b130` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b180` | `FUN_0043b180` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b1d0` | `FUN_0043b1d0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0043b220` | `FUN_0043b220` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b270` | `FUN_0043b270` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b2c0` | `FUN_0043b2c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b310` | `FUN_0043b310` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0043b360` | `FUN_0043b360` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0043b3b0` | `FUN_0043b3b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b400` | `FUN_0043b400` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b450` | `FUN_0043b450` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b4a0` | `FUN_0043b4a0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0043b4f0` | `FUN_0043b4f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b540` | `FUN_0043b540` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b590` | `FUN_0043b590` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b5e0` | `FUN_0043b5e0` | inferred.locality | 地址相邻于 FUN_0043b590（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043b590 @0x0043b590 |
| `0x0043b670` | `FUN_0043b670` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043b6e0` | `FUN_0043b6e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b720` | `FUN_0043b720` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b770` | `FUN_0043b770` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043b7b0` | `FUN_0043b7b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 73B |
| `0x0043b7c0` | `FUN_0043b7c0` | inferred.locality | 地址相邻于 FUN_0043b7e0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043b7e0 @0x0043b7e0 |
| `0x0043b7e0` | `FUN_0043b7e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043b840` | `FUN_0043b840` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043b8a0` | `FUN_0043b8a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043b8d0` | `FUN_0043b8d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043b900` | `FUN_0043b900` | inferred.locality | 地址相邻于 FUN_0043b8d0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043b8d0 @0x0043b8d0 |
| `0x0043b940` | `FUN_0043b940` | inferred.locality | 地址相邻于 FUN_0043b8d0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043b8d0 @0x0043b8d0 |
| `0x0043b9c0` | `FUN_0043b9c0` | inferred.locality | 地址相邻于 FUN_0043ba40（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043ba40 @0x0043ba40 |
| `0x0043ba40` | `FUN_0043ba40` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x0043bb00` | `FUN_0043bb00` | inferred.locality | 地址相邻于 FUN_0043ba40（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043ba40 @0x0043ba40 |
| `0x0043bb20` | `FUN_0043bb20` | inferred.locality | 地址相邻于 FUN_0043bb40（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043bb40 @0x0043bb40 |
| `0x0043bb40` | `FUN_0043bb40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043bba0` | `FUN_0043bba0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043bc00` | `FUN_0043bc00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043bc60` | `FUN_0043bc60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043bcc0` | `FUN_0043bcc0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043bd20` | `FUN_0043bd20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043bd80` | `FUN_0043bd80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043bde0` | `FUN_0043bde0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043be40` | `FUN_0043be40` | inferred.locality | 地址相邻于 FUN_0043bde0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043bde0 @0x0043bde0 |
| `0x0043be60` | `FUN_0043be60` | inferred.locality | 地址相邻于 FUN_0043bde0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043bde0 @0x0043bde0 |
| `0x0043be80` | `FUN_0043be80` | inferred.locality | 地址相邻于 FUN_0043bde0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043bde0 @0x0043bde0 |
| `0x0043bea0` | `FUN_0043bea0` | inferred.locality | 地址相邻于 FUN_0043bde0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043bde0 @0x0043bde0 |
| `0x0043bec0` | `FUN_0043bec0` | inferred.locality | 地址相邻于 FUN_0043bde0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043bde0 @0x0043bde0 |
| `0x0043bee0` | `FUN_0043bee0` | inferred.locality | 地址相邻于 FUN_0043bde0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043bde0 @0x0043bde0 |
| `0x0043bf00` | `FUN_0043bf00` | inferred.locality | 地址相邻于 FUN_0043c000（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043c000 @0x0043c000 |
| `0x0043bf20` | `FUN_0043bf20` | inferred.locality | 地址相邻于 FUN_0043c000（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043c000 @0x0043c000 |
| `0x0043bf40` | `FUN_0043bf40` | inferred.locality | 地址相邻于 FUN_0043c000（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043c000 @0x0043c000 |
| `0x0043bf60` | `FUN_0043bf60` | inferred.locality | 地址相邻于 FUN_0043c000（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043c000 @0x0043c000 |
| `0x0043bf80` | `FUN_0043bf80` | inferred.locality | 地址相邻于 FUN_0043c000（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043c000 @0x0043c000 |
| `0x0043c000` | `FUN_0043c000` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043c060` | `FUN_0043c060` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043c0c0` | `FUN_0043c0c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043c100` | `FUN_0043c100` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043c150` | `FUN_0043c150` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043c1a0` | `FUN_0043c1a0` | inferred.locality | 地址相邻于 FUN_0043c150（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043c150 @0x0043c150 |
| `0x0043c220` | `FUN_0043c220` | inferred.locality | 地址相邻于 FUN_0043c150（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043c150 @0x0043c150 |
| `0x0043c2a0` | `FUN_0043c2a0` | inferred.locality | 地址相邻于 FUN_0043c3a0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043c3a0 @0x0043c3a0 |
| `0x0043c320` | `FUN_0043c320` | inferred.locality | 地址相邻于 FUN_0043c3a0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043c3a0 @0x0043c3a0 |
| `0x0043c3a0` | `FUN_0043c3a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043c3f0` | `FUN_0043c3f0` | inferred.locality | 地址相邻于 FUN_0043c3a0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043c3a0 @0x0043c3a0 |
| `0x0043c480` | `FUN_0043c480` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043c4e0` | `FUN_0043c4e0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043c540` | `FUN_0043c540` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043c5a0` | `FUN_0043c5a0` | inferred.locality | 地址相邻于 FUN_0043c540（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043c540 @0x0043c540 |
| `0x0043c620` | `FUN_0043c620` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043c680` | `FUN_0043c680` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043c6e0` | `FUN_0043c6e0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043c740` | `FUN_0043c740` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043c780` | `FUN_0043c780` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043c7d0` | `FUN_0043c7d0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043c820` | `FUN_0043c820` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043c870` | `FUN_0043c870` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043c8c0` | `FUN_0043c8c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043c920` | `FUN_0043c920` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043c980` | `FUN_0043c980` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043c9e0` | `FUN_0043c9e0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043ca40` | `FUN_0043ca40` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043caa0` | `FUN_0043caa0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043cb00` | `FUN_0043cb00` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043cb60` | `FUN_0043cb60` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x0043cc20` | `FUN_0043cc20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043cc80` | `FUN_0043cc80` | inferred.locality | 地址相邻于 FUN_0043cc20（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043cc20 @0x0043cc20 |
| `0x0043cd00` | `FUN_0043cd00` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043cdb0` | `FUN_0043cdb0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043ce60` | `FUN_0043ce60` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043cf10` | `FUN_0043cf10` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043cf70` | `FUN_0043cf70` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043cfd0` | `FUN_0043cfd0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043d030` | `FUN_0043d030` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043d090` | `FUN_0043d090` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043d0f0` | `FUN_0043d0f0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043d150` | `FUN_0043d150` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043d1b0` | `FUN_0043d1b0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043d210` | `FUN_0043d210` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043d270` | `FUN_0043d270` | inferred.locality | 地址相邻于 FUN_0043d210（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043d210 @0x0043d210 |
| `0x0043d290` | `FUN_0043d290` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 253B |
| `0x0043d2d0` | `Append` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Append |
| `0x0043d300` | `FUN_0043d300` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043d350` | `FUN_0043d350` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0043d3e0` | `FUN_0043d3e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0043d430` | `FUN_0043d430` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043d470` | `FUN_0043d470` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0043d590` | `FUN_0043d590` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0043d690` | `FUN_0043d690` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0043d6e0` | `FUN_0043d6e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0043d730` | `FUN_0043d730` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0043d7b0` | `FUN_0043d7b0` | inferred.locality | 地址相邻于 FUN_0043d730（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043d730 @0x0043d730 |
| `0x0043d7e0` | `FUN_0043d7e0` | inferred.locality | 地址相邻于 _Copy_construct_from&lt;__ExceptionPtr&gt;（类别 std.exception），推断同 | [推断] 最近已分类邻居 = _Copy_construct_from&lt;__ExceptionPtr&gt; @0x0043d830 |
| `0x0043d830` | `_Copy_construct_from<__ExceptionPtr>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0043d870` | `FUN_0043d870` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0043d8e0` | `FUN_0043d8e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043d940` | `FUN_0043d940` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043d9a0` | `FUN_0043d9a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043d9f0` | `FUN_0043d9f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043da40` | `FUN_0043da40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043da90` | `FUN_0043da90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043db20` | `FUN_0043db20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043dbb0` | `FUN_0043dbb0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043dc40` | `FUN_0043dc40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043dcd0` | `FUN_0043dcd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043de31` | `Catch_All@0043de31` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043de60` | `FUN_0043de60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043deb0` | `FUN_0043deb0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043e017` | `Catch_All@0043e017` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043e046` | `FUN_0043e046` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043e090` | `FUN_0043e090` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043e1f6` | `Catch_All@0043e1f6` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043e225` | `FUN_0043e225` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043e270` | `FUN_0043e270` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043e3d1` | `Catch_All@0043e3d1` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043e400` | `FUN_0043e400` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043e450` | `_Enable_shared_from_this<__ExceptionPt` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043e480` | `_Enable_shared_from_this<__ExceptionPt` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043e4b0` | `FUN_0043e4b0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043e4f0` | `FUN_0043e4f0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043e570` | `FUN_0043e570` | stub.forward | 单跳转发到 FUN_0043e570 | [观察] 唯一调用，3 个实参 |
| `0x0043e5a0` | `FUN_0043e5a0` | inferred.locality | 地址相邻于 FUN_0043e5e0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043e5e0 @0x0043e5e0 |
| `0x0043e5e0` | `FUN_0043e5e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043e600` | `FUN_0043e600` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043e620` | `FUN_0043e620` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043e640` | `FUN_0043e640` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043e660` | `FUN_0043e660` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043e680` | `FUN_0043e680` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043e6d0` | `FUN_0043e6d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043e750` | `FUN_0043e750` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0043e7f0` | `FUN_0043e7f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043e850` | `FUN_0043e850` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043e8b0` | `_Get_size_of_n<8>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Get_size_of_n&lt;8&gt; |
| `0x0043e8e0` | `FUN_0043e8e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 188B |
| `0x0043e910` | `FUN_0043e910` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 188B |
| `0x0043e940` | `FUN_0043e940` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 188B |
| `0x0043e970` | `FUN_0043e970` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 192B |
| `0x0043e9a0` | `FUN_0043e9a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 188B |
| `0x0043e9d0` | `FUN_0043e9d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 192B |
| `0x0043ea00` | `FUN_0043ea00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 192B |
| `0x0043ea30` | `FUN_0043ea30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 188B |
| `0x0043ea60` | `FUN_0043ea60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 188B |
| `0x0043ea90` | `FUN_0043ea90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 118B |
| `0x0043eab0` | `FUN_0043eab0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 122B |
| `0x0043ead0` | `FUN_0043ead0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043ec00` | `FUN_0043ec00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043ee90` | `FUN_0043ee90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043f275` | `Catch_All@0043f275` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043f290` | `FUN_0043f290` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043f2e0` | `FUN_0043f2e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0043f549` | `Catch_All@0043f549` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043f574` | `FUN_0043f574` | stub.forward | 单跳转发到 FUN_0043f574 | [观察] 唯一调用，0 个实参 |
| `0x0043f590` | `FUN_0043f590` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0043f640` | `FUN_0043f640` | inferred.locality | 地址相邻于 FUN_0043f590（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0043f590 @0x0043f590 |
| `0x0043f6b0` | `FUN_0043f6b0` | inferred.locality | 地址相邻于 _Move_construct_from&lt;__ExceptionPtr&gt;（类别 std.exception），推断同 | [推断] 最近已分类邻居 = _Move_construct_from&lt;__ExceptionPtr&gt; @0x0043f750 |
| `0x0043f750` | `_Move_construct_from<__ExceptionPtr>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0043f790` | `FUN_0043f790` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043f8d0` | `FUN_0043f8d0` | stub.forward | 单跳转发到 FUN_0043f8d0 | [观察] 唯一调用，2 个实参 |
| `0x0043f900` | `_Set_ptr_rep_and_enable_shared<__Excep` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0043f930` | `_Set_ptr_rep_and_enable_shared<__Excep` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0043f960` | `FUN_0043f960` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043f9ed` | `Catch_All@0043f9ed` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0043fa24` | `FUN_0043fa24` | stub.forward | 单跳转发到 FUN_0043fa24 | [观察] 唯一调用，0 个实参 |
| `0x0043fa50` | `FUN_0043fa50` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043fadd` | `Catch_All@0043fadd` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0043fb14` | `FUN_0043fb14` | stub.forward | 单跳转发到 FUN_0043fb14 | [观察] 唯一调用，0 个实参 |
| `0x0043fb40` | `FUN_0043fb40` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043fbcd` | `Catch_All@0043fbcd` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0043fc04` | `FUN_0043fc04` | stub.forward | 单跳转发到 FUN_0043fc04 | [观察] 唯一调用，0 个实参 |
| `0x0043fc30` | `FUN_0043fc30` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043fcbd` | `Catch_All@0043fcbd` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0043fcf4` | `FUN_0043fcf4` | stub.forward | 单跳转发到 FUN_0043fcf4 | [观察] 唯一调用，0 个实参 |
| `0x0043fd20` | `FUN_0043fd20` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043fdad` | `Catch_All@0043fdad` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043fde4` | `FUN_0043fde4` | stub.forward | 单跳转发到 FUN_0043fde4 | [观察] 唯一调用，0 个实参 |
| `0x0043fe10` | `FUN_0043fe10` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043fe9d` | `Catch_All@0043fe9d` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0043fed4` | `FUN_0043fed4` | stub.forward | 单跳转发到 FUN_0043fed4 | [观察] 唯一调用，0 个实参 |
| `0x0043ff00` | `FUN_0043ff00` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0043ff8d` | `Catch_All@0043ff8d` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0043ffc4` | `FUN_0043ffc4` | stub.forward | 单跳转发到 FUN_0043ffc4 | [观察] 唯一调用，0 个实参 |
| `0x0043fff0` | `FUN_0043fff0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |

#### 段 `0x00440000`–`0x0044ffff` — 679 个函数

| 地址 | 名称 | 类别 | 职责 | 证据 |
|---|---|---|---|---|
| `0x0044008f` | `Catch_All@0044008f` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004400aa` | `FUN_004400aa` | stub.forward | 单跳转发到 FUN_004400aa | [观察] 唯一调用，0 个实参 |
| `0x004400d0` | `FUN_004400d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004401b0` | `FUN_004401b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x00440200` | `FUN_00440200` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004402e0` | `FUN_004402e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004403c0` | `FUN_004403c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004404a0` | `FUN_004404a0` | inferred.locality | 地址相邻于 FUN_004403c0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004403c0 @0x004403c0 |
| `0x004404c0` | `_Find_unchecked<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Find_unchecked&lt;&gt; |
| `0x004404f0` | `_Copy_construct_from<__ExceptionPtr>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00440530` | `FUN_00440530` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x00440560` | `FUN_00440560` | inferred.locality | 地址相邻于 _Copy_construct_from&lt;__ExceptionPtr&gt;（类别 std.exception），推断同 | [推断] 最近已分类邻居 = _Copy_construct_from&lt;__ExceptionPtr&gt; @0x004404f0 |
| `0x004405a0` | `FUN_004405a0` | inferred.locality | 地址相邻于 _Copy_construct_from&lt;__ExceptionPtr&gt;（类别 std.exception），推断同 | [推断] 最近已分类邻居 = _Copy_construct_from&lt;__ExceptionPtr&gt; @0x004404f0 |
| `0x00440630` | `FUN_00440630` | inferred.locality | 地址相邻于 FUN_00440770（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00440770 @0x00440770 |
| `0x004406c0` | `FUN_004406c0` | inferred.locality | 地址相邻于 FUN_00440770（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00440770 @0x00440770 |
| `0x00440750` | `FUN_00440750` | inferred.locality | 地址相邻于 FUN_00440770（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00440770 @0x00440770 |
| `0x00440770` | `FUN_00440770` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004407a0` | `FUN_004407a0` | inferred.locality | 地址相邻于 FUN_00440770（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00440770 @0x00440770 |
| `0x004407c0` | `FUN_004407c0` | stub.forward | 单跳转发到 FUN_004407c0 | [观察] 唯一调用，2 个实参 |
| `0x004407e0` | `FUN_004407e0` | stub.forward | 单跳转发到 FUN_004407e0 | [观察] 唯一调用，2 个实参 |
| `0x00440800` | `FUN_00440800` | inferred.locality | 地址相邻于 FUN_00440770（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00440770 @0x00440770 |
| `0x00440840` | `FUN_00440840` | inferred.locality | 地址相邻于 FUN_00440770（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00440770 @0x00440770 |
| `0x00440860` | `FUN_00440860` | inferred.locality | 地址相邻于 FUN_00440770（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00440770 @0x00440770 |
| `0x00440880` | `FUN_00440880` | inferred.locality | 地址相邻于 FUN_004409e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004409e0 @0x004409e0 |
| `0x004408a0` | `FUN_004408a0` | inferred.locality | 地址相邻于 FUN_004409e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004409e0 @0x004409e0 |
| `0x004408e0` | `FUN_004408e0` | inferred.locality | 地址相邻于 FUN_004409e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004409e0 @0x004409e0 |
| `0x00440900` | `FUN_00440900` | inferred.locality | 地址相邻于 FUN_004409e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004409e0 @0x004409e0 |
| `0x00440960` | `FUN_00440960` | inferred.locality | 地址相邻于 FUN_004409e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004409e0 @0x004409e0 |
| `0x004409e0` | `FUN_004409e0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00440ac0` | `FUN_00440ac0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00440ba0` | `FUN_00440ba0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440bc0` | `FUN_00440bc0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440be0` | `FUN_00440be0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440c00` | `FUN_00440c00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440c20` | `FUN_00440c20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440c40` | `FUN_00440c40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440c60` | `FUN_00440c60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440c80` | `FUN_00440c80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440ca0` | `FUN_00440ca0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440cc0` | `FUN_00440cc0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440ce0` | `FUN_00440ce0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440d00` | `FUN_00440d00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440d20` | `FUN_00440d20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440d40` | `FUN_00440d40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440d60` | `FUN_00440d60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440d80` | `FUN_00440d80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00440e60` | `FUN_00440e60` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00440f30` | `FUN_00440f30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00441010` | `FUN_00441010` | inferred.locality | 地址相邻于 FUN_00440f30（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00440f30 @0x00440f30 |
| `0x00441030` | `FUN_00441030` | inferred.locality | 地址相邻于 FUN_00440f30（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00440f30 @0x00440f30 |
| `0x00441050` | `FUN_00441050` | inferred.locality | 地址相邻于 FUN_00440f30（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00440f30 @0x00440f30 |
| `0x00441070` | `FUN_00441070` | inferred.locality | 地址相邻于 FUN_00440f30（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00440f30 @0x00440f30 |
| `0x00441090` | `FUN_00441090` | inferred.locality | 地址相邻于 FUN_00440f30（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00440f30 @0x00440f30 |
| `0x004410b0` | `FUN_004410b0` | inferred.locality | 地址相邻于 FUN_00440f30（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00440f30 @0x00440f30 |
| `0x004410d0` | `FUN_004410d0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 154B，2 处调用 |
| `0x004410f0` | `FUN_004410f0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 154B，2 处调用 |
| `0x00441110` | `FUN_00441110` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 204B，3 处调用 |
| `0x00441130` | `FUN_00441130` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 204B，3 处调用 |
| `0x00441150` | `FUN_00441150` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 167B，2 处调用 |
| `0x00441170` | `FUN_00441170` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 204B，3 处调用 |
| `0x00441190` | `FUN_00441190` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 190B，3 处调用 |
| `0x004411b0` | `FUN_004411b0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 190B，3 处调用 |
| `0x004411d0` | `FUN_004411d0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 190B，3 处调用 |
| `0x004411f0` | `FUN_004411f0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 203B，3 处调用 |
| `0x00441210` | `FUN_00441210` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 183B，2 处调用 |
| `0x00441230` | `FUN_00441230` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 183B，2 处调用 |
| `0x00441250` | `FUN_00441250` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 183B，2 处调用 |
| `0x00441270` | `FUN_00441270` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 183B，2 处调用 |
| `0x00441290` | `FUN_00441290` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 183B，2 处调用 |
| `0x004412b0` | `FUN_004412b0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 183B，2 处调用 |
| `0x004412d0` | `FUN_004412d0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 183B，2 处调用 |
| `0x004412f0` | `FUN_004412f0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 233B，3 处调用 |
| `0x00441310` | `FUN_00441310` | inferred.locality | 地址相邻于 FUN_004413d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004413d0 @0x004413d0 |
| `0x00441330` | `FUN_00441330` | inferred.locality | 地址相邻于 FUN_004413d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004413d0 @0x004413d0 |
| `0x00441350` | `FUN_00441350` | inferred.locality | 地址相邻于 FUN_004413d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004413d0 @0x004413d0 |
| `0x00441370` | `FUN_00441370` | inferred.locality | 地址相邻于 FUN_004413d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004413d0 @0x004413d0 |
| `0x00441390` | `FUN_00441390` | inferred.locality | 地址相邻于 FUN_004413d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004413d0 @0x004413d0 |
| `0x004413b0` | `FUN_004413b0` | inferred.locality | 地址相邻于 FUN_004413d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004413d0 @0x004413d0 |
| `0x004413d0` | `FUN_004413d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004413f0` | `FUN_004413f0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00441400` | `FUN_00441400` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00441420` | `FUN_00441420` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00441430` | `FUN_00441430` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00441450` | `FUN_00441450` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00441460` | `FUN_00441460` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00441480` | `FUN_00441480` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00441490` | `FUN_00441490` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004414b0` | `FUN_004414b0` | inferred.locality | 地址相邻于 FUN_00441490（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00441490 @0x00441490 |
| `0x004414c0` | `FUN_004414c0` | inferred.locality | 地址相邻于 FUN_00441490（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00441490 @0x00441490 |
| `0x004414e0` | `FUN_004414e0` | inferred.locality | 地址相邻于 FUN_00441490（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00441490 @0x00441490 |
| `0x00441500` | `FUN_00441500` | inferred.locality | 地址相邻于 FUN_00441490（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00441490 @0x00441490 |
| `0x00441520` | `FUN_00441520` | inferred.locality | 地址相邻于 FUN_00441490（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00441490 @0x00441490 |
| `0x00441540` | `FUN_00441540` | inferred.locality | 地址相邻于 FUN_00441490（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00441490 @0x00441490 |
| `0x00441560` | `FUN_00441560` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 162B，3 处调用 |
| `0x00441580` | `FUN_00441580` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 162B，3 处调用 |
| `0x004415a0` | `FUN_004415a0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 162B，3 处调用 |
| `0x004415c0` | `FUN_004415c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x004415d0` | `FUN_004415d0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x004415e0` | `FUN_004415e0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441600` | `FUN_00441600` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 155B，2 处调用 |
| `0x00441620` | `FUN_00441620` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x00441630` | `FUN_00441630` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441650` | `FUN_00441650` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x00441660` | `FUN_00441660` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 155B，2 处调用 |
| `0x00441680` | `FUN_00441680` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x004416a0` | `FUN_004416a0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 105B，2 处调用 |
| `0x004416b0` | `FUN_004416b0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 161B，2 处调用 |
| `0x004416d0` | `FUN_004416d0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 127B，2 处调用 |
| `0x004416e0` | `FUN_004416e0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 154B，2 处调用 |
| `0x00441700` | `FUN_00441700` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x00441710` | `FUN_00441710` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441730` | `FUN_00441730` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x00441740` | `FUN_00441740` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441760` | `FUN_00441760` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x00441770` | `FUN_00441770` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441790` | `FUN_00441790` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x004417a0` | `FUN_004417a0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 155B，2 处调用 |
| `0x004417c0` | `FUN_004417c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x004417e0` | `FUN_004417e0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x004417f0` | `FUN_004417f0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441810` | `FUN_00441810` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 155B，2 处调用 |
| `0x00441830` | `FUN_00441830` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441850` | `FUN_00441850` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x00441860` | `FUN_00441860` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441880` | `FUN_00441880` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 155B，2 处调用 |
| `0x004418a0` | `FUN_004418a0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x004418c0` | `FUN_004418c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x004418d0` | `FUN_004418d0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x004418f0` | `FUN_004418f0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 155B，2 处调用 |
| `0x00441910` | `FUN_00441910` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441930` | `FUN_00441930` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x00441940` | `FUN_00441940` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441960` | `FUN_00441960` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441980` | `FUN_00441980` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x00441990` | `FUN_00441990` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x004419b0` | `FUN_004419b0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x004419d0` | `FUN_004419d0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x004419e0` | `FUN_004419e0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441a00` | `FUN_00441a00` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 155B，2 处调用 |
| `0x00441a20` | `FUN_00441a20` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441a40` | `FUN_00441a40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x00441a50` | `FUN_00441a50` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441a70` | `FUN_00441a70` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 155B，2 处调用 |
| `0x00441a90` | `FUN_00441a90` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441ab0` | `FUN_00441ab0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 129B，2 处调用 |
| `0x00441ac0` | `FUN_00441ac0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 156B，2 处调用 |
| `0x00441ae0` | `FUN_00441ae0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441b00` | `FUN_00441b00` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441b20` | `FUN_00441b20` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441b40` | `FUN_00441b40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441b60` | `FUN_00441b60` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441b80` | `FUN_00441b80` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441ba0` | `FUN_00441ba0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441bc0` | `FUN_00441bc0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441be0` | `FUN_00441be0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441c00` | `FUN_00441c00` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441c20` | `FUN_00441c20` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441c40` | `FUN_00441c40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441c60` | `FUN_00441c60` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441c80` | `FUN_00441c80` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 218B，3 处调用 |
| `0x00441ca0` | `FUN_00441ca0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 135B，2 处调用 |
| `0x00441cb0` | `FUN_00441cb0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441cd0` | `FUN_00441cd0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441cf0` | `FUN_00441cf0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441d10` | `FUN_00441d10` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441d30` | `FUN_00441d30` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 127B，2 处调用 |
| `0x00441d40` | `FUN_00441d40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441d60` | `FUN_00441d60` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441d80` | `FUN_00441d80` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441da0` | `FUN_00441da0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 242B，3 处调用 |
| `0x00441dc0` | `FUN_00441dc0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441de0` | `FUN_00441de0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 192B，3 处调用 |
| `0x00441e00` | `FUN_00441e00` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 128B，2 处调用 |
| `0x00441e10` | `FUN_00441e10` | inferred.locality | 地址相邻于 FUN_00441ee0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00441ee0 @0x00441ee0 |
| `0x00441e30` | `FUN_00441e30` | inferred.locality | 地址相邻于 FUN_00441ee0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00441ee0 @0x00441ee0 |
| `0x00441e50` | `FUN_00441e50` | inferred.locality | 地址相邻于 FUN_00441ee0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00441ee0 @0x00441ee0 |
| `0x00441e70` | `FUN_00441e70` | inferred.locality | 地址相邻于 FUN_00441ee0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00441ee0 @0x00441ee0 |
| `0x00441e90` | `FUN_00441e90` | inferred.locality | 地址相邻于 FUN_00441ee0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00441ee0 @0x00441ee0 |
| `0x00441eb0` | `FUN_00441eb0` | inferred.locality | 地址相邻于 FUN_00441ee0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00441ee0 @0x00441ee0 |
| `0x00441ee0` | `FUN_00441ee0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00441fb0` | `FUN_00441fb0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00442020` | `FUN_00442020` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004420b0` | `iter_swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004420d0` | `FUN_004420d0` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x004420b0 |
| `0x00442100` | `FUN_00442100` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x004420b0 |
| `0x00442120` | `FUN_00442120` | inferred.locality | 地址相邻于 FUN_00442140（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00442140 @0x00442140 |
| `0x00442140` | `FUN_00442140` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004421c0` | `iter_swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004421e0` | `iter_swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00442200` | `iter_swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00442220` | `FUN_00442220` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442200 |
| `0x00442240` | `FUN_00442240` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442260 |
| `0x00442260` | `iter_swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00442280` | `FUN_00442280` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442260 |
| `0x004422b0` | `FUN_004422b0` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442260 |
| `0x004422e0` | `FUN_004422e0` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442260 |
| `0x00442310` | `FUN_00442310` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442260 |
| `0x00442340` | `FUN_00442340` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x004423f0 |
| `0x00442370` | `FUN_00442370` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x004423f0 |
| `0x004423a0` | `FUN_004423a0` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x004423f0 |
| `0x004423d0` | `FUN_004423d0` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x004423f0 |
| `0x004423f0` | `iter_swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00442410` | `FUN_00442410` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x004423f0 |
| `0x00442430` | `FUN_00442430` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x004423f0 |
| `0x00442450` | `FUN_00442450` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x004423f0 |
| `0x00442470` | `FUN_00442470` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x004424b0 |
| `0x00442490` | `FUN_00442490` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x004424b0 |
| `0x004424b0` | `iter_swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004424d0` | `FUN_004424d0` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x004424b0 |
| `0x004424f0` | `FUN_004424f0` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442510 |
| `0x00442510` | `iter_swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00442530` | `FUN_00442530` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442510 |
| `0x00442560` | `FUN_00442560` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00442580` | `FUN_00442580` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004425a0` | `FUN_004425a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004425c0` | `FUN_004425c0` | inferred.locality | 地址相邻于 FUN_004425a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004425a0 @0x004425a0 |
| `0x004425e0` | `FUN_004425e0` | inferred.locality | 地址相邻于 FUN_004425a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004425a0 @0x004425a0 |
| `0x00442600` | `FUN_00442600` | inferred.locality | 地址相邻于 FUN_004425a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004425a0 @0x004425a0 |
| `0x00442620` | `FUN_00442620` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442660 |
| `0x00442640` | `FUN_00442640` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442660 |
| `0x00442660` | `iter_swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00442680` | `FUN_00442680` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442660 |
| `0x004426a0` | `FUN_004426a0` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442660 |
| `0x004426c0` | `FUN_004426c0` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442700 |
| `0x004426e0` | `FUN_004426e0` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442700 |
| `0x00442700` | `iter_swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00442720` | `FUN_00442720` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442700 |
| `0x00442740` | `FUN_00442740` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442700 |
| `0x00442760` | `FUN_00442760` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442700 |
| `0x00442780` | `FUN_00442780` | inferred.locality | 地址相邻于 iter_swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = iter_swap&lt;&gt; @0x00442700 |
| `0x004427a0` | `FUN_004427a0` | inferred.locality | 地址相邻于 FUN_00442820（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00442820 @0x00442820 |
| `0x004427c0` | `FUN_004427c0` | inferred.locality | 地址相邻于 FUN_00442820（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00442820 @0x00442820 |
| `0x004427e0` | `FUN_004427e0` | inferred.locality | 地址相邻于 FUN_00442820（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00442820 @0x00442820 |
| `0x00442800` | `FUN_00442800` | inferred.locality | 地址相邻于 FUN_00442820（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00442820 @0x00442820 |
| `0x00442820` | `FUN_00442820` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00442870` | `FUN_00442870` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004428b0` | `FUN_004428b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004428f0` | `FUN_004428f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00442930` | `FUN_00442930` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00442970` | `FUN_00442970` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004429b0` | `FUN_004429b0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004429f0` | `FUN_004429f0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00442a30` | `FUN_00442a30` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00442a70` | `FUN_00442a70` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00442ab0` | `FUN_00442ab0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00442c30` | `FUN_00442c30` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00442dc0` | `FUN_00442dc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00442f50` | `FUN_00442f50` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004430e0` | `FUN_004430e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00443210` | `FUN_00443210` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00443240` | `FUN_00443240` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00443320` | `FUN_00443320` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004434a0` | `FUN_004434a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00443620` | `FUN_00443620` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004437a0` | `FUN_004437a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00443920` | `FUN_00443920` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00443aa0` | `FUN_00443aa0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00443c20` | `FUN_00443c20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00443da0` | `FUN_00443da0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00443f20` | `FUN_00443f20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004440a0` | `FUN_004440a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00444220` | `FUN_00444220` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004443a0` | `FUN_004443a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004444c0` | `FUN_004444c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004445e0` | `FUN_004445e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00444710` | `FUN_00444710` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00444840` | `FUN_00444840` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00444870` | `FUN_00444870` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004448b0` | `FUN_004448b0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004448e0` | `FUN_004448e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004449b0` | `FUN_004449b0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004449e0` | `FUN_004449e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00444b30` | `FUN_00444b30` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00444b60` | `FUN_00444b60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00444cb0` | `FUN_00444cb0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00444ce0` | `FUN_00444ce0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00444db0` | `FUN_00444db0` | inferred.locality | 地址相邻于 FUN_00444ce0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00444ce0 @0x00444ce0 |
| `0x00444df0` | `FUN_00444df0` | inferred.locality | 地址相邻于 FUN_00444e40（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00444e40 @0x00444e40 |
| `0x00444e40` | `FUN_00444e40` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00444e80` | `FUN_00444e80` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00444ec0` | `FUN_00444ec0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00444f00` | `FUN_00444f00` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00444f40` | `FUN_00444f40` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00444f80` | `FUN_00444f80` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00444fc0` | `FUN_00444fc0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00445000` | `FUN_00445000` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00445040` | `FUN_00445040` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00445080` | `FUN_00445080` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004450c0` | `FUN_004450c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00445100` | `FUN_00445100` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00445130` | `FUN_00445130` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00445170` | `FUN_00445170` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004451b0` | `FUN_004451b0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004451f0` | `FUN_004451f0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00445230` | `FUN_00445230` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00445270` | `FUN_00445270` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004452b0` | `FUN_004452b0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004452f0` | `FUN_004452f0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00445330` | `FUN_00445330` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00445370` | `FUN_00445370` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004453b0` | `FUN_004453b0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004453f0` | `FUN_004453f0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00445430` | `FUN_00445430` | inferred.locality | 地址相邻于 FUN_004453f0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004453f0 @0x004453f0 |
| `0x00445470` | `FUN_00445470` | inferred.locality | 地址相邻于 FUN_004453f0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004453f0 @0x004453f0 |
| `0x004454a0` | `FUN_004454a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 312B |
| `0x004454f0` | `FUN_004454f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 380B |
| `0x00445530` | `FUN_00445530` | inferred.locality | 地址相邻于 FUN_00445570（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00445570 @0x00445570 |
| `0x00445550` | `FUN_00445550` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 206B |
| `0x00445570` | `FUN_00445570` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004455c0` | `FUN_004455c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004455e0` | `FUN_004455e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00445620` | `FUN_00445620` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00445660` | `FUN_00445660` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004456a0` | `FUN_004456a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004456e0` | `make_pair<>` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00445710` | `make_pair<>` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00445740` | `FUN_00445740` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00445790` | `FUN_00445790` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004457e0` | `FUN_004457e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00445820` | `FUN_00445820` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00445860` | `FUN_00445860` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004458b0` | `FUN_004458b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00445a30` | `FUN_00445a30` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00445a50` | `FUN_00445a50` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00445a70` | `FUN_00445a70` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00445a90` | `FUN_00445a90` | inferred.locality | 地址相邻于 FUN_00445a70（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00445a70 @0x00445a70 |
| `0x00445b50` | `FUN_00445b50` | inferred.locality | 地址相邻于 FUN_00445a70（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00445a70 @0x00445a70 |
| `0x00445ba0` | `FUN_00445ba0` | inferred.locality | 地址相邻于 atomic_load_explicit（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = atomic_load_explicit @0x00445c60 |
| `0x00445c60` | `atomic_load_explicit` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00445cb0` | `FUN_00445cb0` | inferred.locality | 地址相邻于 atomic_load_explicit（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = atomic_load_explicit @0x00445c60 |
| `0x00445d90` | `FUN_00445d90` | inferred.locality | 地址相邻于 atomic_load_explicit（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = atomic_load_explicit @0x00445c60 |
| `0x00445e60` | `FUN_00445e60` | inferred.locality | 地址相邻于 atomic_load_explicit（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = atomic_load_explicit @0x00445c60 |
| `0x00445f30` | `FUN_00445f30` | inferred.locality | 地址相邻于 FUN_00446110（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00446110 @0x00446110 |
| `0x00446080` | `FUN_00446080` | inferred.locality | 地址相邻于 FUN_00446110（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00446110 @0x00446110 |
| `0x00446110` | `FUN_00446110` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00446170` | `FUN_00446170` | inferred.locality | 地址相邻于 FUN_00446110（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00446110 @0x00446110 |
| `0x004461e0` | `FUN_004461e0` | inferred.locality | 地址相邻于 FUN_00446110（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00446110 @0x00446110 |
| `0x00446330` | `FUN_00446330` | inferred.locality | 地址相邻于 FUN_00446390（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00446390 @0x00446390 |
| `0x00446390` | `FUN_00446390` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004463f0` | `FUN_004463f0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00446480` | `FUN_00446480` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00446500` | `FUN_00446500` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00446560` | `FUN_00446560` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004465e0` | `FUN_004465e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00446620` | `FUN_00446620` | inferred.locality | 地址相邻于 FUN_004465e0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004465e0 @0x004465e0 |
| `0x00446660` | `FUN_00446660` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x00446680` | `FUN_00446680` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x004466c0` | `FUN_004466c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446700` | `FUN_00446700` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446740` | `FUN_00446740` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446780` | `FUN_00446780` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x004467c0` | `FUN_004467c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446800` | `FUN_00446800` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446840` | `FUN_00446840` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 411B，2 处调用 |
| `0x00446880` | `FUN_00446880` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 411B，2 处调用 |
| `0x004468c0` | `FUN_004468c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 411B，2 处调用 |
| `0x00446900` | `FUN_00446900` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 112B，2 处调用 |
| `0x00446910` | `FUN_00446910` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446950` | `FUN_00446950` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446990` | `FUN_00446990` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x004469d0` | `FUN_004469d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446a10` | `FUN_00446a10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446a50` | `FUN_00446a50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446a90` | `FUN_00446a90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446ad0` | `FUN_00446ad0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446b10` | `FUN_00446b10` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 411B，2 处调用 |
| `0x00446b50` | `FUN_00446b50` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 411B，2 处调用 |
| `0x00446b90` | `FUN_00446b90` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 411B，2 处调用 |
| `0x00446bd0` | `FUN_00446bd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446c10` | `FUN_00446c10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446c50` | `FUN_00446c50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446c90` | `FUN_00446c90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446cd0` | `FUN_00446cd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446d10` | `FUN_00446d10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446d50` | `FUN_00446d50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446d90` | `FUN_00446d90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00446dd0` | `FUN_00446dd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00446e10` | `FUN_00446e10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00446e50` | `FUN_00446e50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00446e90` | `FUN_00446e90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00446ed0` | `FUN_00446ed0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00446f10` | `FUN_00446f10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00446f50` | `FUN_00446f50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 383B |
| `0x00446f90` | `FUN_00446f90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00446fd0` | `FUN_00446fd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 347B |
| `0x00447010` | `FUN_00447010` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 385B，2 处调用 |
| `0x00447050` | `FUN_00447050` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00447090` | `FUN_00447090` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 335B，2 处调用 |
| `0x004470d0` | `FUN_004470d0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 291B，2 处调用 |
| `0x00447110` | `FUN_00447110` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x00447130` | `FUN_00447130` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 383B |
| `0x00447170` | `FUN_00447170` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 383B |
| `0x004471b0` | `FUN_004471b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 383B |
| `0x004471f0` | `FUN_004471f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00447230` | `FUN_00447230` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 383B |
| `0x00447270` | `FUN_00447270` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 383B |
| `0x004472b0` | `FUN_004472b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x004472f0` | `FUN_004472f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00447330` | `FUN_00447330` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00447370` | `FUN_00447370` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 105B，2 处调用 |
| `0x00447380` | `FUN_00447380` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x004473c0` | `FUN_004473c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00447400` | `FUN_00447400` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00447440` | `FUN_00447440` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00447480` | `FUN_00447480` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x004474c0` | `FUN_004474c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00447500` | `FUN_00447500` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00447540` | `FUN_00447540` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00447580` | `FUN_00447580` | inferred.locality | 地址相邻于 FUN_00447600（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00447600 @0x00447600 |
| `0x004475c0` | `FUN_004475c0` | inferred.locality | 地址相邻于 FUN_00447600（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00447600 @0x00447600 |
| `0x00447600` | `FUN_00447600` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00447620` | `FUN_00447620` | inferred.locality | 地址相邻于 FUN_00447600（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00447600 @0x00447600 |
| `0x00447660` | `FUN_00447660` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x004476a0` | `FUN_004476a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x004476e0` | `FUN_004476e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00447720` | `FUN_00447720` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00447760` | `FUN_00447760` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x004477a0` | `FUN_004477a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x004477e0` | `FUN_004477e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00447820` | `FUN_00447820` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00447860` | `FUN_00447860` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x004478a0` | `FUN_004478a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x004478e0` | `FUN_004478e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00447920` | `FUN_00447920` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00447960` | `FUN_00447960` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x004479a0` | `FUN_004479a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x004479e0` | `FUN_004479e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 383B |
| `0x00447a20` | `FUN_00447a20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00447a60` | `FUN_00447a60` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 453B，2 处调用 |
| `0x00447aa0` | `FUN_00447aa0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 385B，2 处调用 |
| `0x00447ae0` | `FUN_00447ae0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x00447b20` | `FUN_00447b20` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 253B，2 处调用 |
| `0x00447b40` | `FUN_00447b40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 449B，3 处调用 |
| `0x00447b90` | `FUN_00447b90` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 363B，4 处调用 |
| `0x00447bd0` | `FUN_00447bd0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 428B，4 处调用 |
| `0x00447c20` | `FUN_00447c20` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 413B，4 处调用 |
| `0x00447c70` | `FUN_00447c70` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 337B，4 处调用 |
| `0x00447cb0` | `FUN_00447cb0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 365B，4 处调用 |
| `0x00447d10` | `FUN_00447d10` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 428B，4 处调用 |
| `0x00447d60` | `FUN_00447d60` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 428B，4 处调用 |
| `0x00447db0` | `FUN_00447db0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 428B，4 处调用 |
| `0x00447e00` | `FUN_00447e00` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 413B，4 处调用 |
| `0x00447e50` | `FUN_00447e50` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 413B，4 处调用 |
| `0x00447ea0` | `FUN_00447ea0` | inferred.locality | 地址相邻于 FUN_00448070（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00448070 @0x00448070 |
| `0x00447ef0` | `FUN_00447ef0` | inferred.locality | 地址相邻于 FUN_00448070（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00448070 @0x00448070 |
| `0x00447f40` | `FUN_00447f40` | inferred.locality | 地址相邻于 FUN_00448070（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00448070 @0x00448070 |
| `0x00447f90` | `FUN_00447f90` | inferred.locality | 地址相邻于 FUN_00448070（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00448070 @0x00448070 |
| `0x00447fe0` | `FUN_00447fe0` | inferred.locality | 地址相邻于 FUN_00448070（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00448070 @0x00448070 |
| `0x00448030` | `FUN_00448030` | inferred.locality | 地址相邻于 FUN_00448070（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00448070 @0x00448070 |
| `0x00448070` | `FUN_00448070` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00448130` | `FUN_00448130` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004481e0` | `FUN_004481e0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00448290` | `FUN_00448290` | inferred.locality | 地址相邻于 FUN_004481e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004481e0 @0x004481e0 |
| `0x00448330` | `FUN_00448330` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004483e0` | `FUN_004483e0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00448490` | `FUN_00448490` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00448540` | `FUN_00448540` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004485f0` | `FUN_004485f0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004486a0` | `FUN_004486a0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00448750` | `FUN_00448750` | inferred.locality | 地址相邻于 FUN_004486a0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004486a0 @0x004486a0 |
| `0x004487e0` | `FUN_004487e0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00448890` | `FUN_00448890` | inferred.locality | 地址相邻于 FUN_004487e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004487e0 @0x004487e0 |
| `0x00448920` | `FUN_00448920` | inferred.locality | 地址相邻于 FUN_004487e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004487e0 @0x004487e0 |
| `0x004489b0` | `FUN_004489b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 193B |
| `0x004489d0` | `FUN_004489d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 193B |
| `0x004489f0` | `FUN_004489f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 193B |
| `0x00448a10` | `FUN_00448a10` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00448a60` | `FUN_00448a60` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00448ac0` | `FUN_00448ac0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 202B |
| `0x00448ae0` | `FUN_00448ae0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 194B |
| `0x00448b00` | `FUN_00448b00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 141B |
| `0x00448b20` | `make_move_iterator<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×19 |
| `0x00448b40` | `FUN_00448b40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00448dc0` | `FUN_00448dc0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x00448f20` | `FUN_00448f20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00449020` | `FUN_00449020` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00449120` | `FUN_00449120` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004491e0` | `FUN_004491e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00449280` | `FUN_00449280` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00449320` | `FUN_00449320` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004493c0` | `FUN_004493c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x00449540` | `FUN_00449540` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00449660` | `FUN_00449660` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00449700` | `FUN_00449700` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00449860` | `FUN_00449860` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x00449a30` | `FUN_00449a30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00449af0` | `FUN_00449af0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00449c20` | `FUN_00449c20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x00449dd0` | `FUN_00449dd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00449eb0` | `FUN_00449eb0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00449fe0` | `FUN_00449fe0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044a0a0` | `FUN_0044a0a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044a160` | `FUN_0044a160` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044a220` | `FUN_0044a220` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x0044a380` | `FUN_0044a380` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0044a480` | `FUN_0044a480` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0044a540` | `FUN_0044a540` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044a5e0` | `FUN_0044a5e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x0044a720` | `FUN_0044a720` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x0044a860` | `FUN_0044a860` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x0044a9e0` | `FUN_0044a9e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0044ab00` | `FUN_0044ab00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044aba0` | `FUN_0044aba0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x0044ad00` | `FUN_0044ad00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0044ae00` | `FUN_0044ae00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0044af00` | `FUN_0044af00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0044afc0` | `FUN_0044afc0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044b060` | `FUN_0044b060` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044b100` | `FUN_0044b100` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044b1a0` | `FUN_0044b1a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x0044b320` | `FUN_0044b320` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0044b440` | `FUN_0044b440` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044b4e0` | `FUN_0044b4e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0044b600` | `FUN_0044b600` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x0044b780` | `FUN_0044b780` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044b820` | `FUN_0044b820` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0044b920` | `FUN_0044b920` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x0044ba80` | `FUN_0044ba80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0044bb40` | `FUN_0044bb40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0044bc40` | `FUN_0044bc40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044bce0` | `FUN_0044bce0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044bd80` | `FUN_0044bd80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044be20` | `FUN_0044be20` | inferred.locality | 地址相邻于 FUN_0044bd80（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044bd80 @0x0044bd80 |
| `0x0044be90` | `FUN_0044be90` | inferred.locality | 地址相邻于 FUN_0044bd80（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044bd80 @0x0044bd80 |
| `0x0044beb0` | `FUN_0044beb0` | inferred.locality | 地址相邻于 FUN_0044bed0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044bed0 @0x0044bed0 |
| `0x0044bed0` | `FUN_0044bed0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0044bfc0` | `FUN_0044bfc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 312B |
| `0x0044c000` | `FUN_0044c000` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 379B |
| `0x0044c040` | `FUN_0044c040` | inferred.locality | 地址相邻于 FUN_0044c060（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044c060 @0x0044c060 |
| `0x0044c060` | `FUN_0044c060` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0044c120` | `_InternalDeleteHelper<>` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0044c160` | `FUN_0044c160` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 171B |
| `0x0044c180` | `FUN_0044c180` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 164B |
| `0x0044c1a0` | `FUN_0044c1a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 198B |
| `0x0044c1c0` | `FUN_0044c1c0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0044c200` | `FUN_0044c200` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 203B |
| `0x0044c230` | `FUN_0044c230` | inferred.locality | 地址相邻于 FUN_0044c280（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044c280 @0x0044c280 |
| `0x0044c280` | `FUN_0044c280` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0044c340` | `FUN_0044c340` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0044c460` | `FUN_0044c460` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0044c580` | `FUN_0044c580` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0044c6e0` | `FUN_0044c6e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0044c840` | `FUN_0044c840` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0044c880` | `FUN_0044c880` | inferred.locality | 地址相邻于 FUN_0044c840（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044c840 @0x0044c840 |
| `0x0044c8c0` | `FUN_0044c8c0` | inferred.locality | 地址相邻于 FUN_0044c840（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044c840 @0x0044c840 |
| `0x0044c900` | `FUN_0044c900` | inferred.locality | 地址相邻于 FUN_0044c840（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044c840 @0x0044c840 |
| `0x0044c940` | `FUN_0044c940` | inferred.locality | 地址相邻于 FUN_0044c840（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044c840 @0x0044c840 |
| `0x0044c980` | `FUN_0044c980` | inferred.locality | 地址相邻于 FUN_0044c840（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044c840 @0x0044c840 |
| `0x0044c9c0` | `FUN_0044c9c0` | inferred.locality | 地址相邻于 FUN_0044c840（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044c840 @0x0044c840 |
| `0x0044ca00` | `FUN_0044ca00` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 218B，3 处调用 |
| `0x0044ca40` | `FUN_0044ca40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 232B，3 处调用 |
| `0x0044ca80` | `FUN_0044ca80` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 224B，3 处调用 |
| `0x0044cac0` | `FUN_0044cac0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 224B，3 处调用 |
| `0x0044cb00` | `FUN_0044cb00` | inferred.locality | 地址相邻于 FUN_0044cc80（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044cc80 @0x0044cc80 |
| `0x0044cb40` | `FUN_0044cb40` | inferred.locality | 地址相邻于 FUN_0044cc80（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044cc80 @0x0044cc80 |
| `0x0044cb80` | `FUN_0044cb80` | inferred.locality | 地址相邻于 FUN_0044cc80（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044cc80 @0x0044cc80 |
| `0x0044cbc0` | `FUN_0044cbc0` | inferred.locality | 地址相邻于 FUN_0044cc80（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044cc80 @0x0044cc80 |
| `0x0044cc00` | `FUN_0044cc00` | inferred.locality | 地址相邻于 FUN_0044cc80（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044cc80 @0x0044cc80 |
| `0x0044cc40` | `FUN_0044cc40` | inferred.locality | 地址相邻于 FUN_0044cc80（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044cc80 @0x0044cc80 |
| `0x0044cc80` | `FUN_0044cc80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044cce0` | `FUN_0044cce0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044cd40` | `FUN_0044cd40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044cda0` | `FUN_0044cda0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044ce00` | `FUN_0044ce00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044ce60` | `FUN_0044ce60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044ce80` | `FUN_0044ce80` | inferred.locality | 地址相邻于 FUN_0044ce60（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044ce60 @0x0044ce60 |
| `0x0044cea0` | `FUN_0044cea0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 192B |
| `0x0044cec0` | `FUN_0044cec0` | inferred.locality | 地址相邻于 FUN_0044cf00（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044cf00 @0x0044cf00 |
| `0x0044cee0` | `FUN_0044cee0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 192B |
| `0x0044cf00` | `FUN_0044cf00` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044cfc0` | `FUN_0044cfc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044d1d0` | `FUN_0044d1d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044d240` | `FUN_0044d240` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0044d2b0` | `FUN_0044d2b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044d2e0` | `FUN_0044d2e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044d310` | `FUN_0044d310` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044d340` | `FUN_0044d340` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044d380` | `FUN_0044d380` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044d3b0` | `FUN_0044d3b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044d3f0` | `FUN_0044d3f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044d430` | `FUN_0044d430` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044d470` | `FUN_0044d470` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044d4b0` | `FUN_0044d4b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044d4e0` | `FUN_0044d4e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044d510` | `FUN_0044d510` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044d590` | `FUN_0044d590` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044d5e0` | `FUN_0044d5e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 159B |
| `0x0044d610` | `FUN_0044d610` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044d6e0` | `FUN_0044d6e0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044d738` | `Catch_All@0044d738` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@0044d738 |
| `0x0044d780` | `FUN_0044d780` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044d7d8` | `Catch_All@0044d7d8` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@0044d7d8 |
| `0x0044d820` | `FUN_0044d820` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044d878` | `Catch_All@0044d878` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@0044d878 |
| `0x0044d8c0` | `FUN_0044d8c0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044d918` | `Catch_All@0044d918` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@0044d918 |
| `0x0044d960` | `FUN_0044d960` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044d9b8` | `Catch_All@0044d9b8` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@0044d9b8 |
| `0x0044da00` | `FUN_0044da00` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0044da58` | `Catch_All@0044da58` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@0044da58 |
| `0x0044daa0` | `FUN_0044daa0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044daf8` | `Catch_All@0044daf8` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@0044daf8 |
| `0x0044db40` | `FUN_0044db40` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044db98` | `Catch_All@0044db98` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@0044db98 |
| `0x0044dbe0` | `FUN_0044dbe0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044dc38` | `Catch_All@0044dc38` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@0044dc38 |
| `0x0044dc80` | `FUN_0044dc80` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044dcd8` | `Catch_All@0044dcd8` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@0044dcd8 |
| `0x0044dd20` | `FUN_0044dd20` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044dd78` | `Catch_All@0044dd78` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@0044dd78 |
| `0x0044ddc0` | `FUN_0044ddc0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044de18` | `Catch_All@0044de18` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@0044de18 |
| `0x0044de60` | `FUN_0044de60` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044deb8` | `Catch_All@0044deb8` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@0044deb8 |
| `0x0044df00` | `FUN_0044df00` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0044df58` | `Catch_All@0044df58` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@0044df58 |
| `0x0044dfa0` | `FUN_0044dfa0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0044dff8` | `Catch_All@0044dff8` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@0044dff8 |
| `0x0044e040` | `FUN_0044e040` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044e0b0` | `FUN_0044e0b0` | inferred.locality | 地址相邻于 FUN_0044e040（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0044e040 @0x0044e040 |
| `0x0044e110` | `_New_Locimp` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0044e190` | `_New_Locimp` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0044e210` | `_New_Locimp` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0044e290` | `FID_conflict:Create` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x0044e310` | `_New_Locimp` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0044e390` | `FID_conflict:Create` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x0044e410` | `FUN_0044e410` | inferred.locality | 地址相邻于 FID_conflict:Create（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FID_conflict:Create @0x0044e390 |
| `0x0044e490` | `FUN_0044e490` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044e580` | `FUN_0044e580` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044e670` | `FUN_0044e670` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044e760` | `FUN_0044e760` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044e850` | `FUN_0044e850` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044e940` | `FUN_0044e940` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044ea30` | `FUN_0044ea30` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044eb20` | `FUN_0044eb20` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044ec10` | `FUN_0044ec10` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044ed00` | `FUN_0044ed00` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044edf0` | `FUN_0044edf0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044eee0` | `FUN_0044eee0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044efd0` | `FUN_0044efd0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044f0c0` | `FUN_0044f0c0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0044f1b0` | `FUN_0044f1b0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0044f220` | `FUN_0044f220` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0044f290` | `FUN_0044f290` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f2c0` | `FUN_0044f2c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f2f0` | `FUN_0044f2f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f320` | `FUN_0044f320` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f350` | `FUN_0044f350` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f380` | `FUN_0044f380` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f3b0` | `FUN_0044f3b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f3e0` | `FUN_0044f3e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f410` | `FUN_0044f410` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f440` | `FUN_0044f440` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f470` | `FUN_0044f470` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f4a0` | `FUN_0044f4a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f4d0` | `FUN_0044f4d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f500` | `FUN_0044f500` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f530` | `FUN_0044f530` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f560` | `FUN_0044f560` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f660` | `FUN_0044f660` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f720` | `FUN_0044f720` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0044f750` | `FUN_0044f750` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044f810` | `FUN_0044f810` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0044faa0` | `FUN_0044faa0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0044fab0` | `FUN_0044fab0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044fac0` | `__ExceptionPtrDestroy` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044fad0` | `__ExceptionPtrDestroy` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044fae0` | `__ExceptionPtrDestroy` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0044faf0` | `__ExceptionPtrDestroy` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044fb00` | `__ExceptionPtrDestroy` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044fb10` | `FUN_0044fb10` | inferred.locality | 地址相邻于 __ExceptionPtrDestroy（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = __ExceptionPtrDestroy @0x0044fb00 |
| `0x0044fb20` | `FUN_0044fb20` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0044fb30` | `__ExceptionPtrDestroy` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0044fb40` | `__ExceptionPtrDestroy` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0044fb50` | `FUN_0044fb50` | inferred.locality | 地址相邻于 __ExceptionPtrDestroy（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = __ExceptionPtrDestroy @0x0044fb40 |
| `0x0044fb60` | `FUN_0044fb60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0044fcc0` | `FUN_0044fcc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0044fe20` | `FUN_0044fe20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0044ff80` | `FUN_0044ff80` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |

#### 段 `0x00450000`–`0x0045ffff` — 676 个函数

| 地址 | 名称 | 类别 | 职责 | 证据 |
|---|---|---|---|---|
| `0x004500e0` | `FUN_004500e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00450240` | `FUN_00450240` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00450270` | `FUN_00450270` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004502a0` | `FUN_004502a0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004502d0` | `FUN_004502d0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00450300` | `FUN_00450300` | inferred.locality | 地址相邻于 FUN_004502d0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004502d0 @0x004502d0 |
| `0x00450370` | `FUN_00450370` | inferred.locality | 地址相邻于 FUN_00450430（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450430 @0x00450430 |
| `0x00450430` | `FUN_00450430` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004504c0` | `FUN_004504c0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00450570` | `FUN_00450570` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004505e0` | `FUN_004505e0` | inferred.locality | 地址相邻于 FUN_00450570（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450570 @0x00450570 |
| `0x00450690` | `FUN_00450690` | inferred.locality | 地址相邻于 FUN_00450570（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450570 @0x00450570 |
| `0x00450700` | `FUN_00450700` | inferred.locality | 地址相邻于 FUN_00450570（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450570 @0x00450570 |
| `0x004507c0` | `FUN_004507c0` | inferred.locality | 地址相邻于 FUN_00450570（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450570 @0x00450570 |
| `0x00450840` | `FUN_00450840` | inferred.locality | 地址相邻于 FUN_00450570（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450570 @0x00450570 |
| `0x004508f0` | `FUN_004508f0` | inferred.locality | 地址相邻于 FUN_00450570（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450570 @0x00450570 |
| `0x00450960` | `FUN_00450960` | inferred.locality | 地址相邻于 FUN_00450d10（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450d10 @0x00450d10 |
| `0x00450a10` | `FUN_00450a10` | inferred.locality | 地址相邻于 FUN_00450d10（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450d10 @0x00450d10 |
| `0x00450ac0` | `FUN_00450ac0` | inferred.locality | 地址相邻于 FUN_00450d10（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450d10 @0x00450d10 |
| `0x00450b30` | `FUN_00450b30` | inferred.locality | 地址相邻于 FUN_00450d10（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450d10 @0x00450d10 |
| `0x00450be0` | `FUN_00450be0` | inferred.locality | 地址相邻于 FUN_00450d10（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450d10 @0x00450d10 |
| `0x00450c50` | `FUN_00450c50` | inferred.locality | 地址相邻于 FUN_00450d10（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450d10 @0x00450d10 |
| `0x00450d10` | `FUN_00450d10` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00450da0` | `FUN_00450da0` | inferred.locality | 地址相邻于 FUN_00450d10（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450d10 @0x00450d10 |
| `0x00450e60` | `FUN_00450e60` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00450ef0` | `FUN_00450ef0` | inferred.locality | 地址相邻于 FUN_00450e60（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450e60 @0x00450e60 |
| `0x00450fb0` | `FUN_00450fb0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00451030` | `FUN_00451030` | inferred.locality | 地址相邻于 FUN_00450fb0（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00450fb0 @0x00450fb0 |
| `0x004510f0` | `FUN_004510f0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00451180` | `FUN_00451180` | inferred.locality | 地址相邻于 FUN_004510f0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004510f0 @0x004510f0 |
| `0x00451240` | `FUN_00451240` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004512d0` | `FUN_004512d0` | inferred.locality | 地址相邻于 FUN_00451240（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451240 @0x00451240 |
| `0x00451390` | `FUN_00451390` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00451420` | `FUN_00451420` | inferred.locality | 地址相邻于 FUN_00451390（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451390 @0x00451390 |
| `0x004514d0` | `FUN_004514d0` | inferred.locality | 地址相邻于 FUN_00451390（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451390 @0x00451390 |
| `0x00451540` | `FUN_00451540` | inferred.locality | 地址相邻于 FUN_00451390（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451390 @0x00451390 |
| `0x004515f0` | `FUN_004515f0` | inferred.locality | 地址相邻于 FUN_00451390（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451390 @0x00451390 |
| `0x00451660` | `FUN_00451660` | inferred.locality | 地址相邻于 FUN_00451860（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451860 @0x00451860 |
| `0x00451720` | `FUN_00451720` | inferred.locality | 地址相邻于 FUN_00451860（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451860 @0x00451860 |
| `0x004517a0` | `FUN_004517a0` | inferred.locality | 地址相邻于 FUN_00451860（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451860 @0x00451860 |
| `0x00451860` | `FUN_00451860` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004518f0` | `FUN_004518f0` | inferred.locality | 地址相邻于 FUN_00451860（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451860 @0x00451860 |
| `0x004519b0` | `FUN_004519b0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00451a40` | `FUN_00451a40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 159B |
| `0x00451a70` | `FUN_00451a70` | inferred.locality | 地址相邻于 FUN_004519b0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004519b0 @0x004519b0 |
| `0x00451b20` | `FUN_00451b20` | inferred.locality | 地址相邻于 FUN_00451b90（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451b90 @0x00451b90 |
| `0x00451b90` | `FUN_00451b90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00451cb0` | `FUN_00451cb0` | inferred.locality | 地址相邻于 FUN_00451b90（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451b90 @0x00451b90 |
| `0x00451d60` | `FUN_00451d60` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00451df0` | `FUN_00451df0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00451e20` | `FUN_00451e20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00451f40` | `FUN_00451f40` | inferred.locality | 地址相邻于 FUN_00451e20（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451e20 @0x00451e20 |
| `0x00451fc0` | `FUN_00451fc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 114B |
| `0x00451fd0` | `FUN_00451fd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00452050` | `FUN_00452050` | inferred.locality | 地址相邻于 FUN_00451fd0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451fd0 @0x00451fd0 |
| `0x00452070` | `FUN_00452070` | inferred.locality | 地址相邻于 FUN_00451fd0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451fd0 @0x00451fd0 |
| `0x004520d0` | `FUN_004520d0` | inferred.locality | 地址相邻于 FUN_00451fd0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451fd0 @0x00451fd0 |
| `0x00452130` | `FUN_00452130` | inferred.locality | 地址相邻于 FUN_00451fd0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451fd0 @0x00451fd0 |
| `0x00452190` | `FUN_00452190` | inferred.locality | 地址相邻于 FUN_00451fd0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451fd0 @0x00451fd0 |
| `0x004521f0` | `FUN_004521f0` | inferred.locality | 地址相邻于 FUN_00451fd0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00451fd0 @0x00451fd0 |
| `0x00452250` | `FUN_00452250` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 526B，6 处调用 |
| `0x004522b0` | `FUN_004522b0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 526B，6 处调用 |
| `0x00452310` | `FUN_00452310` | inferred.locality | 地址相邻于 Catch@004527ba（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@004527ba @0x004527ba |
| `0x00452370` | `FUN_00452370` | inferred.locality | 地址相邻于 Catch@004527ba（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@004527ba @0x004527ba |
| `0x00452430` | `FUN_00452430` | inferred.locality | 地址相邻于 Catch@004527ba（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@004527ba @0x004527ba |
| `0x004524f0` | `FUN_004524f0` | inferred.locality | 地址相邻于 Catch@004527ba（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@004527ba @0x004527ba |
| `0x00452600` | `FUN_00452600` | inferred.locality | 地址相邻于 Catch@004527ba（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@004527ba @0x004527ba |
| `0x00452710` | `FUN_00452710` | inferred.locality | 地址相邻于 Catch@004527ba（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@004527ba @0x004527ba |
| `0x004527ba` | `Catch@004527ba` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@004527ba |
| `0x004527f8` | `FUN_004527f8` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00452820` | `FUN_00452820` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004528a0` | `FUN_004528a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00452910` | `FUN_00452910` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00452980` | `FUN_00452980` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004529f0` | `FUN_004529f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00452a60` | `FUN_00452a60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00452ad0` | `FUN_00452ad0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00452b40` | `FUN_00452b40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00452bb0` | `FUN_00452bb0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00452c20` | `FUN_00452c20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00452c90` | `FUN_00452c90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00452d00` | `FUN_00452d00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00452d80` | `FUN_00452d80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00452e10` | `FUN_00452e10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00452e80` | `FUN_00452e80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00452ef0` | `FUN_00452ef0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00452f60` | `FUN_00452f60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00452fd0` | `FUN_00452fd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00453040` | `FUN_00453040` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004530b0` | `FUN_004530b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00453120` | `FUN_00453120` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004531a0` | `FUN_004531a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00453220` | `FUN_00453220` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00453290` | `FUN_00453290` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00453300` | `FUN_00453300` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00453370` | `FUN_00453370` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004533e0` | `FUN_004533e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00453460` | `FUN_00453460` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004534d0` | `FUN_004534d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00453540` | `FUN_00453540` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004535b0` | `FUN_004535b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00453620` | `FUN_00453620` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00453690` | `FUN_00453690` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00453700` | `FUN_00453700` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00453770` | `FUN_00453770` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004537f0` | `FUN_004537f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x004538c0` | `FUN_004538c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00453930` | `FUN_00453930` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004539a0` | `FUN_004539a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00453a10` | `FUN_00453a10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00453a80` | `FUN_00453a80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00453af0` | `FUN_00453af0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00453b70` | `FUN_00453b70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x00453c30` | `FUN_00453c30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00453ca0` | `FUN_00453ca0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00453d10` | `FUN_00453d10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00453d80` | `FUN_00453d80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00453df0` | `FUN_00453df0` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00453e60` | `FUN_00453e60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00453ee0` | `FUN_00453ee0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x00453fc0` | `FUN_00453fc0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00454030` | `FUN_00454030` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004540a0` | `FUN_004540a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00454110` | `FUN_00454110` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00454180` | `FUN_00454180` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00454200` | `FUN_00454200` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x004542f0` | `FUN_004542f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00454360` | `FUN_00454360` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004543d0` | `FUN_004543d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00454450` | `FUN_00454450` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004544f0` | `FUN_004544f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00454560` | `FUN_00454560` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004545d0` | `FUN_004545d0` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00454640` | `FUN_00454640` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004546b0` | `FUN_004546b0` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00454720` | `FUN_00454720` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00454760` | `FUN_00454760` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004547b0` | `FUN_004547b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004547f0` | `FUN_004547f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00454890` | `FUN_00454890` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004548d0` | `FUN_004548d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00454970` | `FUN_00454970` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004549b0` | `FUN_004549b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00454a50` | `FUN_00454a50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00454a90` | `FUN_00454a90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00454b30` | `FUN_00454b30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00454b90` | `FUN_00454b90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00454bc0` | `FUN_00454bc0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00454c10` | `FUN_00454c10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00454c80` | `FUN_00454c80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00454cc0` | `FUN_00454cc0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00454d20` | `FUN_00454d20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00454d80` | `FUN_00454d80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00454de0` | `FUN_00454de0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00454e40` | `FUN_00454e40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00454ea0` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×25 |
| `0x00454ed0` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×26 |
| `0x00454f00` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×26 |
| `0x00454f30` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×26 |
| `0x00454f60` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×26 |
| `0x00454f90` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×26 |
| `0x00454fc0` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×26 |
| `0x00454ff0` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×26 |
| `0x00455020` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×26 |
| `0x00455050` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×26 |
| `0x00455080` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×26 |
| `0x004550b0` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×26 |
| `0x004550e0` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×26 |
| `0x00455110` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×26 |
| `0x00455140` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×26 |
| `0x00455170` | `enable_current_exception<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×24 |
| `0x004551a0` | `FUN_004551a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 94B |
| `0x004551b0` | `FUN_004551b0` | inferred.locality | 地址相邻于 enable_current_exception&lt;&gt;（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = enable_current_exception&lt;&gt; @0x00455170 |
| `0x004551c0` | `FUN_004551c0` | inferred.locality | 地址相邻于 FUN_00455200（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00455200 @0x00455200 |
| `0x004551e0` | `FUN_004551e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 192B |
| `0x00455200` | `FUN_00455200` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00455220` | `FUN_00455220` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00455250` | `FUN_00455250` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00455270` | `FUN_00455270` | inferred.locality | 地址相邻于 FUN_00455250（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00455250 @0x00455250 |
| `0x004552f0` | `FUN_004552f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00455320` | `FUN_00455320` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004553b0` | `FUN_004553b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00455430` | `FUN_00455430` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 381B |
| `0x00455470` | `FUN_00455470` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004554a0` | `FUN_004554a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004554d0` | `FUN_004554d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00455520` | `FUN_00455520` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00455560` | `FUN_00455560` | inferred.locality | 地址相邻于 FUN_00455520（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00455520 @0x00455520 |
| `0x004555d0` | `FUN_004555d0` | stub.forward | 单跳转发到 FUN_004555d0 | [观察] 唯一调用，1 个实参 |
| `0x00455650` | `FUN_00455650` | stub.forward | 单跳转发到 FUN_00455650 | [观察] 唯一调用，1 个实参 |
| `0x004556a0` | `FUN_004556a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00455710` | `FUN_00455710` | inferred.locality | 地址相邻于 FUN_004556a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004556a0 @0x004556a0 |
| `0x00455770` | `FUN_00455770` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00455850` | `FUN_00455850` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00455930` | `make_pair<>` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00455960` | `FUN_00455960` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00455c90` | `FUN_00455c90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00455cb0` | `FUN_00455cb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 91B |
| `0x00455cc0` | `FUN_00455cc0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00455ce0` | `FUN_00455ce0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 239B |
| `0x00455d00` | `FUN_00455d00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 219B |
| `0x00455d20` | `FUN_00455d20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 189B |
| `0x00455d40` | `FUN_00455d40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 172B |
| `0x00455d70` | `FUN_00455d70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 172B |
| `0x00455da0` | `FUN_00455da0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x00455dd0` | `FUN_00455dd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 228B |
| `0x00455df0` | `FUN_00455df0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 172B |
| `0x00455e10` | `FUN_00455e10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 212B |
| `0x00455e30` | `FUN_00455e30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 232B |
| `0x00455e50` | `FUN_00455e50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 246B |
| `0x00455e70` | `FUN_00455e70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 218B |
| `0x00455e90` | `FUN_00455e90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 204B |
| `0x00455eb0` | `FUN_00455eb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 170B |
| `0x00455ed0` | `FUN_00455ed0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 150B |
| `0x00455ef0` | `FUN_00455ef0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x00455f10` | `FUN_00455f10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 256B |
| `0x00455f30` | `FUN_00455f30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 172B |
| `0x00455f50` | `FUN_00455f50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x00455f70` | `FUN_00455f70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x00455f90` | `FUN_00455f90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 198B |
| `0x00455fb0` | `FUN_00455fb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 198B |
| `0x00455fd0` | `FUN_00455fd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 198B |
| `0x00455ff0` | `FUN_00455ff0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 198B |
| `0x00456010` | `FUN_00456010` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 232B |
| `0x00456030` | `FUN_00456030` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 198B |
| `0x00456050` | `FUN_00456050` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 198B |
| `0x00456070` | `FUN_00456070` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x00456090` | `FUN_00456090` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 172B |
| `0x004560b0` | `FUN_004560b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x004560d0` | `FUN_004560d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x004560f0` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00456110` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00456130` | `FUN_00456130` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00456160` | `FUN_00456160` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00456190` | `FUN_00456190` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004561c0` | `FUN_004561c0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004561e0` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00456200` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00456220` | `FUN_00456220` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 203B |
| `0x00456240` | `FUN_00456240` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 175B |
| `0x00456260` | `FUN_00456260` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 175B |
| `0x00456280` | `FUN_00456280` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004562a0` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004562c0` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004562e0` | `FUN_004562e0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00456300` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00456320` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00456340` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00456360` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00456380` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004563a0` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004563c0` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004563e0` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00456400` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00456420` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00456440` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00456460` | `FUN_00456460` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00456480` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004564a0` | `FUN_004564a0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004564c0` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004564e0` | `FUN_004564e0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00456500` | `FUN_00456500` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00456520` | `FUN_00456520` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00456540` | `FUN_00456540` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00456560` | `FUN_00456560` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00456580` | `FUN_00456580` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004565a0` | `FUN_004565a0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004565c0` | `FUN_004565c0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004565e0` | `FUN_004565e0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00456600` | `FUN_00456600` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00456620` | `FUN_00456620` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00456640` | `FUN_00456640` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00456660` | `FUN_00456660` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00456680` | `FUN_00456680` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004566a0` | `FUN_004566a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004566c0` | `FUN_004566c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004566d0` | `FUN_004566d0` | inferred.locality | 地址相邻于 FUN_004566c0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004566c0 @0x004566c0 |
| `0x004566e0` | `FUN_004566e0` | inferred.locality | 地址相邻于 FUN_00456770（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00456770 @0x00456770 |
| `0x00456770` | `FUN_00456770` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00456880` | `FUN_00456880` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00456990` | `FUN_00456990` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00456aa0` | `FUN_00456aa0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00456bb0` | `FUN_00456bb0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00456cc0` | `FUN_00456cc0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00456dd0` | `FUN_00456dd0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00456ee0` | `FUN_00456ee0` | inferred.locality | 地址相邻于 FUN_00456dd0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00456dd0 @0x00456dd0 |
| `0x00456f90` | `FUN_00456f90` | inferred.locality | 地址相邻于 FUN_00456dd0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00456dd0 @0x00456dd0 |
| `0x00456fb0` | `FUN_00456fb0` | inferred.locality | 地址相邻于 FUN_00456dd0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00456dd0 @0x00456dd0 |
| `0x00456fd0` | `FUN_00456fd0` | inferred.locality | 地址相邻于 FUN_00456dd0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00456dd0 @0x00456dd0 |
| `0x00456ff0` | `FUN_00456ff0` | inferred.locality | 地址相邻于 FUN_00457050（类别 boost.asio），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00457050 @0x00457050 |
| `0x00457010` | `FUN_00457010` | inferred.locality | 地址相邻于 FUN_00457050（类别 boost.asio），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00457050 @0x00457050 |
| `0x00457030` | `FUN_00457030` | inferred.locality | 地址相邻于 FUN_00457050（类别 boost.asio），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00457050 @0x00457050 |
| `0x00457050` | `FUN_00457050` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00457070` | `FUN_00457070` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00457090` | `FUN_00457090` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004570b0` | `FUN_004570b0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004570d0` | `FUN_004570d0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004570f0` | `FUN_004570f0` | inferred.locality | 地址相邻于 FUN_004570d0（类别 boost.asio），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004570d0 @0x004570d0 |
| `0x00457110` | `FUN_00457110` | inferred.locality | 地址相邻于 FUN_004570d0（类别 boost.asio），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004570d0 @0x004570d0 |
| `0x00457140` | `FUN_00457140` | inferred.locality | 地址相邻于 FUN_004570d0（类别 boost.asio），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004570d0 @0x004570d0 |
| `0x00457170` | `FUN_00457170` | inferred.locality | 地址相邻于 FUN_004570d0（类别 boost.asio），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004570d0 @0x004570d0 |
| `0x004571a0` | `FUN_004571a0` | inferred.locality | 地址相邻于 FUN_004570d0（类别 boost.asio），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004570d0 @0x004570d0 |
| `0x004571d0` | `FUN_004571d0` | inferred.locality | 地址相邻于 FUN_004570d0（类别 boost.asio），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004570d0 @0x004570d0 |
| `0x00457200` | `FUN_00457200` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 219B，2 处调用 |
| `0x00457220` | `FUN_00457220` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 211B，2 处调用 |
| `0x00457240` | `FUN_00457240` | inferred.locality | 地址相邻于 swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;&gt; @0x00457300 |
| `0x00457260` | `FUN_00457260` | inferred.locality | 地址相邻于 swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;&gt; @0x00457300 |
| `0x00457280` | `FUN_00457280` | inferred.locality | 地址相邻于 swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;&gt; @0x00457300 |
| `0x004572a0` | `FUN_004572a0` | inferred.locality | 地址相邻于 swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;&gt; @0x00457300 |
| `0x004572c0` | `FUN_004572c0` | inferred.locality | 地址相邻于 swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;&gt; @0x00457300 |
| `0x004572e0` | `FUN_004572e0` | inferred.locality | 地址相邻于 swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;&gt; @0x00457300 |
| `0x00457300` | `swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00457320` | `swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00457340` | `swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00457360` | `swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00457380` | `FUN_00457380` | inferred.locality | 地址相邻于 swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;&gt; @0x00457360 |
| `0x004573a0` | `FUN_004573a0` | inferred.locality | 地址相邻于 swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;&gt; @0x00457360 |
| `0x004573c0` | `FUN_004573c0` | inferred.locality | 地址相邻于 swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;&gt; @0x00457360 |
| `0x004573e0` | `FUN_004573e0` | inferred.locality | 地址相邻于 FUN_00457440（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00457440 @0x00457440 |
| `0x00457400` | `FUN_00457400` | inferred.locality | 地址相邻于 FUN_00457440（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00457440 @0x00457440 |
| `0x00457420` | `FUN_00457420` | inferred.locality | 地址相邻于 FUN_00457440（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00457440 @0x00457440 |
| `0x00457440` | `FUN_00457440` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00457460` | `FUN_00457460` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00457480` | `FUN_00457480` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004574a0` | `FUN_004574a0` | inferred.locality | 地址相邻于 FUN_00457480（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00457480 @0x00457480 |
| `0x004574c0` | `FUN_004574c0` | inferred.locality | 地址相邻于 FUN_00457480（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00457480 @0x00457480 |
| `0x004574e0` | `FUN_004574e0` | inferred.locality | 地址相邻于 FUN_00457480（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00457480 @0x00457480 |
| `0x00457500` | `FUN_00457500` | inferred.locality | 地址相邻于 FUN_00457480（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00457480 @0x00457480 |
| `0x00457520` | `FUN_00457520` | inferred.locality | 地址相邻于 FUN_00457480（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00457480 @0x00457480 |
| `0x00457540` | `FUN_00457540` | inferred.locality | 地址相邻于 FUN_00457480（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00457480 @0x00457480 |
| `0x00457560` | `FUN_00457560` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 210B，2 处调用 |
| `0x00457580` | `FUN_00457580` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 210B，2 处调用 |
| `0x004575a0` | `FUN_004575a0` | inferred.locality | 地址相邻于 swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;&gt; @0x00457660 |
| `0x004575c0` | `FUN_004575c0` | inferred.locality | 地址相邻于 swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;&gt; @0x00457660 |
| `0x004575e0` | `FUN_004575e0` | inferred.locality | 地址相邻于 swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;&gt; @0x00457660 |
| `0x00457600` | `FUN_00457600` | inferred.locality | 地址相邻于 swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;&gt; @0x00457660 |
| `0x00457620` | `FUN_00457620` | inferred.locality | 地址相邻于 swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;&gt; @0x00457660 |
| `0x00457640` | `FUN_00457640` | inferred.locality | 地址相邻于 swap&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = swap&lt;&gt; @0x00457660 |
| `0x00457660` | `swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00457680` | `swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004576a0` | `swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004576c0` | `swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004576e0` | `swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00457700` | `swap<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00457720` | `FUN_00457720` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457750` | `FUN_00457750` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457790` | `FUN_00457790` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004577d0` | `FUN_004577d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457820` | `FUN_00457820` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457870` | `FUN_00457870` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004578d0` | `FUN_004578d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00457930` | `FUN_00457930` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004579a0` | `FUN_004579a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004579f0` | `FUN_004579f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457a10` | `FUN_00457a10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457a30` | `FUN_00457a30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457a50` | `FUN_00457a50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457a70` | `FUN_00457a70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457a90` | `FUN_00457a90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457ab0` | `FUN_00457ab0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457ad0` | `FUN_00457ad0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457af0` | `FUN_00457af0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457b10` | `FUN_00457b10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457b30` | `FUN_00457b30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457b50` | `FUN_00457b50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457b70` | `FUN_00457b70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457b90` | `FUN_00457b90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457bb0` | `FUN_00457bb0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457bd0` | `FUN_00457bd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457bf0` | `FUN_00457bf0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457c10` | `FUN_00457c10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457c30` | `FUN_00457c30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457c50` | `FUN_00457c50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457c70` | `FUN_00457c70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457c90` | `FUN_00457c90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457cb0` | `FUN_00457cb0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457cd0` | `FUN_00457cd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457cf0` | `FUN_00457cf0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457d10` | `FUN_00457d10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457d30` | `FUN_00457d30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457d50` | `FUN_00457d50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457d70` | `FUN_00457d70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457d90` | `FUN_00457d90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457db0` | `FUN_00457db0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457dd0` | `FUN_00457dd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457df0` | `FUN_00457df0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457e10` | `FUN_00457e10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457e30` | `FUN_00457e30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457e50` | `FUN_00457e50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457e70` | `FUN_00457e70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457e90` | `FUN_00457e90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457eb0` | `FUN_00457eb0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457ed0` | `FUN_00457ed0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457ef0` | `FUN_00457ef0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457f10` | `FUN_00457f10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457f30` | `FUN_00457f30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457f50` | `FUN_00457f50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457f70` | `FUN_00457f70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457f90` | `FUN_00457f90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457fb0` | `FUN_00457fb0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457fd0` | `FUN_00457fd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00457ff0` | `FUN_00457ff0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458010` | `FUN_00458010` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458030` | `FUN_00458030` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458050` | `FUN_00458050` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458070` | `FUN_00458070` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458090` | `FUN_00458090` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004580b0` | `FUN_004580b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004580d0` | `FUN_004580d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004580f0` | `FUN_004580f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458110` | `FUN_00458110` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458130` | `FUN_00458130` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458150` | `FUN_00458150` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458170` | `FUN_00458170` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458190` | `FUN_00458190` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004581b0` | `FUN_004581b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004581d0` | `FUN_004581d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004581f0` | `FUN_004581f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458210` | `FUN_00458210` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458230` | `FUN_00458230` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00458250` | `FUN_00458250` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 87B |
| `0x00458260` | `FUN_00458260` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458290` | `FUN_00458290` | inferred.locality | 地址相邻于 FUN_00458260（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00458260 @0x00458260 |
| `0x00458310` | `FUN_00458310` | stub.forward | 单跳转发到 FUN_00458310 | [观察] 唯一调用，4 个实参 |
| `0x004583a0` | `FUN_004583a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00458460` | `FUN_00458460` | inferred.locality | 地址相邻于 FUN_004583a0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004583a0 @0x004583a0 |
| `0x00458480` | `FUN_00458480` | stub.forward | 单跳转发到 FUN_00458480 | [观察] 唯一调用，1 个实参 |
| `0x004584a0` | `FUN_004584a0` | stub.forward | 单跳转发到 FUN_004584a0 | [观察] 唯一调用，1 个实参 |
| `0x004584c0` | `FUN_004584c0` | stub.forward | 单跳转发到 FUN_004584c0 | [观察] 唯一调用，1 个实参 |
| `0x004584e0` | `FUN_004584e0` | stub.forward | 单跳转发到 FUN_004584e0 | [观察] 唯一调用，1 个实参 |
| `0x00458500` | `FUN_00458500` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00458540` | `FUN_00458540` | inferred.locality | 地址相邻于 FUN_00458500（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00458500 @0x00458500 |
| `0x004585a0` | `FUN_004585a0` | inferred.locality | 地址相邻于 FUN_00458500（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00458500 @0x00458500 |
| `0x004585f0` | `FUN_004585f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 264B |
| `0x00458610` | `FUN_00458610` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458640` | `FUN_00458640` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00458680` | `FUN_00458680` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458750` | `FUN_00458750` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458820` | `FUN_00458820` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458920` | `FUN_00458920` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458a00` | `FUN_00458a00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458ae0` | `FUN_00458ae0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×15 |
| `0x00458b50` | `FUN_00458b50` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×14 |
| `0x00458b90` | `FUN_00458b90` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458c10` | `FUN_00458c10` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458c90` | `FUN_00458c90` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458d10` | `FUN_00458d10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458d30` | `FUN_00458d30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458d50` | `FUN_00458d50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458d70` | `FUN_00458d70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458d90` | `FUN_00458d90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458dc0` | `FUN_00458dc0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458df0` | `FUN_00458df0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458e20` | `FUN_00458e20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458e50` | `FUN_00458e50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458e70` | `FUN_00458e70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458e90` | `FUN_00458e90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458eb0` | `FUN_00458eb0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458ed0` | `FUN_00458ed0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458ef0` | `FUN_00458ef0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458f10` | `FUN_00458f10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458f30` | `FUN_00458f30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458f50` | `FUN_00458f50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458f70` | `FUN_00458f70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458f90` | `FUN_00458f90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458fb0` | `FUN_00458fb0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00458fe0` | `FUN_00458fe0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459000` | `FUN_00459000` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459020` | `FUN_00459020` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459040` | `FUN_00459040` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459060` | `FUN_00459060` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459080` | `FUN_00459080` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004590b0` | `FUN_004590b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004590e0` | `FUN_004590e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459100` | `FUN_00459100` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459120` | `FUN_00459120` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459140` | `FUN_00459140` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459160` | `FUN_00459160` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459180` | `FUN_00459180` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004591a0` | `FUN_004591a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004591d0` | `FUN_004591d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004591f0` | `FUN_004591f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459210` | `FUN_00459210` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459230` | `FUN_00459230` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459250` | `FUN_00459250` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459270` | `FUN_00459270` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459290` | `FUN_00459290` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004592c0` | `FUN_004592c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004592e0` | `FUN_004592e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459300` | `FUN_00459300` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459320` | `FUN_00459320` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459340` | `FUN_00459340` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459370` | `FUN_00459370` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00459390` | `FUN_00459390` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004593b0` | `FUN_004593b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004593d0` | `FUN_004593d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004594f0` | `FUN_004594f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00459610` | `FUN_00459610` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00459730` | `FUN_00459730` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004597f0` | `FUN_004597f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004598b0` | `FUN_004598b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00459970` | `FUN_00459970` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00459a30` | `FUN_00459a30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00459af0` | `FUN_00459af0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00459ba0` | `FUN_00459ba0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00459c50` | `FUN_00459c50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00459d10` | `FUN_00459d10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00459dd0` | `FUN_00459dd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00459e90` | `FUN_00459e90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00459f50` | `FUN_00459f50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045a010` | `FUN_0045a010` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045a0d0` | `FUN_0045a0d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045a190` | `FUN_0045a190` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045a250` | `FUN_0045a250` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045a310` | `FUN_0045a310` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045a3d0` | `FUN_0045a3d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045a490` | `FUN_0045a490` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045a550` | `FUN_0045a550` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045a610` | `FUN_0045a610` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045a6d0` | `FUN_0045a6d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045a790` | `FUN_0045a790` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045a850` | `FUN_0045a850` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045a910` | `FUN_0045a910` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045a9d0` | `FUN_0045a9d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045aa90` | `FUN_0045aa90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045ab50` | `FUN_0045ab50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045ac10` | `FUN_0045ac10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045acd0` | `FUN_0045acd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045ad90` | `FUN_0045ad90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045ae50` | `FUN_0045ae50` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0045b6e0` | `FUN_0045b6e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 183B |
| `0x0045b700` | `FUN_0045b700` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 228B |
| `0x0045b730` | `FUN_0045b730` | inferred.locality | 地址相邻于 FUN_0045ae50（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045ae50 @0x0045ae50 |
| `0x0045b770` | `FUN_0045b770` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 117B |
| `0x0045b780` | `FUN_0045b780` | stub.forward | 单跳转发到 FUN_0045b780 | [观察] 唯一调用，2 个实参 |
| `0x0045b790` | `FUN_0045b790` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045b990` | `FUN_0045b990` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0045c200` | `FUN_0045c200` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045c3c0` | `FUN_0045c3c0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045c590` | `FUN_0045c590` | stub.forward | 单跳转发到 FUN_0045c590 | [观察] 唯一调用，2 个实参 |
| `0x0045c5c0` | `FUN_0045c5c0` | stub.forward | 单跳转发到 FUN_0045c5c0 | [观察] 唯一调用，2 个实参 |
| `0x0045c5f0` | `FUN_0045c5f0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045c640` | `FUN_0045c640` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045c6e0` | `FUN_0045c6e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045c7e0` | `FUN_0045c7e0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045c800` | `FUN_0045c800` | inferred.locality | 地址相邻于 FUN_0045c7e0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045c7e0 @0x0045c7e0 |
| `0x0045c8a0` | `FUN_0045c8a0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045c8c0` | `FUN_0045c8c0` | inferred.locality | 地址相邻于 FUN_0045c8a0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045c8a0 @0x0045c8a0 |
| `0x0045c960` | `FUN_0045c960` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045c980` | `FUN_0045c980` | inferred.locality | 地址相邻于 FUN_0045c960（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045c960 @0x0045c960 |
| `0x0045ca20` | `FUN_0045ca20` | inferred.locality | 地址相邻于 FUN_0045c960（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045c960 @0x0045c960 |
| `0x0045ca40` | `FUN_0045ca40` | inferred.locality | 地址相邻于 FUN_0045c960（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045c960 @0x0045c960 |
| `0x0045cae0` | `FUN_0045cae0` | inferred.locality | 地址相邻于 FUN_0045c960（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045c960 @0x0045c960 |
| `0x0045cb00` | `FUN_0045cb00` | inferred.locality | 地址相邻于 FUN_0045c960（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045c960 @0x0045c960 |
| `0x0045cba0` | `FUN_0045cba0` | inferred.locality | 地址相邻于 FUN_0045cd20（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045cd20 @0x0045cd20 |
| `0x0045cbc0` | `FUN_0045cbc0` | inferred.locality | 地址相邻于 FUN_0045cd20（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045cd20 @0x0045cd20 |
| `0x0045cc60` | `FUN_0045cc60` | inferred.locality | 地址相邻于 FUN_0045cd20（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045cd20 @0x0045cd20 |
| `0x0045cc80` | `FUN_0045cc80` | inferred.locality | 地址相邻于 FUN_0045cd20（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045cd20 @0x0045cd20 |
| `0x0045cd20` | `FUN_0045cd20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045cde0` | `FUN_0045cde0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045cea0` | `FUN_0045cea0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045cec0` | `FUN_0045cec0` | inferred.locality | 地址相邻于 FUN_0045cea0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045cea0 @0x0045cea0 |
| `0x0045cf60` | `FUN_0045cf60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045d020` | `FUN_0045d020` | inferred.locality | 地址相邻于 FUN_0045cf60（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045cf60 @0x0045cf60 |
| `0x0045d0c0` | `FUN_0045d0c0` | inferred.locality | 地址相邻于 FUN_0045cf60（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045cf60 @0x0045cf60 |
| `0x0045d160` | `FUN_0045d160` | inferred.locality | 地址相邻于 FUN_0045d200（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045d200 @0x0045d200 |
| `0x0045d200` | `FUN_0045d200` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045d220` | `FUN_0045d220` | inferred.locality | 地址相邻于 FUN_0045d200（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045d200 @0x0045d200 |
| `0x0045d2c0` | `FUN_0045d2c0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045d330` | `FUN_0045d330` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045d3a0` | `FUN_0045d3a0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045d410` | `FUN_0045d410` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045d440` | `FUN_0045d440` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0045d470` | `FUN_0045d470` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045d530` | `FUN_0045d530` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x0045d560` | `FUN_0045d560` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 170B |
| `0x0045d580` | `FUN_0045d580` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 229B |
| `0x0045d5b0` | `FUN_0045d5b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045d640` | `FUN_0045d640` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×13 |
| `0x0045d7a0` | `FUN_0045d7a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0045d8c0` | `FUN_0045d8c0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×13 |
| `0x0045da20` | `FUN_0045da20` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045daa0` | `FUN_0045daa0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045db20` | `FUN_0045db20` | inferred.locality | 地址相邻于 FUN_0045daa0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045daa0 @0x0045daa0 |
| `0x0045dc10` | `FUN_0045dc10` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045dc40` | `FUN_0045dc40` | stub.forward | 单跳转发到 FUN_0045dc40 | [观察] 唯一调用，2 个实参 |
| `0x0045dc90` | `FUN_0045dc90` | stub.forward | 单跳转发到 FUN_0045dc90 | [观察] 唯一调用，2 个实参 |
| `0x0045dce0` | `FUN_0045dce0` | stub.forward | 单跳转发到 FUN_0045dce0 | [观察] 唯一调用，2 个实参 |
| `0x0045dd30` | `FUN_0045dd30` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0045ded0` | `FUN_0045ded0` | inferred.locality | 地址相邻于 FUN_0045dd30（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045dd30 @0x0045dd30 |
| `0x0045df30` | `FUN_0045df30` | inferred.locality | 地址相邻于 FUN_0045dd30（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045dd30 @0x0045dd30 |
| `0x0045df50` | `FUN_0045df50` | inferred.locality | 地址相邻于 FUN_0045dd30（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045dd30 @0x0045dd30 |
| `0x0045dfc0` | `FUN_0045dfc0` | inferred.locality | 地址相邻于 FUN_0045e050（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045e050 @0x0045e050 |
| `0x0045dfe0` | `FUN_0045dfe0` | inferred.locality | 地址相邻于 FUN_0045e050（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045e050 @0x0045e050 |
| `0x0045e050` | `FUN_0045e050` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x0045e0e0` | `FUN_0045e0e0` | inferred.locality | 地址相邻于 FUN_0045e050（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045e050 @0x0045e050 |
| `0x0045e120` | `FUN_0045e120` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0045e180` | `FUN_0045e180` | inferred.locality | 地址相邻于 FUN_0045e120（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045e120 @0x0045e120 |
| `0x0045e1a0` | `FUN_0045e1a0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0045e1e0` | `reset<__ExceptionPtr>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x0045e220` | `reset<__ExceptionPtr>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x0045e260` | `reset<__ExceptionPtr>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x0045e2a0` | `reset<__ExceptionPtr>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x0045e2e0` | `reset<__ExceptionPtr>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x0045e320` | `FUN_0045e320` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0045e360` | `FUN_0045e360` | inferred.locality | 地址相邻于 FUN_0045e320（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045e320 @0x0045e320 |
| `0x0045e3c0` | `FUN_0045e3c0` | inferred.locality | 地址相邻于 FUN_0045e320（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045e320 @0x0045e320 |
| `0x0045e470` | `FUN_0045e470` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 153B |
| `0x0045e490` | `FUN_0045e490` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 153B |
| `0x0045e4b0` | `FUN_0045e4b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 153B |
| `0x0045e4d0` | `FUN_0045e4d0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x0045e610` | `FUN_0045e610` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x0045e750` | `FUN_0045e750` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x0045e890` | `FUN_0045e890` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045e8b0` | `FUN_0045e8b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045e8d0` | `FUN_0045e8d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045e8f0` | `FUN_0045e8f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045e910` | `FUN_0045e910` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045e930` | `FUN_0045e930` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045e950` | `FUN_0045e950` | stub.forward | 单跳转发到 FUN_0045e950 | [观察] 唯一调用，2 个实参 |
| `0x0045e990` | `FUN_0045e990` | inferred.locality | 地址相邻于 FUN_0045e930（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045e930 @0x0045e930 |
| `0x0045e9d0` | `FUN_0045e9d0` | inferred.locality | 地址相邻于 FUN_0045ea30（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045ea30 @0x0045ea30 |
| `0x0045ea10` | `FUN_0045ea10` | inferred.locality | 地址相邻于 FUN_0045ea30（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045ea30 @0x0045ea30 |
| `0x0045ea30` | `FUN_0045ea30` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045ea80` | `FUN_0045ea80` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045ead0` | `FUN_0045ead0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045eb20` | `FUN_0045eb20` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0045ebb0` | `FUN_0045ebb0` | inferred.locality | 地址相邻于 FUN_0045eb20（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045eb20 @0x0045eb20 |
| `0x0045ec30` | `FUN_0045ec30` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x0045ec60` | `FUN_0045ec60` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0045ecf0` | `FUN_0045ecf0` | inferred.locality | 地址相邻于 FUN_0045ec60（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045ec60 @0x0045ec60 |
| `0x0045ed70` | `FUN_0045ed70` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x0045eda0` | `FUN_0045eda0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0045ee30` | `FUN_0045ee30` | inferred.locality | 地址相邻于 FUN_0045eda0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045eda0 @0x0045eda0 |
| `0x0045eeb0` | `FUN_0045eeb0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x0045eee0` | `FUN_0045eee0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0045ef70` | `FUN_0045ef70` | inferred.locality | 地址相邻于 FUN_0045eee0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045eee0 @0x0045eee0 |
| `0x0045eff0` | `FUN_0045eff0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x0045f020` | `FUN_0045f020` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0045f110` | `FUN_0045f110` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0045f200` | `FUN_0045f200` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0045f2f0` | `FUN_0045f2f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0045f3e0` | `FUN_0045f3e0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045f490` | `FUN_0045f490` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045f540` | `FUN_0045f540` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045f5f0` | `FUN_0045f5f0` | inferred.locality | 地址相邻于 FUN_0045f540（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045f540 @0x0045f540 |
| `0x0045f670` | `FUN_0045f670` | inferred.locality | 地址相邻于 FUN_0045f540（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045f540 @0x0045f540 |
| `0x0045f6f0` | `FUN_0045f6f0` | inferred.locality | 地址相邻于 FUN_0045f780（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045f780 @0x0045f780 |
| `0x0045f780` | `FUN_0045f780` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045f830` | `FUN_0045f830` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045f860` | `FUN_0045f860` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0045f930` | `FUN_0045f930` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 291B |
| `0x0045f980` | `FUN_0045f980` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 350B |
| `0x0045f9e0` | `FUN_0045f9e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045fa10` | `FUN_0045fa10` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0045fa30` | `swap<>` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0045fa70` | `swap<>` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0045fab0` | `FUN_0045fab0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0045fb00` | `FUN_0045fb00` | inferred.locality | 地址相邻于 FUN_0045fab0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045fab0 @0x0045fab0 |
| `0x0045fb20` | `FUN_0045fb20` | inferred.locality | 地址相邻于 FUN_0045fb70（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045fb70 @0x0045fb70 |
| `0x0045fb70` | `FUN_0045fb70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0045fbd0` | `FUN_0045fbd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0045fc60` | `FUN_0045fc60` | inferred.locality | 地址相邻于 FUN_0045fbd0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045fbd0 @0x0045fbd0 |
| `0x0045fc80` | `FUN_0045fc80` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045fcb0` | `FUN_0045fcb0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045fce0` | `FUN_0045fce0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045fd20` | `FUN_0045fd20` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045fd60` | `FUN_0045fd60` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045fda0` | `FUN_0045fda0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045fdd0` | `FUN_0045fdd0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045fe10` | `FUN_0045fe10` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045fe50` | `FUN_0045fe50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 193B |
| `0x0045fe70` | `FUN_0045fe70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 331B |
| `0x0045fec0` | `FUN_0045fec0` | inferred.locality | 地址相邻于 FUN_0045ff30（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045ff30 @0x0045ff30 |
| `0x0045ff30` | `FUN_0045ff30` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0045ffe0` | `FUN_0045ffe0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 159B |

#### 段 `0x00460000`–`0x0046ffff` — 652 个函数

| 地址 | 名称 | 类别 | 职责 | 证据 |
|---|---|---|---|---|
| `0x00460010` | `FUN_00460010` | inferred.locality | 地址相邻于 FUN_0045ff30（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045ff30 @0x0045ff30 |
| `0x00460080` | `FUN_00460080` | inferred.locality | 地址相邻于 FUN_0045ff30（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045ff30 @0x0045ff30 |
| `0x004600c0` | `FUN_004600c0` | inferred.locality | 地址相邻于 FUN_0045ff30（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045ff30 @0x0045ff30 |
| `0x00460100` | `FUN_00460100` | inferred.locality | 地址相邻于 FUN_0045ff30（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045ff30 @0x0045ff30 |
| `0x00460140` | `FUN_00460140` | inferred.locality | 地址相邻于 FUN_0045ff30（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0045ff30 @0x0045ff30 |
| `0x00460180` | `FUN_00460180` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 179B |
| `0x004601a0` | `FUN_004601a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 173B |
| `0x004601d0` | `FUN_004601d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 173B |
| `0x00460200` | `FUN_00460200` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 173B |
| `0x00460230` | `FUN_00460230` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 173B |
| `0x00460260` | `FUN_00460260` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 173B |
| `0x00460290` | `FUN_00460290` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 173B |
| `0x004602c0` | `FUN_004602c0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004602d0` | `FUN_004602d0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004602e0` | `FUN_004602e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x00460320` | `FUN_00460320` | stub.forward | 单跳转发到 FUN_00460320 | [观察] 唯一调用，1 个实参 |
| `0x00460340` | `FUN_00460340` | inferred.locality | 地址相邻于 FUN_00460690（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00460690 @0x00460690 |
| `0x00460690` | `FUN_00460690` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004606d0` | `FUN_004606d0` | inferred.locality | 地址相邻于 FUN_00460690（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00460690 @0x00460690 |
| `0x00460730` | `FUN_00460730` | inferred.locality | 地址相邻于 FUN_00460690（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00460690 @0x00460690 |
| `0x00460780` | `FUN_00460780` | inferred.locality | 地址相邻于 FUN_004607b0（类别 boost.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004607b0 @0x004607b0 |
| `0x00460790` | `FUN_00460790` | inferred.locality | 地址相邻于 FUN_004607b0（类别 boost.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004607b0 @0x004607b0 |
| `0x004607b0` | `FUN_004607b0` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004607f0` | `FUN_004607f0` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00460840` | `FUN_00460840` | inferred.locality | 地址相邻于 FUN_004607f0（类别 boost.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004607f0 @0x004607f0 |
| `0x00460860` | `FUN_00460860` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004608a0` | `FUN_004608a0` | inferred.locality | 地址相邻于 FUN_00460860（类别 boost.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00460860 @0x00460860 |
| `0x004608c0` | `FUN_004608c0` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00460900` | `FUN_00460900` | inferred.locality | 地址相邻于 FUN_004608c0（类别 boost.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004608c0 @0x004608c0 |
| `0x00460910` | `FUN_00460910` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00460960` | `FUN_00460960` | inferred.locality | 地址相邻于 FUN_00460910（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00460910 @0x00460910 |
| `0x00460970` | `FUN_00460970` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004609c0` | `FUN_004609c0` | inferred.locality | 地址相邻于 FUN_00460970（类别 boost.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00460970 @0x00460970 |
| `0x004609e0` | `FUN_004609e0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00460a20` | `FUN_00460a20` | inferred.locality | 地址相邻于 FUN_004609e0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004609e0 @0x004609e0 |
| `0x00460a30` | `FUN_00460a30` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00460a80` | `FUN_00460a80` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00460b00` | `FUN_00460b00` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00460b90` | `FUN_00460b90` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00460c20` | `FUN_00460c20` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00460ea0` | `FUN_00460ea0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00461070` | `FUN_00461070` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004611c0` | `<>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004611f0` | `FUN_004611f0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00461220` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x00461260` | `FUN_00461260` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 166B |
| `0x00461280` | `FUN_00461280` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004612e0` | `FUN_004612e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 169B |
| `0x00461300` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x00461330` | `FID_conflict:_String_const_iterator<st` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004613a0` | `FID_conflict:_String_iterator<std::_St` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004613c0` | `FUN_004613c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 234B |
| `0x00461400` | `_Func_class<>` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00461420` | `FUN_00461420` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 154B |
| `0x00461440` | `FUN_00461440` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00461470` | `FUN_00461470` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004614a0` | `FUN_004614a0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004614d0` | `FUN_004614d0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00461500` | `FUN_00461500` | boost.coroutine | boost.coroutine 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00461530` | `FUN_00461530` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00461560` | `FUN_00461560` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00461590` | `FUN_00461590` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00461610` | `FUN_00461610` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00461640` | `FUN_00461640` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00461680` | `FUN_00461680` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004616b0` | `FUN_004616b0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004616f0` | `FUN_004616f0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00461730` | `FUN_00461730` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00461770` | `FUN_00461770` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004617b0` | `FUN_004617b0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00461800` | `FUN_00461800` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00461840` | `FUN_00461840` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00461890` | `FUN_00461890` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00461910` | `FUN_00461910` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00461990` | `FUN_00461990` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00461a10` | `FUN_00461a10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 216B |
| `0x00461a40` | `FUN_00461a40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 216B |
| `0x00461a70` | `FUN_00461a70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 153B |
| `0x00461a90` | `FUN_00461a90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 167B |
| `0x00461ab0` | `FUN_00461ab0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 184B |
| `0x00461ae0` | `FUN_00461ae0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 184B |
| `0x00461b10` | `FUN_00461b10` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00461b50` | `FUN_00461b50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 217B |
| `0x00461b70` | `FUN_00461b70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 210B |
| `0x00461b90` | `FUN_00461b90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00461c60` | `FUN_00461c60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00461ce0` | `FUN_00461ce0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00461d40` | `FUN_00461d40` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00461e10` | `FUN_00461e10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 266B |
| `0x00461e30` | `FUN_00461e30` | boost.beast.http | boost.beast.http 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00461f00` | `FUN_00461f00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00461f40` | `FUN_00461f40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00461fc0` | `FUN_00461fc0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00462000` | `FID_conflict:_String_const_iterator<st` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00462030` | `_String_const_iterator<>` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00462050` | `FUN_00462050` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004620e0` | `FUN_004620e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004621f0` | `FUN_004621f0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00462210` | `FUN_00462210` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00462230` | `FUN_00462230` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00462250` | `_Wrap_alloc<_StaticAllocator<std::_Ref` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004622a0` | `FID_conflict:_Callable_base<<lambda_9a` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004622d0` | `FUN_004622d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00462340` | `FUN_00462340` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004623e0` | `FUN_004623e0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00462410` | `FUN_00462410` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004624a0` | `FUN_004624a0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00462580` | `FUN_00462580` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 154B |
| `0x004625a0` | `FUN_004625a0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00462620` | `FUN_00462620` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004626a0` | `FUN_004626a0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00462720` | `FUN_00462720` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00462760` | `FUN_00462760` | inferred.locality | 地址相邻于 FUN_00462720（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00462720 @0x00462720 |
| `0x004627a0` | `FUN_004627a0` | inferred.locality | 地址相邻于 FUN_00462720（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00462720 @0x00462720 |
| `0x004627e0` | `FUN_004627e0` | inferred.locality | 地址相邻于 FUN_00462870（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00462870 @0x00462870 |
| `0x00462820` | `FUN_00462820` | inferred.locality | 地址相邻于 FUN_00462870（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00462870 @0x00462870 |
| `0x00462870` | `FUN_00462870` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004628b0` | `FUN_004628b0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004628f0` | `FUN_004628f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 321B |
| `0x00462930` | `FUN_00462930` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 321B |
| `0x00462970` | `FUN_00462970` | inferred.locality | 地址相邻于 FUN_004629f0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004629f0 @0x004629f0 |
| `0x004629b0` | `FUN_004629b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 326B |
| `0x004629f0` | `FUN_004629f0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00462a40` | `FUN_00462a40` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00462a90` | `FUN_00462a90` | inferred.locality | 地址相邻于 FUN_00462a40（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00462a40 @0x00462a40 |
| `0x00462ae0` | `FUN_00462ae0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 389B |
| `0x00462b20` | `FUN_00462b20` | inferred.locality | 地址相邻于 FUN_00462a40（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00462a40 @0x00462a40 |
| `0x00462b70` | `FUN_00462b70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 389B |
| `0x00462bc0` | `FUN_00462bc0` | inferred.locality | 地址相邻于 FUN_00462a40（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00462a40 @0x00462a40 |
| `0x00462c10` | `FUN_00462c10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 389B |
| `0x00462c60` | `FUN_00462c60` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 479B，2 处调用 |
| `0x00462cb0` | `FUN_00462cb0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 403B，2 处调用 |
| `0x00462d00` | `FUN_00462d00` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 415B，2 处调用 |
| `0x00462d50` | `FUN_00462d50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00462da0` | `FUN_00462da0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 415B，2 处调用 |
| `0x00462df0` | `FUN_00462df0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00462e40` | `FUN_00462e40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 415B，2 处调用 |
| `0x00462e90` | `FUN_00462e90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00462ee0` | `FUN_00462ee0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 415B，2 处调用 |
| `0x00462f30` | `FUN_00462f30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00462f70` | `FUN_00462f70` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 410B，2 处调用 |
| `0x00462fc0` | `FUN_00462fc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00463000` | `FUN_00463000` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 415B，2 处调用 |
| `0x00463050` | `FUN_00463050` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x004630a0` | `FUN_004630a0` | inferred.locality | 地址相邻于 FUN_00463250（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463250 @0x00463250 |
| `0x004630f0` | `FUN_004630f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x00463140` | `FUN_00463140` | inferred.locality | 地址相邻于 FUN_00463250（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463250 @0x00463250 |
| `0x00463190` | `FUN_00463190` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 389B |
| `0x004631e0` | `FUN_004631e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 292B |
| `0x00463220` | `FUN_00463220` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 279B |
| `0x00463250` | `FUN_00463250` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00463270` | `FUN_00463270` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004632b0` | `FUN_004632b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00463340` | `FUN_00463340` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00463360` | `FUN_00463360` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004633b0` | `FUN_004633b0` | inferred.locality | 地址相邻于 FUN_00463360（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463360 @0x00463360 |
| `0x00463410` | `FUN_00463410` | inferred.locality | 地址相邻于 FUN_00463360（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463360 @0x00463360 |
| `0x00463470` | `FUN_00463470` | inferred.locality | 地址相邻于 FUN_00463360（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463360 @0x00463360 |
| `0x004634d0` | `FUN_004634d0` | inferred.locality | 地址相邻于 FUN_00463360（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463360 @0x00463360 |
| `0x00463530` | `FUN_00463530` | inferred.locality | 地址相邻于 FUN_00463360（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463360 @0x00463360 |
| `0x00463590` | `FUN_00463590` | inferred.locality | 地址相邻于 FUN_00463360（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463360 @0x00463360 |
| `0x004635f0` | `FUN_004635f0` | inferred.locality | 地址相邻于 COleDateTime（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = COleDateTime @0x00463800 |
| `0x00463650` | `FUN_00463650` | inferred.locality | 地址相邻于 COleDateTime（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = COleDateTime @0x00463800 |
| `0x004636e0` | `FUN_004636e0` | inferred.locality | 地址相邻于 COleDateTime（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = COleDateTime @0x00463800 |
| `0x00463720` | `FUN_00463720` | inferred.locality | 地址相邻于 COleDateTime（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = COleDateTime @0x00463800 |
| `0x00463770` | `FUN_00463770` | inferred.locality | 地址相邻于 COleDateTime（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = COleDateTime @0x00463800 |
| `0x00463800` | `COleDateTime` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = COleDateTime |
| `0x00463830` | `FUN_00463830` | inferred.locality | 地址相邻于 COleDateTime（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = COleDateTime @0x00463800 |
| `0x00463870` | `FUN_00463870` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 187B |
| `0x00463890` | `FUN_00463890` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 281B |
| `0x004638c0` | `FUN_004638c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 362B |
| `0x00463900` | `CStringT<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = CStringT&lt;&gt; |
| `0x00463930` | `FUN_00463930` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 281B |
| `0x00463960` | `FUN_00463960` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 187B |
| `0x00463980` | `FUN_00463980` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 175B |
| `0x004639a0` | `FUN_004639a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 187B |
| `0x004639c0` | `FUN_004639c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 175B |
| `0x004639e0` | `FUN_004639e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 187B |
| `0x00463a00` | `FUN_00463a00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 366B |
| `0x00463a30` | `FUN_00463a30` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 817B，3 处调用 |
| `0x00463ad0` | `FUN_00463ad0` | inferred.locality | 地址相邻于 FUN_00463e50（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463e50 @0x00463e50 |
| `0x00463b70` | `FUN_00463b70` | inferred.locality | 地址相邻于 FUN_00463e50（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463e50 @0x00463e50 |
| `0x00463c10` | `FUN_00463c10` | inferred.locality | 地址相邻于 FUN_00463e50（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463e50 @0x00463e50 |
| `0x00463ca0` | `FUN_00463ca0` | inferred.locality | 地址相邻于 FUN_00463e50（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463e50 @0x00463e50 |
| `0x00463d30` | `FUN_00463d30` | inferred.locality | 地址相邻于 FUN_00463e50（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463e50 @0x00463e50 |
| `0x00463dc0` | `FUN_00463dc0` | inferred.locality | 地址相邻于 FUN_00463e50（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463e50 @0x00463e50 |
| `0x00463e50` | `FUN_00463e50` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00463ea0` | `FUN_00463ea0` | inferred.locality | 地址相邻于 FUN_00463e50（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463e50 @0x00463e50 |
| `0x00463f00` | `FUN_00463f00` | inferred.locality | 地址相邻于 FUN_00463e50（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463e50 @0x00463e50 |
| `0x00463f60` | `FUN_00463f60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 312B |
| `0x00463fb0` | `FUN_00463fb0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00464010` | `FUN_00464010` | inferred.locality | 地址相邻于 FUN_00463fb0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463fb0 @0x00463fb0 |
| `0x00464060` | `FUN_00464060` | inferred.locality | 地址相邻于 FUN_00463fb0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00463fb0 @0x00463fb0 |
| `0x004640b0` | `FUN_004640b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 258B |
| `0x004640f0` | `FUN_004640f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 398B |
| `0x00464130` | `FUN_00464130` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 375B |
| `0x00464170` | `FUN_00464170` | stub.forward | 单跳转发到 FUN_00464170 | [观察] 唯一调用，3 个实参 |
| `0x00464220` | `FUN_00464220` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004642f0` | `FUN_004642f0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004643c0` | `FUN_004643c0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00464440` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×55 |
| `0x00464550` | `FUN_00464550` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00464620` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×37 |
| `0x00464730` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×55 |
| `0x00464840` | `FUN_00464840` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00464910` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×37 |
| `0x00464a20` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×55 |
| `0x00464b30` | `FUN_00464b30` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00464c00` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×37 |
| `0x00464d10` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×55 |
| `0x00464e20` | `FUN_00464e20` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00464ef0` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×37 |
| `0x00465000` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×55 |
| `0x00465110` | `FUN_00465110` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x004651e0` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×37 |
| `0x004652f0` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×55 |
| `0x00465400` | `FUN_00465400` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x004654d0` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×37 |
| `0x004655e0` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×55 |
| `0x004656f0` | `FUN_004656f0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x004657c0` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×37 |
| `0x004658d0` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×55 |
| `0x004659e0` | `FUN_004659e0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00465ab0` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×37 |
| `0x00465bc0` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×55 |
| `0x00465cd0` | `FUN_00465cd0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00465da0` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×37 |
| `0x00465eb0` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×55 |
| `0x00465fc0` | `FUN_00465fc0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00466090` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×37 |
| `0x004661a0` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×55 |
| `0x004662b0` | `FUN_004662b0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00466380` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×37 |
| `0x00466490` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×55 |
| `0x004665a0` | `FUN_004665a0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00466670` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×37 |
| `0x00466780` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×55 |
| `0x00466890` | `FUN_00466890` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00466960` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×37 |
| `0x00466a70` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×55 |
| `0x00466b80` | `FUN_00466b80` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00466c50` | `clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×37 |
| `0x00466d60` | `FUN_00466d60` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00466e40` | `FUN_00466e40` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00466f10` | `FUN_00466f10` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00466ff0` | `FUN_00466ff0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00467060` | `FUN_00467060` | inferred.locality | 地址相邻于 FUN_00466ff0（类别 boost.beast.websocket），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00466ff0 @0x00466ff0 |
| `0x004670c0` | `FUN_004670c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 368B |
| `0x00467110` | `FUN_00467110` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 399B |
| `0x00467160` | `FUN_00467160` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 361B |
| `0x004671b0` | `FUN_004671b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 399B |
| `0x00467200` | `FUN_00467200` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 198B |
| `0x00467220` | `FUN_00467220` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004672a0` | `FUN_004672a0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00467310` | `FUN_00467310` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004673b0` | `FUN_004673b0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00467450` | `FUN_00467450` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004674e0` | `FUN_004674e0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00467570` | `FUN_00467570` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004675f0` | `FUN_004675f0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00467680` | `FUN_00467680` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00467710` | `FUN_00467710` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00467790` | `FUN_00467790` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00467820` | `FUN_00467820` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004678b0` | `FUN_004678b0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00467930` | `FUN_00467930` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004679c0` | `FUN_004679c0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00467a50` | `FUN_00467a50` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00467ad0` | `FUN_00467ad0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00467b60` | `FUN_00467b60` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00467bf0` | `FUN_00467bf0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00467c70` | `FUN_00467c70` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00467d00` | `FUN_00467d00` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00467d90` | `FUN_00467d90` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00467e10` | `FUN_00467e10` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00467ea0` | `FUN_00467ea0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00467f30` | `FUN_00467f30` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00467fc0` | `FUN_00467fc0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468050` | `FUN_00468050` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004680e0` | `FUN_004680e0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00468160` | `FUN_00468160` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004681f0` | `FUN_004681f0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468280` | `FUN_00468280` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00468300` | `FUN_00468300` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468390` | `FUN_00468390` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468420` | `FUN_00468420` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004684a0` | `FUN_004684a0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468530` | `FUN_00468530` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004685c0` | `FUN_004685c0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00468640` | `FUN_00468640` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004686d0` | `FUN_004686d0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468760` | `FUN_00468760` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004687e0` | `FUN_004687e0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468870` | `FUN_00468870` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468900` | `FUN_00468900` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00468980` | `FUN_00468980` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468a10` | `FUN_00468a10` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468aa0` | `FUN_00468aa0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00468b20` | `FUN_00468b20` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468bb0` | `FUN_00468bb0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468c40` | `FUN_00468c40` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468ce0` | `FUN_00468ce0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 141B |
| `0x00468d00` | `FUN_00468d00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 177B |
| `0x00468d20` | `FUN_00468d20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468d60` | `FUN_00468d60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468d90` | `FUN_00468d90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468db0` | `FUN_00468db0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x00468dd0` | `FUN_00468dd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 196B |
| `0x00468df0` | `FUN_00468df0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468e30` | `FUN_00468e30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468e70` | `FUN_00468e70` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00468ea0` | `FUN_00468ea0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00468ed0` | `FUN_00468ed0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00468f00` | `FUN_00468f00` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00468f30` | `FUN_00468f30` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468f60` | `FUN_00468f60` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00468f90` | `FUN_00468f90` | inferred.locality | 地址相邻于 FUN_00468f60（类别 boost.asio），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00468f60 @0x00468f60 |
| `0x00469010` | `FUN_00469010` | inferred.locality | 地址相邻于 FUN_00468f60（类别 boost.asio），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00468f60 @0x00468f60 |
| `0x00469090` | `FUN_00469090` | inferred.locality | 地址相邻于 FUN_00469110（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00469110 @0x00469110 |
| `0x00469110` | `FUN_00469110` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469190` | `FUN_00469190` | inferred.locality | 地址相邻于 FUN_00469110（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00469110 @0x00469110 |
| `0x00469210` | `FUN_00469210` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 250B |
| `0x00469240` | `FUN_00469240` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 210B |
| `0x00469270` | `FUN_00469270` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 225B |
| `0x004692a0` | `FUN_004692a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 205B |
| `0x004692d0` | `FUN_004692d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 204B |
| `0x00469300` | `FUN_00469300` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 166B |
| `0x00469320` | `FUN_00469320` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 195B |
| `0x00469350` | `FUN_00469350` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 166B |
| `0x00469370` | `FUN_00469370` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004693a0` | `FUN_004693a0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004693d0` | `FUN_004693d0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469400` | `FUN_00469400` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469420` | `FUN_00469420` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x00469450` | `FUN_00469450` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x00469480` | `FUN_00469480` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004694c0` | `FUN_004694c0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469500` | `FUN_00469500` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469540` | `FUN_00469540` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469580` | `FUN_00469580` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004695c0` | `FUN_004695c0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469600` | `FUN_00469600` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469640` | `FUN_00469640` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469680` | `FUN_00469680` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004696c0` | `FUN_004696c0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469700` | `FUN_00469700` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469740` | `FUN_00469740` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469780` | `FUN_00469780` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004697c0` | `FUN_004697c0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469800` | `FUN_00469800` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469840` | `FUN_00469840` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469880` | `FUN_00469880` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00469930` | `FUN_00469930` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004699c0` | `FUN_004699c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00469a00` | `FUN_00469a00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469a30` | `FUN_00469a30` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469a60` | `FUN_00469a60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00469ab0` | `FUN_00469ab0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x00469c40` | `FUN_00469c40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x00469c60` | `FUN_00469c60` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00469cd0` | `FUN_00469cd0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00469d40` | `FUN_00469d40` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00469d70` | `FUN_00469d70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 182B |
| `0x00469d90` | `FUN_00469d90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 219B |
| `0x00469db0` | `FUN_00469db0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 215B |
| `0x00469dd0` | `FUN_00469dd0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00469e00` | `FUN_00469e00` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00469e30` | `FUN_00469e30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 179B |
| `0x00469e60` | `FUN_00469e60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 259B |
| `0x00469e90` | `FUN_00469e90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00469f30` | `FUN_00469f30` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00469f90` | `FUN_00469f90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00469fb0` | `FUN_00469fb0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00469fe0` | `FUN_00469fe0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 210B |
| `0x0046a010` | `FUN_0046a010` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046a040` | `FUN_0046a040` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 151B |
| `0x0046a060` | `FUN_0046a060` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0046a0c0` | `FUN_0046a0c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0046a100` | `FUN_0046a100` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 139B |
| `0x0046a120` | `FUN_0046a120` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 264B |
| `0x0046a160` | `lock_guard<std::mutex>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x0046a190` | `FUN_0046a190` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 176B |
| `0x0046a1b0` | `FUN_0046a1b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046a1d0` | `FUN_0046a1d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046a1f0` | `SafeSQueue<>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046a220` | `FUN_0046a220` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046a250` | `FUN_0046a250` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046a270` | `FUN_0046a270` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 193B |
| `0x0046a2a0` | `FUN_0046a2a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 210B |
| `0x0046a2d0` | `FUN_0046a2d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 376B |
| `0x0046a320` | `FUN_0046a320` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x0046a340` | `FUN_0046a340` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 228B |
| `0x0046a370` | `FUN_0046a370` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046a3a0` | `FUN_0046a3a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x0046a3d0` | `FUN_0046a3d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 123B |
| `0x0046a3f0` | `FUN_0046a3f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046a460` | `FUN_0046a460` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046a490` | `<>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046a4c0` | `ostreambuf_iterator<char,std::char_tra` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×13 |
| `0x0046a4e0` | `FUN_0046a4e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 159B |
| `0x0046a500` | `FUN_0046a500` | boost.beast.http | boost.beast.http 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046a5c0` | `FUN_0046a5c0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046a5f0` | `FUN_0046a5f0` | boost.coroutine | boost.coroutine 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046a650` | `FUN_0046a650` | boost.coroutine | boost.coroutine 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046a680` | `FUN_0046a680` | boost.coroutine | boost.coroutine 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046a6e0` | `FUN_0046a6e0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0046a790` | `FUN_0046a790` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0046a840` | `FUN_0046a840` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0046a8f0` | `FUN_0046a8f0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0046a9a0` | `FUN_0046a9a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046a9c0` | `CMFCScanlinerBitmap` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0046aa20` | `FUN_0046aa20` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046aaa0` | `FUN_0046aaa0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046ab20` | `FUN_0046ab20` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046aba0` | `FUN_0046aba0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046aca0` | `FUN_0046aca0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046ad80` | `FUN_0046ad80` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046adf0` | `FUN_0046adf0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046ae90` | `FUN_0046ae90` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046aec0` | `FUN_0046aec0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 151B |
| `0x0046aee0` | `FUN_0046aee0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x0046af20` | `shared_ptr<__ExceptionPtr>` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046af80` | `shared_ptr<__ExceptionPtr>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x0046afd0` | `FUN_0046afd0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0046aff0` | `shared_ptr<__ExceptionPtr>` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046b050` | `shared_ptr<__ExceptionPtr>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x0046b0a0` | `FUN_0046b0a0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0046b0c0` | `FUN_0046b0c0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046b0f0` | `FUN_0046b0f0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046b120` | `FUN_0046b120` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046b150` | `CDataPathProperty` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046b190` | `FUN_0046b190` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0046b1c0` | `FUN_0046b1c0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0046b1f0` | `SafeSQueue<>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046b220` | `FUN_0046b220` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046b2b0` | `FUN_0046b2b0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046b340` | `FUN_0046b340` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046b3d0` | `FUN_0046b3d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0046b400` | `FUN_0046b400` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 224B |
| `0x0046b420` | `FUN_0046b420` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 240B |
| `0x0046b440` | `FUN_0046b440` | boost.beast.core | boost.beast.core 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046b520` | `FUN_0046b520` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0046b550` | `FUN_0046b550` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0046b580` | `FUN_0046b580` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046b5c0` | `FUN_0046b5c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 206B |
| `0x0046b5f0` | `FUN_0046b5f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 212B |
| `0x0046b620` | `FUN_0046b620` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 255B |
| `0x0046b650` | `FUN_0046b650` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046b6b0` | `FUN_0046b6b0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0046b720` | `FUN_0046b720` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 214B |
| `0x0046b740` | `FUN_0046b740` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 184B |
| `0x0046b760` | `FUN_0046b760` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 270B |
| `0x0046b790` | `FUN_0046b790` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046b7d0` | `multi_link_registry<>` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046b810` | `FUN_0046b810` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046b830` | `FUN_0046b830` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0046b890` | `FUN_0046b890` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046b8c0` | `FUN_0046b8c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 165B |
| `0x0046b8e0` | `FUN_0046b8e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 216B |
| `0x0046b910` | `FUN_0046b910` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 208B |
| `0x0046b940` | `FUN_0046b940` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 193B |
| `0x0046b970` | `FUN_0046b970` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x0046b990` | `FUN_0046b990` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x0046b9b0` | `FUN_0046b9b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 164B |
| `0x0046b9d0` | `FUN_0046b9d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 167B |
| `0x0046b9f0` | `FUN_0046b9f0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046ba10` | `FUN_0046ba10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x0046ba30` | `FUN_0046ba30` | stub.forward | 单跳转发到 FUN_0046ba30 | [观察] 唯一调用，1 个实参 |
| `0x0046ba60` | `FUN_0046ba60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 311B |
| `0x0046baa0` | `FUN_0046baa0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 318B |
| `0x0046bae0` | `FUN_0046bae0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 236B |
| `0x0046bb10` | `FUN_0046bb10` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046bb70` | `FUN_0046bb70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 178B |
| `0x0046bba0` | `FUN_0046bba0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 104B |
| `0x0046bbc0` | `FUN_0046bbc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 178B |
| `0x0046bbf0` | `FUN_0046bbf0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 178B |
| `0x0046bc20` | `FUN_0046bc20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 178B |
| `0x0046bc50` | `FUN_0046bc50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 178B |
| `0x0046bc80` | `FUN_0046bc80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 181B |
| `0x0046bcb0` | `FUN_0046bcb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 143B |
| `0x0046bcd0` | `FUN_0046bcd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 178B |
| `0x0046bd00` | `FUN_0046bd00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 140B |
| `0x0046bd20` | `FUN_0046bd20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 129B |
| `0x0046bd40` | `FUN_0046bd40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 129B |
| `0x0046bd60` | `FUN_0046bd60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 180B |
| `0x0046bd90` | `FUN_0046bd90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 212B |
| `0x0046bdb0` | `FUN_0046bdb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 180B |
| `0x0046bde0` | `FUN_0046bde0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 180B |
| `0x0046be10` | `FUN_0046be10` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046bea0` | `FUN_0046bea0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 393B |
| `0x0046bf00` | `FUN_0046bf00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 245B |
| `0x0046bf40` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x0046bf70` | `FUN_0046bf70` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046c040` | `FUN_0046c040` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046c120` | `FUN_0046c120` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046c200` | `FUN_0046c200` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046c2d0` | `FUN_0046c2d0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046c3a0` | `FUN_0046c3a0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046c470` | `FUN_0046c470` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046c540` | `FUN_0046c540` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046c610` | `FUN_0046c610` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046c6d0` | `FUN_0046c6d0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046c790` | `FUN_0046c790` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046c850` | `FUN_0046c850` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046c910` | `FUN_0046c910` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046c9d0` | `FUN_0046c9d0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046ca40` | `FUN_0046ca40` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046cb00` | `FUN_0046cb00` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x0046cbc0` | `FUN_0046cbc0` | inferred.locality | 地址相邻于 FUN_0046cb00（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046cb00 @0x0046cb00 |
| `0x0046cc30` | `FUN_0046cc30` | inferred.locality | 地址相邻于 FUN_0046cb00（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046cb00 @0x0046cb00 |
| `0x0046cca0` | `FUN_0046cca0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 270B |
| `0x0046ccd0` | `FUN_0046ccd0` | inferred.locality | 地址相邻于 FUN_0046cd40（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046cd40 @0x0046cd40 |
| `0x0046cd40` | `FUN_0046cd40` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046cde0` | `FUN_0046cde0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0046ce80` | `FUN_0046ce80` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046cf20` | `FUN_0046cf20` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0046cfc0` | `FUN_0046cfc0` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046d060` | `FUN_0046d060` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046d160` | `FUN_0046d160` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046d200` | `FUN_0046d200` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046d300` | `FUN_0046d300` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046d3a0` | `FUN_0046d3a0` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046d4a0` | `FUN_0046d4a0` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046d540` | `FUN_0046d540` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046d5e0` | `FUN_0046d5e0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046d680` | `FUN_0046d680` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0046d780` | `FUN_0046d780` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046d820` | `FUN_0046d820` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046d920` | `FUN_0046d920` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046d960` | `FUN_0046d960` | inferred.locality | 地址相邻于 FUN_0046d920（类别 boost.beast.websocket），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046d920 @0x0046d920 |
| `0x0046d9b0` | `FUN_0046d9b0` | inferred.locality | 地址相邻于 FUN_0046d920（类别 boost.beast.websocket），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046d920 @0x0046d920 |
| `0x0046da00` | `FUN_0046da00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 384B |
| `0x0046da50` | `FUN_0046da50` | inferred.locality | 地址相邻于 FUN_0046d920（类别 boost.beast.websocket），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046d920 @0x0046d920 |
| `0x0046daa0` | `FUN_0046daa0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 383B |
| `0x0046daf0` | `FUN_0046daf0` | inferred.locality | 地址相邻于 FUN_0046d920（类别 boost.beast.websocket），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046d920 @0x0046d920 |
| `0x0046db40` | `FUN_0046db40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 455B，2 处调用 |
| `0x0046dba0` | `FUN_0046dba0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 412B，4 处调用 |
| `0x0046dbf0` | `FUN_0046dbf0` | inferred.locality | 地址相邻于 FUN_0046de00（类别 boost.beast.websocket），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046de00 @0x0046de00 |
| `0x0046dc50` | `FUN_0046dc50` | inferred.locality | 地址相邻于 FUN_0046de00（类别 boost.beast.websocket），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046de00 @0x0046de00 |
| `0x0046dca0` | `FUN_0046dca0` | inferred.locality | 地址相邻于 FUN_0046de00（类别 boost.beast.websocket），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046de00 @0x0046de00 |
| `0x0046dd00` | `FUN_0046dd00` | inferred.locality | 地址相邻于 FUN_0046de00（类别 boost.beast.websocket），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046de00 @0x0046de00 |
| `0x0046dd50` | `FUN_0046dd50` | inferred.locality | 地址相邻于 FUN_0046de00（类别 boost.beast.websocket），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046de00 @0x0046de00 |
| `0x0046ddb0` | `FUN_0046ddb0` | inferred.locality | 地址相邻于 FUN_0046de00（类别 boost.beast.websocket），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046de00 @0x0046de00 |
| `0x0046de00` | `FUN_0046de00` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046de60` | `FUN_0046de60` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046df80` | `FUN_0046df80` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046dfd0` | `FUN_0046dfd0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0046e0b0` | `_Mutex_base` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0046e0e0` | `_Ref_count_base` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Ref_count_base |
| `0x0046e110` | `_System_error` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046e150` | `FUN_0046e150` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 258B |
| `0x0046e180` | `FUN_0046e180` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0046e1b0` | `FUN_0046e1b0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0046e1d0` | `FUN_0046e1d0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0046e200` | `FUN_0046e200` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0046e230` | `FUN_0046e230` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0046e250` | `FUN_0046e250` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 206B |
| `0x0046e270` | `FUN_0046e270` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046e290` | `SafeSQueue<>` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×15 |
| `0x0046e2c0` | `FUN_0046e2c0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0046e2e0` | `FUN_0046e2e0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046e300` | `FUN_0046e300` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 223B |
| `0x0046e330` | `FUN_0046e330` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 211B |
| `0x0046e360` | `FUN_0046e360` | stub.forward | 单跳转发到 FUN_0046e360 | [观察] 唯一调用，5 个实参 |
| `0x0046e3b0` | `FUN_0046e3b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 278B |
| `0x0046e3e0` | `FUN_0046e3e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046e450` | `FUN_0046e450` | inferred.locality | 地址相邻于 FUN_0046e3e0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046e3e0 @0x0046e3e0 |
| `0x0046e4a0` | `FUN_0046e4a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046e570` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x0046e5a0` | `FUN_0046e5a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 253B |
| `0x0046e5e0` | `FUN_0046e5e0` | inferred.locality | 地址相邻于 FUN_0046e630（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046e630 @0x0046e630 |
| `0x0046e630` | `FUN_0046e630` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046e700` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x0046e730` | `FUN_0046e730` | inferred.locality | 地址相邻于 &lt;&gt;（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = &lt;&gt; @0x0046e700 |
| `0x0046e780` | `FUN_0046e780` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046e850` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x0046e880` | `FUN_0046e880` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 321B |
| `0x0046e8c0` | `FUN_0046e8c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046e970` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x0046e9a0` | `FUN_0046e9a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 217B |
| `0x0046e9d0` | `FUN_0046e9d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 321B |
| `0x0046ea10` | `FUN_0046ea10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046eac0` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x0046eaf0` | `FUN_0046eaf0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 321B |
| `0x0046eb30` | `FUN_0046eb30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046ebe0` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x0046ec10` | `FUN_0046ec10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046ecc0` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x0046ecf0` | `FUN_0046ecf0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 321B |
| `0x0046ed30` | `FUN_0046ed30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046ede0` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x0046ee10` | `FUN_0046ee10` | inferred.locality | 地址相邻于 &lt;&gt;（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = &lt;&gt; @0x0046ede0 |
| `0x0046ee60` | `FUN_0046ee60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046ef20` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x0046ef50` | `FUN_0046ef50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 361B |
| `0x0046ef90` | `FUN_0046ef90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046f040` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x0046f070` | `FUN_0046f070` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x0046f0b0` | `FUN_0046f0b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x0046f0f0` | `FUN_0046f0f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 271B |
| `0x0046f130` | `FUN_0046f130` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x0046f170` | `FUN_0046f170` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x0046f1b0` | `FUN_0046f1b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 271B |
| `0x0046f1f0` | `FUN_0046f1f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x0046f230` | `FUN_0046f230` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x0046f270` | `FUN_0046f270` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 271B |
| `0x0046f2b0` | `FUN_0046f2b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x0046f2f0` | `FUN_0046f2f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x0046f330` | `FUN_0046f330` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 271B |
| `0x0046f370` | `FUN_0046f370` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x0046f3b0` | `FUN_0046f3b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x0046f3f0` | `FUN_0046f3f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 271B |
| `0x0046f430` | `FUN_0046f430` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x0046f470` | `FUN_0046f470` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x0046f4b0` | `FUN_0046f4b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 271B |
| `0x0046f4f0` | `FUN_0046f4f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x0046f530` | `FUN_0046f530` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x0046f570` | `FUN_0046f570` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 271B |
| `0x0046f5b0` | `FUN_0046f5b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 378B |
| `0x0046f5f0` | `FUN_0046f5f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x0046f630` | `FUN_0046f630` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 267B |
| `0x0046f670` | `FUN_0046f670` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 331B |
| `0x0046f6b0` | `FUN_0046f6b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 382B |
| `0x0046f6f0` | `FUN_0046f6f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 277B |
| `0x0046f730` | `GetFormatID` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = GetFormatID |
| `0x0046f760` | `FUN_0046f760` | inferred.locality | 地址相邻于 GetFormatID（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = GetFormatID @0x0046f730 |
| `0x0046f7d0` | `FUN_0046f7d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 233B |
| `0x0046f800` | `FUN_0046f800` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0046f840` | `FUN_0046f840` | inferred.locality | 地址相邻于 GetFormatID（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = GetFormatID @0x0046f730 |
| `0x0046f8b0` | `FUN_0046f8b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 233B |
| `0x0046f8e0` | `FUN_0046f8e0` | inferred.locality | 地址相邻于 GetFormatID（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = GetFormatID @0x0046f730 |
| `0x0046f950` | `FUN_0046f950` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 233B |
| `0x0046f980` | `FUN_0046f980` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 497B，2 处调用 |
| `0x0046f9f0` | `FUN_0046f9f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 232B |
| `0x0046fa20` | `FUN_0046fa20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 266B |
| `0x0046fa50` | `FUN_0046fa50` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 497B，2 处调用 |
| `0x0046fac0` | `FUN_0046fac0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 232B |
| `0x0046faf0` | `FUN_0046faf0` | inferred.locality | 地址相邻于 FUN_0046fc60（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046fc60 @0x0046fc60 |
| `0x0046fb60` | `FUN_0046fb60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 232B |
| `0x0046fb90` | `FUN_0046fb90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 252B |
| `0x0046fbc0` | `FUN_0046fbc0` | inferred.locality | 地址相邻于 FUN_0046fc60（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046fc60 @0x0046fc60 |
| `0x0046fc30` | `FUN_0046fc30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 232B |
| `0x0046fc60` | `FUN_0046fc60` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046fca0` | `FUN_0046fca0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0046fd20` | `FUN_0046fd20` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0046fd60` | `FUN_0046fd60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0046fde0` | `FUN_0046fde0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0046fe00` | `FUN_0046fe00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0046fe80` | `FUN_0046fe80` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0046ff90` | `Getal` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0046ffb0` | `FUN_0046ffb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 212B |
| `0x0046ffd0` | `FUN_0046ffd0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |

#### 段 `0x00470000`–`0x0047ffff` — 818 个函数

| 地址 | 名称 | 类别 | 职责 | 证据 |
|---|---|---|---|---|
| `0x00470010` | `FUN_00470010` | inferred.locality | 地址相邻于 FUN_0046ffd0（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0046ffd0 @0x0046ffd0 |
| `0x00470070` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004700a0` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004700d0` | `FUN_004700d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 167B |
| `0x004700f0` | `FUN_004700f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 175B |
| `0x00470110` | `FUN_00470110` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 167B |
| `0x00470130` | `FUN_00470130` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 167B |
| `0x00470150` | `FUN_00470150` | inferred.locality | 地址相邻于 FUN_00470250（类别 boost.system），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00470250 @0x00470250 |
| `0x004701d0` | `FUN_004701d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 302B |
| `0x00470200` | `FUN_00470200` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 320B |
| `0x00470250` | `FUN_00470250` | boost.system | boost.system 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00470270` | `FUN_00470270` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00470290` | `FUN_00470290` | boost.beast.zlib | boost.beast.zlib 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004702b0` | `FUN_004702b0` | boost.system | boost.system 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004702d0` | `FUN_004702d0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004702f0` | `FUN_004702f0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00470310` | `FUN_00470310` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00470330` | `FUN_00470330` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004703b0` | `FUN_004703b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x004703d0` | `exception_ptr` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00470420` | `exception_ptr` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00470470` | `operator=` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = operator= |
| `0x004704a0` | `FUN_004704a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 195B |
| `0x004704c0` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004704f0` | `FUN_004704f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 212B |
| `0x00470510` | `FUN_00470510` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 174B |
| `0x00470530` | `FUN_00470530` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 214B |
| `0x00470560` | `FUN_00470560` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 276B |
| `0x004705a0` | `FUN_004705a0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00471d60` | `FUN_00471d60` | boost.beast.zlib | boost.beast.zlib 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00472190` | `FUN_00472190` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 187B |
| `0x004721b0` | `FUN_004721b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 154B |
| `0x004721d0` | `FUN_004721d0` | boost.beast.http | boost.beast.http 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004721f0` | `FUN_004721f0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00472220` | `FUN_00472220` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004722e0` | `FUN_004722e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00472350` | `FUN_00472350` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004723b0` | `FUN_004723b0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00472480` | `FUN_00472480` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004724a0` | `FUN_004724a0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004727f0` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00472820` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00472850` | `FUN_00472850` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 185B |
| `0x00472870` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004728a0` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004728d0` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00472900` | `FUN_00472900` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 229B |
| `0x00472930` | `FUN_00472930` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00472960` | `FUN_00472960` | stub.forward | 单跳转发到 FUN_00472960 | [观察] 唯一调用，1 个实参 |
| `0x00472ce0` | `FUN_00472ce0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00472d00` | `FUN_00472d00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00472d20` | `FUN_00472d20` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x00472d40` | `mutex` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x00472d60` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00472d90` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00472dc0` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00472df0` | `FUN_00472df0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00472e10` | `FUN_00472e10` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00472ea0` | `FUN_00472ea0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00472ee0` | `FUN_00472ee0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 335B |
| `0x00472f40` | `FUN_00472f40` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00472fb0` | `FUN_00472fb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 380B |
| `0x00472fe0` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00473010` | `FUN_00473010` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 233B |
| `0x00473040` | `FUN_00473040` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 233B |
| `0x00473070` | `FUN_00473070` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 345B |
| `0x004730b0` | `FUN_004730b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 252B |
| `0x004730e0` | `FUN_004730e0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004731c0` | `FUN_004731c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 147B |
| `0x004731e0` | `FUN_004731e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 279B |
| `0x00473210` | `FUN_00473210` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00473380` | `FUN_00473380` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004733e0` | `FUN_004733e0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00473420` | `FUN_00473420` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004734c0` | `FUN_004734c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 293B |
| `0x00473500` | `FUN_00473500` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00473520` | `FUN_00473520` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 154B |
| `0x00473540` | `FUN_00473540` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 316B |
| `0x00473580` | `FUN_00473580` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 210B |
| `0x004735b0` | `FUN_004735b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 329B |
| `0x004735f0` | `FUN_004735f0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00473610` | `FUN_00473610` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00473640` | `FUN_00473640` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00473660` | `FUN_00473660` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 249B |
| `0x00473690` | `FUN_00473690` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 249B |
| `0x004736c0` | `FUN_004736c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 249B |
| `0x004736f0` | `FUN_004736f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 249B |
| `0x00473720` | `FUN_00473720` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004737d0` | `_ATL_WIN_MODULE70` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00473830` | `system_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00473860` | `FUN_00473860` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00473890` | `FID_conflict:evaluation_error` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004738c0` | `FUN_004738c0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x00473910` | `FUN_00473910` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004739a0` | `FUN_004739a0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x004739e0` | `FUN_004739e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 165B |
| `0x00473a10` | `FUN_00473a10` | inferred.locality | 地址相邻于 FUN_004739a0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004739a0 @0x004739a0 |
| `0x00473ae0` | `FUN_00473ae0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 217B |
| `0x00473b10` | `FUN_00473b10` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00473ba0` | `FUN_00473ba0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 224B |
| `0x00473bd0` | `FUN_00473bd0` | inferred.locality | 地址相邻于 FUN_00473c30（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00473c30 @0x00473c30 |
| `0x00473c30` | `FUN_00473c30` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00473c70` | `FUN_00473c70` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00473e90` | `FUN_00473e90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 218B |
| `0x00473ec0` | `~<>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00473ee0` | `FUN_00473ee0` | inferred.locality | 地址相邻于 ~&lt;&gt;（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = ~&lt;&gt; @0x00473ec0 |
| `0x00473f40` | `FUN_00473f40` | inferred.locality | 地址相邻于 FUN_00473fa0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00473fa0 @0x00473fa0 |
| `0x00473fa0` | `FUN_00473fa0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00473fc0` | `FUN_00473fc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00473ff0` | `FUN_00473ff0` | inferred.locality | 地址相邻于 FUN_00473fc0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00473fc0 @0x00473fc0 |
| `0x00474020` | `FUN_00474020` | inferred.locality | 地址相邻于 ~_AsyncTaskCollection（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = ~_AsyncTaskCollection @0x00474050 |
| `0x00474050` | `~_AsyncTaskCollection` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00474070` | `~_AsyncTaskCollection` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00474090` | `FUN_00474090` | inferred.locality | 地址相邻于 ~_AsyncTaskCollection（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = ~_AsyncTaskCollection @0x00474070 |
| `0x004740b0` | `FUN_004740b0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004740e0` | `~_ATL_BASE_MODULE70` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00474110` | `FUN_00474110` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00474140` | `~_ATL_BASE_MODULE70` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00474170` | `FUN_00474170` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004741a0` | `FUN_004741a0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004741d0` | `FUN_004741d0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00474200` | `FUN_00474200` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00474220` | `FUN_00474220` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004742b0` | `FUN_004742b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00474310` | `FUN_00474310` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00474370` | `FUN_00474370` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00474390` | `PreSubclassWindow` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = PreSubclassWindow |
| `0x004743b0` | `FUN_004743b0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004743e0` | `FUN_004743e0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00474400` | `~_RunAllParam<unsigned_char>` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00474430` | `FUN_00474430` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00474450` | `~function<void___cdecl(void)>` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00474470` | `FUN_00474470` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00474490` | `FUN_00474490` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004744c0` | `FUN_004744c0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00474520` | `FUN_00474520` | inferred.locality | 地址相邻于 FUN_004744c0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004744c0 @0x004744c0 |
| `0x00474540` | `~_String_val<>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00474560` | `~_String_val<>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00474580` | `FUN_00474580` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004745a0` | `FUN_004745a0` | inferred.locality | 地址相邻于 FUN_00474580（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00474580 @0x00474580 |
| `0x004745c0` | `FUN_004745c0` | inferred.locality | 地址相邻于 FUN_00474580（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00474580 @0x00474580 |
| `0x004745e0` | `FUN_004745e0` | inferred.locality | 地址相邻于 ~_ATL_BASE_MODULE70（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = ~_ATL_BASE_MODULE70 @0x00474620 |
| `0x00474600` | `FUN_00474600` | inferred.locality | 地址相邻于 ~_ATL_BASE_MODULE70（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = ~_ATL_BASE_MODULE70 @0x00474620 |
| `0x00474620` | `~_ATL_BASE_MODULE70` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00474640` | `FUN_00474640` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00474660` | `FUN_00474660` | inferred.locality | 地址相邻于 FUN_00474640（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00474640 @0x00474640 |
| `0x00474680` | `FUN_00474680` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004746a0` | `FUN_004746a0` | inferred.locality | 地址相邻于 FUN_00474680（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00474680 @0x00474680 |
| `0x004746c0` | `FUN_004746c0` | inferred.locality | 地址相邻于 FUN_00474680（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00474680 @0x00474680 |
| `0x004746e0` | `FUN_004746e0` | inferred.locality | 地址相邻于 FUN_00474680（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00474680 @0x00474680 |
| `0x00474700` | `FUN_00474700` | inferred.locality | 地址相邻于 FUN_00474680（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00474680 @0x00474680 |
| `0x00474720` | `FUN_00474720` | inferred.locality | 地址相邻于 FUN_00474680（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00474680 @0x00474680 |
| `0x00474740` | `FUN_00474740` | inferred.locality | 地址相邻于 FUN_00474850（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00474850 @0x00474850 |
| `0x00474760` | `FUN_00474760` | inferred.locality | 地址相邻于 FUN_00474850（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00474850 @0x00474850 |
| `0x00474780` | `FUN_00474780` | stub.forward | 单跳转发到 FUN_00474780 | [观察] 唯一调用，1 个实参 |
| `0x00474810` | `FUN_00474810` | inferred.locality | 地址相邻于 FUN_00474850（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00474850 @0x00474850 |
| `0x00474830` | `FUN_00474830` | inferred.locality | 地址相邻于 FUN_00474850（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00474850 @0x00474850 |
| `0x00474850` | `FUN_00474850` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00474870` | `what` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00474890` | `what` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004748b0` | `what` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004748d0` | `what` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = what |
| `0x004748f0` | `what` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = what |
| `0x00474910` | `what` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = what |
| `0x00474930` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00474950` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00474970` | `~input_processor<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00474990` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004749b0` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004749d0` | `~input_processor<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004749f0` | `~input_processor<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ~input_processor&lt;&gt; |
| `0x00474a10` | `FUN_00474a10` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00474a60` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00474ac0` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00474b20` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00474b80` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00474be0` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00474c40` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00474ca0` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00474d00` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00474d60` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00474dc0` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00474e20` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00474e80` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00474ee0` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00474f40` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x00474fa0` | `~clone_impl<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×30 |
| `0x00475000` | `~WorkQueue` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00475020` | `FUN_00475020` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00475040` | `~_String_val<>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00475060` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004750a0` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004750e0` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475120` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475160` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004751a0` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004751e0` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475220` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475260` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004752a0` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004752e0` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475320` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475360` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004753a0` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004753e0` | `FUN_004753e0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00475450` | `FUN_00475450` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004754d0` | `FUN_004754d0` | inferred.locality | 地址相邻于 FUN_00475450（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00475450 @0x00475450 |
| `0x004754f0` | `FUN_004754f0` | inferred.locality | 地址相邻于 FUN_00475450（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00475450 @0x00475450 |
| `0x00475510` | `FUN_00475510` | inferred.locality | 地址相邻于 FUN_00475530（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00475530 @0x00475530 |
| `0x00475530` | `FUN_00475530` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475550` | `~_ATL_BASE_MODULE70` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00475570` | `~_ATL_BASE_MODULE70` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00475590` | `~_ATL_BASE_MODULE70` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ~_ATL_BASE_MODULE70 |
| `0x004755b0` | `FUN_004755b0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004755d0` | `FUN_004755d0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004755f0` | `FUN_004755f0` | inferred.locality | 地址相邻于 FUN_004755d0（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004755d0 @0x004755d0 |
| `0x00475610` | `~CTraceSnapshot` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x00475630` | `~CTraceSnapshot` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x00475650` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475670` | `~_AsyncTaskCollection` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475690` | `~_AsyncTaskCollection` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004756b0` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004756d0` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004756f0` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475710` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475730` | `~_AsyncTaskCollection` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475750` | `~_AsyncTaskCollection` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475770` | `~_AsyncTaskCollection` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475790` | `~_AsyncTaskCollection` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004757b0` | `~_AsyncTaskCollection` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004757d0` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004757f0` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475810` | `~_AsyncTaskCollection` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475830` | `~_AsyncTaskCollection` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475850` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475870` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475890` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004758b0` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004758d0` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004758f0` | `~_AsyncTaskCollection` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475910` | `~_AsyncTaskCollection` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x00475930` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475950` | `~_AsyncTaskCollection` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x00475970` | `~_AsyncTaskCollection` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475990` | `~_AsyncTaskCollection` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004759b0` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004759d0` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004759f0` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475a10` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475a30` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475a50` | `~CComCritSecLock<ATL::CComCriticalSect` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00475a70` | `FUN_00475a70` | inferred.locality | 地址相邻于 ~CComCritSecLock&lt;ATL::CComCriticalSection&gt;（类别 std.containe | [推断] 最近已分类邻居 = ~CComCritSecLock&lt;ATL::CComCriticalSection&gt; @0x00475a50 |
| `0x00475aa0` | `FUN_00475aa0` | inferred.locality | 地址相邻于 FUN_00475ac0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00475ac0 @0x00475ac0 |
| `0x00475ac0` | `FUN_00475ac0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00475ae0` | `FUN_00475ae0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00475b30` | `FUN_00475b30` | inferred.locality | 地址相邻于 FUN_00475ae0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00475ae0 @0x00475ae0 |
| `0x00475b70` | `FUN_00475b70` | inferred.locality | 地址相邻于 ~WorkQueue（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = ~WorkQueue @0x00475bb0 |
| `0x00475bb0` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475bd0` | `FUN_00475bd0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00475c10` | `FUN_00475c10` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x00475c30` | `FUN_00475c30` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00475c60` | `FUN_00475c60` | inferred.locality | 地址相邻于 FUN_00475c30（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00475c30 @0x00475c30 |
| `0x00475c90` | `FUN_00475c90` | inferred.locality | 地址相邻于 FUN_00475cc0（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00475cc0 @0x00475cc0 |
| `0x00475cc0` | `FUN_00475cc0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00475cf0` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475d10` | `FUN_00475d10` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475d40` | `FUN_00475d40` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00475d60` | `FUN_00475d60` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00475d80` | `~_String_val<>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00475da0` | `FUN_00475da0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x00475e00` | `FUN_00475e00` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00475e60` | `FUN_00475e60` | inferred.locality | 地址相邻于 FUN_00475e00（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00475e00 @0x00475e00 |
| `0x00475ec0` | `FUN_00475ec0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00475ee0` | `FUN_00475ee0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00475f00` | `FUN_00475f00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00475f60` | `~lock_guard<std::mutex>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x00475fa0` | `FUN_00475fa0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00475fc0` | `FUN_00475fc0` | inferred.locality | 地址相邻于 FUN_00475fa0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00475fa0 @0x00475fa0 |
| `0x00475fe0` | `~CTraceSnapshot` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x00476000` | `FUN_00476000` | inferred.locality | 地址相邻于 ~CTraceSnapshot（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = ~CTraceSnapshot @0x00475fe0 |
| `0x00476020` | `FUN_00476020` | inferred.locality | 地址相邻于 ~CTraceSnapshot（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = ~CTraceSnapshot @0x00475fe0 |
| `0x00476090` | `FUN_00476090` | inferred.locality | 地址相邻于 ~CTraceSnapshot（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = ~CTraceSnapshot @0x00475fe0 |
| `0x004760b0` | `FUN_004760b0` | inferred.locality | 地址相邻于 ~CTraceSnapshot（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = ~CTraceSnapshot @0x00475fe0 |
| `0x004760d0` | `FUN_004760d0` | inferred.locality | 地址相邻于 ~input_processor&lt;&gt;（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ~input_processor&lt;&gt; @0x004761b0 |
| `0x004760f0` | `FUN_004760f0` | inferred.locality | 地址相邻于 ~input_processor&lt;&gt;（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ~input_processor&lt;&gt; @0x004761b0 |
| `0x00476130` | `FUN_00476130` | inferred.locality | 地址相邻于 ~input_processor&lt;&gt;（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ~input_processor&lt;&gt; @0x004761b0 |
| `0x00476170` | `FUN_00476170` | inferred.locality | 地址相邻于 ~input_processor&lt;&gt;（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ~input_processor&lt;&gt; @0x004761b0 |
| `0x004761b0` | `~input_processor<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ~input_processor&lt;&gt; |
| `0x004761d0` | `~<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ~&lt;&gt; |
| `0x004761f0` | `FUN_004761f0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x00476230` | `FUN_00476230` | stub.forward | 单跳转发到 FUN_00476230 | [观察] 唯一调用，1 个实参 |
| `0x00476290` | `~VirtualProcessorRoot` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004762b0` | `FUN_004762b0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004762d0` | `~VirtualProcessorRoot` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004762f0` | `FUN_004762f0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00476310` | `FUN_00476310` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00476330` | `PreSubclassWindow` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = PreSubclassWindow |
| `0x00476350` | `FUN_00476350` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00476370` | `~WorkQueue` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00476390` | `~_AsyncTaskCollection` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x004763b0` | `FUN_004763b0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00476430` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00476450` | `FUN_00476450` | inferred.locality | 地址相邻于 ~WorkQueue（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = ~WorkQueue @0x00476430 |
| `0x00476490` | `FUN_00476490` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004764c0` | `~shared_ptr<__ExceptionPtr>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00476500` | `~shared_ptr<__ExceptionPtr>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00476540` | `~_AsyncTaskCollection` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00476560` | `FUN_00476560` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00476580` | `FUN_00476580` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004765b0` | `FUN_004765b0` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00476610` | `FUN_00476610` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00476670` | `FUN_00476670` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004766d0` | `FUN_004766d0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004766f0` | `FUN_004766f0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00476750` | `FUN_00476750` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00476770` | `FUN_00476770` | inferred.locality | 地址相邻于 FUN_00476750（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00476750 @0x00476750 |
| `0x00476790` | `FUN_00476790` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004767b0` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004767d0` | `FUN_004767d0` | stub.forward | 单跳转发到 FUN_004767d0 | [观察] 唯一调用，1 个实参 |
| `0x004767f0` | `FUN_004767f0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00476810` | `FUN_00476810` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00476830` | `FUN_00476830` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00476870` | `FUN_00476870` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004768a0` | `FUN_004768a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004768d0` | `FUN_004768d0` | inferred.locality | 地址相邻于 FUN_004768a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004768a0 @0x004768a0 |
| `0x00476910` | `FUN_00476910` | inferred.locality | 地址相邻于 FUN_004768a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004768a0 @0x004768a0 |
| `0x00476950` | `FUN_00476950` | inferred.locality | 地址相邻于 FUN_004768a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004768a0 @0x004768a0 |
| `0x00476990` | `FUN_00476990` | inferred.locality | 地址相邻于 FUN_004768a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004768a0 @0x004768a0 |
| `0x004769d0` | `FUN_004769d0` | inferred.locality | 地址相邻于 FUN_004768a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004768a0 @0x004768a0 |
| `0x00476a10` | `FUN_00476a10` | inferred.locality | 地址相邻于 FUN_004768a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004768a0 @0x004768a0 |
| `0x00476a50` | `FUN_00476a50` | inferred.locality | 地址相邻于 FUN_00476b90（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00476b90 @0x00476b90 |
| `0x00476a90` | `FUN_00476a90` | inferred.locality | 地址相邻于 FUN_00476b90（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00476b90 @0x00476b90 |
| `0x00476ad0` | `FUN_00476ad0` | inferred.locality | 地址相邻于 FUN_00476b90（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00476b90 @0x00476b90 |
| `0x00476b10` | `FUN_00476b10` | inferred.locality | 地址相邻于 FUN_00476b90（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00476b90 @0x00476b90 |
| `0x00476b50` | `FUN_00476b50` | inferred.locality | 地址相邻于 FUN_00476b90（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00476b90 @0x00476b90 |
| `0x00476b90` | `FUN_00476b90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00476bb0` | `FUN_00476bb0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00476bd0` | `FUN_00476bd0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00476bf0` | `~_RunAllParam<unsigned_char>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00476c20` | `~_RunAllParam<unsigned_char>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00476c50` | `FUN_00476c50` | inferred.locality | 地址相邻于 ~_RunAllParam&lt;unsigned_char&gt;（类别 boilerplate.scalar_dtor），推 | [推断] 最近已分类邻居 = ~_RunAllParam&lt;unsigned_char&gt; @0x00476c20 |
| `0x00476c70` | `~shared_ptr<__ExceptionPtr>` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00476cb0` | `FUN_00476cb0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00476cf0` | `FUN_00476cf0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00476d30` | `FUN_00476d30` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00476d70` | `FUN_00476d70` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00476db0` | `FUN_00476db0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00476df0` | `FUN_00476df0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00476e30` | `FUN_00476e30` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00476e70` | `FUN_00476e70` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00476eb0` | `FUN_00476eb0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00476ef0` | `FUN_00476ef0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00476f30` | `FUN_00476f30` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00476f70` | `FUN_00476f70` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00476fb0` | `FUN_00476fb0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00476ff0` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00477010` | `FUN_00477010` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00477050` | `FUN_00477050` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00477090` | `~CAtlBaseModule` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ~CAtlBaseModule |
| `0x004770b0` | `~CTraceSnapshot` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004770d0` | `FUN_004770d0` | inferred.locality | 地址相邻于 ~CTraceSnapshot（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = ~CTraceSnapshot @0x004770b0 |
| `0x004770f0` | `~CTraceSnapshot` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x00477110` | `~CMFCFontInfo` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00477140` | `FUN_00477140` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00477160` | `FUN_00477160` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00477180` | `FUN_00477180` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004771a0` | `FUN_004771a0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004771c0` | `FUN_004771c0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004771e0` | `FUN_004771e0` | inferred.locality | 地址相邻于 FUN_004771c0（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004771c0 @0x004771c0 |
| `0x00477200` | `FUN_00477200` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00477220` | `FUN_00477220` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00477240` | `FUN_00477240` | inferred.locality | 地址相邻于 FUN_00477220（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00477220 @0x00477220 |
| `0x00477260` | `FUN_00477260` | inferred.locality | 地址相邻于 ~_Mutex_base（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = ~_Mutex_base @0x00477280 |
| `0x00477280` | `~_Mutex_base` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004772a0` | `FUN_004772a0` | stub.forward | 单跳转发到 FUN_004772a0 | [观察] 唯一调用，1 个实参 |
| `0x004772f0` | `FUN_004772f0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00477310` | `FUN_00477310` | inferred.locality | 地址相邻于 FUN_004772f0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004772f0 @0x004772f0 |
| `0x00477330` | `FUN_00477330` | inferred.locality | 地址相邻于 FUN_004772f0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004772f0 @0x004772f0 |
| `0x00477350` | `FUN_00477350` | inferred.locality | 地址相邻于 FUN_004772f0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004772f0 @0x004772f0 |
| `0x00477370` | `FUN_00477370` | inferred.locality | 地址相邻于 FUN_004772f0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004772f0 @0x004772f0 |
| `0x00477390` | `FUN_00477390` | inferred.locality | 地址相邻于 FUN_004772f0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004772f0 @0x004772f0 |
| `0x004773b0` | `FUN_004773b0` | inferred.locality | 地址相邻于 ~CDHtmlElementEventSink（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ~CDHtmlElementEventSink @0x00477430 |
| `0x004773d0` | `FUN_004773d0` | inferred.locality | 地址相邻于 ~CDHtmlElementEventSink（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ~CDHtmlElementEventSink @0x00477430 |
| `0x004773f0` | `FUN_004773f0` | inferred.locality | 地址相邻于 ~CDHtmlElementEventSink（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ~CDHtmlElementEventSink @0x00477430 |
| `0x00477410` | `FUN_00477410` | inferred.locality | 地址相邻于 ~CDHtmlElementEventSink（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ~CDHtmlElementEventSink @0x00477430 |
| `0x00477430` | `~CDHtmlElementEventSink` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ~CDHtmlElementEventSink |
| `0x00477450` | `~CDHtmlElementEventSink` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ~CDHtmlElementEventSink |
| `0x00477470` | `~CDHtmlElementEventSink` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ~CDHtmlElementEventSink |
| `0x00477490` | `~CDHtmlElementEventSink` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ~CDHtmlElementEventSink |
| `0x004774b0` | `~CDHtmlElementEventSink` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ~CDHtmlElementEventSink |
| `0x004774d0` | `~CDHtmlElementEventSink` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ~CDHtmlElementEventSink |
| `0x004774f0` | `FUN_004774f0` | inferred.locality | 地址相邻于 ~CDHtmlElementEventSink（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ~CDHtmlElementEventSink @0x004774d0 |
| `0x00477510` | `FUN_00477510` | inferred.locality | 地址相邻于 ~CDHtmlElementEventSink（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ~CDHtmlElementEventSink @0x004774d0 |
| `0x00477530` | `FUN_00477530` | inferred.locality | 地址相邻于 ~CDHtmlElementEventSink（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ~CDHtmlElementEventSink @0x004774d0 |
| `0x00477550` | `FUN_00477550` | inferred.locality | 地址相邻于 ~CDHtmlElementEventSink（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ~CDHtmlElementEventSink @0x004774d0 |
| `0x00477570` | `FUN_00477570` | inferred.locality | 地址相邻于 FUN_00477630（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00477630 @0x00477630 |
| `0x00477590` | `FUN_00477590` | inferred.locality | 地址相邻于 FUN_00477630（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00477630 @0x00477630 |
| `0x004775b0` | `FUN_004775b0` | inferred.locality | 地址相邻于 FUN_00477630（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00477630 @0x00477630 |
| `0x00477600` | `FUN_00477600` | stub.forward | 单跳转发到 FUN_00477600 | [观察] 唯一调用，1 个实参 |
| `0x00477630` | `FUN_00477630` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00477660` | `FUN_00477660` | stub.forward | 单跳转发到 FUN_00477660 | [观察] 唯一调用，1 个实参 |
| `0x004776b0` | `FUN_004776b0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004776d0` | `FUN_004776d0` | inferred.locality | 地址相邻于 FUN_004776b0（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004776b0 @0x004776b0 |
| `0x004776f0` | `FUN_004776f0` | inferred.locality | 地址相邻于 FUN_004776b0（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004776b0 @0x004776b0 |
| `0x00477750` | `FUN_00477750` | inferred.locality | 地址相邻于 FUN_004776b0（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004776b0 @0x004776b0 |
| `0x004777b0` | `FUN_004777b0` | inferred.locality | 地址相邻于 ~WorkQueue（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = ~WorkQueue @0x00477830 |
| `0x00477810` | `FUN_00477810` | inferred.locality | 地址相邻于 ~WorkQueue（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = ~WorkQueue @0x00477830 |
| `0x00477830` | `~WorkQueue` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00477850` | `FUN_00477850` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00477870` | `FUN_00477870` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00477890` | `~CFixedStringT<>` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004778d0` | `~exception_ptr` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x00477920` | `FUN_00477920` | inferred.locality | 地址相邻于 ~exception_ptr（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = ~exception_ptr @0x004778d0 |
| `0x00477940` | `FUN_00477940` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00477960` | `FUN_00477960` | inferred.locality | 地址相邻于 FUN_00477940（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00477940 @0x00477940 |
| `0x004779b0` | `FUN_004779b0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004779d0` | `FUN_004779d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00477aa0` | `~<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ~&lt;&gt; |
| `0x00477ac0` | `~CTraceSnapshot` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x00477ae0` | `FUN_00477ae0` | inferred.locality | 地址相邻于 ~CTraceSnapshot（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = ~CTraceSnapshot @0x00477ac0 |
| `0x00477b00` | `~<>` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00477b20` | `FUN_00477b20` | stub.forward | 单跳转发到 FUN_00477b20 | [观察] 唯一调用，1 个实参 |
| `0x00477b40` | `FUN_00477b40` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00477b60` | `FUN_00477b60` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x00477b80` | `FUN_00477b80` | inferred.locality | 地址相邻于 FUN_00477b60（类别 business），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00477b60 @0x00477b60 |
| `0x00477bc0` | `FUN_00477bc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00477be0` | `FUN_00477be0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00477cd0` | `FUN_00477cd0` | inferred.locality | 地址相邻于 FUN_00477be0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00477be0 @0x00477be0 |
| `0x00477d00` | `FUN_00477d00` | inferred.locality | 地址相邻于 FUN_00477be0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00477be0 @0x00477be0 |
| `0x00477d40` | `FUN_00477d40` | inferred.locality | 地址相邻于 FUN_00477be0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00477be0 @0x00477be0 |
| `0x00477d80` | `FUN_00477d80` | inferred.locality | 地址相邻于 FUN_00477be0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00477be0 @0x00477be0 |
| `0x00477dc0` | `FUN_00477dc0` | inferred.locality | 地址相邻于 FUN_00477be0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00477be0 @0x00477be0 |
| `0x00477e00` | `FUN_00477e00` | inferred.locality | 地址相邻于 FUN_00477be0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00477be0 @0x00477be0 |
| `0x00477e40` | `FUN_00477e40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00477e80` | `FUN_00477e80` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00477ec0` | `FUN_00477ec0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 414B，2 处调用 |
| `0x00477f00` | `FUN_00477f00` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00477f40` | `FUN_00477f40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00477f80` | `FUN_00477f80` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00477fc0` | `FUN_00477fc0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00478000` | `FUN_00478000` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00478040` | `FUN_00478040` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00478080` | `FUN_00478080` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x004780c0` | `FUN_004780c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00478100` | `FUN_00478100` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00478140` | `FUN_00478140` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 414B，2 处调用 |
| `0x00478180` | `FUN_00478180` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x004781c0` | `FUN_004781c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00478200` | `FUN_00478200` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00478240` | `FUN_00478240` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00478280` | `FUN_00478280` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x004782c0` | `FUN_004782c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00478300` | `FUN_00478300` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00478340` | `FUN_00478340` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00478380` | `FUN_00478380` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x004783c0` | `FUN_004783c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 316B，2 处调用 |
| `0x00478400` | `FUN_00478400` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 431B，2 处调用 |
| `0x00478440` | `FUN_00478440` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x00478480` | `FUN_00478480` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 386B，2 处调用 |
| `0x004784c0` | `FUN_004784c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 431B，2 处调用 |
| `0x00478500` | `FUN_00478500` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 431B，2 处调用 |
| `0x00478540` | `FUN_00478540` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 394B，2 处调用 |
| `0x00478580` | `FUN_00478580` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 387B，2 处调用 |
| `0x004785c0` | `FUN_004785c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 394B，2 处调用 |
| `0x00478600` | `FUN_00478600` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 394B，2 处调用 |
| `0x00478640` | `FUN_00478640` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 394B，2 处调用 |
| `0x00478680` | `FUN_00478680` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 394B，2 处调用 |
| `0x004786c0` | `FUN_004786c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 394B，2 处调用 |
| `0x00478700` | `FUN_00478700` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 394B，2 处调用 |
| `0x00478740` | `FUN_00478740` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 387B，2 处调用 |
| `0x00478780` | `FUN_00478780` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 387B，2 处调用 |
| `0x004787c0` | `FUN_004787c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 387B，2 处调用 |
| `0x00478800` | `FUN_00478800` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 324B，2 处调用 |
| `0x00478840` | `FUN_00478840` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 387B，2 处调用 |
| `0x00478880` | `FUN_00478880` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 387B，2 处调用 |
| `0x004788c0` | `FUN_004788c0` | inferred.locality | 地址相邻于 ~SchedulingNode（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = ~SchedulingNode @0x00478a60 |
| `0x00478900` | `FUN_00478900` | inferred.locality | 地址相邻于 ~SchedulingNode（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = ~SchedulingNode @0x00478a60 |
| `0x00478940` | `FUN_00478940` | inferred.locality | 地址相邻于 ~SchedulingNode（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = ~SchedulingNode @0x00478a60 |
| `0x00478980` | `FUN_00478980` | inferred.locality | 地址相邻于 ~SchedulingNode（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = ~SchedulingNode @0x00478a60 |
| `0x004789c0` | `FUN_004789c0` | inferred.locality | 地址相邻于 ~SchedulingNode（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = ~SchedulingNode @0x00478a60 |
| `0x00478a10` | `FUN_00478a10` | inferred.locality | 地址相邻于 ~SchedulingNode（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = ~SchedulingNode @0x00478a60 |
| `0x00478a60` | `~SchedulingNode` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00478ac0` | `FUN_00478ac0` | stub.forward | 单跳转发到 FUN_00478ac0 | [观察] 唯一调用，1 个实参 |
| `0x00478b10` | `FUN_00478b10` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00478bb0` | `~_RunAllParam<unsigned_char>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00478be0` | `FUN_00478be0` | inferred.locality | 地址相邻于 ~_RunAllParam&lt;unsigned_char&gt;（类别 boilerplate.scalar_dtor），推 | [推断] 最近已分类邻居 = ~_RunAllParam&lt;unsigned_char&gt; @0x00478bb0 |
| `0x00478c50` | `FUN_00478c50` | inferred.locality | 地址相邻于 FUN_00478c90（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00478c90 @0x00478c90 |
| `0x00478c90` | `FUN_00478c90` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00478cb0` | `FUN_00478cb0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00478cd0` | `FUN_00478cd0` | inferred.locality | 地址相邻于 FUN_00478cb0（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00478cb0 @0x00478cb0 |
| `0x00478d30` | `FUN_00478d30` | inferred.locality | 地址相邻于 FUN_00478cb0（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00478cb0 @0x00478cb0 |
| `0x00478d90` | `FUN_00478d90` | inferred.locality | 地址相邻于 FUN_00478cb0（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00478cb0 @0x00478cb0 |
| `0x00478df0` | `FUN_00478df0` | inferred.locality | 地址相邻于 FUN_00478eb0（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00478eb0 @0x00478eb0 |
| `0x00478e50` | `FUN_00478e50` | inferred.locality | 地址相邻于 FUN_00478eb0（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00478eb0 @0x00478eb0 |
| `0x00478eb0` | `FUN_00478eb0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00478f70` | `FUN_00478f70` | inferred.locality | 地址相邻于 FUN_00478eb0（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00478eb0 @0x00478eb0 |
| `0x00478f90` | `FUN_00478f90` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00478fb0` | `~VirtualProcessorRoot` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00478fd0` | `~error_info_injector<>` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00479010` | `FUN_00479010` | inferred.locality | 地址相邻于 ~error_info_injector&lt;&gt;（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = ~error_info_injector&lt;&gt; @0x00478fd0 |
| `0x00479030` | `FUN_00479030` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00479060` | `FUN_00479060` | inferred.locality | 地址相邻于 FUN_00479030（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00479030 @0x00479030 |
| `0x00479080` | `FUN_00479080` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004790a0` | `~<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ~&lt;&gt; |
| `0x004790c0` | `FUN_004790c0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00479100` | `FUN_00479100` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00479120` | `FUN_00479120` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00479140` | `FUN_00479140` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00479170` | `FUN_00479170` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 142B |
| `0x00479190` | `FUN_00479190` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 362B |
| `0x004791e0` | `FUN_004791e0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00479230` | `operator=` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x00479270` | `operator=` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x004792b0` | `operator=` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×14 |
| `0x004792f0` | `operator=` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00479330` | `FUN_00479330` | inferred.locality | 地址相邻于 operator=（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = operator= @0x004792f0 |
| `0x00479350` | `_Compressed_pair<><>` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00479370` | `FUN_00479370` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004793c0` | `FUN_004793c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x004793f0` | `FUN_004793f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x00479420` | `FUN_00479420` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x00479450` | `FUN_00479450` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x00479480` | `FUN_00479480` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x004794b0` | `FUN_004794b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x004794e0` | `FUN_004794e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x00479510` | `FUN_00479510` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 247B |
| `0x00479540` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x00479570` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x004795a0` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x004795d0` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x00479600` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x00479630` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x00479660` | `<>` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = &lt;&gt; |
| `0x00479690` | `FUN_00479690` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 191B |
| `0x004796c0` | `FUN_004796c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 191B |
| `0x004796f0` | `FUN_004796f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 191B |
| `0x00479720` | `FUN_00479720` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 190B |
| `0x00479750` | `FUN_00479750` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 190B |
| `0x00479780` | `FUN_00479780` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 190B |
| `0x004797b0` | `FUN_004797b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 190B |
| `0x004797e0` | `FUN_004797e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 178B |
| `0x00479810` | `FUN_00479810` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00479830` | `FUN_00479830` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00479850` | `FUN_00479850` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 359B |
| `0x004798a0` | `FUN_004798a0` | inferred.locality | 地址相邻于 FUN_00479830（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00479830 @0x00479830 |
| `0x00479900` | `FUN_00479900` | inferred.locality | 地址相邻于 FUN_00479830（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00479830 @0x00479830 |
| `0x00479950` | `FUN_00479950` | inferred.locality | 地址相邻于 FUN_00479830（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00479830 @0x00479830 |
| `0x004799a0` | `FUN_004799a0` | inferred.locality | 地址相邻于 FUN_00479830（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00479830 @0x00479830 |
| `0x004799f0` | `FUN_004799f0` | inferred.locality | 地址相邻于 FUN_00479830（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00479830 @0x00479830 |
| `0x00479a40` | `FUN_00479a40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 425B，2 处调用 |
| `0x00479a90` | `FUN_00479a90` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 434B，2 处调用 |
| `0x00479ae0` | `FUN_00479ae0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 425B，2 处调用 |
| `0x00479b30` | `FUN_00479b30` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 431B，2 处调用 |
| `0x00479b80` | `FUN_00479b80` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 431B，2 处调用 |
| `0x00479bd0` | `FUN_00479bd0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 431B，2 处调用 |
| `0x00479c20` | `FUN_00479c20` | stub.forward | 单跳转发到 FUN_00479c20 | [观察] 唯一调用，2 个实参 |
| `0x00479c40` | `FUN_00479c40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 292B |
| `0x00479c80` | `FUN_00479c80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 320B |
| `0x00479cd0` | `FUN_00479cd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 320B |
| `0x00479d20` | `FUN_00479d20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 320B |
| `0x00479d70` | `FUN_00479d70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 320B |
| `0x00479dc0` | `FUN_00479dc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 320B |
| `0x00479e10` | `FUN_00479e10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 320B |
| `0x00479e60` | `FUN_00479e60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 376B |
| `0x00479eb0` | `FUN_00479eb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 292B |
| `0x00479f00` | `FUN_00479f00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 292B |
| `0x00479f50` | `FUN_00479f50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 292B |
| `0x00479fa0` | `FUN_00479fa0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 279B |
| `0x00479ff0` | `FUN_00479ff0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 279B |
| `0x0047a040` | `FUN_0047a040` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 279B |
| `0x0047a090` | `FUN_0047a090` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 279B |
| `0x0047a0e0` | `FUN_0047a0e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 279B |
| `0x0047a130` | `FUN_0047a130` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 279B |
| `0x0047a180` | `FUN_0047a180` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 279B |
| `0x0047a1d0` | `FUN_0047a1d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 321B |
| `0x0047a220` | `FUN_0047a220` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 278B |
| `0x0047a260` | `FUN_0047a260` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 147B，2 处调用 |
| `0x0047a280` | `FUN_0047a280` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 147B，2 处调用 |
| `0x0047a2a0` | `FUN_0047a2a0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 147B，2 处调用 |
| `0x0047a2c0` | `FUN_0047a2c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 286B |
| `0x0047a310` | `FUN_0047a310` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 286B |
| `0x0047a360` | `FUN_0047a360` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 286B |
| `0x0047a3b0` | `FUN_0047a3b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 285B |
| `0x0047a400` | `FUN_0047a400` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 285B |
| `0x0047a450` | `FUN_0047a450` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 285B |
| `0x0047a4a0` | `FUN_0047a4a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 334B |
| `0x0047a4e0` | `FUN_0047a4e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 285B |
| `0x0047a530` | `FUN_0047a530` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 383B |
| `0x0047a580` | `FUN_0047a580` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 383B |
| `0x0047a5d0` | `FUN_0047a5d0` | stub.forward | 单跳转发到 FUN_0047a5d0 | [观察] 唯一调用，1 个实参 |
| `0x0047a620` | `FUN_0047a620` | stub.forward | 单跳转发到 FUN_0047a620 | [观察] 唯一调用，1 个实参 |
| `0x0047a640` | `FUN_0047a640` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x0047a680` | `FUN_0047a680` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047a6c0` | `FUN_0047a6c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047a700` | `FUN_0047a700` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047a740` | `FUN_0047a740` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047a780` | `FUN_0047a780` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047a7c0` | `FUN_0047a7c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047a800` | `FUN_0047a800` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047a840` | `FUN_0047a840` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 214B |
| `0x0047a880` | `FUN_0047a880` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 214B |
| `0x0047a8c0` | `FUN_0047a8c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 214B |
| `0x0047a900` | `FUN_0047a900` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047a940` | `FUN_0047a940` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047a980` | `FUN_0047a980` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047a9c0` | `FUN_0047a9c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047aa00` | `FUN_0047aa00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047aa40` | `FUN_0047aa40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047aa80` | `FUN_0047aa80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047aac0` | `FUN_0047aac0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x0047ab00` | `FUN_0047ab00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 214B |
| `0x0047ab40` | `FUN_0047ab40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047ab80` | `FUN_0047ab80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x0047abc0` | `FUN_0047abc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x0047ac00` | `FUN_0047ac00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x0047ac40` | `FUN_0047ac40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x0047ac80` | `FUN_0047ac80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x0047acc0` | `FUN_0047acc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x0047ad00` | `FUN_0047ad00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x0047ad40` | `FUN_0047ad40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x0047ad80` | `FUN_0047ad80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 164B |
| `0x0047adc0` | `FUN_0047adc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x0047ae00` | `FUN_0047ae00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 185B |
| `0x0047ae40` | `FUN_0047ae40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 185B |
| `0x0047ae80` | `FUN_0047ae80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 241B |
| `0x0047aec0` | `operator!=<>` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047af00` | `FUN_0047af00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 230B |
| `0x0047af30` | `operator!=<>` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047af70` | `FUN_0047af70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 230B |
| `0x0047afb0` | `FUN_0047afb0` | stub.forward | 单跳转发到 FUN_0047afb0 | [观察] 唯一调用，1 个实参 |
| `0x0047afe0` | `FUN_0047afe0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 155B |
| `0x0047b000` | `FUN_0047b000` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 146B |
| `0x0047b020` | `FUN_0047b020` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0047b090` | `FUN_0047b090` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0047b100` | `FUN_0047b100` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 116B |
| `0x0047b120` | `FUN_0047b120` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047b1a0` | `FUN_0047b1a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 313B |
| `0x0047b1d0` | `FUN_0047b1d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 117B |
| `0x0047b1f0` | `FUN_0047b1f0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0047b210` | `FUN_0047b210` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 280B |
| `0x0047b230` | `FUN_0047b230` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 196B |
| `0x0047b250` | `FUN_0047b250` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0047b270` | `FID_conflict:operator_bool` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0047b2a0` | `FUN_0047b2a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 103B |
| `0x0047b2b0` | `FUN_0047b2b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 211B |
| `0x0047b2e0` | `FUN_0047b2e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 183B |
| `0x0047b310` | `FUN_0047b310` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 304B |
| `0x0047b350` | `FUN_0047b350` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0047b380` | `FUN_0047b380` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 99B |
| `0x0047b3a0` | `FUN_0047b3a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 266B |
| `0x0047b3d0` | `FUN_0047b3d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 73B |
| `0x0047b3e0` | `operator_union_tagCY` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = operator_union_tagCY |
| `0x0047b400` | `FUN_0047b400` | inferred.locality | 地址相邻于 operator_union_tagCY（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = operator_union_tagCY @0x0047b3e0 |
| `0x0047b420` | `FUN_0047b420` | inferred.locality | 地址相邻于 operator_union_tagCY（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = operator_union_tagCY @0x0047b3e0 |
| `0x0047b440` | `FUN_0047b440` | stub.forward | 单跳转发到 FUN_0047b440 | [观察] 唯一调用，1 个实参 |
| `0x0047b460` | `FUN_0047b460` | inferred.locality | 地址相邻于 FUN_0047b480（类别 std.iterator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047b480 @0x0047b480 |
| `0x0047b480` | `FUN_0047b480` | std.iterator | std.iterator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047b4d0` | `FUN_0047b4d0` | std.iterator | std.iterator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0047b4f0` | `FUN_0047b4f0` | inferred.locality | 地址相邻于 FUN_0047b4d0（类别 std.iterator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047b4d0 @0x0047b4d0 |
| `0x0047b510` | `FUN_0047b510` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0047b530` | `FUN_0047b530` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0047b550` | `FUN_0047b550` | inferred.locality | 地址相邻于 FUN_0047b530（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047b530 @0x0047b530 |
| `0x0047b570` | `FUN_0047b570` | inferred.locality | 地址相邻于 FUN_0047b530（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047b530 @0x0047b530 |
| `0x0047b590` | `FUN_0047b590` | inferred.locality | 地址相邻于 FUN_0047b530（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047b530 @0x0047b530 |
| `0x0047b5b0` | `FUN_0047b5b0` | inferred.locality | 地址相邻于 FUN_0047b5f0（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047b5f0 @0x0047b5f0 |
| `0x0047b5d0` | `FUN_0047b5d0` | inferred.locality | 地址相邻于 FUN_0047b5f0（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047b5f0 @0x0047b5f0 |
| `0x0047b5f0` | `FUN_0047b5f0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0047b610` | `FUN_0047b610` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 72B |
| `0x0047b630` | `FUN_0047b630` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 379B |
| `0x0047b670` | `FUN_0047b670` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 379B |
| `0x0047b6b0` | `FUN_0047b6b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 379B |
| `0x0047b6f0` | `FUN_0047b6f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 379B |
| `0x0047b730` | `FUN_0047b730` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 379B |
| `0x0047b770` | `FUN_0047b770` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 379B |
| `0x0047b7b0` | `FUN_0047b7b0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 435B，3 处调用 |
| `0x0047b7f0` | `FUN_0047b7f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 393B |
| `0x0047b830` | `FUN_0047b830` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 393B |
| `0x0047b870` | `FUN_0047b870` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 393B |
| `0x0047b8b0` | `FUN_0047b8b0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 645B，4 处调用 |
| `0x0047b920` | `FUN_0047b920` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 645B，4 处调用 |
| `0x0047b990` | `FUN_0047b990` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 645B，4 处调用 |
| `0x0047ba00` | `FUN_0047ba00` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 645B，4 处调用 |
| `0x0047ba70` | `FUN_0047ba70` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 645B，4 处调用 |
| `0x0047bae0` | `FUN_0047bae0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 645B，4 处调用 |
| `0x0047bb50` | `FUN_0047bb50` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 645B，4 处调用 |
| `0x0047bbc0` | `FUN_0047bbc0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 701B，4 处调用 |
| `0x0047bc30` | `FUN_0047bc30` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 720B，3 处调用 |
| `0x0047bca0` | `FUN_0047bca0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 170B |
| `0x0047bcc0` | `FUN_0047bcc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 184B |
| `0x0047bce0` | `FUN_0047bce0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 264B |
| `0x0047bd10` | `FUN_0047bd10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 170B |
| `0x0047bd30` | `FUN_0047bd30` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 619B，5 处调用 |
| `0x0047bd90` | `FUN_0047bd90` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 619B，5 处调用 |
| `0x0047bdf0` | `FUN_0047bdf0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 618B，5 处调用 |
| `0x0047be50` | `FUN_0047be50` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 617B，5 处调用 |
| `0x0047beb0` | `FUN_0047beb0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 617B，5 处调用 |
| `0x0047bf10` | `FUN_0047bf10` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 617B，5 处调用 |
| `0x0047bf70` | `FUN_0047bf70` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 603B，2 处调用 |
| `0x0047bfe0` | `FUN_0047bfe0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 614B，5 处调用 |
| `0x0047c040` | `FUN_0047c040` | inferred.locality | 地址相邻于 FUN_0047c180（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047c180 @0x0047c180 |
| `0x0047c0b0` | `FUN_0047c0b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 97B |
| `0x0047c0d0` | `FUN_0047c0d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 285B |
| `0x0047c100` | `FUN_0047c100` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 98B |
| `0x0047c120` | `FUN_0047c120` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 264B |
| `0x0047c150` | `FUN_0047c150` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 208B |
| `0x0047c180` | `FUN_0047c180` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047c1a0` | `FUN_0047c1a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0047c1d0` | `FUN_0047c1d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0047c200` | `FUN_0047c200` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 247B |
| `0x0047c230` | `FUN_0047c230` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 338B |
| `0x0047c270` | `FUN_0047c270` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 226B |
| `0x0047c290` | `FUN_0047c290` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0047c2b0` | `FUN_0047c2b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047c2d0` | `FUN_0047c2d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 338B |
| `0x0047c310` | `FUN_0047c310` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 338B |
| `0x0047c350` | `FUN_0047c350` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 338B |
| `0x0047c390` | `FUN_0047c390` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 338B |
| `0x0047c3d0` | `FUN_0047c3d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 338B |
| `0x0047c410` | `FUN_0047c410` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 338B |
| `0x0047c450` | `FUN_0047c450` | inferred.locality | 地址相邻于 FUN_0047c550（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047c550 @0x0047c550 |
| `0x0047c490` | `FUN_0047c490` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 366B |
| `0x0047c4d0` | `FUN_0047c4d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 366B |
| `0x0047c510` | `FUN_0047c510` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 366B |
| `0x0047c550` | `FUN_0047c550` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047c5f0` | `FUN_0047c5f0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047c690` | `FUN_0047c690` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047c730` | `FUN_0047c730` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047c7d0` | `FUN_0047c7d0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047c870` | `FUN_0047c870` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047c910` | `FUN_0047c910` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047c9b0` | `FUN_0047c9b0` | inferred.locality | 地址相邻于 FUN_0047c910（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047c910 @0x0047c910 |
| `0x0047ca00` | `FUN_0047ca00` | inferred.locality | 地址相邻于 FUN_0047c910（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047c910 @0x0047c910 |
| `0x0047ca50` | `FUN_0047ca50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 137B |
| `0x0047ca70` | `FUN_0047ca70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 151B |
| `0x0047ca90` | `FUN_0047ca90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 140B |
| `0x0047cab0` | `FUN_0047cab0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047cb40` | `FUN_0047cb40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 151B |
| `0x0047cb60` | `FUN_0047cb60` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047cbf0` | `FUN_0047cbf0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 151B |
| `0x0047cc10` | `FUN_0047cc10` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047cca0` | `FUN_0047cca0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 151B |
| `0x0047ccc0` | `FUN_0047ccc0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047cd50` | `FUN_0047cd50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 151B |
| `0x0047cd70` | `FUN_0047cd70` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047ce00` | `FUN_0047ce00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 151B |
| `0x0047ce20` | `FUN_0047ce20` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047ceb0` | `FUN_0047ceb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 151B |
| `0x0047ced0` | `FUN_0047ced0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047cf60` | `FUN_0047cf60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 151B |
| `0x0047cf80` | `FUN_0047cf80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 306B |
| `0x0047cfc0` | `FUN_0047cfc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 154B |
| `0x0047cfe0` | `FUN_0047cfe0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047d000` | `FUN_0047d000` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 182B |
| `0x0047d020` | `FUN_0047d020` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0047d040` | `FUN_0047d040` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 144B |
| `0x0047d070` | `FUN_0047d070` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0047d090` | `FUN_0047d090` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 184B |
| `0x0047d0b0` | `FUN_0047d0b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 121B |
| `0x0047d0d0` | `FUN_0047d0d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 342B |
| `0x0047d110` | `iterator::operator+` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0047d140` | `FUN_0047d140` | inferred.locality | 地址相邻于 iterator::operator+（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = iterator::operator+ @0x0047d110 |
| `0x0047d1a0` | `FUN_0047d1a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 197B |
| `0x0047d1e0` | `FUN_0047d1e0` | inferred.locality | 地址相邻于 FUN_0047d210（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047d210 @0x0047d210 |
| `0x0047d210` | `FUN_0047d210` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0047d4a0` | `FUN_0047d4a0` | stub.forward | 单跳转发到 FUN_0047d4a0 | [观察] 唯一调用，1 个实参 |
| `0x0047d4d0` | `FUN_0047d4d0` | inferred.locality | 地址相邻于 FUN_0047d4f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047d4f0 @0x0047d4f0 |
| `0x0047d4f0` | `FUN_0047d4f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0047d604` | `Catch@0047d604` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@0047d604 |
| `0x0047d667` | `FUN_0047d667` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0047d6b0` | `FUN_0047d6b0` | boost.beast.zlib | boost.beast.zlib 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0047d740` | `FUN_0047d740` | inferred.locality | 地址相邻于 FUN_0047d6b0（类别 boost.beast.zlib），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047d6b0 @0x0047d6b0 |
| `0x0047d760` | `FUN_0047d760` | inferred.locality | 地址相邻于 FUN_0047d920（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047d920 @0x0047d920 |
| `0x0047d920` | `FUN_0047d920` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0047d980` | `FUN_0047d980` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0047daf0` | `FUN_0047daf0` | stub.forward | 单跳转发到 FUN_0047daf0 | [观察] 唯一调用，1 个实参 |
| `0x0047e030` | `FUN_0047e030` | stub.forward | 单跳转发到 FUN_0047e030 | [观察] 唯一调用，1 个实参 |
| `0x0047e060` | `FUN_0047e060` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 371B |
| `0x0047e0d0` | `FUN_0047e0d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0047e338` | `Catch@0047e338` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@0047e338 |
| `0x0047e3a0` | `FUN_0047e3a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0047e41d` | `Catch@0047e41d` | boost.coroutine | boost.coroutine 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0047e47f` | `FUN_0047e47f` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0047e4c0` | `FUN_0047e4c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0047e5b5` | `Catch@0047e5b5` | boost.coroutine | boost.coroutine 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0047e61d` | `FUN_0047e61d` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0047e660` | `FUN_0047e660` | stub.forward | 单跳转发到 FUN_0047e660 | [观察] 唯一调用，1 个实参 |
| `0x0047e680` | `FUN_0047e680` | inferred.locality | 地址相邻于 FUN_0047e6a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047e6a0 @0x0047e6a0 |
| `0x0047e6a0` | `FUN_0047e6a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0047e7a0` | `FUN_0047e7a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 243B |
| `0x0047e7f0` | `FUN_0047e7f0` | inferred.locality | 地址相邻于 FUN_0047e6a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047e6a0 @0x0047e6a0 |
| `0x0047e830` | `FUN_0047e830` | inferred.locality | 地址相邻于 FUN_0047e6a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047e6a0 @0x0047e6a0 |
| `0x0047e860` | `FUN_0047e860` | inferred.locality | 地址相邻于 FUN_0047eb20（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047eb20 @0x0047eb20 |
| `0x0047eb10` | `FUN_0047eb10` | stub.forward | 单跳转发到 FUN_0047eb10 | [观察] 唯一调用，0 个实参 |
| `0x0047eb20` | `FUN_0047eb20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0047eb90` | `FUN_0047eb90` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0047ebf0` | `FUN_0047ebf0` | inferred.locality | 地址相邻于 FUN_0047eb90（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047eb90 @0x0047eb90 |
| `0x0047ec20` | `FUN_0047ec20` | inferred.locality | 地址相邻于 FUN_0047eb90（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047eb90 @0x0047eb90 |
| `0x0047ec60` | `FUN_0047ec60` | inferred.locality | 地址相邻于 FUN_0047eb90（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047eb90 @0x0047eb90 |
| `0x0047eca0` | `FUN_0047eca0` | inferred.locality | 地址相邻于 FUN_0047eb90（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047eb90 @0x0047eb90 |
| `0x0047ecd0` | `FUN_0047ecd0` | inferred.locality | 地址相邻于 FUN_0047eb90（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047eb90 @0x0047eb90 |
| `0x0047ed00` | `FUN_0047ed00` | inferred.locality | 地址相邻于 FUN_0047eb90（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047eb90 @0x0047eb90 |
| `0x0047ed40` | `FUN_0047ed40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 303B，2 处调用 |
| `0x0047ed80` | `FUN_0047ed80` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 303B，2 处调用 |
| `0x0047edc0` | `FUN_0047edc0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 304B，2 处调用 |
| `0x0047ee00` | `FUN_0047ee00` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 208B，2 处调用 |
| `0x0047ee30` | `FUN_0047ee30` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 208B，2 处调用 |
| `0x0047ee60` | `FUN_0047ee60` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 208B，2 处调用 |
| `0x0047ee90` | `FUN_0047ee90` | inferred.locality | 地址相邻于 FUN_0047f000（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047f000 @0x0047f000 |
| `0x0047eec0` | `FUN_0047eec0` | inferred.locality | 地址相邻于 FUN_0047f000（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047f000 @0x0047f000 |
| `0x0047eef0` | `FUN_0047eef0` | inferred.locality | 地址相邻于 FUN_0047f000（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047f000 @0x0047f000 |
| `0x0047ef20` | `FUN_0047ef20` | inferred.locality | 地址相邻于 FUN_0047f000（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047f000 @0x0047f000 |
| `0x0047ef50` | `FUN_0047ef50` | inferred.locality | 地址相邻于 FUN_0047f000（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047f000 @0x0047f000 |
| `0x0047ef90` | `FUN_0047ef90` | inferred.locality | 地址相邻于 FUN_0047f000（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0047f000 @0x0047f000 |
| `0x0047f000` | `FUN_0047f000` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x0047fd10` | `FUN_0047fd10` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x0047fdf0` | `FUN_0047fdf0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x0047fed0` | `FUN_0047fed0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x0047ffb0` | `FUN_0047ffb0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×11 |

#### 段 `0x00480000`–`0x0048ffff` — 649 个函数

| 地址 | 名称 | 类别 | 职责 | 证据 |
|---|---|---|---|---|
| `0x00480090` | `FUN_00480090` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004800e0` | `FUN_004800e0` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00480130` | `FUN_00480130` | inferred.locality | 地址相邻于 FUN_004800e0（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004800e0 @0x004800e0 |
| `0x00480170` | `FUN_00480170` | inferred.locality | 地址相邻于 FUN_004800e0（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004800e0 @0x004800e0 |
| `0x004801a0` | `FUN_004801a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 159B |
| `0x004801c0` | `FUN_004801c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00480770` | `FUN_00480770` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00480ba0` | `FUN_00480ba0` | inferred.locality | 地址相邻于 FUN_00480770（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00480770 @0x00480770 |
| `0x00480c70` | `FUN_00480c70` | inferred.locality | 地址相邻于 FUN_00480c90（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00480c90 @0x00480c90 |
| `0x00480c90` | `FUN_00480c90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00480cd0` | `FUN_00480cd0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00480cf0` | `FUN_00480cf0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00480fe0` | `FUN_00480fe0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004812e0` | `FUN_004812e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004815a0` | `FUN_004815a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×16 |
| `0x00483b50` | `FUN_00483b50` | inferred.locality | 地址相邻于 FUN_004815a0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004815a0 @0x004815a0 |
| `0x00483b70` | `FUN_00483b70` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×19 |
| `0x00483c50` | `FUN_00483c50` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×19 |
| `0x00483d30` | `FUN_00483d30` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×19 |
| `0x00483e10` | `FUN_00483e10` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×19 |
| `0x00483ef0` | `FUN_00483ef0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004843d0` | `FUN_004843d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004848d0` | `FUN_004848d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00484b30` | `FUN_00484b30` | inferred.locality | 地址相邻于 FUN_004848d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004848d0 @0x004848d0 |
| `0x00484b80` | `FUN_00484b80` | inferred.locality | 地址相邻于 FUN_004848d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004848d0 @0x004848d0 |
| `0x00484c10` | `FUN_00484c10` | inferred.locality | 地址相邻于 FUN_004848d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004848d0 @0x004848d0 |
| `0x00484ca0` | `FUN_00484ca0` | inferred.locality | 地址相邻于 FUN_00484d50（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00484d50 @0x00484d50 |
| `0x00484d30` | `FUN_00484d30` | inferred.locality | 地址相邻于 FUN_00484d50（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00484d50 @0x00484d50 |
| `0x00484d50` | `FUN_00484d50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00484d80` | `FUN_00484d80` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00484ed0` | `FUN_00484ed0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00485020` | `FUN_00485020` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00485170` | `FUN_00485170` | inferred.locality | 地址相邻于 FUN_00485020（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00485020 @0x00485020 |
| `0x00485270` | `FUN_00485270` | inferred.locality | 地址相邻于 FUN_00485020（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00485020 @0x00485020 |
| `0x00485360` | `FUN_00485360` | inferred.locality | 地址相邻于 FUN_00485560（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00485560 @0x00485560 |
| `0x00485460` | `FUN_00485460` | inferred.locality | 地址相邻于 FUN_00485560（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00485560 @0x00485560 |
| `0x00485560` | `FUN_00485560` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00485830` | `FUN_00485830` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00486b60` | `FUN_00486b60` | inferred.locality | 地址相邻于 FUN_00485830（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00485830 @0x00485830 |
| `0x00486ba0` | `FUN_00486ba0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00486de0` | `FUN_00486de0` | inferred.locality | 地址相邻于 FUN_00486ba0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00486ba0 @0x00486ba0 |
| `0x00486e10` | `FUN_00486e10` | stub.forward | 单跳转发到 FUN_00486e10 | [观察] 唯一调用，1 个实参 |
| `0x00486e40` | `FUN_00486e40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 51B |
| `0x00486e50` | `FUN_00486e50` | inferred.locality | 地址相邻于 FUN_00486ba0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00486ba0 @0x00486ba0 |
| `0x00486e80` | `FUN_00486e80` | inferred.locality | 地址相邻于 FUN_00486ba0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00486ba0 @0x00486ba0 |
| `0x00486ee0` | `FUN_00486ee0` | inferred.locality | 地址相邻于 FUN_00486ba0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00486ba0 @0x00486ba0 |
| `0x00486f30` | `FUN_00486f30` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00486f80` | `FUN_00486f80` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00486fd0` | `FUN_00486fd0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00487020` | `FUN_00487020` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x00487070` | `FUN_00487070` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 234B，3 处调用 |
| `0x004870c0` | `FUN_004870c0` | inferred.locality | 地址相邻于 FUN_00487340（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00487340 @0x00487340 |
| `0x00487110` | `FUN_00487110` | inferred.locality | 地址相邻于 FUN_00487340（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00487340 @0x00487340 |
| `0x00487160` | `FUN_00487160` | inferred.locality | 地址相邻于 FUN_00487340（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00487340 @0x00487340 |
| `0x004871a0` | `FUN_004871a0` | inferred.locality | 地址相邻于 FUN_00487340（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00487340 @0x00487340 |
| `0x004871e0` | `FUN_004871e0` | inferred.locality | 地址相邻于 FUN_00487340（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00487340 @0x00487340 |
| `0x00487290` | `FUN_00487290` | inferred.locality | 地址相邻于 FUN_00487340（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00487340 @0x00487340 |
| `0x00487340` | `FUN_00487340` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004874a0` | `FUN_004874a0` | inferred.locality | 地址相邻于 FUN_00487340（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00487340 @0x00487340 |
| `0x00487520` | `FUN_00487520` | stub.forward | 单跳转发到 FUN_00487520 | [观察] 唯一调用，0 个实参 |
| `0x00487530` | `FUN_00487530` | inferred.locality | 地址相邻于 iterator::operator+=（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = iterator::operator+= @0x004875b0 |
| `0x00487550` | `FUN_00487550` | inferred.locality | 地址相邻于 iterator::operator+=（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = iterator::operator+= @0x004875b0 |
| `0x004875b0` | `iterator::operator+=` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004875d0` | `FUN_004875d0` | inferred.locality | 地址相邻于 iterator::operator+=（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = iterator::operator+= @0x004875b0 |
| `0x004875f0` | `FUN_004875f0` | stub.forward | 单跳转发到 FUN_004875f0 | [观察] 唯一调用，1 个实参 |
| `0x00487640` | `FUN_00487640` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x00487670` | `FUN_00487670` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004876a0` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004876d0` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004876f0` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487710` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487730` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487750` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487770` | `FID_conflict:vbase_destructor'` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×14 |
| `0x00487790` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004877b0` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004877d0` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004877f0` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487810` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487830` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487850` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487870` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487890` | `FID_conflict:vbase_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004878ae` | `FUN_004878ae` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004878b6` | `FUN_004878b6` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004878be` | `FUN_004878be` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004878c6` | `FUN_004878c6` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004878d1` | `FUN_004878d1` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004878d9` | `FUN_004878d9` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004878e4` | `FUN_004878e4` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004878ec` | `FUN_004878ec` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004878f7` | `FUN_004878f7` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004878ff` | `FUN_004878ff` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0048790a` | `FUN_0048790a` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487912` | `FUN_00487912` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0048791d` | `FUN_0048791d` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487925` | `FUN_00487925` | inferred.locality | 地址相邻于 FUN_0048791d（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048791d @0x0048791d |
| `0x00487930` | `FUN_00487930` | inferred.locality | 地址相邻于 FUN_00487938（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00487938 @0x00487938 |
| `0x00487938` | `FUN_00487938` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487943` | `FUN_00487943` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0048794b` | `FUN_0048794b` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487956` | `FUN_00487956` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0048795e` | `FUN_0048795e` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487969` | `FUN_00487969` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487971` | `FUN_00487971` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0048797c` | `FUN_0048797c` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487984` | `FUN_00487984` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0048798f` | `FUN_0048798f` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487997` | `FUN_00487997` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004879a2` | `FUN_004879a2` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004879aa` | `FUN_004879aa` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004879b5` | `FUN_004879b5` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004879bd` | `FUN_004879bd` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004879c8` | `FUN_004879c8` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004879d0` | `FUN_004879d0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004879db` | `FUN_004879db` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004879e3` | `FUN_004879e3` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004879eb` | `FUN_004879eb` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004879f3` | `FUN_004879f3` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004879fb` | `FUN_004879fb` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487a03` | `FUN_00487a03` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487a0b` | `FUN_00487a0b` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487a13` | `FUN_00487a13` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487a1b` | `FUN_00487a1b` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487a23` | `FUN_00487a23` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487a2b` | `FUN_00487a2b` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487a33` | `FUN_00487a33` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487a3b` | `FUN_00487a3b` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487a43` | `FUN_00487a43` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487a4b` | `FUN_00487a4b` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487a53` | `FUN_00487a53` | inferred.locality | 地址相邻于 FUN_00487a4b（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00487a4b @0x00487a4b |
| `0x00487a5b` | `FUN_00487a5b` | inferred.locality | 地址相邻于 FUN_00487a63（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00487a63 @0x00487a63 |
| `0x00487a63` | `FUN_00487a63` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487a70` | `FUN_00487a70` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00487a90` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487ac0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487af0` | `FUN_00487af0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487b20` | `FUN_00487b20` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487b50` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487b80` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487bc0` | `FUN_00487bc0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487c00` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487c40` | `FUN_00487c40` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487c70` | `FUN_00487c70` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487ca0` | `FUN_00487ca0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487cd0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487d00` | `FUN_00487d00` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487d30` | `FUN_00487d30` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487d70` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487da0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487de0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487e20` | `_Blocking_recipient::scalar_deleting_` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487e50` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487e80` | `FUN_00487e80` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487eb0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487ef0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487f20` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487f50` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487f80` | `FUN_00487f80` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487fb0` | `FUN_00487fb0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00487fe0` | `FUN_00487fe0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488010` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488040` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488070` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004880a0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004880d0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488100` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488130` | `FUN_00488130` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488160` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004881a0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004881d0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488200` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488230` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488260` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488290` | `FUN_00488290` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004882c0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004882f0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488320` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488350` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488380` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004883b0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004883e0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488410` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488440` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488470` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004884a0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004884d0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488500` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488530` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488560` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488590` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004885c0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004885f0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488620` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488650` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488680` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004886b0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004886e0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488710` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488740` | `FUN_00488740` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488770` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004887a0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004887d0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488810` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488850` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488880` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004888b0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004888e0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488910` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488950` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488990` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004889d0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488a10` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488a50` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488a80` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488ab0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488af0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488b30` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488b60` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488b90` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488bc0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488bf0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488c20` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488c60` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488ca0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488cd0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488d10` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488d50` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488d90` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488dc0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488df0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488e20` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488e50` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488e80` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488eb0` | `FUN_00488eb0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488ee0` | `FUN_00488ee0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488f10` | `FUN_00488f10` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488f50` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488f80` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488fc0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00488ff0` | `FUN_00488ff0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489020` | `FUN_00489020` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489050` | `FUN_00489050` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489090` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004890c0` | `FUN_004890c0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004890f0` | `FUN_004890f0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489120` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489150` | `FUN_00489150` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489180` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004891b0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004891e0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489220` | `FUN_00489220` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489260` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489290` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004892c0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489300` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489330` | `FUN_00489330` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489360` | `FUN_00489360` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489390` | `FUN_00489390` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004893c0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004893f0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489420` | `FUN_00489420` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489460` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489490` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004894c0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004894f0` | `_Blocking_recipient::scalar_deleting_` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489520` | `FUN_00489520` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489550` | `FUN_00489550` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489580` | `FUN_00489580` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004895c0` | `FUN_004895c0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489600` | `FUN_00489600` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489640` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489680` | `FUN_00489680` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004896c0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489700` | `FUN_00489700` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489740` | `FUN_00489740` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489780` | `FUN_00489780` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004897b0` | `FUN_004897b0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004897e0` | `FUN_004897e0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489820` | `FUN_00489820` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489860` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489890` | `FUN_00489890` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004898d0` | `FUN_004898d0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489910` | `FUN_00489910` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489940` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489970` | `FUN_00489970` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004899a0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004899d0` | `FUN_004899d0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489a10` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489a40` | `FUN_00489a40` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489a70` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489aa0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489ad0` | `FUN_00489ad0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489b00` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489b30` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489b60` | `FUN_00489b60` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489ba0` | `FUN_00489ba0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489bd0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489c00` | `FUN_00489c00` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489c40` | `FUN_00489c40` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489c80` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489cb0` | `FUN_00489cb0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489ce0` | `FUN_00489ce0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489d20` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489d50` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489d80` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489db0` | `FID_conflict:scalar_deleting_destruct` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489de0` | `FUN_00489de0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489e10` | `FUN_00489e10` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00489e40` | `FUN_00489e40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 235B |
| `0x00489e60` | `FUN_00489e60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00489f00` | `FUN_00489f00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00489fa0` | `FUN_00489fa0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0048a000` | `FUN_0048a000` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0048a140` | `FUN_0048a140` | inferred.locality | 地址相邻于 FUN_0048a000（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048a000 @0x0048a000 |
| `0x0048a1a0` | `FUN_0048a1a0` | inferred.locality | 地址相邻于 FUN_0048a000（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048a000 @0x0048a000 |
| `0x0048a210` | `FUN_0048a210` | inferred.locality | 地址相邻于 FUN_0048a000（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048a000 @0x0048a000 |
| `0x0048a280` | `FUN_0048a280` | inferred.locality | 地址相邻于 FUN_0048a370（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048a370 @0x0048a370 |
| `0x0048a300` | `FUN_0048a300` | inferred.locality | 地址相邻于 FUN_0048a370（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048a370 @0x0048a370 |
| `0x0048a370` | `FUN_0048a370` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048a3b0` | `FUN_0048a3b0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048a490` | `FUN_0048a490` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048a5d0` | `_Adopt` | std.iterator | std.iterator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0048a600` | `FUN_0048a600` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048a650` | `FUN_0048a650` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048a6f0` | `FUN_0048a6f0` | stub.forward | 单跳转发到 FUN_0048a6f0 | [观察] 唯一调用，1 个实参 |
| `0x0048a720` | `FUN_0048a720` | stub.forward | 单跳转发到 FUN_0048a720 | [观察] 唯一调用，1 个实参 |
| `0x0048a750` | `FUN_0048a750` | inferred.locality | 地址相邻于 _Atomic_exchange_4（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = _Atomic_exchange_4 @0x0048a820 |
| `0x0048a7f0` | `FUN_0048a7f0` | inferred.locality | 地址相邻于 _Atomic_exchange_4（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = _Atomic_exchange_4 @0x0048a820 |
| `0x0048a820` | `_Atomic_exchange_4` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048a8a0` | `_Atomic_load_4` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0048a910` | `FUN_0048a910` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048a930` | `FUN_0048a930` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 378B |
| `0x0048a980` | `FUN_0048a980` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 378B |
| `0x0048a9d0` | `FUN_0048a9d0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048aa70` | `FUN_0048aa70` | inferred.locality | 地址相邻于 FUN_0048a9d0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048a9d0 @0x0048a9d0 |
| `0x0048ab10` | `FUN_0048ab10` | inferred.locality | 地址相邻于 _Check_C_return（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = _Check_C_return @0x0048abb0 |
| `0x0048abb0` | `_Check_C_return` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Check_C_return |
| `0x0048abd0` | `FUN_0048abd0` | stub.forward | 单跳转发到 FUN_0048abd0 | [观察] 唯一调用，0 个实参 |
| `0x0048abe0` | `FUN_0048abe0` | inferred.locality | 地址相邻于 FID_conflict:_Compare_exchange_relaxed_4（类别 named.other），推 | [推断] 最近已分类邻居 = FID_conflict:_Compare_exchange_relaxed_4 @0x0048ac10 |
| `0x0048ac10` | `FID_conflict:_Compare_exchange_relaxed` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = FID_conflict:_Compare_exchange_relaxed_4 |
| `0x0048ac50` | `FUN_0048ac50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0048ac90` | `_Current_exception` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x0048acf0` | `Decref` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048ad10` | `Decref` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Decref |
| `0x0048ad40` | `Decref` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0048ad60` | `Decwref` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Decwref |
| `0x0048ad90` | `FUN_0048ad90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048adc0` | `Delete_this` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048ae00` | `_Destroy` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0048ae40` | `_Destroy` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0048ae80` | `_Destroy` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0048aec0` | `_Destroy` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0048af00` | `_Destroy` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0048af50` | `FUN_0048af50` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048af90` | `_Destroy` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x0048afe0` | `FUN_0048afe0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048b040` | `FUN_0048b040` | inferred.locality | 地址相邻于 FUN_0048afe0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048afe0 @0x0048afe0 |
| `0x0048b070` | `FUN_0048b070` | inferred.locality | 地址相邻于 FUN_0048b0a0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048b0a0 @0x0048b0a0 |
| `0x0048b0a0` | `FUN_0048b0a0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048b0d0` | `Empty` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048b100` | `FID_conflict:_Exchange_relaxed_4` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048b110` | `FUN_0048b110` | boost.asio | boost.asio 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048b150` | `FUN_0048b150` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 153B |
| `0x0048b170` | `FUN_0048b170` | inferred.locality | 地址相邻于 _Getcont（类别 std.iterator），推断同属该模块 | [推断] 最近已分类邻居 = _Getcont @0x0048b190 |
| `0x0048b190` | `_Getcont` | std.iterator | std.iterator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0048b1c0` | `Getimpl` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048b1e0` | `_Getptr` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0048b200` | `_Getstate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048b260` | `FUN_0048b260` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048b4d0` | `_Incref` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048b4f0` | `FUN_0048b4f0` | inferred.locality | 地址相邻于 _Incref（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = _Incref @0x0048b4d0 |
| `0x0048b530` | `_Incref` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048b550` | `_Load_acquire_4` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048b570` | `Local` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0048b5b0` | `FUN_0048b5b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048b5e0` | `FUN_0048b5e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 388B |
| `0x0048b630` | `_Memory_order_upper_bound` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048b660` | `FUN_0048b660` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048b7a0` | `FUN_0048b7a0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0048b81b` | `Catch_All@0048b81b` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048b841` | `FUN_0048b841` | inferred.locality | 地址相邻于 Catch_All@0048b81b（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@0048b81b @0x0048b81b |
| `0x0048b880` | `_RethrowException` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0048b8a0` | `Set` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0048b8c0` | `_Set_ptr_rep` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048b8e0` | `FUN_0048b8e0` | std.iterator | std.iterator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048b900` | `FUN_0048b900` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048b930` | `FUN_0048b930` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048b9f0` | `Swap` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048ba30` | `Swap` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048ba70` | `FUN_0048ba70` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048bb30` | `FUN_0048bb30` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048bb90` | `FUN_0048bb90` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048bc60` | `FUN_0048bc60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048bd90` | `FUN_0048bd90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048bde0` | `FUN_0048bde0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048be90` | `FUN_0048be90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048bf40` | `FUN_0048bf40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048bff0` | `FUN_0048bff0` | inferred.locality | 地址相邻于 FUN_0048bf40（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048bf40 @0x0048bf40 |
| `0x0048c020` | `FUN_0048c020` | inferred.locality | 地址相邻于 FUN_0048bf40（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048bf40 @0x0048bf40 |
| `0x0048c050` | `FUN_0048c050` | inferred.locality | 地址相邻于 FUN_0048bf40（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048bf40 @0x0048bf40 |
| `0x0048c080` | `FUN_0048c080` | inferred.locality | 地址相邻于 FUN_0048bf40（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048bf40 @0x0048bf40 |
| `0x0048c0b0` | `FUN_0048c0b0` | inferred.locality | 地址相邻于 FUN_0048bf40（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048bf40 @0x0048bf40 |
| `0x0048c0e0` | `FUN_0048c0e0` | inferred.locality | 地址相邻于 get（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = get @0x0048c1d0 |
| `0x0048c110` | `FUN_0048c110` | inferred.locality | 地址相邻于 get（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = get @0x0048c1d0 |
| `0x0048c140` | `FUN_0048c140` | inferred.locality | 地址相邻于 get（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = get @0x0048c1d0 |
| `0x0048c170` | `FUN_0048c170` | inferred.locality | 地址相邻于 get（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = get @0x0048c1d0 |
| `0x0048c1a0` | `FUN_0048c1a0` | inferred.locality | 地址相邻于 get（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = get @0x0048c1d0 |
| `0x0048c1d0` | `get` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048c1f0` | `FUN_0048c1f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048c210` | `FUN_0048c210` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048c240` | `FUN_0048c240` | inferred.locality | 地址相邻于 FUN_0048c210（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048c210 @0x0048c210 |
| `0x0048c290` | `FUN_0048c290` | std.length_error | std.length_error 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048c2b0` | `FUN_0048c2b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 99B |
| `0x0048c2d0` | `FUN_0048c2d0` | inferred.locality | 地址相邻于 FUN_0048c290（类别 std.length_error），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048c290 @0x0048c290 |
| `0x0048c2f0` | `FUN_0048c2f0` | inferred.locality | 地址相邻于 FUN_0048c290（类别 std.length_error），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048c290 @0x0048c290 |
| `0x0048c330` | `FUN_0048c330` | inferred.locality | 地址相邻于 FUN_0048c290（类别 std.length_error），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048c290 @0x0048c290 |
| `0x0048c3b0` | `FUN_0048c3b0` | inferred.locality | 地址相邻于 FUN_0048c290（类别 std.length_error），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048c290 @0x0048c290 |
| `0x0048c490` | `FUN_0048c490` | stub.forward | 单跳转发到 FUN_0048c490 | [观察] 唯一调用，1 个实参 |
| `0x0048c4b0` | `FUN_0048c4b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 193B |
| `0x0048c4f0` | `FUN_0048c4f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 92B |
| `0x0048c520` | `FUN_0048c520` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 180B |
| `0x0048c550` | `FUN_0048c550` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 162B |
| `0x0048c580` | `FUN_0048c580` | inferred.locality | 地址相邻于 FUN_0048c670（类别 boost.math），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048c670 @0x0048c670 |
| `0x0048c5b0` | `FUN_0048c5b0` | inferred.locality | 地址相邻于 FUN_0048c670（类别 boost.math），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048c670 @0x0048c670 |
| `0x0048c620` | `FUN_0048c620` | inferred.locality | 地址相邻于 FUN_0048c670（类别 boost.math），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048c670 @0x0048c670 |
| `0x0048c670` | `FUN_0048c670` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048c730` | `FUN_0048c730` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048c750` | `FUN_0048c750` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048c770` | `FUN_0048c770` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048c790` | `FUN_0048c790` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048c7b0` | `FUN_0048c7b0` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048c7d0` | `FUN_0048c7d0` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048c7f0` | `allocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048c820` | `allocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048c850` | `allocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048c880` | `allocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048c8b0` | `allocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048c8e0` | `allocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0048c910` | `allocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x0048c940` | `FUN_0048c940` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0048c9a0` | `FUN_0048c9a0` | inferred.locality | 地址相邻于 FUN_0048c940（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048c940 @0x0048c940 |
| `0x0048c9d0` | `FUN_0048c9d0` | inferred.locality | 地址相邻于 FUN_0048c940（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048c940 @0x0048c940 |
| `0x0048c9f0` | `FUN_0048c9f0` | inferred.locality | 地址相邻于 FUN_0048c940（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048c940 @0x0048c940 |
| `0x0048ca10` | `FUN_0048ca10` | inferred.locality | 地址相邻于 FUN_0048c940（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048c940 @0x0048c940 |
| `0x0048ca40` | `FUN_0048ca40` | inferred.locality | 地址相邻于 FUN_0048c940（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048c940 @0x0048c940 |
| `0x0048ca70` | `FUN_0048ca70` | inferred.locality | 地址相邻于 FUN_0048c940（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048c940 @0x0048c940 |
| `0x0048caa0` | `FUN_0048caa0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 168B，2 处调用 |
| `0x0048cad0` | `FUN_0048cad0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 168B，2 处调用 |
| `0x0048cb00` | `FUN_0048cb00` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 168B，2 处调用 |
| `0x0048cb30` | `FUN_0048cb30` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 166B，2 处调用 |
| `0x0048cb60` | `FUN_0048cb60` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 169B，2 处调用 |
| `0x0048cb90` | `FUN_0048cb90` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 169B，2 处调用 |
| `0x0048cbc0` | `FUN_0048cbc0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 169B，2 处调用 |
| `0x0048cbf0` | `FUN_0048cbf0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 168B，2 处调用 |
| `0x0048cc10` | `FUN_0048cc10` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 168B，2 处调用 |
| `0x0048cc30` | `FUN_0048cc30` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 168B，2 处调用 |
| `0x0048cc60` | `FUN_0048cc60` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 167B，2 处调用 |
| `0x0048cc90` | `FUN_0048cc90` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 168B，2 处调用 |
| `0x0048ccc0` | `FUN_0048ccc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048ccf0` | `FUN_0048ccf0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048cd20` | `FUN_0048cd20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 302B |
| `0x0048cd50` | `FUN_0048cd50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048cd80` | `FUN_0048cd80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 300B |
| `0x0048cdb0` | `FUN_0048cdb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048cde0` | `FUN_0048cde0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048ce10` | `FUN_0048ce10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048ce40` | `FUN_0048ce40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048ce70` | `FUN_0048ce70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 287B |
| `0x0048cea0` | `FUN_0048cea0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048ced0` | `FUN_0048ced0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 286B |
| `0x0048cf00` | `FUN_0048cf00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048cf30` | `FUN_0048cf30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 302B |
| `0x0048cf60` | `FUN_0048cf60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048cf90` | `FUN_0048cf90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048cfc0` | `FUN_0048cfc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048cff0` | `FUN_0048cff0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048d020` | `FUN_0048d020` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048d050` | `FUN_0048d050` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048d080` | `FUN_0048d080` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048d0b0` | `FUN_0048d0b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 288B |
| `0x0048d0e0` | `FUN_0048d0e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 297B |
| `0x0048d110` | `FUN_0048d110` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 313B |
| `0x0048d140` | `FUN_0048d140` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 299B |
| `0x0048d170` | `FUN_0048d170` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 299B |
| `0x0048d1a0` | `FUN_0048d1a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 299B |
| `0x0048d1d0` | `FUN_0048d1d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d200` | `FUN_0048d200` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d230` | `FUN_0048d230` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d260` | `FUN_0048d260` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d290` | `FUN_0048d290` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d2c0` | `FUN_0048d2c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d2f0` | `FUN_0048d2f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d320` | `FUN_0048d320` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d350` | `FUN_0048d350` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d380` | `FUN_0048d380` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d3b0` | `FUN_0048d3b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d3e0` | `FUN_0048d3e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d410` | `FUN_0048d410` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d440` | `FUN_0048d440` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d470` | `FUN_0048d470` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d4a0` | `FUN_0048d4a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d4d0` | `FUN_0048d4d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d500` | `FUN_0048d500` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d530` | `FUN_0048d530` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d560` | `FUN_0048d560` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d590` | `FUN_0048d590` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d5c0` | `FUN_0048d5c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d5f0` | `FUN_0048d5f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d620` | `FUN_0048d620` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d650` | `FUN_0048d650` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d680` | `FUN_0048d680` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d6b0` | `FUN_0048d6b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d6e0` | `FUN_0048d6e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048d710` | `FUN_0048d710` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d740` | `FUN_0048d740` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d770` | `FUN_0048d770` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048d7a0` | `FUN_0048d7a0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048d7e0` | `FUN_0048d7e0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048d820` | `FUN_0048d820` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048d860` | `FUN_0048d860` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048d8a0` | `FUN_0048d8a0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048d8e0` | `FUN_0048d8e0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048d920` | `FUN_0048d920` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048d960` | `FUN_0048d960` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048d9a0` | `FUN_0048d9a0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048d9e0` | `FUN_0048d9e0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048da20` | `FUN_0048da20` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048da60` | `FUN_0048da60` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048daa0` | `FUN_0048daa0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048dae0` | `FUN_0048dae0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048db20` | `FUN_0048db20` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048db60` | `FUN_0048db60` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048dba0` | `FUN_0048dba0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048dbe0` | `FUN_0048dbe0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048dc20` | `FUN_0048dc20` | inferred.locality | 地址相邻于 FUN_0048dbe0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048dbe0 @0x0048dbe0 |
| `0x0048dc40` | `FUN_0048dc40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 210B |
| `0x0048dc70` | `FUN_0048dc70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 225B |
| `0x0048dca0` | `FUN_0048dca0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 284B |
| `0x0048dcd0` | `FUN_0048dcd0` | inferred.locality | 地址相邻于 FUN_0048dd50（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048dd50 @0x0048dd50 |
| `0x0048dcf0` | `FUN_0048dcf0` | inferred.locality | 地址相邻于 FUN_0048dd50（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048dd50 @0x0048dd50 |
| `0x0048dd10` | `FUN_0048dd10` | inferred.locality | 地址相邻于 FUN_0048dd50（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048dd50 @0x0048dd50 |
| `0x0048dd50` | `FUN_0048dd50` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048ddb0` | `FUN_0048ddb0` | inferred.locality | 地址相邻于 FUN_0048dd50（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048dd50 @0x0048dd50 |
| `0x0048ddd0` | `FUN_0048ddd0` | inferred.locality | 地址相邻于 FUN_0048dd50（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048dd50 @0x0048dd50 |
| `0x0048ddf0` | `FUN_0048ddf0` | inferred.locality | 地址相邻于 FUN_0048dd50（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048dd50 @0x0048dd50 |
| `0x0048de10` | `FUN_0048de10` | inferred.locality | 地址相邻于 atomic_store（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = atomic_store @0x0048df30 |
| `0x0048de70` | `FUN_0048de70` | inferred.locality | 地址相邻于 atomic_store（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = atomic_store @0x0048df30 |
| `0x0048dee0` | `FUN_0048dee0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 346B |
| `0x0048df30` | `atomic_store` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0048df50` | `atomic_load_explicit` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x0048dfa0` | `FUN_0048dfa0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 156B |
| `0x0048dfc0` | `FUN_0048dfc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048dfe0` | `FUN_0048dfe0` | inferred.locality | 地址相邻于 FUN_0048dfc0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048dfc0 @0x0048dfc0 |
| `0x0048e050` | `FUN_0048e050` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 172B |
| `0x0048e070` | `FUN_0048e070` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0048e140` | `FUN_0048e140` | inferred.locality | 地址相邻于 FUN_0048e070（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048e070 @0x0048e070 |
| `0x0048e1b0` | `FUN_0048e1b0` | inferred.locality | 地址相邻于 FUN_0048e070（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048e070 @0x0048e070 |
| `0x0048e230` | `FUN_0048e230` | inferred.locality | 地址相邻于 FUN_0048e070（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048e070 @0x0048e070 |
| `0x0048e2c0` | `FUN_0048e2c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 215B |
| `0x0048e300` | `FUN_0048e300` | inferred.locality | 地址相邻于 FUN_0048e340（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048e340 @0x0048e340 |
| `0x0048e320` | `FUN_0048e320` | inferred.locality | 地址相邻于 FUN_0048e340（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048e340 @0x0048e340 |
| `0x0048e340` | `FUN_0048e340` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048e3b0` | `FUN_0048e3b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 387B |
| `0x0048e400` | `begin` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×20 |
| `0x0048e420` | `FUN_0048e420` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048e4b0` | `FUN_0048e4b0` | inferred.locality | 地址相邻于 FUN_0048e420（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048e420 @0x0048e420 |
| `0x0048e500` | `FUN_0048e500` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0048e540` | `FUN_0048e540` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0048e580` | `FUN_0048e580` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0048e5c0` | `FUN_0048e5c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0048e600` | `FUN_0048e600` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0048e640` | `FUN_0048e640` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0048e680` | `FUN_0048e680` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0048e6c0` | `FUN_0048e6c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0048e700` | `FUN_0048e700` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0048e740` | `FUN_0048e740` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0048e780` | `FUN_0048e780` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 118B |
| `0x0048e7a0` | `FUN_0048e7a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0048e7e0` | `FUN_0048e7e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0048e820` | `FUN_0048e820` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0048e860` | `FUN_0048e860` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0048e8a0` | `FUN_0048e8a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0048e8e0` | `FUN_0048e8e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0048e920` | `FUN_0048e920` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0048e960` | `FUN_0048e960` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0048e990` | `FUN_0048e990` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0048e9c0` | `FUN_0048e9c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0048e9f0` | `FUN_0048e9f0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 519B，3 处调用 |
| `0x0048ea50` | `FUN_0048ea50` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 535B，3 处调用 |
| `0x0048eab0` | `FUN_0048eab0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 521B，3 处调用 |
| `0x0048eb10` | `FUN_0048eb10` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 518B，3 处调用 |
| `0x0048eb70` | `FUN_0048eb70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0048ebb0` | `FUN_0048ebb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0048ebf0` | `FUN_0048ebf0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0048ec30` | `FUN_0048ec30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0048ec70` | `FUN_0048ec70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0048ecb0` | `FUN_0048ecb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0048ecf0` | `FUN_0048ecf0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0048ed30` | `FUN_0048ed30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0048ed70` | `FUN_0048ed70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0048eda0` | `FUN_0048eda0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 370B |
| `0x0048edf0` | `FUN_0048edf0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 370B |
| `0x0048ee40` | `FUN_0048ee40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 369B |
| `0x0048ee90` | `FUN_0048ee90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 370B |
| `0x0048eee0` | `FUN_0048eee0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 370B |
| `0x0048ef30` | `FUN_0048ef30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 370B |
| `0x0048ef80` | `FUN_0048ef80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 192B |
| `0x0048efb0` | `FUN_0048efb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 367B |
| `0x0048f000` | `FUN_0048f000` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 203B |
| `0x0048f030` | `FUN_0048f030` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048f090` | `FUN_0048f090` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 191B |
| `0x0048f0b0` | `FUN_0048f0b0` | inferred.locality | 地址相邻于 FUN_0048f030（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048f030 @0x0048f030 |
| `0x0048f100` | `FUN_0048f100` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0048f120` | `FUN_0048f120` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0048f140` | `FUN_0048f140` | inferred.locality | 地址相邻于 FUN_0048f030（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048f030 @0x0048f030 |
| `0x0048f1a0` | `FUN_0048f1a0` | inferred.locality | 地址相邻于 FUN_0048f030（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048f030 @0x0048f030 |
| `0x0048f1c0` | `FUN_0048f1c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 271B |
| `0x0048f200` | `FUN_0048f200` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0048f220` | `FUN_0048f220` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0048f240` | `FUN_0048f240` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 271B |
| `0x0048f290` | `FUN_0048f290` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 299B |
| `0x0048f2d0` | `FUN_0048f2d0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x0048f3e0` | `FUN_0048f3e0` | inferred.locality | 地址相邻于 FUN_0048f2d0（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048f2d0 @0x0048f2d0 |
| `0x0048f400` | `FUN_0048f400` | inferred.locality | 地址相邻于 FUN_0048f2d0（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048f2d0 @0x0048f2d0 |
| `0x0048f4a0` | `FUN_0048f4a0` | inferred.locality | 地址相邻于 FUN_0048f2d0（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048f2d0 @0x0048f2d0 |
| `0x0048f510` | `FUN_0048f510` | inferred.locality | 地址相邻于 FUN_0048f5f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048f5f0 @0x0048f5f0 |
| `0x0048f590` | `FUN_0048f590` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 87B |
| `0x0048f5a0` | `FUN_0048f5a0` | inferred.locality | 地址相邻于 FUN_0048f5f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048f5f0 @0x0048f5f0 |
| `0x0048f5f0` | `FUN_0048f5f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048f610` | `FUN_0048f610` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048f650` | `FUN_0048f650` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048f670` | `FUN_0048f670` | inferred.locality | 地址相邻于 FUN_0048f650（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048f650 @0x0048f650 |
| `0x0048f6c0` | `FUN_0048f6c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 279B |
| `0x0048f710` | `FUN_0048f710` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048f780` | `FUN_0048f780` | inferred.locality | 地址相邻于 FUN_0048f710（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048f710 @0x0048f710 |
| `0x0048f830` | `FUN_0048f830` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048f8a0` | `FUN_0048f8a0` | inferred.locality | 地址相邻于 FUN_0048f830（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048f830 @0x0048f830 |
| `0x0048fc10` | `FUN_0048fc10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 280B |
| `0x0048fc60` | `FUN_0048fc60` | inferred.locality | 地址相邻于 FUN_0048fcb0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048fcb0 @0x0048fcb0 |
| `0x0048fcb0` | `FUN_0048fcb0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0048fd30` | `FUN_0048fd30` | inferred.locality | 地址相邻于 FUN_0048fcb0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048fcb0 @0x0048fcb0 |
| `0x0048fd70` | `FUN_0048fd70` | inferred.locality | 地址相邻于 FUN_0048fe10（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048fe10 @0x0048fe10 |
| `0x0048fe10` | `FUN_0048fe10` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048fef0` | `FUN_0048fef0` | inferred.locality | 地址相邻于 FUN_0048fe10（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048fe10 @0x0048fe10 |
| `0x0048ff90` | `FUN_0048ff90` | inferred.locality | 地址相邻于 FUN_0048fe10（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048fe10 @0x0048fe10 |
| `0x0048ffb0` | `FUN_0048ffb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 133B |
| `0x0048ffc0` | `FUN_0048ffc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0048fff0` | `FUN_0048fff0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |

#### 段 `0x00490000`–`0x0049ffff` — 473 个函数

| 地址 | 名称 | 类别 | 职责 | 证据 |
|---|---|---|---|---|
| `0x00490020` | `FUN_00490020` | inferred.locality | 地址相邻于 FUN_0048fff0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048fff0 @0x0048fff0 |
| `0x00490040` | `FUN_00490040` | inferred.locality | 地址相邻于 FUN_0048fff0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048fff0 @0x0048fff0 |
| `0x00490090` | `FUN_00490090` | inferred.locality | 地址相邻于 FUN_0048fff0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0048fff0 @0x0048fff0 |
| `0x004900e0` | `FUN_004900e0` | stub.forward | 单跳转发到 FUN_004900e0 | [观察] 唯一调用，1 个实参 |
| `0x004911d0` | `FUN_004911d0` | stub.forward | 单跳转发到 FUN_004911d0 | [观察] 唯一调用，1 个实参 |
| `0x00491200` | `FUN_00491200` | inferred.locality | 地址相邻于 FUN_004912e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004912e0 @0x004912e0 |
| `0x00491220` | `FUN_00491220` | inferred.locality | 地址相邻于 FUN_004912e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004912e0 @0x004912e0 |
| `0x004912e0` | `FUN_004912e0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00491330` | `FUN_00491330` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 394B |
| `0x00491390` | `FUN_00491390` | inferred.locality | 地址相邻于 FUN_004912e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004912e0 @0x004912e0 |
| `0x004913b0` | `FUN_004913b0` | stub.forward | 单跳转发到 FUN_004913b0 | [观察] 唯一调用，1 个实参 |
| `0x004913e0` | `FUN_004913e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00491420` | `FUN_00491420` | stub.forward | 单跳转发到 FUN_00491420 | [观察] 唯一调用，1 个实参 |
| `0x00491440` | `FUN_00491440` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00491490` | `FUN_00491490` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00491510` | `FUN_00491510` | stub.forward | 单跳转发到 FUN_00491510 | [观察] 唯一调用，1 个实参 |
| `0x00491540` | `FUN_00491540` | stub.forward | 单跳转发到 FUN_00491540 | [观察] 唯一调用，1 个实参 |
| `0x00491580` | `FUN_00491580` | inferred.locality | 地址相邻于 FUN_00491490（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00491490 @0x00491490 |
| `0x00491590` | `FUN_00491590` | inferred.locality | 地址相邻于 clone（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = clone @0x00491630 |
| `0x0049161c` | `FUN_0049161c` | stub.forward | 单跳转发到 FUN_0049161c | [观察] 唯一调用，1 个实参 |
| `0x00491630` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×16 |
| `0x004916db` | `FUN_004916db` | stub.forward | 单跳转发到 FUN_004916db | [观察] 唯一调用，1 个实参 |
| `0x004916f0` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x0049179b` | `FUN_0049179b` | stub.forward | 单跳转发到 FUN_0049179b | [观察] 唯一调用，1 个实参 |
| `0x004917b0` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x0049185b` | `FUN_0049185b` | stub.forward | 单跳转发到 FUN_0049185b | [观察] 唯一调用，1 个实参 |
| `0x00491870` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x0049191b` | `FUN_0049191b` | stub.forward | 单跳转发到 FUN_0049191b | [观察] 唯一调用，1 个实参 |
| `0x00491930` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x004919db` | `FUN_004919db` | stub.forward | 单跳转发到 FUN_004919db | [观察] 唯一调用，1 个实参 |
| `0x004919f0` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x00491a9b` | `FUN_00491a9b` | stub.forward | 单跳转发到 FUN_00491a9b | [观察] 唯一调用，1 个实参 |
| `0x00491ab0` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x00491b5b` | `FUN_00491b5b` | stub.forward | 单跳转发到 FUN_00491b5b | [观察] 唯一调用，1 个实参 |
| `0x00491b70` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x00491c1b` | `FUN_00491c1b` | stub.forward | 单跳转发到 FUN_00491c1b | [观察] 唯一调用，1 个实参 |
| `0x00491c30` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x00491cdb` | `FUN_00491cdb` | stub.forward | 单跳转发到 FUN_00491cdb | [观察] 唯一调用，1 个实参 |
| `0x00491cf0` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x00491d9b` | `FUN_00491d9b` | stub.forward | 单跳转发到 FUN_00491d9b | [观察] 唯一调用，1 个实参 |
| `0x00491db0` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x00491e5b` | `FUN_00491e5b` | stub.forward | 单跳转发到 FUN_00491e5b | [观察] 唯一调用，1 个实参 |
| `0x00491e70` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x00491f1b` | `FUN_00491f1b` | stub.forward | 单跳转发到 FUN_00491f1b | [观察] 唯一调用，1 个实参 |
| `0x00491f30` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x00491fdb` | `FUN_00491fdb` | stub.forward | 单跳转发到 FUN_00491fdb | [观察] 唯一调用，1 个实参 |
| `0x00491ff0` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x0049209b` | `FUN_0049209b` | stub.forward | 单跳转发到 FUN_0049209b | [观察] 唯一调用，1 个实参 |
| `0x004920b0` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x0049215b` | `FUN_0049215b` | stub.forward | 单跳转发到 FUN_0049215b | [观察] 唯一调用，1 个实参 |
| `0x00492170` | `clone` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×15 |
| `0x00492220` | `FUN_00492220` | inferred.locality | 地址相邻于 clone（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = clone @0x00492170 |
| `0x004922a0` | `FUN_004922a0` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004922c0` | `FUN_004922c0` | inferred.locality | 地址相邻于 FUN_004922a0（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004922a0 @0x004922a0 |
| `0x004923b0` | `FUN_004923b0` | inferred.locality | 地址相邻于 FUN_004922a0（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004922a0 @0x004922a0 |
| `0x004924a0` | `FUN_004924a0` | inferred.locality | 地址相邻于 FUN_004922a0（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004922a0 @0x004922a0 |
| `0x00492590` | `FUN_00492590` | inferred.locality | 地址相邻于 FUN_004922a0（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004922a0 @0x004922a0 |
| `0x00492680` | `FUN_00492680` | inferred.locality | 地址相邻于 FUN_00492a40（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00492a40 @0x00492a40 |
| `0x00492770` | `FUN_00492770` | inferred.locality | 地址相邻于 FUN_00492a40（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00492a40 @0x00492a40 |
| `0x00492860` | `FUN_00492860` | inferred.locality | 地址相邻于 FUN_00492a40（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00492a40 @0x00492a40 |
| `0x00492950` | `FUN_00492950` | inferred.locality | 地址相邻于 FUN_00492a40（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00492a40 @0x00492a40 |
| `0x00492a40` | `FUN_00492a40` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×26 |
| `0x00492bd0` | `FUN_00492bd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 234B |
| `0x00492c10` | `FUN_00492c10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 73B |
| `0x00492c20` | `FUN_00492c20` | inferred.locality | 地址相邻于 FUN_00492a40（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00492a40 @0x00492a40 |
| `0x00492c70` | `FUN_00492c70` | inferred.locality | 地址相邻于 FUN_00492e00（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00492e00 @0x00492e00 |
| `0x00492cb0` | `FUN_00492cb0` | inferred.locality | 地址相邻于 FUN_00492e00（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00492e00 @0x00492e00 |
| `0x00492e00` | `FUN_00492e00` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00492ee0` | `FUN_00492ee0` | inferred.locality | 地址相邻于 FUN_00492e00（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00492e00 @0x00492e00 |
| `0x00492f40` | `FUN_00492f40` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00492ff0` | `FUN_00492ff0` | inferred.locality | 地址相邻于 FUN_00492f40（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00492f40 @0x00492f40 |
| `0x00493010` | `FUN_00493010` | inferred.locality | 地址相邻于 FUN_00492f40（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00492f40 @0x00492f40 |
| `0x00493060` | `FUN_00493060` | inferred.locality | 地址相邻于 FUN_00492f40（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00492f40 @0x00492f40 |
| `0x004930a0` | `FUN_004930a0` | inferred.locality | 地址相邻于 SetRect（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = SetRect @0x00493120 |
| `0x004930e0` | `FUN_004930e0` | inferred.locality | 地址相邻于 SetRect（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = SetRect @0x00493120 |
| `0x00493120` | `SetRect` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = SetRect |
| `0x00493150` | `FUN_00493150` | stub.forward | 单跳转发到 FUN_00493150 | [观察] 唯一调用，1 个实参 |
| `0x00493170` | `FUN_00493170` | stub.forward | 单跳转发到 FUN_00493170 | [观察] 唯一调用，3 个实参 |
| `0x004931a0` | `FUN_004931a0` | inferred.locality | 地址相邻于 SetRect（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = SetRect @0x00493120 |
| `0x00493270` | `FUN_00493270` | inferred.locality | 地址相邻于 FUN_00493460（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00493460 @0x00493460 |
| `0x004932d0` | `FUN_004932d0` | inferred.locality | 地址相邻于 FUN_00493460（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00493460 @0x00493460 |
| `0x00493440` | `FUN_00493440` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 121B |
| `0x00493460` | `FUN_00493460` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00493520` | `FUN_00493520` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00493570` | `FUN_00493570` | inferred.locality | 地址相邻于 FUN_00493520（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00493520 @0x00493520 |
| `0x004935f0` | `FUN_004935f0` | inferred.locality | 地址相邻于 FUN_00493630（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00493630 @0x00493630 |
| `0x00493630` | `FUN_00493630` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00493680` | `FUN_00493680` | stub.forward | 单跳转发到 FUN_00493680 | [观察] 唯一调用，1 个实参 |
| `0x004936a0` | `FUN_004936a0` | stub.forward | 单跳转发到 FUN_004936a0 | [观察] 唯一调用，1 个实参 |
| `0x004936d0` | `FUN_004936d0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004936f0` | `FUN_004936f0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00493770` | `FUN_00493770` | inferred.locality | 地址相邻于 FUN_004936f0（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004936f0 @0x004936f0 |
| `0x004937c0` | `FUN_004937c0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004938b0` | `FUN_004938b0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004939a0` | `FUN_004939a0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00493a90` | `FUN_00493a90` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00493b80` | `FUN_00493b80` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00493c70` | `FUN_00493c70` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00493d60` | `FUN_00493d60` | inferred.locality | 地址相邻于 FUN_00493c70（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00493c70 @0x00493c70 |
| `0x00493e00` | `FUN_00493e00` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00493ef0` | `FUN_00493ef0` | inferred.locality | 地址相邻于 FUN_00493e00（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00493e00 @0x00493e00 |
| `0x00493f90` | `FUN_00493f90` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004940f0` | `FUN_004940f0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00494240` | `FUN_00494240` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00494390` | `FUN_00494390` | stub.forward | 单跳转发到 FUN_00494390 | [观察] 唯一调用，1 个实参 |
| `0x004943b0` | `FUN_004943b0` | inferred.locality | 地址相邻于 FUN_00494240（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00494240 @0x00494240 |
| `0x00494840` | `FUN_00494840` | stub.forward | 单跳转发到 FUN_00494840 | [观察] 唯一调用，1 个实参 |
| `0x004948a0` | `FUN_004948a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 390B |
| `0x004948e0` | `FUN_004948e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 334B |
| `0x00494920` | `FUN_00494920` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 170B |
| `0x00494940` | `FUN_00494940` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 324B |
| `0x00494990` | `what` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = what |
| `0x004949b0` | `FUN_004949b0` | inferred.locality | 地址相邻于 what（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = what @0x00494990 |
| `0x00494a00` | `FUN_00494a00` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00494ae0` | `FUN_00494ae0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00494b50` | `FUN_00494b50` | inferred.locality | 地址相邻于 FUN_00494ae0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00494ae0 @0x00494ae0 |
| `0x00494b80` | `FUN_00494b80` | inferred.locality | 地址相邻于 FUN_00494ae0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00494ae0 @0x00494ae0 |
| `0x00494bb0` | `FUN_00494bb0` | inferred.locality | 地址相邻于 FUN_00494ae0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00494ae0 @0x00494ae0 |
| `0x00494be0` | `FUN_00494be0` | inferred.locality | 地址相邻于 FUN_00494ae0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00494ae0 @0x00494ae0 |
| `0x00494c10` | `FUN_00494c10` | inferred.locality | 地址相邻于 FUN_00494ae0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00494ae0 @0x00494ae0 |
| `0x00494c40` | `FUN_00494c40` | inferred.locality | 地址相邻于 FUN_00494ae0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00494ae0 @0x00494ae0 |
| `0x00494c70` | `FUN_00494c70` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 215B，2 处调用 |
| `0x00494ca0` | `FUN_00494ca0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 231B，2 处调用 |
| `0x00494cd0` | `FUN_00494cd0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 231B，2 处调用 |
| `0x00494d00` | `FUN_00494d00` | inferred.locality | 地址相邻于 FUN_00494dd0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00494dd0 @0x00494dd0 |
| `0x00494d30` | `FUN_00494d30` | inferred.locality | 地址相邻于 FUN_00494dd0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00494dd0 @0x00494dd0 |
| `0x00494d50` | `FUN_00494d50` | inferred.locality | 地址相邻于 FUN_00494dd0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00494dd0 @0x00494dd0 |
| `0x00494d80` | `FUN_00494d80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 100B |
| `0x00494da0` | `FUN_00494da0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 171B |
| `0x00494db0` | `FUN_00494db0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 84B |
| `0x00494dd0` | `FUN_00494dd0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x00494fe0` | `FUN_00494fe0` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00495040` | `FUN_00495040` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004950a0` | `FUN_004950a0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×14 |
| `0x004952d0` | `FUN_004952d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 287B |
| `0x00495310` | `FUN_00495310` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049537b` | `Catch@0049537b` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049538e` | `Catch_All@0049538e` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004953a1` | `FUN_004953a1` | inferred.locality | 地址相邻于 Catch_All@0049538e（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@0049538e @0x0049538e |
| `0x00495400` | `current_exception` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00495420` | `FUN_00495420` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049551a` | `Catch@0049551a` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049556f` | `Catch@0049556f` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00495594` | `Catch@00495594` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004955b9` | `Catch@004955b9` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004955de` | `Catch@004955de` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00495603` | `Catch@00495603` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00495628` | `Catch@00495628` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049564d` | `Catch@0049564d` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00495672` | `Catch@00495672` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00495697` | `Catch@00495697` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@00495697 |
| `0x004956bc` | `Catch@004956bc` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004956e1` | `Catch@004956e1` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00495706` | `Catch@00495706` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049572e` | `Catch@0049572e` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00495756` | `Catch@00495756` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049577e` | `Catch@0049577e` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@0049577e |
| `0x004957a6` | `Catch_All@004957a6` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x004958a0` | `Catch_All@004958a0` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@004958a0 |
| `0x004959ff` | `FUN_004959ff` | stub.forward | 单跳转发到 FUN_004959ff | [观察] 唯一调用，0 个实参 |
| `0x00495a30` | `FUN_00495a30` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00495ac0` | `FUN_00495ac0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00495b40` | `FUN_00495b40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 315B |
| `0x00495b80` | `FUN_00495b80` | inferred.locality | 地址相邻于 FUN_00495ac0（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00495ac0 @0x00495ac0 |
| `0x00495bd0` | `FUN_00495bd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 72B |
| `0x00495bf0` | `FUN_00495bf0` | inferred.locality | 地址相邻于 FUN_00495ac0（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00495ac0 @0x00495ac0 |
| `0x00495d30` | `FUN_00495d30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 251B |
| `0x00495d60` | `FUN_00495d60` | stub.forward | 单跳转发到 FUN_00495d60 | [观察] 唯一调用，3 个实参 |
| `0x00495d80` | `FUN_00495d80` | stub.forward | 单跳转发到 FUN_00495d80 | [观察] 唯一调用，3 个实参 |
| `0x00495da0` | `FUN_00495da0` | stub.forward | 单跳转发到 FUN_00495da0 | [观察] 唯一调用，3 个实参 |
| `0x00495dc0` | `FUN_00495dc0` | stub.forward | 单跳转发到 FUN_00495dc0 | [观察] 唯一调用，3 个实参 |
| `0x00495de0` | `FUN_00495de0` | stub.forward | 单跳转发到 FUN_00495de0 | [观察] 唯一调用，3 个实参 |
| `0x00495e00` | `FUN_00495e00` | stub.forward | 单跳转发到 FUN_00495e00 | [观察] 唯一调用，3 个实参 |
| `0x00495e20` | `FUN_00495e20` | stub.forward | 单跳转发到 FUN_00495e20 | [观察] 唯一调用，3 个实参 |
| `0x00495e40` | `FUN_00495e40` | stub.forward | 单跳转发到 FUN_00495e40 | [观察] 唯一调用，2 个实参 |
| `0x00495e60` | `FUN_00495e60` | stub.forward | 单跳转发到 FUN_00495e60 | [观察] 唯一调用，2 个实参 |
| `0x00495e80` | `FUN_00495e80` | stub.forward | 单跳转发到 FUN_00495e80 | [观察] 唯一调用，2 个实参 |
| `0x00495eb0` | `FUN_00495eb0` | stub.forward | 单跳转发到 FUN_00495eb0 | [观察] 唯一调用，2 个实参 |
| `0x00495ee0` | `FUN_00495ee0` | stub.forward | 单跳转发到 FUN_00495ee0 | [观察] 唯一调用，2 个实参 |
| `0x00495f10` | `FUN_00495f10` | stub.forward | 单跳转发到 FUN_00495f10 | [观察] 唯一调用，2 个实参 |
| `0x00495f30` | `FUN_00495f30` | stub.forward | 单跳转发到 FUN_00495f30 | [观察] 唯一调用，2 个实参 |
| `0x00495f50` | `FUN_00495f50` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00495f80` | `FUN_00495f80` | inferred.locality | 地址相邻于 FUN_00495f50（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00495f50 @0x00495f50 |
| `0x00495fb0` | `FUN_00495fb0` | inferred.locality | 地址相邻于 FUN_00495f50（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00495f50 @0x00495f50 |
| `0x00495fe0` | `FUN_00495fe0` | inferred.locality | 地址相邻于 FUN_00495f50（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00495f50 @0x00495f50 |
| `0x00496010` | `FUN_00496010` | inferred.locality | 地址相邻于 FUN_00495f50（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00495f50 @0x00495f50 |
| `0x00496040` | `FUN_00496040` | inferred.locality | 地址相邻于 FUN_00495f50（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00495f50 @0x00495f50 |
| `0x00496070` | `FUN_00496070` | inferred.locality | 地址相邻于 FUN_00495f50（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00495f50 @0x00495f50 |
| `0x004960a0` | `FUN_004960a0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 196B，2 处调用 |
| `0x004960d0` | `FUN_004960d0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 196B，2 处调用 |
| `0x00496100` | `FUN_00496100` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 196B，2 处调用 |
| `0x00496130` | `FUN_00496130` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 194B，2 处调用 |
| `0x00496160` | `FUN_00496160` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 197B，2 处调用 |
| `0x00496190` | `FUN_00496190` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 197B，2 处调用 |
| `0x004961c0` | `FUN_004961c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 197B，2 处调用 |
| `0x004961f0` | `FUN_004961f0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 196B，2 处调用 |
| `0x00496220` | `FUN_00496220` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 196B，2 处调用 |
| `0x00496250` | `FUN_00496250` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 196B，2 处调用 |
| `0x00496280` | `FUN_00496280` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 195B，2 处调用 |
| `0x004962b0` | `FUN_004962b0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 196B，2 处调用 |
| `0x004962e0` | `FUN_004962e0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 283B，3 处调用 |
| `0x00496310` | `FUN_00496310` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 297B，3 处调用 |
| `0x00496340` | `FUN_00496340` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 297B，3 处调用 |
| `0x00496370` | `FUN_00496370` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 283B，3 处调用 |
| `0x004963a0` | `FUN_004963a0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 295B，3 处调用 |
| `0x004963d0` | `FUN_004963d0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 283B，3 处调用 |
| `0x00496400` | `FUN_00496400` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 283B，3 处调用 |
| `0x00496430` | `FUN_00496430` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 297B，3 处调用 |
| `0x00496460` | `FUN_00496460` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 283B，3 处调用 |
| `0x00496490` | `FUN_00496490` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 282B，3 处调用 |
| `0x004964c0` | `FUN_004964c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 283B，3 处调用 |
| `0x004964f0` | `FUN_004964f0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 281B，3 处调用 |
| `0x00496520` | `FUN_00496520` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 283B，3 处调用 |
| `0x00496550` | `FUN_00496550` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 297B，3 处调用 |
| `0x00496580` | `FUN_00496580` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 283B，3 处调用 |
| `0x004965b0` | `FUN_004965b0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 283B，3 处调用 |
| `0x004965e0` | `FUN_004965e0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 283B，3 处调用 |
| `0x00496610` | `FUN_00496610` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 283B，3 处调用 |
| `0x00496640` | `FUN_00496640` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 283B，3 处调用 |
| `0x00496670` | `FUN_00496670` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 283B，3 处调用 |
| `0x004966a0` | `FUN_004966a0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 283B，3 处调用 |
| `0x004966d0` | `FUN_004966d0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 283B，3 处调用 |
| `0x00496700` | `FUN_00496700` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 292B，3 处调用 |
| `0x00496730` | `FUN_00496730` | inferred.locality | 地址相邻于 Decrement（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = Decrement @0x00496860 |
| `0x00496760` | `FUN_00496760` | inferred.locality | 地址相邻于 Decrement（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = Decrement @0x00496860 |
| `0x00496790` | `FUN_00496790` | inferred.locality | 地址相邻于 Decrement（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = Decrement @0x00496860 |
| `0x004967c0` | `FUN_004967c0` | inferred.locality | 地址相邻于 Decrement（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = Decrement @0x00496860 |
| `0x004967f0` | `FUN_004967f0` | inferred.locality | 地址相邻于 Decrement（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = Decrement @0x00496860 |
| `0x00496820` | `FUN_00496820` | inferred.locality | 地址相邻于 Decrement（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = Decrement @0x00496860 |
| `0x00496860` | `Decrement` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00496880` | `FUN_00496880` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 80B |
| `0x00496890` | `FUN_00496890` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 112B |
| `0x004968c0` | `FUN_004968c0` | inferred.locality | 地址相邻于 Decrement（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = Decrement @0x00496860 |
| `0x00496950` | `FUN_00496950` | inferred.locality | 地址相邻于 Decrement（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = Decrement @0x00496860 |
| `0x00496980` | `FUN_00496980` | inferred.locality | 地址相邻于 Decrement（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = Decrement @0x00496860 |
| `0x004969b0` | `FUN_004969b0` | inferred.locality | 地址相邻于 FUN_00496a50（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00496a50 @0x00496a50 |
| `0x004969d0` | `FUN_004969d0` | inferred.locality | 地址相邻于 FUN_00496a50（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00496a50 @0x00496a50 |
| `0x004969f0` | `FUN_004969f0` | inferred.locality | 地址相邻于 FUN_00496a50（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00496a50 @0x00496a50 |
| `0x00496a10` | `FUN_00496a10` | inferred.locality | 地址相邻于 FUN_00496a50（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00496a50 @0x00496a50 |
| `0x00496a30` | `FUN_00496a30` | inferred.locality | 地址相邻于 FUN_00496a50（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00496a50 @0x00496a50 |
| `0x00496a50` | `FUN_00496a50` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00496ab0` | `FUN_00496ab0` | inferred.locality | 地址相邻于 FUN_00496a50（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00496a50 @0x00496a50 |
| `0x00496b10` | `FUN_00496b10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 175B |
| `0x00496b40` | `FUN_00496b40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 349B |
| `0x00496b90` | `FUN_00496b90` | inferred.locality | 地址相邻于 FUN_00496bc0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00496bc0 @0x00496bc0 |
| `0x00496bc0` | `FUN_00496bc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00496bf0` | `operator*` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00496c20` | `FUN_00496c20` | inferred.locality | 地址相邻于 operator*（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = operator* @0x00496bf0 |
| `0x00496ca0` | `FUN_00496ca0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00496ce0` | `FUN_00496ce0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00496d20` | `FUN_00496d20` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x00496d60` | `FUN_00496d60` | inferred.locality | 地址相邻于 FUN_00496d20（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00496d20 @0x00496d20 |
| `0x00496d90` | `FUN_00496d90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00496e30` | `FUN_00496e30` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00496ed0` | `FUN_00496ed0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x00496f70` | `FUN_00496f70` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00496ff0` | `FUN_00496ff0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004970b0` | `FUN_004970b0` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00497130` | `FUN_00497130` | inferred.locality | 地址相邻于 FUN_004970b0（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004970b0 @0x004970b0 |
| `0x00497150` | `FUN_00497150` | inferred.locality | 地址相邻于 FUN_004970b0（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004970b0 @0x004970b0 |
| `0x00497170` | `FUN_00497170` | inferred.locality | 地址相邻于 FUN_004970b0（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004970b0 @0x004970b0 |
| `0x00497190` | `FUN_00497190` | inferred.locality | 地址相邻于 FUN_004970b0（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004970b0 @0x004970b0 |
| `0x004971b0` | `FUN_004971b0` | stub.forward | 单跳转发到 FUN_004971b0 | [观察] 唯一调用，1 个实参 |
| `0x004971e0` | `FUN_004971e0` | stub.forward | 单跳转发到 FUN_004971e0 | [观察] 唯一调用，1 个实参 |
| `0x00497200` | `FUN_00497200` | inferred.locality | 地址相邻于 FUN_00497280（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00497280 @0x00497280 |
| `0x00497230` | `FUN_00497230` | stub.forward | 单跳转发到 FUN_00497230 | [观察] 唯一调用，1 个实参 |
| `0x00497260` | `FUN_00497260` | stub.forward | 单跳转发到 FUN_00497260 | [观察] 唯一调用，1 个实参 |
| `0x00497280` | `FUN_00497280` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004972a0` | `FUN_004972a0` | inferred.locality | 地址相邻于 FUN_00497280（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00497280 @0x00497280 |
| `0x004972d0` | `FUN_004972d0` | inferred.locality | 地址相邻于 FUN_00497360（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00497360 @0x00497360 |
| `0x00497360` | `FUN_00497360` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00497380` | `FUN_00497380` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004973d0` | `FUN_004973d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00497400` | `FUN_00497400` | stub.forward | 单跳转发到 FUN_00497400 | [观察] 唯一调用，1 个实参 |
| `0x00497440` | `FUN_00497440` | inferred.locality | 地址相邻于 FUN_004973d0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004973d0 @0x004973d0 |
| `0x00497470` | `FUN_00497470` | inferred.locality | 地址相邻于 FUN_004973d0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004973d0 @0x004973d0 |
| `0x004974a0` | `FUN_004974a0` | inferred.locality | 地址相邻于 FUN_004973d0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004973d0 @0x004973d0 |
| `0x004974d0` | `FUN_004974d0` | inferred.locality | 地址相邻于 FUN_004973d0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004973d0 @0x004973d0 |
| `0x00497500` | `FUN_00497500` | inferred.locality | 地址相邻于 FUN_004973d0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004973d0 @0x004973d0 |
| `0x00497530` | `FUN_00497530` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 313B，2 处调用 |
| `0x00497560` | `FUN_00497560` | inferred.locality | 地址相邻于 FUN_00497730（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00497730 @0x00497730 |
| `0x00497590` | `FUN_00497590` | inferred.locality | 地址相邻于 FUN_00497730（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00497730 @0x00497730 |
| `0x004975c0` | `FUN_004975c0` | inferred.locality | 地址相邻于 FUN_00497730（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00497730 @0x00497730 |
| `0x004975f0` | `FUN_004975f0` | inferred.locality | 地址相邻于 FUN_00497730（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00497730 @0x00497730 |
| `0x00497620` | `FUN_00497620` | inferred.locality | 地址相邻于 FUN_00497730（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00497730 @0x00497730 |
| `0x00497650` | `FUN_00497650` | stub.forward | 单跳转发到 FUN_00497650 | [观察] 唯一调用，1 个实参 |
| `0x00497730` | `FUN_00497730` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00497880` | `FUN_00497880` | inferred.locality | 地址相邻于 FUN_00497730（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00497730 @0x00497730 |
| `0x00497920` | `FUN_00497920` | inferred.locality | 地址相邻于 FUN_00497730（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00497730 @0x00497730 |
| `0x00497950` | `FUN_00497950` | inferred.locality | 地址相邻于 FUN_00497730（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_00497730 @0x00497730 |
| `0x00497980` | `FUN_00497980` | stub.forward | 单跳转发到 FUN_00497980 | [观察] 唯一调用，1 个实参 |
| `0x004979a0` | `FUN_004979a0` | inferred.locality | 地址相邻于 FUN_004979d0（类别 boost.beast.zlib），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004979d0 @0x004979d0 |
| `0x004979c0` | `FUN_004979c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 193B |
| `0x004979d0` | `FUN_004979d0` | boost.beast.zlib | boost.beast.zlib 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x00497b80` | `FUN_00497b80` | stub.forward | 单跳转发到 FUN_00497b80 | [观察] 唯一调用，1 个实参 |
| `0x00497ba0` | `FUN_00497ba0` | boost.beast.zlib | boost.beast.zlib 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x00497cb0` | `FUN_00497cb0` | boost.beast.zlib | boost.beast.zlib 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004980d0` | `FUN_004980d0` | boost.beast.zlib | boost.beast.zlib 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004991c0` | `FUN_004991c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x00499330` | `FUN_00499330` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004993e0` | `FUN_004993e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00499490` | `FUN_00499490` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00499570` | `FUN_00499570` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00499620` | `FUN_00499620` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004996d0` | `FUN_004996d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00499780` | `FUN_00499780` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00499830` | `FUN_00499830` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004998e0` | `FUN_004998e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00499990` | `FUN_00499990` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00499a70` | `FUN_00499a70` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00499b50` | `FUN_00499b50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00499c00` | `FUN_00499c00` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00499ce0` | `FUN_00499ce0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00499dc0` | `FUN_00499dc0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00499ea0` | `FUN_00499ea0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x00499f50` | `FUN_00499f50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049a000` | `FUN_0049a000` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049a0b0` | `FUN_0049a0b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049a190` | `FUN_0049a190` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049a270` | `FUN_0049a270` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049a330` | `FUN_0049a330` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049a3e0` | `FUN_0049a3e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049a490` | `FUN_0049a490` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049a540` | `FUN_0049a540` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049a5f0` | `FUN_0049a5f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049a6b0` | `FUN_0049a6b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049a770` | `FUN_0049a770` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x0049a850` | `FUN_0049a850` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049a900` | `FUN_0049a900` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x0049a9e0` | `FUN_0049a9e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049aad0` | `FUN_0049aad0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049abc0` | `FUN_0049abc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049ac90` | `FUN_0049ac90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049ad60` | `FUN_0049ad60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049ae30` | `FUN_0049ae30` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049af00` | `FUN_0049af00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049afd0` | `FUN_0049afd0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049b0a0` | `FUN_0049b0a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049b170` | `FUN_0049b170` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049b240` | `FUN_0049b240` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049b310` | `FUN_0049b310` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×13 |
| `0x0049b640` | `FUN_0049b640` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049b750` | `FUN_0049b750` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049b860` | `FUN_0049b860` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049b9b0` | `FUN_0049b9b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049bb70` | `FUN_0049bb70` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049bcd0` | `FUN_0049bcd0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049be30` | `FUN_0049be30` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049bff0` | `FUN_0049bff0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049c190` | `FUN_0049c190` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049c330` | `FUN_0049c330` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049c4d0` | `FUN_0049c4d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049c670` | `FUN_0049c670` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049c7b0` | `FUN_0049c7b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049c8e0` | `FUN_0049c8e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049ca20` | `FUN_0049ca20` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049cbc0` | `FUN_0049cbc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049cd70` | `FUN_0049cd70` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049cf20` | `FUN_0049cf20` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049cf70` | `FUN_0049cf70` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0049cfc0` | `FUN_0049cfc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049d5a0` | `FUN_0049d5a0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049d770` | `FUN_0049d770` | inferred.locality | 地址相邻于 FUN_0049d5a0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0049d5a0 @0x0049d5a0 |
| `0x0049d7e0` | `FUN_0049d7e0` | inferred.locality | 地址相邻于 FUN_0049d950（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0049d950 @0x0049d950 |
| `0x0049d950` | `FUN_0049d950` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049da40` | `FUN_0049da40` | stub.forward | 单跳转发到 FUN_0049da40 | [观察] 唯一调用，1 个实参 |
| `0x0049da70` | `FUN_0049da70` | stub.forward | 单跳转发到 FUN_0049da70 | [观察] 唯一调用，1 个实参 |
| `0x0049dab0` | `FUN_0049dab0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 120B |
| `0x0049dae0` | `FUN_0049dae0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 152B |
| `0x0049db10` | `FUN_0049db10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 138B |
| `0x0049db40` | `FUN_0049db40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 138B |
| `0x0049db70` | `FUN_0049db70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 138B |
| `0x0049dba0` | `FUN_0049dba0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 229B |
| `0x0049dbd0` | `FUN_0049dbd0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049dbf0` | `FUN_0049dbf0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049dc20` | `FUN_0049dc20` | inferred.locality | 地址相邻于 FUN_0049dbf0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0049dbf0 @0x0049dbf0 |
| `0x0049dc40` | `FUN_0049dc40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049dc80` | `FUN_0049dc80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 121B |
| `0x0049dcb0` | `FUN_0049dcb0` | inferred.locality | 地址相邻于 FUN_0049df20（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0049df20 @0x0049df20 |
| `0x0049df20` | `FUN_0049df20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0049e080` | `FUN_0049e080` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049e0f0` | `FUN_0049e0f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 373B |
| `0x0049e140` | `FUN_0049e140` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 208B |
| `0x0049e160` | `FUN_0049e160` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 179B |
| `0x0049e180` | `GetPrompt` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049e1b0` | `FUN_0049e1b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 83B |
| `0x0049e1d0` | `FUN_0049e1d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0049e1f0` | `FUN_0049e1f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0049e230` | `FUN_0049e230` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0049e270` | `FUN_0049e270` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0049e2b0` | `FUN_0049e2b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0049e2f0` | `FUN_0049e2f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0049e330` | `FUN_0049e330` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0049e370` | `FUN_0049e370` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0049e3b0` | `FUN_0049e3b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0049e3f0` | `FUN_0049e3f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0049e430` | `FUN_0049e430` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 267B |
| `0x0049e470` | `FUN_0049e470` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0049e4b0` | `FUN_0049e4b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0049e4f0` | `FUN_0049e4f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0049e530` | `FUN_0049e530` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0049e570` | `FUN_0049e570` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0049e5b0` | `FUN_0049e5b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0049e5f0` | `FUN_0049e5f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0049e630` | `FUN_0049e630` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0049e660` | `FUN_0049e660` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0049e690` | `FUN_0049e690` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x0049e6c0` | `FUN_0049e6c0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 519B，3 处调用 |
| `0x0049e720` | `FUN_0049e720` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 535B，3 处调用 |
| `0x0049e780` | `FUN_0049e780` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 514B，3 处调用 |
| `0x0049e7e0` | `FUN_0049e7e0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 518B，3 处调用 |
| `0x0049e840` | `FUN_0049e840` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0049e880` | `FUN_0049e880` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0049e8c0` | `FUN_0049e8c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0049e900` | `FUN_0049e900` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0049e940` | `FUN_0049e940` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0049e980` | `FUN_0049e980` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0049e9c0` | `FUN_0049e9c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0049ea00` | `FUN_0049ea00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0049ea40` | `FUN_0049ea40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x0049ea70` | `FUN_0049ea70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 376B |
| `0x0049eac0` | `FUN_0049eac0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 376B |
| `0x0049eb10` | `FUN_0049eb10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 376B |
| `0x0049eb60` | `FUN_0049eb60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 376B |
| `0x0049ebb0` | `FUN_0049ebb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 376B |
| `0x0049ec00` | `FUN_0049ec00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 376B |
| `0x0049ec50` | `FUN_0049ec50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 236B |
| `0x0049ec80` | `FUN_0049ec80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 376B |
| `0x0049ecd0` | `FUN_0049ecd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 252B |
| `0x0049ed00` | `FUN_0049ed00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 219B |
| `0x0049ed20` | `FUN_0049ed20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 356B |
| `0x0049ed60` | `FUN_0049ed60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 172B |
| `0x0049ed80` | `FUN_0049ed80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 121B |
| `0x0049eda0` | `FUN_0049eda0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 158B |
| `0x0049edc0` | `FUN_0049edc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 156B |
| `0x0049ede0` | `FUN_0049ede0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 171B |
| `0x0049ee00` | `FUN_0049ee00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 268B |
| `0x0049ee40` | `FUN_0049ee40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 183B |
| `0x0049ee60` | `FUN_0049ee60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 268B |
| `0x0049eeb0` | `FUN_0049eeb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 296B |
| `0x0049eef0` | `FUN_0049eef0` | inferred.locality | 地址相邻于 FUN_0049eff0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0049eff0 @0x0049eff0 |
| `0x0049ef10` | `FUN_0049ef10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 146B |
| `0x0049ef20` | `FUN_0049ef20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 341B |
| `0x0049ef40` | `FUN_0049ef40` | inferred.locality | 地址相邻于 FUN_0049eff0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0049eff0 @0x0049eff0 |
| `0x0049eff0` | `FUN_0049eff0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0049f0b0` | `FUN_0049f0b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049f1b0` | `FUN_0049f1b0` | inferred.locality | 地址相邻于 FUN_0049f0b0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0049f0b0 @0x0049f0b0 |
| `0x0049f220` | `FUN_0049f220` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x0049f240` | `FUN_0049f240` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x0049f2c0` | `FUN_0049f2c0` | inferred.locality | 地址相邻于 FUN_0049f240（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0049f240 @0x0049f240 |
| `0x0049f330` | `FUN_0049f330` | inferred.locality | 地址相邻于 FUN_0049f240（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0049f240 @0x0049f240 |
| `0x0049f3a0` | `FUN_0049f3a0` | inferred.locality | 地址相邻于 FUN_0049f240（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0049f240 @0x0049f240 |
| `0x0049f490` | `FUN_0049f490` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 294B |
| `0x0049f4d0` | `FUN_0049f4d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 294B |
| `0x0049f510` | `FUN_0049f510` | inferred.locality | 地址相邻于 FUN_0049f740（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0049f740 @0x0049f740 |
| `0x0049f740` | `FUN_0049f740` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x0049f7c0` | `FUN_0049f7c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049f8c0` | `FUN_0049f8c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 220B |
| `0x0049f8f0` | `FUN_0049f8f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 279B |
| `0x0049f930` | `FUN_0049f930` | stub.forward | 单跳转发到 FUN_0049f930 | [观察] 唯一调用，1 个实参 |
| `0x0049f9b0` | `FUN_0049f9b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 149B |
| `0x0049f9d0` | `FUN_0049f9d0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x0049fa70` | `FUN_0049fa70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 178B |
| `0x0049faa0` | `FUN_0049faa0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 229B |
| `0x0049fad0` | `FUN_0049fad0` | inferred.locality | 地址相邻于 FUN_0049f9d0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0049f9d0 @0x0049f9d0 |
| `0x0049fb20` | `FUN_0049fb20` | inferred.locality | 地址相邻于 FUN_0049f9d0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0049f9d0 @0x0049f9d0 |
| `0x0049fb60` | `FUN_0049fb60` | inferred.locality | 地址相邻于 FUN_0049f9d0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0049f9d0 @0x0049f9d0 |
| `0x0049fbb0` | `FUN_0049fbb0` | inferred.locality | 地址相邻于 FUN_0049f9d0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_0049f9d0 @0x0049f9d0 |
| `0x0049fc00` | `FUN_0049fc00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 320B |
| `0x0049fc30` | `FUN_0049fc30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 206B |
| `0x0049fc50` | `FUN_0049fc50` | inferred.locality | 地址相邻于 FUN_004a08a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a08a0 @0x004a08a0 |
| `0x0049fee0` | `FUN_0049fee0` | inferred.locality | 地址相邻于 FUN_004a08a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a08a0 @0x004a08a0 |
| `0x0049fff0` | `FUN_0049fff0` | inferred.locality | 地址相邻于 FUN_004a08a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a08a0 @0x004a08a0 |

#### 段 `0x004a0000`–`0x004affff` — 479 个函数

| 地址 | 名称 | 类别 | 职责 | 证据 |
|---|---|---|---|---|
| `0x004a02e0` | `FUN_004a02e0` | inferred.locality | 地址相邻于 FUN_004a08a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a08a0 @0x004a08a0 |
| `0x004a0650` | `FUN_004a0650` | inferred.locality | 地址相邻于 FUN_004a08a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a08a0 @0x004a08a0 |
| `0x004a07d0` | `FUN_004a07d0` | inferred.locality | 地址相邻于 FUN_004a08a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a08a0 @0x004a08a0 |
| `0x004a08a0` | `FUN_004a08a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×12 |
| `0x004a09a0` | `FUN_004a09a0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a0d40` | `FUN_004a0d40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a0de0` | `FUN_004a0de0` | inferred.locality | 地址相邻于 FUN_004a0d40（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a0d40 @0x004a0d40 |
| `0x004a0e60` | `FUN_004a0e60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 263B |
| `0x004a0ea0` | `FUN_004a0ea0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a0f80` | `FUN_004a0f80` | inferred.locality | 地址相邻于 FUN_004a0ea0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a0ea0 @0x004a0ea0 |
| `0x004a1050` | `FUN_004a1050` | stub.forward | 单跳转发到 FUN_004a1050 | [观察] 唯一调用，2 个实参 |
| `0x004a1110` | `FUN_004a1110` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a1150` | `FUN_004a1150` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a1330` | `FUN_004a1330` | inferred.locality | 地址相邻于 FUN_004a1150（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a1150 @0x004a1150 |
| `0x004a1360` | `FUN_004a1360` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 192B |
| `0x004a1390` | `FUN_004a1390` | inferred.locality | 地址相邻于 FUN_004a1150（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a1150 @0x004a1150 |
| `0x004a1530` | `FUN_004a1530` | inferred.locality | 地址相邻于 FUN_004a1150（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a1150 @0x004a1150 |
| `0x004a1590` | `FUN_004a1590` | stub.forward | 单跳转发到 FUN_004a1590 | [观察] 唯一调用，1 个实参 |
| `0x004a15b0` | `FUN_004a15b0` | inferred.locality | 地址相邻于 FUN_004a1650（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a1650 @0x004a1650 |
| `0x004a1620` | `FUN_004a1620` | inferred.locality | 地址相邻于 FUN_004a1650（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a1650 @0x004a1650 |
| `0x004a1650` | `FUN_004a1650` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a1710` | `FUN_004a1710` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 120B |
| `0x004a1740` | `FUN_004a1740` | stub.forward | 单跳转发到 FUN_004a1740 | [观察] 唯一调用，1 个实参 |
| `0x004a1750` | `FUN_004a1750` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 106B |
| `0x004a1770` | `front` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004a17e0` | `FUN_004a17e0` | inferred.locality | 地址相邻于 front（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = front @0x004a1770 |
| `0x004a1800` | `FUN_004a1800` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a1820` | `FUN_004a1820` | inferred.locality | 地址相邻于 FUN_004a1800（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a1800 @0x004a1800 |
| `0x004a1870` | `FUN_004a1870` | inferred.locality | 地址相邻于 FUN_004a1ba0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a1ba0 @0x004a1ba0 |
| `0x004a1ba0` | `FUN_004a1ba0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a1c70` | `FUN_004a1c70` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a1dd0` | `FUN_004a1dd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 247B |
| `0x004a1df0` | `FUN_004a1df0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 219B |
| `0x004a1e10` | `FUN_004a1e10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 172B |
| `0x004a1e30` | `FUN_004a1e30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 172B |
| `0x004a1e50` | `FUN_004a1e50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x004a1e70` | `FUN_004a1e70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 218B |
| `0x004a1ea0` | `FUN_004a1ea0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 256B |
| `0x004a1ed0` | `FUN_004a1ed0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 256B |
| `0x004a1f00` | `FUN_004a1f00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 256B |
| `0x004a1f30` | `FUN_004a1f30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 256B |
| `0x004a1f60` | `FUN_004a1f60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 241B |
| `0x004a1f90` | `FUN_004a1f90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x004a1fb0` | `FUN_004a1fb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 242B |
| `0x004a1fd0` | `FUN_004a1fd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 200B |
| `0x004a1ff0` | `FUN_004a1ff0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x004a2010` | `FUN_004a2010` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 187B |
| `0x004a2040` | `FUN_004a2040` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 187B |
| `0x004a2070` | `FUN_004a2070` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 187B |
| `0x004a20a0` | `FUN_004a20a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 187B |
| `0x004a20d0` | `FUN_004a20d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 205B |
| `0x004a2100` | `FUN_004a2100` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 187B |
| `0x004a2130` | `FUN_004a2130` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 187B |
| `0x004a2160` | `FUN_004a2160` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x004a2180` | `FUN_004a2180` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 186B |
| `0x004a21a0` | `FUN_004a21a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 136B |
| `0x004a21b0` | `FUN_004a21b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x004a21d0` | `FUN_004a21d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x004a21f0` | `FUN_004a21f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x004a2210` | `FUN_004a2210` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x004a2230` | `FUN_004a2230` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x004a2250` | `FUN_004a2250` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x004a2270` | `FUN_004a2270` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x004a2290` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004a22b0` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004a22d0` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004a22f0` | `FUN_004a22f0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a2310` | `FUN_004a2310` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x004a2330` | `FUN_004a2330` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 175B |
| `0x004a2350` | `FUN_004a2350` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x004a2370` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004a2390` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004a23b0` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004a23d0` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004a23f0` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004a2410` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004a2430` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004a2450` | `FUN_004a2450` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a2470` | `FUN_004a2470` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a2490` | `FUN_004a2490` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a24b0` | `FUN_004a24b0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a24d0` | `FUN_004a24d0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a24f0` | `FUN_004a24f0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a2510` | `FUN_004a2510` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a2530` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004a2550` | `_Unchecked_idl0<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004a2570` | `FUN_004a2570` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a2590` | `FUN_004a2590` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a25b0` | `FUN_004a25b0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a25d0` | `FUN_004a25d0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a25f0` | `FUN_004a25f0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a2610` | `FUN_004a2610` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a2630` | `FUN_004a2630` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a2650` | `FUN_004a2650` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a2670` | `FUN_004a2670` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a2690` | `FUN_004a2690` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a26b0` | `FUN_004a26b0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a26d0` | `FUN_004a26d0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a26f0` | `FUN_004a26f0` | inferred.locality | 地址相邻于 FUN_004a26d0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a26d0 @0x004a26d0 |
| `0x004a2710` | `FUN_004a2710` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a27b0` | `FUN_004a27b0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a2850` | `make_move_iterator<>` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×19 |
| `0x004a2870` | `FUN_004a2870` | inferred.locality | 地址相邻于 make_move_iterator&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = make_move_iterator&lt;&gt; @0x004a2850 |
| `0x004a2890` | `FUN_004a2890` | inferred.locality | 地址相邻于 make_move_iterator&lt;&gt;（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = make_move_iterator&lt;&gt; @0x004a2850 |
| `0x004a28b0` | `FUN_004a28b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 97B |
| `0x004a28d0` | `FUN_004a28d0` | std.container.proxy | std.container.proxy 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004a2960` | `FUN_004a2960` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 235B |
| `0x004a2990` | `FUN_004a2990` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 386B |
| `0x004a29e0` | `FUN_004a29e0` | inferred.locality | 地址相邻于 FUN_004a2a50（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a2a50 @0x004a2a50 |
| `0x004a2a50` | `FUN_004a2a50` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a2ab0` | `FUN_004a2ab0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a2ae0` | `FUN_004a2ae0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a2b10` | `FUN_004a2b10` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a2b40` | `FUN_004a2b40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a2b70` | `FUN_004a2b70` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a2ba0` | `FUN_004a2ba0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a2bd0` | `FUN_004a2bd0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a2c00` | `FUN_004a2c00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 134B |
| `0x004a2c20` | `FUN_004a2c20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 117B |
| `0x004a2c70` | `FUN_004a2c70` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a2d70` | `FUN_004a2d70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 147B |
| `0x004a2d80` | `FUN_004a2d80` | inferred.locality | 地址相邻于 FUN_004a2c70（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a2c70 @0x004a2c70 |
| `0x004a2f00` | `FUN_004a2f00` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 102B |
| `0x004a2f10` | `_Get_deleter` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a2f50` | `FUN_004a2f50` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a2f90` | `FUN_004a2f90` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a2fd0` | `FUN_004a2fd0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a3010` | `FUN_004a3010` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a3050` | `FUN_004a3050` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a3090` | `FUN_004a3090` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a30e0` | `FUN_004a30e0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a3120` | `FUN_004a3120` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a3170` | `FUN_004a3170` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 136B |
| `0x004a3190` | `FUN_004a3190` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 211B |
| `0x004a31b0` | `FUN_004a31b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 246B |
| `0x004a31d0` | `FUN_004a31d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 136B |
| `0x004a31f0` | `FUN_004a31f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a3220` | `FUN_004a3220` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a3250` | `FUN_004a3250` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a3280` | `unique_ptr<std::_Facet_base,std::defau` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a32d0` | `FUN_004a32d0` | inferred.locality | 地址相邻于 unique_ptr<std::_Facet_base,std::default_delete<std::_Face | [推断] 最近已分类邻居 = unique_ptr<std::_Facet_base,std::default_delete<std::_Facet_b |
| `0x004a3360` | `FUN_004a3360` | inferred.locality | 地址相邻于 FUN_004a33f0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a33f0 @0x004a33f0 |
| `0x004a33f0` | `FUN_004a33f0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a3460` | `FUN_004a3460` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 111B |
| `0x004a3480` | `FUN_004a3480` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 75B |
| `0x004a34a0` | `FUN_004a34a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 95B |
| `0x004a34b0` | `Get` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a34d0` | `Get` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a34f0` | `FUN_004a34f0` | boost.beast.websocket | boost.beast.websocket 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a3540` | `FUN_004a3540` | inferred.locality | 地址相邻于 FUN_004a34f0（类别 boost.beast.websocket），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a34f0 @0x004a34f0 |
| `0x004a35d0` | `FUN_004a35d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 256B |
| `0x004a3600` | `FUN_004a3600` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 96B |
| `0x004a3610` | `FUN_004a3610` | inferred.locality | 地址相邻于 FUN_004a3680（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a3680 @0x004a3680 |
| `0x004a3630` | `FUN_004a3630` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 328B |
| `0x004a3680` | `FUN_004a3680` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a3710` | `FUN_004a3710` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 95B |
| `0x004a3720` | `FUN_004a3720` | inferred.locality | 地址相邻于 FUN_004a3680（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a3680 @0x004a3680 |
| `0x004a3740` | `FUN_004a3740` | inferred.locality | 地址相邻于 FUN_004a3680（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a3680 @0x004a3680 |
| `0x004a37b0` | `FUN_004a37b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 236B |
| `0x004a37f0` | `FUN_004a37f0` | inferred.locality | 地址相邻于 FUN_004a3680（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a3680 @0x004a3680 |
| `0x004a3810` | `FUN_004a3810` | inferred.locality | 地址相邻于 MessagedYield（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = MessagedYield @0x004a3ae0 |
| `0x004a38c0` | `FUN_004a38c0` | inferred.locality | 地址相邻于 MessagedYield（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = MessagedYield @0x004a3ae0 |
| `0x004a3940` | `FUN_004a3940` | inferred.locality | 地址相邻于 MessagedYield（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = MessagedYield @0x004a3ae0 |
| `0x004a3aa0` | `FUN_004a3aa0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 179B |
| `0x004a3ae0` | `MessagedYield` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a3b10` | `FUN_004a3b10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 197B |
| `0x004a3b40` | `FUN_004a3b40` | inferred.locality | 地址相邻于 MessagedYield（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = MessagedYield @0x004a3ae0 |
| `0x004a3b80` | `FUN_004a3b80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 339B |
| `0x004a3be0` | `FUN_004a3be0` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a3c00` | `FUN_004a3c00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a3c40` | `FUN_004a3c40` | inferred.locality | 地址相邻于 FUN_004a3c00（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a3c00 @0x004a3c00 |
| `0x004a3c50` | `FUN_004a3c50` | inferred.locality | 地址相邻于 FUN_004a3d40（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a3d40 @0x004a3d40 |
| `0x004a3d40` | `FUN_004a3d40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a3d90` | `FUN_004a3d90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a3db0` | `Increment` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a3dd0` | `FUN_004a3dd0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004a3e20` | `FUN_004a3e20` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a4010` | `FUN_004a4010` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a4100` | `FUN_004a4100` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a4260` | `FUN_004a4260` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a45b0` | `FUN_004a45b0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a45e0` | `FUN_004a45e0` | inferred.locality | 地址相邻于 FUN_004a45b0（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a45b0 @0x004a45b0 |
| `0x004a49f0` | `FUN_004a49f0` | boost.beast.zlib | boost.beast.zlib 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a5060` | `FUN_004a5060` | inferred.locality | 地址相邻于 FUN_004a49f0（类别 boost.beast.zlib），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a49f0 @0x004a49f0 |
| `0x004a5090` | `FUN_004a5090` | inferred.locality | 地址相邻于 FUN_004a50c0（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a50c0 @0x004a50c0 |
| `0x004a50c0` | `FUN_004a50c0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×24 |
| `0x004a52d0` | `FUN_004a52d0` | stub.forward | 单跳转发到 FUN_004a52d0 | [观察] 唯一调用，1 个实参 |
| `0x004a5350` | `FUN_004a5350` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a53f0` | `FUN_004a53f0` | stub.forward | 单跳转发到 FUN_004a53f0 | [观察] 唯一调用，1 个实参 |
| `0x004a54d0` | `FUN_004a54d0` | stub.forward | 单跳转发到 FUN_004a54d0 | [观察] 唯一调用，3 个实参 |
| `0x004a54f0` | `FUN_004a54f0` | inferred.locality | 地址相邻于 FUN_004a5350（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a5350 @0x004a5350 |
| `0x004a5530` | `FUN_004a5530` | inferred.locality | 地址相邻于 FUN_004a5350（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a5350 @0x004a5350 |
| `0x004a5560` | `FUN_004a5560` | inferred.locality | 地址相邻于 __Current_set（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = __Current_set @0x004a55d0 |
| `0x004a5590` | `FUN_004a5590` | stub.forward | 单跳转发到 FUN_004a5590 | [观察] 唯一调用，2 个实参 |
| `0x004a55b0` | `FUN_004a55b0` | inferred.locality | 地址相邻于 __Current_set（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = __Current_set @0x004a55d0 |
| `0x004a55d0` | `__Current_set` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __Current_set |
| `0x004a5600` | `Reinitialize` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x004a5620` | `FUN_004a5620` | inferred.locality | 地址相邻于 Reinitialize（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = Reinitialize @0x004a5600 |
| `0x004a57a0` | `FUN_004a57a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a57e0` | `FUN_004a57e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a5900` | `FUN_004a5900` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a5ab0` | `FUN_004a5ab0` | inferred.locality | 地址相邻于 FUN_004a5900（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a5900 @0x004a5900 |
| `0x004a5b00` | `FUN_004a5b00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a5b70` | `FUN_004a5b70` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a5ba0` | `FUN_004a5ba0` | boost.beast.core | boost.beast.core 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004a5d00` | `FUN_004a5d00` | stub.forward | 单跳转发到 FUN_004a5d00 | [观察] 唯一调用，1 个实参 |
| `0x004a5d20` | `FUN_004a5d20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 342B |
| `0x004a5d70` | `FUN_004a5d70` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004a5df0` | `FUN_004a5df0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 257B |
| `0x004a5e20` | `FUN_004a5e20` | inferred.locality | 地址相邻于 FUN_004a5d70（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a5d70 @0x004a5d70 |
| `0x004a5ef0` | `FUN_004a5ef0` | inferred.locality | 地址相邻于 FUN_004a5d70（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a5d70 @0x004a5d70 |
| `0x004a5fe0` | `FUN_004a5fe0` | inferred.locality | 地址相邻于 FUN_004a5d70（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a5d70 @0x004a5d70 |
| `0x004a6070` | `FUN_004a6070` | stub.forward | 单跳转发到 FUN_004a6070 | [观察] 唯一调用，1 个实参 |
| `0x004a6260` | `FUN_004a6260` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 263B |
| `0x004a6280` | `FUN_004a6280` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 198B |
| `0x004a62a0` | `FUN_004a62a0` | inferred.locality | 地址相邻于 FUN_004a62f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a62f0 @0x004a62f0 |
| `0x004a62f0` | `FUN_004a62f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004a63a0` | `FUN_004a63a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004a6450` | `FUN_004a6450` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004a6510` | `FUN_004a6510` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004a65f0` | `FUN_004a65f0` | inferred.locality | 地址相邻于 FUN_004a6510（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a6510 @0x004a6510 |
| `0x004a6690` | `FUN_004a6690` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 117B |
| `0x004a66c0` | `FUN_004a66c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 121B |
| `0x004a66f0` | `FUN_004a66f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 194B |
| `0x004a6720` | `FUN_004a6720` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 156B |
| `0x004a6750` | `FUN_004a6750` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 129B |
| `0x004a6780` | `FUN_004a6780` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 640B，7 处调用 |
| `0x004a6800` | `FUN_004a6800` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 236B，3 处调用 |
| `0x004a6830` | `FUN_004a6830` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 173B |
| `0x004a6870` | `FUN_004a6870` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 172B |
| `0x004a68a0` | `FUN_004a68a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 168B |
| `0x004a68d0` | `FUN_004a68d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 112B |
| `0x004a68e0` | `FUN_004a68e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 112B |
| `0x004a68f0` | `FUN_004a68f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 253B |
| `0x004a6930` | `FUN_004a6930` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 201B |
| `0x004a6970` | `FUN_004a6970` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 117B |
| `0x004a69a0` | `FUN_004a69a0` | inferred.locality | 地址相邻于 FUN_004a6aa0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a6aa0 @0x004a6aa0 |
| `0x004a69e0` | `FUN_004a69e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 182B |
| `0x004a69f0` | `FUN_004a69f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 114B |
| `0x004a6a20` | `FUN_004a6a20` | inferred.locality | 地址相邻于 FUN_004a6aa0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a6aa0 @0x004a6aa0 |
| `0x004a6aa0` | `FUN_004a6aa0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a6af0` | `FUN_004a6af0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a6b60` | `FUN_004a6b60` | inferred.locality | 地址相邻于 FUN_004a6af0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a6af0 @0x004a6af0 |
| `0x004a6b80` | `FUN_004a6b80` | inferred.locality | 地址相邻于 FUN_004a6af0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a6af0 @0x004a6af0 |
| `0x004a6be0` | `FUN_004a6be0` | inferred.locality | 地址相邻于 FUN_004a6d50（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a6d50 @0x004a6d50 |
| `0x004a6c50` | `FUN_004a6c50` | inferred.locality | 地址相邻于 FUN_004a6d50（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a6d50 @0x004a6d50 |
| `0x004a6d50` | `FUN_004a6d50` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a6d70` | `FUN_004a6d70` | inferred.locality | 地址相邻于 FUN_004a6d50（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a6d50 @0x004a6d50 |
| `0x004a6da0` | `FUN_004a6da0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a6e80` | `FUN_004a6e80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 256B |
| `0x004a6eb0` | `FUN_004a6eb0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x004a6f20` | `lock` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004a6f50` | `FUN_004a6f50` | inferred.locality | 地址相邻于 lock（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = lock @0x004a6f20 |
| `0x004a6fd0` | `FUN_004a6fd0` | inferred.locality | 地址相邻于 FUN_004a72e0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a72e0 @0x004a72e0 |
| `0x004a72e0` | `FUN_004a72e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a7320` | `FUN_004a7320` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a7360` | `FUN_004a7360` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 148B |
| `0x004a7370` | `FUN_004a7370` | inferred.locality | 地址相邻于 FUN_004a7320（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a7320 @0x004a7320 |
| `0x004a73e0` | `FUN_004a73e0` | inferred.locality | 地址相邻于 FUN_004a7320（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a7320 @0x004a7320 |
| `0x004a7460` | `FUN_004a7460` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 232B |
| `0x004a7480` | `FUN_004a7480` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 246B |
| `0x004a74a0` | `FUN_004a74a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 246B |
| `0x004a74c0` | `FUN_004a74c0` | inferred.locality | 地址相邻于 FUN_004a7740（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a7740 @0x004a7740 |
| `0x004a7540` | `FUN_004a7540` | inferred.locality | 地址相邻于 FUN_004a7740（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a7740 @0x004a7740 |
| `0x004a75c0` | `FUN_004a75c0` | inferred.locality | 地址相邻于 FUN_004a7740（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a7740 @0x004a7740 |
| `0x004a7640` | `FUN_004a7640` | inferred.locality | 地址相邻于 FUN_004a7740（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a7740 @0x004a7740 |
| `0x004a76c0` | `FUN_004a76c0` | inferred.locality | 地址相邻于 FUN_004a7740（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a7740 @0x004a7740 |
| `0x004a7740` | `FUN_004a7740` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a77a0` | `FUN_004a77a0` | inferred.locality | 地址相邻于 FUN_004a7740（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a7740 @0x004a7740 |
| `0x004a78c0` | `FUN_004a78c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 224B |
| `0x004a78e0` | `FUN_004a78e0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a79b0` | `FUN_004a79b0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a7a50` | `FUN_004a7a50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 217B |
| `0x004a7a70` | `FUN_004a7a70` | inferred.locality | 地址相邻于 FUN_004a79b0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a79b0 @0x004a79b0 |
| `0x004a7b00` | `FUN_004a7b00` | inferred.locality | 地址相邻于 FUN_004a79b0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a79b0 @0x004a79b0 |
| `0x004a7be0` | `FUN_004a7be0` | inferred.locality | 地址相邻于 FUN_004a79b0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a79b0 @0x004a79b0 |
| `0x004a7c30` | `FUN_004a7c30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 118B |
| `0x004a7c40` | `FUN_004a7c40` | inferred.locality | 地址相邻于 FUN_004a79b0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a79b0 @0x004a79b0 |
| `0x004a7c90` | `FUN_004a7c90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 172B |
| `0x004a7cb0` | `FUN_004a7cb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 81B |
| `0x004a7cc0` | `FUN_004a7cc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 81B |
| `0x004a7cd0` | `FUN_004a7cd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 81B |
| `0x004a7ce0` | `FUN_004a7ce0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 81B |
| `0x004a7cf0` | `FUN_004a7cf0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a7d10` | `FUN_004a7d10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 163B |
| `0x004a7d30` | `FUN_004a7d30` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a7d50` | `FUN_004a7d50` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a7d70` | `FUN_004a7d70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 90B |
| `0x004a7d80` | `FUN_004a7d80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 90B |
| `0x004a7d90` | `FUN_004a7d90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 91B |
| `0x004a7da0` | `FUN_004a7da0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 76B |
| `0x004a7db0` | `FUN_004a7db0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 76B |
| `0x004a7dc0` | `FUN_004a7dc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 75B |
| `0x004a7dd0` | `FUN_004a7dd0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a7e10` | `FUN_004a7e10` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a7e50` | `FUN_004a7e50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 267B |
| `0x004a7e90` | `FUN_004a7e90` | inferred.locality | 地址相邻于 FUN_004a7e10（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a7e10 @0x004a7e10 |
| `0x004a7eb0` | `FUN_004a7eb0` | inferred.locality | 地址相邻于 FUN_004a7e10（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a7e10 @0x004a7e10 |
| `0x004a7f00` | `FUN_004a7f00` | inferred.locality | 地址相邻于 FUN_004a7e10（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a7e10 @0x004a7e10 |
| `0x004a7fb0` | `FUN_004a7fb0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 150B |
| `0x004a7ff0` | `FUN_004a7ff0` | inferred.locality | 地址相邻于 FUN_004a8ac0（类别 boost.beast.http），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a8ac0 @0x004a8ac0 |
| `0x004a8430` | `FUN_004a8430` | inferred.locality | 地址相邻于 FUN_004a8ac0（类别 boost.beast.http），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a8ac0 @0x004a8ac0 |
| `0x004a8680` | `FUN_004a8680` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 135B |
| `0x004a86c0` | `FUN_004a86c0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 264B |
| `0x004a8720` | `FUN_004a8720` | inferred.locality | 地址相邻于 FUN_004a8ac0（类别 boost.beast.http），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a8ac0 @0x004a8ac0 |
| `0x004a8ac0` | `FUN_004a8ac0` | boost.beast.http | boost.beast.http 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004a8b70` | `FUN_004a8b70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 121B |
| `0x004a8b90` | `FUN_004a8b90` | inferred.locality | 地址相邻于 FUN_004a8ac0（类别 boost.beast.http），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a8ac0 @0x004a8ac0 |
| `0x004a8be0` | `FUN_004a8be0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 148B |
| `0x004a8bf0` | `FUN_004a8bf0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 90B |
| `0x004a8c00` | `FUN_004a8c00` | inferred.locality | 地址相邻于 FUN_004a8c90（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a8c90 @0x004a8c90 |
| `0x004a8c50` | `FUN_004a8c50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 267B |
| `0x004a8c90` | `FUN_004a8c90` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a8d30` | `FUN_004a8d30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 59B |
| `0x004a8d40` | `FUN_004a8d40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 69B |
| `0x004a8d50` | `FUN_004a8d50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 64B |
| `0x004a8d60` | `FUN_004a8d60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 58B |
| `0x004a8d70` | `FUN_004a8d70` | stub.forward | 单跳转发到 FUN_004a8d70 | [观察] 唯一调用，1 个实参 |
| `0x004a8d90` | `FUN_004a8d90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 286B |
| `0x004a8dd0` | `FUN_004a8dd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 141B |
| `0x004a8e10` | `FUN_004a8e10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 181B |
| `0x004a8e30` | `FUN_004a8e30` | boost.beast.http | boost.beast.http 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004a8fe0` | `FUN_004a8fe0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a9070` | `FUN_004a9070` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a9100` | `FUN_004a9100` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a9190` | `FUN_004a9190` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a9220` | `FUN_004a9220` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a92b0` | `FUN_004a92b0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a9340` | `FUN_004a9340` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a93d0` | `FUN_004a93d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a9460` | `FUN_004a9460` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a94f0` | `FUN_004a94f0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a9580` | `FUN_004a9580` | inferred.locality | 地址相邻于 FUN_004a94f0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a94f0 @0x004a94f0 |
| `0x004a9610` | `FUN_004a9610` | inferred.locality | 地址相邻于 FUN_004a94f0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a94f0 @0x004a94f0 |
| `0x004a9660` | `FUN_004a9660` | inferred.locality | 地址相邻于 FUN_004a94f0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a94f0 @0x004a94f0 |
| `0x004a9690` | `FUN_004a9690` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 319B |
| `0x004a96e0` | `FUN_004a96e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 106B |
| `0x004a9710` | `FUN_004a9710` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 167B |
| `0x004a9730` | `FUN_004a9730` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 146B，2 处调用 |
| `0x004a9750` | `FUN_004a9750` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 172B，2 处调用 |
| `0x004a9770` | `FUN_004a9770` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 181B |
| `0x004a9790` | `FUN_004a9790` | inferred.locality | 地址相邻于 FUN_004a9a70（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a9a70 @0x004a9a70 |
| `0x004a9870` | `FUN_004a9870` | inferred.locality | 地址相邻于 FUN_004a9a70（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a9a70 @0x004a9a70 |
| `0x004a98b0` | `FUN_004a98b0` | inferred.locality | 地址相邻于 FUN_004a9a70（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a9a70 @0x004a9a70 |
| `0x004a98e0` | `FUN_004a98e0` | inferred.locality | 地址相邻于 FUN_004a9a70（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a9a70 @0x004a9a70 |
| `0x004a9960` | `FUN_004a9960` | inferred.locality | 地址相邻于 FUN_004a9a70（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a9a70 @0x004a9a70 |
| `0x004a99b0` | `FUN_004a99b0` | inferred.locality | 地址相邻于 FUN_004a9a70（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a9a70 @0x004a9a70 |
| `0x004a9a70` | `FUN_004a9a70` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a9b10` | `FUN_004a9b10` | inferred.locality | 地址相邻于 FUN_004a9a70（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a9a70 @0x004a9a70 |
| `0x004a9b30` | `FUN_004a9b30` | inferred.locality | 地址相邻于 FUN_004a9a70（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a9a70 @0x004a9a70 |
| `0x004a9be0` | `FUN_004a9be0` | stub.forward | 单跳转发到 FUN_004a9be0 | [观察] 唯一调用，0 个实参 |
| `0x004a9bf0` | `FUN_004a9bf0` | inferred.locality | 地址相邻于 FUN_004a9c30（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a9c30 @0x004a9c30 |
| `0x004a9c30` | `FUN_004a9c30` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004a9ea0` | `FUN_004a9ea0` | inferred.locality | 地址相邻于 FUN_004a9c30（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a9c30 @0x004a9c30 |
| `0x004a9f10` | `FUN_004a9f10` | inferred.locality | 地址相邻于 FUN_004a9f50（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004a9f50 @0x004a9f50 |
| `0x004a9f50` | `FUN_004a9f50` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004a9fa0` | `what` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = what |
| `0x004a9fc0` | `FUN_004a9fc0` | inferred.locality | 地址相邻于 what（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = what @0x004a9fa0 |
| `0x004a9fe0` | `FUN_004a9fe0` | inferred.locality | 地址相邻于 what（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = what @0x004a9fa0 |
| `0x004aa010` | `FUN_004aa010` | inferred.locality | 地址相邻于 what（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = what @0x004a9fa0 |
| `0x004aa030` | `FUN_004aa030` | inferred.locality | 地址相邻于 what（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = what @0x004aa0d0 |
| `0x004aa080` | `FUN_004aa080` | inferred.locality | 地址相邻于 what（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = what @0x004aa0d0 |
| `0x004aa0d0` | `what` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = what |
| `0x004aa0f0` | `FUN_004aa0f0` | inferred.locality | 地址相邻于 what（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = what @0x004aa0d0 |
| `0x004aa110` | `FUN_004aa110` | inferred.locality | 地址相邻于 what（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = what @0x004aa0d0 |
| `0x004aa140` | `FUN_004aa140` | inferred.locality | 地址相邻于 what（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = what @0x004aa0d0 |
| `0x004aa160` | `FUN_004aa160` | inferred.locality | 地址相邻于 FUN_004aa200（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aa200 @0x004aa200 |
| `0x004aa1b0` | `FUN_004aa1b0` | inferred.locality | 地址相邻于 FUN_004aa200（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aa200 @0x004aa200 |
| `0x004aa200` | `FUN_004aa200` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004aa2b0` | `FUN_004aa2b0` | inferred.locality | 地址相邻于 FUN_004aa200（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aa200 @0x004aa200 |
| `0x004aa3b0` | `FUN_004aa3b0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004aa730` | `FUN_004aa730` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×9 |
| `0x004aa890` | `FUN_004aa890` | inferred.locality | 地址相邻于 FUN_004aa730（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aa730 @0x004aa730 |
| `0x004aa8b0` | `FUN_004aa8b0` | inferred.locality | 地址相邻于 FUN_004aa8d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aa8d0 @0x004aa8d0 |
| `0x004aa8d0` | `FUN_004aa8d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004aaad0` | `FUN_004aaad0` | inferred.locality | 地址相邻于 FUN_004aa8d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aa8d0 @0x004aa8d0 |
| `0x004aabb0` | `FUN_004aabb0` | inferred.locality | 地址相邻于 FUN_004aa8d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aa8d0 @0x004aa8d0 |
| `0x004aacb0` | `FUN_004aacb0` | inferred.locality | 地址相邻于 FUN_004aa8d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aa8d0 @0x004aa8d0 |
| `0x004aad70` | `FUN_004aad70` | inferred.locality | 地址相邻于 FUN_004aa8d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aa8d0 @0x004aa8d0 |
| `0x004aae40` | `FUN_004aae40` | inferred.locality | 地址相邻于 FUN_004aa8d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aa8d0 @0x004aa8d0 |
| `0x004ab1a0` | `FUN_004ab1a0` | inferred.locality | 地址相邻于 FUN_004aba80（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aba80 @0x004aba80 |
| `0x004ab540` | `FUN_004ab540` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 381B |
| `0x004ab590` | `FUN_004ab590` | inferred.locality | 地址相邻于 FUN_004aba80（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aba80 @0x004aba80 |
| `0x004ab6a0` | `FUN_004ab6a0` | inferred.locality | 地址相邻于 FUN_004aba80（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aba80 @0x004aba80 |
| `0x004aba80` | `FUN_004aba80` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x004abc30` | `FUN_004abc30` | inferred.locality | 地址相邻于 FUN_004aba80（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aba80 @0x004aba80 |
| `0x004abd40` | `FUN_004abd40` | inferred.locality | 地址相邻于 FUN_004abdd0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004abdd0 @0x004abdd0 |
| `0x004abdd0` | `FUN_004abdd0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004abf40` | `FUN_004abf40` | inferred.locality | 地址相邻于 FUN_004abdd0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004abdd0 @0x004abdd0 |
| `0x004ac070` | `FUN_004ac070` | inferred.locality | 地址相邻于 FUN_004abdd0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004abdd0 @0x004abdd0 |
| `0x004ac140` | `FUN_004ac140` | inferred.locality | 地址相邻于 FUN_004ac300（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ac300 @0x004ac300 |
| `0x004ac300` | `FUN_004ac300` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004ac3e0` | `FUN_004ac3e0` | stub.forward | 单跳转发到 FUN_004ac3e0 | [观察] 唯一调用，1 个实参 |
| `0x004ac400` | `FUN_004ac400` | inferred.locality | 地址相邻于 FUN_004ac300（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ac300 @0x004ac300 |
| `0x004ac450` | `FUN_004ac450` | inferred.locality | 地址相邻于 FUN_004ac510（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ac510 @0x004ac510 |
| `0x004ac480` | `FUN_004ac480` | inferred.locality | 地址相邻于 FUN_004ac510（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ac510 @0x004ac510 |
| `0x004ac510` | `FUN_004ac510` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004ac530` | `FUN_004ac530` | stub.forward | 单跳转发到 FUN_004ac530 | [观察] 唯一调用，1 个实参 |
| `0x004ac570` | `FUN_004ac570` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004ac9f0` | `FUN_004ac9f0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004acb10` | `FUN_004acb10` | inferred.locality | 地址相邻于 FUN_004ac9f0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ac9f0 @0x004ac9f0 |
| `0x004acb30` | `FUN_004acb30` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004acd30` | `FUN_004acd30` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004acf30` | `FUN_004acf30` | inferred.locality | 地址相邻于 FUN_004acd30（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004acd30 @0x004acd30 |
| `0x004acf80` | `FUN_004acf80` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004acfa0` | `FUN_004acfa0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ad050` | `FUN_004ad050` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ad0a0` | `FUN_004ad0a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ad0f0` | `FUN_004ad0f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ad1a0` | `FUN_004ad1a0` | inferred.locality | 地址相邻于 FUN_004ad0f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ad0f0 @0x004ad0f0 |
| `0x004ad1d0` | `FUN_004ad1d0` | inferred.locality | 地址相邻于 FUN_004ad0f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ad0f0 @0x004ad0f0 |
| `0x004ad200` | `FUN_004ad200` | inferred.locality | 地址相邻于 FUN_004ad0f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ad0f0 @0x004ad0f0 |
| `0x004ad2a0` | `FUN_004ad2a0` | inferred.locality | 地址相邻于 FUN_004ad0f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ad0f0 @0x004ad0f0 |
| `0x004ad2d0` | `FUN_004ad2d0` | inferred.locality | 地址相邻于 FUN_004ad460（类别 boost.math），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ad460 @0x004ad460 |
| `0x004ad300` | `FUN_004ad300` | inferred.locality | 地址相邻于 FUN_004ad460（类别 boost.math），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ad460 @0x004ad460 |
| `0x004ad3f0` | `FUN_004ad3f0` | inferred.locality | 地址相邻于 FUN_004ad460（类别 boost.math），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ad460 @0x004ad460 |
| `0x004ad460` | `FUN_004ad460` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004ad6a0` | `FUN_004ad6a0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ad860` | `FUN_004ad860` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004ada10` | `FUN_004ada10` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004adbc0` | `FUN_004adbc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 389B |
| `0x004adc00` | `FUN_004adc00` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004add50` | `FUN_004add50` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004adf00` | `FUN_004adf00` | inferred.locality | 地址相邻于 FUN_004add50（类别 boost.math），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004add50 @0x004add50 |
| `0x004adf70` | `FUN_004adf70` | inferred.locality | 地址相邻于 SetTimeSpan（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = SetTimeSpan @0x004ae020 |
| `0x004ae020` | `SetTimeSpan` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = SetTimeSpan |
| `0x004ae040` | `FUN_004ae040` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004ae060` | `FUN_004ae060` | inferred.locality | 地址相邻于 FUN_004ae040（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ae040 @0x004ae040 |
| `0x004ae100` | `FUN_004ae100` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 331B |
| `0x004ae140` | `FUN_004ae140` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 87B |
| `0x004ae150` | `FUN_004ae150` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004ae1e0` | `FUN_004ae1e0` | inferred.locality | 地址相邻于 FUN_004ae150（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ae150 @0x004ae150 |
| `0x004ae240` | `FUN_004ae240` | inferred.locality | 地址相邻于 FUN_004ae150（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ae150 @0x004ae150 |
| `0x004ae260` | `FUN_004ae260` | inferred.locality | 地址相邻于 FUN_004ae290（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ae290 @0x004ae290 |
| `0x004ae290` | `FUN_004ae290` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004ae2e0` | `FUN_004ae2e0` | inferred.locality | 地址相邻于 FUN_004ae290（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ae290 @0x004ae290 |
| `0x004ae300` | `FUN_004ae300` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004ae330` | `FUN_004ae330` | inferred.locality | 地址相邻于 FUN_004ae300（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ae300 @0x004ae300 |
| `0x004ae350` | `FUN_004ae350` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004ae380` | `FUN_004ae380` | inferred.locality | 地址相邻于 FUN_004ae350（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ae350 @0x004ae350 |
| `0x004ae7f0` | `FUN_004ae7f0` | stub.forward | 单跳转发到 FUN_004ae7f0 | [观察] 唯一调用，1 个实参 |
| `0x004ae820` | `FUN_004ae820` | inferred.locality | 地址相邻于 FUN_004ae910（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ae910 @0x004ae910 |
| `0x004ae8e0` | `FUN_004ae8e0` | inferred.locality | 地址相邻于 FUN_004ae910（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ae910 @0x004ae910 |
| `0x004ae910` | `FUN_004ae910` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x004ae960` | `FUN_004ae960` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004ae9a0` | `FUN_004ae9a0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004aea90` | `FUN_004aea90` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004aeb10` | `FUN_004aeb10` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004aebb0` | `FUN_004aebb0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004aeca0` | `FUN_004aeca0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004aeda0` | `FUN_004aeda0` | inferred.locality | 地址相邻于 FUN_004aeca0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aeca0 @0x004aeca0 |
| `0x004aedc0` | `FUN_004aedc0` | inferred.locality | 地址相邻于 FUN_004aeca0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aeca0 @0x004aeca0 |
| `0x004aee40` | `FUN_004aee40` | inferred.locality | 地址相邻于 FUN_004aeca0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aeca0 @0x004aeca0 |
| `0x004af2a0` | `FUN_004af2a0` | inferred.locality | 地址相邻于 FUN_004aeca0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aeca0 @0x004aeca0 |
| `0x004af4b0` | `FUN_004af4b0` | inferred.locality | 地址相邻于 FUN_004af650（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004af650 @0x004af650 |
| `0x004af4e0` | `FUN_004af4e0` | inferred.locality | 地址相邻于 FUN_004af650（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004af650 @0x004af650 |
| `0x004af5c0` | `FUN_004af5c0` | inferred.locality | 地址相邻于 FUN_004af650（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004af650 @0x004af650 |
| `0x004af650` | `FUN_004af650` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004af8a0` | `FUN_004af8a0` | inferred.locality | 地址相邻于 FUN_004af650（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004af650 @0x004af650 |
| `0x004af900` | `FUN_004af900` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 185B |
| `0x004af930` | `FUN_004af930` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x004af9e0` | `FUN_004af9e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004afb30` | `FUN_004afb30` | inferred.locality | 地址相邻于 FUN_004af9e0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004af9e0 @0x004af9e0 |
| `0x004afb70` | `FUN_004afb70` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004afc30` | `FUN_004afc30` | inferred.locality | 地址相邻于 FUN_004afb70（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004afb70 @0x004afb70 |
| `0x004afc60` | `FUN_004afc60` | inferred.locality | 地址相邻于 FUN_004afb70（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004afb70 @0x004afb70 |
| `0x004afc90` | `FUN_004afc90` | stub.forward | 单跳转发到 FUN_004afc90 | [观察] 唯一调用，1 个实参 |
| `0x004afce0` | `FUN_004afce0` | inferred.locality | 地址相邻于 reset（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = reset @0x004afd30 |
| `0x004afd30` | `reset` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004afd60` | `FUN_004afd60` | inferred.locality | 地址相邻于 reset（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = reset @0x004afd30 |
| `0x004afd80` | `FUN_004afd80` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004afdc0` | `FUN_004afdc0` | inferred.locality | 地址相邻于 FUN_004afd80（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004afd80 @0x004afd80 |
| `0x004afde0` | `FUN_004afde0` | inferred.locality | 地址相邻于 FUN_004afd80（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004afd80 @0x004afd80 |
| `0x004afe10` | `FUN_004afe10` | inferred.locality | 地址相邻于 FUN_004afd80（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004afd80 @0x004afd80 |
| `0x004afe30` | `FUN_004afe30` | stub.forward | 单跳转发到 FUN_004afe30 | [观察] 唯一调用，2 个实参 |
| `0x004afe80` | `FUN_004afe80` | inferred.locality | 地址相邻于 FUN_004aff80（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aff80 @0x004aff80 |
| `0x004aff60` | `FUN_004aff60` | inferred.locality | 地址相邻于 FUN_004aff80（类别 boilerplate.scalar_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004aff80 @0x004aff80 |
| `0x004aff80` | `FUN_004aff80` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004afff0` | `FUN_004afff0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |

#### 段 `0x004b0000`–`0x004bffff` — 479 个函数

| 地址 | 名称 | 类别 | 职责 | 证据 |
|---|---|---|---|---|
| `0x004b0060` | `FUN_004b0060` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b00d0` | `FUN_004b00d0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0140` | `FUN_004b0140` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b01b0` | `FUN_004b01b0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0220` | `FUN_004b0220` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0290` | `FUN_004b0290` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0300` | `FUN_004b0300` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0370` | `FUN_004b0370` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b03e0` | `FUN_004b03e0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0450` | `FUN_004b0450` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b04c0` | `FUN_004b04c0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0530` | `FUN_004b0530` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b05a0` | `FUN_004b05a0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0610` | `FUN_004b0610` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0680` | `FUN_004b0680` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b06f0` | `FUN_004b06f0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0760` | `FUN_004b0760` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b07d0` | `FUN_004b07d0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0840` | `FUN_004b0840` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b08b0` | `FUN_004b08b0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0920` | `FUN_004b0920` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0990` | `FUN_004b0990` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0a00` | `FUN_004b0a00` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0a70` | `FUN_004b0a70` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0ae0` | `FUN_004b0ae0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0b50` | `FUN_004b0b50` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0bc0` | `FUN_004b0bc0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0c30` | `FUN_004b0c30` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0ca0` | `FUN_004b0ca0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0d10` | `FUN_004b0d10` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0d80` | `FUN_004b0d80` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0df0` | `FUN_004b0df0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b0e80` | `FUN_004b0e80` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0f10` | `FUN_004b0f10` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b0fa0` | `FUN_004b0fa0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b1030` | `FUN_004b1030` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b10c0` | `FUN_004b10c0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b1150` | `FUN_004b1150` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b11e0` | `FUN_004b11e0` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b1270` | `FUN_004b1270` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b1300` | `FUN_004b1300` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004b1390` | `FUN_004b1390` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b1420` | `FUN_004b1420` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b14b0` | `FUN_004b14b0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b1540` | `FUN_004b1540` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b15d0` | `FUN_004b15d0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b1660` | `FUN_004b1660` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b16f0` | `FUN_004b16f0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b1780` | `FUN_004b1780` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b1810` | `FUN_004b1810` | inferred.locality | 地址相邻于 FUN_004b1780（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b1780 @0x004b1780 |
| `0x004b1880` | `FUN_004b1880` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b1990` | `FUN_004b1990` | stub.forward | 单跳转发到 FUN_004b1990 | [观察] 唯一调用，1 个实参 |
| `0x004b19b0` | `FUN_004b19b0` | stub.forward | 单跳转发到 FUN_004b19b0 | [观察] 唯一调用，1 个实参 |
| `0x004b19d0` | `FUN_004b19d0` | stub.forward | 单跳转发到 FUN_004b19d0 | [观察] 唯一调用，1 个实参 |
| `0x004b1a20` | `FUN_004b1a20` | inferred.locality | 地址相邻于 FUN_004b1ac0（类别 boost.beast.core），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b1ac0 @0x004b1ac0 |
| `0x004b1a80` | `FUN_004b1a80` | stub.forward | 单跳转发到 FUN_004b1a80 | [观察] 唯一调用，1 个实参 |
| `0x004b1aa0` | `FUN_004b1aa0` | inferred.locality | 地址相邻于 FUN_004b1ac0（类别 boost.beast.core），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b1ac0 @0x004b1ac0 |
| `0x004b1ac0` | `FUN_004b1ac0` | boost.beast.core | boost.beast.core 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b1b90` | `FUN_004b1b90` | boost.beast.core | boost.beast.core 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b1c60` | `FUN_004b1c60` | boost.beast.core | boost.beast.core 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b1d30` | `FUN_004b1d30` | boost.beast.core | boost.beast.core 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b1e00` | `FUN_004b1e00` | boost.beast.core | boost.beast.core 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b1ed0` | `FUN_004b1ed0` | inferred.locality | 地址相邻于 FUN_004b1e00（类别 boost.beast.core），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b1e00 @0x004b1e00 |
| `0x004b1f10` | `FUN_004b1f10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 222B |
| `0x004b1f30` | `FUN_004b1f30` | boost.beast.http | boost.beast.http 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b1fd0` | `FUN_004b1fd0` | inferred.locality | 地址相邻于 FUN_004b1f30（类别 boost.beast.http），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b1f30 @0x004b1f30 |
| `0x004b1fea` | `FUN_004b1fea` | inferred.locality | 地址相邻于 FUN_004b2000（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b2000 @0x004b2000 |
| `0x004b2000` | `FUN_004b2000` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b202c` | `FUN_004b202c` | inferred.locality | 地址相邻于 FUN_004b2000（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b2000 @0x004b2000 |
| `0x004b2040` | `FUN_004b2040` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b206c` | `FUN_004b206c` | inferred.locality | 地址相邻于 FUN_004b2040（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b2040 @0x004b2040 |
| `0x004b2080` | `FUN_004b2080` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b20ac` | `FUN_004b20ac` | inferred.locality | 地址相邻于 FUN_004b2080（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b2080 @0x004b2080 |
| `0x004b20c0` | `FUN_004b20c0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b20ec` | `FUN_004b20ec` | inferred.locality | 地址相邻于 FUN_004b20c0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b20c0 @0x004b20c0 |
| `0x004b2100` | `FUN_004b2100` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b212c` | `FUN_004b212c` | inferred.locality | 地址相邻于 FUN_004b2100（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b2100 @0x004b2100 |
| `0x004b2140` | `FUN_004b2140` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b216c` | `FUN_004b216c` | inferred.locality | 地址相邻于 FUN_004b2140（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b2140 @0x004b2140 |
| `0x004b2180` | `FUN_004b2180` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b21ac` | `FUN_004b21ac` | inferred.locality | 地址相邻于 FUN_004b2180（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b2180 @0x004b2180 |
| `0x004b21c0` | `FUN_004b21c0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b21ec` | `FUN_004b21ec` | inferred.locality | 地址相邻于 FUN_004b21c0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b21c0 @0x004b21c0 |
| `0x004b2200` | `FUN_004b2200` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b222c` | `FUN_004b222c` | inferred.locality | 地址相邻于 FUN_004b2200（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b2200 @0x004b2200 |
| `0x004b2240` | `FUN_004b2240` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b226c` | `FUN_004b226c` | inferred.locality | 地址相邻于 FUN_004b2240（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b2240 @0x004b2240 |
| `0x004b2280` | `FUN_004b2280` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b22ac` | `FUN_004b22ac` | inferred.locality | 地址相邻于 FUN_004b2280（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b2280 @0x004b2280 |
| `0x004b22c0` | `FUN_004b22c0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b22ec` | `FUN_004b22ec` | inferred.locality | 地址相邻于 FUN_004b22c0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b22c0 @0x004b22c0 |
| `0x004b2300` | `FUN_004b2300` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b232c` | `FUN_004b232c` | inferred.locality | 地址相邻于 FUN_004b2300（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b2300 @0x004b2300 |
| `0x004b2340` | `FUN_004b2340` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b236c` | `FUN_004b236c` | inferred.locality | 地址相邻于 FUN_004b2340（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b2340 @0x004b2340 |
| `0x004b2380` | `FUN_004b2380` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b23ac` | `FUN_004b23ac` | inferred.locality | 地址相邻于 FUN_004b2380（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b2380 @0x004b2380 |
| `0x004b23c0` | `FUN_004b23c0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b23f0` | `FUN_004b23f0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b2420` | `FUN_004b2420` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b2450` | `FUN_004b2450` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b2480` | `FUN_004b2480` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b24b0` | `FUN_004b24b0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b24e0` | `FUN_004b24e0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b2520` | `FUN_004b2520` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b2550` | `FUN_004b2550` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b2580` | `FUN_004b2580` | inferred.locality | 地址相邻于 FUN_004b2550（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b2550 @0x004b2550 |
| `0x004b25cd` | `Catch@004b25cd` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004b25e9` | `FUN_004b25e9` | stub.forward | 单跳转发到 FUN_004b25e9 | [观察] 唯一调用，0 个实参 |
| `0x004b2620` | `rethrow_exception` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x004b2670` | `FUN_004b2670` | inferred.locality | 地址相邻于 rethrow_exception（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = rethrow_exception @0x004b2620 |
| `0x004b26e0` | `FUN_004b26e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 229B |
| `0x004b2700` | `FUN_004b2700` | inferred.locality | 地址相邻于 rethrow_exception（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = rethrow_exception @0x004b2620 |
| `0x004b2770` | `FUN_004b2770` | inferred.locality | 地址相邻于 rethrow_exception（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = rethrow_exception @0x004b2620 |
| `0x004b27d0` | `FUN_004b27d0` | inferred.locality | 地址相邻于 rethrow_exception（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = rethrow_exception @0x004b2620 |
| `0x004b2840` | `FUN_004b2840` | inferred.locality | 地址相邻于 Catch@004b2973（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@004b2973 @0x004b2973 |
| `0x004b28a0` | `FUN_004b28a0` | inferred.locality | 地址相邻于 Catch@004b2973（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@004b2973 @0x004b2973 |
| `0x004b28c0` | `FUN_004b28c0` | inferred.locality | 地址相邻于 Catch@004b2973（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@004b2973 @0x004b2973 |
| `0x004b28e0` | `FUN_004b28e0` | inferred.locality | 地址相邻于 Catch@004b2973（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@004b2973 @0x004b2973 |
| `0x004b2973` | `Catch@004b2973` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@004b2973 |
| `0x004b2979` | `Catch_All@004b2979` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b29a5` | `FUN_004b29a5` | inferred.locality | 地址相邻于 Catch_All@004b2979（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@004b2979 @0x004b2979 |
| `0x004b2a30` | `FUN_004b2a30` | inferred.locality | 地址相邻于 Catch@004b2ac3（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@004b2ac3 @0x004b2ac3 |
| `0x004b2ac3` | `Catch@004b2ac3` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@004b2ac3 |
| `0x004b2ac9` | `Catch_All@004b2ac9` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b2af5` | `FUN_004b2af5` | inferred.locality | 地址相邻于 Catch_All@004b2ac9（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@004b2ac9 @0x004b2ac9 |
| `0x004b2b80` | `FUN_004b2b80` | inferred.locality | 地址相邻于 Catch@004b2c13（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@004b2c13 @0x004b2c13 |
| `0x004b2c13` | `Catch@004b2c13` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@004b2c13 |
| `0x004b2c19` | `Catch_All@004b2c19` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b2c45` | `FUN_004b2c45` | inferred.locality | 地址相邻于 Catch_All@004b2c19（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@004b2c19 @0x004b2c19 |
| `0x004b2cd0` | `FUN_004b2cd0` | inferred.locality | 地址相邻于 Catch@004b2d63（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@004b2d63 @0x004b2d63 |
| `0x004b2d63` | `Catch@004b2d63` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@004b2d63 |
| `0x004b2d69` | `Catch_All@004b2d69` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b2d95` | `FUN_004b2d95` | inferred.locality | 地址相邻于 Catch_All@004b2d69（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@004b2d69 @0x004b2d69 |
| `0x004b2e20` | `FUN_004b2e20` | inferred.locality | 地址相邻于 FUN_004b32a0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b32a0 @0x004b32a0 |
| `0x004b32a0` | `FUN_004b32a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b3360` | `FUN_004b3360` | stub.forward | 单跳转发到 FUN_004b3360 | [观察] 唯一调用，2 个实参 |
| `0x004b3550` | `FUN_004b3550` | inferred.locality | 地址相邻于 FUN_004b3640（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b3640 @0x004b3640 |
| `0x004b3640` | `FUN_004b3640` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×23 |
| `0x004b3830` | `FUN_004b3830` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×21 |
| `0x004b3970` | `FUN_004b3970` | inferred.locality | 地址相邻于 FUN_004b3830（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b3830 @0x004b3830 |
| `0x004b3a70` | `FUN_004b3a70` | inferred.locality | 地址相邻于 FUN_004b3830（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b3830 @0x004b3830 |
| `0x004b3b30` | `FUN_004b3b30` | inferred.locality | 地址相邻于 FUN_004b3830（类别 std.ios），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b3830 @0x004b3830 |
| `0x004b3bf0` | `FUN_004b3bf0` | inferred.locality | 地址相邻于 FUN_004b3ec0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b3ec0 @0x004b3ec0 |
| `0x004b3cc0` | `FUN_004b3cc0` | inferred.locality | 地址相邻于 FUN_004b3ec0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b3ec0 @0x004b3ec0 |
| `0x004b3cf0` | `FUN_004b3cf0` | inferred.locality | 地址相邻于 FUN_004b3ec0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b3ec0 @0x004b3ec0 |
| `0x004b3ec0` | `FUN_004b3ec0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b3f00` | `FUN_004b3f00` | inferred.locality | 地址相邻于 FUN_004b3ec0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b3ec0 @0x004b3ec0 |
| `0x004b3f60` | `FUN_004b3f60` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b3fa0` | `FUN_004b3fa0` | inferred.locality | 地址相邻于 FUN_004b3f60（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b3f60 @0x004b3f60 |
| `0x004b4030` | `FUN_004b4030` | inferred.locality | 地址相邻于 FUN_004b3f60（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b3f60 @0x004b3f60 |
| `0x004b40b0` | `FUN_004b40b0` | inferred.locality | 地址相邻于 FUN_004b3f60（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b3f60 @0x004b3f60 |
| `0x004b4100` | `FUN_004b4100` | stub.forward | 单跳转发到 FUN_004b4100 | [观察] 唯一调用，2 个实参 |
| `0x004b4110` | `FUN_004b4110` | inferred.locality | 地址相邻于 FUN_004b3f60（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b3f60 @0x004b3f60 |
| `0x004b42f0` | `FUN_004b42f0` | stub.forward | 单跳转发到 FUN_004b42f0 | [观察] 唯一调用，1 个实参 |
| `0x004b4310` | `FUN_004b4310` | stub.forward | 单跳转发到 FUN_004b4310 | [观察] 唯一调用，2 个实参 |
| `0x004b4320` | `FUN_004b4320` | inferred.locality | 地址相邻于 FUN_004b45b0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b45b0 @0x004b45b0 |
| `0x004b4350` | `FUN_004b4350` | inferred.locality | 地址相邻于 FUN_004b45b0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b45b0 @0x004b45b0 |
| `0x004b4380` | `FUN_004b4380` | stub.forward | 单跳转发到 FUN_004b4380 | [观察] 唯一调用，2 个实参 |
| `0x004b4390` | `FUN_004b4390` | inferred.locality | 地址相邻于 FUN_004b45b0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b45b0 @0x004b45b0 |
| `0x004b43c0` | `FUN_004b43c0` | inferred.locality | 地址相邻于 FUN_004b45b0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b45b0 @0x004b45b0 |
| `0x004b4480` | `FUN_004b4480` | inferred.locality | 地址相邻于 FUN_004b45b0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b45b0 @0x004b45b0 |
| `0x004b45b0` | `FUN_004b45b0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b4720` | `FUN_004b4720` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b4890` | `FUN_004b4890` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b4a00` | `FUN_004b4a00` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b4b70` | `FUN_004b4b70` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b4ce0` | `FUN_004b4ce0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b4e50` | `FUN_004b4e50` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b4fc0` | `FUN_004b4fc0` | inferred.locality | 地址相邻于 FUN_004b4e50（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b4e50 @0x004b4e50 |
| `0x004b50a0` | `FUN_004b50a0` | inferred.locality | 地址相邻于 FUN_004b4e50（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b4e50 @0x004b4e50 |
| `0x004b5160` | `FUN_004b5160` | inferred.locality | 地址相邻于 FUN_004b4e50（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b4e50 @0x004b4e50 |
| `0x004b5240` | `FUN_004b5240` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 373B |
| `0x004b5290` | `FUN_004b5290` | inferred.locality | 地址相邻于 FUN_004b4e50（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b4e50 @0x004b4e50 |
| `0x004b52e0` | `FUN_004b52e0` | inferred.locality | 地址相邻于 FUN_004b53d0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b53d0 @0x004b53d0 |
| `0x004b5300` | `FUN_004b5300` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 303B |
| `0x004b5340` | `FUN_004b5340` | inferred.locality | 地址相邻于 FUN_004b53d0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b53d0 @0x004b53d0 |
| `0x004b5360` | `FUN_004b5360` | inferred.locality | 地址相邻于 FUN_004b53d0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b53d0 @0x004b53d0 |
| `0x004b53d0` | `FUN_004b53d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b5520` | `FUN_004b5520` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x004b56b0` | `FUN_004b56b0` | inferred.locality | 地址相邻于 FUN_004b5520（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b5520 @0x004b5520 |
| `0x004b5720` | `FUN_004b5720` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b57f0` | `FUN_004b57f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 73B |
| `0x004b5800` | `FUN_004b5800` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 76B |
| `0x004b5810` | `FUN_004b5810` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 77B |
| `0x004b5820` | `FUN_004b5820` | inferred.locality | 地址相邻于 FUN_004b5870（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b5870 @0x004b5870 |
| `0x004b5840` | `FUN_004b5840` | inferred.locality | 地址相邻于 FUN_004b5870（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b5870 @0x004b5870 |
| `0x004b5870` | `FUN_004b5870` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b5890` | `FUN_004b5890` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b58b0` | `FUN_004b58b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b58e0` | `FUN_004b58e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b5910` | `FUN_004b5910` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 258B |
| `0x004b5940` | `FUN_004b5940` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 142B |
| `0x004b5960` | `FUN_004b5960` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 132B |
| `0x004b5980` | `FUN_004b5980` | inferred.locality | 地址相邻于 FUN_004b5a80（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b5a80 @0x004b5a80 |
| `0x004b59f0` | `FUN_004b59f0` | inferred.locality | 地址相邻于 FUN_004b5a80（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b5a80 @0x004b5a80 |
| `0x004b5a80` | `FUN_004b5a80` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b5b10` | `FUN_004b5b10` | stub.forward | 单跳转发到 FUN_004b5b10 | [观察] 唯一调用，1 个实参 |
| `0x004b5b30` | `FUN_004b5b30` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5b70` | `FUN_004b5b70` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5bb0` | `FUN_004b5bb0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5bf0` | `FUN_004b5bf0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5c30` | `FUN_004b5c30` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5c70` | `FUN_004b5c70` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5cb0` | `FUN_004b5cb0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5cf0` | `FUN_004b5cf0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5d30` | `FUN_004b5d30` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5d70` | `FUN_004b5d70` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5db0` | `FUN_004b5db0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5df0` | `FUN_004b5df0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5e30` | `FUN_004b5e30` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5e70` | `FUN_004b5e70` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5eb0` | `FUN_004b5eb0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5ef0` | `FUN_004b5ef0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b5f30` | `FUN_004b5f30` | inferred.locality | 地址相邻于 FUN_004b5ef0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b5ef0 @0x004b5ef0 |
| `0x004b5fb0` | `FUN_004b5fb0` | inferred.locality | 地址相邻于 FUN_004b5ef0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b5ef0 @0x004b5ef0 |
| `0x004b6080` | `FUN_004b6080` | inferred.locality | 地址相邻于 FUN_004b5ef0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b5ef0 @0x004b5ef0 |
| `0x004b6100` | `FUN_004b6100` | inferred.locality | 地址相邻于 FUN_004b6370（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b6370 @0x004b6370 |
| `0x004b6210` | `FUN_004b6210` | inferred.locality | 地址相邻于 FUN_004b6370（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b6370 @0x004b6370 |
| `0x004b6280` | `FUN_004b6280` | inferred.locality | 地址相邻于 FUN_004b6370（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b6370 @0x004b6370 |
| `0x004b6370` | `FUN_004b6370` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b6440` | `GetPolicy` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004b6480` | `FUN_004b6480` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b65a0` | `GetPolicy` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004b65e0` | `FUN_004b65e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b6600` | `FUN_004b6600` | inferred.locality | 地址相邻于 FUN_004b65e0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b65e0 @0x004b65e0 |
| `0x004b6700` | `FUN_004b6700` | inferred.locality | 地址相邻于 FUN_004b65e0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b65e0 @0x004b65e0 |
| `0x004b6720` | `FUN_004b6720` | inferred.locality | 地址相邻于 FUN_004b6920（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b6920 @0x004b6920 |
| `0x004b6920` | `FUN_004b6920` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b6980` | `FUN_004b6980` | inferred.locality | 地址相邻于 FUN_004b6920（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b6920 @0x004b6920 |
| `0x004b69b0` | `FUN_004b69b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b6a30` | `FUN_004b6a30` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004b6aa0` | `FUN_004b6aa0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b6af0` | `FUN_004b6af0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x004b6b20` | `swap` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004b6b40` | `swap` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b6b60` | `FUN_004b6b60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b6b80` | `FUN_004b6b80` | inferred.locality | 地址相邻于 FUN_004b6b60（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b6b60 @0x004b6b60 |
| `0x004b6c50` | `FUN_004b6c50` | inferred.locality | 地址相邻于 FUN_004b6b60（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b6b60 @0x004b6b60 |
| `0x004b6c90` | `FUN_004b6c90` | inferred.locality | 地址相邻于 FUN_004b6b60（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b6b60 @0x004b6b60 |
| `0x004b6da0` | `FUN_004b6da0` | inferred.locality | 地址相邻于 FUN_004b6b60（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b6b60 @0x004b6b60 |
| `0x004b6de0` | `FUN_004b6de0` | inferred.locality | 地址相邻于 FUN_004b6b60（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b6b60 @0x004b6b60 |
| `0x004b6f30` | `FUN_004b6f30` | inferred.locality | 地址相邻于 FUN_004b6b60（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b6b60 @0x004b6b60 |
| `0x004b7020` | `FUN_004b7020` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 1296B，8 处调用 |
| `0x004b7140` | `FUN_004b7140` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 130B，2 处调用 |
| `0x004b7160` | `FUN_004b7160` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 291B，2 处调用 |
| `0x004b71a0` | `FUN_004b71a0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 291B，2 处调用 |
| `0x004b71e0` | `FUN_004b71e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 289B |
| `0x004b7220` | `FUN_004b7220` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 300B，2 处调用 |
| `0x004b7250` | `FUN_004b7250` | stub.forward | 单跳转发到 FUN_004b7250 | [观察] 唯一调用，1 个实参 |
| `0x004b7290` | `FUN_004b7290` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 223B |
| `0x004b72b0` | `FUN_004b72b0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 362B，5 处调用 |
| `0x004b72f0` | `FUN_004b72f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 161B |
| `0x004b7320` | `FUN_004b7320` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 219B |
| `0x004b7340` | `FUN_004b7340` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 174B |
| `0x004b7360` | `FUN_004b7360` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 287B |
| `0x004b7390` | `FUN_004b7390` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 303B |
| `0x004b73d0` | `FUN_004b73d0` | inferred.locality | 地址相邻于 FUN_004b7430（类别 boost.beast.http），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b7430 @0x004b7430 |
| `0x004b7410` | `FUN_004b7410` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 202B |
| `0x004b7430` | `FUN_004b7430` | boost.beast.http | boost.beast.http 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b78e0` | `FUN_004b78e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 174B |
| `0x004b7910` | `FUN_004b7910` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 207B |
| `0x004b7930` | `FUN_004b7930` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 321B |
| `0x004b7970` | `FUN_004b7970` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 214B |
| `0x004b7990` | `FUN_004b7990` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 261B |
| `0x004b79d0` | `FUN_004b79d0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 149B |
| `0x004b79f0` | `FUN_004b79f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 121B |
| `0x004b7a10` | `FUN_004b7a10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 181B |
| `0x004b7a30` | `FUN_004b7a30` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 181B |
| `0x004b7a50` | `FUN_004b7a50` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 235B，4 处调用 |
| `0x004b7a90` | `FUN_004b7a90` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 132B，2 处调用 |
| `0x004b7ab0` | `FUN_004b7ab0` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 1592B，13 处调用 |
| `0x004b7c40` | `FUN_004b7c40` | unresolved | 既非业务、未匹配库指纹、也非样板；职责待定 | [未知] 体长 437B，2 处调用 |
| `0x004b7ce0` | `FUN_004b7ce0` | inferred.locality | 地址相邻于 FUN_004b8be0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b8be0 @0x004b8be0 |
| `0x004b7d10` | `FUN_004b7d10` | inferred.locality | 地址相邻于 FUN_004b8be0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b8be0 @0x004b8be0 |
| `0x004b7e10` | `FUN_004b7e10` | stub.forward | 单跳转发到 FUN_004b7e10 | [观察] 唯一调用，2 个实参 |
| `0x004b7ec0` | `FUN_004b7ec0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 262B |
| `0x004b7ed0` | `FUN_004b7ed0` | inferred.locality | 地址相邻于 FUN_004b8be0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b8be0 @0x004b8be0 |
| `0x004b8a70` | `FUN_004b8a70` | inferred.locality | 地址相邻于 FUN_004b8be0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b8be0 @0x004b8be0 |
| `0x004b8be0` | `FUN_004b8be0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004b8c80` | `FUN_004b8c80` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 250B |
| `0x004b8cd0` | `FUN_004b8cd0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b8d30` | `FUN_004b8d30` | inferred.locality | 地址相邻于 FUN_004b8cd0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b8cd0 @0x004b8cd0 |
| `0x004b8d90` | `FUN_004b8d90` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 396B |
| `0x004b8dd0` | `FUN_004b8dd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 300B |
| `0x004b8e10` | `FUN_004b8e10` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x004b8ee0` | `FUN_004b8ee0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 149B |
| `0x004b8f20` | `FUN_004b8f20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 352B |
| `0x004b8f70` | `FUN_004b8f70` | inferred.locality | 地址相邻于 unlock（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = unlock @0x004b8fa0 |
| `0x004b8fa0` | `unlock` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004b8fd0` | `FUN_004b8fd0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b90c0` | `FUN_004b90c0` | inferred.locality | 地址相邻于 FUN_004b8fd0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b8fd0 @0x004b8fd0 |
| `0x004b9170` | `FUN_004b9170` | inferred.locality | 地址相邻于 FUN_004b91e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b91e0 @0x004b91e0 |
| `0x004b91e0` | `FUN_004b91e0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004b92e0` | `FUN_004b92e0` | stub.forward | 单跳转发到 FUN_004b92e0 | [观察] 唯一调用，2 个实参 |
| `0x004b9310` | `length` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = length |
| `0x004b9340` | `FUN_004b9340` | inferred.locality | 地址相邻于 length（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = length @0x004b9310 |
| `0x004b9360` | `FUN_004b9360` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 240B |
| `0x004b9390` | `FUN_004b9390` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 133B |
| `0x004b93b0` | `FUN_004b93b0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b93d0` | `FUN_004b93d0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b93f0` | `FUN_004b93f0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 309B |
| `0x004b9430` | `FUN_004b9430` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b94e0` | `FUN_004b94e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b9590` | `FUN_004b9590` | stub.forward | 单跳转发到 FUN_004b9590 | [观察] 唯一调用，1 个实参 |
| `0x004b95b0` | `FUN_004b95b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b9620` | `FUN_004b9620` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b9690` | `FUN_004b9690` | std.atomic | std.atomic 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b96b0` | `FUN_004b96b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 138B |
| `0x004b96d0` | `FUN_004b96d0` | inferred.locality | 地址相邻于 FUN_004b9690（类别 std.atomic），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b9690 @0x004b9690 |
| `0x004b9740` | `FUN_004b9740` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 60B |
| `0x004b9750` | `FUN_004b9750` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 65B |
| `0x004b9760` | `FUN_004b9760` | inferred.locality | 地址相邻于 FUN_004b97e0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b97e0 @0x004b97e0 |
| `0x004b9780` | `FUN_004b9780` | inferred.locality | 地址相邻于 FUN_004b97e0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b97e0 @0x004b97e0 |
| `0x004b97b0` | `FUN_004b97b0` | inferred.locality | 地址相邻于 FUN_004b97e0（类别 std.container），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b97e0 @0x004b97e0 |
| `0x004b97e0` | `FUN_004b97e0` | std.container | std.container 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b9ad0` | `FUN_004b9ad0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004b9c70` | `FUN_004b9c70` | inferred.locality | 地址相邻于 FUN_004b9ad0（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004b9ad0 @0x004b9ad0 |
| `0x004b9cc0` | `FUN_004b9cc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 73B |
| `0x004b9cd0` | `operator_delete` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b9d0d` | `CreateToolhelp32Snapshot` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004b9d13` | `Process32FirstW` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Process32FirstW |
| `0x004b9d19` | `Process32NextW` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Process32NextW |
| `0x004b9d1f` | `uncaught_exception` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b9d25` | `_Xbad_alloc` | std.length_error | std.length_error 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b9d2b` | `_Xlength_error` | std.length_error | std.length_error 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b9d31` | `_Xout_of_range` | std.length_error | std.length_error 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b9d37` | `_Xruntime_error` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Xruntime_error |
| `0x004b9d3d` | `FUN_004b9d3d` | stub.forward | 单跳转发到 FUN_004b9d3d | [观察] 唯一调用，1 个实参 |
| `0x004b9d6e` | `FUN_004b9d6e` | inferred.locality | 地址相邻于 _Facet_Register（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = _Facet_Register @0x004b9d95 |
| `0x004b9d95` | `_Facet_Register` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b9dc1` | `classic` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b9dc7` | `global` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b9dcd` | `_Init` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b9dd3` | `_Getgloballocale` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b9dd9` | `xsgetn` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004b9ddf` | `xsputn` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004b9de5` | `_Fiopen` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Fiopen |
| `0x004b9deb` | `_Decref` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b9df1` | `_Incref` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b9df7` | `_Lock` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004b9dfd` | `_Unlock` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004b9e03` | `imbue` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004b9e09` | `setbuf` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x004b9e0f` | `showmanyc` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004b9e15` | `sync` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004b9e1b` | `uflow` | std.ios | std.ios 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004b9e21` | `__ExceptionPtrCreate` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b9e27` | `__ExceptionPtrDestroy` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b9e2d` | `__ExceptionPtrCopy` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b9e33` | `__ExceptionPtrCurrentException` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004b9e39` | `__ExceptionPtrRethrow` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004b9e3f` | `_Xbad_function_call` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Xbad_function_call |
| `0x004b9e45` | `_Query_perf_counter` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Query_perf_counter |
| `0x004b9e4b` | `_Query_perf_frequency` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Query_perf_frequency |
| `0x004b9e51` | `_Mtx_init_in_situ` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b9e57` | `_Mtx_destroy_in_situ` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b9e5d` | `_Mtx_lock` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Mtx_lock |
| `0x004b9e63` | `_Mtx_unlock` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Mtx_unlock |
| `0x004b9e69` | `_Throw_C_error` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Throw_C_error |
| `0x004b9e6f` | `_Random_device` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _Random_device |
| `0x004b9e75` | `setw` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = setw |
| `0x004b9e80` | `_com_issue_error` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _com_issue_error |
| `0x004b9ea0` | `ConvertBSTRToString` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004b9f6a` | `Catch_All@004b9f6a` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch_All@004b9f6a |
| `0x004b9fc0` | `ConvertStringToBSTR` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004ba150` | `_com_error` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004ba190` | `_com_error` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004ba220` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004ba270` | `FUN_004ba270` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004ba2a0` | `FUN_004ba2a0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004ba310` | `FUN_004ba310` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 245B |
| `0x004ba330` | `FUN_004ba330` | boost.system | boost.system 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ba3d0` | `FUN_004ba3d0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ba3e0` | `FUN_004ba3e0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004ba430` | `FUN_004ba430` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004ba4a0` | `FUN_004ba4a0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004ba4c0` | `FUN_004ba4c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ba5c0` | `FUN_004ba5c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ba6c0` | `FUN_004ba6c0` | boost.filesystem | boost.filesystem 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ba760` | `FUN_004ba760` | boost.filesystem | boost.filesystem 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ba800` | `FUN_004ba800` | inferred.locality | 地址相邻于 FUN_004ba760（类别 boost.filesystem），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ba760 @0x004ba760 |
| `0x004ba850` | `FUN_004ba850` | stub.forward | 单跳转发到 FUN_004ba850 | [观察] 唯一调用，1 个实参 |
| `0x004ba8b0` | `FUN_004ba8b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 346B |
| `0x004ba8e0` | `FUN_004ba8e0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004ba910` | `FUN_004ba910` | inferred.locality | 地址相邻于 FUN_004ba8e0（类别 boilerplate.deleting_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ba8e0 @0x004ba8e0 |
| `0x004ba950` | `FUN_004ba950` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004ba970` | `FUN_004ba970` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bab20` | `FUN_004bab20` | boost.locale | boost.locale 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bac10` | `FUN_004bac10` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bacc0` | `FUN_004bacc0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 51B |
| `0x004bacd0` | `FUN_004bacd0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 51B |
| `0x004bace0` | `FUN_004bace0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 51B |
| `0x004bacf0` | `FUN_004bacf0` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004bad90` | `FUN_004bad90` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004bae30` | `FUN_004bae30` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bb070` | `FUN_004bb070` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bb220` | `FUN_004bb220` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004bb400` | `FUN_004bb400` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bb520` | `FUN_004bb520` | inferred.locality | 地址相邻于 FUN_004bb400（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004bb400 @0x004bb400 |
| `0x004bb660` | `FUN_004bb660` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 241B |
| `0x004bb680` | `FUN_004bb680` | inferred.locality | 地址相邻于 FUN_004bb740（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004bb740 @0x004bb740 |
| `0x004bb740` | `FUN_004bb740` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bb960` | `FUN_004bb960` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bbb40` | `FUN_004bbb40` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004bbc90` | `FUN_004bbc90` | inferred.locality | 地址相邻于 FUN_004bbb40（类别 boilerplate.crt_init），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004bbb40 @0x004bbb40 |
| `0x004bbcd0` | `FUN_004bbcd0` | boost.filesystem | boost.filesystem 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bbd50` | `FUN_004bbd50` | inferred.locality | 地址相邻于 FUN_004bbcd0（类别 boost.filesystem），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004bbcd0 @0x004bbcd0 |
| `0x004bbdb0` | `FUN_004bbdb0` | boost.filesystem | boost.filesystem 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bbe80` | `FUN_004bbe80` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bbf60` | `FUN_004bbf60` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bc090` | `FUN_004bc090` | boost.filesystem | boost.filesystem 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bc1c0` | `FUN_004bc1c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004bc260` | `FUN_004bc260` | boost.filesystem | boost.filesystem 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bc2e0` | `FUN_004bc2e0` | boost.filesystem | boost.filesystem 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bc3b0` | `FUN_004bc3b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004bc5a0` | `FUN_004bc5a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 109B |
| `0x004bc5b0` | `FUN_004bc5b0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004bc6c0` | `FUN_004bc6c0` | std.locale | std.locale 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bc6d0` | `FUN_004bc6d0` | inferred.locality | 地址相邻于 FUN_004bc6c0（类别 std.locale），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004bc6c0 @0x004bc6c0 |
| `0x004bc730` | `FUN_004bc730` | inferred.locality | 地址相邻于 FUN_004bc790（类别 boost.filesystem），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004bc790 @0x004bc790 |
| `0x004bc790` | `FUN_004bc790` | boost.filesystem | boost.filesystem 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bc840` | `FUN_004bc840` | boost.filesystem | boost.filesystem 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bc9e8` | `Catch_All@004bc9e8` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bcacd` | `FUN_004bcacd` | stub.forward | 单跳转发到 FUN_004bcacd | [观察] 唯一调用，0 个实参 |
| `0x004bcaf0` | `FUN_004bcaf0` | boost.filesystem | boost.filesystem 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bcc95` | `Catch_All@004bcc95` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bcd7a` | `FUN_004bcd7a` | stub.forward | 单跳转发到 FUN_004bcd7a | [观察] 唯一调用，0 个实参 |
| `0x004bcd90` | `FUN_004bcd90` | boost.system | boost.system 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bce30` | `FUN_004bce30` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bcef0` | `FUN_004bcef0` | boost.filesystem | boost.filesystem 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bcf60` | `FUN_004bcf60` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004bcfe0` | `FUN_004bcfe0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bd0a0` | `FUN_004bd0a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bd160` | `FUN_004bd160` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004bd200` | `FUN_004bd200` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bd345` | `Catch_All@004bd345` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bd380` | `FUN_004bd380` | boost.xpressive | boost.xpressive 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004bd400` | `Catch_All@004bd400` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bd420` | `FUN_004bd420` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bd4d0` | `FUN_004bd4d0` | boost.xpressive | boost.xpressive 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004bd550` | `Catch_All@004bd550` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bd570` | `FUN_004bd570` | boost.xpressive | boost.xpressive 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bd5f0` | `Catch_All@004bd5f0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bd610` | `FUN_004bd610` | inferred.locality | 地址相邻于 Catch_All@004bd5f0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@004bd5f0 @0x004bd5f0 |
| `0x004bd740` | `FUN_004bd740` | stub.forward | 单跳转发到 FUN_004bd740 | [观察] 唯一调用，3 个实参 |
| `0x004bd780` | `FUN_004bd780` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004bd8b0` | `FUN_004bd8b0` | inferred.locality | 地址相邻于 FUN_004bd780（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004bd780 @0x004bd780 |
| `0x004bda30` | `FUN_004bda30` | inferred.locality | 地址相邻于 FUN_004bd780（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004bd780 @0x004bd780 |
| `0x004bdbb0` | `FUN_004bdbb0` | inferred.locality | 地址相邻于 Catch_All@004bdd16（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@004bdd16 @0x004bdd16 |
| `0x004bdd16` | `Catch_All@004bdd16` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bdd50` | `FUN_004bdd50` | inferred.locality | 地址相邻于 Catch_All@004bdd16（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@004bdd16 @0x004bdd16 |
| `0x004bddc0` | `FUN_004bddc0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bde40` | `FUN_004bde40` | inferred.locality | 地址相邻于 FUN_004bddc0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004bddc0 @0x004bddc0 |
| `0x004bdeb0` | `FUN_004bdeb0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004bdf30` | `FUN_004bdf30` | stub.forward | 单跳转发到 FUN_004bdf30 | [观察] 唯一调用，2 个实参 |
| `0x004bdf80` | `FUN_004bdf80` | stub.forward | 单跳转发到 FUN_004bdf80 | [观察] 唯一调用，2 个实参 |
| `0x004bdfd0` | `FUN_004bdfd0` | inferred.locality | 地址相邻于 FUN_004bdeb0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004bdeb0 @0x004bdeb0 |
| `0x004be050` | `FUN_004be050` | inferred.locality | 地址相邻于 FUN_004be0c0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004be0c0 @0x004be0c0 |
| `0x004be0a0` | `FUN_004be0a0` | inferred.locality | 地址相邻于 FUN_004be0c0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004be0c0 @0x004be0c0 |
| `0x004be0c0` | `FUN_004be0c0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004be170` | `FUN_004be170` | stub.forward | 单跳转发到 FUN_004be170 | [观察] 唯一调用，2 个实参 |
| `0x004be1b0` | `FUN_004be1b0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004be240` | `FUN_004be240` | stub.forward | 单跳转发到 FUN_004be240 | [观察] 唯一调用，2 个实参 |
| `0x004be2a0` | `FUN_004be2a0` | stub.forward | 单跳转发到 FUN_004be2a0 | [观察] 唯一调用，4 个实参 |
| `0x004be370` | `FUN_004be370` | stub.forward | 单跳转发到 FUN_004be370 | [观察] 唯一调用，3 个实参 |
| `0x004be3a0` | `FUN_004be3a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004be570` | `FUN_004be570` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 372B |
| `0x004be5d0` | `FUN_004be5d0` | inferred.locality | 地址相邻于 FUN_004be6e0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004be6e0 @0x004be6e0 |
| `0x004be6e0` | `FUN_004be6e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004be7b0` | `FUN_004be7b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004becb0` | `FUN_004becb0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bf220` | `FUN_004bf220` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bf240` | `FUN_004bf240` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bf260` | `FUN_004bf260` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bf280` | `FUN_004bf280` | inferred.locality | 地址相邻于 FUN_004bf260（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004bf260 @0x004bf260 |
| `0x004bf350` | `FUN_004bf350` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004bf490` | `FUN_004bf490` | inferred.locality | 地址相邻于 FUN_004bf350（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004bf350 @0x004bf350 |
| `0x004bf5b0` | `FUN_004bf5b0` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |

#### 段 `0x004c0000`–`0x004cffff` — 155 个函数

| 地址 | 名称 | 类别 | 职责 | 证据 |
|---|---|---|---|---|
| `0x004c0240` | `FUN_004c0240` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c02f0` | `FUN_004c02f0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c03a0` | `FUN_004c03a0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c0460` | `FUN_004c0460` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c0510` | `FUN_004c0510` | inferred.locality | 地址相邻于 FUN_004c0460（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c0460 @0x004c0460 |
| `0x004c0560` | `FUN_004c0560` | inferred.locality | 地址相邻于 FUN_004c0460（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c0460 @0x004c0460 |
| `0x004c05b0` | `FUN_004c05b0` | inferred.locality | 地址相邻于 FUN_004c0460（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c0460 @0x004c0460 |
| `0x004c0600` | `FUN_004c0600` | inferred.locality | 地址相邻于 FUN_004c0730（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c0730 @0x004c0730 |
| `0x004c0650` | `FUN_004c0650` | inferred.locality | 地址相邻于 FUN_004c0730（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c0730 @0x004c0730 |
| `0x004c06c0` | `FUN_004c06c0` | inferred.locality | 地址相邻于 FUN_004c0730（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c0730 @0x004c0730 |
| `0x004c0730` | `FUN_004c0730` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c0760` | `FUN_004c0760` | inferred.locality | 地址相邻于 FUN_004c0730（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c0730 @0x004c0730 |
| `0x004c07e0` | `FUN_004c07e0` | inferred.locality | 地址相邻于 FUN_004c0730（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c0730 @0x004c0730 |
| `0x004c0860` | `FUN_004c0860` | inferred.locality | 地址相邻于 FUN_004c0730（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c0730 @0x004c0730 |
| `0x004c0910` | `FUN_004c0910` | inferred.locality | 地址相邻于 FUN_004c09f0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c09f0 @0x004c09f0 |
| `0x004c0960` | `FUN_004c0960` | inferred.locality | 地址相邻于 FUN_004c09f0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c09f0 @0x004c09f0 |
| `0x004c09b0` | `FUN_004c09b0` | inferred.locality | 地址相邻于 FUN_004c09f0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c09f0 @0x004c09f0 |
| `0x004c09f0` | `FUN_004c09f0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c0ae0` | `FUN_004c0ae0` | inferred.locality | 地址相邻于 FUN_004c09f0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c09f0 @0x004c09f0 |
| `0x004c0af0` | `FUN_004c0af0` | inferred.locality | 地址相邻于 FUN_004c09f0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c09f0 @0x004c09f0 |
| `0x004c0b80` | `FUN_004c0b80` | inferred.locality | 地址相邻于 FUN_004c0c60（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c0c60 @0x004c0c60 |
| `0x004c0bf0` | `FUN_004c0bf0` | inferred.locality | 地址相邻于 FUN_004c0c60（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c0c60 @0x004c0c60 |
| `0x004c0c60` | `FUN_004c0c60` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c0ce0` | `FUN_004c0ce0` | stub.forward | 单跳转发到 FUN_004c0ce0 | [观察] 唯一调用，1 个实参 |
| `0x004c0cf0` | `FUN_004c0cf0` | stub.forward | 单跳转发到 FUN_004c0cf0 | [观察] 唯一调用，1 个实参 |
| `0x004c0d00` | `FUN_004c0d00` | inferred.locality | 地址相邻于 FUN_004c0c60（类别 boost.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c0c60 @0x004c0c60 |
| `0x004c0d50` | `FUN_004c0d50` | inferred.locality | 地址相邻于 operator++（类别 std.iterator），推断同属该模块 | [推断] 最近已分类邻居 = operator++ @0x004c0e80 |
| `0x004c0db0` | `FUN_004c0db0` | inferred.locality | 地址相邻于 operator++（类别 std.iterator），推断同属该模块 | [推断] 最近已分类邻居 = operator++ @0x004c0e80 |
| `0x004c0e20` | `FUN_004c0e20` | inferred.locality | 地址相邻于 operator++（类别 std.iterator），推断同属该模块 | [推断] 最近已分类邻居 = operator++ @0x004c0e80 |
| `0x004c0e80` | `operator++` | std.iterator | std.iterator 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x004c0ed3` | `FUN_004c0ed3` | inferred.locality | 地址相邻于 operator++（类别 std.iterator），推断同属该模块 | [推断] 最近已分类邻居 = operator++ @0x004c0e80 |
| `0x004c0edb` | `FUN_004c0edb` | inferred.locality | 地址相邻于 FUN_004c0ef0（类别 boilerplate.deleting_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c0ef0 @0x004c0ef0 |
| `0x004c0ef0` | `FUN_004c0ef0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004c0f20` | `FUN_004c0f20` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004c0fc0` | `FUN_004c0fc0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c1040` | `FUN_004c1040` | std.iterator | std.iterator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c12f0` | `FUN_004c12f0` | stub.forward | 单跳转发到 FUN_004c12f0 | [观察] 唯一调用，3 个实参 |
| `0x004c1500` | `FUN_004c1500` | stub.forward | 单跳转发到 FUN_004c1500 | [观察] 唯一调用，1 个实参 |
| `0x004c1550` | `FUN_004c1550` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 342B |
| `0x004c1570` | `FUN_004c1570` | inferred.locality | 地址相邻于 Catch_All@004c1600（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@004c1600 @0x004c1600 |
| `0x004c1600` | `Catch_All@004c1600` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c1620` | `FUN_004c1620` | stub.forward | 单跳转发到 FUN_004c1620 | [观察] 唯一调用，1 个实参 |
| `0x004c1680` | `FUN_004c1680` | std.length_error | std.length_error 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c1690` | `FUN_004c1690` | stub.forward | 单跳转发到 FUN_004c1690 | [观察] 唯一调用，3 个实参 |
| `0x004c16c0` | `FUN_004c16c0` | inferred.locality | 地址相邻于 FUN_004c1680（类别 std.length_error），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c1680 @0x004c1680 |
| `0x004c1750` | `FUN_004c1750` | stub.forward | 单跳转发到 FUN_004c1750 | [观察] 唯一调用，3 个实参 |
| `0x004c1790` | `FUN_004c1790` | inferred.locality | 地址相邻于 FUN_004c1820（类别 std.length_error），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c1820 @0x004c1820 |
| `0x004c1820` | `FUN_004c1820` | std.length_error | std.length_error 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c1830` | `FUN_004c1830` | std.length_error | std.length_error 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c1840` | `FUN_004c1840` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004c1e40` | `FUN_004c1e40` | stub.forward | 单跳转发到 FUN_004c1e40 | [观察] 唯一调用，1 个实参 |
| `0x004c1e60` | `FUN_004c1e60` | inferred.locality | 地址相邻于 FUN_004c1840（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c1840 @0x004c1840 |
| `0x004c1ec0` | `FUN_004c1ec0` | inferred.locality | 地址相邻于 FUN_004c1840（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c1840 @0x004c1840 |
| `0x004c1f20` | `FUN_004c1f20` | inferred.locality | 地址相邻于 FUN_004c2010（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c2010 @0x004c2010 |
| `0x004c1ff0` | `FUN_004c1ff0` | inferred.locality | 地址相邻于 FUN_004c2010（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c2010 @0x004c2010 |
| `0x004c2010` | `FUN_004c2010` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x004c2730` | `FUN_004c2730` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004c32f0` | `FUN_004c32f0` | inferred.locality | 地址相邻于 FUN_004c2730（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c2730 @0x004c2730 |
| `0x004c3380` | `FUN_004c3380` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004c33c0` | `FUN_004c33c0` | inferred.locality | 地址相邻于 FUN_004c3380（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c3380 @0x004c3380 |
| `0x004c34e0` | `FUN_004c34e0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 314B |
| `0x004c3500` | `FUN_004c3500` | inferred.locality | 地址相邻于 FUN_004c36c0（类别 boost.math），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c36c0 @0x004c36c0 |
| `0x004c3630` | `FUN_004c3630` | inferred.locality | 地址相邻于 FUN_004c36c0（类别 boost.math），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c36c0 @0x004c36c0 |
| `0x004c36c0` | `FUN_004c36c0` | boost.math | boost.math 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c3900` | `FUN_004c3900` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c4030` | `FUN_004c4030` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c45f0` | `FUN_004c45f0` | inferred.locality | 地址相邻于 FUN_004c4030（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c4030 @0x004c4030 |
| `0x004c4660` | `FUN_004c4660` | inferred.locality | 地址相邻于 FUN_004c4030（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c4030 @0x004c4030 |
| `0x004c46e0` | `FUN_004c46e0` | inferred.locality | 地址相邻于 FUN_004c4030（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c4030 @0x004c4030 |
| `0x004c4750` | `FUN_004c4750` | inferred.locality | 地址相邻于 FUN_004c4030（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c4030 @0x004c4030 |
| `0x004c47d0` | `FUN_004c47d0` | inferred.locality | 地址相邻于 FUN_004c4850（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c4850 @0x004c4850 |
| `0x004c4820` | `FUN_004c4820` | inferred.locality | 地址相邻于 FUN_004c4850（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c4850 @0x004c4850 |
| `0x004c4840` | `FUN_004c4840` | inferred.locality | 地址相邻于 FUN_004c4850（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c4850 @0x004c4850 |
| `0x004c4850` | `FUN_004c4850` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c4c60` | `FUN_004c4c60` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004c51c0` | `FUN_004c51c0` | std.iterator | std.iterator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c5350` | `FUN_004c5350` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004c54e0` | `FUN_004c54e0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c5530` | `FUN_004c5530` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c55c0` | `FUN_004c55c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c55f0` | `FUN_004c55f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c5820` | `FUN_004c5820` | inferred.locality | 地址相邻于 FUN_004c55f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c55f0 @0x004c55f0 |
| `0x004c5b00` | `FUN_004c5b00` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004c5ed0` | `FUN_004c5ed0` | stub.forward | 单跳转发到 FUN_004c5ed0 | [观察] 唯一调用，1 个实参 |
| `0x004c5ef0` | `FUN_004c5ef0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 51B |
| `0x004c5f00` | `FUN_004c5f00` | stub.forward | 单跳转发到 FUN_004c5f00 | [观察] 唯一调用，1 个实参 |
| `0x004c5f50` | `FUN_004c5f50` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004c61a0` | `FUN_004c61a0` | stub.forward | 单跳转发到 FUN_004c61a0 | [观察] 唯一调用，1 个实参 |
| `0x004c6220` | `FUN_004c6220` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004c63b0` | `FUN_004c63b0` | inferred.locality | 地址相邻于 FUN_004c6220（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c6220 @0x004c6220 |
| `0x004c6660` | `FUN_004c6660` | inferred.locality | 地址相邻于 FUN_004c6220（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c6220 @0x004c6220 |
| `0x004c66e0` | `FUN_004c66e0` | inferred.locality | 地址相邻于 FUN_004c6770（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c6770 @0x004c6770 |
| `0x004c6770` | `FUN_004c6770` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c68a0` | `FUN_004c68a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c6a90` | `FUN_004c6a90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c6e10` | `thunk_FUN_004c79c0` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = thunk_FUN_004c79c0 |
| `0x004c6e50` | `FUN_004c6e50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004c6fe0` | `FUN_004c6fe0` | inferred.locality | 地址相邻于 FUN_004c6e50（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c6e50 @0x004c6e50 |
| `0x004c7040` | `FUN_004c7040` | inferred.locality | 地址相邻于 FUN_004c6e50（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c6e50 @0x004c6e50 |
| `0x004c7200` | `FUN_004c7200` | inferred.locality | 地址相邻于 FUN_004c7550（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c7550 @0x004c7550 |
| `0x004c73c0` | `FUN_004c73c0` | inferred.locality | 地址相邻于 FUN_004c7550（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c7550 @0x004c7550 |
| `0x004c7550` | `FUN_004c7550` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c7700` | `FUN_004c7700` | inferred.locality | 地址相邻于 FUN_004c7550（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c7550 @0x004c7550 |
| `0x004c78d0` | `FUN_004c78d0` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c79c0` | `FUN_004c79c0` | inferred.locality | 地址相邻于 FUN_004c78d0（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c78d0 @0x004c78d0 |
| `0x004c7b74` | `Catch_All@004c7b74` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c7ba0` | `FUN_004c7ba0` | inferred.locality | 地址相邻于 Catch_All@004c7b74（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@004c7b74 @0x004c7b74 |
| `0x004c7c50` | `FUN_004c7c50` | inferred.locality | 地址相邻于 Catch_All@004c7b74（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@004c7b74 @0x004c7b74 |
| `0x004c7eb0` | `FUN_004c7eb0` | inferred.locality | 地址相邻于 FUN_004c7f50（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c7f50 @0x004c7f50 |
| `0x004c7f50` | `FUN_004c7f50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c8420` | `FUN_004c8420` | inferred.locality | 地址相邻于 FUN_004c7f50（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c7f50 @0x004c7f50 |
| `0x004c8670` | `FUN_004c8670` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c87e9` | `Catch_All@004c87e9` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c8874` | `Catch_All@004c8874` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c8950` | `FUN_004c8950` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c89c0` | `FUN_004c89c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004c8a40` | `FUN_004c8a40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004c8c50` | `FUN_004c8c50` | inferred.locality | 地址相邻于 FUN_004c8a40（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c8a40 @0x004c8a40 |
| `0x004c8cc0` | `FUN_004c8cc0` | inferred.locality | 地址相邻于 FUN_004c8a40（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c8a40 @0x004c8a40 |
| `0x004c8d20` | `FUN_004c8d20` | inferred.locality | 地址相邻于 FUN_004c8f90（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c8f90 @0x004c8f90 |
| `0x004c8d80` | `FUN_004c8d80` | inferred.locality | 地址相邻于 FUN_004c8f90（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004c8f90 @0x004c8f90 |
| `0x004c8f90` | `FUN_004c8f90` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c92e0` | `FUN_004c92e0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004c94a0` | `FUN_004c94a0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004c95f0` | `FUN_004c95f0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004c9830` | `FUN_004c9830` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004c9970` | `FUN_004c9970` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004ca020` | `FUN_004ca020` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ca640` | `FUN_004ca640` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x004cb040` | `FUN_004cb040` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×14 |
| `0x004cb5d0` | `FUN_004cb5d0` | inferred.locality | 地址相邻于 FUN_004cb040（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004cb040 @0x004cb040 |
| `0x004cb620` | `FUN_004cb620` | inferred.locality | 地址相邻于 FUN_004cb6c0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004cb6c0 @0x004cb6c0 |
| `0x004cb6c0` | `FUN_004cb6c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004cb940` | `FUN_004cb940` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004cbb60` | `FUN_004cbb60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×14 |
| `0x004cd360` | `FUN_004cd360` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004cd950` | `FUN_004cd950` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004cdf00` | `FUN_004cdf00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×10 |
| `0x004ce730` | `FUN_004ce730` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004cea40` | `FUN_004cea40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004cec30` | `FUN_004cec30` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ceca0` | `FUN_004ceca0` | inferred.locality | 地址相邻于 FUN_004cec30（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004cec30 @0x004cec30 |
| `0x004cecd0` | `FUN_004cecd0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ced50` | `FUN_004ced50` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004cee20` | `FUN_004cee20` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004cef10` | `FUN_004cef10` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004cef90` | `FUN_004cef90` | boost.xpressive | boost.xpressive 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004cefe0` | `FUN_004cefe0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004cf000` | `FUN_004cf000` | inferred.locality | 地址相邻于 FUN_004cefe0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004cefe0 @0x004cefe0 |
| `0x004cf0a0` | `FUN_004cf0a0` | stub.forward | 单跳转发到 FUN_004cf0a0 | [观察] 唯一调用，1 个实参 |
| `0x004cf180` | `FUN_004cf180` | inferred.locality | 地址相邻于 FUN_004cefe0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004cefe0 @0x004cefe0 |
| `0x004cf230` | `FUN_004cf230` | inferred.locality | 地址相邻于 FUN_004cf440（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004cf440 @0x004cf440 |
| `0x004cf2f0` | `FUN_004cf2f0` | inferred.locality | 地址相邻于 FUN_004cf440（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004cf440 @0x004cf440 |
| `0x004cf440` | `FUN_004cf440` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004cf710` | `FUN_004cf710` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×10 |

#### 段 `0x004d0000`–`0x004dffff` — 761 个函数

| 地址 | 名称 | 类别 | 职责 | 证据 |
|---|---|---|---|---|
| `0x004d0110` | `FUN_004d0110` | stub.forward | 单跳转发到 FUN_004d0110 | [观察] 唯一调用，1 个实参 |
| `0x004d0180` | `FUN_004d0180` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004d04f0` | `FUN_004d04f0` | inferred.locality | 地址相邻于 FUN_004d0180（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d0180 @0x004d0180 |
| `0x004d0560` | `FUN_004d0560` | inferred.locality | 地址相邻于 FUN_004d0890（类别 std.concurrency），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d0890 @0x004d0890 |
| `0x004d0890` | `FUN_004d0890` | std.concurrency | std.concurrency 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d0aa0` | `FUN_004d0aa0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 189B |
| `0x004d0d10` | `FUN_004d0d10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 355B |
| `0x004d0d50` | `FUN_004d0d50` | inferred.locality | 地址相邻于 FUN_004d0e20（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d0e20 @0x004d0e20 |
| `0x004d0db0` | `FUN_004d0db0` | stub.forward | 单跳转发到 FUN_004d0db0 | [观察] 唯一调用，2 个实参 |
| `0x004d0e20` | `FUN_004d0e20` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d0e40` | `FUN_004d0e40` | boost.xpressive | boost.xpressive 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004d0f10` | `FUN_004d0f10` | boost.xpressive | boost.xpressive 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004d0fd0` | `FUN_004d0fd0` | boost.xpressive | boost.xpressive 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d1050` | `FUN_004d1050` | boost.xpressive | boost.xpressive 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d10e0` | `FUN_004d10e0` | boost.exception | boost.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d1160` | `FUN_004d1160` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004d11aa` | `FUN_004d11aa` | inferred.locality | 地址相邻于 FUN_004d1160（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d1160 @0x004d1160 |
| `0x004d11b2` | `FUN_004d11b2` | inferred.locality | 地址相邻于 FUN_004d11c0（类别 boilerplate.deleting_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d11c0 @0x004d11c0 |
| `0x004d11c0` | `FUN_004d11c0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004d1260` | `FUN_004d1260` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004d12d0` | `FUN_004d12d0` | inferred.locality | 地址相邻于 FUN_004d1260（类别 boilerplate.deleting_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d1260 @0x004d1260 |
| `0x004d1360` | `FUN_004d1360` | inferred.locality | 地址相邻于 FUN_004d13b0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d13b0 @0x004d13b0 |
| `0x004d13b0` | `FUN_004d13b0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d13f0` | `FUN_004d13f0` | inferred.locality | 地址相邻于 FUN_004d13b0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d13b0 @0x004d13b0 |
| `0x004d1400` | `FUN_004d1400` | inferred.locality | 地址相邻于 FUN_004d1410（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d1410 @0x004d1410 |
| `0x004d1410` | `FUN_004d1410` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d1430` | `FUN_004d1430` | inferred.locality | 地址相邻于 FUN_004d1410（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d1410 @0x004d1410 |
| `0x004d1490` | `FUN_004d1490` | inferred.locality | 地址相邻于 FUN_004d1410（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d1410 @0x004d1410 |
| `0x004d1520` | `FUN_004d1520` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 231B |
| `0x004d1540` | `FUN_004d1540` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004d17d0` | `FUN_004d17d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004d1910` | `FUN_004d1910` | inferred.locality | 地址相邻于 FUN_004d17d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d17d0 @0x004d17d0 |
| `0x004d1960` | `FUN_004d1960` | inferred.locality | 地址相邻于 FUN_004d17d0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d17d0 @0x004d17d0 |
| `0x004d1980` | `FUN_004d1980` | inferred.locality | 地址相邻于 Catch_All@004d1a06（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@004d1a06 @0x004d1a06 |
| `0x004d1a06` | `Catch_All@004d1a06` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d1a20` | `FUN_004d1a20` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004d1a50` | `FUN_004d1a50` | stub.forward | 单跳转发到 FUN_004d1a50 | [观察] 唯一调用，1 个实参 |
| `0x004d1aa0` | `FUN_004d1aa0` | stub.forward | 单跳转发到 FUN_004d1aa0 | [观察] 唯一调用，1 个实参 |
| `0x004d1b10` | `FUN_004d1b10` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 375B |
| `0x004d1b60` | `FUN_004d1b60` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 75B |
| `0x004d1b70` | `FUN_004d1b70` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004d2450` | `FUN_004d2450` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d24f0` | `FUN_004d24f0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004d2530` | `GetUserDefaultLCID` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = GetUserDefaultLCID |
| `0x004d2540` | `FUN_004d2540` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d26b0` | `FUN_004d26b0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004d2760` | `FUN_004d2760` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004d27cd` | `Ordinal_151` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Ordinal_151 |
| `0x004d27d3` | `inet_ntop` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = inet_ntop |
| `0x004d27e0` | `FUN_004d27e0` | inferred.locality | 地址相邻于 inet_ntop（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = inet_ntop @0x004d27d3 |
| `0x004d2890` | `FUN_004d2890` | inferred.locality | 地址相邻于 inet_ntop（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = inet_ntop @0x004d27d3 |
| `0x004d2970` | `FUN_004d2970` | inferred.locality | 地址相邻于 Catch_All@004d2a0f（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@004d2a0f @0x004d2a0f |
| `0x004d2a0f` | `Catch_All@004d2a0f` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d2a40` | `FUN_004d2a40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d2ab0` | `FUN_004d2ab0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×17 |
| `0x004d2bd0` | `FUN_004d2bd0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d2c40` | `FUN_004d2c40` | std.length_error | std.length_error 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d2e70` | `FUN_004d2e70` | std.iterator | std.iterator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d309e` | `Catch_All@004d309e` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d30c0` | `FUN_004d30c0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d31f7` | `Catch_All@004d31f7` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d3210` | `_Uninitialized_move<std::basic_string<` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×18 |
| `0x004d3280` | `FUN_004d3280` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 137B |
| `0x004d3290` | `FUN_004d3290` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d3310` | `FUN_004d3310` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d3390` | `FUN_004d3390` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d3400` | `FUN_004d3400` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d3480` | `FUN_004d3480` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d34f0` | `FUN_004d34f0` | inferred.locality | 地址相邻于 FUN_004d3480（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d3480 @0x004d3480 |
| `0x004d3740` | `FUN_004d3740` | inferred.locality | 地址相邻于 FUN_004d3480（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d3480 @0x004d3480 |
| `0x004d3780` | `FUN_004d3780` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 387B |
| `0x004d37b0` | `FUN_004d37b0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 293B |
| `0x004d37e0` | `FUN_004d37e0` | inferred.locality | 地址相邻于 FUN_004d3480（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d3480 @0x004d3480 |
| `0x004d3820` | `FUN_004d3820` | inferred.locality | 地址相邻于 FUN_004d3480（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d3480 @0x004d3480 |
| `0x004d3910` | `FUN_004d3910` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 356B |
| `0x004d3940` | `FUN_004d3940` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 356B |
| `0x004d3970` | `FUN_004d3970` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 307B |
| `0x004d3990` | `FUN_004d3990` | inferred.locality | 地址相邻于 FUN_004d39e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d39e0 @0x004d39e0 |
| `0x004d39b0` | `FUN_004d39b0` | inferred.locality | 地址相邻于 FUN_004d39e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d39e0 @0x004d39e0 |
| `0x004d39e0` | `FUN_004d39e0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d3a10` | `FUN_004d3a10` | inferred.locality | 地址相邻于 FUN_004d39e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d39e0 @0x004d39e0 |
| `0x004d3a90` | `FUN_004d3a90` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d3ac0` | `FUN_004d3ac0` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004d3b40` | `FUN_004d3b40` | inferred.locality | 地址相邻于 FUN_004d3ac0（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d3ac0 @0x004d3ac0 |
| `0x004d3bf0` | `FUN_004d3bf0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d3cb0` | `FUN_004d3cb0` | inferred.locality | 地址相邻于 FUN_004d3bf0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d3bf0 @0x004d3bf0 |
| `0x004d3d30` | `FUN_004d3d30` | inferred.locality | 地址相邻于 FUN_004d3bf0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d3bf0 @0x004d3bf0 |
| `0x004d3dd0` | `FUN_004d3dd0` | inferred.locality | 地址相邻于 FUN_004d3e00（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d3e00 @0x004d3e00 |
| `0x004d3e00` | `FUN_004d3e00` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d3ea0` | `FUN_004d3ea0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d4090` | `FUN_004d4090` | inferred.locality | 地址相邻于 FUN_004d3ea0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d3ea0 @0x004d3ea0 |
| `0x004d40c0` | `FUN_004d40c0` | inferred.locality | 地址相邻于 FUN_004d4100（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d4100 @0x004d4100 |
| `0x004d4100` | `FUN_004d4100` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d41a0` | `FUN_004d41a0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d4270` | `FUN_004d4270` | stub.forward | 单跳转发到 FUN_004d4270 | [观察] 唯一调用，1 个实参 |
| `0x004d4300` | `FUN_004d4300` | stub.forward | 单跳转发到 FUN_004d4300 | [观察] 唯一调用，1 个实参 |
| `0x004d43a0` | `FUN_004d43a0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004d43d0` | `FUN_004d43d0` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004d4400` | `FUN_004d4400` | inferred.locality | 地址相邻于 FUN_004d43d0（类别 boilerplate.deleting_dtor），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d43d0 @0x004d43d0 |
| `0x004d4450` | `FUN_004d4450` | inferred.locality | 地址相邻于 FUN_004d44e0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d44e0 @0x004d44e0 |
| `0x004d44e0` | `FUN_004d44e0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d4520` | `FUN_004d4520` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 110B |
| `0x004d4530` | `FUN_004d4530` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×8 |
| `0x004d4580` | `FUN_004d4580` | std.length_error | std.length_error 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d4590` | `FUN_004d4590` | inferred.locality | 地址相邻于 FUN_004d4580（类别 std.length_error），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d4580 @0x004d4580 |
| `0x004d4600` | `FUN_004d4600` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d46e0` | `FUN_004d46e0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d47f0` | `FUN_004d47f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d49d0` | `FUN_004d49d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d4b70` | `FUN_004d4b70` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d4d10` | `FUN_004d4d10` | stub.forward | 单跳转发到 FUN_004d4d10 | [观察] 唯一调用，4 个实参 |
| `0x004d4d50` | `FUN_004d4d50` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d4e40` | `FUN_004d4e40` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d4ee0` | `FUN_004d4ee0` | inferred.locality | 地址相邻于 FUN_004d4e40（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d4e40 @0x004d4e40 |
| `0x004d4f60` | `FUN_004d4f60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d5030` | `FUN_004d5030` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×6 |
| `0x004d50b0` | `FUN_004d50b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d52c0` | `FUN_004d52c0` | inferred.locality | 地址相邻于 FUN_004d50b0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d50b0 @0x004d50b0 |
| `0x004d5320` | `FUN_004d5320` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 346B |
| `0x004d5340` | `FUN_004d5340` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 130B |
| `0x004d5350` | `FUN_004d5350` | inferred.locality | 地址相邻于 FUN_004d50b0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d50b0 @0x004d50b0 |
| `0x004d53b0` | `FUN_004d53b0` | inferred.locality | 地址相邻于 FUN_004d54d0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d54d0 @0x004d54d0 |
| `0x004d5430` | `FUN_004d5430` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 334B |
| `0x004d5460` | `FUN_004d5460` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 128B |
| `0x004d5470` | `FUN_004d5470` | inferred.locality | 地址相邻于 FUN_004d54d0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d54d0 @0x004d54d0 |
| `0x004d54d0` | `FUN_004d54d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d56f0` | `FUN_004d56f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d57e0` | `FUN_004d57e0` | inferred.locality | 地址相邻于 FUN_004d56f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d56f0 @0x004d56f0 |
| `0x004d5800` | `FUN_004d5800` | inferred.locality | 地址相邻于 FUN_004d56f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d56f0 @0x004d56f0 |
| `0x004d58a0` | `FUN_004d58a0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 396B |
| `0x004d5910` | `FUN_004d5910` | stub.forward | 单跳转发到 FUN_004d5910 | [观察] 唯一调用，1 个实参 |
| `0x004d5960` | `FUN_004d5960` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d5990` | `FUN_004d5990` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d59c0` | `FUN_004d59c0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d5a40` | `FUN_004d5a40` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 110B |
| `0x004d5a50` | `FUN_004d5a50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 196B |
| `0x004d5a60` | `FUN_004d5a60` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004d5bd0` | `FUN_004d5bd0` | inferred.locality | 地址相邻于 FUN_004d5a60（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d5a60 @0x004d5a60 |
| `0x004d5ce0` | `FUN_004d5ce0` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d5d18` | `FUN_004d5d18` | inferred.locality | 地址相邻于 FUN_004d5ce0（类别 std.allocator），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d5ce0 @0x004d5ce0 |
| `0x004d5d20` | `FUN_004d5d20` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d5d80` | `FUN_004d5d80` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004d5f20` | `FUN_004d5f20` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×5 |
| `0x004d60c0` | `FUN_004d60c0` | std.length_error | std.length_error 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d60d0` | `FUN_004d60d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d6230` | `FUN_004d6230` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×33 |
| `0x004d6450` | `FUN_004d6450` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 318B |
| `0x004d6480` | `FUN_004d6480` | stub.forward | 单跳转发到 FUN_004d6480 | [观察] 唯一调用，1 个实参 |
| `0x004d64d0` | `FUN_004d64d0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d67b0` | `FUN_004d67b0` | inferred.locality | 地址相邻于 FUN_004d64d0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d64d0 @0x004d64d0 |
| `0x004d6a40` | `FUN_004d6a40` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×23 |
| `0x004d6df0` | `FUN_004d6df0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004d6f90` | `FUN_004d6f90` | inferred.locality | 地址相邻于 FUN_004d6df0（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d6df0 @0x004d6df0 |
| `0x004d6fe0` | `FUN_004d6fe0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004d7080` | `FUN_004d7080` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d7210` | `FUN_004d7210` | inferred.locality | 地址相邻于 FUN_004d7080（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d7080 @0x004d7080 |
| `0x004d72a0` | `FUN_004d72a0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d74c0` | `FUN_004d74c0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004d7670` | `FUN_004d7670` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x004d7a00` | `FUN_004d7a00` | inferred.locality | 地址相邻于 FUN_004d7670（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d7670 @0x004d7670 |
| `0x004d7d60` | `FUN_004d7d60` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d80b0` | `FUN_004d80b0` | inferred.locality | 地址相邻于 FUN_004d7d60（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d7d60 @0x004d7d60 |
| `0x004d8200` | `FUN_004d8200` | inferred.locality | 地址相邻于 FUN_004d7d60（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d7d60 @0x004d7d60 |
| `0x004d8310` | `FUN_004d8310` | inferred.locality | 地址相邻于 FUN_004d86f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d86f0 @0x004d86f0 |
| `0x004d86c0` | `FUN_004d86c0` | inferred.locality | 地址相邻于 FUN_004d86f0（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d86f0 @0x004d86f0 |
| `0x004d86f0` | `FUN_004d86f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d8822` | `Catch_All@004d8822` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d8850` | `FUN_004d8850` | stub.forward | 单跳转发到 FUN_004d8850 | [观察] 唯一调用，1 个实参 |
| `0x004d88b0` | `FUN_004d88b0` | stub.forward | 单跳转发到 FUN_004d88b0 | [观察] 唯一调用，1 个实参 |
| `0x004d88c0` | `scalar_deleting_destructor'` | boilerplate.scalar_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004d88f0` | `FUN_004d88f0` | inferred.locality | 地址相邻于 `scalar_deleting_destructor'（类别 boilerplate.scalar_dtor），推 | [推断] 最近已分类邻居 = `scalar_deleting_destructor' @0x004d88c0 |
| `0x004d8910` | `deallocate` | std.allocator | std.allocator 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d8950` | `FUN_004d8950` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004d8a00` | `FUN_004d8a00` | inferred.locality | 地址相邻于 FUN_004d8950（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d8950 @0x004d8950 |
| `0x004d8b80` | `FUN_004d8b80` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004d8be0` | `FUN_004d8be0` | inferred.locality | 地址相邻于 FUN_004d8b80（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004d8b80 @0x004d8b80 |
| `0x004d8ca0` | `FUN_004d8ca0` | stub.forward | 单跳转发到 FUN_004d8ca0 | [观察] 唯一调用，1 个实参 |
| `0x004d8cb0` | `FUN_004d8cb0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×36 |
| `0x004d9180` | `FUN_004d9180` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×50 |
| `0x004d9660` | `FUN_004d9660` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004d9780` | `FUN_004d9780` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004d9850` | `FUN_004d9850` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004d98d0` | `FUN_004d98d0` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×4 |
| `0x004d9920` | `FUN_004d9920` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004d9990` | `FUN_004d9990` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d9ca0` | `FUN_004d9ca0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004d9e80` | `FUN_004d9e80` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×15 |
| `0x004da020` | `FUN_004da020` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×7 |
| `0x004da390` | `FUN_004da390` | std.string | std.string 组件实现 | [观察] 命名空间/类型名命中 ×11 |
| `0x004da400` | `FUN_004da400` | inferred.locality | 地址相邻于 FUN_004da390（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004da390 @0x004da390 |
| `0x004da4a0` | `FUN_004da4a0` | inferred.locality | 地址相邻于 FUN_004da390（类别 std.string），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004da390 @0x004da390 |
| `0x004da4f0` | `FUN_004da4f0` | inferred.locality | 地址相邻于 FUN_004da540（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004da540 @0x004da540 |
| `0x004da540` | `FUN_004da540` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004da880` | `FUN_004da880` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 106B |
| `0x004da890` | `FUN_004da890` | inferred.locality | 地址相邻于 FUN_004da8b0（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004da8b0 @0x004da8b0 |
| `0x004da8b0` | `FUN_004da8b0` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004daaa7` | `Catch_All@004daaa7` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004daae0` | `FUN_004daae0` | inferred.locality | 地址相邻于 Catch_All@004daaa7（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = Catch_All@004daaa7 @0x004daaa7 |
| `0x004dab50` | `FUN_004dab50` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 217B |
| `0x004dab70` | `FUN_004dab70` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 397B |
| `0x004dabb0` | `FUN_004dabb0` | inferred.locality | 地址相邻于 FUN_004dac50（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004dac50 @0x004dac50 |
| `0x004dac50` | `FUN_004dac50` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004db0c0` | `FUN_004db0c0` | inferred.locality | 地址相邻于 FUN_004dac50（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004dac50 @0x004dac50 |
| `0x004db1f0` | `FUN_004db1f0` | inferred.locality | 地址相邻于 FUN_004dac50（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004dac50 @0x004dac50 |
| `0x004db270` | `FUN_004db270` | inferred.locality | 地址相邻于 FUN_004dac50（类别 std.exception），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004dac50 @0x004dac50 |
| `0x004db420` | `FUN_004db420` | inferred.locality | 地址相邻于 guard_check_icall（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = guard_check_icall @0x004db700 |
| `0x004db530` | `FUN_004db530` | inferred.locality | 地址相邻于 guard_check_icall（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = guard_check_icall @0x004db700 |
| `0x004db630` | `FUN_004db630` | inferred.locality | 地址相邻于 guard_check_icall（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = guard_check_icall @0x004db700 |
| `0x004db700` | `guard_check_icall` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = guard_check_icall |
| `0x004db730` | `thunk_FUN_004db7d0` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = thunk_FUN_004db7d0 |
| `0x004db740` | `FUN_004db740` | inferred.locality | 地址相邻于 thunk_FUN_004db7d0（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = thunk_FUN_004db7d0 @0x004db730 |
| `0x004db7d0` | `FUN_004db7d0` | inferred.locality | 地址相邻于 thunk_FUN_004db7d0（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = thunk_FUN_004db7d0 @0x004db730 |
| `0x004db930` | `FUN_004db930` | inferred.locality | 地址相邻于 Catch@004dba10（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@004dba10 @0x004dba10 |
| `0x004db990` | `FUN_004db990` | inferred.locality | 地址相邻于 Catch@004dba10（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = Catch@004dba10 @0x004dba10 |
| `0x004dba10` | `Catch@004dba10` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = Catch@004dba10 |
| `0x004dba60` | `tls_callback_0` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = tls_callback_0 |
| `0x004dbab0` | `FUN_004dbab0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 79B |
| `0x004dbac0` | `FUN_004dbac0` | inferred.locality | 地址相邻于 tls_callback_0（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = tls_callback_0 @0x004dba60 |
| `0x004dbaf0` | `FUN_004dbaf0` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 237B |
| `0x004dbb20` | `FUN_004dbb20` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 356B |
| `0x004dbb4d` | ``eh_vector_destructor_iterator'` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = `eh_vector_destructor_iterator' |
| `0x004dbbc2` | `FUN_004dbbc2` | stub.forward | 单跳转发到 FUN_004dbbc2 | [观察] 唯一调用，0 个实参 |
| `0x004dbbd2` | `__ArrayUnwind` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __ArrayUnwind |
| `0x004dbc4b` | `FUN_004dbc4b` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004dbc7b` | `free` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004dbc80` | `FUN_004dbc80` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004dbc8e` | `FUN_004dbc8e` | inferred.locality | 地址相邻于 FUN_004dbc80（类别 msvc.crt），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004dbc80 @0x004dbc80 |
| `0x004dbc97` | `free` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004dbc9c` | `FUN_004dbc9c` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004dbcaa` | `find_pe_section` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = find_pe_section |
| `0x004dbcee` | `___scrt_acquire_startup_lock` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ___scrt_acquire_startup_lock |
| `0x004dbd20` | `___scrt_initialize_crt` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ___scrt_initialize_crt |
| `0x004dbd59` | `FUN_004dbd59` | inferred.locality | 地址相邻于 ___scrt_initialize_crt（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ___scrt_initialize_crt @0x004dbd20 |
| `0x004dbdf5` | `___scrt_is_nonwritable_in_current_imag` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ___scrt_is_nonwritable_in_current_image |
| `0x004dbe89` | `___scrt_release_startup_lock` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ___scrt_release_startup_lock |
| `0x004dbea6` | `___scrt_uninitialize_crt` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ___scrt_uninitialize_crt |
| `0x004dbece` | `__onexit` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004dbf09` | `_atexit` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004dbf1e` | `___raise_securityfailure` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ___raise_securityfailure |
| `0x004dbf46` | `___report_gsfailure` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004dc03f` | `___report_rangecheckfailure` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ___report_rangecheckfailure |
| `0x004dc04b` | `___report_securityfailure` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ___report_securityfailure |
| `0x004dc140` | `FUN_004dc140` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 211B |
| `0x004dc15d` | `FUN_004dc15d` | inferred.locality | 地址相邻于 ___report_securityfailure（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ___report_securityfailure @0x004dc04b |
| `0x004dc24a` | `FUN_004dc24a` | inferred.locality | 地址相邻于 __Init_thread_abort（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = __Init_thread_abort @0x004dc266 |
| `0x004dc266` | `__Init_thread_abort` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __Init_thread_abort |
| `0x004dc28a` | `FUN_004dc28a` | inferred.locality | 地址相邻于 __Init_thread_abort（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = __Init_thread_abort @0x004dc266 |
| `0x004dc2d4` | `FUN_004dc2d4` | inferred.locality | 地址相邻于 __Init_thread_notify（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = __Init_thread_notify @0x004dc326 |
| `0x004dc326` | `__Init_thread_notify` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __Init_thread_notify |
| `0x004dc368` | `__Init_thread_wait` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __Init_thread_wait |
| `0x004dc3c8` | `__security_check_cookie` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004dc3e0` | `__alldiv` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __alldiv |
| `0x004dc490` | `__allmul` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __allmul |
| `0x004dc4c4` | `__except_handler4` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004dc4f3` | `FUN_004dc4f3` | boilerplate.deleting_dtor | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004dc516` | ``eh_vector_constructor_iterator'` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = `eh_vector_constructor_iterator' |
| `0x004dc576` | `FUN_004dc576` | stub.forward | 单跳转发到 FUN_004dc576 | [观察] 唯一调用，0 个实参 |
| `0x004dc590` | `__allrem` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __allrem |
| `0x004dc650` | `__allshl` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __allshl |
| `0x004dc670` | `__aulldiv` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __aulldiv |
| `0x004dc6e0` | `__aullshr` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __aullshr |
| `0x004dc700` | `__alloca_probe` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __alloca_probe |
| `0x004dc72d` | `FUN_004dc72d` | inferred.locality | 地址相邻于 __alloca_probe（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = __alloca_probe @0x004dc700 |
| `0x004dc7fe` | `FUN_004dc7fe` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004dc97a` | `entry` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = entry |
| `0x004dc990` | `__alloca_probe_16` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __alloca_probe_16 |
| `0x004dc9a6` | `__alloca_probe_8` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __alloca_probe_8 |
| `0x004dcaf3` | `FUN_004dcaf3` | inferred.locality | 地址相邻于 __alloca_probe_8（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = __alloca_probe_8 @0x004dc9a6 |
| `0x004dcb77` | `FUN_004dcb77` | inferred.locality | 地址相邻于 dtol3_getbits（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = dtol3_getbits @0x004dcba1 |
| `0x004dcba1` | `dtol3_getbits` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = dtol3_getbits |
| `0x004dcc10` | `FUN_004dcc10` | stub.forward | 单跳转发到 FUN_004dcc10 | [观察] 唯一调用，0 个实参 |
| `0x004dcc50` | `FUN_004dcc50` | stub.forward | 单跳转发到 FUN_004dcc50 | [观察] 唯一调用，0 个实参 |
| `0x004dcc80` | `__SEH_prolog4` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __SEH_prolog4 |
| `0x004dccdb` | `FUN_004dccdb` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×3 |
| `0x004dcd15` | `___isa_available_init` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ___isa_available_init |
| `0x004dceac` | `FUN_004dceac` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 51B |
| `0x004dceb0` | `___scrt_is_ucrt_dll_in_use` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ___scrt_is_ucrt_dll_in_use |
| `0x004dcebc` | `___scrt_fastfail` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ___scrt_fastfail |
| `0x004dcfd6` | `___scrt_get_show_window_mode` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ___scrt_get_show_window_mode |
| `0x004dd007` | `thunk_FUN_004bacd0` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = thunk_FUN_004bacd0 |
| `0x004dd00c` | `FUN_004dd00c` | inferred.locality | 地址相邻于 thunk_FUN_004bacd0（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = thunk_FUN_004bacd0 @0x004dd007 |
| `0x004dd04f` | `FUN_004dd04f` | inferred.locality | 地址相邻于 thunk_FUN_004bacd0（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = thunk_FUN_004bacd0 @0x004dd007 |
| `0x004dd05b` | `FUN_004dd05b` | stub.forward | 单跳转发到 FUN_004dd05b | [观察] 唯一调用，1 个实参 |
| `0x004dd09c` | `FUN_004dd09c` | stub.forward | 单跳转发到 FUN_004dd09c | [观察] 唯一调用，0 个实参 |
| `0x004dd0a4` | `___get_entropy` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ___get_entropy |
| `0x004dd0f1` | `___security_init_cookie` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = ___security_init_cookie |
| `0x004dd13c` | `FUN_004dd13c` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 56B |
| `0x004dd142` | `FUN_004dd142` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 109B |
| `0x004dd145` | `FUN_004dd145` | stub.forward | 单跳转发到 FUN_004dd145 | [观察] 唯一调用，0 个实参 |
| `0x004dd166` | `FUN_004dd166` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 86B |
| `0x004dd16c` | `FUN_004dd16c` | inferred.locality | 地址相邻于 ___security_init_cookie（类别 named.other），推断同属该模块 | [推断] 最近已分类邻居 = ___security_init_cookie @0x004dd0f1 |
| `0x004dd189` | `FUN_004dd189` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 61B |
| `0x004dd195` | `FUN_004dd195` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 86B |
| `0x004dd19b` | `FUN_004dd19b` | accessor | 极简单表达式访问器/转发 | [观察] 单 return，体长 86B |
| `0x004dd1a1` | `FUN_004dd1a1` | stub.forward | 单跳转发到 FUN_004dd1a1 | [观察] 唯一调用，0 个实参 |
| `0x004dd1cd` | `FUN_004dd1cd` | stub.forward | 单跳转发到 FUN_004dd1cd | [观察] 唯一调用，0 个实参 |
| `0x004dd1f9` | `purecall` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = purecall |
| `0x004dd1ff` | `strrchr` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = strrchr |
| `0x004dd205` | `__std_exception_copy` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004dd20b` | `__std_exception_destroy` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004dd211` | `__std_type_info_compare` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __std_type_info_compare |
| `0x004dd217` | `_CxxThrowException` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004dd223` | `memchr` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = memchr |
| `0x004dd229` | `memcmp` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = memcmp |
| `0x004dd22f` | `memcpy` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004dd235` | `memmove` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004dd23b` | `memset` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = memset |
| `0x004dd241` | `__RTtypeid` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __RTtypeid |
| `0x004dd247` | `__std_type_info_name` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __std_type_info_name |
| `0x004dd24d` | `__RTDynamicCast` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __RTDynamicCast |
| `0x004dd259` | `except_handler4_common` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = except_handler4_common |
| `0x004dd25f` | `free` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004dd265` | `malloc` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| `0x004dd26b` | `exit` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = exit |
| `0x004dd271` | `terminate` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = terminate |
| `0x004dd277` | `_callnewh` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _callnewh |
| `0x004dd27d` | `initialize_onexit_table` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = initialize_onexit_table |
| `0x004dd283` | `register_onexit_function` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = register_onexit_function |
| `0x004dd289` | `crt_atexit` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004dd28f` | `_cexit` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _cexit |
| `0x004dd29b` | `_set_app_type` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _set_app_type |
| `0x004dd2a1` | `__setusermatherr` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __setusermatherr |
| `0x004dd2a7` | `_configure_wide_argv` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _configure_wide_argv |
| `0x004dd2ad` | `_initialize_wide_environment` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _initialize_wide_environment |
| `0x004dd2b3` | `get_wide_winmain_command_line` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = get_wide_winmain_command_line |
| `0x004dd2b9` | `initterm` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = initterm |
| `0x004dd2bf` | `initterm_e` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = initterm_e |
| `0x004dd2c5` | `_exit` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _exit |
| `0x004dd2cb` | `_set_fmode` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _set_fmode |
| `0x004dd2d7` | `register_thread_local_exe_atexit_callb` | boilerplate.crt_init | 编译器自动生成的样板代码 | [观察] 匹配样板函数模式 |
| `0x004dd2dd` | `_configthreadlocale` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _configthreadlocale |
| `0x004dd2e3` | `_set_new_mode` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _set_new_mode |
| `0x004dd2e9` | `__p__commode` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = __p__commode |
| `0x004dd2ef` | `_controlfp_s` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = _controlfp_s |
| `0x004dd2f5` | `IsProcessorFeaturePresent` | named.other | Ghidra 从符号/RTTI 恢复了名称，但未匹配到已知库组件 | [观察] 符号名 = IsProcessorFeaturePresent |
| `0x004dd300` | `FUN_004dd300` | stub.forward | 单跳转发到 FUN_004dd300 | [观察] 唯一调用，1 个实参 |
| `0x004dd3b0` | `FUN_004dd3b0` | stub.forward | 单跳转发到 FUN_004dd3b0 | [观察] 唯一调用，3 个实参 |
| `0x004dd430` | `__filter_x86_sse2_floating_point_excep` | std.exception | std.exception 组件实现 | [观察] 命名空间/类型名命中 ×2 |
| — | *(折叠 423 个)* | boilerplate.seh_unwind | MSVC SEH 异常清理桩 | [观察] `Unwind@` 名字前缀；首例 0x004dd253, 0x004dd4d0, 0x004dd500 |

#### 段 `0x004e0000`–`0x004effff` — 1489 个函数

| 地址 | 名称 | 类别 | 职责 | 证据 |
|---|---|---|---|---|
| `0x004e1960` | `Unwind@004e1960` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004e19c0` | `Unwind@004e19c0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004e1b10` | `Unwind@004e1b10` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004e1c60` | `Unwind@004e1c60` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004e1cd0` | `Unwind@004e1cd0` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004e4720` | `Unwind@004e4720` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004e4768` | `Unwind@004e4768` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004e67db` | `Unwind@004e67db` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004e684b` | `Unwind@004e684b` | business | 引用项目自有常量，属程序业务逻辑 | [观察] 命中业务字符串: shot |
| `0x004e9f20` | `FUN_004e9f20` | inferred.locality | 地址相邻于 Unwind@004e9ed0（类别 boilerplate.seh_unwind），推断同属该模块 | [推断] 最近已分类邻居 = Unwind@004e9ed0 @0x004e9ed0 |
| `0x004e9f30` | `FUN_004e9f30` | inferred.locality | 地址相邻于 Unwind@004e9ed0（类别 boilerplate.seh_unwind），推断同属该模块 | [推断] 最近已分类邻居 = Unwind@004e9ed0 @0x004e9ed0 |
| `0x004e9f40` | `FUN_004e9f40` | inferred.locality | 地址相邻于 FUN_004e9f50（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004e9f50 @0x004e9f50 |
| `0x004e9f50` | `FUN_004e9f50` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004e9f60` | `FUN_004e9f60` | inferred.locality | 地址相邻于 FUN_004e9f50（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004e9f50 @0x004e9f50 |
| `0x004e9f70` | `FUN_004e9f70` | inferred.locality | 地址相邻于 FUN_004e9f50（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004e9f50 @0x004e9f50 |
| `0x004e9f80` | `FUN_004e9f80` | inferred.locality | 地址相邻于 FUN_004e9f50（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004e9f50 @0x004e9f50 |
| `0x004e9f90` | `FUN_004e9f90` | inferred.locality | 地址相邻于 FUN_004e9fc0（类别 std.function），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004e9fc0 @0x004e9fc0 |
| `0x004e9fa0` | `FUN_004e9fa0` | inferred.locality | 地址相邻于 FUN_004e9fc0（类别 std.function），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004e9fc0 @0x004e9fc0 |
| `0x004e9fb0` | `FUN_004e9fb0` | inferred.locality | 地址相邻于 FUN_004e9fc0（类别 std.function），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004e9fc0 @0x004e9fc0 |
| `0x004e9fc0` | `FUN_004e9fc0` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004e9fd0` | `FUN_004e9fd0` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004e9fe0` | `FUN_004e9fe0` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004e9ff0` | `FUN_004e9ff0` | inferred.locality | 地址相邻于 FUN_004e9fe0（类别 std.function），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004e9fe0 @0x004e9fe0 |
| `0x004ea000` | `FUN_004ea000` | inferred.locality | 地址相邻于 FUN_004e9fe0（类别 std.function），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004e9fe0 @0x004e9fe0 |
| `0x004ea010` | `FUN_004ea010` | inferred.locality | 地址相邻于 FUN_004e9fe0（类别 std.function），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004e9fe0 @0x004e9fe0 |
| `0x004ea020` | `FUN_004ea020` | inferred.locality | 地址相邻于 FUN_004e9fe0（类别 std.function），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004e9fe0 @0x004e9fe0 |
| `0x004ea030` | `FUN_004ea030` | inferred.locality | 地址相邻于 FUN_004ea060（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ea060 @0x004ea060 |
| `0x004ea040` | `FUN_004ea040` | inferred.locality | 地址相邻于 FUN_004ea060（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ea060 @0x004ea060 |
| `0x004ea050` | `FUN_004ea050` | inferred.locality | 地址相邻于 FUN_004ea060（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ea060 @0x004ea060 |
| `0x004ea060` | `FUN_004ea060` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea070` | `FUN_004ea070` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea080` | `FUN_004ea080` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea090` | `FUN_004ea090` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea0a0` | `FUN_004ea0a0` | inferred.locality | 地址相邻于 FUN_004ea090（类别 std.function），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ea090 @0x004ea090 |
| `0x004ea0b0` | `FUN_004ea0b0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea0c0` | `FUN_004ea0c0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea0d0` | `FUN_004ea0d0` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea0e0` | `FUN_004ea0e0` | inferred.locality | 地址相邻于 FUN_004ea0d0（类别 std.function），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ea0d0 @0x004ea0d0 |
| `0x004ea0f0` | `FUN_004ea0f0` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea100` | `FUN_004ea100` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea110` | `FUN_004ea110` | inferred.locality | 地址相邻于 FUN_004ea100（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ea100 @0x004ea100 |
| `0x004ea120` | `FUN_004ea120` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea130` | `FUN_004ea130` | std.function | std.function 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea140` | `FUN_004ea140` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea150` | `FUN_004ea150` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea160` | `FUN_004ea160` | inferred.locality | 地址相邻于 FUN_004ea150（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ea150 @0x004ea150 |
| `0x004ea170` | `FUN_004ea170` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea180` | `FUN_004ea180` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea190` | `FUN_004ea190` | inferred.locality | 地址相邻于 FUN_004ea180（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ea180 @0x004ea180 |
| `0x004ea1a0` | `FUN_004ea1a0` | inferred.locality | 地址相邻于 FUN_004ea180（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ea180 @0x004ea180 |
| `0x004ea1b0` | `FUN_004ea1b0` | inferred.locality | 地址相邻于 FUN_004ea180（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ea180 @0x004ea180 |
| `0x004ea1c0` | `FUN_004ea1c0` | inferred.locality | 地址相邻于 FUN_004ea180（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ea180 @0x004ea180 |
| `0x004ea1d0` | `FUN_004ea1d0` | inferred.locality | 地址相邻于 FUN_004ea180（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ea180 @0x004ea180 |
| `0x004ea1df` | `FUN_004ea1df` | inferred.locality | 地址相邻于 FUN_004ea300（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ea300 @0x004ea300 |
| `0x004ea1f0` | `FUN_004ea1f0` | inferred.locality | 地址相邻于 FUN_004ea300（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ea300 @0x004ea300 |
| `0x004ea200` | `FUN_004ea200` | stub.forward | 单跳转发到 FUN_004ea200 | [观察] 唯一调用，0 个实参 |
| `0x004ea270` | `FUN_004ea270` | stub.forward | 单跳转发到 FUN_004ea270 | [观察] 唯一调用，0 个实参 |
| `0x004ea300` | `FUN_004ea300` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea330` | `FUN_004ea330` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea340` | `FUN_004ea340` | msvc.crt | msvc.crt 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea370` | `FUN_004ea370` | boost.thread | boost.thread 组件实现 | [观察] 命名空间/类型名命中 ×1 |
| `0x004ea380` | `FUN_004ea380` | inferred.locality | 地址相邻于 FUN_004ea370（类别 boost.thread），推断同属该模块 | [推断] 最近已分类邻居 = FUN_004ea370 @0x004ea370 |
| — | *(折叠 1427 个)* | boilerplate.seh_unwind | MSVC SEH 异常清理桩 | [观察] `Unwind@` 名字前缀；首例 0x004e0000, 0x004e0030, 0x004e0060 |

### 35.4 未能定性的 339 个函数

无类型名、无字符串、无可辨结构、邻域亦无已分类函数。如实列出，不编造。

| 地址 | 名称 | 体长 |
|---|---|---|
| `0x004141e0` | `FUN_004141e0` | 271B |
| `0x00414250` | `FUN_00414250` | 479B |
| `0x004297c0` | `FUN_004297c0` | 442B |
| `0x00429820` | `FUN_00429820` | 226B |
| `0x00429840` | `FUN_00429840` | 217B |
| `0x00429860` | `FUN_00429860` | 454B |
| `0x004399f0` | `FUN_004399f0` | 146B |
| `0x00439a40` | `FUN_00439a40` | 143B |
| `0x00439a60` | `FUN_00439a60` | 134B |
| `0x00439a80` | `FUN_00439a80` | 144B |
| `0x00439aa0` | `FUN_00439aa0` | 144B |
| `0x00439ac0` | `FUN_00439ac0` | 236B |
| `0x00439b00` | `FUN_00439b00` | 236B |
| `0x00439b40` | `FUN_00439b40` | 236B |
| `0x00439b80` | `FUN_00439b80` | 234B |
| `0x00439bc0` | `FUN_00439bc0` | 234B |
| `0x00439c00` | `FUN_00439c00` | 234B |
| `0x00439c40` | `FUN_00439c40` | 234B |
| `0x00439c80` | `FUN_00439c80` | 234B |
| `0x00439cc0` | `FUN_00439cc0` | 234B |
| `0x00439d00` | `FUN_00439d00` | 234B |
| `0x00439d40` | `FUN_00439d40` | 119B |
| `0x00439d60` | `FUN_00439d60` | 234B |
| `0x00439da0` | `FUN_00439da0` | 234B |
| `0x00439de0` | `FUN_00439de0` | 234B |
| `0x00439e20` | `FUN_00439e20` | 234B |
| `0x00439e60` | `FUN_00439e60` | 234B |
| `0x00439ea0` | `FUN_00439ea0` | 234B |
| `0x00439ee0` | `FUN_00439ee0` | 234B |
| `0x00439f20` | `FUN_00439f20` | 234B |
| `0x00439f60` | `FUN_00439f60` | 234B |
| `0x00439fa0` | `FUN_00439fa0` | 234B |
| `0x00439fe0` | `FUN_00439fe0` | 234B |
| `0x0043a020` | `FUN_0043a020` | 234B |
| `0x0043a060` | `FUN_0043a060` | 234B |
| `0x0043a0a0` | `FUN_0043a0a0` | 234B |
| `0x0043a0e0` | `FUN_0043a0e0` | 234B |
| `0x0043a120` | `FUN_0043a120` | 261B |
| `0x0043a160` | `FUN_0043a160` | 234B |
| `0x0043a1a0` | `FUN_0043a1a0` | 234B |
| `0x004410d0` | `FUN_004410d0` | 154B |
| `0x004410f0` | `FUN_004410f0` | 154B |
| `0x00441110` | `FUN_00441110` | 204B |
| `0x00441130` | `FUN_00441130` | 204B |
| `0x00441150` | `FUN_00441150` | 167B |
| `0x00441170` | `FUN_00441170` | 204B |
| `0x00441190` | `FUN_00441190` | 190B |
| `0x004411b0` | `FUN_004411b0` | 190B |
| `0x004411d0` | `FUN_004411d0` | 190B |
| `0x004411f0` | `FUN_004411f0` | 203B |
| `0x00441210` | `FUN_00441210` | 183B |
| `0x00441230` | `FUN_00441230` | 183B |
| `0x00441250` | `FUN_00441250` | 183B |
| `0x00441270` | `FUN_00441270` | 183B |
| `0x00441290` | `FUN_00441290` | 183B |
| `0x004412b0` | `FUN_004412b0` | 183B |
| `0x004412d0` | `FUN_004412d0` | 183B |
| `0x004412f0` | `FUN_004412f0` | 233B |
| `0x00441560` | `FUN_00441560` | 162B |
| `0x00441580` | `FUN_00441580` | 162B |
| `0x004415a0` | `FUN_004415a0` | 162B |
| `0x004415c0` | `FUN_004415c0` | 129B |
| `0x004415d0` | `FUN_004415d0` | 129B |
| `0x004415e0` | `FUN_004415e0` | 156B |
| `0x00441600` | `FUN_00441600` | 155B |
| `0x00441620` | `FUN_00441620` | 129B |
| `0x00441630` | `FUN_00441630` | 156B |
| `0x00441650` | `FUN_00441650` | 129B |
| `0x00441660` | `FUN_00441660` | 155B |
| `0x00441680` | `FUN_00441680` | 156B |
| `0x004416a0` | `FUN_004416a0` | 105B |
| `0x004416b0` | `FUN_004416b0` | 161B |
| `0x004416d0` | `FUN_004416d0` | 127B |
| `0x004416e0` | `FUN_004416e0` | 154B |
| `0x00441700` | `FUN_00441700` | 129B |
| `0x00441710` | `FUN_00441710` | 156B |
| `0x00441730` | `FUN_00441730` | 129B |
| `0x00441740` | `FUN_00441740` | 156B |
| `0x00441760` | `FUN_00441760` | 129B |
| `0x00441770` | `FUN_00441770` | 156B |
| `0x00441790` | `FUN_00441790` | 129B |
| `0x004417a0` | `FUN_004417a0` | 155B |
| `0x004417c0` | `FUN_004417c0` | 156B |
| `0x004417e0` | `FUN_004417e0` | 129B |
| `0x004417f0` | `FUN_004417f0` | 156B |
| `0x00441810` | `FUN_00441810` | 155B |
| `0x00441830` | `FUN_00441830` | 156B |
| `0x00441850` | `FUN_00441850` | 129B |
| `0x00441860` | `FUN_00441860` | 156B |
| `0x00441880` | `FUN_00441880` | 155B |
| `0x004418a0` | `FUN_004418a0` | 156B |
| `0x004418c0` | `FUN_004418c0` | 129B |
| `0x004418d0` | `FUN_004418d0` | 156B |
| `0x004418f0` | `FUN_004418f0` | 155B |
| `0x00441910` | `FUN_00441910` | 156B |
| `0x00441930` | `FUN_00441930` | 129B |
| `0x00441940` | `FUN_00441940` | 156B |
| `0x00441960` | `FUN_00441960` | 156B |
| `0x00441980` | `FUN_00441980` | 129B |
| `0x00441990` | `FUN_00441990` | 156B |
| `0x004419b0` | `FUN_004419b0` | 156B |
| `0x004419d0` | `FUN_004419d0` | 129B |
| `0x004419e0` | `FUN_004419e0` | 156B |
| `0x00441a00` | `FUN_00441a00` | 155B |
| `0x00441a20` | `FUN_00441a20` | 156B |
| `0x00441a40` | `FUN_00441a40` | 129B |
| `0x00441a50` | `FUN_00441a50` | 156B |
| `0x00441a70` | `FUN_00441a70` | 155B |
| `0x00441a90` | `FUN_00441a90` | 156B |
| `0x00441ab0` | `FUN_00441ab0` | 129B |
| `0x00441ac0` | `FUN_00441ac0` | 156B |
| `0x00441ae0` | `FUN_00441ae0` | 192B |
| `0x00441b00` | `FUN_00441b00` | 192B |
| `0x00441b20` | `FUN_00441b20` | 192B |
| `0x00441b40` | `FUN_00441b40` | 192B |
| `0x00441b60` | `FUN_00441b60` | 192B |
| `0x00441b80` | `FUN_00441b80` | 192B |
| `0x00441ba0` | `FUN_00441ba0` | 192B |
| `0x00441bc0` | `FUN_00441bc0` | 192B |
| `0x00441be0` | `FUN_00441be0` | 192B |
| `0x00441c00` | `FUN_00441c00` | 192B |
| `0x00441c20` | `FUN_00441c20` | 192B |
| `0x00441c40` | `FUN_00441c40` | 192B |
| `0x00441c60` | `FUN_00441c60` | 192B |
| `0x00441c80` | `FUN_00441c80` | 218B |
| `0x00441ca0` | `FUN_00441ca0` | 135B |
| `0x00441cb0` | `FUN_00441cb0` | 192B |
| `0x00441cd0` | `FUN_00441cd0` | 192B |
| `0x00441cf0` | `FUN_00441cf0` | 192B |
| `0x00441d10` | `FUN_00441d10` | 192B |
| `0x00441d30` | `FUN_00441d30` | 127B |
| `0x00441d40` | `FUN_00441d40` | 192B |
| `0x00441d60` | `FUN_00441d60` | 192B |
| `0x00441d80` | `FUN_00441d80` | 192B |
| `0x00441da0` | `FUN_00441da0` | 242B |
| `0x00441dc0` | `FUN_00441dc0` | 192B |
| `0x00441de0` | `FUN_00441de0` | 192B |
| `0x00441e00` | `FUN_00441e00` | 128B |
| `0x00446840` | `FUN_00446840` | 411B |
| `0x00446880` | `FUN_00446880` | 411B |
| `0x004468c0` | `FUN_004468c0` | 411B |
| `0x00446900` | `FUN_00446900` | 112B |
| `0x00446b10` | `FUN_00446b10` | 411B |
| `0x00446b50` | `FUN_00446b50` | 411B |
| `0x00446b90` | `FUN_00446b90` | 411B |
| `0x00447010` | `FUN_00447010` | 385B |
| `0x00447090` | `FUN_00447090` | 335B |
| `0x004470d0` | `FUN_004470d0` | 291B |
| `0x00447370` | `FUN_00447370` | 105B |
| `0x00447a60` | `FUN_00447a60` | 453B |
| `0x00447aa0` | `FUN_00447aa0` | 385B |
| `0x00447b20` | `FUN_00447b20` | 253B |
| `0x00447b40` | `FUN_00447b40` | 449B |
| `0x00447b90` | `FUN_00447b90` | 363B |
| `0x00447bd0` | `FUN_00447bd0` | 428B |
| `0x00447c20` | `FUN_00447c20` | 413B |
| `0x00447c70` | `FUN_00447c70` | 337B |
| `0x00447cb0` | `FUN_00447cb0` | 365B |
| `0x00447d10` | `FUN_00447d10` | 428B |
| `0x00447d60` | `FUN_00447d60` | 428B |
| `0x00447db0` | `FUN_00447db0` | 428B |
| `0x00447e00` | `FUN_00447e00` | 413B |
| `0x00447e50` | `FUN_00447e50` | 413B |
| `0x0044ca00` | `FUN_0044ca00` | 218B |
| `0x0044ca40` | `FUN_0044ca40` | 232B |
| `0x0044ca80` | `FUN_0044ca80` | 224B |
| `0x0044cac0` | `FUN_0044cac0` | 224B |
| `0x00452250` | `FUN_00452250` | 526B |
| `0x004522b0` | `FUN_004522b0` | 526B |
| `0x00457200` | `FUN_00457200` | 219B |
| `0x00457220` | `FUN_00457220` | 211B |
| `0x00457560` | `FUN_00457560` | 210B |
| `0x00457580` | `FUN_00457580` | 210B |
| `0x00462c60` | `FUN_00462c60` | 479B |
| `0x00462cb0` | `FUN_00462cb0` | 403B |
| `0x00462d00` | `FUN_00462d00` | 415B |
| `0x00462da0` | `FUN_00462da0` | 415B |
| `0x00462e40` | `FUN_00462e40` | 415B |
| `0x00462ee0` | `FUN_00462ee0` | 415B |
| `0x00462f70` | `FUN_00462f70` | 410B |
| `0x00463000` | `FUN_00463000` | 415B |
| `0x00463a30` | `FUN_00463a30` | 817B |
| `0x0046db40` | `FUN_0046db40` | 455B |
| `0x0046dba0` | `FUN_0046dba0` | 412B |
| `0x0046f980` | `FUN_0046f980` | 497B |
| `0x0046fa50` | `FUN_0046fa50` | 497B |
| `0x00477e40` | `FUN_00477e40` | 386B |
| `0x00477e80` | `FUN_00477e80` | 386B |
| `0x00477ec0` | `FUN_00477ec0` | 414B |
| `0x00477f00` | `FUN_00477f00` | 386B |
| `0x00477f40` | `FUN_00477f40` | 386B |
| `0x00477f80` | `FUN_00477f80` | 386B |
| `0x00477fc0` | `FUN_00477fc0` | 386B |
| `0x00478000` | `FUN_00478000` | 386B |
| `0x00478040` | `FUN_00478040` | 386B |
| `0x00478080` | `FUN_00478080` | 386B |
| `0x004780c0` | `FUN_004780c0` | 386B |
| `0x00478100` | `FUN_00478100` | 386B |
| `0x00478140` | `FUN_00478140` | 414B |
| `0x00478180` | `FUN_00478180` | 386B |
| `0x004781c0` | `FUN_004781c0` | 386B |
| `0x00478200` | `FUN_00478200` | 386B |
| `0x00478240` | `FUN_00478240` | 386B |
| `0x00478280` | `FUN_00478280` | 386B |
| `0x004782c0` | `FUN_004782c0` | 386B |
| `0x00478300` | `FUN_00478300` | 386B |
| `0x00478340` | `FUN_00478340` | 386B |
| `0x00478380` | `FUN_00478380` | 386B |
| `0x004783c0` | `FUN_004783c0` | 316B |
| `0x00478400` | `FUN_00478400` | 431B |
| `0x00478440` | `FUN_00478440` | 386B |
| `0x00478480` | `FUN_00478480` | 386B |
| `0x004784c0` | `FUN_004784c0` | 431B |
| `0x00478500` | `FUN_00478500` | 431B |
| `0x00478540` | `FUN_00478540` | 394B |
| `0x00478580` | `FUN_00478580` | 387B |
| `0x004785c0` | `FUN_004785c0` | 394B |
| `0x00478600` | `FUN_00478600` | 394B |
| `0x00478640` | `FUN_00478640` | 394B |
| `0x00478680` | `FUN_00478680` | 394B |
| `0x004786c0` | `FUN_004786c0` | 394B |
| `0x00478700` | `FUN_00478700` | 394B |
| `0x00478740` | `FUN_00478740` | 387B |
| `0x00478780` | `FUN_00478780` | 387B |
| `0x004787c0` | `FUN_004787c0` | 387B |
| `0x00478800` | `FUN_00478800` | 324B |
| `0x00478840` | `FUN_00478840` | 387B |
| `0x00478880` | `FUN_00478880` | 387B |
| `0x00479a40` | `FUN_00479a40` | 425B |
| `0x00479a90` | `FUN_00479a90` | 434B |
| `0x00479ae0` | `FUN_00479ae0` | 425B |
| `0x00479b30` | `FUN_00479b30` | 431B |
| `0x00479b80` | `FUN_00479b80` | 431B |
| `0x00479bd0` | `FUN_00479bd0` | 431B |
| `0x0047a260` | `FUN_0047a260` | 147B |
| `0x0047a280` | `FUN_0047a280` | 147B |
| `0x0047a2a0` | `FUN_0047a2a0` | 147B |
| `0x0047b7b0` | `FUN_0047b7b0` | 435B |
| `0x0047b8b0` | `FUN_0047b8b0` | 645B |
| `0x0047b920` | `FUN_0047b920` | 645B |
| `0x0047b990` | `FUN_0047b990` | 645B |
| `0x0047ba00` | `FUN_0047ba00` | 645B |
| `0x0047ba70` | `FUN_0047ba70` | 645B |
| `0x0047bae0` | `FUN_0047bae0` | 645B |
| `0x0047bb50` | `FUN_0047bb50` | 645B |
| `0x0047bbc0` | `FUN_0047bbc0` | 701B |
| `0x0047bc30` | `FUN_0047bc30` | 720B |
| `0x0047bd30` | `FUN_0047bd30` | 619B |
| `0x0047bd90` | `FUN_0047bd90` | 619B |
| `0x0047bdf0` | `FUN_0047bdf0` | 618B |
| `0x0047be50` | `FUN_0047be50` | 617B |
| `0x0047beb0` | `FUN_0047beb0` | 617B |
| `0x0047bf10` | `FUN_0047bf10` | 617B |
| `0x0047bf70` | `FUN_0047bf70` | 603B |
| `0x0047bfe0` | `FUN_0047bfe0` | 614B |
| `0x0047ed40` | `FUN_0047ed40` | 303B |
| `0x0047ed80` | `FUN_0047ed80` | 303B |
| `0x0047edc0` | `FUN_0047edc0` | 304B |
| `0x0047ee00` | `FUN_0047ee00` | 208B |
| `0x0047ee30` | `FUN_0047ee30` | 208B |
| `0x0047ee60` | `FUN_0047ee60` | 208B |
| `0x00486f30` | `FUN_00486f30` | 234B |
| `0x00486f80` | `FUN_00486f80` | 234B |
| `0x00486fd0` | `FUN_00486fd0` | 234B |
| `0x00487020` | `FUN_00487020` | 234B |
| `0x00487070` | `FUN_00487070` | 234B |
| `0x0048caa0` | `FUN_0048caa0` | 168B |
| `0x0048cad0` | `FUN_0048cad0` | 168B |
| `0x0048cb00` | `FUN_0048cb00` | 168B |
| `0x0048cb30` | `FUN_0048cb30` | 166B |
| `0x0048cb60` | `FUN_0048cb60` | 169B |
| `0x0048cb90` | `FUN_0048cb90` | 169B |
| `0x0048cbc0` | `FUN_0048cbc0` | 169B |
| `0x0048cbf0` | `FUN_0048cbf0` | 168B |
| `0x0048cc10` | `FUN_0048cc10` | 168B |
| `0x0048cc30` | `FUN_0048cc30` | 168B |
| `0x0048cc60` | `FUN_0048cc60` | 167B |
| `0x0048cc90` | `FUN_0048cc90` | 168B |
| `0x0048e9f0` | `FUN_0048e9f0` | 519B |
| `0x0048ea50` | `FUN_0048ea50` | 535B |
| `0x0048eab0` | `FUN_0048eab0` | 521B |
| `0x0048eb10` | `FUN_0048eb10` | 518B |
| `0x00494c70` | `FUN_00494c70` | 215B |
| `0x00494ca0` | `FUN_00494ca0` | 231B |
| `0x00494cd0` | `FUN_00494cd0` | 231B |
| `0x004960a0` | `FUN_004960a0` | 196B |
| `0x004960d0` | `FUN_004960d0` | 196B |
| `0x00496100` | `FUN_00496100` | 196B |
| `0x00496130` | `FUN_00496130` | 194B |
| `0x00496160` | `FUN_00496160` | 197B |
| `0x00496190` | `FUN_00496190` | 197B |
| `0x004961c0` | `FUN_004961c0` | 197B |
| `0x004961f0` | `FUN_004961f0` | 196B |
| `0x00496220` | `FUN_00496220` | 196B |
| `0x00496250` | `FUN_00496250` | 196B |
| `0x00496280` | `FUN_00496280` | 195B |
| `0x004962b0` | `FUN_004962b0` | 196B |
| `0x004962e0` | `FUN_004962e0` | 283B |
| `0x00496310` | `FUN_00496310` | 297B |
| `0x00496340` | `FUN_00496340` | 297B |
| `0x00496370` | `FUN_00496370` | 283B |
| `0x004963a0` | `FUN_004963a0` | 295B |
| `0x004963d0` | `FUN_004963d0` | 283B |
| `0x00496400` | `FUN_00496400` | 283B |
| `0x00496430` | `FUN_00496430` | 297B |
| `0x00496460` | `FUN_00496460` | 283B |
| `0x00496490` | `FUN_00496490` | 282B |
| `0x004964c0` | `FUN_004964c0` | 283B |
| `0x004964f0` | `FUN_004964f0` | 281B |
| `0x00496520` | `FUN_00496520` | 283B |
| `0x00496550` | `FUN_00496550` | 297B |
| `0x00496580` | `FUN_00496580` | 283B |
| `0x004965b0` | `FUN_004965b0` | 283B |
| `0x004965e0` | `FUN_004965e0` | 283B |
| `0x00496610` | `FUN_00496610` | 283B |
| `0x00496640` | `FUN_00496640` | 283B |
| `0x00496670` | `FUN_00496670` | 283B |
| `0x004966a0` | `FUN_004966a0` | 283B |
| `0x004966d0` | `FUN_004966d0` | 283B |
| `0x00496700` | `FUN_00496700` | 292B |
| `0x00497530` | `FUN_00497530` | 313B |
| `0x0049e6c0` | `FUN_0049e6c0` | 519B |
| `0x0049e720` | `FUN_0049e720` | 535B |
| `0x0049e780` | `FUN_0049e780` | 514B |
| `0x0049e7e0` | `FUN_0049e7e0` | 518B |
| `0x004a6780` | `FUN_004a6780` | 640B |
| `0x004a6800` | `FUN_004a6800` | 236B |
| `0x004a9730` | `FUN_004a9730` | 146B |
| `0x004a9750` | `FUN_004a9750` | 172B |
| `0x004b7020` | `FUN_004b7020` | 1296B |
| `0x004b7140` | `FUN_004b7140` | 130B |
| `0x004b7160` | `FUN_004b7160` | 291B |
| `0x004b71a0` | `FUN_004b71a0` | 291B |
| `0x004b7220` | `FUN_004b7220` | 300B |
| `0x004b72b0` | `FUN_004b72b0` | 362B |
| `0x004b7a50` | `FUN_004b7a50` | 235B |
| `0x004b7a90` | `FUN_004b7a90` | 132B |
| `0x004b7ab0` | `FUN_004b7ab0` | 1592B |
| `0x004b7c40` | `FUN_004b7c40` | 437B |

---

*逐函数目录结束。*