# QuantaMRP Constitution

## Core Principles

### I. Frozen Results Are Read-Only

- The frozen pieces MUST NOT be recomputed, re-scored, retuned or edited: split `4ab5899`,
  planner `4fba9b0`, predictor `42b8583`, evaluator and test code `c0f3bd1`, test routes
  `92ed045`, test reference rates `922fcad`, test scores `f457919`.
- New features (viewer, video, site) MUST read committed result files only. They MUST NOT run
  the predictor, the QUBO or QAOA planner, or the evaluator.
- Any change to report text after the results MUST be prose only, and MUST be listed as a
  post-result change in report section 12.

Rationale: the value of the project is a pre-registered, frozen comparison. Touching it after
the fact would make the test results untrustworthy.

### II. Honest Framing

- Nothing (report, README, viewer, video, posts) MUST claim measured battery savings, Mars
  data, or quantum advantage.
- The main result is negative and MUST be presented that way: QAOA matched the exact optimum
  where a route existed, random sampling with the same shots did as well, and the budgets left
  almost no feasible mission.
- Route graphs MUST be labelled as constructed scenarios wherever they appear, and costs MUST
  be labelled as a charge proxy in presumed A·s, not energy.
- Every displayed number MUST trace to a committed file, with the file path shown or linked.

Rationale: honest negative results are the scientific core of the work and its credibility.

### III. Reproducible From Committed Files

- Every stochastic step uses seeds 11, 23 and 37; every run is reported, with mean and std.
- Any build step for new features (data export, site build) MUST be a script in `scripts/`
  that is deterministic: two runs on the same commit produce byte-identical output.
- `python -m unittest discover tests` MUST pass before every commit that changes code.

Rationale: a reader must be able to repeat everything from the repository alone.

### IV. Readable Code for a Learner

- Carlos is learning Python and web code. Non-obvious code MUST carry a short comment that
  explains why, not only what.
- Prefer the plainest working approach over clever or framework-heavy code.
- Logic that transforms data (exports, filters, labels) MUST have unit tests on tiny,
  hand-checkable inputs. Those inputs are never used for results.

Rationale: the repository is also a learning record; code Carlos cannot read is a liability.

### V. Static and Simple Publishing

- The public site MUST be static files only (HTML, CSS, JS, JSON, images, the PDF), served from
  Cloudflare Pages. No server-side code, no database, no runtime API calls.
- No secrets, tokens or personal paths in the repository or the built site.
- Each site file MUST stay under 25 MiB (Cloudflare Pages limit), and the site MUST work with
  JavaScript reading local JSON only.
- New dependencies MUST be justified in the feature plan; the Python pipeline environment
  (`requirements-lock.txt`) MUST NOT change.

Rationale: static hosting is free, fast and cannot drift from the frozen results.

### VI. Attribution and Disclosure

- AI assistance MUST be disclosed in the report, README, viewer and video.
- Dataset (BorealTC) and library licenses MUST be credited; original code stays MIT.
- The video MUST state that it is a narrated screen recording made with AI assistance and that
  Carlos does not appear on camera.

Rationale: required by the challenge rules and by honesty about who did what.

## Data and Publication Constraints

- Data: official BorealTC subset only (`python` branch, `data/borealtc`, commit in
  `manifests/borealtc_commit.txt`), recording-level splits, never Vulpi. Raw data is not
  committed and not published on the site.
- Language: all public text in English. No em dashes in any text written for Carlos, the
  report, the viewer or the video.
- The repository MUST be public before the site links to commits or files in it.

## Development Workflow

- New work follows Spec Kit: specify, clarify, plan, tasks, analyze, implement, converge, with
  one folder per feature in `specs/NNN-name/`.
- Carlos reviews each artifact (spec, plan, tasks) before the next step starts.
- Commits use the identity "Carlos Velazquez" <252941306+Raven-V1@users.noreply.github.com>
  and disclose AI co-authorship in the commit trailer.
- The action plan doc's Status and Decisions log are updated when something changes.

## Governance

- This constitution overrides other practices for new work in this repository. `CLAUDE.md`
  MUST stay consistent with it.
- Amendments: proposed in writing, approved by Carlos, recorded with a version bump and date.
- Versioning: MAJOR for removing or redefining a principle, MINOR for a new principle or
  section, PATCH for wording.
- Compliance: every plan has a Constitution Check against principles I to VI; a violation is
  allowed only with a written justification in the plan's Complexity Tracking.

**Version**: 1.0.0 | **Ratified**: 2026-12-01 | **Last Amended**: 2026-12-01
