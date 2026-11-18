"""Fail-closed dry-run/final orchestrator for the normative RQ1 lane."""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
import scipy

from research_plan.final_experiments.materialize_rq1_validation import NORMALIZED_SHA256
from research_plan.final_experiments.protocol_gate import (
    ProtocolGateError,
    begin_one_shot_final_run,
    finish_one_shot_final_run,
    sha256_file,
    validate_rq1_freeze_binding,
    verify_fingerprint,
)
from research_plan.final_experiments.rq1_evaluation import (
    PAIRED_COMPARISONS,
    PRIMARY_METRICS,
    aggregate_model_metrics,
    joint_learner_bootstrap,
)
from research_plan.final_experiments.rq1_methods import (
    BKT_GUESS_SLIP_MAX,
    BKT_PARAMETER_BOUNDS,
    BktParameters,
)
from research_plan.final_experiments.rq1_training import (
    BktConfig,
    BktTrainingResult,
    PfaConfig,
    PfaTrainingResult,
    fit_bkt,
    fit_regularized_pfa,
)


BOOTSTRAP_REPLICATES = 1000
RQ1_SEED = 20260818
FINAL_PFA_CONFIG = PfaConfig(c_values=(1.0,), maxiter=1000, ftol=1e-9)
FINAL_BKT_CONFIG = BktConfig(
    shrinkage_values=(10.0,),
    minimum_interactions=(20,),
    starts=(
        BktParameters(0.20, 0.05, 0.20, 0.10),
        BktParameters(0.50, 0.10, 0.20, 0.10),
        BktParameters(0.80, 0.05, 0.10, 0.20),
        BktParameters(0.30, 0.20, 0.30, 0.05),
        BktParameters(0.70, 0.15, 0.05, 0.30),
    ),
    maxiter=2000,
    ftol=1e-9,
)


MODEL_COLUMNS = [
    "student_id",
    "skill_id",
    "interaction_order",
    "event_sequence_index",
    "correct",
    "prior_successes",
    "prior_failures",
    "prior_opportunities",
    "learner_split",
]


def load_rq1_splits(
    dataset_path: Path,
    *,
    allowed_splits: frozenset[str],
) -> dict[str, pd.DataFrame]:
    if not allowed_splits or not allowed_splits <= {"train", "validation", "test"}:
        raise ValueError(f"invalid allowed_splits: {sorted(allowed_splits)}")
    collected: dict[str, list[pd.DataFrame]] = {split: [] for split in allowed_splits}
    for chunk in pd.read_csv(dataset_path, usecols=MODEL_COLUMNS, chunksize=100_000):
        for split in allowed_splits:
            selected = chunk.loc[chunk["learner_split"] == split]
            if not selected.empty:
                collected[split].append(selected.copy())
    result: dict[str, pd.DataFrame] = {}
    for split in sorted(allowed_splits):
        if not collected[split]:
            raise ValueError(f"dataset contains no rows for required split {split}")
        frame = pd.concat(collected[split], ignore_index=True)
        if set(frame["learner_split"].unique()) != {split}:
            raise ValueError(f"split loader leaked rows outside {split}")
        result[split] = frame
    return result


def _write_json(path: Path, payload: object) -> None:
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _diagnostic_markdown(
    *,
    title: str,
    selected: MappingLike,
    rows: list[MappingLike],
) -> str:
    lines = [f"# {title}", "", "## Selected", ""]
    for key, value in selected.items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Candidates", ""])
    if rows:
        headers = list(rows[0].keys())
        lines.append("| " + " | ".join(headers) + " |")
        lines.append("| " + " | ".join("---" for _ in headers) + " |")
        for row in rows:
            lines.append("| " + " | ".join(str(row.get(header, "")) for header in headers) + " |")
    return "\n".join(lines) + "\n"


MappingLike = dict[str, object]


def _write_training_outputs(
    output_dir: Path,
    *,
    pfa: PfaTrainingResult,
    bkt: BktTrainingResult,
    manifest: dict[str, object],
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "pfa_model.json", pfa.to_dict())
    _write_json(
        output_dir / "pfa_fit_diagnostics.json",
        {
            "selected_c": pfa.selected_c,
            "validation_log_loss": pfa.validation_log_loss,
            "candidates": [asdict(row) for row in pfa.candidates],
        },
    )
    (output_dir / "pfa_fit_diagnostics.md").write_text(
        _diagnostic_markdown(
            title="PFA Fit Diagnostics",
            selected={
                "C": pfa.selected_c,
                "validation_log_loss": pfa.validation_log_loss,
                "selection_data": "validation only",
            },
            rows=[asdict(row) for row in pfa.candidates],
        ),
        encoding="utf-8",
    )
    _write_json(output_dir / "bkt_fit_diagnostics.json", bkt.diagnostics_dict())
    (output_dir / "bkt_fit_diagnostics.md").write_text(
        _diagnostic_markdown(
            title="BKT Fit Diagnostics",
            selected={
                "lambda": bkt.selected_lambda,
                "minimum_interactions": bkt.selected_minimum_interactions,
                "validation_log_loss": bkt.validation_log_loss,
                "selection_data": "validation only",
            },
            rows=[asdict(row) for row in bkt.config_diagnostics],
        ),
        encoding="utf-8",
    )
    pd.DataFrame(bkt.parameter_rows()).to_csv(output_dir / "bkt_parameters.csv", index=False)
    pd.DataFrame(
        [
            {
                "model": "pfa_regularized",
                "validation_log_loss": pfa.validation_log_loss,
            },
            {
                "model": "bkt_fitted",
                "validation_log_loss": bkt.validation_log_loss,
            },
        ]
    ).to_csv(output_dir / "validation_model_selection.csv", index=False)


def _finalize_manifest(output_dir: Path, manifest: dict[str, object]) -> None:
    excluded = {"run_manifest.json", "reproducibility_manifest.json"}
    manifest["artifact_sha256"] = {
        path.name: sha256_file(path)
        for path in sorted(output_dir.iterdir())
        if path.is_file() and path.name not in excluded
    }
    _write_json(output_dir / "reproducibility_manifest.json", manifest)
    artifact_hashes = manifest["artifact_sha256"]
    assert isinstance(artifact_hashes, dict)
    artifact_hashes["reproducibility_manifest.json"] = sha256_file(
        output_dir / "reproducibility_manifest.json"
    )
    _write_json(output_dir / "run_manifest.json", manifest)


def _fit_train_validation(
    train: pd.DataFrame,
    validation: pd.DataFrame,
    *,
    pfa_config: PfaConfig,
    bkt_config: BktConfig,
) -> tuple[PfaTrainingResult, BktTrainingResult]:
    pfa = fit_regularized_pfa(train, validation, pfa_config)
    bkt = fit_bkt(train, validation, bkt_config)
    return pfa, bkt


def _baseline_predictions(
    train: pd.DataFrame,
    target: pd.DataFrame,
) -> tuple[np.ndarray, np.ndarray]:
    correct = float(train["correct"].sum())
    global_prior = (correct + 1.0) / (len(train) + 2.0)
    skill_stats = train.groupby("skill_id")["correct"].agg(["sum", "count"])
    skill_priors = ((skill_stats["sum"] + 1.0) / (skill_stats["count"] + 2.0)).to_dict()
    global_values = np.full(len(target), global_prior, dtype=float)
    skill_values = (
        target["skill_id"].map(skill_priors).fillna(global_prior).to_numpy(float)
    )
    return global_values, skill_values


def _write_final_predictions(
    output_dir: Path,
    *,
    train: pd.DataFrame,
    test: pd.DataFrame,
    pfa: PfaTrainingResult,
    bkt: BktTrainingResult,
) -> None:
    global_prior, skill_prior = _baseline_predictions(train, test)
    predictions = test[
        ["student_id", "skill_id", "interaction_order", "correct"]
    ].rename(columns={"correct": "actual"})
    predictions = predictions.copy()
    predictions["global_prior"] = global_prior
    predictions["skill_prior"] = skill_prior
    predictions["pfa_probability"] = pfa.model.predict(test)
    predictions["bkt_probability"] = bkt.predict(test)
    predictions.to_csv(output_dir / "test_predictions.csv.gz", index=False, compression="gzip")

    metrics = aggregate_model_metrics(predictions)
    metrics.to_csv(output_dir / "model_metrics.csv", index=False)
    confidence_intervals, comparisons = joint_learner_bootstrap(
        predictions,
        replicates=BOOTSTRAP_REPLICATES,
        seed=RQ1_SEED,
    )
    confidence_intervals.to_csv(output_dir / "bootstrap_ci.csv", index=False)
    comparisons.to_csv(output_dir / "paired_comparisons.csv", index=False)
    _write_result_summary(output_dir, metrics=metrics, comparisons=comparisons)


def _write_result_summary(
    output_dir: Path,
    *,
    metrics: pd.DataFrame,
    comparisons: pd.DataFrame,
) -> None:
    overall = metrics.loc[metrics["scope"] == "overall_interaction"].set_index("model")
    lines = [
        "# RQ1 Held-out Result Summary",
        "",
        "The held-out learner test split was evaluated once under the frozen protocol.",
        "Positive paired differences favor model A; no causal claim is implied.",
        "",
        "## Overall interaction metrics",
        "",
        "| Model | AUC | Log loss | Brier | RMSE | Accuracy |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for model, row in overall.iterrows():
        lines.append(
            f"| {model} | {row['auc']:.6f} | {row['log_loss']:.6f} | "
            f"{row['brier']:.6f} | {row['rmse']:.6f} | {row['accuracy']:.6f} |"
        )
    lines.extend(
        [
            "",
            "## Frozen paired comparisons",
            "",
            "| Comparison | Metric | Difference | 95% CI | Raw p | Holm p | Effect size |",
            "| --- | --- | ---: | --- | ---: | ---: | ---: |",
        ]
    )
    for _, row in comparisons.iterrows():
        lines.append(
            f"| {row['comparison']} | {row['metric']} | "
            f"{row['observed_difference']:.6f} | "
            f"[{row['ci_low']:.6f}, {row['ci_high']:.6f}] | "
            f"{row['raw_p']:.6f} | {row['holm_adjusted_p']:.6f} | "
            f"{row['standardized_paired_mean_difference']:.6f} |"
        )
    lines.extend(
        [
            "",
            "Inference is limited to predictive performance on held-out ASSISTments learners.",
        ]
    )
    (output_dir / "result_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _configuration_payload(
    pfa_config: PfaConfig,
    bkt_config: BktConfig,
) -> dict[str, object]:
    return {
        "pfa": {
            **asdict(pfa_config),
            "optimizer": "L-BFGS-B",
            "selected_c": pfa_config.c_values[0] if len(pfa_config.c_values) == 1 else None,
        },
        "bkt": {
            **asdict(bkt_config),
            "starts": [asdict(start) for start in bkt_config.starts],
            "optimizer": "SLSQP",
            "parameter_bounds": {
                name: list(bounds) for name, bounds in BKT_PARAMETER_BOUNDS.items()
            },
            "guess_plus_slip_max": BKT_GUESS_SLIP_MAX,
            "selected_lambda": (
                bkt_config.shrinkage_values[0]
                if len(bkt_config.shrinkage_values) == 1
                else None
            ),
            "selected_minimum_interactions": (
                bkt_config.minimum_interactions[0]
                if len(bkt_config.minimum_interactions) == 1
                else None
            ),
        },
    }


def _execution_contract() -> dict[str, object]:
    return {
        "split": {
            "definition": "learner-disjoint 70/15/15 after sorting unique learner IDs",
            "seed": RQ1_SEED,
        },
        "metrics": {
            "primary": list(PRIMARY_METRICS),
            "secondary": ["rmse", "accuracy"],
            "scopes": ["overall_interaction", "macro_learner", "macro_skill"],
        },
        "bootstrap": {
            "replicates": BOOTSTRAP_REPLICATES,
            "seed": RQ1_SEED,
            "unit": "learner",
            "interval": "percentile_95",
        },
        "pairedComparisons": [
            {"name": name, "modelA": models[0], "modelB": models[1]}
            for name, models in PAIRED_COMPARISONS.items()
        ],
        "holmRule": "three comparisons adjusted separately within each primary metric",
    }


def run_rq1(
    *,
    mode: str,
    repo_root: Path,
    dataset_path: Path,
    output_root: Path,
    pfa_config: PfaConfig | None = None,
    bkt_config: BktConfig | None = None,
    expected_sha256: str = NORMALIZED_SHA256,
) -> Path:
    normalized_mode = mode.strip().lower()
    if normalized_mode not in {"dry-run", "final"}:
        raise ValueError("mode must be 'dry-run' or 'final'")

    if pfa_config is None:
        pfa_config = PfaConfig() if normalized_mode == "dry-run" else FINAL_PFA_CONFIG
    if bkt_config is None:
        bkt_config = BktConfig() if normalized_mode == "dry-run" else FINAL_BKT_CONFIG

    protocol_version: str | None = None
    freeze_sha256: str | None = None
    if normalized_mode == "final":
        # Binding validation intentionally occurs before fingerprinting or opening data.
        protocol_version, freeze_sha256 = validate_rq1_freeze_binding(
            repo_root,
            configuration=_configuration_payload(pfa_config, bkt_config),
            execution_contract=_execution_contract(),
            runtime={
                "python": sys.version.split()[0],
                "numpy": np.__version__,
                "pandas": pd.__version__,
                "scipy": scipy.__version__,
            },
        )

    dataset_sha256 = verify_fingerprint(dataset_path, expected_sha256)
    training_splits = frozenset({"train", "validation"})
    frames = load_rq1_splits(dataset_path, allowed_splits=training_splits)
    pfa, bkt = _fit_train_validation(
        frames["train"],
        frames["validation"],
        pfa_config=pfa_config,
        bkt_config=bkt_config,
    )

    target = output_root / ("dry_run" if normalized_mode == "dry-run" else "final_run")
    staging = output_root / f".{normalized_mode.replace('-', '_')}_staging"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    accessed_splits = ["train", "validation"]
    manifest: dict[str, object] = {
        "mode": normalized_mode,
        "protocol_version": protocol_version,
        "dataset_sha256": dataset_sha256,
        "data_accessed_splits": accessed_splits,
        "rows_loaded": {name: len(frame) for name, frame in frames.items()},
        "test_rows_loaded": len(frames.get("test", [])),
        "selection_data": ["train", "validation"],
        "final_test_used_for_tuning": False,
        "pfa_selected_c": pfa.selected_c,
        "bkt_selected_lambda": bkt.selected_lambda,
        "bkt_selected_minimum_interactions": bkt.selected_minimum_interactions,
        "configuration": _configuration_payload(pfa_config, bkt_config),
        "execution_contract": _execution_contract(),
        "implementation_sha256": {
            "orchestrator": sha256_file(Path(__file__)),
            "training": sha256_file(Path(__file__).with_name("rq1_training.py")),
            "methods": sha256_file(Path(__file__).with_name("rq1_methods.py")),
            "evaluation": sha256_file(Path(__file__).with_name("rq1_evaluation.py")),
            "normative_protocol": sha256_file(
                repo_root / "research_protocol" / "rq1_protocol.md"
            ),
        },
        "runtime": {
            "python": sys.version.split()[0],
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
        },
    }
    lock_path: Path | None = None
    try:
        _write_training_outputs(staging, pfa=pfa, bkt=bkt, manifest=manifest)
        if normalized_mode == "final":
            assert protocol_version is not None and freeze_sha256 is not None
            lock_path = begin_one_shot_final_run(
                output_root,
                protocol_version=protocol_version,
                freeze_sha256=freeze_sha256,
            )
            test_frame = load_rq1_splits(
                dataset_path,
                allowed_splits=frozenset({"test"}),
            )["test"]
            frames["test"] = test_frame
            accessed_splits.append("test")
            manifest["data_accessed_splits"] = accessed_splits
            manifest["rows_loaded"] = {name: len(frame) for name, frame in frames.items()}
            manifest["test_rows_loaded"] = len(test_frame)
            _write_final_predictions(
                staging,
                train=frames["train"],
                test=test_frame,
                pfa=pfa,
                bkt=bkt,
            )
        _finalize_manifest(staging, manifest)
        if target.exists():
            shutil.rmtree(target)
        staging.replace(target)
        if lock_path is not None:
            finish_one_shot_final_run(
                lock_path,
                status="COMPLETE",
                details={
                    "runManifestSha256": sha256_file(target / "run_manifest.json"),
                    "finalRunDirectory": str(target),
                },
            )
    except Exception as error:
        if lock_path is not None:
            finish_one_shot_final_run(
                lock_path,
                status="FAILED",
                details={"errorType": type(error).__name__, "message": str(error)},
            )
        raise
    return target


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("dry-run", "final"), required=True)
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
    )
    parser.add_argument("--dataset", type=Path)
    parser.add_argument("--output-root", type=Path)
    args = parser.parse_args()
    repo_root = args.repo_root.resolve()
    dataset = args.dataset or (
        repo_root
        / "research_plan"
        / "assistments"
        / "derived"
        / "candidate_kt_dataset.csv"
    )
    output_root = args.output_root or repo_root / "final_research" / "rq1"
    try:
        target = run_rq1(
            mode=args.mode,
            repo_root=repo_root,
            dataset_path=dataset.resolve(),
            output_root=output_root.resolve(),
        )
    except ProtocolGateError as error:
        logging.error("RQ1 FINAL RUN BLOCKED: %s", error)
        return 2
    print(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
