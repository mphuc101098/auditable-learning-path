# P3 research Graph materialization

Exactly 100 prescribed Graph draw records were materialized with master seed `20261014`: 20 each for `MISSING6`, `EXTRA6`, `REVERSE6`, `PARTIAL_LOW3`, `PARTIAL_HIGH9`. Every draw started from the same immutable 28-node/29-hard-edge source; five `supports` edges were excluded from the hard-edge input. The accepted operations follow the frozen sequence and exact counts. No seed replacement, edit reduction or favorable-Graph selection occurred.

There were 100 unique derived hashes in this run, 20 per treatment; the archive logic would retain duplicate seeded draws if any occurred. All 100 payloads, 100 operation logs and 100 per-draw provenance sidecars reside under this Gate P directory. A write-once `complete.json` marks the verified set; `checksums/materialize_verification.json` lists every record SHA-256. A 305-entry local snapshot ZIP, `graph_archive_snapshot.zip`, has SHA-256 `2252191ce42428192f2a380f2508556dcc298b9d872eb8dec6388332565eb9e4`, with 0 entry mismatches on re-read. It is on the same volume, so it is not disaster-recovery backup.

These are Graph-only pre-execution artifacts, not learner or policy experiments. All 98 experimental cells remain `NOT_EXECUTED`.
