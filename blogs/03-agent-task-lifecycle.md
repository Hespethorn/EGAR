# AI 科研 Agent 的任务生命周期与执行状态管理

> 作者：Hespethorn · EGAR 技术博客 03 · CC BY 4.0（原创文字）；原创代码示例 Apache-2.0。

研究调度最容易出现的错误是将 READY 当成正在执行，将 RUNNING 当成已经有结果，将 RETURNED 当成通过验证。要避免这些错误，必须先明确状态的对象和转换条件。

## 1. 任务与尝试是不同状态机

本原型的任务状态包括 READY、VERIFIED、REJECTED、STALE；执行尝试记录 RUNNING、RETURNED、FAILED、EXPIRED 等状态，还包含回执引用和关闭原因。任务并不因为某次尝试进入 RUNNING 就同步改成 RUNNING。一次 RETURNED 也不会直接让任务 VERIFIED。

| 事件 | 前置条件 | 效果 |
|---|---|---|
| register | 新代号严格递增；依赖已验证 | 任务 READY，旧尝试退役 |
| start_attempt | 当前 READY，预算可用，无活动尝试 | 创建 RUNNING 尝试 |
| return_evidence | 当前绑定一致、未关闭 | 持久化证据，尝试 RETURNED |
| accept_receipt | 重新推导回执且当前性满足 | 接受时任务 VERIFIED |
| fail_attempt | 合法的活动尝试 | 失败/过期，必要时耗尽预算 |
| 上游换代 | 新代注册通过 | 传递后继 STALE |

对应实现：[execution.py](../src/execution.py) 与 [ledger.py](../src/ledger.py)。

## 2. 调度器先处理持久化返回，再处理新工作

[scheduler.py](../src/scheduler.py) 的 step 先检查活动尝试：已有 RETURNED 就验证，RUNNING 过期就结束，最后寻找 READY 任务。领取任务的候选状态只有 CAS 成功后才实际调用 runner。否则下一轮重新验证。

run(max_steps) 是有界循环，不是无限自主运行。返回 IDLE 也要区分 WAITING、STALE_SPEC_REQUIRED、RETRY_EXHAUSTED、TRANSPORT_REISSUE_REQUIRED 等原因。这避免把“暂时没有可执行工作”当成“所有任务成功”。

## 3. 失败、重试与并发

设两个线程竞争同一 READY 任务。正确的结果是一个成功领取，另一个发生 Conflict；不能让两个竞争者同时依据同一个旧快照执行。另一个典型情况是 runner 返回后遇到短暂提交冲突，此时重试返回持久化而不是重新调用 runner。

这些行为由 [test_execution.py](../tests/test_execution.py) 和 [test_transport.py](../tests/test_transport.py) 中的有限并发测试覆盖。

注意，本地调度路径的 deadline 不是硬实时隔离边界；离线传输另有明确的首次返回期限检查。原型不保证进程崩溃后外部副作用只执行一次，也不具备生产级分布式调度安全性。

下一篇：[Task 与 Attempt 分离](04-task-attempt.md)。
