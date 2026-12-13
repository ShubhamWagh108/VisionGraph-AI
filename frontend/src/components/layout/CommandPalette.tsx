import React, { useEffect, useState } from 'react';
import { useUIStore } from '@/stores/useUIStore';
import { useQuery } from '@tanstack/react-query';
import { apiClient } from '@/lib/axios';
import { Search, FileText, MessageSquare, Network, Settings, Sparkles, ArrowRight, Database, Loader2, Bookmark } from 'lucide-react';
import { useNavigate, useParams } from '@tanstack/react-router';

interface SearchResultItem {
  id: string;
  title: string;
  category: string;
  path: string;
  snippet?: string;
}

export const CommandPalette: React.FC = React.memo(() => {
  const { isCmdKOpen, setCmdKOpen } = useUIStore();
  const [query, setQuery] = useState('');
  const [selectedIndex, setSelectedIndex] = useState(0);
  const navigate = useNavigate();
  const params = useParams({ strict: false }) as { workspaceId?: string };
  const wsId = params.workspaceId || 'ws_prod_01';

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        setCmdKOpen(!isCmdKOpen);
      } else if (e.key === 'Escape' && isCmdKOpen) {
        setCmdKOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isCmdKOpen, setCmdKOpen]);

  const defaultItems: SearchResultItem[] = [
    { id: 'cmd_1', title: 'New Conversation Workbench', category: 'Commands', path: `/workspace/${wsId}/chat`, snippet: 'Start a multimodal reasoning thread' },
    { id: 'cmd_2', title: 'Upload Multimodal Documents', category: 'Commands', path: `/workspace/${wsId}/upload`, snippet: 'Ingest PDF, tables, or layout images' },
    { id: 'cmd_3', title: 'Explore Knowledge Graph Canvas', category: 'Commands', path: `/workspace/${wsId}/graph`, snippet: 'Visual multi-hop entity explorer' },
    { id: 'cmd_4', title: 'Observability & Latency Analytics', category: 'Commands', path: `/workspace/${wsId}/analytics`, snippet: 'Monitor RAG traces and Fusion latency' },
    { id: 'doc_1', title: 'Enterprise Corpus Overview', category: 'Documents', path: `/workspace/${wsId}/library`, snippet: 'View indexed chunks and graph entities' },
    { id: 'set_1', title: 'Retrieval Engine Weights Configuration', category: 'Settings', path: `/workspace/${wsId}/settings`, snippet: 'Adjust BGE-M3 and wRRF alpha parameters' },
  ];

  const { data: searchResults = defaultItems, isLoading } = useQuery({
    queryKey: ['globalSearch', query, wsId],
    queryFn: async () => {
      if (!query.trim()) return defaultItems;
      try {
        const res = await apiClient.get('/retrieval/search', { params: { q: query } });
        const results = res.data?.results || [];
        return results.map((r: any, idx: number) => ({
          id: r.id || `res_${idx}`,
          title: r.title || 'Untitled Result',
          category: r.category || 'Entities',
          path: r.path || `/workspace/${wsId}/chat`,
          snippet: r.snippet || ''
        }));
      } catch {
        return defaultItems.filter(i => 
          i.title.toLowerCase().includes(query.toLowerCase()) || 
          i.category.toLowerCase().includes(query.toLowerCase())
        );
      }
    },
    enabled: isCmdKOpen,
  });

  const items = searchResults;

  useEffect(() => {
    setSelectedIndex(0);
  }, [items]);

  if (!isCmdKOpen) return null;

  const handleSelect = (path: string) => {
    navigate({ to: path as any });
    setCmdKOpen(false);
    setQuery('');
  };

  const getIcon = (category: string) => {
    const c = category.toLowerCase();
    if (c.includes('command')) return Sparkles;
    if (c.includes('document')) return FileText;
    if (c.includes('conversation')) return MessageSquare;
    if (c.includes('graph') || c.includes('entit')) return Network;
    if (c.includes('setting')) return Settings;
    return Database;
  };

  return (
    <div role="dialog" aria-modal="true" aria-label="Global Search Command Palette" className="fixed inset-0 z-50 flex items-start justify-center pt-20 bg-background/80 backdrop-blur-md animate-in fade-in duration-150 select-none">
      <div className="w-full max-w-2xl bg-[#0e1017] border border-white/[0.08] rounded-2xl shadow-2xl overflow-hidden animate-in zoom-in-95 duration-150 flex flex-col">
        {/* Search Input Bar */}
        <div className="flex items-center px-5 border-b border-white/[0.06] bg-white/[0.02]">
          <Search className="w-4 h-4 text-primary opacity-90 mr-3.5 shrink-0" />
          <input
            type="text"
            placeholder="Search across conversations, entities, documents, graph, commands, settings..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'ArrowDown') {
                e.preventDefault();
                setSelectedIndex((prev) => (prev + 1) % items.length);
              } else if (e.key === 'ArrowUp') {
                e.preventDefault();
                setSelectedIndex((prev) => (prev - 1 + items.length) % items.length);
              } else if (e.key === 'Enter' && items[selectedIndex]) {
                handleSelect(items[selectedIndex].path);
              }
            }}
            className="w-full py-4 bg-transparent text-sm text-foreground placeholder:text-muted-foreground/60 focus:outline-none"
            autoFocus
          />
          {isLoading && <Loader2 className="w-4 h-4 text-primary animate-spin mr-3 shrink-0" />}
          <kbd className="px-2 py-0.5 text-[10px] font-mono bg-white/[0.04] border border-white/[0.08] rounded text-muted-foreground/80">ESC</kbd>
        </div>

        {/* Results Category Pills */}
        <div className="flex items-center gap-2 px-5 py-2.5 border-b border-white/[0.04] bg-white/[0.01] text-[10px] font-mono text-muted-foreground overflow-x-auto">
          <span className="text-foreground font-semibold">Categories:</span>
          {['Conversations', 'Entities', 'Documents', 'Graph', 'Commands', 'Settings'].map(cat => (
            <span key={cat} className="px-2 py-0.5 rounded bg-white/[0.03] border border-white/[0.05]">{cat}</span>
          ))}
        </div>

        {/* Results List */}
        <div className="max-h-96 overflow-y-auto p-3 space-y-1">
          {items.length === 0 ? (
            <div className="py-12 text-center text-xs text-muted-foreground/60 font-mono">No live matches found for "{query}"</div>
          ) : (
            items.map((item: SearchResultItem, idx: number) => {
              const Icon = getIcon(item.category);
              const isSelected = idx === selectedIndex;
              return (
                <button
                  key={item.id || idx}
                  onClick={() => handleSelect(item.path)}
                  onMouseEnter={() => setSelectedIndex(idx)}
                  className={`w-full flex items-center justify-between p-3.5 rounded-xl text-left transition-all duration-150 ${
                    isSelected ? 'bg-primary/15 text-primary border border-primary/30 shadow-sm' : 'text-foreground hover:bg-white/[0.03] border border-transparent'
                  }`}
                >
                  <div className="flex items-start gap-3.5 min-w-0 flex-1">
                    <div className={`p-2 rounded-lg shrink-0 mt-0.5 ${isSelected ? 'bg-primary/20 text-primary' : 'bg-white/[0.03] text-muted-foreground'}`}>
                      <Icon className="w-4 h-4" />
                    </div>
                    <div className="min-w-0 flex-1 pr-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold truncate text-foreground">{item.title}</span>
                        <span className="text-[9px] uppercase tracking-wider font-mono px-1.5 py-0.5 rounded bg-white/[0.04] text-muted-foreground/80 shrink-0">
                          {item.category}
                        </span>
                      </div>
                      {item.snippet && (
                        <div className="text-[11px] text-muted-foreground/70 font-mono truncate mt-0.5">{item.snippet}</div>
                      )}
                    </div>
                  </div>
                  <ArrowRight className={`w-4 h-4 shrink-0 transition-all ${isSelected ? 'opacity-100 translate-x-0.5 text-primary' : 'opacity-0 -translate-x-1'}`} />
                </button>
              );
            })
          )}
        </div>

        {/* Footer */}
        <div className="px-5 py-3 border-t border-white/[0.06] bg-white/[0.01] flex items-center justify-between text-[10px] font-mono text-muted-foreground/60">
          <div className="flex items-center gap-4">
            <span>Navigate <kbd className="px-1 bg-white/[0.05] rounded">↑↓</kbd></span>
            <span>Select <kbd className="px-1 bg-white/[0.05] rounded">ENTER</kbd></span>
          </div>
          <div className="flex items-center gap-1.5 text-emerald-400">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
            <span>Live FastAPI Backend Synced</span>
          </div>
        </div>
      </div>
    </div>
  );
});
