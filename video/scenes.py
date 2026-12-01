# Scenes of the QuantaMRP video: what is shown, what is said, and the caption text.
# "say" is the text sent to the voice (spelled for pronunciation); "show" is the caption.
# Pans: (y_start, y_end) of the 1080 px window over the full-page screenshot.

SCENES = [
    {"id": "s01_title", "kind": "card", "card": "title",
     "say": "This is Quanta M R P, a project for Challenge 1 of the Kiskit Fall Fest 2026 hackathon, "
            "finished afterwards as a portfolio piece by Carlos Velazquez, under Belvenar Analytics. "
            "This video is a narrated screen recording made with A I assistance. Carlos does not appear on camera, "
            "and the voice is synthetic.",
     "show": "QuantaMRP, built for Challenge 1 of the Qiskit Fall Fest 2026 hackathon and finished afterwards "
             "as a portfolio piece by Carlos Velazquez (Belvenar Analytics). | A narrated screen recording made "
             "with AI assistance. Carlos does not appear on camera; the voice is synthetic."},
    {"id": "d01", "kind": "divider", "num": "01", "label": "The question", "sub": "Can a quantum planner pick a cheaper route?"},
    {"id": "s02_question", "kind": "pan", "img": "landing", "pan": (0, 0),
     "say": "The question: can a quantum planner pick a cheaper route for a rover? In this experiment, no. "
            "This is a negative result, and the site says so on its first screen.",
     "show": "The question: can a quantum planner pick a cheaper route for a rover? | In this experiment, no. "
             "This is a negative result, and the site says so on its first screen."},
    {"id": "d02", "kind": "divider", "num": "02", "label": "How it works", "sub": "From robot recordings to a quantum route choice"},
    {"id": "s03_pipeline", "kind": "pan", "img": "landing", "pan": (0, 0), "zoom_right": True,
     "say": "The pipeline has four steps. First, real data: motor current recorded by a Clearpath Husky robot "
            "on asphalt, flooring, ice, sandy loam and snow, from the public Boreal T C dataset, recorded at "
            "Laval University and in the Montmorency research forest, in Quebec. "
            "Second, a random forest learns how much charge each stretch of ground costs. "
            "Third, the route choice becomes a cue-bo problem, and Q A O A, run with Kiskit on a noise-free simulator, "
            "measures candidate routes. The cheapest valid one is the answer. "
            "Fourth, every route is costed again afterwards, with rates from recordings the model never saw.",
     "show": "1. Real data: motor current from a Clearpath Husky robot on five terrains (BorealTC, recorded at "
             "Université Laval and in the Forêt Montmorency, Quebec). | 2. A random forest learns how much charge "
             "each stretch of ground costs. | 3. The route choice becomes a QUBO; QAOA (Qiskit, noise-free simulator) "
             "measures candidate routes, and the cheapest valid one is the answer. | 4. Every route is costed again "
             "with rates from held-out recordings."},
    {"id": "d03", "kind": "divider", "num": "03", "label": "The results", "sub": "What the frozen test runs show"},
    {"id": "s04_results", "kind": "pan", "img": "landing", "pan": (330, 600),
     "say": "The results. The cost model works: its error on unseen recordings is sixteen point one nine amp seconds "
            "per segment, against about thirty for two simple baselines. But only two of the nine missions had any "
            "route within the budget under predicted costs. On those, Q A O A returned the cheapest route in six of "
            "six runs, and random guessing with the same number of measurements did too, six of six. So no quantum "
            "advantage is shown. The challenge score is zero for every planner, and savings cannot be computed.",
     "show": "The cost model works: 16.19 A·s error on unseen recordings, against about 30 for two simple "
             "baselines. | Only 2 of 9 missions had any route within budget under predicted costs. | On those, QAOA "
             "found the cheapest route in 6 of 6 runs; random guessing with the same effort also 6 of 6. | No quantum "
             "advantage. Score R is 0.0 for every planner; savings are not defined."},
    {"id": "d04", "kind": "divider", "num": "04", "label": "The limits", "sub": "What is real, and why there is no advantage"},
    {"id": "s05_limits", "kind": "pan", "img": "landing", "pan": (1250, 1246),
     "say": "What is real here is the sensor data. The route maps are constructed scenarios, not real places, "
            "and costs are a charge proxy, not measured energy. The circuits ran on a simulator, not on quantum "
            "hardware. With twelve or thirteen qubits there are at most eight thousand one hundred ninety two "
            "possible answers, so random guessing is close to trying them all. A fair test needs bigger problems.",
     "show": "Real: the sensor data. Constructed: the route maps (not real places). Costs are a charge proxy, "
             "not measured energy. | The circuits ran on a simulator, not on quantum hardware. | With 12 or 13 "
             "qubits there are at most 8,192 answers, so random guessing is close to trying them all. A fair test "
             "needs bigger problems."},
    {"id": "d05", "kind": "divider", "num": "05", "label": "The site", "sub": "Missions, routes and seeds"},
    {"id": "s06_missions", "kind": "pan", "img": "missions", "pan": (0, 380),
     "say": "The missions page lists all nine test missions: eight small generated grids, and one hand-designed "
            "winter research station. Each one shows whether any route fits the budget, and what the planners returned.",
     "show": "The 9 test missions: eight small generated grids and one hand-designed winter research station. | "
             "Each tile shows whether any route fits the budget, and what the planners returned."},
    {"id": "s07_mission", "kind": "pan", "img": "mission_s11", "pan": (0, 420),
     "say": "Here is grid twenty three, mission one. The page shows the scenario graph, with its start, goal, "
            "required stop and blocked edges, and whether a route fits the budget under each reference. "
            "Here, only one of the three references allows a route.",
     "show": "Grid 23, mission 1: the scenario graph with start, goal, required stop and blocked edges, | and "
             "whether a route fits the budget under each reference. Here only one of the three references allows one."},
    {"id": "s08_planners", "kind": "pan", "img": "mission_s11", "pan": (1440, 1640),
     "say": "Below, every planner's route is drawn on the graph with its costs and validity. The exact classical "
            "solver found a route that fits its predicted costs, but goes over budget under the reference costs.",
     "show": "Every planner's route is drawn on the graph, with its costs and validity. | The exact classical "
             "solver's route fits its predicted costs, but is over budget under the reference."},
    {"id": "s09_seeds", "kind": "seeds", "imgs": ["mission_s11", "mission_s23", "mission_s37"], "y": 2740,
     "say": "The Q A O A planner ran with seeds eleven, twenty three and thirty seven. The seed switch shows each run, "
            "next to route B and the two random controls. Every number on these pages is read from the committed "
            "result files, and checked automatically against them.",
     "show": "QAOA ran with seeds 11, 23 and 37; the switch shows each run next to route B and the random "
             "controls. | Every number is read from the committed result files and checked automatically."},
    {"id": "d06", "kind": "divider", "num": "06", "label": "Credits", "sub": "How it was made, and by whom"},
    {"id": "s10_about", "kind": "pan", "img": "about", "pan": (0, 67),
     "say": "The about page and the full report give the method, the credits and licenses, and how A I assistance "
            "was used. Claude, by Anthropic, wrote most of the code and text. Carlos made the decisions, approved the "
            "evaluation rules before any test result, and reviewed the results.",
     "show": "The About page and the report: method, credits, licenses and AI use. | Claude (Anthropic) wrote most "
             "of the code and text; Carlos made the decisions, approved the evaluation rules before any test result, "
             "and reviewed the results."},
    {"id": "s11_end", "kind": "card", "card": "end",
     "say": "Thanks for watching. The site and the code are public, at the addresses on screen.",
     "show": "Thanks for watching."},
]
