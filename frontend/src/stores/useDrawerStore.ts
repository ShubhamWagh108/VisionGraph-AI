import { create } from 'zustand';
import { type ModalityType, type SourceItem } from '@/types/multimodal';

interface DrawerStore {
  isOpen: boolean;
  selectedSource: SourceItem | null;
  openDrawer: (source: SourceItem) => void;
  closeDrawer: () => void;
}

export const useDrawerStore = create<DrawerStore>((set) => ({
  isOpen: false,
  selectedSource: null,
  openDrawer: (source) => set({ isOpen: true, selectedSource: source }),
  closeDrawer: () => set({ isOpen: false, selectedSource: null }),
}));
