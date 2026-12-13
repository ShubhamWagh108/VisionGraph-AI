import React, { useState } from 'react';
import { useWorkspaceStore } from '@/stores/useWorkspaceStore';
import { ChevronDown, Plus, Check, Layers } from 'lucide-react';
import { useNavigate, useParams } from '@tanstack/react-router';

export const WorkspaceSelect: React.FC = () => {
  const { workspaces, activeWorkspaceId, setActiveWorkspaceId } = useWorkspaceStore();
  const [isOpen, setIsOpen] = useState(false);
  const navigate = useNavigate();
  const params = useParams({ strict: false }) as { workspaceId?: string };

  const currentId = params.workspaceId || activeWorkspaceId;
  const activeWorkspace = workspaces.find((w) => w.id === currentId) || workspaces[0];

  const handleSelect = (id: string) => {
    setActiveWorkspaceId(id);
    setIsOpen(false);
    navigate({ to: `/workspace/${id}/chat` as any });
  };

  return (
    <div className="relative">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="w-full flex items-center justify-between p-2.5 rounded-xl bg-white/[0.03] hover:bg-white/[0.06] border border-white/[0.05] transition-all text-left group shadow-sm"
      >
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-7 h-7 rounded-lg bg-primary/15 border border-primary/20 flex items-center justify-center text-primary font-bold text-xs shrink-0 group-hover:scale-105 transition-transform">
            <Layers className="w-3.5 h-3.5" />
          </div>
          <div className="min-w-0">
            <div className="text-xs font-semibold text-foreground truncate tracking-tight">{activeWorkspace.name}</div>
            <div className="text-[10px] text-muted-foreground/80 font-mono tracking-wide uppercase">{activeWorkspace.role}</div>
          </div>
        </div>
        <ChevronDown className={`w-4 h-4 text-muted-foreground transition-transform shrink-0 ${isOpen ? 'rotate-180' : ''}`} />
      </button>

      {isOpen && (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setIsOpen(false)} />
          <div className="absolute top-full left-0 right-0 mt-2 z-50 bg-[#0e1017] border border-white/[0.08] rounded-xl shadow-2xl overflow-hidden py-1.5 backdrop-blur-2xl animate-in fade-in zoom-in-95 duration-150">
            <div className="px-3 py-1.5 text-[10px] font-mono text-muted-foreground/70 uppercase tracking-wider">Workspaces</div>
            {workspaces.map((ws) => (
              <button
                key={ws.id}
                onClick={() => handleSelect(ws.id)}
                className="w-full flex items-center justify-between px-3 py-2 text-xs hover:bg-white/[0.05] transition-colors text-left"
              >
                <div className="truncate pr-2">
                  <div className="font-medium text-foreground">{ws.name}</div>
                  <div className="text-[10px] text-muted-foreground/70 font-mono">{ws.documentCount} docs • {ws.entityCount} entities</div>
                </div>
                {ws.id === currentId && <Check className="w-3.5 h-3.5 text-primary shrink-0" />}
              </button>
            ))}
            <div className="border-t border-white/[0.06] mt-1 pt-1">
              <button
                onClick={() => setIsOpen(false)}
                className="w-full flex items-center gap-2 px-3 py-2 text-xs text-primary font-medium hover:bg-primary/10 transition-colors"
              >
                <Plus className="w-3.5 h-3.5" />
                <span>New Workspace</span>
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
