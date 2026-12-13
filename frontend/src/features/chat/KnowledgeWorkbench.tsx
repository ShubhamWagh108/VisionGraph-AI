import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { ChatService } from '@/services/chat.service';
import { ThreadSidebar } from './ThreadSidebar';
import { SourceExplorer } from './SourceExplorer';
import { Send, Sparkles, ChevronDown, HelpCircle, Loader2, Network, ArrowRight, FileText, Table as TableIcon, Image as ImageIcon } from 'lucide-react';
import { useParams } from '@tanstack/react-router';
import { type ChatMessage, type SourceItem } from '@/types/multimodal';
import { useDrawerStore } from '@/stores/useDrawerStore';

export const KnowledgeWorkbench: React.FC = () => {
  const params = useParams({ strict: false }) as { threadId?: string };
  const threadId = params.threadId || 'thr_default';
  const [input, setInput] = useState('');
  const [expandedTrace, setExpandedTrace] = useState<string | null>(null);
  const queryClient = useQueryClient();
  const { openDrawer } = useDrawerStore();

  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingContent, setStreamingContent] = useState('');
  const [streamingStatus, setStreamingStatus] = useState('');
  const [streamingCitations, setStreamingCitations] = useState<SourceItem[]>([]);
  const [streamingTrace, setStreamingTrace] = useState<string[]>([]);

  const { data: messages = [] } = useQuery({
    queryKey: ['messages', threadId],
    queryFn: () => ChatService.getMessages(threadId),
  });

  const handleQuerySubmit = async (q: string) => {
    if (!q.trim() || isStreaming) return;
    const currentMessages = queryClient.getQueryData<ChatMessage[]>(['messages', threadId]) || [];
    const userMsg: ChatMessage = {
      id: `msg_u_${Date.now()}`,
      role: 'user',
      content: q,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };
    queryClient.setQueryData<ChatMessage[]>(['messages', threadId], [...currentMessages, userMsg]);

    setIsStreaming(true);
    setStreamingContent('');
    setStreamingStatus('Initiating SSE stream...');
    setStreamingCitations([]);
    setStreamingTrace([]);

    let accumContent = '';
    let accumCitations: SourceItem[] = [];
    let accumTrace: string[] = [];

    await ChatService.streamQuery(q, {
      onStatus: (st) => setStreamingStatus(st),
      onToken: (tok) => {
        accumContent += tok;
        setStreamingContent(accumContent);
      },
      onCitations: (cits) => {
        accumCitations = cits.map((c: any, index: number) => ({
          id: `src_${index}`,
          sourceType: 'text',
          documentId: c.source_document || 'doc_unknown',
          documentName: c.source_document || 'Document',
          pageNumber: c.page_number || 1,
          sectionTitle: `Citation ${index + 1}`,
          snippet: c.source_text || '',
          score: c.confidence || 0.85,
        }));
        setStreamingCitations(accumCitations);
      },
      onTrace: (tr) => {
        accumTrace = tr;
        setStreamingTrace(accumTrace);
      },
      onDone: () => {
        setIsStreaming(false);
        const assistantMsg: ChatMessage = {
          id: `msg_a_${Date.now()}`,
          role: 'assistant',
          content: accumContent || 'No answer generated.',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          reasoningTrace: accumTrace.length > 0 ? accumTrace : ['Query completed successfully.'],
          sources: accumCitations
        };
        const updatedMsgs = queryClient.getQueryData<ChatMessage[]>(['messages', threadId]) || [];
        queryClient.setQueryData<ChatMessage[]>(['messages', threadId], [...updatedMsgs, assistantMsg]);
        setStreamingContent('');
      },
      onError: (err) => {
        setIsStreaming(false);
        const errorMsg: ChatMessage = {
          id: `msg_e_${Date.now()}`,
          role: 'assistant',
          content: `Error: ${err}`,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
        };
        const updatedMsgs = queryClient.getQueryData<ChatMessage[]>(['messages', threadId]) || [];
        queryClient.setQueryData<ChatMessage[]>(['messages', threadId], [...updatedMsgs, errorMsg]);
        setStreamingContent('');
      }
    });
  };

  const latestAssistantMessage = [...messages].reverse().find(m => m.role === 'assistant');
  const activeSources = isStreaming && streamingCitations.length > 0 ? streamingCitations : (latestAssistantMessage?.sources || []);

  const handleSend = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isStreaming) return;
    const q = input;
    setInput('');
    handleQuerySubmit(q);
  };

  const handleFollowUp = (q: string) => {
    if (isStreaming) return;
    handleQuerySubmit(q);
  };

  return (
    <div className="flex h-full w-full overflow-hidden bg-background">
      <ThreadSidebar />

      {/* Main Chat Stream Container */}
      <div className="flex-1 flex flex-col h-full min-w-0">
        <div className="h-14 border-b border-white/[0.04] px-8 flex items-center justify-between shrink-0 select-none">
          <div className="flex items-center gap-3">
            <span className="text-sm font-semibold text-foreground tracking-tight">Enterprise Workbench</span>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded-md bg-white/[0.04] text-muted-foreground/80">Thread: {threadId}</span>
          </div>
          <div className="text-[11px] text-muted-foreground font-mono flex items-center gap-2">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.5)]"></span>
            <span>Multimodal Engine Online</span>
          </div>
        </div>

        {/* Message List */}
        <div className="flex-1 overflow-y-auto p-10 space-y-12">
          {messages.map((m) => (
            <div key={m.id} className="max-w-3xl mx-auto space-y-6">
              {m.role === 'user' ? (
                /* 1. Question Block */
                <div className="flex flex-col items-end space-y-1">
                  <div className="text-[10px] font-mono text-muted-foreground/60 tracking-wider uppercase px-1">Question</div>
                  <div className="p-4 rounded-2xl bg-white/[0.06] text-foreground text-base font-medium leading-relaxed max-w-2xl border border-white/[0.05] shadow-sm">
                    {m.content}
                  </div>
                </div>
              ) : (
                /* Assistant Flow: Answer -> Sources -> Reasoning -> Graph Preview -> Follow-ups */
                <div className="space-y-6 pt-2">
                  {/* 2. Answer Block */}
                  <div className="space-y-2">
                    <div className="text-[10px] font-mono text-muted-foreground/60 tracking-wider uppercase flex items-center gap-1.5">
                      <Sparkles className="w-3 h-3 text-primary" />
                      <span>Synthesized Answer</span>
                    </div>
                    <div className="text-foreground text-base leading-relaxed tracking-normal font-normal">
                      {m.content}
                    </div>
                  </div>

                  {/* 3. Sources Block */}
                  {m.sources && m.sources.length > 0 && (
                    <div className="space-y-2.5 pt-2">
                      <div className="text-[10px] font-mono text-muted-foreground/60 tracking-wider uppercase">Retrieved Citations</div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                        {m.sources.map((s: SourceItem, idx: number) => (
                          <div
                            key={s.id || idx}
                            onClick={() => openDrawer(s)}
                            className="p-3 rounded-xl bg-white/[0.02] hover:bg-white/[0.04] border border-white/[0.05] transition-all flex items-start gap-2.5 cursor-pointer"
                          >
                            <div className="mt-0.5">
                              {s.sourceType === 'table' ? (
                                <TableIcon className="w-3.5 h-3.5 text-primary opacity-80" />
                              ) : s.sourceType === 'visual' ? (
                                <ImageIcon className="w-3.5 h-3.5 text-purple-400 opacity-80" />
                              ) : (
                                <FileText className="w-3.5 h-3.5 text-blue-400 opacity-80" />
                              )}
                            </div>
                            <div className="min-w-0 flex-1">
                              <div className="text-xs font-semibold text-foreground truncate">{s.documentName}</div>
                              <div className="text-[10px] text-muted-foreground/70 font-mono mt-0.5 line-clamp-1">{s.snippet || s.sectionTitle || 'Content match'}</div>
                            </div>
                            <span className="text-[10px] font-mono text-primary bg-primary/10 px-1.5 py-0.5 rounded">
                              {((s.score || 0.85) * 100).toFixed(0)}%
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* 4. Reasoning (Collapsible) */}
                  {m.reasoningTrace && m.reasoningTrace.length > 0 && (
                    <div className="pt-2">
                      <button
                        onClick={() => setExpandedTrace(expandedTrace === m.id ? null : m.id)}
                        className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-white/[0.03] hover:bg-white/[0.05] border border-white/[0.05] text-xs font-mono text-muted-foreground hover:text-foreground transition-all"
                      >
                        <Sparkles className="w-3 h-3 text-primary opacity-80" />
                        <span>View Reasoning Trace ({m.reasoningTrace.length} steps)</span>
                        <ChevronDown className={`w-3 h-3 transition-transform ${expandedTrace === m.id ? 'rotate-180' : ''}`} />
                      </button>
                      {expandedTrace === m.id && (
                        <div className="mt-2 p-4 rounded-xl bg-black/30 border border-white/[0.04] font-mono text-xs text-muted-foreground/80 space-y-1.5">
                          {m.reasoningTrace.map((step, i) => (
                            <div key={i} className="leading-relaxed flex items-start gap-2">
                              <span className="text-primary select-none">&gt;</span>
                              <span>{step}</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {/* 5. Graph Preview */}
                  {m.role === 'assistant' && (
                    <div className="p-4 rounded-xl bg-white/[0.02] border border-white/[0.04] flex items-center justify-between gap-4">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-lg bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-400 shrink-0">
                          <Network className="w-4 h-4" />
                        </div>
                        <div>
                          <div className="text-xs font-semibold text-foreground tracking-tight">Connected Neo4j Subgraph Preview</div>
                          <div className="text-[10px] text-muted-foreground/70 font-mono">Mapped {m.sources?.length || 2} entities • 1-hop neighborhood</div>
                        </div>
                      </div>
                      <a
                        href={`/workspace/ws_prod_01/graph`}
                        className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                      >
                        <span>Explore Graph</span>
                        <ArrowRight className="w-3 h-3" />
                      </a>
                    </div>
                  )}

                  {/* 6. Suggested Follow-up Questions */}
                  {m.role === 'assistant' && m.id !== 'msg_welcome' && (
                    <div className="pt-4 border-t border-white/[0.04] space-y-2">
                      <div className="text-[10px] font-mono text-muted-foreground/60 tracking-wider uppercase flex items-center gap-1">
                        <HelpCircle className="w-3 h-3" /> Suggested Follow-ups
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          onClick={() => handleFollowUp("Summarize key entities and their relationships.")}
                          className="px-3 py-1.5 rounded-full bg-white/[0.03] hover:bg-white/[0.06] border border-white/[0.05] text-xs text-foreground transition-all font-medium"
                        >
                          Summarize key entities and relationships
                        </button>
                        <button
                          onClick={() => handleFollowUp("Compare numerical spend across the tables.")}
                          className="px-3 py-1.5 rounded-full bg-white/[0.03] hover:bg-white/[0.06] border border-white/[0.05] text-xs text-foreground transition-all font-medium"
                        >
                          Compare numerical spend across tables
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}

          {/* Live SSE Streaming Block */}
          {isStreaming && (
            <div className="max-w-3xl mx-auto space-y-6 pt-2">
              <div className="space-y-2">
                <div className="text-[10px] font-mono text-muted-foreground/60 tracking-wider uppercase flex items-center gap-1.5">
                  <Sparkles className="w-3 h-3 text-primary animate-pulse" />
                  <span>Synthesizing Answer (SSE Stream)...</span>
                  <span className="text-primary font-mono text-[9px] ml-2">{streamingStatus}</span>
                </div>
                <div className="text-foreground text-base leading-relaxed tracking-normal font-normal min-h-[1.5rem]">
                  {streamingContent || <span className="text-muted-foreground/50 animate-pulse">Waiting for token stream...</span>}
                </div>
              </div>

              {streamingCitations.length > 0 && (
                <div className="space-y-2.5 pt-2">
                  <div className="text-[10px] font-mono text-muted-foreground/60 tracking-wider uppercase">Retrieved Citations</div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {streamingCitations.map((s: SourceItem, idx: number) => (
                      <div
                        key={s.id || idx}
                        onClick={() => openDrawer(s)}
                        className="p-3 rounded-xl bg-white/[0.02] hover:bg-white/[0.04] border border-white/[0.05] transition-all flex items-start gap-2.5 cursor-pointer"
                      >
                        <FileText className="w-3.5 h-3.5 text-blue-400 opacity-80 mt-0.5" />
                        <div className="min-w-0 flex-1">
                          <div className="text-xs font-semibold text-foreground truncate">{s.documentName}</div>
                          <div className="text-[10px] text-muted-foreground/70 font-mono mt-0.5 line-clamp-1">{s.snippet || 'Content match'}</div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="p-4 rounded-xl bg-white/[0.02] border border-white/[0.04] flex items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-lg bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-400 shrink-0">
                    <Network className="w-4 h-4 animate-pulse" />
                  </div>
                  <div>
                    <div className="text-xs font-semibold text-foreground tracking-tight">Connected Neo4j Subgraph Preview</div>
                    <div className="text-[10px] text-muted-foreground/70 font-mono">Mapped {streamingCitations.length || 2} entities • 1-hop neighborhood</div>
                  </div>
                </div>
              </div>
            </div>
          )}

        </div>

        {/* Command Input Bar (Notion / Cursor aesthetic) */}
        <div className="p-6 border-t border-white/[0.04] bg-background/80 backdrop-blur-xl">
          <form onSubmit={handleSend} className="max-w-3xl mx-auto relative flex items-center">
            <input
              type="text"
              placeholder="Ask a question across documents, financial tables, or visual graphs..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={isStreaming}
              className="w-full pl-5 pr-14 py-4 bg-white/[0.03] hover:bg-white/[0.04] focus:bg-white/[0.05] border border-white/[0.06] focus:border-primary/50 rounded-2xl text-sm text-foreground placeholder:text-muted-foreground/60 focus:outline-none transition-all shadow-lg disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={!input.trim() || isStreaming}
              className="absolute right-2.5 p-2.5 rounded-xl bg-primary text-primary-foreground disabled:opacity-30 hover:bg-primary/90 transition-all shadow-sm"
            >
              {isStreaming ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
            </button>
          </form>
          <div className="max-w-3xl mx-auto mt-2.5 flex items-center justify-between text-[10px] font-mono text-muted-foreground/50 px-2 select-none">
            <span>BGE-M3 + CLIP + Table Structural Index</span>
            <span>Return to send</span>
          </div>
        </div>
      </div>

      <SourceExplorer sources={activeSources} />
    </div>
  );
};
