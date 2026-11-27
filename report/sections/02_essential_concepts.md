# 2. Essential concepts

> Draft. Written for a reader who knows basic programming but has not studied quantum computing. Descriptions of our pipeline are plans until the official package is released.

## 2.1 Learning a cost

**Machine learning** means fitting a program's behaviour from examples instead of writing every rule by hand. We use **regression**: given inputs that describe a piece of route (for example terrain type and length), predict one number, its cost.

The examples are divided into three groups:

| Group | Used for |
|---|---|
| Training | Fitting the model and any rescaling of the inputs |
| Validation | Choosing between models and settings |
| Test | One final measurement, after every choice is frozen |

Table 2.1. The three data groups.

All pieces cut from one recording stay in the same group. Pieces of the same recording resemble each other, so splitting them would make the test look easier than it is. This mistake is a form of **leakage**: information about the evaluation data reaching the model.

To measure prediction error we report two numbers, both in the units of the cost. **MAE** (mean absolute error) is the average size of the miss. **RMSE** (root mean squared error) is similar but gives large misses more weight.

Our current plan uses a classical predictor. Quantum machine learning is optional in this challenge and we do not plan to use it.

## 2.2 Graphs and optimization

A **graph** is a set of nodes (places) joined by edges (connections). In a **directed** graph each edge has a direction. A route is a chain of edges from the start to the destination.

**Optimization** means searching for the best choice among many. Here: among all routes that obey the mission rules, find the one with the lowest total predicted cost.

## 2.3 Writing a route as bits: QUBO

We give each allowed edge one **binary variable**, a number that is either 0 or 1. The value 1 means "the route uses this edge". A string of 0s and 1s, one per edge, then describes a selection of edges.

**QUBO** stands for Quadratic Unconstrained Binary Optimization:

- *Binary*: every variable is 0 or 1.
- *Quadratic*: the formula to minimize contains single variables and products of two variables, nothing higher.
- *Unconstrained*: there are no separate rules. Anything we want to enforce must be written into the formula itself.

## 2.4 Penalty terms

A **penalty term** is how a rule enters the formula. It equals zero when the rule is obeyed and is positive when the rule is broken. It is multiplied by a large **penalty weight**, called $A$.

For example, to require that exactly one of two edges is chosen, with variables $a$ and $b$, add $A\,(a + b - 1)^2$:

| $a$ | $b$ | Penalty | Rule obeyed? |
|---|---|---|---|
| 0 | 0 | $A$ | No |
| 0 | 1 | 0 | Yes |
| 1 | 0 | 0 | Yes |
| 1 | 1 | $A$ | No |

Table 2.2. A penalty for the rule "choose exactly one". No units.

A penalty makes breaking a rule expensive. It does not make it impossible, so every output still has to be checked.

## 2.5 Qubits, circuits and shots

A classical bit is either 0 or 1. A **qubit** is the quantum version. Before it is read, its state is described by two numbers called **amplitudes**, one for outcome 0 and one for outcome 1. Reading it, called **measurement**, gives a single ordinary 0 or 1. The squared size of each amplitude gives the probability of that outcome.

A group of $n$ qubits is measured as a string of $n$ bits, and its state has one amplitude for every possible string. We use one qubit per binary variable, so one measured string is one candidate selection of edges.

A **quantum circuit** is a sequence of operations, called **gates**, applied to qubits and followed by measurement. Gates change the amplitudes and therefore the probabilities of the possible strings.

One run of the circuit followed by measurement is a **shot**. It returns one string. Because outcomes are random, we run many shots and count how often each string appears.

A quantum computer does not hand us every answer at once. Each shot reveals only one string. We plan to run the circuits on a **simulator**, an ordinary program on a laptop that imitates a quantum computer.

## 2.6 QAOA

**QAOA** (Quantum Approximate Optimization Algorithm) is a method for searching for low values of a QUBO. It works as a loop between the circuit and a classical program:

1. Start in a state where every string is equally likely.
2. Apply a **cost layer**, which marks each string according to its QUBO value. An adjustable angle sets how strongly.
3. Apply a **mixer layer**, which lets probability move between strings. A second angle sets how much.
4. Repeat steps 2 and 3 a chosen number of times (the **repetitions**), each with its own two angles.
5. Run shots and compute the average QUBO value of the measured strings.
6. A classical optimizer changes the angles to lower that average, and the process repeats until a stopping rule is met.
7. Run the final circuit with the tuned angles and collect the measured strings.

QAOA is **approximate**. With a limited number of repetitions it gives no guarantee of measuring the best route, or even a valid one.

## 2.7 Why the quantum output must choose the route

The challenge requires that the quantum output affect which route is selected. Adding a quantum circuit after a classical method has already picked the route does not count.

Our planned selection rule is fixed before any reference cost is looked at:

1. Take only the strings measured from the final circuit.
2. **Decode** each one, turning its chosen edges into an ordered route if possible.
3. Discard strings that break a rule, and record them as **invalid**.
4. Among the remaining routes, choose the one with the lowest predicted cost.
5. If none remains, record the mission as invalid. If we then apply a classical **repair**, we report validity and cost both before and after it.

The classical code checks and ranks measured strings. Except in a declared repair step, it cannot introduce a route that the circuit did not produce.

One limitation follows. On a very small problem, many shots may include a large share of all possible strings, and then the ranking step could find a good route even from random strings. A route found this way is not evidence that quantum computing helped. We claim no quantum advantage.

## 2.8 Open questions

1. How should we show how much the tuned circuit contributes compared with picking strings at random? A random-string comparison with the same number of shots is one option, not yet adopted.

## Sources

- QubitHUB, *Qiskit Fall Fest 2026, Challenge 1: Rover Energy Challenge* (challenge brief PDF), sections 2 and 4.
- E. Farhi, J. Goldstone, S. Gutmann, "A Quantum Approximate Optimization Algorithm", arXiv:1411.4028, 2014.
