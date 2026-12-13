import React, { useState } from 'react';
import { type SourceItem } from '@/types/multimodal';
import { useDrawerStore } from '@/stores/useDrawerStore';
import { FileText, Table as TableIcon, Image as ImageIcon, Sparkles } from 'lucide-react';

interface SourceExplorerProps {
  sources?: SourceItem[];
}

export const SourceExplorer: React.FC<SourceExplorerProps> = ({ sources = [] }) => {
  const [activeTab, setActiveTab] = useState<'all' | 'pdf' | 'table' | 'visual'>('all');
  const { openDrawer, selectedSource } = useDrawerStore();

  const filtered = activeTab === 'all' 
    ? sources 
    : sources.filter(s => s.sourceType === activeTab || (activeTab === 'pdf' && s.sourceType === 'text'));

  return (
    <div className="w-80 border-l border-white/[0.04] bg-background/40 backdrop-blur-xl flex flex-col h-full shrink-0 select-none">
      <div className="p-4 border-b border-white/[0.04] flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Sparkles className="w-3.5 h-3.5 text-primary opacity-80" />
          <span className="text-xs font-semibold text-foreground tracking-tight">Sources ({sources.length})</span>
        </div>
      </div>

      {/* Filter Tabs */}
      <div className="flex border-b border-white/[0.04] text-[11px] font-medium px-3 pt-2 gap-2 bg-white/[0.01]">
        {(['all', 'pdf', 'table', 'visual'] as const).map(tab => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`pb-2 capitalize transition-all duration-150 ${
              activeTab === tab ? 'text-foreground font-semibold border-b-2 border-primary' : 'text-muted-foreground hover:text-foreground'
            }`}
          >
            {tab === 'all' ? 'All' : tab === 'pdf' ? 'PDFs' : `${tab}s`}
          </button>
        ))}
      </div>

      {/* Source List */}
      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {filtered.length === 0 ? (
          <div className="py-12 text-center text-xs text-muted-foreground/60 font-mono">No active sources</div>
        ) : (
          filtered.map((s) => {
            const isSelected = selectedSource?.id === s.id;
            return (
              <div
                key={s.id}
                onClick={() => openDrawer(s)}
                className={`p-3.5 rounded-xl border text-left cursor-pointer transition-all duration-200 ${
                  isSelected ? 'bg-primary/10 border-primary/40 shadow-sm' : 'bg-white/[0.02] border-white/[0.04] hover:bg-white/[0.04] hover:border-white/[0.08]'
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-1.5">
                  <div className="flex items-center gap-2 min-w-0">
                    {s.sourceType === 'table' ? (
                      <TableIcon className="w-3.5 h-3.5 text-primary shrink-0 opacity-90" />
                    ) : s.sourceType === 'visual' ? (
                      <ImageIcon className="w-3.5 h-3.5 text-purple-400 shrink-0 opacity-90" />
                    ) : (
                      <FileText className="w-3.5 h-3.5 text-blue-400 shrink-0 opacity-90" />
                    )}
                    <span className="text-xs font-semibold truncate text-foreground tracking-tight">{s.documentName}</span>
                  </div>
                  <span className="text-[10px] font-mono px-1.5 py-0.5 rounded-md bg-white/[0.06] text-primary font-medium shrink-0">
                    {(s.score * 100).toFixed(0)}%
                  </span>
                </div>

                {s.sectionTitle && (
                  <div className="text-[11px] font-medium text-muted-foreground/80 truncate mb-2">{s.sectionTitle}</div>
                )}

                <div className="text-[11px] font-mono text-muted-foreground/70 line-clamp-2 bg-black/20 p-2 rounded-lg border border-white/[0.03] leading-relaxed">
                  {s.snippet}
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
