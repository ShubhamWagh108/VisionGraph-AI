export type ModalityType = 'text' | 'table' | 'visual' | 'code' | 'equation';

export interface SourceItem {
  id: string;
  sourceType: ModalityType;
  documentId: string;
  documentName: string;
  pageNumber?: number;
  sectionTitle?: string;
  snippet: string;
  score: number;
  metadata?: Record<string, any>;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  sources?: SourceItem[];
  reasoningTrace?: string[];
}

export interface ChatThread {
  id: string;
  workspaceId: string;
  title: string;
  isPinned: boolean;
  isFavorite: boolean;
  updatedAt: string;
}
