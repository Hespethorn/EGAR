# Architecture — trusted local development fixture

The core is intentionally small and standard-library-only. The main source checkout and local runtime ledger are separate. A local ledger reads a schema-2 snapshot from refs/heads/ledger; it does not store task state in README or the main source branch.

```mermaid
flowchart TD
  T[Register task and generation] --> A[Claim attempt via CAS]
  A --> R[Local runner or offline package]
  R --> E[Check current binding and store returned bytes]
  E --> V[Derive fixture receipt]
  V --> P[Recheck receipt and current version; CAS publish]
  T --> D[Invalidate mandatory descendants on generation change]
  D --> P
```

## State boundaries

| Record | Active fields and role |
|---|---|
| Task | generation, input/protocol SHA-256, dependency generations, state, evidence/receipt pointers, attempt budget |
| Attempt | task binding, attempt/runner/environment identity, nonce, deadline, returned evidence and close reason |
| Evidence | exact manifest and base64-encoded bounded bytes |
| Receipt | evidence digest, verifier version, verdict and reason |
| Event | accepted lifecycle transition metadata |

The local publication path is hash-object, mktree, commit-tree and update-ref with expected-old. A failed CAS does not publish its candidate snapshot; re-read before retry. All writers are trusted. Mandatory upstream dependencies require VERIFIED state at registration and are transitively invalidated when the upstream generation changes.

## Runtime behavior and limits

Task READY is not an active attempt; attempt RETURNED is not task VERIFIED. Acceptance rederives the receipt from persisted bytes and rechecks generation and dependencies. The fixture verifier expects returned bytes to match the input digest. Existing evidence history may remain after invalidation; a first stale return is rejected before storage. The scheduler prioritizes durable returns, then expired claims, then new tasks; bounded retries and waiting are not completion.

Offline transport binds the exact package and observed checkout, environment profile and return digest. Its first return is rejected after the controller deadline; the local scheduler's lease is not a universal hard real-time boundary. Runner observations are not attestation. Data sizes are bounded, snapshots embed data in Git, and arbitrary concurrent or malicious remote actors are outside the model.

See [execution](../src/execution.py), [ledger](../src/ledger.py), [transport](../src/transport.py), [scheduler](../src/scheduler.py) and [limitations](limitations.md).
