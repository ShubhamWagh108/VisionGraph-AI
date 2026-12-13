import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ChatService } from '@/services/chat.service';
import { MessageSquare, Pin, Star, Trash2, Plus, Search } from 'lucide-react';
import { useParams, useNavigate } from '@tanstack/react-router';

export const ThreadSidebar: React.FC = () => {
  const params = useParams({ strict: false }) as { workspaceId?: string; threadId?: string };
  const wsId = params.workspaceId || 'ws_prod_01';
  const activeThreadId = params.threadId || 'thr_1';
  const navigate = useNavigate();
  const [search, setSearch] = useState('');

  const { data: threads = [] } = useQuery({
    queryKey: ['threads', wsId],
    queryFn: () => ChatService.getThreads(wsId),
  });

  const filtered = threads.filter(t => t.title.toLowerCase().includes(search.toLowerCase()));
  const pinned = filtered.filter(t => t.isPinned);
  const recent = filtered.filter(t => !t.isPinned);

  return (
    <div className="w-64 border-r border-white/[0.04] bg-background/40 backdrop-blur-xl flex flex-col h-full shrink-0 select-none">
      <div className="p-4 border-b border-white/[0.04] flex flex-col gap-3">
        <button
          onClick={() => navigate({ to: `/workspace/${wsId}/chat` as any })}
          className="w-full flex items-center justify-center gap-2 py-2.5 px-3 bg-primary text-primary-foreground font-medium text-xs rounded-xl hover:bg-primary/90 transition-all shadow-sm"
        >
          <Plus className="w-4 h-4" />
          <span>New Chat</span>
        </button>
        <div className="relative">
          <Search className="w-3.5 h-3.5 absolute left-3 top-2.5 text-muted-foreground/60" />
          <input
            type="text"
            placeholder="Search sessions..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-3 py-1.5 bg-white/[0.03] border border-white/[0.05] rounded-xl text-xs text-foreground placeholder:text-muted-foreground/60 focus:outline-none focus:border-primary/50 transition-all"
          />
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-3 space-y-5">
        {pinned.length > 0 && (
          <div>
            <div className="px-3 text-[10px] font-mono uppercase tracking-wider text-muted-foreground/60 mb-2 flex items-center gap-1.5">
              <Pin className="w-3 h-3 text-primary" />
              <span>Pinned Sessions</span>
            </div>
            <div className="space-y-1">
              {pinned.map(t => (
                <button
                  key={t.id}
                  onClick={() => navigate({ to: `/workspace/${wsId}/chat/${t.id}` as any })}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-left text-xs transition-all duration-150 group ${
                    t.id === activeThreadId ? 'bg-white/[0.06] text-foreground font-medium shadow-sm' : 'text-muted-foreground hover:text-foreground hover:bg-white/[0.03]'
                  }`}
                >
                  <div className="flex items-center gap-2.5 min-w-0 pr-2">
                    <MessageSquare className="w-3.5 h-3.5 shrink-0 opacity-70" />
                    <span className="truncate tracking-tight">{t.title}</span>
                  </div>
                  <Star className="w-3 h-3 text-amber-400 shrink-0 fill-amber-400" />
                </button>
              ))}
            </div>
          </div>
        )}

        <div>
          <div className="px-3 text-[10px] font-mono uppercase tracking-wider text-muted-foreground/60 mb-2">Recent</div>
          <div className="space-y-1">
            {recent.map(t => (
              <button
                key={t.id}
                onClick={() => navigate({ to: `/workspace/${wsId}/chat/${t.id}` as any })}
                className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-left text-xs transition-all duration-150 group ${
                  t.id === activeThreadId ? 'bg-white/[0.06] text-foreground font-medium shadow-sm' : 'text-muted-foreground hover:text-foreground hover:bg-white/[0.03]'
                }`}
              >
                <div className="flex items-center gap-2.5 min-w-0 pr-2">
                  <MessageSquare className="w-3.5 h-3.5 shrink-0 opacity-70" />
                  <span className="truncate tracking-tight">{t.title}</span>
                </div>
                <Trash2
                  onClick={(e) => {
                    e.stopPropagation();
                  }}
                  className="w-3 h-3 text-muted-foreground hover:text-destructive shrink-0 opacity-0 group-hover:opacity-100 transition-opacity"
                />
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
