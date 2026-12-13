import React, { useState, useEffect, useRef, useMemo, useCallback } from 'react';
import { useQuery } from '@tanstack/react-query';
import cytoscape, { type Core, type EventObject, type NodeSingular } from 'cytoscape';
import {
  Network,
  Sparkles,
  Download,
  RefreshCw,
  Search,
  ZoomIn,
  ZoomOut,
  Maximize2,
  Filter,
  FolderTree,
  X,
  Database,
  CheckSquare,
  Square,
} from 'lucide-react';
import { GraphService, type GraphNode, type GraphEdge, type NodeDetailsResponse } from '@/services/graph.service';
import { getEntityColor, getEdgeColor } from './graphColors';
import { NodeDetailsPanel } from './NodeDetailsPanel';

export const GraphExplorer: React.FC = () => {
  // Container ref for Cytoscape instance
  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<Core | null>(null);

  // Explorer State
  const [viewMode, setViewMode] = useState<'entity' | 'document'>('entity');
  const [selectedNodeDetails, setSelectedNodeDetails] = useState<NodeDetailsResponse | null>(null);
  const [isLoadingDetails, setIsLoadingDetails] = useState(false);
  const [isExpanding, setIsExpanding] = useState(false);
  const [showFilters, setShowFilters] = useState(false);
  const [selectedTypes, setSelectedTypes] = useState<Set<string>>(new Set());
  const [searchQuery, setSearchQuery] = useState('');
  const [searchMatches, setSearchMatches] = useState<Array<{ id: string; label: string; type: string }>>([]);

  // 1. Fetch Graph Stats
  const { data: stats = {}, refetch: refetchStats } = useQuery({
    queryKey: ['graphStats'],
    queryFn: () => GraphService.getStats(),
  });

  // 2. Fetch Entity Types for Filtering
  const { data: entityTypes = [], refetch: refetchTypes } = useQuery({
    queryKey: ['graphEntityTypes'],
    queryFn: () => GraphService.getEntityTypes(),
  });

  // 3. Fetch Nodes & Edges depending on view mode
  const {
    data: graphData,
    isLoading: isLoadingGraph,
    isRefetching: isRefetchingGraph,
    refetch: refetchGraph,
  } = useQuery({
    queryKey: ['graphData', viewMode],
    queryFn: async () => {
      if (viewMode === 'document') {
        const docStructure = await GraphService.getDocumentStructure(150);
        return {
          nodes: docStructure.nodes,
          edges: docStructure.edges,
        };
      } else {
        const [nodes, edges] = await Promise.all([
          GraphService.getNodes(150, 'entity'),
          GraphService.getEdges(300, 'entity'),
        ]);
        return { nodes, edges };
      }
    },
  });

  // Initialize selected types when entity types load
  useEffect(() => {
    if (entityTypes.length > 0 && selectedTypes.size === 0) {
      setSelectedTypes(new Set(entityTypes.map((t) => t.type.toLowerCase())));
    }
  }, [entityTypes, selectedTypes.size]);

  // Convert raw nodes and edges into Cytoscape element definitions
  const cyElements = useMemo(() => {
    if (!graphData) return [];
    const elements: cytoscape.ElementDefinition[] = [];

    // Map Nodes
    graphData.nodes.forEach((n: GraphNode) => {
      const type = n.type || 'Entity';
      const theme = getEntityColor(type);
      elements.push({
        group: 'nodes',
        data: {
          id: n.id,
          label: n.label,
          type: type,
          typeLower: type.toLowerCase(),
          primaryColor: theme.primary,
          borderColor: theme.border,
          bgColor: theme.bg,
          glowColor: theme.glow,
          textColor: theme.textColor,
          description: n.description || '',
          sourceDoc: n.source_doc || '',
          pageNumber: n.page_number || 1,
          confidence: n.confidence || 1.0,
        },
      });
    });

    // Node ID set to ensure edges don't refer to missing endpoints
    const nodeIds = new Set(graphData.nodes.map((n) => n.id));

    // Map Edges
    graphData.edges.forEach((e: GraphEdge) => {
      if (nodeIds.has(e.source) && nodeIds.has(e.target)) {
        const edgeColor = getEdgeColor(e.label);
        elements.push({
          group: 'edges',
          data: {
            id: e.id,
            source: e.source,
            target: e.target,
            label: e.label || 'RELATES_TO',
            edgeColor: edgeColor,
            description: e.description || '',
          },
        });
      }
    });

    return elements;
  }, [graphData]);

  // Run Layout Helper
  const runLayout = useCallback((cyInstance: Core, mode: 'entity' | 'document') => {
    if (mode === 'document') {
      const layout = cyInstance.layout({
        name: 'breadthfirst',
        directed: true,
        padding: 60,
        spacingFactor: 1.4,
        animate: true,
        animationDuration: 700,
        fit: true,
      } as any);
      layout.run();
    } else {
      const layout = cyInstance.layout({
        name: 'cose',
        animate: true,
        animationDuration: 800,
        refresh: 20,
        fit: true,
        padding: 60,
        randomize: false,
        nodeDimensionsIncludeLabels: true,
        idealEdgeLength: 110,
        edgeElasticity: 100,
        nodeRepulsion: 9500,
        gravity: 0.25,
        numIter: 1000,
        coolingFactor: 0.95,
        componentSpacing: 110,
      } as any);
      layout.run();
    }
  }, []);

  // Initialize Cytoscape Instance
  useEffect(() => {
    if (!containerRef.current) return;

    const cy = cytoscape({
      container: containerRef.current,
      elements: cyElements,
      boxSelectionEnabled: false,
      autounselectify: false,
      minZoom: 0.1,
      maxZoom: 3.5,
      wheelSensitivity: 0.25,
      style: [
        // Base Node Style
        {
          selector: 'node',
          style: {
            shape: 'ellipse',
            width: 44,
            height: 44,
            'background-color': 'data(bgColor)',
            'border-width': 2.5,
            'border-color': 'data(borderColor)',
            label: 'data(label)',
            color: '#f8fafc',
            'font-family': 'Inter, system-ui, -apple-system, sans-serif',
            'font-size': '11px',
            'font-weight': 600,
            'text-valign': 'bottom',
            'text-halign': 'center',
            'text-margin-y': 7,
            'text-max-width': '100px',
            'text-wrap': 'ellipsis',
            'text-outline-color': '#080a10',
            'text-outline-width': 2.5,
            'text-outline-opacity': 0.9,
          },
        },
        // Base Edge Style
        {
          selector: 'edge',
          style: {
            'curve-style': 'bezier',
            'target-arrow-shape': 'triangle',
            'target-arrow-color': 'data(edgeColor)',
            'line-color': 'data(edgeColor)',
            width: 1.8,
            opacity: 0.75,
            'arrow-scale': 1.1,
            label: 'data(label)',
            'font-family': 'monospace',
            'font-size': '9px',
            'font-weight': 500,
            color: '#94a3b8',
            'text-rotation': 'autorotate',
            'text-margin-y': -8,
            'text-background-color': '#0c0e17',
            'text-background-opacity': 0.85,
            'text-background-padding': '3px',
            'text-background-shape': 'roundrectangle',
          },
        },
        // Selected Node Highlight
        {
          selector: 'node:selected',
          style: {
            'border-width': 3.5,
            'border-color': '#ffffff',
            'underlay-color': 'data(primaryColor)',
            'underlay-padding': 8,
            'underlay-opacity': 0.45,
            'underlay-shape': 'ellipse',
            'z-index': 999,
          },
        },
        // Selected Edge Highlight
        {
          selector: 'edge:selected',
          style: {
            width: 3.2,
            opacity: 1,
            'line-color': '#38bdf8',
            'target-arrow-color': '#38bdf8',
            'z-index': 998,
          },
        },
        // Dimmed Elements (during focus)
        {
          selector: '.dimmed',
          style: {
            opacity: 0.12,
          },
        },
        // Highlighted Neighborhood
        {
          selector: '.highlighted',
          style: {
            opacity: 1,
            'z-index': 900,
          },
        },
        // Hidden Elements (filtered out)
        {
          selector: '.hidden',
          style: {
            display: 'none',
          },
        },
      ],
    });

    cyRef.current = cy;

    // Node Click Listener -> Select and show details panel
    cy.on('tap', 'node', async (evt: EventObject) => {
      const node = evt.target as NodeSingular;
      const nodeId = node.id();
      setIsLoadingDetails(true);

      // Highlight neighborhood
      cy.elements().removeClass('highlighted dimmed');
      const neighborhood = node.neighborhood().add(node);
      cy.elements().difference(neighborhood).addClass('dimmed');
      neighborhood.addClass('highlighted');

      try {
        const details = await GraphService.getNodeDetails(nodeId);
        setSelectedNodeDetails(details);
      } catch (err) {
        console.warn('Failed to load node details', err);
        // Fallback to node data present on canvas
        const data = node.data();
        setSelectedNodeDetails({
          node: {
            id: data.id,
            label: data.label,
            type: data.type,
            description: data.description,
            source_doc: data.sourceDoc,
            page_number: data.pageNumber,
            confidence: data.confidence,
          },
          relationships: [],
          evidence: null,
        });
      } finally {
        setIsLoadingDetails(false);
      }
    });

    // Background Tap -> Deselect and reset dimming
    cy.on('tap', (evt: EventObject) => {
      if (evt.target === cy) {
        setSelectedNodeDetails(null);
        cy.elements().removeClass('highlighted dimmed');
      }
    });

    // Run initial layout
    if (cyElements.length > 0) {
      runLayout(cy, viewMode);
    }

    return () => {
      cy.destroy();
      cyRef.current = null;
    };
  }, [cyElements, viewMode, runLayout]);

  // Apply Entity-Type Filter Visibility
  useEffect(() => {
    if (!cyRef.current) return;
    const cy = cyRef.current;

    cy.batch(() => {
      cy.nodes().forEach((node) => {
        const typeLower = node.data('typeLower');
        if (selectedTypes.size === 0 || selectedTypes.has(typeLower)) {
          node.removeClass('hidden');
        } else {
          node.addClass('hidden');
        }
      });

      // Hide edges whose source or target is hidden
      cy.edges().forEach((edge) => {
        if (edge.source().hasClass('hidden') || edge.target().hasClass('hidden')) {
          edge.addClass('hidden');
        } else {
          edge.removeClass('hidden');
        }
      });
    });
  }, [selectedTypes]);

  // Center on Specific Node
  const handleCenterNode = useCallback((nodeId: string) => {
    if (!cyRef.current) return;
    const cy = cyRef.current;
    const targetNode = cy.getElementById(nodeId);
    if (targetNode.length > 0) {
      targetNode.select();
      cy.animate({
        center: { eles: targetNode },
        zoom: 1.4,
        duration: 500,
      });
    }
  }, []);

  // Lazy Load Neighbors
  const handleExpandNeighbors = async (nodeId: string) => {
    if (!cyRef.current || isExpanding) return;
    setIsExpanding(true);

    try {
      const neighborData = await GraphService.getNeighbors(nodeId, 40);
      const cy = cyRef.current;
      const newElements: cytoscape.ElementDefinition[] = [];

      neighborData.nodes.forEach((n) => {
        if (cy.getElementById(n.id).length === 0) {
          const type = n.type || 'Entity';
          const theme = getEntityColor(type);
          newElements.push({
            group: 'nodes',
            data: {
              id: n.id,
              label: n.label,
              type: type,
              typeLower: type.toLowerCase(),
              primaryColor: theme.primary,
              borderColor: theme.border,
              bgColor: theme.bg,
              glowColor: theme.glow,
              textColor: theme.textColor,
              description: n.description || '',
              sourceDoc: n.source_doc || '',
              pageNumber: n.page_number || 1,
              confidence: n.confidence || 1.0,
            },
          });
        }
      });

      neighborData.edges.forEach((e) => {
        if (cy.getElementById(e.id).length === 0) {
          const edgeColor = getEdgeColor(e.label);
          newElements.push({
            group: 'edges',
            data: {
              id: e.id,
              source: e.source,
              target: e.target,
              label: e.label || 'RELATES_TO',
              edgeColor: edgeColor,
              description: e.description || '',
            },
          });
        }
      });

      if (newElements.length > 0) {
        cy.add(newElements);
        // Animate newly added nodes smoothly
        const addedNodes = cy.nodes().filter((n) => neighborData.nodes.some((nn) => nn.id === n.id()));
        const layout = addedNodes.neighborhood().add(addedNodes).layout({
          name: 'cose',
          animate: true,
          animationDuration: 600,
          fit: false,
          nodeRepulsion: 8000,
          idealEdgeLength: 100,
        } as any);
        layout.run();
      }

      // Re-fetch details to update connected list
      const details = await GraphService.getNodeDetails(nodeId);
      setSelectedNodeDetails(details);
    } catch (err) {
      console.warn('Failed to expand neighbors', err);
    } finally {
      setIsExpanding(false);
    }
  };

  // Search Input Handler
  const handleSearchChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const val = e.target.value;
    setSearchQuery(val);
    if (!val.trim()) {
      setSearchMatches([]);
      if (cyRef.current) cyRef.current.elements().removeClass('highlighted dimmed');
      return;
    }

    // Search existing nodes on the Cytoscape canvas
    if (cyRef.current) {
      const matches: Array<{ id: string; label: string; type: string }> = [];
      const lowerVal = val.toLowerCase();
      cyRef.current.nodes().forEach((n) => {
        const label = String(n.data('label') || '');
        const type = String(n.data('type') || '');
        if (label.toLowerCase().includes(lowerVal)) {
          matches.push({ id: n.id(), label, type });
        }
      });
      setSearchMatches(matches.slice(0, 8));
    }
  };

  // Select Search Match
  const handleSelectSearchMatch = (nodeId: string) => {
    setSearchQuery('');
    setSearchMatches([]);
    handleCenterNode(nodeId);
  };

  // Toolbar Actions
  const handleZoomIn = () => cyRef.current?.zoom(cyRef.current.zoom() * 1.3);
  const handleZoomOut = () => cyRef.current?.zoom(cyRef.current.zoom() * 0.75);
  const handleFitScreen = () => cyRef.current?.fit(undefined, 50);
  const handleReLayout = () => {
    if (cyRef.current) {
      runLayout(cyRef.current, viewMode);
    }
  };

  const handleExportPNG = () => {
    if (!cyRef.current) return;
    const png64 = cyRef.current.png({ full: true, scale: 2, bg: '#080a10' });
    const link = document.createElement('a');
    link.href = png64;
    link.download = `knowledge-graph-${viewMode}-${Date.now()}.png`;
    link.click();
  };

  const handleSyncAll = () => {
    refetchStats();
    refetchTypes();
    refetchGraph();
  };

  const handleToggleType = (type: string) => {
    const lower = type.toLowerCase();
    const next = new Set(selectedTypes);
    if (next.has(lower)) {
      next.delete(lower);
    } else {
      next.add(lower);
    }
    setSelectedTypes(next);
  };

  const handleSelectAllTypes = () => {
    setSelectedTypes(new Set(entityTypes.map((t) => t.type.toLowerCase())));
  };

  const handleClearAllTypes = () => {
    setSelectedTypes(new Set());
  };

  const isLive = stats?.status === 'online';
  const totalNodesCount = stats?.node_count ?? graphData?.nodes?.length ?? 0;
  const totalRelsCount = stats?.relationship_count ?? graphData?.edges?.length ?? 0;

  return (
    <div className="h-full w-full flex flex-col relative bg-[#080a10] overflow-hidden select-none">
      {/* Top Floating Control Bar */}
      <div className="absolute top-5 left-5 right-5 z-20 flex flex-wrap items-center justify-between gap-3 pointer-events-none">
        {/* Left: Branding & Status Badge */}
        <div className="bg-[#0e1017]/85 backdrop-blur-2xl border border-white/[0.08] rounded-2xl p-2.5 px-3.5 shadow-2xl flex items-center gap-3 pointer-events-auto">
          <div className="w-8 h-8 rounded-xl bg-primary/15 border border-primary/25 flex items-center justify-center text-primary shadow-inner">
            <Network className="w-4 h-4" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-foreground tracking-tight">Neo4j Knowledge Explorer</span>
              <span
                className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-mono font-medium ${
                  isLive
                    ? 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/30'
                    : 'bg-amber-500/15 text-amber-400 border border-amber-500/30'
                }`}
              >
                <span className={`w-1.5 h-1.5 rounded-full ${isLive ? 'bg-emerald-400 animate-pulse' : 'bg-amber-400'}`} />
                {isLive ? 'Live Synced' : 'Neo4j Offline'}
              </span>
            </div>
            <div className="text-[10px] text-muted-foreground/80 font-mono mt-0.5">
              {totalNodesCount} Entities • {totalRelsCount} Relationships
            </div>
          </div>
        </div>

        {/* Center: View Switcher Tabs & Search Input */}
        <div className="flex items-center gap-2 pointer-events-auto">
          {/* View Mode Toggle */}
          <div className="bg-[#0e1017]/85 backdrop-blur-2xl border border-white/[0.08] rounded-2xl p-1 shadow-2xl flex items-center gap-1">
            <button
              onClick={() => setViewMode('entity')}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium transition-all ${
                viewMode === 'entity'
                  ? 'bg-primary text-primary-foreground shadow-sm'
                  : 'text-muted-foreground hover:text-foreground hover:bg-white/[0.04]'
              }`}
            >
              <Network className="w-3.5 h-3.5" />
              <span>Entity Graph</span>
            </button>

            <button
              onClick={() => setViewMode('document')}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium transition-all ${
                viewMode === 'document'
                  ? 'bg-primary text-primary-foreground shadow-sm'
                  : 'text-muted-foreground hover:text-foreground hover:bg-white/[0.04]'
              }`}
            >
              <FolderTree className="w-3.5 h-3.5" />
              <span>Document Structure</span>
            </button>
          </div>

          {/* Interactive Search Bar */}
          <div className="relative">
            <div className="bg-[#0e1017]/85 backdrop-blur-2xl border border-white/[0.08] rounded-2xl p-1.5 px-3 shadow-2xl flex items-center gap-2 w-56 focus-within:w-72 focus-within:border-primary/50 transition-all">
              <Search className="w-3.5 h-3.5 text-muted-foreground shrink-0" />
              <input
                type="text"
                value={searchQuery}
                onChange={handleSearchChange}
                placeholder="Search entities..."
                className="bg-transparent text-xs text-foreground placeholder:text-muted-foreground/60 focus:outline-none w-full"
              />
              {searchQuery && (
                <button
                  onClick={() => {
                    setSearchQuery('');
                    setSearchMatches([]);
                  }}
                  className="text-muted-foreground hover:text-foreground"
                >
                  <X className="w-3 h-3" />
                </button>
              )}
            </div>

            {/* Search Dropdown Results */}
            {searchMatches.length > 0 && (
              <div className="absolute top-12 left-0 right-0 bg-[#0e1017]/95 backdrop-blur-2xl border border-white/[0.1] rounded-xl shadow-2xl p-1.5 space-y-1 z-30 max-h-60 overflow-y-auto">
                {searchMatches.map((match) => {
                  const theme = getEntityColor(match.type);
                  return (
                    <div
                      key={match.id}
                      onClick={() => handleSelectSearchMatch(match.id)}
                      className="px-2.5 py-1.5 rounded-lg hover:bg-white/[0.06] cursor-pointer flex items-center justify-between text-xs transition-colors"
                    >
                      <span className="font-medium text-foreground truncate">{match.label}</span>
                      <span
                        className="px-1.5 py-0.5 rounded text-[9px] font-semibold uppercase"
                        style={{ backgroundColor: theme.bg, color: theme.primary }}
                      >
                        {match.type}
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* Right: Controls & Filters */}
        <div className="bg-[#0e1017]/85 backdrop-blur-2xl border border-white/[0.08] rounded-2xl p-1.5 shadow-2xl flex items-center gap-1.5 pointer-events-auto">
          {/* Entity Filters Toggle */}
          <button
            onClick={() => setShowFilters(!showFilters)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium transition-all ${
              showFilters
                ? 'bg-primary/20 text-primary border border-primary/30'
                : 'bg-white/[0.03] text-muted-foreground hover:text-foreground hover:bg-white/[0.06]'
            }`}
            title="Toggle Entity Type Filters"
          >
            <Filter className="w-3.5 h-3.5" />
            <span>Filters</span>
          </button>

          {/* Sync Button */}
          <button
            onClick={handleSyncAll}
            disabled={isRefetchingGraph}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white/[0.03] hover:bg-white/[0.06] text-xs font-medium text-foreground transition-all"
            title="Sync live graph state from Neo4j"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isRefetchingGraph ? 'animate-spin text-primary' : ''}`} />
            <span>Sync</span>
          </button>

          {/* Export PNG */}
          <button
            onClick={handleExportPNG}
            className="p-2 rounded-xl bg-white/[0.03] hover:bg-white/[0.06] text-muted-foreground hover:text-foreground transition-all"
            title="Export Graph Image (PNG)"
          >
            <Download className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Floating Filter Drawer (When Toggled) */}
      {showFilters && (
        <div className="absolute top-20 right-5 z-20 bg-[#0e1017]/95 backdrop-blur-2xl border border-white/[0.08] rounded-2xl p-4 shadow-2xl w-80 text-xs space-y-3 animate-in fade-in zoom-in-95 duration-150">
          <div className="flex items-center justify-between pb-2 border-b border-white/[0.06]">
            <div className="font-semibold text-foreground flex items-center gap-1.5">
              <Filter className="w-3.5 h-3.5 text-primary" />
              <span>Entity Type Filters</span>
            </div>
            <div className="flex items-center gap-2 text-[10px]">
              <button
                onClick={handleSelectAllTypes}
                className="text-primary hover:underline font-medium"
              >
                All
              </button>
              <span className="text-muted-foreground/40">•</span>
              <button
                onClick={handleClearAllTypes}
                className="text-muted-foreground hover:text-foreground font-medium"
              >
                Clear
              </button>
            </div>
          </div>

          <div className="max-h-56 overflow-y-auto space-y-1.5 pr-1">
            {entityTypes.length === 0 ? (
              <div className="text-center py-4 text-muted-foreground/70">
                No custom entity types detected yet.
              </div>
            ) : (
              entityTypes.map((t) => {
                const lower = t.type.toLowerCase();
                const isSelected = selectedTypes.has(lower);
                const theme = getEntityColor(t.type);

                return (
                  <div
                    key={t.type}
                    onClick={() => handleToggleType(t.type)}
                    className={`flex items-center justify-between p-2 rounded-xl border cursor-pointer transition-all ${
                      isSelected
                        ? 'bg-white/[0.04] border-white/[0.08] text-foreground'
                        : 'bg-white/[0.01] border-transparent text-muted-foreground/60 opacity-60'
                    }`}
                  >
                    <div className="flex items-center gap-2">
                      <div
                        className="w-2.5 h-2.5 rounded-full"
                        style={{ backgroundColor: theme.primary }}
                      />
                      <span className="font-medium text-xs">{t.type}</span>
                    </div>

                    <div className="flex items-center gap-2">
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-white/[0.06] text-muted-foreground">
                        {t.count}
                      </span>
                      {isSelected ? (
                        <CheckSquare className="w-3.5 h-3.5 text-primary" />
                      ) : (
                        <Square className="w-3.5 h-3.5 text-muted-foreground/40" />
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      )}

      {/* Floating Canvas Navigation Toolbar */}
      <div className="absolute bottom-6 left-6 z-20 bg-[#0e1017]/85 backdrop-blur-2xl border border-white/[0.08] rounded-2xl p-1.5 shadow-2xl flex items-center gap-1 pointer-events-auto">
        <button
          onClick={handleZoomIn}
          className="p-2 rounded-xl bg-white/[0.03] hover:bg-white/[0.06] text-muted-foreground hover:text-foreground transition-all"
          title="Zoom In"
        >
          <ZoomIn className="w-4 h-4" />
        </button>

        <button
          onClick={handleZoomOut}
          className="p-2 rounded-xl bg-white/[0.03] hover:bg-white/[0.06] text-muted-foreground hover:text-foreground transition-all"
          title="Zoom Out"
        >
          <ZoomOut className="w-4 h-4" />
        </button>

        <button
          onClick={handleFitScreen}
          className="p-2 rounded-xl bg-white/[0.03] hover:bg-white/[0.06] text-muted-foreground hover:text-foreground transition-all"
          title="Fit to Screen"
        >
          <Maximize2 className="w-4 h-4" />
        </button>

        <div className="w-px h-4 bg-white/[0.08] mx-0.5" />

        <button
          onClick={handleReLayout}
          className="p-2 rounded-xl bg-white/[0.03] hover:bg-white/[0.06] text-muted-foreground hover:text-foreground transition-all"
          title="Recalculate Force Layout"
        >
          <Sparkles className="w-4 h-4 text-primary" />
        </button>
      </div>

      {/* Main Cytoscape Canvas Container */}
      <div className="flex-1 w-full h-full relative">
        <div ref={containerRef} className="w-full h-full" />

        {/* Loading Indicator */}
        {isLoadingGraph && (
          <div className="absolute inset-0 bg-[#080a10]/80 backdrop-blur-sm flex flex-col items-center justify-center gap-3 z-10">
            <RefreshCw className="w-6 h-6 text-primary animate-spin" />
            <div className="text-xs font-mono text-muted-foreground">
              Computing force-directed graph physics...
            </div>
          </div>
        )}

        {/* Empty State / Offline Diagnostic */}
        {!isLoadingGraph && cyElements.length === 0 && (
          <div className="absolute inset-0 flex flex-col items-center justify-center p-6 text-center z-10 pointer-events-none">
            <div className="max-w-md p-8 rounded-3xl bg-[#0e1017]/90 backdrop-blur-2xl border border-white/[0.08] shadow-2xl pointer-events-auto space-y-4">
              <div className="w-12 h-12 rounded-2xl bg-primary/10 border border-primary/20 flex items-center justify-center text-primary mx-auto">
                <Database className="w-6 h-6" />
              </div>

              <div>
                <h3 className="text-sm font-bold text-foreground">
                  {isLive ? 'No Graph Entities Extracted Yet' : 'Neo4j Database Offline'}
                </h3>
                <p className="text-xs text-muted-foreground/80 mt-1.5 leading-relaxed">
                  {isLive
                    ? 'Upload documents (PDF, DOCX, PPTX) in the Upload Center to automatically extract knowledge entities and build relationships.'
                    : 'Please ensure your Neo4j database is running (bolt://localhost:7687) to explore real-time knowledge graphs.'}
                </p>
              </div>

              <div className="flex items-center justify-center gap-3 pt-2">
                <button
                  onClick={handleSyncAll}
                  className="px-4 py-2 rounded-xl bg-primary text-primary-foreground text-xs font-semibold hover:bg-primary/90 transition-all flex items-center gap-1.5 shadow-lg shadow-primary/20"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  <span>Retry Sync</span>
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Node Details Right-Side Panel */}
      <NodeDetailsPanel
        details={selectedNodeDetails}
        isLoading={isLoadingDetails}
        onClose={() => {
          setSelectedNodeDetails(null);
          cyRef.current?.elements().removeClass('highlighted dimmed');
        }}
        onSelectNeighbor={(neighborId) => {
          handleCenterNode(neighborId);
        }}
        onExpandNeighbors={handleExpandNeighbors}
        onCenterNode={handleCenterNode}
        isExpanding={isExpanding}
      />
    </div>
  );
};
