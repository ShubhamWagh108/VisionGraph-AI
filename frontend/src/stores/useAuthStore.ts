import { create } from 'zustand';
import { type User } from '@/types/workspace';

interface AuthStore {
  token: string | null;
  user: User | null;
  isAuthenticated: boolean;
  login: (token: string, user: User) => void;
  logout: () => void;
}

export const useAuthStore = create<AuthStore>((set) => ({
  token: 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhZG1pbiIsInJvbGUiOiJhZG1pbiJ9.JpcNBCmGfxRW4wF8eO_yXR3LrRtxEIbjutv9TJ3cXUY',
  user: {
    id: 'usr_8891',
    email: 'architect@enterprise.ai',
    name: 'Principal Architect',
  },
  isAuthenticated: true,
  login: (token, user) => set({ token, user, isAuthenticated: true }),
  logout: () => set({ token: null, user: null, isAuthenticated: false }),
}));
