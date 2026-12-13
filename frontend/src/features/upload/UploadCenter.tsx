import React, { useState, useRef } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { IngestionService, type IngestionJob } from '@/services/ingestion.service';
import { UploadCloud, RefreshCw, Terminal, X, Play, CheckCircle2, Loader2, Circle, ArrowRight } from 'lucide-react';

const PIPELINE_STEPS = [
  'Uploading',
  'Parsing',
  'Chunking',
  'Embedding',
  'Vector Indexing',
  'Knowledge Graph Extraction',
  'Completed'
];

export const UploadCenter: React.FC = () => {
  const [selectedLogsJobId, setSelectedLogsJobId] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();

  const { data: jobs = [], refetch, isRefetching } = useQuery({
    queryKey: ['ingestionJobs'],
    queryFn: IngestionService.getJobs,
    refetchInterval: 2000,
  });

  const uploadMutation = useMutation({
    mutationFn: (files: File[]) => IngestionService.uploadFiles(files),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['ingestionJobs'] });
      setUploading(false);
    },
    onError: (err) => {
      console.error('Upload error:', err);
      setUploading(false);
    }
  });

  const selectedJob = jobs.find((j: IngestionJob) => j.id === selectedLogsJobId);

  const handleFilesSelected = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setUploading(true);
    const fileArray = Array.from(files);
    uploadMutation.mutate(fileArray);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    handleFilesSelected(e.dataTransfer.files);
  };

  const getStepStatus = (job: IngestionJob, stepIdx: number) => {
    const isDone = job.status === 'COMPLETED' || job.status === 'ENRICHED' || job.progress === 100;
    if (isDone) return 'completed';
    if (job.status === 'FAILED') return stepIdx === 0 ? 'completed' : 'failed';

    const thresholds = [10, 25, 40, 55, 70, 85, 100];
    const p = job.progress || 50;

    if (p >= thresholds[stepIdx]) return 'completed';
    if (stepIdx > 0 && p >= thresholds[stepIdx - 1] && p < thresholds[stepIdx]) return 'active';
    if (stepIdx === 0 && p < thresholds[0]) return 'active';
    return 'pending';
  };

  return (
    <div className="p-10 max-w-6xl mx-auto w-full space-y-10 select-none">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-foreground">Upload Center</h1>
          <p className="text-xs text-muted-foreground/80 mt-1">Non-blocking multimodal document ingestion with progressive Knowledge Graph enrichment.</p>
        </div>
        <button
          onClick={() => refetch()}
          disabled={isRefetching}
          className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white/[0.03] hover:bg-white/[0.06] border border-white/[0.05] text-xs font-medium transition-all shadow-sm"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isRefetching ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </button>
      </div>

      <input
        type="file"
        multiple
        ref={fileInputRef}
        onChange={(e) => handleFilesSelected(e.target.files)}
        className="hidden"
      />

      {/* Drag & Drop Zone */}
      <div
        onDragOver={(e) => e.preventDefault()}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={`border border-dashed border-white/[0.1] hover:border-primary/50 bg-white/[0.01] hover:bg-white/[0.03] rounded-2xl p-14 text-center cursor-pointer transition-all duration-300 group shadow-sm ${uploading ? 'opacity-50 pointer-events-none' : ''}`}
      >
        <div className="w-12 h-12 rounded-2xl bg-white/[0.04] border border-white/[0.06] flex items-center justify-center text-primary mx-auto mb-4 group-hover:scale-105 transition-transform shadow-sm">
          <UploadCloud className="w-5 h-5 opacity-90" />
        </div>
        <div className="text-sm font-medium text-foreground tracking-tight">
          {uploading ? 'Dispatching to FastAPI queue...' : 'Drag and drop documents, tables, or images'}
        </div>
        <p className="text-xs text-muted-foreground/70 mt-1.5">Docling layout extraction will process tables and structural elements asynchronously.</p>
        <div className="mt-6 inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/[0.03] border border-white/[0.05] text-[10px] font-mono text-muted-foreground/80">
          500MB max per batch • Instant API return
        </div>
      </div>

      {/* Job Monitor Table / Rows */}
      <div className="space-y-6">
        <div className="flex items-center justify-between px-2 text-xs font-semibold text-foreground tracking-tight">
          <span>Active Ingestion Pipeline ({jobs.length})</span>
          <span className="text-[10px] font-mono text-muted-foreground/60">Live RQ polling</span>
        </div>

        <div className="space-y-4">
          {jobs.map((job: IngestionJob) => (
            <div
              key={job.id}
              className="p-6 rounded-2xl bg-white/[0.02] hover:bg-white/[0.03] border border-white/[0.05] transition-all space-y-6 shadow-sm"
            >
              {/* Job Header */}
              <div className="flex items-center justify-between gap-4">
                <div className="flex items-center gap-3 min-w-0 flex-1">
                  <span className={`w-2.5 h-2.5 rounded-full shrink-0 ${
                    (job.status === 'COMPLETED' || job.status === 'ENRICHED') ? 'bg-emerald-500 shadow-[0_0_10px_rgba(16,185,129,0.6)]' :
                    job.status === 'FAILED' ? 'bg-destructive shadow-[0_0_10px_rgba(239,68,68,0.6)]' :
                    'bg-amber-400 animate-pulse shadow-[0_0_10px_rgba(251,191,36,0.6)]'
                  }`} />
                  <div className="min-w-0">
                    <div className="text-sm font-semibold text-foreground truncate tracking-tight">{job.filename}</div>
                    <div className="text-[10px] font-mono text-muted-foreground/70 mt-0.5">{job.modality} • Started {job.startedAt}</div>
                  </div>
                </div>

                <div className="flex items-center gap-6 shrink-0">
                  <div className="w-36 hidden md:flex items-center gap-3">
                    <div className="flex-1 h-2 rounded-full bg-white/[0.05] overflow-hidden p-0.5">
                      <div className="h-full rounded-full bg-gradient-to-r from-primary to-emerald-400 transition-all duration-500 shadow-sm" style={{ width: `${job.progress}%` }} />
                    </div>
                    <span className="font-mono text-xs font-semibold text-foreground w-9 text-right">{job.progress}%</span>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => setSelectedLogsJobId(job.id)}
                      className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white/[0.03] hover:bg-white/[0.06] border border-white/[0.05] text-foreground transition-all font-mono text-xs shadow-sm"
                    >
                      <Terminal className="w-3.5 h-3.5 text-primary opacity-80" />
                      <span>Console Logs</span>
                    </button>
                    {job.status === 'FAILED' && (
                      <button
                        onClick={() => refetch()}
                        className="p-1.5 rounded-xl bg-primary/15 text-primary hover:bg-primary/25"
                        title="Retry"
                      >
                        <Play className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                </div>
              </div>

              {/* 7-Step Pipeline Stepper */}
              <div className="pt-4 border-t border-white/[0.04] overflow-x-auto pb-2">
                <div className="flex items-center justify-between min-w-[640px] gap-2">
                  {PIPELINE_STEPS.map((stepName, idx) => {
                    const status = getStepStatus(job, idx);
                    const isLast = idx === PIPELINE_STEPS.length - 1;

                    return (
                      <React.Fragment key={stepName}>
                        <div className="flex flex-col items-center gap-2 relative group flex-1">
                          <div className={`w-8 h-8 rounded-full flex items-center justify-center transition-all duration-300 ${
                            status === 'completed' ? 'bg-emerald-500/15 border-2 border-emerald-500/60 text-emerald-400 shadow-[0_0_12px_rgba(16,185,129,0.25)]' :
                            status === 'active' ? 'bg-primary/15 border-2 border-primary text-primary animate-pulse shadow-[0_0_12px_rgba(59,130,246,0.3)] scale-110' :
                            status === 'failed' ? 'bg-destructive/15 border-2 border-destructive text-destructive' :
                            'bg-white/[0.02] border border-white/[0.08] text-muted-foreground/40'
                          }`}>
                            {status === 'completed' ? (
                              <CheckCircle2 className="w-4 h-4" />
                            ) : status === 'active' ? (
                              <Loader2 className="w-4 h-4 animate-spin" />
                            ) : (
                              <Circle className="w-3.5 h-3.5 fill-current opacity-30" />
                            )}
                          </div>
                          <span className={`text-[10px] font-mono text-center tracking-tight transition-colors ${
                            status === 'completed' ? 'text-emerald-400 font-semibold' :
                            status === 'active' ? 'text-primary font-bold' :
                            'text-muted-foreground/50'
                          }`}>
                            {stepName}
                          </span>
                        </div>
                        {!isLast && (
                          <div className="flex items-center justify-center px-1 text-muted-foreground/30 -mt-5">
                            <ArrowRight className="w-3.5 h-3.5" />
                          </div>
                        )}
                      </React.Fragment>
                    );
                  })}
                </div>
              </div>
            </div>
          ))}

          {jobs.length === 0 && (
            <div className="p-12 text-center rounded-2xl bg-white/[0.01] border border-white/[0.03] text-xs text-muted-foreground/60 font-mono">
              Queue empty. Upload documents above to trigger the 7-step multimodal ingestion pipeline.
            </div>
          )}
        </div>
      </div>

      {/* Terminal Logs Drawer Overlay */}
      {selectedJob && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-md p-6 animate-in fade-in duration-150">
          <div className="w-full max-w-3xl bg-[#0e1017] border border-white/[0.08] rounded-2xl shadow-2xl overflow-hidden flex flex-col max-h-[80vh]">
            <div className="p-4 border-b border-white/[0.06] bg-white/[0.02] flex items-center justify-between font-mono text-xs">
              <div className="flex items-center gap-2">
                <Terminal className="w-4 h-4 text-primary opacity-80" />
                <span className="font-medium text-foreground">Console Logs: {selectedJob.filename}</span>
              </div>
              <button onClick={() => setSelectedLogsJobId(null)} className="p-1.5 hover:bg-white/[0.05] rounded-lg transition-colors">
                <X className="w-4 h-4 text-muted-foreground hover:text-foreground" />
              </button>
            </div>
            <div className="p-6 bg-black/40 font-mono text-xs text-muted-foreground/80 overflow-y-auto space-y-2 flex-1 leading-relaxed">
              {selectedJob.logs?.map((log: string, i: number) => (
                <div key={i} className="text-foreground/90">
                  {log}
                </div>
              ))}
              <div className="animate-pulse text-primary mt-4">&gt; Worker listening...</div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
