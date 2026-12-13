import { apiClient } from '@/lib/axios';

export interface GraphNode {
  id: string;
  label: string;
  type?: string;
  description?: string;
  source_doc?: string;
  source_chunk?: string;
  page_number?: number;
  confidence?: number;
  created_at?: string;
  updated_at?: string;
  properties?: Record<string, any>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  label: string;
  type?: string;
  description?: string;
  source_doc?: string;
  confidence?: number;
  properties?: Record<string, any>;
}

export interface GraphStats {
  node_count?: number;
  relationship_count?: number;
  embedded_count?: number;
  status?: string;
}

export interface EntityTypeCount {
  type: string;
  count: number;
}

export interface ConnectedRelationship {
  id: string;
  direction: 'incoming' | 'outgoing';
  label: string;
  neighbor_id: string;
  neighbor_name: string;
  neighbor_type: string;
}

export interface DocumentEvidence {
  source_doc: string;
  chunk_id: string;
  page_number: number;
  content: string;
  modality: string;
}

export interface NodeDetailsResponse {
  node: GraphNode & { has_embedding?: boolean };
  relationships: ConnectedRelationship[];
  evidence: DocumentEvidence | null;
}

export interface SubGraphResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface SearchResultItem {
  id: string;
  label: string;
  type: string;
  description?: string;
}

export const GraphService = {
  getNodes: async (
    limit = 150,
    viewMode = 'entity',
    type?: string,
    search?: string
  ): Promise<GraphNode[]> => {
    const params = new URLSearchParams({
      limit: String(limit),
      view_mode: viewMode,
    });
    if (type) params.append('type', type);
    if (search) params.append('search', search);

    const response = await apiClient.get<GraphNode[]>(`/graph/nodes?${params.toString()}`);
    return response.data || [];
  },

  getEdges: async (limit = 300, viewMode = 'entity'): Promise<GraphEdge[]> => {
    const response = await apiClient.get<GraphEdge[]>(
      `/graph/edges?limit=${limit}&view_mode=${viewMode}`
    );
    return response.data || [];
  },

  getNeighbors: async (nodeId: string, limit = 50): Promise<SubGraphResponse> => {
    const response = await apiClient.get<SubGraphResponse>(
      `/graph/neighbors/${encodeURIComponent(nodeId)}?limit=${limit}`
    );
    return response.data || { nodes: [], edges: [] };
  },

  getNodeDetails: async (nodeId: string): Promise<NodeDetailsResponse> => {
    const response = await apiClient.get<NodeDetailsResponse>(
      `/graph/node/${encodeURIComponent(nodeId)}`
    );
    return response.data;
  },

  getDocumentStructure: async (limit = 150): Promise<SubGraphResponse> => {
    const response = await apiClient.get<SubGraphResponse>(
      `/graph/document-structure?limit=${limit}`
    );
    return response.data || { nodes: [], edges: [] };
  },

  getEntityTypes: async (): Promise<EntityTypeCount[]> => {
    const response = await apiClient.get<EntityTypeCount[]>('/graph/types');
    return response.data || [];
  },

  search: async (q: string, limit = 15): Promise<SearchResultItem[]> => {
    if (!q || !q.trim()) return [];
    const response = await apiClient.get<SearchResultItem[]>(
      `/graph/search?q=${encodeURIComponent(q)}&limit=${limit}`
    );
    return response.data || [];
  },

  getStats: async (): Promise<GraphStats> => {
    const response = await apiClient.get<GraphStats>('/graph/stats');
    return response.data || {};
  },

  clearGraph: async (): Promise<{ status: string; message: string }> => {
    const response = await apiClient.delete<{ status: string; message: string }>('/graph/clear');
    return response.data;
  },
};
