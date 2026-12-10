# Public source recheck — 2026-12-10

Source verification for the technical writing series, not a new formal experiment.

## Herbold et al.
Publisher HTML for [DOI 10.1007/s10664-021-10083-5](https://link.springer.com/article/10.1007/s10664-021-10083-5) confirms the authors' report of 43 issues lost following a labeling-tool bug and correction. The public repository `sherbold/replication-kit-2020-line-validation` was read at three exact commits; stored text output from zero-based notebook cells 15 and 19 was checked.

| Public commit | Notebook blob | Stored kappa | Bugfix count |
|---|---|---:|---:|
| a1ef3ace3127ce9414810d4962ed01d50317fbb1 | aad4cf3ae18cc085785687d0c071d570ca3e4ac9 | 0.6548243587291142 | 71992 |
| e53ef718677294176bc0986b4f1a6cff5d18271e | 9a951da49ea93106fc24fd095ef96ab8f5543c12 | 0.6676209461732735 | 72774 |
| 2e5b9f1a005dd4cf4c27c9ed1e0862a7edc20c57 | 2e093bd8dca5e6aa30ff7830851070c0505592a3 | 0.6676491470176958 | 73056 |

All three trees identify Replication-Notebook.html as blob 8aa7ecf07bb0db2f9d3093d180b9d0a77aed267a; its fetched text contains kappa 0.6548243587291142 and Bugfix count 71992. No Notebook execution. No inference about official current HTML role, downstream erroneous use or the validity of published conclusions.

## Defects4J
Public repository `rjust/defects4j`, fixed commits 01f13c69425fb8a0db290d12b1d48da1641bf6a9 and 640a67c247e469d8f44b4b633d224c8cf9c9f885. Both READMEs and the Lang active-bugs.csv / deprecated-bugs.csv were fetched. Blob IDs:

| Version | Active CSV | Deprecated CSV | Active / deprecated |
|---|---|---|---|
| v2.0.0 | 19f50eba9a1ba07821cb20a1454d9e085ac1e7b3 | f0428971308d5980969719a7e65029e9cd4a6b44 | 64 / 1 |
| v3.0.0 | 6218f01767dabc9f23d78debac0baec3697d10d3 | 716434ed41e91f0446b97ad816e96e12ee622416 | 61 / 4 |

65 identifiers match, 18/25/48 change status, zero unchanged buggy/fixed revision pairs. No Java execution. No causal, downstream misuse, prevalence or performance inference.

## Limits
This recheck uses public data and document retrieval, not an independent human adjudication. No raw third-party datasets copied into EGAR. Blog 10's selected figures are rechecked; this is not independent human adjudication or evidence of downstream error.
