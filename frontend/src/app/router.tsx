import React, { Suspense, lazy } from 'react';
import { createRootRoute, createRoute, createRouter, Navigate } from '@tanstack/react-router';
import { AppShell } from '@/components/layout/AppShell';
import { SkeletonChat, SkeletonTable, SkeletonCard } from '@/components/common/SkeletonLoaders';

// Lazy Loaded Code-Split Feature Components
const KnowledgeWorkbench = lazy(() => import('@/features/chat/KnowledgeWorkbench').then(m => ({ default: m.KnowledgeWorkbench })));
const DocumentLibrary = lazy(() => import('@/features/library/DocumentLibrary').then(m => ({ default: m.DocumentLibrary })));
const UploadCenter = lazy(() => import('@/features/upload/UploadCenter').then(m => ({ default: m.UploadCenter })));
const GraphExplorer = lazy(() => import('@/features/graph/GraphExplorer').then(m => ({ default: m.GraphExplorer })));
const AnalyticsDashboard = lazy(() => import('@/features/analytics/AnalyticsDashboard').then(m => ({ default: m.AnalyticsDashboard })));
const SettingsPage = lazy(() => import('@/features/settings/SettingsPage').then(m => ({ default: m.SettingsPage })));

// Root Route
const rootRoute = createRootRoute({
  component: () => <AppShell />,
});

// Index Redirect
const indexRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/',
  component: () => <Navigate to="/workspace/$workspaceId/chat" params={{ workspaceId: 'ws_prod_01' }} />,
});

// Workspace Layout Route
const workspaceRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/workspace/$workspaceId',
});

// Workspace Chat Index
const chatRoute = createRoute({
  getParentRoute: () => workspaceRoute,
  path: '/chat',
  component: () => (
    <Suspense fallback={<SkeletonChat />}>
      <KnowledgeWorkbench />
    </Suspense>
  ),
});

// Workspace Chat Thread
const threadRoute = createRoute({
  getParentRoute: () => workspaceRoute,
  path: '/chat/$threadId',
  component: () => (
    <Suspense fallback={<SkeletonChat />}>
      <KnowledgeWorkbench />
    </Suspense>
  ),
});

// Document Library Route
const libraryRoute = createRoute({
  getParentRoute: () => workspaceRoute,
  path: '/library',
  component: () => (
    <Suspense fallback={<div className="p-10 max-w-6xl mx-auto space-y-6"><SkeletonTable rows={6} /></div>}>
      <DocumentLibrary />
    </Suspense>
  ),
});

// Upload Center Route
const uploadRoute = createRoute({
  getParentRoute: () => workspaceRoute,
  path: '/upload',
  component: () => (
    <Suspense fallback={<div className="p-10 max-w-6xl mx-auto space-y-6"><SkeletonTable rows={4} /></div>}>
      <UploadCenter />
    </Suspense>
  ),
});

// Graph Explorer Route
const graphRoute = createRoute({
  getParentRoute: () => workspaceRoute,
  path: '/graph',
  component: () => (
    <Suspense fallback={<div className="h-[calc(100vh-3.5rem)] w-full flex items-center justify-center bg-background"><div className="animate-pulse text-xs font-mono text-muted-foreground">Loading Knowledge Graph Canvas...</div></div>}>
      <GraphExplorer />
    </Suspense>
  ),
});

// Analytics Route
const analyticsRoute = createRoute({
  getParentRoute: () => workspaceRoute,
  path: '/analytics',
  component: () => (
    <Suspense fallback={<div className="p-10 max-w-6xl mx-auto space-y-6"><div className="grid grid-cols-4 gap-4"><SkeletonCard /><SkeletonCard /><SkeletonCard /><SkeletonCard /></div></div>}>
      <AnalyticsDashboard />
    </Suspense>
  ),
});

// Settings Route
const settingsRoute = createRoute({
  getParentRoute: () => workspaceRoute,
  path: '/settings',
  component: () => (
    <Suspense fallback={<div className="p-10 max-w-4xl mx-auto space-y-6"><SkeletonCard /></div>}>
      <SettingsPage />
    </Suspense>
  ),
});

const routeTree = rootRoute.addChildren([
  indexRoute,
  workspaceRoute.addChildren([
    chatRoute,
    threadRoute,
    libraryRoute,
    uploadRoute,
    graphRoute,
    analyticsRoute,
    settingsRoute,
  ]),
]);

export const router = createRouter({ routeTree });

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router;
  }
}
