import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { FileText, Search, RefreshCw, Table as TableIcon, Image as ImageIcon, Database, Layers, Network } from 'lucide-react';
import { useDrawerStore } from '@/stores/useDrawerStore';
import { IngestionService, type IngestionJob } from '@/services/ingestion.service';

export const DocumentLibrary: React.FC = () => {
  const [search, setSearch] = useState('');
  const { openDrawer } = useDrawerStore();

  const { data: jobs = [], refetch, isRefetching } = useQuery({
    queryKey: ['ingestionDocuments'],
    queryFn: IngestionService.getDocuments,
  });

  const docs = jobs.filter((d: IngestionJob) => 
    d.filename.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="p-10 max-w-7xl mx-auto w-full space-y-8 select-none">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-foreground">Rich Document Library</h1>
          <p className="text-xs text-muted-foreground/80 mt-1">Enterprise multimodal corpus with live parser, embedding model, and graph extraction metrics.</p>
        </div>
        <button
          onClick={() => refetch()}
          disabled={isRefetching}
          className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white/[0.03] hover:bg-white/[0.06] border border-white/[0.05] text-xs font-medium transition-all shadow-sm"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isRefetching ? 'animate-spin' : ''}`} />
          <span>Refresh Corpus</span>
        </button>
      </div>

      {/* Control Bar */}
      <div className="flex items-center justify-between gap-4">
        <div className="relative flex-1 max-w-md">
          <Search className="w-3.5 h-3.5 absolute left-3.5 top-3 text-muted-foreground/60" />
          <input
            type="text"
            placeholder="Search documents by filename..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-10 pr-4 py-2.5 bg-white/[0.03] border border-white/[0.05] focus:border-primary/50 rounded-xl text-xs text-foreground placeholder:text-muted-foreground/60 focus:outline-none transition-all shadow-sm"
          />
        </div>
        <div className="text-xs font-mono text-muted-foreground/70">
          Showing <strong className="text-foreground">{docs.length}</strong> indexed documents
        </div>
      </div>

      {/* Floating Rich Rows Table */}
      <div className="space-y-3">
        <div className="grid grid-cols-12 px-4 py-2.5 text-[10px] font-mono uppercase tracking-wider text-muted-foreground/60 border-b border-white/[0.04]">
          <div className="col-span-3">Document Name</div>
          <div className="col-span-2">Modality / Parser</div>
          <div className="col-span-2">Embedding Model</div>
          <div className="col-span-2">Corpus Counts</div>
          <div className="col-span-2">Indexing Status</div>
          <div className="col-span-1 text-right">Upload Date</div>
        </div>

        <div className="space-y-2.5">
          {docs.map((doc: IngestionJob) => (
            <div
              key={doc.id}
              onClick={() => openDrawer({
                id: doc.id,
                sourceType: doc.modality?.toLowerCase().includes('table') ? 'table' : doc.modality?.toLowerCase().includes('image') ? 'visual' : 'text',
                documentId: doc.id,
                documentName: doc.filename,
                pageNumber: 1,
                sectionTitle: `Layout Parser: ${doc.parser}`,
                snippet: `Document: ${doc.filename}\nParser: ${doc.parser}\nEmbedding Model: ${doc.embedding_model}\nChunks Indexed: ${doc.chunk_count}\nEntities Extracted: ${doc.entity_count}\nRelationships: ${doc.relationship_count}\nStatus: ${doc.indexing_status}\nUploaded: ${doc.startedAt}`,
                score: 1.0,
              })}
              className="grid grid-cols-12 items-center p-4 rounded-xl bg-white/[0.02] hover:bg-white/[0.04] border border-white/[0.04] hover:border-white/[0.08] cursor-pointer transition-all duration-150 text-xs group shadow-sm"
            >
              {/* Document Name */}
              <div className="col-span-3 font-medium text-foreground flex items-center gap-3 min-w-0 pr-4">
                <div className="w-9 h-9 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center text-primary shrink-0 group-hover:scale-105 transition-transform">
                  {doc.modality?.toLowerCase().includes('table') ? (
                    <TableIcon className="w-4 h-4 opacity-90" />
                  ) : doc.modality?.toLowerCase().includes('image') ? (
                    <ImageIcon className="w-4 h-4 opacity-90 text-purple-400" />
                  ) : (
                    <FileText className="w-4 h-4 opacity-90 text-blue-400" />
                  )}
                </div>
                <div className="min-w-0">
                  <span className="truncate tracking-tight block font-semibold group-hover:text-primary transition-colors">{doc.filename}</span>
                  <span className="text-[10px] font-mono text-muted-foreground/60">ID: {doc.id.slice(0, 8)}</span>
                </div>
              </div>

              {/* Modality & Parser */}
              <div className="col-span-2 min-w-0 pr-2">
                <div className="text-[11px] font-semibold text-foreground tracking-tight">{doc.modality}</div>
                <div className="text-[10px] font-mono text-muted-foreground/70 mt-0.5">{doc.parser}</div>
              </div>

              {/* Embedding Model */}
              <div className="col-span-2 min-w-0 pr-2">
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-white/[0.03] border border-white/[0.05] font-mono text-[10px] text-purple-300">
                  <Database className="w-3 h-3 text-purple-400" />
                  <span>{doc.embedding_model}</span>
                </span>
              </div>

              {/* Counts: Chunks, Entities, Relationships */}
              <div className="col-span-2 min-w-0 pr-2 space-y-0.5 font-mono text-[10px] text-muted-foreground/90">
                <div className="flex items-center gap-1.5">
                  <Layers className="w-3 h-3 text-blue-400" />
                  <span><strong className="text-foreground">{doc.chunk_count}</strong> chunks</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <Network className="w-3 h-3 text-emerald-400" />
                  <span><strong className="text-foreground">{doc.entity_count}</strong> entities • <strong className="text-foreground">{doc.relationship_count}</strong> rels</span>
                </div>
              </div>

              {/* Indexing Status */}
              <div className="col-span-2 flex items-center gap-2">
                <span className={`w-2 h-2 rounded-full shrink-0 ${
                  doc.status?.includes('INDEXED') || doc.status === 'COMPLETED' ? 'bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.6)]' :
                  doc.status === 'FAILED' ? 'bg-destructive' :
                  'bg-amber-400 animate-pulse shadow-[0_0_8px_rgba(251,191,36,0.6)]'
                }`} />
                <span className="font-mono text-[11px] font-semibold text-foreground tracking-tight truncate">{doc.indexing_status || doc.status}</span>
              </div>

              {/* Upload Date */}
              <div className="col-span-1 font-mono text-muted-foreground/70 text-[10px] text-right truncate">
                {doc.startedAt}
              </div>
            </div>
          ))}

          {docs.length === 0 && (
            <div className="p-16 text-center rounded-2xl bg-white/[0.01] border border-white/[0.03] text-xs text-muted-foreground/60 font-mono">
              No rich documents indexed. Head to the Upload Center to ingest files.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
