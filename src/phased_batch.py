"""Model-phased batch processing: the memory-churn fix for the trinity pipeline.

Root cause addressed: the per-row path alternates between Ollama models every row, and keep_alive=0
reloads each one per call - the machine pays a model load per lane call. This driver processes a chunk
of rows in PER-MODEL phases: the verifier model is loaded once, classifies every row in the chunk, then
releases; the tertiary model (resident) is called next; deliberation re-votes follow in their own
per-model phases; the judge phase ends with llama3.1 loaded once for every row that needs corroboration.

Memory profile: only one non-resident Ollama model is held at a time during its phase (bounded by the
chunk), instead of loading/unloading per row. Throughput profile: loads drop from ~2 per row to ~4 per
chunk. The per-row and phased paths share `_assemble_trinity_result`, and the differential test pins
flag/category equivalence, so this is a scheduling change, not a scoring change.

Activation: SPOT_PHASED_BATCHES=1 (default off until measured), chunk size SPOT_PHASED_CHUNK (default 20).
"""
from __future__ import annotations

import os
from typing import Callable, List, Optional

from src.classifier import (
    _alternate_classifier_route,
    _assemble_trinity_result,
    _classify_deliberation,
    _classify_with_backend,
    _majority_category,
    _normalize_backend_result,
    _ollama_keep_alive,
    _tertiary_classifier_route,
    classify_row,
)
from src.lanes import load_lane_config
from src.models import ClassificationResult, InputRow

PHASED_CHUNK = int(os.getenv("SPOT_PHASED_CHUNK", "20") or "20")
PHASE_HOLD_SEC = "10m"  # held open during a phase; the phase's last call releases


def _phase_keep_alive(model_name: str, index: int, count: int) -> Optional[str]:
    """Override only models whose residency policy releases per call; resident models keep their policy."""
    if _ollama_keep_alive(model_name) != "0":
        return None
    if count <= 1:
        return "0"
    return PHASE_HOLD_SEC if index < count - 1 else "0"


def _draft(row: InputRow, primary: ClassificationResult) -> str:
    return primary.drafted_text or row.post_text.strip()


def classify_chunk_phased(
    rows: List[InputRow],
    ssot,
    review_mode: str,
    model_name: str = "",
    progress_callback: Optional[Callable[[ClassificationResult], None]] = None,
) -> List[ClassificationResult]:
    """Classify one chunk through per-model phases; returns results in the input order."""
    rows = list(rows)
    n = len(rows)
    lanes_config = load_lane_config()

    # Phase P - primary lane (in-process MLX).
    primaries = [classify_row(row, ssot, review_mode, model_name) for row in rows]

    alt_route, alt_used = _alternate_classifier_route(model_name)
    ter_route, ter_used = _tertiary_classifier_route(model_name)

    verifiers: List[Optional[ClassificationResult]] = [None] * n
    tertiaries: List[Optional[ClassificationResult]] = [None] * n

    # Phase Q - verifier: one load for the whole chunk.
    if alt_used:
        for i, row in enumerate(rows):
            try:
                result = _classify_with_backend(
                    _draft(row, primaries[i]), ssot, backend=alt_route.backend,
                    model_name=alt_route.model_name,
                    keep_alive=_phase_keep_alive(alt_route.model_name, i, n),
                )
                verifiers[i] = _normalize_backend_result(
                    row=row, drafted_text=_draft(row, primaries[i]), result=result, text=row.post_text.strip(),
                )
            except Exception:
                verifiers[i] = None

    # Phase G - tertiary (resident policy; no override).
    if ter_used:
        for i, row in enumerate(rows):
            try:
                result = _classify_with_backend(
                    _draft(row, primaries[i]), ssot, backend=ter_route.backend, model_name=ter_route.model_name,
                )
                tertiaries[i] = _normalize_backend_result(
                    row=row, drafted_text=_draft(row, primaries[i]), result=result, text=row.post_text.strip(),
                )
            except Exception:
                tertiaries[i] = None

    # Decide unanimity per row; disagreement rows go to deliberation.
    per_row: List[dict] = []
    deliberation_indices: List[int] = []
    for i, primary in enumerate(primaries):
        lanes = [primary]
        for lane in (verifiers[i], tertiaries[i]):
            if lane is not None:
                lanes.append(lane)
        categories = [lane.category for lane in lanes]
        unanimous = len(lanes) >= 3 and len(set(categories)) == 1
        flags: List[str] = list(primary.flags or []) + ["TRINITY_EVALUATED"]
        votes = dict(primary.model_votes or {})
        for lane in lanes[1:]:
            if lane.resolved_model_version:
                votes[lane.resolved_model_version] = lane.category
        proposals = [(lane.category, lane.explanation or "", lane.resolved_model_version or "") for lane in lanes]
        if unanimous:
            flags.append("TRINITY_UNANIMOUS")
            per_row.append({"lanes": lanes, "proposals": proposals, "re_votes": [], "flags": flags,
                            "final_category": categories[0], "unanimous": True, "votes": votes})
        else:
            deliberation_indices.append(i)
            per_row.append({"lanes": lanes, "proposals": proposals, "re_votes": [], "flags": flags,
                            "final_category": None, "unanimous": False, "votes": votes})

    # Deliberation in PER-MODEL phases so each Ollama model loads once for all re-votes it owes.
    if deliberation_indices:
        re_vote_slots: dict[tuple[int, str], dict] = {}
        # Minority-only re-vote rule (mirrors _adjudicate_trinity): only dissenting lanes justify; the
        # agreeing majority stands. All-three-differ re-votes everyone. Un-re-voted lanes keep their
        # ORIGINAL vote in the closing rule.
        from collections import Counter as _Counter

        re_vote_rows: dict[int, set[str]] = {}
        for i in deliberation_indices:
            lanes = per_row[i]["lanes"]
            categories = [lane.category for lane in lanes]
            majority, count = _Counter(categories).most_common(1)[0]
            re_vote_rows[i] = (
                {lane.resolved_model_version for lane in lanes if lane.category != majority}
                if count >= 2 else {lane.resolved_model_version for lane in lanes}
            )
        # Primary re-votes (in-process MLX, shared service when configured).
        for i in deliberation_indices:
            lane = per_row[i]["lanes"][0]
            if not lane.resolved_model_version or lane.resolved_model_version not in re_vote_rows[i]:
                continue
            try:
                re_vote = _classify_deliberation(_draft(rows[i], primaries[i]), ssot,
                                                 lane.resolved_model_version, per_row[i]["proposals"])
                re_vote_slots[(i, lane.resolved_model_version)] = {
                    "model": lane.resolved_model_version, "category": re_vote.category,
                    "explanation": re_vote.explanation or "",
                }
            except Exception:
                pass
        # Verifier re-votes, one phase.
        if alt_used:
            for j, i in enumerate(deliberation_indices):
                lanes = per_row[i]["lanes"]
                if len(lanes) < 2 or not lanes[1].resolved_model_version:
                    continue
                lane = lanes[1]
                if lane.resolved_model_version not in re_vote_rows[i]:
                    continue
                try:
                    re_vote = _classify_deliberation(
                        _draft(rows[i], primaries[i]), ssot, lane.resolved_model_version,
                        per_row[i]["proposals"],
                        keep_alive=_phase_keep_alive(alt_route.model_name, j, len(deliberation_indices)),
                    )
                    re_vote_slots[(i, lane.resolved_model_version)] = {
                        "model": lane.resolved_model_version, "category": re_vote.category,
                        "explanation": re_vote.explanation or "",
                    }
                except Exception:
                    pass
        # Tertiary re-votes (resident).
        if ter_used:
            for i in deliberation_indices:
                lanes = per_row[i]["lanes"]
                if len(lanes) < 3 or not lanes[2].resolved_model_version:
                    continue
                lane = lanes[2]
                if lane.resolved_model_version not in re_vote_rows[i]:
                    continue
                try:
                    re_vote = _classify_deliberation(_draft(rows[i], primaries[i]), ssot,
                                                     lane.resolved_model_version, per_row[i]["proposals"])
                    re_vote_slots[(i, lane.resolved_model_version)] = {
                        "model": lane.resolved_model_version, "category": re_vote.category,
                        "explanation": re_vote.explanation or "",
                    }
                except Exception:
                    pass

        for i in deliberation_indices:
            entry = per_row[i]
            entry["re_votes"] = [re_vote_slots.get((i, lane.resolved_model_version))
                                 if lane.resolved_model_version else None for lane in entry["lanes"]]
            revote_categories = [
                re_vote["category"] if re_vote else lane.category
                for lane, re_vote in zip(entry["lanes"], entry["re_votes"])
            ]
            if len(revote_categories) >= 3 and len(set(revote_categories)) == 1:
                entry["flags"].append("TRINITY_REVOTE_UNANIMOUS")
                entry["final_category"] = revote_categories[0]
            else:
                entry["flags"].append("TRINITY_DISAGREEMENT")
                entry["flags"].append("REVIEW_REQUIRED")
                entry["final_category"] = _majority_category([lane.category for lane in entry["lanes"]])

    # Phase J - judge: JEV decides every row; llama corroboration is loaded once for the rows that need
    # it. (run_judge's solo-skip already avoids the llama call on unanimous high-confidence rows.)
    judge_model = getattr(lanes_config, "judge_model", "llama3.1:8b")
    results: List[ClassificationResult] = []
    for i, (row, primary) in enumerate(zip(rows, primaries)):
        entry = per_row[i]
        assembled = _assemble_trinity_result(
            row=row, primary=primary, lanes=entry["lanes"], proposals=entry["proposals"],
            re_votes=entry["re_votes"], flags=entry["flags"], final_category=entry["final_category"],
            unanimous=entry["unanimous"], drafted_text=_draft(row, primary), votes=entry["votes"],
            ssot=ssot, review_mode=review_mode,
            llama_keep_alive=_phase_keep_alive(judge_model, i, n),
        )
        results.append(assembled)
        if progress_callback:
            progress_callback(assembled)
    return results
