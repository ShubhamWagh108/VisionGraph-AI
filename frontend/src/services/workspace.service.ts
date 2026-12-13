import { apiClient } from '@/lib/axios';
import { type Workspace } from '@/types/workspace';
import { type GraphStats } from './graph.service';

export const WorkspaceService = {
  getWorkspaces: async (): Promise<Workspace[]> => {
    const response = await apiClient.get<GraphStats>('/graph/stats');
    const stats = response.data || {};
    return [
      {
        id: 'ws_prod_01',
        name: 'Production Knowledge Corpus',
        role: 'Admin',
        documentCount: 0,
        chunkCount: stats.node_count ?? 0,
        entityCount: stats.embedded_count ?? 0,
        createdAt: '',
      }
    ];
  },
};
