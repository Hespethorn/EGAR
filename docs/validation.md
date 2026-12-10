# Validation record

## Historical preparation snapshots

The maintainer reported two WSL replays of earlier preparation snapshots; the initial inventory was also checked against the source blob allowlist. The original private history is not part of the publication payload.

| Check | Initial run | Later unified check |
|---|---|---|
| Python / SQLite | 3.10.12 / 3.37.2 | 3.10.12 / 3.37.2 |
| Base unit tests | 44 passed, 1.922 s | 44 passed, 1.665 s |
| Local synthetic example | VERIFIED | VERIFIED |
| SQLite trajectories / events | 15 / 33, zero failures | 15 / 33, zero failures |
| EXISTS plan | covering index pair_j | covering index pair_j |
| Forced scan | SCAN pair | SCAN pair |
| Optional Node replay | not reported | not reported |

The [redacted structured receipt](../evidence/candidate-replay-receipt.json) preserves the later reported result. Raw report bytes and logs were not independently received; exact private commit identifiers and host-specific details are excluded. These are maintainer-reported historical runs, not new independent tests of this exact publication snapshot. No formal research samples or production certification.

## Validate this checkout

Run the [unified local check](reproducibility.md) against the exact checkout. Record actual results and revision separately; expected test counts are not measured outcomes.
