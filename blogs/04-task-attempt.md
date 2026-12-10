# Task 与 Attempt 分离：解决重复执行与过期结果问题

> 作者：Hespethorn · EGAR 技术博客 04 · CC BY 4.0（原创文字）；原创代码示例 Apache-2.0。

设一个任务需要执行若干次才能完成。如果直接将最新日志、产物和状态写入同一任务字段，那么失败重试会覆盖前一次证据；更严重的是，旧版本执行迟到的结果可能错误进入新任务。

## 1. 用代号和身份绑定执行

Task 是逻辑目标，Attempt 是对某个任务版本的一次执行。原型为尝试绑定 task_id、generation、input_sha256、protocol_sha256、dependencies，以及 attempt_id、runner_id、environment_id、nonce。身份由 task_id 与 attempt_id 的规范化表示派生，避免简单字符串拼接歧义。

假设任务 T 第1代已开始 A1，随后注册第2代。A1 的产物即使内容正确，也不能仅因哈希相同成为第2代的证据。_current 重新检查当前代号、输入、协议、依赖映射及上游状态；不满足则拒绝。

## 2. 依赖失效需要连同状态一起更新

若 A→B→C 是依赖链，上游 A 换代时，原型遍历反向依赖关系，令 B、C 成为 STALE，清除活动证据指针并退役活动尝试。失效操作随注册新代的候选状态在一次本地 CAS 中发布。

旧证据记录仍可留在历史账本，但后继不能直接自动恢复。它们需要显式的新代注册，且上游满足验证要求。当前实现所有依赖均为必要依赖，不支持条件依赖或通用替代见证。

## 3. 重复提交的语义

同一尝试的相同已记录返回，在满足当前绑定和状态条件时可以幂等返回既有版本。相同 attempt_id 却携带不同产物则拒绝。接收回执时，控制端重新计算实际回执，不能仅凭调用方宣称通过。

| 风险 | 对应测试 |
|---|---|
| 过期回执 | test_stale_receipt_and_history |
| 尝试重复使用 | test_reused_attempt |
| 上游换代与返回竞争 | test_concurrent_return_and_upstream_change |
| 并发领取 | test_conflicting_claim_cannot_dispatch_twice |

测试位置：[执行测试](../tests/test_execution.py)、[依赖测试](../tests/test_dependencies.py)、[账本测试](../tests/test_ledger.py)。

## 4. 一个重要的未实现能力

原型在记录首次返回前就检查当前性，故不会自动保存所有迟到首次结果。它没有跨版本重新资格验证机制。历史证据留存和过期产物复用是不同问题，不能将设计设想宣传为实现成果。

下一篇：[云端 AI 与本地 WSL 混合工作流](05-wsl-hybrid.md)。
