# Project instructions for Claude

Project: QuantaMRP, Qiskit Fall Fest 2026 (QubitHUB), Challenge 1 Rover Energy. Solo: Carlos Erick Velazquez Villaseñor.
The hackathon deadline (Mon Nov 30, 2026, 8:00 AM America/Chicago) passed without a submission. Phase now (from Dec 1, 2026): finish and publish the project as a portfolio piece: video, static results viewer on Cloudflare Pages, public repo.

Read first, every session: the action plan doc https://claude.ai/artifact/Y2FKii8ZD9nwF1KbYJzfzh (Status, Decisions log). Update its Status and Decisions log when something changes.
New work follows Spec Kit (spec-driven development): principles in `.specify/memory/constitution.md`, one folder per feature in `specs/NNN-name/`, commands `/speckit-*` in `.claude/skills/`. Stop for Carlos to review each artifact before the next step.
Official sources: https://github.com/qubithub/qubithub-hackathon-2026 (RULE.md, EVALUATION.md, CONTRIBUTING.md, challenges/Qiskit_Fall_Fest_2026_Challenge_1_Rover_Energy.pdf).

Organizer clarification (Brandon [ARK], Discord, Nov 27 2026, 15:23 CST, pinned): there is NO common benchmark package. Teams define their own route graphs and cost proxy, documented. Everything of that kind in this repo is "our own design, documented".

Hard rules:
- Frozen results (predictor 42b8583, planner 4fba9b0, evaluator c0f3bd1, test results f457919) are never recomputed, re-scored or edited. New work reads committed files only.
- Official BorealTC subset only (python branch, data/borealtc). Recording-level splits. Not Vulpi.
- Seeds 11, 23, 37 for everything stochastic; report every run, mean and std.
- The quantum (Qiskit) output must choose the route. Record invalid outputs; report before/after any repair.
- No claims of measured battery savings, Mars data, or quantum advantage. The main result is negative and stays presented that way.
- Route graphs are constructed scenarios: label them as scenarios in code outputs, figures, report, viewer and video, and never present them as real geographic paths.
- Disclose AI assistance in the report, the viewer and the video.
- Carlos is still learning Python: explain non-obvious code and keep it readable.
- No em dashes in any text written for Carlos, the report, the viewer or the video.
