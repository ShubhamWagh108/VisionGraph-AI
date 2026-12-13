"""
app.retrieval.fusion.wrrf_fusion
================================
Weighted Reciprocal Rank Fusion (wRRF) engine merging candidates across multimodal
retrieval indices (text, table, visual, lexical) using dynamic intent weights.
"""

from __future__ import annotations

from typing import Dict, List, Any
from app.utils.logger import get_logger

log = get_logger(__name__)


class wRRFFusion:
    """Weighted Reciprocal Rank Fusion ranking algorithm."""

    @classmethod
    def fuse(
        cls,
        modality_results: Dict[str, List[Any]],
        weights: Dict[str, float],
        k: int = 60,
    ) -> List[Dict[str, Any]]:
        """Combine ranked result lists from diverse modalities.

        Args:
            modality_results: Dict mapping modality name -> ranked list of items.
            weights: Dict mapping modality name -> float boost weight.
            k: RRF smoothing denominator constant.

        Returns:
            Unified ranked list of candidate dictionaries with computed 'wrrf_score'.
        """
        scores: Dict[str, float] = {}
        items: Dict[str, Dict[str, Any]] = {}

        for mod, results in modality_results.items():
            w = weights.get(mod, 1.0)
            for rank, item in enumerate(results, start=1):
                # Extract identifier (id, chunk_id, or entity name)
                if isinstance(item, dict):
                    item_id = item.get("id") or item.get("chunk_id") or item.get("entity") or str(item)
                    item_data = dict(item)
                else:
                    item_id = getattr(item, "id", None) or getattr(item, "chunk_id", None) or getattr(item, "entity", str(item))
                    item_data = {"object": item, "content": getattr(item, "content", ""), "id": item_id}

                item_id_str = str(item_id).lower()
                current_score = scores.get(item_id_str, 0.0)
                contribution = w / (k + rank)
                scores[item_id_str] = current_score + contribution

                if item_id_str not in items:
                    item_data["sources"] = [mod]
                    items[item_id_str] = item_data
                else:
                    if mod not in items[item_id_str].setdefault("sources", []):
                        items[item_id_str]["sources"].append(mod)

        # Normalize and build final list
        max_score = max(scores.values()) if scores else 1.0
        if max_score == 0.0:
            max_score = 1.0

        fused_list = []
        for id_str, raw_score in scores.items():
            data = items[id_str]
            data["wrrf_score"] = raw_score
            data["confidence_score"] = round(raw_score / max_score, 4)
            fused_list.append(data)

        fused_list.sort(key=lambda x: x["wrrf_score"], reverse=True)
        log.debug("wRRFFusion fused %d candidate lists into %d items.", len(modality_results), len(fused_list))
        return fused_list
