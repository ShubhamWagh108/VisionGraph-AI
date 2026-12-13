import React from 'react';
import { Sidebar } from './Sidebar';
import { TopNav } from './TopNav';
import { CommandPalette } from './CommandPalette';
import { InspectorDrawer } from './InspectorDrawer';
import { Outlet } from '@tanstack/react-router';

export const AppShell: React.FC = () => {
  return (
    <div className="flex h-screen w-screen overflow-hidden bg-background font-sans antialiased text-foreground">
      <Sidebar />
      <div className="flex flex-col flex-1 min-w-0 h-full overflow-hidden">
        <TopNav />
        <main className="flex-1 flex min-h-0 overflow-hidden relative">
          <div className="flex-1 overflow-y-auto min-w-0 flex flex-col">
            <Outlet />
          </div>
          <InspectorDrawer />
        </main>
      </div>
      <CommandPalette />
    </div>
  );
};
