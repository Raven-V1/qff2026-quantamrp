# 1. Problem and mission

> Draft. Items marked **provisional** or **pending** depend on the official Challenge 1 package (cost definition, splits, route graphs, missions, evaluator, templates), which was not published when this draft was written.

## 1.1 The rover task

A rover has a limited effort budget to complete a mission. The shortest route is not always the cheapest one: a short route can cross terrain that demands much more from the motors, while a longer route over easier ground may demand less.

Our task is to connect two tools:

1. A **predictor** that learns, from recorded robot data, how costly it is to drive a piece of route.
2. A **route optimizer**, written with the Qiskit quantum computing library, that uses those predicted costs to choose a route.

We then compare the chosen routes with classical (non-quantum) methods on identical missions.

## 1.2 Practical motivation

A planner that only minimizes distance ignores the ground the robot drives on. If terrain changes the effort needed per metre, a planner that predicts that effort can prefer a different route. Whether this helps on the official missions is a question for our experiments. This section does not assume the answer.

## 1.3 What a mission contains

Each mission is posed on a **directed graph**: a set of places (nodes) joined by one-way connections (edges). According to the challenge brief, each mission provides:

| Mission item | Meaning |
|---|---|
| Start | Node where the route begins |
| Destination | Node where the route ends |
| Required waypoints | Nodes the route must visit |
| Blocked edges | Connections the route may not use |
| Effort or energy allowance | Total cost the route is allowed to spend |
| Reserve | Part of the allowance that must be kept unused |
| Time limit | Longest acceptable route duration |

Table 1.1. Contents of a mission, as listed in the challenge brief. Values and units are **pending** the official missions.

Charging stations and obstacles that change over time are outside the core challenge.

The route graphs are scenarios created by the organizers. Their connections are not recorded geographical paths.

## 1.4 Success conditions

A returned route is **valid** only if it:

- starts at the start node and ends at the destination;
- follows edges in their allowed direction and stays connected;
- uses no blocked edge;
- visits every required waypoint;
- contains no cycle (it never returns to a node it has already visited);
- stays within the effort budget and the time limit, and satisfies any further published constraint.

We understand the usable budget to be the allowance minus the reserve. This reading is an **open question** until the official cost definition and evaluator confirm it.

A route can satisfy the budget under our **predicted** costs and still break it under the **reference** costs used for evaluation. We report these two kinds of feasibility separately.

Among valid routes, a lower reference cost is better. The challenge evaluator summarizes all missions with one score:

$$
R = \frac{100}{M} \sum_{i=1}^{M} r_i,
\qquad
r_i =
\begin{cases}
C^{\text{opt}}_i / C^{\text{route}}_i & \text{if the route for mission } i \text{ is valid} \\
0 & \text{if the route is invalid or missing}
\end{cases}
\tag{1.1}
$$

Here $M$ is the number of official missions, $C^{\text{opt}}_i$ is the positive reference cost of the best valid route for mission $i$, and $C^{\text{route}}_i$ is the reference cost of our route. A failed mission counts as zero, so it cannot disappear from the result.

## 1.5 The comparison

| Configuration | Cost used for planning | Route optimizer |
|---|---|---|
| Simple reference | Distance-based cost fitted on training data | Classical |
| Classical control | Our trained predictor | Exact classical optimization |
| Proposed solution | The same predictions as the classical control | Qiskit quantum optimization |

Table 1.2. The three configurations required by the challenge brief. All three face the same mission constraints.

Because the classical control and the proposed solution receive identical predictions, any difference between their routes comes from the optimizer.

## 1.6 What the cost represents

The official target will be a **nonnegative traversal-cost proxy derived from motor current**. "Proxy" means a stand-in: it is related to the effort of driving, but it is not a direct measurement of battery energy. Its definition, normalization, units and mapping to graph edges are **pending** the official package.

For development only, we use a **provisional** proxy: the sum of the two motor currents accumulated over a short time window (Section 3). Its unit is ampere-seconds, assuming the recorded currents are in amperes, which is not yet confirmed. The data used here include no voltage signal, so we do not convert this value into energy.

## 1.7 Scope and limits

- The data come from a ground robot driving on Earth (BorealTC). They are not Mars rover telemetry.
- We make no claim of measured battery savings. Any saving we report is a difference in a proxy cost.
- We make no claim of quantum advantage. The challenge does not require it.

## 1.8 Open questions

1. What is the official definition, normalization, unit and edge mapping of the cost proxy?
2. Is the usable budget exactly the allowance minus the reserve?
3. Are the budget and time limit checked against predicted costs, reference costs, or both?
4. Can required waypoints be visited in any order?
5. Can the start and the destination of a mission be the same node?
6. Are there published constraints beyond those listed in the challenge brief?

## Sources

- QubitHUB, *Qiskit Fall Fest 2026, Challenge 1: Rover Energy Challenge* (challenge brief PDF), sections 1 to 4.
- QubitHUB hackathon repository, `RULE.md` and `EVALUATION.md`.
