# 从实验日志到可信证据：版本绑定、哈希与验证回执

> 作者：Hespethorn · EGAR 技术博客 06 · CC BY 4.0（原创文字）；原创代码示例 Apache-2.0。

SHA-256 可以核对字节一致性，却不能独立证明字节来自真实运行或结果正确。如果执行器返回错误输出并同时计算其正确摘要，只检查摘要仍然会接受错误内容。

## 1. 三个不同层次的检查

| 层次 | 问题 | 示例 |
|---|---|---|
| 完整性 | 保存字节是否与声明一致 | artifact_sha256 |
| 绑定 | 是否属于正确的执行尝试和版本 | generation、dependencies、nonce |
| 语义验证 | 产物是否满足预先定义的判据 | fixture 输入输出一致 |

原型中的 [verification.py](../src/verification.py) 按固定字段和规范化 JSON 重新推导回执。简化逻辑如下（说明性伪代码，不是完整实现）：

```text
检查 manifest 与 attempt 固定绑定是否一致
解码实际 artifact 字节
检查大小、artifact_sha256 和传输观察
若 digest(artifact) != attempt.input_sha256，则拒绝
否则返回 ACCEPT，并包含 evidence_sha256、verifier_version、reason
```

最后一项是教学 fixture 的真实语义：计算任务就是返回原始输入。它不是适用于任意程序、模型或科学结论的通用 Oracle。

## 2. 为什么需要重新推导回执

执行器提供的 verdict 不是权威。accept_receipt 从保存的 evidence 再次计算期望回执，检查与请求中回执一致，再检查活动状态并 CAS 更新。即使验证器曾输出 ACCEPT，期间任务换代也应阻止旧回执进入当前状态。

可以用负控检验三个层次是否真的独立：

- 修改字节而保留旧摘要，检查完整性拒绝。
- 为错误字节重新计算摘要，检查语义拒绝。
- 提交有效历史回执但改变任务代号，检查版本拒绝。
- 伪造 verdict 或破坏保存的证据，检查回执重新推导。

相关测试见 [test_execution.py](../tests/test_execution.py) 和 [test_transport.py](../tests/test_transport.py)。

## 3. 明确可信计算边界

内容寻址不是数字签名，runner 报告不是可信环境证明，Git 历史也不是不受管理员篡改的账本。真实部署还需要身份认证、访问控制、可信时间、可靠存储及针对业务的验证器。本原型限定可信控制端与 Git 写入者，1 MiB 产物上限，禁止将 fixture 成功宣传为生产安全。

下一篇：[执行成功不代表结论成立](07-success-not-conclusion.md)。
