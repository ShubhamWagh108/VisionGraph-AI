export interface EntityColorTheme {
  primary: string;
  border: string;
  bg: string;
  glow: string;
  textColor: string;
}

const COLOR_MAP: Record<string, EntityColorTheme> = {
  person: {
    primary: '#38bdf8',
    border: '#0284c7',
    bg: 'rgba(56, 189, 248, 0.18)',
    glow: 'rgba(56, 189, 248, 0.4)',
    textColor: '#e0f2fe',
  },
  organization: {
    primary: '#818cf8',
    border: '#6366f1',
    bg: 'rgba(129, 140, 248, 0.18)',
    glow: 'rgba(129, 140, 248, 0.4)',
    textColor: '#e0e7ff',
  },
  company: {
    primary: '#818cf8',
    border: '#6366f1',
    bg: 'rgba(129, 140, 248, 0.18)',
    glow: 'rgba(129, 140, 248, 0.4)',
    textColor: '#e0e7ff',
  },
  location: {
    primary: '#34d399',
    border: '#10b981',
    bg: 'rgba(52, 211, 153, 0.18)',
    glow: 'rgba(52, 211, 153, 0.4)',
    textColor: '#d1fae5',
  },
  place: {
    primary: '#34d399',
    border: '#10b981',
    bg: 'rgba(52, 211, 153, 0.18)',
    glow: 'rgba(52, 211, 153, 0.4)',
    textColor: '#d1fae5',
  },
  concept: {
    primary: '#f472b6',
    border: '#ec4899',
    bg: 'rgba(244, 114, 182, 0.18)',
    glow: 'rgba(244, 114, 182, 0.4)',
    textColor: '#fce7f3',
  },
  technology: {
    primary: '#fbbf24',
    border: '#f59e0b',
    bg: 'rgba(251, 191, 36, 0.18)',
    glow: 'rgba(251, 191, 36, 0.4)',
    textColor: '#fef3c7',
  },
  tech: {
    primary: '#fbbf24',
    border: '#f59e0b',
    bg: 'rgba(251, 191, 36, 0.18)',
    glow: 'rgba(251, 191, 36, 0.4)',
    textColor: '#fef3c7',
  },
  tool: {
    primary: '#fbbf24',
    border: '#f59e0b',
    bg: 'rgba(251, 191, 36, 0.18)',
    glow: 'rgba(251, 191, 36, 0.4)',
    textColor: '#fef3c7',
  },
  event: {
    primary: '#f87171',
    border: '#ef4444',
    bg: 'rgba(248, 113, 113, 0.18)',
    glow: 'rgba(248, 113, 113, 0.4)',
    textColor: '#fee2e2',
  },
  document: {
    primary: '#3b82f6',
    border: '#2563eb',
    bg: 'rgba(59, 130, 246, 0.22)',
    glow: 'rgba(59, 130, 246, 0.4)',
    textColor: '#dbeafe',
  },
  documentchunk: {
    primary: '#14b8a6',
    border: '#0d9488',
    bg: 'rgba(20, 184, 166, 0.22)',
    glow: 'rgba(20, 184, 166, 0.4)',
    textColor: '#ccfbf1',
  },
  chunk: {
    primary: '#14b8a6',
    border: '#0d9488',
    bg: 'rgba(20, 184, 166, 0.22)',
    glow: 'rgba(20, 184, 166, 0.4)',
    textColor: '#ccfbf1',
  },
  table: {
    primary: '#c084fc',
    border: '#a855f7',
    bg: 'rgba(192, 132, 252, 0.18)',
    glow: 'rgba(192, 132, 252, 0.4)',
    textColor: '#f3e8ff',
  },
  image: {
    primary: '#e879f9',
    border: '#d946ef',
    bg: 'rgba(232, 121, 249, 0.18)',
    glow: 'rgba(232, 121, 249, 0.4)',
    textColor: '#fae8ff',
  },
  default: {
    primary: '#94a3b8',
    border: '#64748b',
    bg: 'rgba(148, 163, 184, 0.18)',
    glow: 'rgba(148, 163, 184, 0.35)',
    textColor: '#f1f5f9',
  },
};

export const getEntityColor = (type?: string): EntityColorTheme => {
  if (!type) return COLOR_MAP.default;
  const normalized = type.toLowerCase().trim().replace(/[^a-z0-9]/g, '');
  return COLOR_MAP[normalized] || COLOR_MAP.default;
};

export const getEdgeColor = (label?: string): string => {
  if (!label) return '#64748b';
  const norm = label.toUpperCase();
  if (norm.includes('EXTRACTED') || norm.includes('MENTION')) return '#14b8a6';
  if (norm.includes('CHUNK') || norm.includes('PART_OF') || norm.includes('CONTAINS')) return '#3b82f6';
  if (norm.includes('WORKS') || norm.includes('FOUNDED') || norm.includes('MEMBER')) return '#818cf8';
  if (norm.includes('USES') || norm.includes('DEVELOPED') || norm.includes('BUILT')) return '#fbbf24';
  if (norm.includes('LOCATED') || norm.includes('BASED')) return '#34d399';
  return '#6366f1';
};
