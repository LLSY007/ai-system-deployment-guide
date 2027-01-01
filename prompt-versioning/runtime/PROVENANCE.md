# Source and scope
- Base repo revision: c1dbdea02ff854f652cf4cd51280684de1c06426.
- The snapshot engine originates from the project's owner-commissioned M04-P01 v0.1.0 and the same internal project team's fixes through v0.1.3; the original package declared MIT. The owner authorized the scoped MIT license for the project implementation in this runtime. The original v0.1.3 core bytes are pinned below; the sole core-source change is the import path pointing to the unchanged vendored parser.
- Original lib/snapshot.mjs SHA-256: 8cb06f4e3a25fec964bb7391d2d77ebcb7d1b830aa96e3238e1fdeefeed2feba.
- Original bin/m04-snapshot.mjs SHA-256: 1be6d33a04b277f3bf324275cd32569e9833187d08087fed0f67c3d3ffbadda6.
- Original v0.1.3 snapshot contract and behavior retained; runtime wrapper includes the independent byte-pinned restore and deterministic reference receipt-reader adapters. No model calls or evaluator execution.
- YAML 2.9.1 original ISC license and all 155 vendored source/package files retained. Full dependency digest list is VENDOR.sha256.
- Development candidate; Windows and a real Agent host not yet verified. Scope is limited to local synthetic test cases; see README.md.
