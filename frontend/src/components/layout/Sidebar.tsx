import React from 'react';
import { useUIStore } from '@/stores/useUIStore';
import { WorkspaceSelect } from './WorkspaceSelect';
import { MessageSquare, Library, UploadCloud, Network, BarChart2, Settings, ChevronLeft, ChevronRight } from 'lucide-react';
import { Link, useParams } from '@tanstack/react-router';

export const Sidebar: React.FC = () => {
  const { isSidebarCollapsed, toggleSidebar } = useUIStore();
  const params = useParams({ strict: false }) as { workspaceId?: string };
  const wsId = params.workspaceId || 'ws_prod_01';

  const navItems = [
    { title: 'Workbench', icon: MessageSquare, path: `/workspace/${wsId}/chat` },
    { title: 'Documents', icon: Library, path: `/workspace/${wsId}/library` },
    { title: 'Upload Center', icon: UploadCloud, path: `/workspace/${wsId}/upload` },
    { title: 'Graph Canvas', icon: Network, path: `/workspace/${wsId}/graph` },
    { title: 'Analytics', icon: BarChart2, path: `/workspace/${wsId}/analytics` },
    { title: 'Settings', icon: Settings, path: `/workspace/${wsId}/settings` },
  ];

  return (
    <aside
      className={`h-screen bg-background/80 backdrop-blur-xl border-r border-white/[0.05] flex flex-col justify-between transition-all duration-300 z-30 shrink-0 select-none ${
        isSidebarCollapsed ? 'w-16' : 'w-64'
      }`}
    >
      <div className="flex flex-col gap-6 p-4 overflow-y-auto">
        {/* Workspace Selector */}
        {!isSidebarCollapsed ? (
          <WorkspaceSelect />
        ) : (
          <div className="w-10 h-10 mx-auto rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center text-primary font-bold text-sm shadow-sm">
            AI
          </div>
        )}

        {/* Navigation List */}
        <div className="space-y-1">
          {!isSidebarCollapsed && (
            <div className="px-3 text-[11px] font-medium text-muted-foreground/60 tracking-wider uppercase mb-3">Workspace</div>
          )}
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <Link
                key={item.path}
                to={item.path as any}
                activeProps={{
                  className: 'bg-white/[0.06] text-foreground font-medium shadow-sm',
                }}
                inactiveProps={{
                  className: 'text-muted-foreground hover:text-foreground hover:bg-white/[0.03]',
                }}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-xl text-xs transition-all duration-150 ${
                  isSidebarCollapsed ? 'justify-center px-0' : ''
                }`}
                title={isSidebarCollapsed ? item.title : undefined}
              >
                <Icon className="w-4 h-4 shrink-0 opacity-80" />
                {!isSidebarCollapsed && <span>{item.title}</span>}
              </Link>
            );
          })}
        </div>
      </div>

      {/* Footer / System Status */}
      <div className="p-4 border-t border-white/[0.05] flex flex-col gap-3">
        {!isSidebarCollapsed && (
          <div className="flex items-center justify-between px-3 py-2 rounded-xl bg-white/[0.02] text-[11px] text-muted-foreground">
            <div className="flex items-center gap-2">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.5)]" />
              <span>Neo4j Graph Ready</span>
            </div>
          </div>
        )}
        <button
          onClick={toggleSidebar}
          className="w-full flex items-center justify-center py-2 rounded-xl hover:bg-white/[0.04] text-muted-foreground hover:text-foreground transition-colors text-xs"
        >
          {isSidebarCollapsed ? <ChevronRight className="w-4 h-4" /> : <div className="flex items-center gap-2"><ChevronLeft className="w-4 h-4" /><span>Collapse Sidebar</span></div>}
        </button>
      </div>
    </aside>
  );
};
