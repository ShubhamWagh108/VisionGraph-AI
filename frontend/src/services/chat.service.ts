import { apiClient } from '@/lib/axios';
import { ENV } from '@/config/env';
import { type ChatThread, type ChatMessage, type SourceItem } from '@/types/multimodal';
import { useAuthStore } from '@/stores/useAuthStore';
import { useWorkspaceStore } from '@/stores/useWorkspaceStore';

interface CitationResponse {
  source_document: string;
  source_text: string;
  confidence: number;
  reasoning_path?: string[];
}

interface RetrievalQueryResponse {
  answer: string;
  citations: CitationResponse[];
  execution_trace: string[];
  latency_ms?: Record<string, number>;
  selected_tools?: string[];
  query_type?: string;
}

interface StreamEvent {
  type: string;
  content: string;
  citations?: SourceItem[];
  trace?: string[];
}

export interface StreamCallbacks {
  onStatus?: (status: string) => void;
  onToken?: (token: string) => void;
  onCitations?: (citations: SourceItem[]) => void;
  onTrace?: (trace: string[]) => void;
  onDone?: () => void;
  onError?: (err: string) => void;
}

export const ChatService = {
  getThreads: async (workspaceId: string): Promise<ChatThread[]> => {
    const response = await apiClient.get<ChatThread[]>(`/workspaces/${workspaceId}/chat/threads`);
    return response.data || [];
  },

  getMessages: async (threadId: string): Promise<ChatMessage[]> => {
    const response = await apiClient.get<ChatMessage[]>(`/chat/threads/${threadId}/messages`);
    return response.data || [];
  },

  sendQuery: async (query: string): Promise<ChatMessage> => {
    const response = await apiClient.post<RetrievalQueryResponse>('/retrieval/query', { query });
    const data = response.data;
    
    return {
      id: `msg_${Date.now()}`,
      role: 'assistant',
      content: data.answer || '',
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      reasoningTrace: data.execution_trace || [],
      sources: (data.citations || []).map((c: CitationResponse, index: number): SourceItem => ({
        id: `src_${index}`,
        sourceType: 'text',
        documentId: c.source_document || 'doc_unknown',
        documentName: c.source_document || 'Document',
        pageNumber: 1,
        sectionTitle: `Citation ${index + 1}`,
        snippet: c.source_text || '',
        score: c.confidence ?? 0,
      })),
    };
  },

  streamQuery: async (
    query: string,
    callbacks: StreamCallbacks
  ): Promise<void> => {
    const token = useAuthStore.getState().token;
    const activeWorkspaceId = useWorkspaceStore.getState().activeWorkspaceId;
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      'X-Workspace-ID': activeWorkspaceId,
    };
    if (token) headers.Authorization = `Bearer ${token}`;

    try {
      const response = await fetch(`${ENV.API_URL}/retrieval/stream`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ query }),
      });

      if (!response.ok || !response.body) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const lines = buffer.split('\n\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const dataStr = line.replace('data: ', '').trim();
            if (!dataStr) continue;
            try {
              const event = JSON.parse(dataStr) as StreamEvent;
              if (event.type === 'status') callbacks.onStatus?.(event.content);
              else if (event.type === 'token') callbacks.onToken?.(event.content);
              else if (event.type === 'citations' && event.citations) callbacks.onCitations?.(event.citations);
              else if (event.type === 'trace' && event.trace) callbacks.onTrace?.(event.trace);
              else if (event.type === 'error') callbacks.onError?.(event.content);
              else if (event.type === 'done') callbacks.onDone?.();
            } catch (e) {
              console.error('SSE parse error:', e);
            }
          }
        }
      }
      callbacks.onDone?.();
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Stream connection error';
      callbacks.onError?.(message);
    }
  }
};
