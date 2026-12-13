export interface Workspace {
  id: string;
  name: string;
  role: 'Admin' | 'Member';
  documentCount: number;
  chunkCount: number;
  entityCount: number;
  createdAt: string;
}

export interface User {
  id: string;
  email: string;
  name: string;
  avatarUrl?: string;
}
