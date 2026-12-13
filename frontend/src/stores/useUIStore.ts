import { create } from 'zustand';

interface UIStore {
  isSidebarCollapsed: boolean;
  isCmdKOpen: boolean;
  toggleSidebar: () => void;
  setCmdKOpen: (open: boolean) => void;
}

export const useUIStore = create<UIStore>((set) => ({
  isSidebarCollapsed: false,
  isCmdKOpen: false,
  toggleSidebar: () => set((state) => ({ isSidebarCollapsed: !state.isSidebarCollapsed })),
  setCmdKOpen: (open) => set({ isCmdKOpen: open }),
}));
