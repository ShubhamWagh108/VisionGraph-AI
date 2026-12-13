import React, { useState } from 'react';
import {
  X,
  FileText,
  GitBranch,
  Layers,
  ChevronRight,
  Copy,
  Check,
  ArrowRight,
  ArrowLeft,
  Crosshair,
  ShieldCheck,
  Database,
  Info,
} from 'lucide-react';
import { getEntityColor } from './graphColors';
import type { NodeDetailsResponse } from '@/services/graph.service';

interface NodeDetailsPanelProps {
  details: NodeDetailsResponse | null;
  isLoading: boolean;
  onClose: () => void;
  onSelectNeighbor: (neighborId: string) => void;
  onExpandNeighbors: (nodeId: string) => void;
  onCenterNode: (nodeId: string) => void;
  isExpanding?: boolean;
}

export const NodeDetailsPanel: React.FC<NodeDetailsPanelProps> = ({
  details,
  isLoading,
  onClose,
  onSelectNeighbor,
  onExpandNeighbors,
  onCenterNode,
  isExpanding = false,
}) => {
  const [activeTab, setActiveTab] = useState<'properties' | 'relationships' | 'evidence'>('properties');
  const [copiedSnippet, setCopiedSnippet] = useState(false);

  if (!details && !isLoading) return null;

  const node = details?.node;
  const theme = getEntityColor(node?.type);
  const confidencePercent = Math.round((node?.confidence ?? 1.0) * 100);

  const handleCopySnippet = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedSnippet(true);
    setTimeout(() => setCopiedSnippet(false), 2000);
  };

  return (
    <div className="absolute top-0 right-0 bottom-0 w-96 z-30 bg-[#0c0e17]/95 backdrop-blur-2xl border-l border-white/[0.08] shadow-2xl flex flex-col transition-all duration-300 animate-in slide-in-from-right-8">
      {/* Header */}
      <div className="p-4 border-b border-white/[0.06] flex items-start justify-between gap-3 bg-white/[0.01]">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1.5 flex-wrap">
            <span
              className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-semibold tracking-wide uppercase"
              style={{
                backgroundColor: theme.bg,
                color: theme.primary,
                border: `1px solid ${theme.border}40`,
              }}
            >
              <span
                className="w-1.5 h-1.5 rounded-full animate-pulse"
                style={{ backgroundColor: theme.primary }}
              />
              {node?.type || 'Entity'}
            </span>
            {node?.has_embedding && (
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-mono bg-violet-500/10 text-violet-400 border border-violet-500/20">
                <Database className="w-2.5 h-2.5" />
                Embedded
              </span>
            )}
          </div>
          <h2 className="text-base font-bold text-foreground truncate tracking-tight" title={node?.label}>
            {node?.label || 'Loading Entity...'}
          </h2>
          <div className="text-[11px] text-muted-foreground/70 font-mono mt-0.5 truncate">
            ID: {node?.id}
          </div>
        </div>

        <button
          onClick={onClose}
          className="p-1.5 rounded-lg text-muted-foreground hover:text-foreground hover:bg-white/[0.08] transition-all"
          title="Close Panel"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Action Bar */}
      <div className="px-4 py-2.5 border-b border-white/[0.06] bg-black/20 flex items-center gap-2">
        <button
          onClick={() => node && onExpandNeighbors(node.id)}
          disabled={isExpanding || !node}
          className="flex-1 flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-xl bg-primary/15 hover:bg-primary/25 border border-primary/30 text-primary text-xs font-medium transition-all disabled:opacity-50"
        >
          <GitBranch className={`w-3.5 h-3.5 ${isExpanding ? 'animate-spin' : ''}`} />
          <span>{isExpanding ? 'Expanding...' : 'Expand Neighbors'}</span>
        </button>

        <button
          onClick={() => node && onCenterNode(node.id)}
          disabled={!node}
          className="p-2 rounded-xl bg-white/[0.04] hover:bg-white/[0.08] text-muted-foreground hover:text-foreground border border-white/[0.06] transition-all"
          title="Center on Canvas"
        >
          <Crosshair className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* Navigation Tabs */}
      <div className="flex border-b border-white/[0.06] bg-white/[0.01] px-2">
        <button
          onClick={() => setActiveTab('properties')}
          className={`flex-1 py-2.5 text-xs font-medium border-b-2 transition-all flex items-center justify-center gap-1.5 ${
            activeTab === 'properties'
              ? 'border-primary text-primary'
              : 'border-transparent text-muted-foreground hover:text-foreground'
          }`}
        >
          <Info className="w-3.5 h-3.5" />
          <span>Properties</span>
        </button>

        <button
          onClick={() => setActiveTab('relationships')}
          className={`flex-1 py-2.5 text-xs font-medium border-b-2 transition-all flex items-center justify-center gap-1.5 ${
            activeTab === 'relationships'
              ? 'border-primary text-primary'
              : 'border-transparent text-muted-foreground hover:text-foreground'
          }`}
        >
          <Layers className="w-3.5 h-3.5" />
          <span>Relations ({details?.relationships?.length ?? 0})</span>
        </button>

        <button
          onClick={() => setActiveTab('evidence')}
          className={`flex-1 py-2.5 text-xs font-medium border-b-2 transition-all flex items-center justify-center gap-1.5 ${
            activeTab === 'evidence'
              ? 'border-primary text-primary'
              : 'border-transparent text-muted-foreground hover:text-foreground'
          }`}
        >
          <FileText className="w-3.5 h-3.5" />
          <span>Evidence</span>
        </button>
      </div>

      {/* Tab Content Area */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4 text-xs">
        {isLoading ? (
          <div className="space-y-4 animate-pulse">
            <div className="h-4 bg-white/[0.05] rounded w-3/4"></div>
            <div className="h-16 bg-white/[0.05] rounded w-full"></div>
            <div className="h-24 bg-white/[0.05] rounded w-full"></div>
          </div>
        ) : !node ? (
          <div className="text-center text-muted-foreground py-8">
            Select a node to inspect its attributes.
          </div>
        ) : (
          <>
            {/* Properties Tab */}
            {activeTab === 'properties' && (
              <div className="space-y-4">
                {/* Confidence Meter */}
                <div className="p-3 rounded-xl bg-white/[0.02] border border-white/[0.06] space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] text-muted-foreground flex items-center gap-1">
                      <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
                      Extraction Confidence
                    </span>
                    <span className="font-mono font-semibold text-emerald-400">
                      {confidencePercent}%
                    </span>
                  </div>
                  <div className="w-full bg-white/[0.06] rounded-full h-1.5 overflow-hidden">
                    <div
                      className="bg-emerald-500 h-1.5 rounded-full transition-all duration-500"
                      style={{ width: `${confidencePercent}%` }}
                    />
                  </div>
                </div>

                {/* Description */}
                {node.description && (
                  <div className="p-3 rounded-xl bg-white/[0.02] border border-white/[0.06] space-y-1.5">
                    <div className="text-[11px] font-medium text-muted-foreground">Description</div>
                    <p className="text-foreground/90 leading-relaxed text-xs">
                      {node.description}
                    </p>
                  </div>
                )}

                {/* Origin Metadata */}
                <div className="p-3 rounded-xl bg-white/[0.02] border border-white/[0.06] space-y-2">
                  <div className="text-[11px] font-medium text-muted-foreground">Source Provenance</div>
                  {node.source_doc ? (
                    <div className="flex items-center gap-2 text-foreground/90 font-mono text-[11px] truncate">
                      <FileText className="w-3.5 h-3.5 text-primary shrink-0" />
                      <span className="truncate">{node.source_doc}</span>
                    </div>
                  ) : (
                    <div className="text-muted-foreground/60 italic text-[11px]">Direct graph entity</div>
                  )}

                  {node.page_number && (
                    <div className="flex items-center justify-between text-[11px] text-muted-foreground">
                      <span>Source Page</span>
                      <span className="font-mono text-foreground/90">Page {node.page_number}</span>
                    </div>
                  )}

                  {node.source_chunk && (
                    <div className="flex items-center justify-between text-[11px] text-muted-foreground">
                      <span>Chunk Reference</span>
                      <span className="font-mono text-foreground/90 truncate max-w-[150px]">
                        {node.source_chunk}
                      </span>
                    </div>
                  )}

                  {node.created_at && (
                    <div className="flex items-center justify-between text-[11px] text-muted-foreground">
                      <span>Indexed At</span>
                      <span className="font-mono text-[10px] text-muted-foreground">
                        {new Date(node.created_at).toLocaleDateString()}
                      </span>
                    </div>
                  )}
                </div>

                {/* Raw Properties Table */}
                {node.properties && Object.keys(node.properties).length > 0 && (
                  <div className="p-3 rounded-xl bg-white/[0.02] border border-white/[0.06] space-y-2">
                    <div className="text-[11px] font-medium text-muted-foreground">Custom Properties</div>
                    <div className="space-y-1.5 font-mono text-[11px]">
                      {Object.entries(node.properties)
                        .filter(([k]) => !['name', 'type', 'description', 'embedding', 'source_doc'].includes(k))
                        .map(([key, val]) => (
                          <div key={key} className="flex justify-between items-start gap-2 py-0.5 border-b border-white/[0.04]">
                            <span className="text-muted-foreground/80 shrink-0">{key}:</span>
                            <span className="text-foreground/90 text-right truncate max-w-[180px]">
                              {typeof val === 'object' ? JSON.stringify(val) : String(val)}
                            </span>
                          </div>
                        ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Relationships Tab */}
            {activeTab === 'relationships' && (
              <div className="space-y-2">
                {!details?.relationships || details.relationships.length === 0 ? (
                  <div className="text-center py-8 text-muted-foreground/70">
                    No connected relationships found for this node.
                  </div>
                ) : (
                  details.relationships.map((rel) => {
                    const neighborTheme = getEntityColor(rel.neighbor_type);
                    return (
                      <div
                        key={rel.id}
                        onClick={() => onSelectNeighbor(rel.neighbor_id)}
                        className="p-3 rounded-xl bg-white/[0.02] hover:bg-white/[0.06] border border-white/[0.06] cursor-pointer transition-all flex items-center justify-between group"
                      >
                        <div className="flex items-center gap-2.5 min-w-0">
                          <div className="p-1.5 rounded-lg bg-white/[0.05] text-muted-foreground group-hover:text-primary transition-colors">
                            {rel.direction === 'outgoing' ? (
                              <ArrowRight className="w-3.5 h-3.5 text-primary" />
                            ) : (
                              <ArrowLeft className="w-3.5 h-3.5 text-emerald-400" />
                            )}
                          </div>
                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5">
                              <span className="text-[10px] font-mono text-primary/90 font-semibold px-1.5 py-0.5 rounded bg-primary/10">
                                {rel.label}
                              </span>
                            </div>
                            <div className="font-semibold text-foreground truncate mt-0.5 group-hover:text-primary transition-colors">
                              {rel.neighbor_name}
                            </div>
                          </div>
                        </div>

                        <div className="flex items-center gap-1.5 shrink-0">
                          <span
                            className="px-2 py-0.5 rounded-md text-[9px] font-semibold uppercase tracking-wider"
                            style={{
                              backgroundColor: neighborTheme.bg,
                              color: neighborTheme.primary,
                              border: `1px solid ${neighborTheme.border}40`,
                            }}
                          >
                            {rel.neighbor_type}
                          </span>
                          <ChevronRight className="w-3.5 h-3.5 text-muted-foreground group-hover:translate-x-0.5 transition-transform" />
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            )}

            {/* Evidence Tab */}
            {activeTab === 'evidence' && (
              <div className="space-y-3">
                {details?.evidence ? (
                  <>
                    <div className="p-3 rounded-xl bg-white/[0.02] border border-white/[0.06] space-y-2">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <FileText className="w-4 h-4 text-primary" />
                          <span className="font-semibold text-foreground text-xs truncate max-w-[200px]">
                            {details.evidence.source_doc || 'Source Document'}
                          </span>
                        </div>
                        <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-white/[0.06] text-muted-foreground">
                          Page {details.evidence.page_number}
                        </span>
                      </div>

                      {details.evidence.modality && (
                        <div className="text-[11px] text-muted-foreground font-mono">
                          Modality: <span className="text-foreground">{details.evidence.modality}</span>
                        </div>
                      )}
                    </div>

                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between px-1">
                        <span className="text-[11px] font-medium text-muted-foreground">Extracted Chunk Context</span>
                        <button
                          onClick={() => handleCopySnippet(details.evidence!.content)}
                          className="flex items-center gap-1 text-[10px] text-muted-foreground hover:text-foreground transition-colors"
                        >
                          {copiedSnippet ? (
                            <>
                              <Check className="w-3 h-3 text-emerald-400" />
                              <span className="text-emerald-400">Copied</span>
                            </>
                          ) : (
                            <>
                              <Copy className="w-3 h-3" />
                              <span>Copy Text</span>
                            </>
                          )}
                        </button>
                      </div>

                      <div className="p-3 rounded-xl bg-black/40 border border-white/[0.06] font-mono text-[11px] leading-relaxed text-muted-foreground/90 max-h-72 overflow-y-auto whitespace-pre-wrap select-text">
                        {details.evidence.content || 'No text snippet available for this chunk.'}
                      </div>
                    </div>
                  </>
                ) : (
                  <div className="text-center py-8 text-muted-foreground/70 space-y-2">
                    <FileText className="w-8 h-8 text-muted-foreground/40 mx-auto" />
                    <div>No direct source document chunk linked to this entity.</div>
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
};
