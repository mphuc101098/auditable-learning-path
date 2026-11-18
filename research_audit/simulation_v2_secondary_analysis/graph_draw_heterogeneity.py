"""Read-only mismatch graph-draw paired contrast distribution."""

import json
from collections import defaultdict

from simulation_v2.experiment import load_manifest
from simulation_v2.preexecution_outcome_archive import _row_from_json
from simulation_v2.statistics import pair_rows, upper_unit_arrays, unit_means

from .audit_and_contrasts import ARCHIVE, EXPECTED, HERE, sha, write_csv


def main():
    marker_path = ARCHIVE / "complete.json"
    if sha(marker_path.read_bytes()) != EXPECTED[marker_path]:
        raise RuntimeError("completion marker drift")
    marker = json.loads(marker_path.read_bytes())
    cells = [c for c in load_manifest()["cells"] if c["block"] == "core"
             and c["environment"] == "B_STRONG" and c["graphMode"] == "PARTIAL_HIGH9"]
    if {c["budget"] for c in cells} != {5, 10} or len(cells) != 2:
        raise RuntimeError("mismatch cells incomplete")
    output = []
    for cell in cells:
        rows = []
        for graph in range(1, 21):
            for rep in range(1, 5):
                chunk_id = f"{cell['cellId']}--g{graph:02}--r{rep:02}"
                raw = (ARCHIVE / "chunks" / f"{chunk_id}.json").read_bytes()
                if sha(raw) != marker["record_sha256"][chunk_id]:
                    raise RuntimeError(f"checkpoint drift {chunk_id}")
                rows.extend(_row_from_json(r) for r in json.loads(raw)["payload"]["rows"])
        for a, b in (("B3", "B1"), ("P", "B3"), ("P", "B1")):
            paired = pair_rows(rows, a, b)
            units = upper_unit_arrays(paired, "G20")
            means = unit_means(units)
            if len(means) != 20 or len(paired) != 1501:
                raise RuntimeError("G20 pairing invalid")
            for index, mean in enumerate(means, 1):
                output.append({"cell_id": cell["cellId"], "budget": cell["budget"],
                               "contrast": f"{a}-{b}", "graph_draw": index,
                               "graph_unit_effect": float(mean), "status": "DESCRIPTIVE_GRAPH_UNIT"})
    write_csv(HERE / "MISMATCH_GRAPH_DRAW_EFFECTS.csv", output)
    print("GRAPH_DRAW_HETEROGENEITY_READY", flush=True)


if __name__ == "__main__":
    main()
