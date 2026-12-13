import React from 'react';

export const SkeletonCard: React.FC = () => (
  <div className="bg-white/[0.02] p-6 rounded-2xl border border-white/[0.05] animate-pulse flex items-center gap-4 shadow-sm select-none">
    <div className="w-12 h-12 rounded-xl bg-white/[0.04] shrink-0" />
    <div className="flex-1 space-y-2">
      <div className="h-3 w-24 bg-white/[0.04] rounded" />
      <div className="h-6 w-16 bg-white/[0.06] rounded" />
    </div>
  </div>
);

export const SkeletonTable: React.FC<{ rows?: number }> = ({ rows = 4 }) => (
  <div className="space-y-2.5 select-none animate-pulse">
    {Array.from({ length: rows }).map((_, i) => (
      <div key={i} className="p-4 rounded-xl bg-white/[0.02] border border-white/[0.04] flex items-center justify-between gap-4">
        <div className="flex items-center gap-3 flex-1">
          <div className="w-9 h-9 rounded-xl bg-white/[0.04] shrink-0" />
          <div className="space-y-1.5 flex-1 max-w-sm">
            <div className="h-3.5 w-3/4 bg-white/[0.06] rounded" />
            <div className="h-2.5 w-1/2 bg-white/[0.03] rounded" />
          </div>
        </div>
        <div className="w-24 h-6 bg-white/[0.04] rounded-lg hidden sm:block" />
        <div className="w-20 h-4 bg-white/[0.03] rounded" />
      </div>
    ))}
  </div>
);

export const SkeletonChat: React.FC = () => (
  <div className="space-y-6 max-w-4xl mx-auto p-6 select-none animate-pulse">
    {/* User Prompt Skeleton */}
    <div className="flex justify-end">
      <div className="w-2/3 p-4 rounded-2xl bg-primary/10 border border-primary/20 space-y-2">
        <div className="h-3.5 w-full bg-primary/20 rounded" />
        <div className="h-3.5 w-4/5 bg-primary/15 rounded" />
      </div>
    </div>

    {/* Assistant Answer Skeleton */}
    <div className="flex gap-4">
      <div className="w-8 h-8 rounded-full bg-white/[0.05] shrink-0" />
      <div className="flex-1 space-y-3 p-5 rounded-2xl bg-white/[0.02] border border-white/[0.05]">
        <div className="h-4 w-32 bg-white/[0.06] rounded mb-2" />
        <div className="h-3.5 w-full bg-white/[0.04] rounded" />
        <div className="h-3.5 w-11/12 bg-white/[0.04] rounded" />
        <div className="h-3.5 w-4/5 bg-white/[0.04] rounded" />
        
        {/* Source Cards Skeleton */}
        <div className="pt-4 grid grid-cols-2 gap-3">
          <div className="h-16 rounded-xl bg-white/[0.03] border border-white/[0.04]" />
          <div className="h-16 rounded-xl bg-white/[0.03] border border-white/[0.04]" />
        </div>
      </div>
    </div>
  </div>
);
