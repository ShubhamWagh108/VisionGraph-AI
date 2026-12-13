from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from app.api.middleware.auth import require_role
from app.utils.config import get_config
from app.graph.neo4j_manager import Neo4jManager
from app.graph.graph_queries import GraphQueries
from app.observability.audit import AuditLogger
from app.utils.logger import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/graph", tags=["graph"])


def _neo4j_safe(cfg):
    """Return a Neo4jManager or None if offline."""
    try:
        mgr = Neo4jManager(cfg.neo4j_uri, cfg.neo4j_user, cfg.neo4j_password)
        if not mgr.verify():
            mgr.close()
            return None
        return mgr
    except Exception:
        return None


@router.get("/stats")
async def get_graph_stats(current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))):
    cfg = get_config()
    neo4j = _neo4j_safe(cfg)
    if neo4j is None:
        return {"node_count": 0, "relationship_count": 0, "embedded_count": 0, "status": "offline"}
    try:
        stats = GraphQueries(neo4j).get_statistics()
        stats["status"] = "online"
        return stats
    except Exception as e:
        log.warning(f"graph stats failed: {e}")
        return {"node_count": 0, "relationship_count": 0, "embedded_count": 0, "status": "offline"}
    finally:
        neo4j.close()


@router.delete("/clear")
async def clear_graph(current_user: dict = Depends(require_role(["admin"]))):
    cfg = get_config()
    neo4j = _neo4j_safe(cfg)
    if neo4j is None:
        return {"status": "skipped", "message": "Neo4j is offline"}
    try:
        neo4j.clear_graph()
        AuditLogger.log_action(user=current_user["username"], action="CLEAR_GRAPH", resource="KnowledgeGraph")
        return {"status": "success", "message": "Graph cleared"}
    except Exception as e:
        log.warning(f"clear_graph failed: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        neo4j.close()


@router.get("/types")
async def get_entity_types(current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))):
    """Return distinct entity types with node counts for filter controls."""
    cfg = get_config()
    neo4j = _neo4j_safe(cfg)
    if neo4j is None:
        return []
    try:
        with neo4j.driver.session() as session:
            cypher = """
            MATCH (n)
            WITH coalesce(n.type, [l IN labels(n) WHERE l <> 'Entity'][0], labels(n)[0], 'Entity') AS entity_type
            WHERE entity_type IS NOT NULL AND entity_type <> ''
            RETURN entity_type AS type, count(*) AS count
            ORDER BY count DESC
            """
            result = session.run(cypher)
            types_list = [{"type": str(r["type"]), "count": int(r["count"])} for r in result]
            return types_list
    except Exception as e:
        log.warning(f"get_entity_types failed: {e}")
        return []
    finally:
        neo4j.close()


@router.get("/nodes")
async def get_graph_nodes(
    limit: int = 150,
    view_mode: str = Query("entity", pattern="^(entity|document|all)$"),
    type: Optional[str] = None,
    search: Optional[str] = None,
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    cfg = get_config()
    neo4j = _neo4j_safe(cfg)
    if neo4j is None:
        return []
    try:
        with neo4j.driver.session() as session:
            where_clauses = []
            params: Dict[str, Any] = {"limit": limit}

            if view_mode == "entity":
                where_clauses.append("NOT n:DocumentChunk AND NOT n:Document")
            elif view_mode == "document":
                where_clauses.append("n:Document OR n:DocumentChunk OR (n:Entity AND ()-[:EXTRACTED_TO]->(n))")

            if type:
                where_clauses.append("toLower(coalesce(n.type, labels(n)[0], '')) = toLower($type_filter)")
                params["type_filter"] = type

            if search:
                where_clauses.append("(toLower(coalesce(n.name, '')) CONTAINS toLower($search) OR toLower(coalesce(n.description, '')) CONTAINS toLower($search))")
                params["search"] = search

            where_str = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

            cypher = f"""
            MATCH (n)
            {where_str}
            RETURN elementId(n) AS id,
                   labels(n)[0] AS primary_label,
                   coalesce(n.name, n.label, labels(n)[0], 'Node') AS label,
                   coalesce(n.type, [l IN labels(n) WHERE l <> 'Entity'][0], labels(n)[0], 'Entity') AS type,
                   coalesce(n.description, n.content, '') AS description,
                   coalesce(n.source_doc, n.source_document, n.source_name, '') AS source_doc,
                   coalesce(n.source_chunk, n.source_chunk_id, n.chunk_id, '') AS source_chunk,
                   coalesce(n.page_number, 1) AS page_number,
                   coalesce(n.confidence, 1.0) AS confidence,
                   coalesce(n.created_at, '') AS created_at,
                   coalesce(n.updated_at, '') AS updated_at,
                   properties(n) AS props
            LIMIT $limit
            """
            result = session.run(cypher, **params)
            nodes = []
            for r in result:
                props = dict(r["props"]) if r["props"] else {}
                # Remove large embeddings from json payload
                props.pop("embedding", None)
                nodes.append({
                    "id": str(r["id"]),
                    "label": str(r["label"]),
                    "type": str(r["type"]),
                    "description": str(r["description"]),
                    "source_doc": str(r["source_doc"]),
                    "source_chunk": str(r["source_chunk"]),
                    "page_number": int(r["page_number"]) if r["page_number"] is not None else 1,
                    "confidence": float(r["confidence"]) if r["confidence"] is not None else 1.0,
                    "created_at": str(r["created_at"]),
                    "updated_at": str(r["updated_at"]),
                    "properties": props
                })
            return nodes
    except Exception as e:
        log.warning(f"get_graph_nodes failed: {e}")
        return []
    finally:
        neo4j.close()


@router.get("/edges")
async def get_graph_edges(
    limit: int = 300,
    view_mode: str = Query("entity", pattern="^(entity|document|all)$"),
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    cfg = get_config()
    neo4j = _neo4j_safe(cfg)
    if neo4j is None:
        return []
    try:
        with neo4j.driver.session() as session:
            where_clause = ""
            if view_mode == "entity":
                where_clause = "WHERE NOT a:DocumentChunk AND NOT b:DocumentChunk AND NOT a:Document AND NOT b:Document"
            elif view_mode == "document":
                where_clause = "WHERE a:DocumentChunk OR b:DocumentChunk OR a:Document OR b:Document OR type(r) IN ['HAS_CHUNK', 'EXTRACTED_TO', 'MENTIONS']"

            cypher = f"""
            MATCH (a)-[r]->(b)
            {where_clause}
            RETURN elementId(r) AS id,
                   elementId(a) AS source,
                   elementId(b) AS target,
                   coalesce(r.type, type(r)) AS label,
                   type(r) AS rel_type,
                   coalesce(r.description, '') AS description,
                   coalesce(r.source_doc, '') AS source_doc,
                   coalesce(r.confidence, 1.0) AS confidence,
                   properties(r) AS props
            LIMIT $limit
            """
            result = session.run(cypher, limit=limit)
            edges = []
            for r in result:
                props = dict(r["props"]) if r["props"] else {}
                edges.append({
                    "id": str(r["id"]),
                    "source": str(r["source"]),
                    "target": str(r["target"]),
                    "label": str(r["label"]),
                    "type": str(r["rel_type"]),
                    "description": str(r["description"]),
                    "source_doc": str(r["source_doc"]),
                    "confidence": float(r["confidence"]) if r["confidence"] is not None else 1.0,
                    "properties": props
                })
            return edges
    except Exception as e:
        log.warning(f"get_graph_edges failed: {e}")
        return []
    finally:
        neo4j.close()


@router.get("/neighbors/{node_id}")
async def get_node_neighbors(
    node_id: str,
    limit: int = 50,
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    """Lazy load connected neighbors and relationships for a specific node."""
    cfg = get_config()
    neo4j = _neo4j_safe(cfg)
    if neo4j is None:
        return {"nodes": [], "edges": []}
    try:
        with neo4j.driver.session() as session:
            cypher = """
            MATCH (center)
            WHERE elementId(center) = $node_id OR center.id = $node_id OR center.name = $node_id
            MATCH (center)-[r]-(neighbor)
            RETURN elementId(neighbor) AS id,
                   coalesce(neighbor.name, neighbor.label, labels(neighbor)[0], 'Node') AS label,
                   coalesce(neighbor.type, [l IN labels(neighbor) WHERE l <> 'Entity'][0], labels(neighbor)[0], 'Entity') AS type,
                   coalesce(neighbor.description, neighbor.content, '') AS description,
                   coalesce(neighbor.source_doc, neighbor.source_document, neighbor.source_name, '') AS source_doc,
                   coalesce(neighbor.source_chunk, neighbor.source_chunk_id, neighbor.chunk_id, '') AS source_chunk,
                   coalesce(neighbor.page_number, 1) AS page_number,
                   coalesce(neighbor.confidence, 1.0) AS confidence,
                   properties(neighbor) AS neighbor_props,
                   elementId(r) AS edge_id,
                   elementId(startNode(r)) AS edge_source,
                   elementId(endNode(r)) AS edge_target,
                   coalesce(r.type, type(r)) AS edge_label,
                   type(r) AS edge_type,
                   coalesce(r.description, '') AS edge_description,
                   properties(r) AS edge_props
            LIMIT $limit
            """
            result = session.run(cypher, node_id=node_id, limit=limit)
            seen_nodes = set()
            nodes = []
            edges = []

            for r in result:
                nid = str(r["id"])
                if nid not in seen_nodes:
                    seen_nodes.add(nid)
                    nprops = dict(r["neighbor_props"]) if r["neighbor_props"] else {}
                    nprops.pop("embedding", None)
                    nodes.append({
                        "id": nid,
                        "label": str(r["label"]),
                        "type": str(r["type"]),
                        "description": str(r["description"]),
                        "source_doc": str(r["source_doc"]),
                        "source_chunk": str(r["source_chunk"]),
                        "page_number": int(r["page_number"]) if r["page_number"] is not None else 1,
                        "confidence": float(r["confidence"]) if r["confidence"] is not None else 1.0,
                        "properties": nprops
                    })

                eprops = dict(r["edge_props"]) if r["edge_props"] else {}
                edges.append({
                    "id": str(r["edge_id"]),
                    "source": str(r["edge_source"]),
                    "target": str(r["edge_target"]),
                    "label": str(r["edge_label"]),
                    "type": str(r["edge_type"]),
                    "description": str(r["edge_description"]),
                    "properties": eprops
                })

            return {"nodes": nodes, "edges": edges}
    except Exception as e:
        log.warning(f"get_node_neighbors failed: {e}")
        return {"nodes": [], "edges": []}
    finally:
        neo4j.close()


@router.get("/node/{node_id}")
async def get_node_details(
    node_id: str,
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    """Fetch full node details, connected relationships, and source document chunk evidence."""
    cfg = get_config()
    neo4j = _neo4j_safe(cfg)
    if neo4j is None:
        raise HTTPException(status_code=404, detail="Neo4j is offline")
    try:
        with neo4j.driver.session() as session:
            # 1. Fetch node info
            node_cypher = """
            MATCH (n)
            WHERE elementId(n) = $node_id OR n.id = $node_id OR n.name = $node_id
            RETURN elementId(n) AS id,
                   coalesce(n.name, n.label, labels(n)[0], 'Node') AS label,
                   coalesce(n.type, [l IN labels(n) WHERE l <> 'Entity'][0], labels(n)[0], 'Entity') AS type,
                   coalesce(n.description, n.content, '') AS description,
                   coalesce(n.source_doc, n.source_document, n.source_name, '') AS source_doc,
                   coalesce(n.source_chunk, n.source_chunk_id, n.chunk_id, '') AS source_chunk,
                   coalesce(n.page_number, 1) AS page_number,
                   coalesce(n.confidence, 1.0) AS confidence,
                   coalesce(n.created_at, '') AS created_at,
                   coalesce(n.updated_at, '') AS updated_at,
                   properties(n) AS props
            LIMIT 1
            """
            node_res = session.run(node_cypher, node_id=node_id).single()
            if not node_res:
                raise HTTPException(status_code=404, detail="Node not found")

            props = dict(node_res["props"]) if node_res["props"] else {}
            has_embedding = "embedding" in props and bool(props["embedding"])
            props.pop("embedding", None)

            node_data = {
                "id": str(node_res["id"]),
                "label": str(node_res["label"]),
                "type": str(node_res["type"]),
                "description": str(node_res["description"]),
                "source_doc": str(node_res["source_doc"]),
                "source_chunk": str(node_res["source_chunk"]),
                "page_number": int(node_res["page_number"]) if node_res["page_number"] is not None else 1,
                "confidence": float(node_res["confidence"]) if node_res["confidence"] is not None else 1.0,
                "created_at": str(node_res["created_at"]),
                "updated_at": str(node_res["updated_at"]),
                "has_embedding": has_embedding,
                "properties": props
            }

            # 2. Fetch connected relationships
            rels_cypher = """
            MATCH (n)
            WHERE elementId(n) = $node_id OR n.id = $node_id OR n.name = $node_id
            OPTIONAL MATCH (n)-[r_out]->(target)
            OPTIONAL MATCH (source)-[r_in]->(n)
            RETURN elementId(r_out) AS out_id,
                   coalesce(r_out.type, type(r_out)) AS out_label,
                   elementId(target) AS target_id,
                   coalesce(target.name, target.label, labels(target)[0]) AS target_name,
                   coalesce(target.type, labels(target)[0]) AS target_type,
                   elementId(r_in) AS in_id,
                   coalesce(r_in.type, type(r_in)) AS in_label,
                   elementId(source) AS source_id,
                   coalesce(source.name, source.label, labels(source)[0]) AS source_name,
                   coalesce(source.type, labels(source)[0]) AS source_type
            """
            rels_res = session.run(rels_cypher, node_id=node_id)
            relationships = []
            seen_rel_ids = set()

            for r in rels_res:
                if r["out_id"] and r["out_id"] not in seen_rel_ids:
                    seen_rel_ids.add(r["out_id"])
                    relationships.append({
                        "id": str(r["out_id"]),
                        "direction": "outgoing",
                        "label": str(r["out_label"] or "RELATES_TO"),
                        "neighbor_id": str(r["target_id"]),
                        "neighbor_name": str(r["target_name"] or "Target"),
                        "neighbor_type": str(r["target_type"] or "Entity")
                    })
                if r["in_id"] and r["in_id"] not in seen_rel_ids:
                    seen_rel_ids.add(r["in_id"])
                    relationships.append({
                        "id": str(r["in_id"]),
                        "direction": "incoming",
                        "label": str(r["in_label"] or "RELATES_TO"),
                        "neighbor_id": str(r["source_id"]),
                        "neighbor_name": str(r["source_name"] or "Source"),
                        "neighbor_type": str(r["source_type"] or "Entity")
                    })

            # 3. Source document chunk evidence
            evidence_cypher = """
            MATCH (n)
            WHERE elementId(n) = $node_id OR n.id = $node_id OR n.name = $node_id
            OPTIONAL MATCH (c:DocumentChunk)-[:EXTRACTED_TO|MENTIONS]->(n)
            RETURN coalesce(c.source_name, c.source_document, n.source_doc, n.source_document, '') AS source_doc,
                   coalesce(c.chunk_id, n.source_chunk_id, n.source_chunk, '') AS chunk_id,
                   coalesce(c.page_number, n.page_number, 1) AS page_number,
                   coalesce(c.content, n.source_chunk, '') AS content,
                   coalesce(c.modality, 'text') AS modality
            LIMIT 1
            """
            ev_res = session.run(evidence_cypher, node_id=node_id).single()
            evidence = None
            if ev_res and (ev_res["source_doc"] or ev_res["content"]):
                evidence = {
                    "source_doc": str(ev_res["source_doc"]),
                    "chunk_id": str(ev_res["chunk_id"]),
                    "page_number": int(ev_res["page_number"]) if ev_res["page_number"] is not None else 1,
                    "content": str(ev_res["content"]),
                    "modality": str(ev_res["modality"])
                }

            return {
                "node": node_data,
                "relationships": relationships,
                "evidence": evidence
            }
    except HTTPException:
        raise
    except Exception as e:
        log.warning(f"get_node_details failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        neo4j.close()


@router.get("/document-structure")
async def get_document_structure(
    limit: int = 150,
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    """Return hierarchical Document -> DocumentChunk -> Entity graph representation."""
    cfg = get_config()
    neo4j = _neo4j_safe(cfg)
    if neo4j is None:
        return {"nodes": [], "edges": []}
    try:
        with neo4j.driver.session() as session:
            cypher = """
            MATCH (c:DocumentChunk)
            OPTIONAL MATCH (c)-[r:EXTRACTED_TO]->(e:Entity)
            RETURN elementId(c) AS chunk_id,
                   coalesce(c.chunk_id, elementId(c)) AS chunk_code,
                   coalesce(c.source_name, c.source_document, 'Document') AS source_name,
                   coalesce(c.page_number, 1) AS page_number,
                   coalesce(c.content, '') AS content,
                   coalesce(c.modality, 'text') AS modality,
                   elementId(r) AS rel_id,
                   elementId(e) AS entity_id,
                   coalesce(e.name, 'Entity') AS entity_name,
                   coalesce(e.type, 'Entity') AS entity_type
            LIMIT $limit
            """
            result = session.run(cypher, limit=limit)
            nodes = []
            edges = []
            seen_nodes = set()
            seen_edges = set()
            doc_nodes = set()

            for r in result:
                doc_name = str(r["source_name"])
                doc_id = f"doc_{doc_name.replace(' ', '_')}"

                # Synthesize Document Root Node
                if doc_id not in seen_nodes:
                    seen_nodes.add(doc_id)
                    doc_nodes.add(doc_id)
                    nodes.append({
                        "id": doc_id,
                        "label": doc_name,
                        "type": "Document",
                        "description": f"Source document: {doc_name}",
                        "source_doc": doc_name,
                        "page_number": 1,
                        "confidence": 1.0,
                        "properties": {"filename": doc_name}
                    })

                # DocumentChunk Node
                chunk_node_id = str(r["chunk_id"])
                if chunk_node_id not in seen_nodes:
                    seen_nodes.add(chunk_node_id)
                    pg = int(r["page_number"]) if r["page_number"] is not None else 1
                    mod = str(r["modality"])
                    nodes.append({
                        "id": chunk_node_id,
                        "label": f"Page {pg} ({mod})",
                        "type": "DocumentChunk",
                        "description": str(r["content"])[:200] if r["content"] else f"Chunk from {doc_name}",
                        "source_doc": doc_name,
                        "page_number": pg,
                        "confidence": 1.0,
                        "properties": {"chunk_id": str(r["chunk_code"]), "modality": mod}
                    })

                    # Edge: Document -> DocumentChunk
                    doc_edge_id = f"edge_{doc_id}_{chunk_node_id}"
                    if doc_edge_id not in seen_edges:
                        seen_edges.add(doc_edge_id)
                        edges.append({
                            "id": doc_edge_id,
                            "source": doc_id,
                            "target": chunk_node_id,
                            "label": "HAS_CHUNK",
                            "type": "HAS_CHUNK",
                            "description": "Document contains this chunk",
                            "properties": {}
                        })

                # Extracted Entity Node (if present)
                if r["entity_id"]:
                    entity_id = str(r["entity_id"])
                    if entity_id not in seen_nodes:
                        seen_nodes.add(entity_id)
                        nodes.append({
                            "id": entity_id,
                            "label": str(r["entity_name"]),
                            "type": str(r["entity_type"]),
                            "description": f"Extracted from {doc_name} page {r['page_number']}",
                            "source_doc": doc_name,
                            "page_number": int(r["page_number"]) if r["page_number"] is not None else 1,
                            "confidence": 1.0,
                            "properties": {}
                        })

                    # Edge: DocumentChunk -> Entity
                    ext_edge_id = str(r["rel_id"]) if r["rel_id"] else f"edge_{chunk_node_id}_{entity_id}"
                    if ext_edge_id not in seen_edges:
                        seen_edges.add(ext_edge_id)
                        edges.append({
                            "id": ext_edge_id,
                            "source": chunk_node_id,
                            "target": entity_id,
                            "label": "EXTRACTED_TO",
                            "type": "EXTRACTED_TO",
                            "description": "Entity extracted from chunk",
                            "properties": {}
                        })

            return {"nodes": nodes, "edges": edges}
    except Exception as e:
        log.warning(f"get_document_structure failed: {e}")
        return {"nodes": [], "edges": []}
    finally:
        neo4j.close()


@router.get("/search")
async def search_graph(
    q: str = Query(..., min_length=1),
    limit: int = 15,
    current_user: dict = Depends(require_role(["admin", "analyst", "viewer"]))
):
    """Fast search across node names and descriptions for quick graph jumping."""
    cfg = get_config()
    neo4j = _neo4j_safe(cfg)
    if neo4j is None:
        return []
    try:
        with neo4j.driver.session() as session:
            cypher = """
            MATCH (n)
            WHERE toLower(coalesce(n.name, '')) CONTAINS toLower($q)
               OR toLower(coalesce(n.description, '')) CONTAINS toLower($q)
               OR toLower(coalesce(n.label, '')) CONTAINS toLower($q)
            RETURN elementId(n) AS id,
                   coalesce(n.name, n.label, labels(n)[0], 'Node') AS label,
                   coalesce(n.type, labels(n)[0], 'Entity') AS type,
                   coalesce(n.description, '') AS description
            LIMIT $limit
            """
            result = session.run(cypher, q=q, limit=limit)
            return [
                {
                    "id": str(r["id"]),
                    "label": str(r["label"]),
                    "type": str(r["type"]),
                    "description": str(r["description"])
                }
                for r in result
            ]
    except Exception as e:
        log.warning(f"search_graph failed: {e}")
        return []
    finally:
        neo4j.close()
