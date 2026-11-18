"""Prospective descriptive summaries from a completed, verified extension archive."""

from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

from research_audit.pds_weight_extension_2026_11_11.archive import sha
from research_audit.reviewer12_robustness_2026_11_12.factorial_extension import (
    CONTRASTS, ROOT, cells, open_archive, profiles,
)


def summaries(rows: list[dict[str, object]]) -> dict[str, object]:
    if len(rows) != 270:
        raise ValueError("expected 270 complete cell-contrast rows")
    contrast_names = {f"{a}-{b}" for a, b in CONTRASTS}
    expected = {(p.profile_id, c.source_id, name) for p in profiles()
                for c in cells() for name in contrast_names}
    by_key = {(str(row["profile"]), str(row["cell"]), str(row["contrast"])): row
              for row in rows}
    if set(by_key) != expected or len(by_key) != len(rows):
        raise ValueError("factorial cells, policies or identities differ")
    if any(not math.isfinite(float(row["mean"])) for row in rows):
        raise ValueError("nonfinite factorial contrast")

    means = []
    family = []
    interactions = []
    for profile in profiles():
        for contrast in sorted(contrast_names):
            values = [float(by_key[(profile.profile_id, c.source_id, contrast)]["mean"])
                      for c in cells()]
            means.append({"profile": profile.profile_id, "eta": profile.eta,
                          "discrimination": profile.discrimination,
                          "noise_sd": profile.noise_sd, "contrast": contrast,
                          "equal_ten_cell_mean": math.fsum(values) / 10,
                          "positive_cells": sum(value > 0 for value in values),
                          "negative_cells": sum(value < 0 for value in values),
                          "zero_cells": sum(value == 0 for value in values)})
            for environment in ("A0", "B_WEAK", "B_STRONG"):
                subset = [float(by_key[(profile.profile_id, c.source_id, contrast)]["mean"])
                          for c in cells() if c.environment == environment]
                family.append({"profile": profile.profile_id, "environment": environment,
                               "contrast": contrast, "equal_cell_mean": math.fsum(subset) / len(subset)})

    factors = {
        "eta": lambda p: -1 if p.eta == .04 else 1,
        "discrimination": lambda p: -1 if p.discrimination == .7 else 1,
        "noise": lambda p: -1 if p.noise_sd == .005 else 1,
    }
    corners = profiles()[1:]
    for contrast in sorted(contrast_names):
        for cell in cells():
            for names in (("eta", "discrimination"), ("eta", "noise"),
                          ("discrimination", "noise"),
                          ("eta", "discrimination", "noise")):
                # Average of two difference-of-differences, or the three-way
                # difference-of-differences-of-differences.
                divisor = 2 if len(names) == 2 else 1
                value = math.fsum(
                    math.prod(factors[name](profile) for name in names)
                    * float(by_key[(profile.profile_id, cell.source_id, contrast)]["mean"])
                    for profile in corners
                ) / divisor
                interactions.append({"cell": cell.source_id, "environment": cell.environment,
                                     "contrast": contrast, "interaction": "x".join(names),
                                     "difference_of_differences": value})
    aggregate = []
    grouped = defaultdict(list)
    for row in interactions:
        grouped[(row["contrast"], row["interaction"])].append(row["difference_of_differences"])
    for (contrast, interaction), values in sorted(grouped.items()):
        if len(values) != 10:
            raise ValueError("interaction lacks ten templates")
        aggregate.append({"contrast": contrast, "interaction": interaction,
                          "equal_ten_cell_mean": math.fsum(values) / 10})
    return {"profile_summary": means, "family_summary": family,
            "cell_interactions": interactions, "interaction_summary": aggregate}


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    if path.exists():
        raise FileExistsError(f"refusing to overwrite {path}")
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    archive = open_archive()
    archive.verify_completion()
    analysis_path = archive.root / "analysis.json"
    analysis = json.loads(analysis_path.read_bytes())
    if analysis.get("archive_complete_sha256") != sha(archive.root / "complete.json"):
        raise ValueError("analysis does not bind the completed archive")
    result = summaries(analysis["summary_rows"])
    output = ROOT / "results"
    output.mkdir(exist_ok=True)
    for name, rows in result.items():
        write_csv(output / f"{name.upper()}.csv", rows)
    print(json.dumps({name: len(rows) for name, rows in result.items()}, sort_keys=True))


if __name__ == "__main__":
    main()
