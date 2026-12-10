# Reproducibility

Use Python 3.10+ and Git; optional Node.js 18+. Run from an isolated checkout with synthetic data only. Do not upload private logs, environment files or sensitive inputs.

```bash
python3 scripts/verify_candidate.py
```

The script verifies relative Markdown link targets, runs base unit tests, the local fixture and bounded SQLite replay. If a suitable Node runtime is present it replays the logical counters; otherwise it records SKIPPED_OPTIONAL. Outputs and SHA-256 log digests stay in a fresh temporary sibling-independent directory reported by the script. It writes no source changes, uses no remote service, and does not publish results.

To execute only the negative-result example, see [the example guide](../examples/ivm_replay/README.md). Expected 15 trajectories, 33 events, zero failures; actual query plans may differ with SQLite version. A test expectation is not an actual test outcome.

Record exact tested commit, source modifications, Python, Git, SQLite and optional Node versions, commands, exit status, logs and results. A separate execution environment is not an independent implementation or independent human review. Preserve failures and distinguish coverage from scientific acceptance. For baseline status see [validation](validation.md).
