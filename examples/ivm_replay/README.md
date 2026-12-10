# Bounded same-semantics replay

Synthetic data only. The historical probe compares a single fixed positive obligation with all members/analyses valid, varying only pair labels. This is not full EGAR semantics or a runtime benchmark.

Python 3.10+ (standard library):
```bash
python examples/ivm_replay/sqlite_baseline.py examples/ivm_replay/matrix.json /tmp/egar-sqlite-results.json
```

Optional Node.js 18+:
```bash
node examples/ivm_replay/replay.mjs
```

Expect 15 trajectories, 33 updates, no failures, and logical event reads 291/11/11, 4971/11/11, 81291/11/11. These are historical expected counts, not new execution evidence. Different query plans and environment versions may be legitimate. Both runs replay the same synthetic trajectories; not independent scientific samples. The SQLite version uses both triggers and index maintenance, so do not infer comparative elapsed performance. The JavaScript code exposes all logical counters; no actual DBSP engine executed.
