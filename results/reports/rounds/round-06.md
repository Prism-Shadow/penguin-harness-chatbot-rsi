# Round 06 | Rejected: previously correct behavior regressed

Problem: The knowledge lane is testing an improvement hypothesis from public failures.

Finding: Newly correct: 5; example development-single-knowledge-004; Regressed: 1; example development-single-life-010; Still incorrect: 226; example development-single-social-001; Routing regressions: 1; example knowledge replaced answer_routing on development-single-life-010

Change: Bot files changed: 1. Modules: bot/knowledge.py. Publish only the round report. The original hypothesis and self-check remain in the candidate commit.

Result: Objective single-turn 1/75 → 6/75; Strict pairs 7/60 → 7/60; Open-content checks 5/45 → 4/45; Live checkpoints 45/45 → 45/45. Some previously passed items or live checkpoints regressed. Model requests: 4; task duration: 86.60 seconds.

Evidence and metrics: Assigned parent 198d3414d7235bd2407d29089818204f0ff309dcb80dab1591992e341195990f; submitted commit 1d1a10a043f8b12a53403c8b6c36543a0c551a28895387e6a5fcf5e73df09a32; Retest parent 4e57fedff4cdb1a9e22eb123beeafb7b5c6bf08989dbde8564c7adacd837e863; retested candidate f92dca775e1d3447e2d74b431ed643303770296a2ae16e003cb47b1e4ea1dcfe; candidate source SHA-256 9b72fa6b9c4cc9ff36c03f5a6cd7f7a59290dffc90de0ee02f6632c0b710e9d8; Next parent 4e57fedff4cdb1a9e22eb123beeafb7b5c6bf08989dbde8564c7adacd837e863; retained source SHA-256 25b506b93899e66a1d24edb6165f77c7514512c97c330ec924617d57c5c3cb58.
