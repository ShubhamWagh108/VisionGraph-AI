"""
app.ingestion.routers.modality_router
=====================================
Routes extracted multimodal layout objects to appropriate specialized embedding models
and target storage indices.
"""

from __future__ import annotations

from typing import Dict, List, Tuple
from app.models.retrieval_object import RetrievalObject
from app.embeddings.embedding_factory import embedding_factory
from app.utils.config import get_config
from app.utils.logger import get_logger

log = get_logger(__name__)
_cfg = get_config()


class ModalityRouter:
    """Dispatches layout items to embedders and organizes them for storage indices."""

    @classmethod
    def process_objects(cls, objects: List[RetrievalObject]) -> Dict[str, List[RetrievalObject]]:
        """Embed objects according to modality and group by target vector index name.
        
        Returns:
            Dict mapping index_name -> List[RetrievalObject] with computed embeddings.
        """
        if not objects:
            return {}

        text_items: List[RetrievalObject] = []
        table_items: List[RetrievalObject] = []
        visual_items: List[RetrievalObject] = []

        for obj in objects:
            mod = obj.modality.lower()
            if mod in ("table", "grid"):
                table_items.append(obj)
            elif mod in ("image", "chart", "diagram", "figure"):
                visual_items.append(obj)
            else:
                # paragraph, heading, caption, text, code, math
                text_items.append(obj)

        # Batch embed text items
        if text_items or table_items:
            text_embedder = embedding_factory.get_text_embedder()
            if text_items:
                texts = [o.content for o in text_items]
                vecs = text_embedder.embed_batch(texts)
                for o, v in zip(text_items, vecs):
                    o.embedding = v
                    o.embedding_model = getattr(text_embedder, "model_name", _cfg.text_embedding_model)

            # Batch embed table items using text/dense representation
            if table_items:
                texts = [o.content for o in table_items]
                vecs = text_embedder.embed_batch(texts)
                for o, v in zip(table_items, vecs):
                    o.embedding = v
                    o.embedding_model = getattr(text_embedder, "model_name", _cfg.text_embedding_model)

        # Batch embed visual items using CLIP
        if visual_items:
            visual_embedder = embedding_factory.get_visual_embedder()
            texts = [o.content for o in visual_items]
            vecs = visual_embedder.embed_batch(texts)
            for o, v in zip(visual_items, vecs):
                o.embedding = v
                o.embedding_model = getattr(visual_embedder, "model_name", _cfg.visual_embedding_model)

        grouped = {
            _cfg.chunk_vector_index_name: text_items,
            _cfg.table_embedding_index_name: table_items,
            _cfg.visual_clip_index_name: visual_items,
        }
        log.info("ModalityRouter processed: %d text, %d tables, %d visuals.",
                 len(text_items), len(table_items), len(visual_items))
        return grouped
