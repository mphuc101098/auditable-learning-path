"""Fail-closed outcome checkpoint adapter; never invokes the study executor."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, fields, replace
from pathlib import Path
from typing import Any, Mapping, Sequence

from .contracts import ContractError, ExecutedPrefix, LatentState, LearnerParameters, ObservedResponses, OutcomeRecord, PolicyView, validate_outcome_record
from .estimation import estimate, estimated_weak
from .experiment import FROZEN_ROOT, load_manifest
from .gate_p_archive import GatePArchiveError, _write_once
from .gate_p_chunk_archive import StudyChunkArchive
from .gate_p_plan import build_plan
from .graph import EnvironmentGraph, load_decision_graph
from .outcomes import evaluate
from .policies import full_path
from .rng import RNG_VERSION, Streams, canonical_bytes
from .transition import TransitionConfig, event_disturbances, transition


ROOT = Path(__file__).resolve().parents[1]
GATE_V_MANIFEST = ROOT / "research_audit/phase_02b_gate_v_remediation/07_UPDATED_IMPLEMENTATION_MANIFEST.json"
GATE_P_MANIFEST = ROOT / "research_audit/phase_02c_gate_p/13_PREEXECUTION_MANIFEST.json"
ORIGINAL_GRAPH = FROZEN_ROOT / "source_snapshot/knowledge_graph_adjudicated.json"
POLICIES = frozenset(("RANDOM", "B1", "B3", "P", "G-M", "G-R", "G-PDS"))
ROW_FIELDS = frozenset(field.name for field in fields(OutcomeRecord))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _scientific_binding() -> dict[str, str]:
    reviewed = json.loads(GATE_V_MANIFEST.read_bytes())
    hashes = {entry["path"]: entry["sha256"] for entry in reviewed["sha256"]}
    if len(hashes) != 16:
        raise GatePArchiveError("Gate V source inventory is incomplete")
    for relative, expected in hashes.items():
        target = (ROOT / relative).resolve()
        if not target.is_relative_to(ROOT) or _sha(target) != expected:
            raise GatePArchiveError("independently reviewed source identity changed")
    return hashes


def _factors(cell: Mapping[str, Any]) -> tuple[Any, ...]:
    sensitivity = cell["sensitivity"]
    return (cell["block"], cell["environment"], cell["graphMode"], cell["budget"],
            None if sensitivity is None else sensitivity["axis"],
            None if sensitivity is None else sensitivity["level"],
            None if sensitivity is None else sensitivity["value"])


def _row_from_json(value: Any) -> OutcomeRecord:
    if not isinstance(value, dict) or set(value) != ROW_FIELDS:
        raise GatePArchiveError("outcome row schema mismatch")
    normalized = dict(value)
    if not isinstance(normalized["condition_factors"], (list, tuple)) or len(normalized["condition_factors"]) != 7:
        raise GatePArchiveError("outcome factor schema mismatch")
    normalized["condition_factors"] = tuple(normalized["condition_factors"])
    try:
        return OutcomeRecord(**normalized)
    except TypeError as exc:
        raise GatePArchiveError("invalid outcome row") from exc


def _parameter_fingerprints(payload: Mapping[str, Any]) -> dict[int, bytes] | None:
    if payload["traces"] is None:
        return None
    return {trace["learner_id"]: canonical_bytes({
        "learner_rate": trace["transition"]["learner_rate"],
        "concept_learnability": trace["transition"]["concept_learnability"],
    }) for trace in payload["traces"] if trace["policy"] == "B1"}


class CommitCheckedChunkArchive(StudyChunkArchive):
    """Keep the frozen chunk format while verifying only a newly committed record."""

    def save(self, chunk_id: str, payload: Mapping[str, Any]) -> str:
        path = self._path(chunk_id)
        if (self.root / "complete.json").exists() or self._path(chunk_id, failure=True).exists():
            raise GatePArchiveError("completed or failed study chunk cannot be replaced")
        if payload.get("chunk_id") != chunk_id:
            raise GatePArchiveError("study chunk ID mismatch")
        wrapper = {"chunk_id": chunk_id, "binding_sha256": self.binding_sha256,
                   "payload": dict(payload), "payload_sha256": hashlib.sha256(canonical_bytes(payload)).hexdigest()}
        digest = _write_once(path, wrapper)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise GatePArchiveError("newly committed study chunk readback differs")
        return digest


class FrozenOutcomeArchive:
    """Validate complete paired replication rows before immutable chunk storage."""

    def __init__(self, root: Path, *, fixture_only: bool = False) -> None:
        if type(fixture_only) is not bool:
            raise GatePArchiveError("fixture-only mode must be an explicit boolean")
        self.fixture_only = fixture_only
        self.manifest = load_manifest()
        self.cells = {cell["cellId"]: cell for cell in self.manifest["cells"]}
        self.paired_cells = {}
        for cell in self.manifest["cells"]:
            partner = next(other for other in self.manifest["cells"]
                           if other["block"] == cell["block"] and other["environment"] == cell["environment"]
                           and other["graphMode"] == cell["graphMode"] and other["sensitivity"] == cell["sensitivity"]
                           and other["budget"] != cell["budget"])
            self.paired_cells[cell["cellId"]] = partner["cellId"]
        plan = build_plan()
        gate_p = json.loads(GATE_P_MANIFEST.read_bytes())
        if gate_p["scientific_execution"] != "SIMULATION_V2_NOT_EXECUTED" or len(gate_p["graph_draws"]) != 100:
            raise GatePArchiveError("Gate P Graph catalogue is incomplete")
        for source in gate_p["gate_p_source_hashes"]:
            target = (ROOT / source["path"]).resolve()
            if not target.is_relative_to(ROOT) or _sha(target) != source["sha256"]:
                raise GatePArchiveError("Gate P source identity changed")
        source_hashes: set[str] = set()
        for draw in gate_p["graph_draws"]:
            target = (ROOT / draw["path"]).resolve()
            if not target.is_relative_to(ROOT) or _sha(target) != draw["sha256"]:
                raise GatePArchiveError("prescribed Graph record identity changed")
            wrapper = json.loads(target.read_bytes())
            if (wrapper["payload"]["derived_graph_hash"] != draw["derived_graph_hash"]
                    or wrapper["payload"]["record_id"] != draw["record_id"]):
                raise GatePArchiveError("Graph record identity differs from catalogue")
            source_hashes.add(wrapper["payload"]["source_graph_hash"])
        if len(source_hashes) != 1:
            raise GatePArchiveError("prescribed draws disagree on original Graph identity")
        self.source_graph_hash = source_hashes.pop()
        self.graph_hashes = {(draw["treatment"], draw["draw_index"]): draw["derived_graph_hash"]
                             for draw in gate_p["graph_draws"]}
        self.environment_graphs = {}
        for draw in gate_p["graph_draws"]:
            record = json.loads((ROOT / draw["path"]).read_bytes())["payload"]
            graph = EnvironmentGraph(frozenset(record["nodes"]),
                                     frozenset(tuple(edge) for edge in record["edges"]))
            if graph.hash() != draw["derived_graph_hash"]:
                raise GatePArchiveError("Graph record content differs from frozen catalogue")
            self.environment_graphs[(draw["treatment"], draw["draw_index"])] = graph
        if len(self.graph_hashes) != 100:
            raise GatePArchiveError("duplicate Gate P Graph draw identity")
        self.original_graph_sha256 = _sha(ORIGINAL_GRAPH)
        if self.original_graph_sha256 != gate_p["source_integrity"]["original_graph_sha256"]:
            raise GatePArchiveError("original Graph identity changed")
        self.decision_graph = load_decision_graph(ORIGINAL_GRAPH, self.original_graph_sha256)
        scientific = _scientific_binding()
        self.binding = {
            "expected_ids": plan["expected_ids"],
            "frozen_protocol_sha256": _sha(FROZEN_ROOT / "PROTOCOL_V2_FROZEN.md"),
            "experiment_manifest_sha256": _sha(FROZEN_ROOT / "EXPERIMENT_MANIFEST.json"),
            "gate_v_source_manifest_sha256": _sha(GATE_V_MANIFEST),
            "gate_p_graph_catalogue_sha256": _sha(GATE_P_MANIFEST),
            "outcome_adapter_sha256": _sha(Path(__file__)),
            "vector_adapter_sha256": _sha(Path(__file__).with_name("preexecution_vector_adapter.py")),
            "original_graph_sha256": self.original_graph_sha256,
            "scientific_source_hashes": scientific,
            "master_seed": plan["master_seed"],
            "record_schema": "outcome-checkpoint-v3",
            "fixture_only": fixture_only,
        }
        self.run_id = hashlib.sha256(canonical_bytes(self.binding)).hexdigest()
        self.store = CommitCheckedChunkArchive(root, {**self.binding, "run_id": self.run_id})
        self.inspect()

    def _identity(self, cell_id: str, graph_draw_id: int, replication_id: int) -> tuple[str, Mapping[str, Any], str]:
        cell = self.cells.get(cell_id)
        if cell is None or type(graph_draw_id) is not int or type(replication_id) is not int:
            raise GatePArchiveError("unknown cell or invalid Graph/replication ID")
        if not 1 <= graph_draw_id <= 20 or not 1 <= replication_id <= 4:
            raise GatePArchiveError("Graph/replication ID outside frozen schedule")
        chunk_id = f"{cell_id}--g{graph_draw_id:02}--r{replication_id:02}"
        if chunk_id not in self.store.expected:
            raise GatePArchiveError("checkpoint absent from frozen schedule")
        mode = cell["graphMode"]
        graph_hash = self.graph_hashes.get((mode, graph_draw_id)) if mode not in ("NONE", "EXACT") else self.source_graph_hash
        if graph_hash is None:
            raise GatePArchiveError("Graph draw missing from frozen catalogue")
        return chunk_id, cell, graph_hash

    def _environment_graph(self, cell: Mapping[str, Any], draw: int) -> EnvironmentGraph | None:
        mode = cell["graphMode"]
        if mode == "NONE":
            return None
        if mode == "EXACT":
            return EnvironmentGraph(self.decision_graph.nodes, self.decision_graph.edges)
        return self.environment_graphs[(mode, draw)]

    @staticmethod
    def _transition_config(cell: Mapping[str, Any]) -> TransitionConfig:
        sensitivity = cell["sensitivity"]
        return (replace(TransitionConfig(), eta=sensitivity["value"])
                if sensitivity is not None and sensitivity["axis"] == "eta"
                else TransitionConfig())

    def _validate_rows(self, rows: Sequence[OutcomeRecord], cell: Mapping[str, Any], graph: int, rep: int) -> None:
        if len(rows) != 20 * len(POLICIES):
            raise GatePArchiveError("checkpoint needs 20 complete seven-policy learner vectors")
        by_learner: dict[int, dict[str, OutcomeRecord]] = {}
        for row in rows:
            try:
                validate_outcome_record(row)
            except ContractError as exc:
                raise GatePArchiveError("invalid scientific outcome contract") from exc
            if (row.cell_id != cell["cellId"] or row.graph_draw_id != graph or row.replication_id != rep
                    or row.budget != cell["budget"] or row.condition_factors != _factors(cell)
                    or row.policy not in POLICIES or not 1 <= row.learner_id <= 20):
                raise GatePArchiveError("outcome identity/factors differ from frozen checkpoint")
            policies = by_learner.setdefault(row.learner_id, {})
            if row.policy in policies:
                raise GatePArchiveError("duplicate learner-policy outcome")
            policies[row.policy] = row
        if set(by_learner) != set(range(1, 21)):
            raise GatePArchiveError("learner vector is incomplete")
        for policies in by_learner.values():
            if set(policies) != POLICIES:
                raise GatePArchiveError("policy vector is incomplete")
            if len({(r.true_weak_count, r.estimated_weak_count, r.actual_actions, r.primary_reason)
                    for r in policies.values()}) != 1:
                raise GatePArchiveError("paired policies disagree on learner state or missingness")

    def _validate_payload(self, payload: Mapping[str, Any]) -> None:
        if set(payload) != {"schema_version", "run_id", "chunk_id", "cell_id", "graph_draw_id",
                            "replication_id", "graph_sha256", "state", "learner_provenance", "rows", "traces"}:
            raise GatePArchiveError("checkpoint payload schema mismatch")
        if payload["schema_version"] != "outcome-checkpoint-v3" or payload["run_id"] != self.run_id or payload["state"] != "COMPLETE":
            raise GatePArchiveError("checkpoint schema/run/state mismatch")
        chunk_id, cell, graph_hash = self._identity(payload["cell_id"], payload["graph_draw_id"], payload["replication_id"])
        if payload["chunk_id"] != chunk_id or payload["graph_sha256"] != graph_hash or not isinstance(payload["rows"], list):
            raise GatePArchiveError("checkpoint Graph/hash/row binding mismatch")
        provenance = payload["learner_provenance"]
        if (not isinstance(provenance, dict) or set(provenance) != {str(i) for i in range(1, 21)}
                or any(not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
                       for value in provenance.values())):
            raise GatePArchiveError("learner provenance must bind all 20 paired learners")
        rows = [_row_from_json(value) for value in payload["rows"]]
        self._validate_rows(rows, cell, payload["graph_draw_id"], payload["replication_id"])
        self._validate_traces(payload["traces"], rows, provenance, cell, payload["graph_draw_id"], payload["replication_id"])

    def _validate_traces(self, traces: Any, rows: Sequence[OutcomeRecord], provenance: Mapping[str, str],
                         cell: Mapping[str, Any], graph: int, rep: int) -> None:
        if traces is None:
            if not self.fixture_only:
                raise GatePArchiveError("production checkpoint requires detailed trace")
            return
        if not isinstance(traces, list) or len(traces) != len(rows):
            raise GatePArchiveError("detailed trace is missing or incomplete")
        by_key = {(row.learner_id, row.policy): row for row in rows}
        seen: set[tuple[int, str]] = set()
        per_learner: dict[int, str] = {}
        per_learner_parameters: dict[int, bytes] = {}
        replication_learnability: bytes | None = None
        for trace in traces:
            if not isinstance(trace, dict) or set(trace) != {"learner_id", "policy", "baseline", "observations",
                    "mastery", "estimated_weak", "full_path", "executed_prefix", "final_state", "outcome", "rng",
                    "transition"}:
                raise GatePArchiveError("detailed trace schema mismatch")
            key = (trace["learner_id"], trace["policy"])
            if key not in by_key or key in seen:
                raise GatePArchiveError("duplicate or unknown learner-policy trace")
            seen.add(key)
            row = by_key[key]
            try:
                baseline = LatentState(trace["baseline"])
                observations = ObservedResponses({k: tuple(v) for k, v in trace["observations"].items()})
                final = LatentState(trace["final_state"])
                mastery = estimate(observations)
                weak = estimated_weak(mastery).concepts
                path = tuple(trace["full_path"])
                prefix = tuple(trace["executed_prefix"])
                recomputed = evaluate(baseline, final, ExecutedPrefix(prefix, row.budget))
            except (ContractError, TypeError, ValueError, AttributeError, KeyError) as exc:
                raise GatePArchiveError("invalid detailed trace dimensions or values") from exc
            nodes = self.decision_graph.nodes
            try:
                declared_weak = set(trace["estimated_weak"])
                path_nodes = set(path)
                graph_violation = (row.policy not in ("B1", "RANDOM") and any(
                    path.index(ancestor) > path.index(concept) for concept in path
                    for ancestor in self.decision_graph.ancestors(concept) & weak))
            except (TypeError, ValueError, KeyError) as exc:
                raise GatePArchiveError("invalid detailed trace path") from exc
            if (set(baseline.values) != set(observations.values) or set(final.values) != set(baseline.values)
                    or set(baseline.values) != set(mastery.values)
                    or (not self.fixture_only and set(baseline.values) != nodes)
                    or (not self.fixture_only and any(len(history) != 6 for history in observations.values.values()))
                    or trace["mastery"] != dict(mastery.values)
                    or declared_weak != weak or len(trace["estimated_weak"]) != len(weak)
                    or not path_nodes <= nodes or len(path) != len(weak) or path_nodes != weak
                    or len(path) != len(path_nodes) or prefix != path[:min(row.budget, len(path))]
                    or graph_violation):
                raise GatePArchiveError("detailed trace path/mastery/domain mismatch")
            if not self.fixture_only:
                view = PolicyView(mastery, estimated_weak(mastery), self.decision_graph)
                expected_path = full_path(row.policy, view, Streams(self.binding["master_seed"]),
                                          (graph, rep, row.learner_id)).concepts
                if path != expected_path:
                    raise GatePArchiveError("frozen named-policy ordering mismatch")
            rng = trace["rng"]
            expected_rng = {"master_seed": self.binding["master_seed"], "graph_draw_id": graph,
                            "replication_id": rep, "learner_id": row.learner_id, "policy": row.policy,
                            "action_steps": list(range(len(prefix))), "policy_domain": "policy_random",
                            "policy_key": [graph, rep, row.learner_id], "rng_version": RNG_VERSION}
            if rng != expected_rng:
                raise GatePArchiveError("detailed trace RNG identity mismatch")
            if not self.fixture_only:
                transition_trace = trace["transition"]
                if not isinstance(transition_trace, dict) or set(transition_trace) != {
                        "learner_rate", "concept_learnability", "environment_graph_sha256",
                        "disturbances", "states"}:
                    raise GatePArchiveError("frozen transition trace missing")
                environment = self._environment_graph(cell, graph)
                expected_hash = None if environment is None else environment.hash()
                if transition_trace["environment_graph_sha256"] != expected_hash:
                    raise GatePArchiveError("transition environment Graph identity mismatch")
                try:
                    parameters = LearnerParameters(transition_trace["concept_learnability"],
                                                   transition_trace["learner_rate"])
                    h = (.2 if cell["sensitivity"] is None or cell["sensitivity"]["axis"] != "learner_rate_width"
                         else cell["sensitivity"]["value"])
                    if (set(parameters.concept_learnability) != nodes
                            or not 1 - h <= parameters.learner_rate <= 1 + h
                            or any(not .8 <= value <= 1.2 for value in parameters.concept_learnability.values())):
                        raise GatePArchiveError("learner transition parameters outside frozen bounds")
                    disturbances = transition_trace["disturbances"]
                    states = transition_trace["states"]
                    if (not isinstance(disturbances, list) or not isinstance(states, list)
                            or len(disturbances) != len(prefix) or len(states) != len(prefix)):
                        raise GatePArchiveError("transition step trace incomplete")
                    state = baseline
                    streams = Streams(self.binding["master_seed"])
                    for step, studied in enumerate(prefix):
                        expected_noise = event_disturbances(streams, graph, rep, row.learner_id, step,
                                                            studied, environment, cell["environment"],
                                                            self._transition_config(cell).noise_sd)
                        if disturbances[step] != expected_noise:
                            raise GatePArchiveError("transition disturbance replay mismatch")
                        state = transition(state, studied, environment, parameters, cell["environment"],
                                           expected_noise, self._transition_config(cell))
                        if dict(state.values) != states[step]:
                            raise GatePArchiveError("transition intermediate state replay mismatch")
                    if dict(state.values) != dict(final.values):
                        raise GatePArchiveError("transition final state replay mismatch")
                except (ContractError, TypeError, ValueError, AttributeError, KeyError) as exc:
                    raise GatePArchiveError("invalid frozen transition trace") from exc
                parameter_bytes = canonical_bytes({"learner_rate": parameters.learner_rate,
                    "concept_learnability": dict(parameters.concept_learnability)})
                if per_learner_parameters.setdefault(row.learner_id, parameter_bytes) != parameter_bytes:
                    raise GatePArchiveError("paired policies disagree on learner parameters")
                learnability_bytes = canonical_bytes(dict(parameters.concept_learnability))
                if replication_learnability is None:
                    replication_learnability = learnability_bytes
                elif replication_learnability != learnability_bytes:
                    raise GatePArchiveError("replication concept learnability differs across learners")
            elif trace["transition"] is not None:
                raise GatePArchiveError("fixture-only trace must not claim production transition replay")
            if (trace["outcome"] != asdict(recomputed) or row.primary != recomputed.primary
                    or row.primary_reason != recomputed.primary_reason
                    or row.actual_actions != recomputed.actual_actions
                    or row.true_weak_count != recomputed.true_weak_count
                    or row.estimated_weak_count != len(weak)):
                raise GatePArchiveError("scalar/detailed trace outcome mismatch")
            digest = hashlib.sha256(canonical_bytes({"baseline": dict(baseline.values),
                "observations": {k: list(v) for k, v in observations.values.items()}})).hexdigest()
            if digest != provenance[str(row.learner_id)] or per_learner.setdefault(row.learner_id, digest) != digest:
                raise GatePArchiveError("learner trace provenance mismatch")
        if seen != set(by_key):
            raise GatePArchiveError("detailed trace missing learner-policy record")

    def save(self, cell_id: str, graph_draw_id: int, replication_id: int, rows: Sequence[OutcomeRecord],
             learner_provenance: Mapping[str, str], traces: Sequence[Mapping[str, Any]] | None = None) -> str:
        chunk_id, cell, graph_hash = self._identity(cell_id, graph_draw_id, replication_id)
        self._validate_rows(rows, cell, graph_draw_id, replication_id)
        payload = {"schema_version": "outcome-checkpoint-v3", "run_id": self.run_id,
                   "chunk_id": chunk_id, "cell_id": cell_id, "graph_draw_id": graph_draw_id,
                   "replication_id": replication_id, "graph_sha256": graph_hash, "state": "COMPLETE",
                   "learner_provenance": dict(learner_provenance),
                   "rows": [asdict(row) for row in sorted(rows, key=lambda r: (r.learner_id, r.policy))],
                   "traces": None if traces is None else sorted((dict(t) for t in traces),
                                                                  key=lambda t: (t["learner_id"], t["policy"]))}
        self._validate_payload(payload)
        partner_id = self.paired_cells[cell_id]
        partner_path = self.store.root / "chunks" / f"{partner_id}--g{graph_draw_id:02}--r{replication_id:02}.json"
        if partner_path.exists():
            partner = json.loads(partner_path.read_bytes())["payload"]
            if partner["learner_provenance"] != payload["learner_provenance"] or partner["graph_sha256"] != graph_hash:
                raise GatePArchiveError("cross-budget learner/Graph pairing changed")
            if not self.fixture_only and _parameter_fingerprints(partner) != _parameter_fingerprints(payload):
                raise GatePArchiveError("cross-budget learner parameters changed")
        return self.store.save(chunk_id, payload)

    def fail(self, cell_id: str, graph_draw_id: int, replication_id: int, cause: str) -> None:
        chunk_id, _cell, _hash = self._identity(cell_id, graph_draw_id, replication_id)
        self.store.fail(chunk_id, cause)

    def inspect(self) -> dict[str, str]:
        records = self.store.inspect()
        unmatched: dict[str, tuple[Mapping[str, str], str, dict[int, bytes] | None]] = {}
        for chunk_id in records:
            wrapper = json.loads((self.store.root / "chunks" / f"{chunk_id}.json").read_bytes())
            payload = wrapper["payload"]
            self._validate_payload(payload)
            partner_id = self.paired_cells[payload["cell_id"]]
            partner_key = f"{partner_id}--g{payload['graph_draw_id']:02}--r{payload['replication_id']:02}"
            fingerprints = None if self.fixture_only else _parameter_fingerprints(payload)
            partner = unmatched.pop(partner_key, None)
            if partner is None:
                unmatched[chunk_id] = (payload["learner_provenance"], payload["graph_sha256"], fingerprints)
                continue
            if partner[0] != payload["learner_provenance"] or partner[1] != payload["graph_sha256"]:
                raise GatePArchiveError("cross-budget learner/Graph pairing changed")
            if not self.fixture_only and partner[2] != fingerprints:
                raise GatePArchiveError("cross-budget learner parameters changed")
        return records

    def load_checkpoint(self, cell_id: str, graph_draw_id: int, replication_id: int) -> tuple[OutcomeRecord, ...]:
        chunk_id, _cell, _graph_hash = self._identity(cell_id, graph_draw_id, replication_id)
        if chunk_id not in self.inspect():
            raise GatePArchiveError("checkpoint is missing or not committed")
        wrapper = json.loads((self.store.root / "chunks" / f"{chunk_id}.json").read_bytes())
        return tuple(_row_from_json(value) for value in wrapper["payload"]["rows"])

    def complete(self) -> str:
        self.inspect()
        return self.store.complete()
