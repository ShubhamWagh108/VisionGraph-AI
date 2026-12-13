import React from 'react';
import { useUIStore } from '@/stores/useUIStore';
import { useAuthStore } from '@/stores/useAuthStore';
import { Search, Sparkles, User as UserIcon, LogOut } from 'lucide-react';

export const TopNav: React.FC = () => {
  const { setCmdKOpen } = useUIStore();
  const { user, logout } = useAuthStore();

  return (
    <header className="h-14 border-b border-white/[0.04] bg-background/60 backdrop-blur-xl px-6 flex items-center justify-between shrink-0 z-20 select-none">
      <div className="flex items-center gap-4 flex-1">
        {/* Cmd+K Search Trigger */}
        <button
          onClick={() => setCmdKOpen(true)}
          className="w-full max-w-md flex items-center justify-between px-3.5 py-1.5 rounded-xl bg-white/[0.03] hover:bg-white/[0.06] border border-white/[0.05] text-muted-foreground hover:text-foreground transition-all text-xs text-left group shadow-sm"
        >
          <div className="flex items-center gap-2.5">
            <Search className="w-3.5 h-3.5 group-hover:text-primary transition-colors opacity-70" />
            <span>Search documents, entities, or commands...</span>
          </div>
          <kbd className="px-1.5 py-0.5 text-[10px] font-mono bg-white/[0.04] border border-white/[0.06] rounded text-muted-foreground/80">⌘K</kbd>
        </button>
      </div>

      <div className="flex items-center gap-4">
        {/* Enterprise RAG Badge */}
        <div className="hidden sm:flex items-center gap-2 px-3 py-1 rounded-full bg-white/[0.03] border border-white/[0.05] text-muted-foreground text-[11px] font-mono">
          <Sparkles className="w-3.5 h-3.5 text-primary animate-pulse" />
          <span>wRRF Fusion Active</span>
        </div>

        {/* User Profile / Logout */}
        <div className="flex items-center gap-2 pl-3 border-l border-white/[0.06]">
          <div className="w-7 h-7 rounded-full bg-white/[0.08] border border-white/[0.1] flex items-center justify-center text-xs font-semibold text-foreground shadow-sm">
            {user?.name?.charAt(0) || <UserIcon className="w-3.5 h-3.5 opacity-80" />}
          </div>
          <button
            onClick={logout}
            title="Log Out"
            className="p-1.5 rounded-lg hover:bg-destructive/15 text-muted-foreground hover:text-destructive transition-colors"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </header>
  );
};
