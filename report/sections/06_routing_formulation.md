# 6. Routing formulation

> Draft. The route optimizer described here is implemented (`src/qff/`) and its settings are frozen at commit `4fba9b0` (Nov 27, 2026). The planner results quoted in this section come from **validation missions with interim edge costs**, produced before the cost predictor was frozen (Section 5). The planner was later run with the frozen predicted costs on the test missions; those results are in Section 10, and none are given here. The graphs, missions and cost proxy are **our own design, documented**; the graphs are constructed scenarios, not real geographic paths.

## 6.1 From predictions to a route

The pipeline connects learning to planning in this order:

1. For each edge, collect the inputs known **before** the trip.
2. The predictor turns them into a predicted cost $\hat{c}_e$.
3. The predicted costs and mission rules define a function of binary variables to be minimized.
4. Qiskit runs QAOA on that function (Section 7).
5. Measured bit strings are decoded, checked and ranked, giving one route or an invalid result.
6. Only then are reference costs used, to evaluate the route.

The exact classical control receives the same values $\hat{c}_e$. On a scenario edge the inputs known before the trip are its terrain and its length.

## 6.2 Symbols

| Symbol | Meaning |
|---|---|
| $V$, $E$ | Nodes and directed edges of the graph |
| $E_a$ | Allowed edges: $E$ without the blocked edges |
| $\text{out}(v)$, $\text{in}(v)$ | Allowed edges leaving and entering node $v$ |
| $s$, $t$ | Start and destination, assumed different |
| $W$ | Required waypoints other than $s$ and $t$ |
| $\hat{c}_e$ | Predicted cost of edge $e$, in proxy units, assumed nonnegative |
| $\tau_e$ | Travel time of edge $e$ |
| $\beta$, $\rho$ | Effort allowance and reserve |
| $U$ | Usable budget |
| $T$ | Time limit |
| $x_e$ | Binary variable: 1 if edge $e$ is selected |
| $A$ | Penalty weight |
| $Q$ | Pairs of nodes $\{u, v\}$ joined by allowed edges in both directions |

Table 6.1. Symbols. Numerical values come from each scenario file: lengths in metres, effort in ampere-seconds (presumed), time in seconds.

## 6.3 Objective

Among all feasible routes $\mathcal{F}$, choose the route $P$ with the lowest total predicted cost:

$$
P^{*} = \arg\min_{P \in \mathcal{F}} \sum_{e \in P} \hat{c}_e
\tag{6.1}
$$

A route is feasible if it satisfies every rule in Section 1.4.

## 6.4 Decision variables

There is one binary variable for each allowed directed edge:

$$
x_e \in \{0, 1\} \quad \text{for every } e \in E_a,
\qquad
C(x) = \sum_{e \in E_a} \hat{c}_e \, x_e
\tag{6.2}
$$

A blocked edge gets no variable, so no output can select it. Without extra variables, the number of qubits equals the number of allowed edges.

## 6.5 Flow conservation

A route leaves the start once more than it enters it, enters the destination once more than it leaves it, and leaves every other node as often as it enters. This is **flow conservation**, written as a penalty:

$$
\Phi(x) = \sum_{v \in V} \left( \sum_{e \in \text{out}(v)} x_e \; - \sum_{e \in \text{in}(v)} x_e \; - b_v \right)^{2},
\qquad
b_v =
\begin{cases}
+1 & v = s \\
-1 & v = t \\
\phantom{+}0 & \text{otherwise}
\end{cases}
\tag{6.3}
$$

## 6.6 Required waypoints

Each required waypoint must be entered exactly once:

$$
\Omega(x) = \sum_{w \in W} \left( \sum_{e \in \text{in}(w)} x_e - 1 \right)^{2}
\tag{6.4}
$$

The start and destination are left out of $W$ because every route visits them. Visiting waypoints in any order is our assumption.

## 6.7 The QUBO and the penalty weight

The function to minimize adds both penalties to the cost:

$$
H(x) = \underbrace{\sum_{e \in E_a} \hat{c}_e \, x_e}_{\text{predicted cost}}
\; + \; A \underbrace{\sum_{v \in V} \Big( \sum_{e \in \text{out}(v)} x_e - \sum_{e \in \text{in}(v)} x_e - b_v \Big)^{2}}_{\text{flow conservation } \Phi(x)}
\; + \; A \underbrace{\sum_{w \in W} \Big( \sum_{e \in \text{in}(w)} x_e - 1 \Big)^{2}}_{\text{waypoints } \Omega(x)}
\tag{6.5}
$$

$H$ contains only single variables, products of two variables and a constant, so it is a QUBO. We choose

$$
A > \sum_{e \in E_a} \hat{c}_e
\tag{6.6}
$$

**Why this is enough.** $\Phi$ and $\Omega$ are sums of squared whole numbers. A selection that breaks at least one of these equalities has $\Phi + \Omega \ge 1$, so $H \ge A$, because costs are not negative. A selection $y$ that satisfies all of them has $H(y) = C(y) \le \sum_e \hat{c}_e < A$. Therefore, if at least one selection satisfies all the equalities, every minimum of $H$ satisfies them.

The bound can be computed before any route is known. The frozen planner uses $A = \sum_e \hat{c}_e + 1$. Section 6.13 reports what happened when we tried smaller values.

The argument needs $\hat{c}_e \ge 0$. Some models, such as linear regression, can output negative numbers. This was settled before the test runs: only a predictor whose rates are positive for every terrain was eligible (Section 5.5), and the code refuses any other rate (Section 5.2).

## 6.8 What the penalties do not guarantee, and the fix we adopted

Satisfying (6.3) and (6.4) does **not** make a selection a valid route.

- **Detached cycle.** A closed loop separate from the route enters and leaves each of its nodes equally often, so $\Phi$ stays zero. If the loop contains a waypoint, it also satisfies that waypoint's penalty, although the route never goes there.
- **Cycle touching the route.** A selection that leaves a node, loops, and returns to it also keeps the flow balanced, but it breaks the no-cycle rule.

This matters most with waypoints. Take a mission with one waypoint $w$. Let $P$ be a path from $s$ to $t$ that misses $w$, and $K$ a loop through $w$. If the two share no edge, together they satisfy every equality, so $H = C(P) + C(K)$. If this is lower than the cost of every valid route through $w$, **the minimum of $H$ is invalid, however large $A$ is.**

**We saw this happen.** On validation mission `grid3x3_s11_m0` (start I, end B, waypoint D) the lowest value of (6.5) over all 8192 bit strings was the path I, H, E, B plus the two-node loop E, D, E through the waypoint. It never travels through D on the way to B, yet it breaks no equality. Its value was 396.4 A·s (presumed), against 617.8 A·s for the cheapest valid route.

**The fix.** We add a penalty for using both directions between two nodes:

$$
\Lambda(x) = \sum_{\{u, v\} \in Q} x_{uv} \, x_{vu}
\tag{6.7}
$$

$$
H_{\text{frozen}}(x) = H(x) + A \, \Lambda(x)
\tag{6.8}
$$

where $H$ is (6.5). Each pair counts once. In the code this is the setting `forbid_two_cycles`.

- A valid route visits no node twice, so it never uses both directions of a pair. The term adds exactly zero to every valid route, and the argument for (6.6) still holds.
- It needs no extra qubits. On the four validation missions the transpiled circuits also kept the same depth and two-qubit gate count, because the flow penalty already couples each pair.
- It does **not** exclude loops of three or more nodes. The decoder still detects them.
- With the term, an exhaustive check found that the lowest value of $H_{\text{frozen}}$ is a valid route on all four validation missions (interim costs). This does not prove it for other missions or other costs.

We adopted this term **after seeing the validation results**. It corrects a weakness of the formulation that this section had already predicted; it is not a tuning choice.

Two other extensions were considered and are not used:

1. Penalize choosing two edges that leave the same node, and give no variable to edges leaving $t$. The added term is

$$
A \sum_{v \in V} \; \sum_{\substack{e, f \in \text{out}(v) \\ e < f}} x_e \, x_f
\tag{6.9}
$$

   Here $e < f$ counts each pair once. It needs no extra qubits and excludes cycles that touch the route. Detached cycles remain possible.

2. Add variables that record the order of visits, which can also exclude detached cycles but needs more qubits.

## 6.9 Decoding and validity checks

The decoder starts from the set of edges whose bit is 1. Beginning at $s$, it follows the selected edge out of the current node until it reaches $t$, then checks the result.

| Violation | How it is detected |
|---|---|
| Broken route | A node before $t$ has no selected outgoing edge |
| Branching | A node before $t$ has more than one selected outgoing edge |
| Cycle on the route | The walk returns to a node, or unused selected edges form a loop touching it |
| Detached cycle | Unused selected edges form a loop that shares no node with the route |
| Other unused edges | Selected edges remain that fit neither case above |
| Missed waypoint | A node of $W$ is not on the walk |
| Blocked edge | A blocked edge is on the route (impossible by construction, checked anyway) |
| Over budget | Total predicted cost exceeds $U$ |
| Over time | Total travel time exceeds $T$ |

Table 6.2. Violation types the decoder records (our own list; there is no common evaluator). One selection can have several.

## 6.10 Budget and time limits

Both limits are inequalities. We define the usable budget as the allowance minus the reserve.

$$
\sum_{e \in E_a} \hat{c}_e \, x_e \le U = \beta - \rho
\tag{6.10}
$$

$$
\sum_{e \in E_a} \tau_e \, x_e \le T
\tag{6.11}
$$

**Budget.** The limit (6.10) uses the same quantity as the objective. If the cheapest route that obeys all other rules costs more than $U$, every other such route does too. So the budget never changes which route is cheapest under predictions: it only decides whether any route is feasible. The planner therefore checks it after decoding, with no extra qubits. This holds because our budgets are expressed in the same units as the predicted costs.

An allowance in proxy units is a benchmark effort budget, not a battery-energy budget. A route within budget under predicted costs may exceed it under reference costs, and we report both.

Because $H$ has no budget term, a mission with no route within budget still has a lowest value of $H$: a selection that breaks the budget, which the decoder rejects. The correct result is then "no feasible route". This happens on some validation missions with the frozen predicted costs (Section 5.9).

**Time.** The limit (6.11) uses a different quantity, so it can change which route is best. There are two options:

- **Check after decoding (used by the planner).** No extra qubits, but the circuit is not steered toward routes that are fast enough.
- **Add slack bits to the QUBO (not implemented).** Pick a time step $\delta$, round edge times up to $\tau'_e = \lceil \tau_e / \delta \rceil$ and the limit down to $T' = \lfloor T / \delta \rfloor \ge 1$. Add $A \, \Pi(x, z)$ to $H$, where

$$
\Pi(x, z) = \left( \sum_{e \in E_a} \tau'_e \, x_e + \sum_{k=0}^{K-1} d_k z_k - T' \right)^{2}
\tag{6.12}
$$

$$
K = \lfloor \log_2 T' \rfloor + 1,
\qquad
d_k = 2^{k} \;\; (k < K - 1),
\qquad
d_{K-1} = T' - \left( 2^{K-1} - 1 \right)
\tag{6.13}
$$

The $z_k$ are extra binary **slack** variables whose weighted sum can take every whole value from 0 to $T'$. So $\Pi$ can be zero exactly when the rounded route time is at most $T'$. This costs $K$ extra qubits, and rounding may reject a route that is only just fast enough.

## 6.11 Final route selection: two rules and a control

Both rules start the same way: decode every bit string measured from the final circuit and keep the valid ones, using predicted costs and the known constraints.

| Rule | Which valid route it picks | Role |
|---|---|---|
| Route A | The one with the lowest predicted cost. Ties: shorter time, then node names in alphabetical order | **The planner's answer** |
| Route B | The one measured most often. Ties: lower cost, then shorter time, then node names | Always reported beside route A |

Table 6.3. The two selection rules. Both are applied identically for seeds 11, 23 and 37.

If no measured bit string is valid, the mission is recorded as invalid. No repair step is applied. The classical code only checks and ranks bit strings that the circuit produced; it never adds a route of its own, so the quantum output decides which routes can be chosen.

**Why we also report route B and a control.** Route A needs a good route to appear only once. With enough shots, random guessing also achieves that. We therefore score a **control** made of uniformly random bit strings, with the same decoder and the same rules, at two budgets: as many strings as the final measurement (4096), and as many as the planner used in all its circuit executions on that mission and seed. Route B depends on where the shots concentrate, so it says more about what the circuit prefers.

Route A was the rule from the first run. **After seeing the validation results** we confirmed it as the planner's answer and kept route B beside it.

## 6.12 Implementation and frozen settings

The function $H_{\text{frozen}}$ is built with `qiskit-optimization`, converted to an Ising operator, and minimized with QAOA from `qiskit-algorithms` (code in `src/qff/qubo.py` and `src/qff/qaoa.py`, settings in `configs/qaoa.yaml`).

| Setting | Frozen value |
|---|---|
| Penalty weight | $A = 1.0 \times \sum_e \hat{c}_e + 1$ |
| Two-node-loop penalty | on |
| QAOA repetitions | 2 |
| Score the optimizer lowers | average of all shots |
| Classical optimizer | COBYLA, at most 150 circuit evaluations |
| Shots per circuit execution | 4096 |
| Simulator | Qiskit `StatevectorSampler` (no noise) |
| Seeds | 11, 23, 37 |

Table 6.4. Frozen planner settings. Everything except the two-node-loop penalty is unchanged from the first development run.

**First check of the frozen planner.** We ran it on the four validation missions with the three seeds (12 runs, 13 qubits each, interim costs; `results/dev/frozen_validation/`). Each mission has only two valid routes.

| Measure (12 runs) | QAOA | Random, 4096 strings | Random, same total shots |
|---|---|---|---|
| Route A has the minimum cost | 12 | 3 | 12 |
| Route B has the minimum cost | 9 | 2 | 8 |
| Runs with no valid route | 0 | 6 | 0 |
| Mean share of valid shots | 2.26 % | 0.024 % | 0.026 % |
| Mean share of shots on a minimum-cost route | 1.37 % | 0.010 % | 0.016 % |
| Cost preference, mean ± std (below 1 favours cheaper) | 0.989 ± 0.027 (9 runs) | 1.038 ± 0.070 (6 runs) | 0.998 ± 0.009 (9 runs) |

Table 6.5. Frozen planner and random control on constructed validation scenarios with interim costs. Cost preference is the average cost of a valid shot divided by the average cost of a valid route; mission m3 is left out because its two routes cost the same.

QAOA produces valid routes far more often per shot than random strings do. This did not give a better final answer than random guessing with the same total number of shots, and we see no clear preference for cheaper routes among the valid ones. The share of valid shots also varies strongly between runs, from 0.02 % to 6.8 %. These results show **no advantage** of the quantum planner.

## 6.13 Tuning sweep: no clearly better setting

Before the freeze we tried 18 settings (three penalty scales, three ways of scoring the shots, two or three repetitions) on the four validation missions with three seeds: 216 runs, without the two-node-loop penalty (commit `34574dc`, interim costs). The ranking rule was written down before the first run; its main score was whether route B had the minimum cost.

- The rule required the minimum of $H$ to be a valid route on every validation mission. **All 18 settings failed**, because of the loop on `grid3x3_s11_m0` (Section 6.8), so the rule ranked nothing. At penalty scale 0.1, mission `grid3x3_s11_m1` failed as well.
- We corrected one scoring definition while the sweep was running, before reading any summary: every valid route of minimum cost counts as the optimum, not only one of them.
- Looking afterwards and ignoring the requirement, the best setting picked a minimum-cost route with rule B in 11 of 12 runs, the setting in use in 6 of 12, and random strings with the same total shots in 9 of 12.
- The 11 of 12 is not convincing. Only three missions carry a cost difference, each with two valid routes. With no preference at all, there would be roughly a 30 % chance that at least one of 18 settings reaches 11 of 12 (an approximation that treats the settings as independent).

We therefore kept the settings already in use and ran **no new sweep**. The validation set is too small to separate settings.

## 6.14 A bias we saw between two equal routes

On validation mission `grid3x3_s11_m3` the two valid routes, I, H, E, D, A and I, H, G, D, A, have the same predicted cost (677.9 A·s, presumed). A planner that responds only to cost has no reason to prefer either one. Random strings measure each with the same probability.

- In the sweep, over all 52 runs of this mission that measured a valid route, I, H, E, D, A received 43.2 % of the valid shots. In 11 runs the shots leaned strongly to I, H, G, D, A (more than 2.58 standard deviations from an even split), and in no run strongly to the other. We added this diagnostic after seeing the sweep results.
- With the frozen planner, I, H, G, D, A received more shots in all three seeds: 42 of 79, 53 of 83 and 86 of 138 valid shots.

So the circuit can favour one route for reasons that have nothing to do with cost. We have not investigated the cause. It means that a lopsided shot count between two routes is not, by itself, evidence that the planner prefers cheaper routes. On this mission route A takes I, H, E, D, A only because of the alphabetical tie-break.

## 6.15 Why this matches the mission

| Mission rule | Where it is handled |
|---|---|
| Low total cost | Cost term in (6.5) |
| Allowed directions, no blocked edges | One variable per allowed directed edge |
| Start, destination, connectivity | Flow penalty (6.3) and decoder |
| Required waypoints | Waypoint penalty (6.4) and decoder |
| No cycles | Two-node loops penalized (6.7); every cycle detected by the decoder |
| Budget with reserve | Check (6.10) after decoding |
| Time limit | Check (6.11) after decoding |

Table 6.6. How each mission rule enters the method.

## 6.16 Scenarios (our own design, documented)

Each mission is a constructed scenario stored in one file under `configs/scenarios/`:

- node positions in metres, and directed edges with a terrain class and a blocked flag;
- edge lengths computed from the node positions;
- start, destination, waypoints, effort allowance, reserve and time limit.

The scenarios are not real geographic paths. Their size is limited so that the circuit can be simulated on our laptop (at most 16 qubits, one per allowed directed edge).

## 6.17 Open questions

Our rules: waypoints in any order, no node visited twice, budget checked in predicted-cost units as allowance minus reserve.

1. The frozen predictor changed the edge costs, and therefore $A$. The exhaustive check with those costs passed on the validation missions (Table 5.17) and on the test missions (Table 10.4).
2. A loop of three or more nodes can still be the minimum on some mission. This did not happen at the minimum on any test mission (Table 10.4); the decoder would record such a selection as invalid.
3. What causes the bias between equal routes (Section 6.14)?

## Sources

- QubitHUB, *Qiskit Fall Fest 2026, Challenge 1: Rover Energy Challenge* (challenge brief PDF), sections 2, 3 and 4.
- QubitHUB hackathon repository, `RULE.md`.
