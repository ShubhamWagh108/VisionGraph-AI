import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { AnalyticsService } from '@/services/analytics.service';
import ReactECharts from 'echarts-for-react';
import { Activity, Database, FileText, Share2, Zap, Clock, Server, Cpu, Layers, HardDrive, RefreshCw, CheckCircle2 } from 'lucide-react';
import { SkeletonCard } from '@/components/common/SkeletonLoaders';

export const AnalyticsDashboard: React.FC = React.memo(() => {
  const [activeTab, setActiveTab] = useState<'observability' | 'benchmarks'>('observability');

  const { data: metrics, isLoading: metricsLoading, refetch: refetchMetrics } = useQuery({
    queryKey: ['analyticsMetrics'],
    queryFn: AnalyticsService.getMetrics,
  });

  const { data: obs, isLoading: obsLoading, refetch: refetchObs, isRefetching } = useQuery({
    queryKey: ['analyticsObservability'],
    queryFn: AnalyticsService.getObservability,
    refetchInterval: 3000,
  });

  const handleRefresh = () => {
    refetchMetrics();
    refetchObs();
  };

  if (metricsLoading || obsLoading || !metrics || !obs) {
    return (
      <div className="p-10 max-w-7xl mx-auto w-full space-y-8 select-none">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <SkeletonCard /><SkeletonCard /><SkeletonCard /><SkeletonCard />
        </div>
      </div>
    );
  }

  const queriesChartOption = {
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis' },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '10%', containLabel: true },
    xAxis: {
      type: 'category',
      data: metrics.queriesPerDay.map(d => d.date),
      axisLine: { lineStyle: { color: 'rgba(255, 255, 255, 0.1)' } },
      axisLabel: { color: '#64748b', fontSize: 11, fontFamily: 'monospace' },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: 'rgba(255, 255, 255, 0.04)' } },
      axisLabel: { color: '#64748b', fontSize: 11, fontFamily: 'monospace' },
    },
    series: [
      {
        data: metrics.queriesPerDay.map(d => d.count),
        type: 'line',
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 3, color: '#3b82f6' },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: 'rgba(59, 130, 246, 0.3)' },
              { offset: 1, color: 'rgba(59, 130, 246, 0.0)' },
            ],
          },
        },
      },
    ],
  };

  const latencyChartOption = {
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '5%', containLabel: true },
    xAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: 'rgba(255, 255, 255, 0.04)' } },
      axisLabel: { color: '#64748b', fontSize: 11, fontFamily: 'monospace' },
    },
    yAxis: {
      type: 'category',
      data: metrics.latencyBreakdown.map(l => l.name),
      axisLine: { lineStyle: { color: 'rgba(255, 255, 255, 0.1)' } },
      axisLabel: { color: '#cbd5e1', fontSize: 11, fontFamily: 'monospace' },
    },
    series: [
      {
        name: 'Latency (ms)',
        type: 'bar',
        barWidth: 16,
        data: metrics.latencyBreakdown.map(l => l.ms),
        itemStyle: {
          borderRadius: [0, 6, 6, 0],
          color: '#6366f1',
        },
      },
    ],
  };

  return (
    <div className="p-10 max-w-7xl mx-auto w-full space-y-8 select-none">
      {/* Header & Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-foreground">Observability & System Health</h1>
          <p className="text-xs text-muted-foreground/80 mt-1">Live background polling of Neo4j vector stores, Redis queues, and BGE-M3 retrieval engines.</p>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex rounded-xl bg-white/[0.02] border border-white/[0.05] p-1 text-xs font-medium">
            <button
              onClick={() => setActiveTab('observability')}
              className={`px-3.5 py-1.5 rounded-lg transition-all ${
                activeTab === 'observability' ? 'bg-primary text-primary-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
              }`}
            >
              System Observability
            </button>
            <button
              onClick={() => setActiveTab('benchmarks')}
              className={`px-3.5 py-1.5 rounded-lg transition-all ${
                activeTab === 'benchmarks' ? 'bg-primary text-primary-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
              }`}
            >
              RAG Benchmarks
            </button>
          </div>

          <button
            onClick={handleRefresh}
            disabled={isRefetching}
            className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white/[0.03] hover:bg-white/[0.06] border border-white/[0.05] text-xs font-medium transition-all shadow-sm shrink-0"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isRefetching ? 'animate-spin' : ''}`} />
            <span className="hidden md:inline">Refresh</span>
          </button>
        </div>
      </div>

      {activeTab === 'observability' ? (
        <div className="space-y-8 animate-in fade-in duration-200">
          {/* Section 1: Core Service Health */}
          <div>
            <div className="text-xs font-semibold text-foreground tracking-tight mb-4 flex items-center gap-2">
              <Server className="w-3.5 h-3.5 text-primary" />
              <span>Core Backend Infrastructure Health</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {/* Neo4j */}
              <div className="p-5 rounded-2xl bg-white/[0.02] border border-white/[0.05] flex items-center justify-between shadow-sm">
                <div className="flex items-center gap-3.5">
                  <div className="p-2.5 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400">
                    <Database className="w-5 h-5" />
                  </div>
                  <div>
                    <div className="text-xs font-semibold text-foreground">Neo4j Graph DB</div>
                    <div className="text-[10px] font-mono text-muted-foreground/70">Vector & Triple Store</div>
                  </div>
                </div>
                <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 font-mono text-[10px] font-semibold">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                  <span>{obs.neo4jHealth}</span>
                </div>
              </div>

              {/* Redis */}
              <div className="p-5 rounded-2xl bg-white/[0.02] border border-white/[0.05] flex items-center justify-between shadow-sm">
                <div className="flex items-center gap-3.5">
                  <div className="p-2.5 rounded-xl bg-red-500/10 border border-red-500/20 text-red-400">
                    <Layers className="w-5 h-5" />
                  </div>
                  <div>
                    <div className="text-xs font-semibold text-foreground">Redis RQ Broker</div>
                    <div className="text-[10px] font-mono text-muted-foreground/70">Asynchronous Queue</div>
                  </div>
                </div>
                <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 font-mono text-[10px] font-semibold">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                  <span>{obs.redisHealth}</span>
                </div>
              </div>

              {/* Ollama */}
              <div className="p-5 rounded-2xl bg-white/[0.02] border border-white/[0.05] flex items-center justify-between shadow-sm">
                <div className="flex items-center gap-3.5">
                  <div className="p-2.5 rounded-xl bg-purple-500/10 border border-purple-500/20 text-purple-400">
                    <Cpu className="w-5 h-5" />
                  </div>
                  <div>
                    <div className="text-xs font-semibold text-foreground">Ollama Runtime</div>
                    <div className="text-[10px] font-mono text-muted-foreground/70">Llama 3.1 & Vision</div>
                  </div>
                </div>
                <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 font-mono text-[10px] font-semibold">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                  <span>{obs.ollamaHealth}</span>
                </div>
              </div>

              {/* Workers */}
              <div className="p-5 rounded-2xl bg-white/[0.02] border border-white/[0.05] flex items-center justify-between shadow-sm">
                <div className="flex items-center gap-3.5">
                  <div className="p-2.5 rounded-xl bg-blue-500/10 border border-blue-500/20 text-blue-400">
                    <HardDrive className="w-5 h-5" />
                  </div>
                  <div>
                    <div className="text-xs font-semibold text-foreground">Worker Status</div>
                    <div className="text-[10px] font-mono text-muted-foreground/70">Docling Layout Engine</div>
                  </div>
                </div>
                <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-mono text-[10px] font-semibold">
                  <CheckCircle2 className="w-3 h-3" />
                  <span>{obs.workerStatus}</span>
                </div>
              </div>
            </div>
          </div>

          {/* Section 2: Real-Time Pipeline Telemetry */}
          <div>
            <div className="text-xs font-semibold text-foreground tracking-tight mb-4 flex items-center gap-2">
              <Activity className="w-3.5 h-3.5 text-primary" />
              <span>Live Ingestion & Retrieval Telemetry</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
              {/* Queue Size */}
              <div className="p-6 rounded-2xl bg-white/[0.02] border border-white/[0.05] space-y-2 shadow-sm">
                <div className="text-xs font-medium text-muted-foreground">Redis Queue Size</div>
                <div className="text-3xl font-bold font-mono text-foreground tracking-tight">{obs.queueSize} <span className="text-xs font-sans font-normal text-muted-foreground">pending jobs</span></div>
                <div className="text-[11px] text-muted-foreground/70 font-mono">Instant non-blocking FastAPI dispatch</div>
              </div>

              {/* Active Jobs */}
              <div className="p-6 rounded-2xl bg-white/[0.02] border border-white/[0.05] space-y-2 shadow-sm">
                <div className="text-xs font-medium text-muted-foreground">Active Processing Jobs</div>
                <div className="text-3xl font-bold font-mono text-primary tracking-tight">{obs.activeJobs} <span className="text-xs font-sans font-normal text-muted-foreground">executing</span></div>
                <div className="text-[11px] text-muted-foreground/70 font-mono">Multimodal chunking & embedding</div>
              </div>

              {/* Cache Hit Rate */}
              <div className="p-6 rounded-2xl bg-white/[0.02] border border-white/[0.05] space-y-2 shadow-sm">
                <div className="text-xs font-medium text-muted-foreground">wRRF Fusion Cache Hit Rate</div>
                <div className="text-3xl font-bold font-mono text-emerald-400 tracking-tight">{obs.cacheHitRate}%</div>
                <div className="text-[11px] text-muted-foreground/70 font-mono">Sub-10ms semantic cache lookups</div>
              </div>

              {/* Upload Latency */}
              <div className="p-6 rounded-2xl bg-white/[0.02] border border-white/[0.05] space-y-2 shadow-sm">
                <div className="text-xs font-medium text-muted-foreground">Avg Upload Response Latency</div>
                <div className="text-3xl font-bold font-mono text-foreground tracking-tight">{obs.uploadLatencyMs} <span className="text-sm font-normal text-muted-foreground">ms</span></div>
                <div className="text-[11px] text-muted-foreground/70 font-mono">Multipart buffering & validation</div>
              </div>

              {/* Retrieval Latency */}
              <div className="p-6 rounded-2xl bg-white/[0.02] border border-white/[0.05] space-y-2 shadow-sm">
                <div className="text-xs font-medium text-muted-foreground">Avg Hybrid Retrieval Latency</div>
                <div className="text-3xl font-bold font-mono text-foreground tracking-tight">{obs.retrievalLatencyMs} <span className="text-sm font-normal text-muted-foreground">ms</span></div>
                <div className="text-[11px] text-muted-foreground/70 font-mono">BGE-M3 dense + BM25 + KG fusion</div>
              </div>

              {/* Graph Extraction Progress */}
              <div className="p-6 rounded-2xl bg-white/[0.02] border border-white/[0.05] space-y-3 shadow-sm flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between text-xs font-medium text-muted-foreground mb-1">
                    <span>KG Extraction Progress</span>
                    <span className="font-mono text-foreground">{obs.graphExtractionProgress}%</span>
                  </div>
                  <div className="h-2.5 w-full rounded-full bg-white/[0.05] overflow-hidden p-0.5">
                    <div className="h-full rounded-full bg-gradient-to-r from-primary to-emerald-400 transition-all duration-500" style={{ width: `${obs.graphExtractionProgress}%` }} />
                  </div>
                </div>
                <div className="text-[11px] text-muted-foreground/70 font-mono">Entity triples linked to vector space</div>
              </div>
            </div>
          </div>
        </div>
      ) : (
        /* Benchmarks Tab */
        <div className="space-y-8 animate-in fade-in duration-200">
          {/* KPI Cards Row */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white/[0.02] p-6 rounded-2xl border border-white/[0.05] flex items-center gap-4 shadow-sm">
              <div className="w-12 h-12 rounded-xl bg-blue-500/10 border border-blue-500/20 flex items-center justify-center text-blue-400 shrink-0">
                <FileText className="w-5 h-5 opacity-90" />
              </div>
              <div>
                <div className="text-xs font-medium text-muted-foreground/80">Total Documents</div>
                <div className="text-2xl font-bold font-mono text-foreground tracking-tight mt-0.5">{metrics.totalDocuments}</div>
              </div>
            </div>

            <div className="bg-white/[0.02] p-6 rounded-2xl border border-white/[0.05] flex items-center gap-4 shadow-sm">
              <div className="w-12 h-12 rounded-xl bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-400 shrink-0">
                <Database className="w-5 h-5 opacity-90" />
              </div>
              <div>
                <div className="text-xs font-medium text-muted-foreground/80">Vector Chunks</div>
                <div className="text-2xl font-bold font-mono text-foreground tracking-tight mt-0.5">{metrics.totalChunks.toLocaleString()}</div>
              </div>
            </div>

            <div className="bg-white/[0.02] p-6 rounded-2xl border border-white/[0.05] flex items-center gap-4 shadow-sm">
              <div className="w-12 h-12 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400 shrink-0">
                <Share2 className="w-5 h-5 opacity-90" />
              </div>
              <div>
                <div className="text-xs font-medium text-muted-foreground/80">KG Entities & Rels</div>
                <div className="text-2xl font-bold font-mono text-foreground tracking-tight mt-0.5">{(metrics.totalEntities + metrics.totalRelationships).toLocaleString()}</div>
              </div>
            </div>

            <div className="bg-white/[0.02] p-6 rounded-2xl border border-white/[0.05] flex items-center gap-4 shadow-sm">
              <div className="w-12 h-12 rounded-xl bg-amber-500/10 border border-amber-500/20 flex items-center justify-center text-amber-400 shrink-0">
                <Zap className="w-5 h-5 opacity-90" />
              </div>
              <div>
                <div className="text-xs font-medium text-muted-foreground/80">Cache Hit Rate</div>
                <div className="text-2xl font-bold font-mono text-foreground tracking-tight mt-0.5">{obs.cacheHitRate}%</div>
              </div>
            </div>
          </div>

          {/* Charts Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white/[0.02] p-6 rounded-2xl border border-white/[0.05] shadow-sm">
              <div className="flex items-center justify-between mb-6">
                <span className="text-xs font-semibold text-foreground tracking-tight">Queries per Day (7-Day Trend)</span>
                <Activity className="w-4 h-4 text-primary opacity-80" />
              </div>
              <ReactECharts option={queriesChartOption} style={{ height: '280px' }} />
            </div>

            <div className="bg-white/[0.02] p-6 rounded-2xl border border-white/[0.05] shadow-sm">
              <div className="flex items-center justify-between mb-6">
                <span className="text-xs font-semibold text-foreground tracking-tight">Sub-300ms SLA Latency Breakdown</span>
                <Clock className="w-4 h-4 text-purple-400 opacity-80" />
              </div>
              <ReactECharts option={latencyChartOption} style={{ height: '280px' }} />
            </div>
          </div>
        </div>
      )}
    </div>
  );
});
