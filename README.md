# EGAR — Evidence-Gated Research

**A repository-centric toolkit and technical writing series for evidence-gated AI-assisted research.**

> Development-only teaching prototype · Maintainer: Hespethorn · Software: Apache-2.0 · Original prose: CC BY 4.0.

EGAR explores a practical question: how can an AI-assisted workflow preserve actual execution evidence, validate state transitions, reproduce a bounded comparison, and stop when a research hypothesis fails? It is a teaching prototype, not an autonomous scientific validator or a production distributed scheduler.

EGAR 是一套围绕版本化任务、执行尝试、验证回执与研究退出规则组织的工程实践。原论文与专利方向已关闭；本仓库保留可复现示例、负面研究证据及技术博客，不宣称已经建立独立学术原创性或专利创造性。

## What is implemented

| Module | Responsibility |
|---|---|
| [Ledger](src/ledger.py) | Local Git-backed state, expected-old CAS, mandatory dependency invalidation |
| [Execution](src/execution.py) | Task generations, attempts, return intake, receipt acceptance |
| [Verification](src/verification.py) | Deterministic fixture verification of stored bytes and bindings |
| [Scheduler](src/scheduler.py) | Bounded, local claim/return/verify cycle |
| [Transport](src/transport.py) | Bounded canonical offline packages and result binding |
| [Offline runner](src/offline_runner.py) | Synthetic identity-function runner with checkout observation |

The trust boundary is explicit: trusted local controller/Git writers, runner-reported environment, fixture-only oracle. See [architecture](docs/architecture.md) and [limitations](docs/limitations.md).

## Quick start

Python 3.10+ and Git; no third-party Python runtime dependency. Node.js 18+ is optional for the logical-counter replay. Run from repository root in an isolated environment using synthetic data.

```bash
python3 -m unittest discover -s tests -v
python3 -m examples.local_fixture
python3 examples/ivm_replay/sqlite_baseline.py examples/ivm_replay/matrix.json /tmp/egar-sqlite-results.json
```

Unified local check: `python3 scripts/verify_candidate.py`. It checks local documentation links, runs the base tests/demo/SQLite replay and optionally Node, saving outputs outside the repository. It performs no network access or publishing.

## Evidence, not just a success story

Two historical preparation snapshots were replayed in WSL by the maintainer: 44/44 unit tests, local example VERIFIED, SQLite 15/15 trajectories and 33 updates. The later run took 1.665 s for unit tests. Raw report bytes were not independently received; neither run establishes a new test of this exact publication snapshot. See [validation record](docs/validation.md).

In one bounded, fixed-semantics comparison, ordinary incremental counts and the candidate witness method both read 11 relation entries per group of updates; full scans read 291, 4,971 and 81,291. These are logical counts, not elapsed time. The exclusive algorithm advantage was not established. Read [negative results](evidence/negative-results.md) and [replay instructions](examples/ivm_replay/README.md).

## Technical writing

[15 Chinese articles / 中文技术博客目录](blogs/README.md)

- Engineering: repository recovery, Task/Attempt, bounded scheduling, offline execution and receipts.
- Verification: scientific validity, reference oracles, unknowns and public case studies.
- Research decisions: equal-semantics baselines, counterexamples, prior-art review and exit.

Start with [the negative comparison](blogs/12-ivm-negative-result.md) or [the research retrospective](blogs/15-research-exit.md).

## Research templates

[Protocol](templates/research_protocol.md) · [Evidence manifest](templates/evidence_manifest.json) · [Claim register](templates/claim_register.json) · [Prior-art review](templates/novelty_review.md)

## License and limitations

[Licensing](LICENSING.md): [Apache-2.0](LICENSE) for software and [CC BY 4.0](LICENSES/CC-BY-4.0.txt) for original prose, subject to the stated exceptions for third-party material and facts. See [release notes](docs/release-notes.md). EGAR is a bounded teaching prototype; the historical paper and patent directions are closed. No production readiness or scientific originality is asserted.
