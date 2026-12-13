import { create } from 'zustand';
import { type Workspace } from '@/types/workspace';

interface WorkspaceStore {
  activeWorkspaceId: string;
  workspaces: Workspace[];
  setActiveWorkspaceId: (id: string) => void;
  setWorkspaces: (workspaces: Workspace[]) => void;
}

const INITIAL_WORKSPACES: Workspace[] = [
  {
    id: 'ws_prod_01',
    name: 'Financial Platform v2',
    role: 'Admin',
    documentCount: 42,
    chunkCount: 1840,
    entityCount: 620,
    createdAt: '2026-06-01',
  },
  {
    id: 'ws_research_02',
    name: 'R&D Multimodal RAG',
    role: 'Member',
    documentCount: 15,
    chunkCount: 890,
    entityCount: 310,
    createdAt: '2026-06-15',
  },
];

export const useWorkspaceStore = create<WorkspaceStore>((set) => ({
  activeWorkspaceId: 'ws_prod_01',
  workspaces: INITIAL_WORKSPACES,
  setActiveWorkspaceId: (id) => set({ activeWorkspaceId: id }),
  setWorkspaces: (workspaces) => set({ workspaces }),
}));
