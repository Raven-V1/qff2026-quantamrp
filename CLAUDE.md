# Project instructions for Claude

Hackathon: Qiskit Fall Fest 2026 (QubitHUB), Challenge 1 Rover Energy. Team QuantaMRP, solo: Carlos Erick Velazquez Villaseñor.
Deadline: Mon Nov 30, 2026, 8:00 AM America/Chicago (upload to Google Drive folder Challenge-01_QuantaMRP).

Read first, every session: the action plan doc https://claude.ai/artifact/Y2FKii8ZD9nwF1KbYJzfzh (Status, Timeline, Technical plan, Rules checklist, Decisions log). Update its Status and Decisions log when something changes.
Official sources: https://github.com/qubithub/qubithub-hackathon-2026 (RULE.md, EVALUATION.md, CONTRIBUTING.md, challenges/Qiskit_Fall_Fest_2026_Challenge_1_Rover_Energy.pdf).

Hard rules:
- Official BorealTC subset only (python branch, data/borealtc). Recording-level splits. Not Vulpi.
- Fit preprocessing on training only; select on validation; freeze before any test run; record the commit.
- Seeds 11, 23, 37 for everything stochastic; report every run, mean and std.
- The quantum (Qiskit) output must choose the route. Record invalid outputs; report before/after any repair.
- No claims of measured battery savings, Mars data, or quantum advantage.
- Disclose AI assistance in the report.
- Carlos is still learning Python: explain non-obvious code and keep it readable.
- No em dashes in any text written for Carlos or the report.
