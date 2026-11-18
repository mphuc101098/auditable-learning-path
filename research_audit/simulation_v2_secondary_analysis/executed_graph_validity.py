"""Verify executed-prefix prerequisite order against decision and transition Graphs."""

import json
from collections import defaultdict

from simulation_v2.experiment import load_manifest
from simulation_v2.graph import EnvironmentGraph, load_decision_graph
from simulation_v2.preexecution_outcome_archive import ORIGINAL_GRAPH

from .audit_and_contrasts import ARCHIVE, EXPECTED, HERE, sha, write_csv
from .mechanism_and_sensitivity import graph_violations


def main():
    marker_path = ARCHIVE / "complete.json"
    if sha(marker_path.read_bytes()) != EXPECTED[marker_path]:
        raise RuntimeError("completion marker drift")
    marker = json.loads(marker_path.read_bytes())
    graph_sha = sha(ORIGINAL_GRAPH.read_bytes())
    decision = load_decision_graph(ORIGINAL_GRAPH, graph_sha)
    catalogue = json.loads((HERE.parent / "phase_02c_gate_p" / "13_PREEXECUTION_MANIFEST.json").read_bytes())
    if catalogue["source_integrity"]["original_graph_sha256"] != graph_sha:
        raise RuntimeError("original Graph drift")
    derived = {}
    for item in catalogue["graph_draws"]:
        if item["treatment"] != "PARTIAL_HIGH9":
            continue
        source = HERE.parents[1] / item["path"]
        if sha(source.read_bytes()) != item["sha256"]:
            raise RuntimeError("derived Graph drift")
        payload = json.loads(source.read_bytes())["payload"]
        derived[item["draw_index"]] = EnvironmentGraph(frozenset(payload["nodes"]),
                                                         frozenset(tuple(x) for x in payload["edges"]))
    counts = defaultdict(lambda: defaultdict(int))
    for cell in load_manifest()["cells"]:
        if (cell["block"] != "core" or cell["sensitivity"] is not None or
            (cell["environment"], cell["graphMode"]) not in
            (("A0", "NONE"), ("B_WEAK", "EXACT"), ("B_STRONG", "EXACT"),
             ("B_STRONG", "PARTIAL_HIGH9"))):
            continue
        for draw in range(1, 21):
            environment = None if cell["graphMode"] == "NONE" else (
                decision if cell["graphMode"] == "EXACT" else derived[draw])
            for rep in range(1, 5):
                chunk_id = f"{cell['cellId']}--g{draw:02}--r{rep:02}"
                raw = (ARCHIVE / "chunks" / f"{chunk_id}.json").read_bytes()
                if sha(raw) != marker["record_sha256"][chunk_id]:
                    raise RuntimeError(f"checkpoint drift {chunk_id}")
                traces = json.loads(raw)["payload"]["traces"]
                for trace in traces:
                    key = (cell["environment"], cell["graphMode"], cell["budget"], trace["policy"])
                    s = counts[key]
                    weak = frozenset(trace["estimated_weak"])
                    prefix = trace["executed_prefix"]
                    s["learners"] += 1
                    s["executed_actions"] += len(prefix)
                    d = graph_violations(prefix, weak, decision)
                    s["decision_violation_steps"] += d
                    s["decision_learners_with_violation"] += d > 0
                    if environment is not None:
                        e = graph_violations(prefix, weak, environment)
                        s["environment_violation_steps"] += e
                        s["environment_learners_with_violation"] += e > 0
        print("EXECUTED_VALIDITY_VERIFIED", cell["cellId"], flush=True)
    rows = []
    for (env, mode, budget, policy), s in sorted(counts.items()):
        if s["learners"] != 1600:
            raise RuntimeError("executed validity denominator invalid")
        rows.append({"environment": env, "graph_mode": mode, "budget": budget, "policy": policy,
                     "learners": s["learners"], "executed_actions": s["executed_actions"],
                     "decision_violation_steps": s["decision_violation_steps"],
                     "decision_learners_with_violation": s["decision_learners_with_violation"],
                     "environment_violation_steps": s["environment_violation_steps"],
                     "environment_learners_with_violation": s["environment_learners_with_violation"]})
    write_csv(HERE / "EXECUTED_GRAPH_VALIDITY.csv", rows)
    print("EXECUTED_GRAPH_VALIDITY_READY", flush=True)


if __name__ == "__main__":
    main()
