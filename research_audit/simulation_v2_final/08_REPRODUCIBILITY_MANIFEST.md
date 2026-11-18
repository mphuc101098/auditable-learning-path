# Simulation V2 reproducibility manifest

Status: `FINALIZED_ARCHIVE / FROZEN_ANALYSIS_COMPLETE`.

- Run ID: `2834b46361280021aa9aaa9d9827c752367b3d60cf4111b00b5d67c08eb3737e`.
- Master seed: `20261014`.
- Frozen schedule: 98 cells, 7,840 checkpoint identities.
- Adapter SHA256: `db3d7525cd36ec81385c324a2536a1f89b9e26107d6593aed1a083302c164fe2`.
- Runner SHA256: `a646b8346c34ea232da6d9d8e8a88db2e036fa5e0ba3a66c5e7eea92233e4268`.
- Guard SHA256: `d1538a97b8e175488845ac5a8b13b70a38e7cd757f14bff15fd05fc19ef52bf5`.
- Attestation SHA256: `e7922cc46bc365fda50007ba12a0853380a360e1fcdee9873085aa01ad234b1c`.
- Source manifest SHA256: `9e79d3240fe65954d3b8e253cda54461eccec0ff41615007188bcb9018a3c6f7`.
- Original Graph SHA256: `baa46bb6dd54ac09a28dd5ea82d4745da86167a8433969bcc6d53b3a371b7769`.
- Local and both backup completion-marker SHA256: `17dbe4c0376b9ea35a79ca03b3eb7eff10adc2daa28004fdbb6a50445c1835d0`.
- PO-01 handoff digest, independently rechecked: `17dbe4c0376b9ea35a79ca03b3eb7eff10adc2daa28004fdbb6a50445c1835d0`.
- H01-H16 write-once statistical artifact SHA256: `9fbef8d0865448453a0fb7047ad2433926ae605b6e82fd35bd32145a9fd7b74e`.
- Frozen statistics source SHA256: `abc640c2e8fa9402b826e03321e923e4e41f7a2bbc1eb06b83d009c2ae737b65`.
- Frozen analysis adapter SHA256: `bb34c4edbe9a2321b5ee9326738e7d51207696870d42a62b6989f9623bc9bf99`.
- Exact H/exploratory evidence JSON SHA256: `3f18319557a46f934cd9066340455aa023a4965342841796353ab6c00f55934c`.
- Full 98-cell policy summary CSV SHA256: `48172013c5602a949ba040ad2c0ffc862b25d2d58565d73dda1e1b52bb2b8f3e`.
- Bootstrap plan SHA256: E80 `b461208e809e25cbf6a8ab9d834e7dc0d881ee57aaf017715224282061c36391`; G20 `e9311b8bcc169eb0a8ca8ee2ece15c685f6fb6fc62c23af2bb68600478cc8685`.
- Executed non-sampling analysis wrapper SHA256: `6921203cc6db239e8ab330305b5ee1b7bb3461b6ea30f7fd6cafe413f025474e`.
- Executed descriptive aggregator SHA256: `f959a19e4ae9f8ae0bd9f9b6e653e9c61f273259d9a12efc7ee90b660d1a318e`.

The production runner and the independent non-sampling analysis both returned exit code 0 after deep verification. The outcome archive, local completion marker, two backup markers, frozen analysis artifact and report outputs are distinct evidence. The machine-readable values and bootstrap plans, rather than rounded manuscript text, are authoritative for reproduction. The wrapper's `ARCHIVE_FULL_INSPECT_PASSED` print precedes its PO-01 call and is only a mislabeled progress message; the successful PO-01 call and write-once analysis save are the actual full-inspection evidence.
