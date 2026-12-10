# 证据门控的 AI 辅助科研：从自动化执行到原创性反证

作者：Hespethorn。15篇中文技术文章。原创文字采用 CC BY 4.0，原创代码示例采用 Apache-2.0；具体范围见[许可说明](../LICENSING.md)。所有代码与实验均以开发性、有限范围为前提。

## 第一部分：工程基础

1. [为什么 AI 辅助科研不能只依赖对话历史](01-research-context.md)
2. [如何利用 GitHub 构建可持久化的科研工作空间](02-github-workflow.md)
3. [AI 科研 Agent 的任务生命周期与执行状态管理](03-agent-task-lifecycle.md)
4. [Task 与 Attempt 分离：解决重复执行与过期结果问题](04-task-attempt.md)
5. [如何构建云端 AI 与本地 WSL 的混合科研工作流](05-wsl-hybrid.md)
6. [从实验日志到可信证据：版本绑定、哈希与验证回执](06-evidence-verification.md)

## 第二部分：科研证据与验证

7. [为什么实验执行成功不代表科研结论成立](07-success-not-conclusion.md)
8. [如何构建独立 Oracle 与差分验证机制](08-independent-oracle.md)
9. [科研证据中的支持、反驳与 UNKNOWN](09-support-refute-unknown.md)
10. [当科研证据失效：两个公开科研案例](10-evidence-evolution.md)

## 第三部分：原创性反证与研究治理

11. [如何设计同语义强基线，避免虚假的性能优势](11-strong-baselines.md)
12. [EGAR 与增量视图维护：一次不利比较的技术复盘](12-ivm-negative-result.md)
13. [反例引导研究：如何主动推翻自己的技术假设](13-counterexamples.md)
14. [AI 辅助专利查新与反向创造性审查](14-prior-art-review.md)
15. [为什么停止一个 AI 科研项目的论文与专利研究](15-research-exit.md)

推荐先阅读11、12、15篇，再按顺序理解工程实现。第10篇为历史探索性审查，选定数据已按固定公开版本重新核对；不代表独立重执行。项目边界见[发布说明](../docs/release-notes.md)。
