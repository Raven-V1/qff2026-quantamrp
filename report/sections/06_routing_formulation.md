# 6. Routing formulation

> Draft. This is the planned formulation. No route optimizer has been implemented or run on a mission. Everything that depends on the official graphs, missions or cost definition is marked **pending**.

## 6.1 From predictions to a route

The pipeline connects learning to planning in this order:

1. For each edge, collect the inputs known **before** the trip.
2. The predictor turns them into a predicted cost $\hat{c}_e$.
3. The predicted costs and mission rules define a function of binary variables to be minimized.
4. Qiskit runs QAOA on that function (Section 7).
5. Measured bit strings are decoded, checked and ranked, giving one route or an invalid result.
6. Only then are reference costs used, to evaluate the route.

The exact classical control receives the same values $\hat{c}_e$. Which inputs exist for an edge, and how our provisional target converts into a cost per edge, are **pending**.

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

Table 6.1. Symbols. Numerical values and units are **pending** the official graphs and missions.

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

The bound can be computed before any route is known. A much larger $A$ than necessary may make the QAOA angles harder to tune, which we have not tested. The value will be fixed on validation missions.

The argument needs $\hat{c}_e \ge 0$. Some models, such as linear regression, can output negative numbers. How to handle that must be fixed before testing (open question).

## 6.8 What the penalties do not guarantee

Satisfying (6.3) and (6.4) does **not** make a selection a valid route.

- **Detached cycle.** A closed loop separate from the route enters and leaves each of its nodes equally often, so $\Phi$ stays zero. If the loop contains a waypoint, it also satisfies that waypoint's penalty, although the route never goes there.
- **Cycle touching the route.** A walk that leaves a node, loops, and returns to it also keeps the flow balanced, but it breaks the no-cycle rule.

This matters most with waypoints. Take a mission with one waypoint $w$. Let $P$ be a path from $s$ to $t$ that misses $w$, and $K$ a loop through $w$ that shares no node with $P$. Together they satisfy every equality, so $H = C(P) + C(K)$. If this is lower than the cost of every valid route through $w$, **the minimum of $H$ is invalid, however large $A$ is.**

Without waypoints, deleting an extra loop never raises the cost, so some minimum of $H$ is a simple path.

Our baseline plan is to let the decoder **detect these cases and record them as invalid**. Two extensions are options, not yet adopted:

1. Penalize choosing two edges that leave the same node, and give no variable to edges leaving $t$. The added term is

$$
A \sum_{v \in V} \; \sum_{\substack{e, f \in \text{out}(v) \\ e < f}} x_e \, x_f
\tag{6.7}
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

Table 6.2. Planned violation types. The list will be aligned with the official evaluator, which is **pending**.

## 6.10 Budget and time limits

Both limits are inequalities. We take the usable budget to be the allowance minus the reserve, an assumption to be confirmed.

$$
\sum_{e \in E_a} \hat{c}_e \, x_e \le U = \beta - \rho
\tag{6.8}
$$

$$
\sum_{e \in E_a} \tau_e \, x_e \le T
\tag{6.9}
$$

**Budget.** The limit (6.8) uses the same quantity as the objective. If the cheapest route that obeys all other rules costs more than $U$, every other such route does too. So the budget never changes which route is cheapest under predictions: it only decides whether any route is feasible. We therefore plan to check it after decoding, with no extra qubits. This holds only if the official budget is expressed in the same predicted-cost units.

An allowance in proxy units is a benchmark effort budget, not a battery-energy budget. A route within budget under predicted costs may exceed it under reference costs, and we report both.

**Time.** The limit (6.9) uses a different quantity, so it can change which route is best. There are two options, to be chosen after seeing the graph sizes:

- **Check after decoding.** No extra qubits, but the circuit is not steered toward routes that are fast enough.
- **Add slack bits to the QUBO.** Pick a time step $\delta$, round edge times up to $\tau'_e = \lceil \tau_e / \delta \rceil$ and the limit down to $T' = \lfloor T / \delta \rfloor \ge 1$. Add $A \, \Pi(x, z)$ to $H$, where

$$
\Pi(x, z) = \left( \sum_{e \in E_a} \tau'_e \, x_e + \sum_{k=0}^{K-1} d_k z_k - T' \right)^{2}
\tag{6.10}
$$

$$
K = \lfloor \log_2 T' \rfloor + 1,
\qquad
d_k = 2^{k} \;\; (k < K - 1),
\qquad
d_{K-1} = T' - \left( 2^{K-1} - 1 \right)
\tag{6.11}
$$

The $z_k$ are extra binary **slack** variables whose weighted sum can take every whole value from 0 to $T'$. So $\Pi$ can be zero exactly when the rounded route time is at most $T'$. This costs $K$ extra qubits, and rounding may reject a route that is only just fast enough.

## 6.11 Final route selection

The rule is fixed before reference costs are inspected and is applied identically for seeds 11, 23 and 37:

1. Decode every bit string measured from the final circuit.
2. Keep the routes that are valid under predicted costs and the known constraints.
3. Choose the one with the lowest predicted cost. A tie-break rule will be fixed before testing.
4. If none is valid, record the mission as invalid.

A classical repair step is optional and not yet defined. If used, we will report validity and cost before and after it, including its computing time. The quantum output decides which routes can be chosen.

## 6.12 Why this matches the mission

| Mission rule | Where it is handled |
|---|---|
| Low total cost | Cost term in (6.5) |
| Allowed directions, no blocked edges | One variable per allowed directed edge |
| Start, destination, connectivity | Flow penalty (6.3) and decoder |
| Required waypoints | Waypoint penalty (6.4) and decoder |
| No cycles | Decoder (optionally also (6.7)) |
| Budget with reserve | Check (6.8) after decoding |
| Time limit | Check (6.9), or slack bits (6.10) |

Table 6.3. How each mission rule enters the method.

## 6.13 Pending the official graphs

- Nodes, edges, blocked edges and waypoints of each mission.
- Terrain, length and other attributes of each edge, and the travel time $\tau_e$.
- Cost units, edge-cost mapping, allowance, reserve and time limit.
- Number of qubits per mission, and whether it can be simulated on our laptop.
- The choice between the two time-limit options and whether to adopt (6.7).

## 6.14 Open questions

1. How large are the official graphs, and how many allowed edges does the largest mission have?
2. Does the official evaluator accept waypoints in any order, and can a valid mission require revisiting a node?
3. Is the budget checked in predicted-cost units, and is it the allowance minus the reserve?
4. In what units are edge travel times given, and are they known before planning?
5. How should negative predicted costs be handled?
6. Which tie-break rule and which repair method, if any, will we use?
7. If detached cycles dominate the measured outputs, do we adopt a stronger formulation, and can the extra qubits be afforded?

## Sources

- QubitHUB, *Qiskit Fall Fest 2026, Challenge 1: Rover Energy Challenge* (challenge brief PDF), sections 2, 3 and 4.
- QubitHUB hackathon repository, `RULE.md`.
