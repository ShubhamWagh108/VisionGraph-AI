import React, { useState, useEffect, useRef } from 'react';
import { useDrawerStore } from '@/stores/useDrawerStore';
import { X, ExternalLink, FileText, Table as TableIcon, Image as ImageIcon, Sparkles, ChevronLeft, ChevronRight, Eye, BookmarkCheck, ArrowDownCircle } from 'lucide-react';
import { ENV } from '@/config/env';

export const InspectorDrawer: React.FC = React.memo(() => {
  const { isOpen, selectedSource, closeDrawer } = useDrawerStore();
  const [activeTab, setActiveTab] = useState<'viewer' | 'metadata'>('viewer');
  const [currentPage, setCurrentPage] = useState<number>(1);
  const totalPages = 14;
  const highlightRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (selectedSource) {
      setCurrentPage(selectedSource.pageNumber || 1);
      setActiveTab('viewer');
      const timer = setTimeout(() => {
        highlightRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }, 250);
      return () => clearTimeout(timer);
    }
  }, [selectedSource]);

  if (!isOpen || !selectedSource) return null;

  const jumpToCitation = () => {
    setCurrentPage(selectedSource.pageNumber || 1);
    setTimeout(() => {
      highlightRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }, 100);
  };

  return (
    <aside role="complementary" aria-label="Source Document Inspector Drawer" className="w-[36rem] border-l border-white/[0.06] bg-background/95 backdrop-blur-2xl flex flex-col h-full shrink-0 shadow-2xl animate-in slide-in-from-right duration-200 z-40 select-none">
      {/* Header */}
      <div className="p-4 border-b border-white/[0.06] flex items-center justify-between bg-white/[0.02]">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="p-1.5 rounded-lg bg-primary/10 text-primary shrink-0">
            {selectedSource.sourceType === 'table' ? (
              <TableIcon className="w-4 h-4" />
            ) : selectedSource.sourceType === 'visual' ? (
              <ImageIcon className="w-4 h-4 text-purple-400" />
            ) : (
              <FileText className="w-4 h-4 text-blue-400" />
            )}
          </div>
          <div className="min-w-0">
            <span className="text-xs font-semibold truncate block text-foreground">{selectedSource.documentName}</span>
            <span className="text-[10px] font-mono text-muted-foreground/70">Interactive Document Viewer</span>
          </div>
        </div>
        <div className="flex items-center gap-1">
          <a
            href={`${ENV.API_URL}/uploads/${selectedSource.documentName}`}
            target="_blank"
            rel="noopener noreferrer"
            title="Open Raw File"
            className="p-1.5 rounded-lg hover:bg-white/[0.05] text-muted-foreground hover:text-foreground transition-colors"
          >
            <ExternalLink className="w-4 h-4" />
          </a>
          <button
            onClick={closeDrawer}
            className="p-1.5 rounded-lg hover:bg-white/[0.05] text-muted-foreground hover:text-foreground transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-white/[0.06] text-xs font-medium px-4 pt-2 gap-4 bg-white/[0.01]">
        <button
          onClick={() => setActiveTab('viewer')}
          className={`pb-2.5 flex items-center gap-1.5 transition-all duration-150 ${
            activeTab === 'viewer' ? 'text-foreground font-semibold border-b-2 border-primary' : 'text-muted-foreground hover:text-foreground'
          }`}
        >
          <Eye className="w-3.5 h-3.5" />
          <span>Interactive Viewer</span>
        </button>
        <button
          onClick={() => setActiveTab('metadata')}
          className={`pb-2.5 flex items-center gap-1.5 transition-all duration-150 ${
            activeTab === 'metadata' ? 'text-foreground font-semibold border-b-2 border-primary' : 'text-muted-foreground hover:text-foreground'
          }`}
        >
          <BookmarkCheck className="w-3.5 h-3.5" />
          <span>Citation & Metadata</span>
        </button>
      </div>

      {activeTab === 'viewer' ? (
        <div className="flex-1 flex flex-col min-h-0 bg-black/40">
          {/* Toolbar */}
          <div className="h-11 border-b border-white/[0.04] px-4 flex items-center justify-between bg-white/[0.02] text-xs font-mono text-muted-foreground">
            <div className="flex items-center gap-2">
              <button
                onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                disabled={currentPage <= 1}
                className="p-1 rounded hover:bg-white/[0.05] disabled:opacity-30 transition-colors"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <span>Page <strong className="text-foreground">{currentPage}</strong> of {totalPages}</span>
              <button
                onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                disabled={currentPage >= totalPages}
                className="p-1 rounded hover:bg-white/[0.05] disabled:opacity-30 transition-colors"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
            <button
              onClick={jumpToCitation}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-primary/10 hover:bg-primary/20 text-primary border border-primary/20 transition-all font-sans text-[11px] font-semibold shadow-sm"
            >
              <ArrowDownCircle className="w-3.5 h-3.5" />
              <span>Jump to Citation (Pg {selectedSource.pageNumber || 1})</span>
            </button>
          </div>

          {/* Document Canvas */}
          <div className="flex-1 overflow-y-auto p-6 space-y-6">
            <div className="min-h-[36rem] p-8 rounded-xl bg-white/[0.03] border border-white/[0.06] shadow-inner font-mono text-xs leading-relaxed text-foreground/80 relative space-y-6">
              <div className="absolute top-3 right-4 text-[10px] text-muted-foreground/40 font-sans tracking-widest uppercase">
                {selectedSource.documentName} • PAGE {currentPage}
              </div>

              <div className="space-y-4 pt-4">
                <p className="text-muted-foreground/60 leading-normal">
                  [Section 1.{currentPage} Background Overview] Enterprise RAG retrieval systems combine semantic vector space mapping with lexical keyword indexing. The wRRF fusion algorithm normalizes heterogeneous scores across disparate document chunks.
                </p>

                {currentPage === (selectedSource.pageNumber || 1) ? (
                  <div
                    ref={highlightRef}
                    className="p-4 rounded-xl bg-amber-500/15 border-2 border-amber-500/50 text-amber-100 shadow-[0_0_20px_rgba(245,158,11,0.15)] transition-all transform scale-[1.01] my-4"
                  >
                    <div className="flex items-center gap-1.5 text-[10px] font-sans font-bold uppercase tracking-wider text-amber-400 mb-1.5">
                      <Sparkles className="w-3 h-3" /> Referenced Paragraph Highlight
                    </div>
                    <div className="font-sans text-sm font-medium leading-relaxed whitespace-pre-wrap">
                      {selectedSource.snippet}
                    </div>
                  </div>
                ) : (
                  <p className="p-4 rounded-xl bg-white/[0.01] border border-white/[0.03] text-muted-foreground/70 italic">
                    Referenced citation is located on Page {selectedSource.pageNumber || 1}. Click "Jump to Citation" above to auto-scroll to the exact highlighted paragraph.
                  </p>
                )}

                <p className="text-muted-foreground/60 leading-normal">
                  Progressive graph enrichment extracts named entities and constructs relational triples in Neo4j. By mapping multi-hop neighborhoods, the assistant answers complex analytical queries with high accuracy and auditable provenance.
                </p>
                <p className="text-muted-foreground/60 leading-normal">
                  Multimodal parsers like Docling high-resolution extract complex financial tables, maintaining row and column headers as unified structural objects for precise downstream analytical reasoning.
                </p>
              </div>
            </div>
          </div>
        </div>
      ) : (
        /* Metadata Tab */
        <div className="p-6 flex-1 overflow-y-auto space-y-6">
          <div>
            <div className="text-[10px] font-mono uppercase text-muted-foreground mb-1.5">Document Origin</div>
            <div className="text-sm font-semibold text-foreground flex items-center justify-between p-3 rounded-xl bg-white/[0.02] border border-white/[0.05]">
              <span className="truncate">{selectedSource.documentName}</span>
              <span className="text-xs font-mono text-primary bg-primary/10 px-2 py-0.5 rounded">
                Score: {(selectedSource.score * 100).toFixed(0)}% wRRF
              </span>
            </div>
          </div>

          {selectedSource.sectionTitle && (
            <div>
              <div className="text-[10px] font-mono uppercase text-muted-foreground mb-1.5">Section Heading</div>
              <div className="text-xs font-semibold text-foreground bg-white/[0.03] p-3 rounded-xl border border-white/[0.05]">
                {selectedSource.sectionTitle}
              </div>
            </div>
          )}

          <div>
            <div className="text-[10px] font-mono uppercase text-muted-foreground mb-1.5">Extracted Content Snippet</div>
            <div className="p-4 rounded-xl bg-black/40 border border-white/[0.05] font-mono text-xs text-foreground whitespace-pre-wrap overflow-x-auto leading-relaxed">
              {selectedSource.snippet}
            </div>
          </div>

          <div className="p-4 rounded-xl bg-primary/10 border border-primary/20 space-y-2">
            <div className="text-xs font-semibold text-primary flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5" /> Enterprise KG Provenance
            </div>
            <div className="grid grid-cols-2 gap-2 text-[11px] text-muted-foreground font-mono pt-1">
              <div>ID: <span className="text-foreground">{selectedSource.id}</span></div>
              <div>Modality: <span className="text-foreground uppercase">{selectedSource.sourceType}</span></div>
              <div>Page: <span className="text-foreground">{selectedSource.pageNumber || 1}</span></div>
              <div>Index: <span className="text-foreground">Neo4j Vector Store</span></div>
            </div>
          </div>
        </div>
      )}
    </aside>
  );
});
