import pytest
from unittest.mock import MagicMock
from app.vision.vision_extractor import VisionExtractor
from app.models.entity import Entity
from app.models.relationship import Relationship

def test_vision_extraction():
    # Mock Ollama Client
    mock_client = MagicMock()
    mock_client.chat.side_effect = [
        # Call 1: Reasoner classification
        {"message": {"content": "ARCHITECTURE_DIAGRAM"}},
        # Call 2: Extraction
        {"message": {"content": '{"entities": [{"name": "API Gateway", "type": "SERVICE", "description": "Entry point"}], "relationships": [{"source": "API Gateway", "target": "DB", "type": "CONNECTS_TO", "description": ""}]}'}}
    ]

    # Mock Embedder
    mock_embedder = MagicMock()
    mock_embedder.entity_text.return_value = "text"
    mock_embedder.embed_batch.return_value = [[0.1]*384]

    extractor = VisionExtractor(mock_client, "dummy-vision", mock_embedder)
    entities, rels = extractor.extract("dummy_b64", "test.png")

    assert len(entities) == 1
    assert entities[0].name == "API Gateway"
    assert entities[0].source_chunk == "[ARCHITECTURE_DIAGRAM IMAGE CONTENT]"
    
    assert len(rels) == 1
    assert rels[0].source == "API Gateway"
    
    # Assert chat was called twice
    assert mock_client.chat.call_count == 2
