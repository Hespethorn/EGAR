# Limitations

- Development-only prototype: trusted controller and local Git writers, 1 MiB artifact/input bound and full snapshots in Git; not a scalable artifact store.
- Fixture verifier checks deterministic identity output and binding, not arbitrary scientific claims. Runner-reported environment is not attestation.
- Strict current-generation intake, no general stale-result preservation or selective requalification, no distributed exactly-once or production security guarantee. Local leases are not universal execution isolation.
- Historical operation counts are not timing measurements. Replays reuse the same finite synthetic trajectories, not independent formal samples. No full IVM/DBSP engine or general semantics comparison.
- Earlier preparation snapshots have maintainer-reported WSL replays, not independent receipt bytes or a newly executed validation of this exact publication snapshot. See [validation](validation.md).
- No claim of academic novelty, paper readiness, patentability or freedom to operate. Licensing is scoped in [LICENSING.md](../LICENSING.md); cited material retains its own rights.
