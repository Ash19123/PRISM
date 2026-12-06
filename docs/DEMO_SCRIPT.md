# Demo script (~6 minutes)

Pre-flight: `scripts/run.ps1`, open http://localhost:5173. The committed run loads automatically.

1. **Command Center (0:00).** "PRISM takes a pinned commit and produces proof-carrying tasks." Point at the pinned SHA
   (`cf19179e…`), the stat tiles (9 proposed → 5 accepted / 4 rejected, 5/5 certified, Harbor 5/5 valid) and the
   Docker/Harbor/LLM status (LLM: *not configured* — shown honestly).
2. **Pipeline Observatory (0:45).** Walk the 16-stage graph; click stage 12 to show mutation logs; click stage 7 to
   show the novelty rejection log. Everything streams from persisted events.
3. **Repository Intelligence (1:30).** Real AST facts: 17 modules, 81 classes, 588 test functions, extension points.
   Observed facts are separated from LLM interpretation (empty — no LLM).
4. **Feature Task Studio (2:15).** Open an accepted task (patch + tests + acceptance criteria). Then open
   `choice-ignore-case`: rejected with the exact doc line that already states the capability.
5. **Proof Laboratory (3:00, centrepiece).** The 5×7 check matrix, all CERTIFIED. Open PRISM-005: mutation 26/30,
   survivors listed. Mention that its first attempt was 73% and was rejected until tests were strengthened. Show
   "seal verified".
6. **Diversity Engine (4:15).** Heatmap; click `option-conflicts-with × option-mutually-exclusive` → duplicate reasons.
7. **Harbor Export Center (5:00).** Package tree, nop = 0.0, oracle = 1.0, the exact Harbor command, log tail, `.zip`.
8. **Verify yourself (5:40).** Terminal: `python scripts/verify_certificate.py` and one `harbor run … -a oracle`.

Fallback if Docker is slow: skip START GENERATION; the UI is fully populated from the snapshot.
