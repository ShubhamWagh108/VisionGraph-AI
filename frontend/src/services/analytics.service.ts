import { apiClient } from '@/lib/axios';

export interface AnalyticsMetrics {
  totalDocuments: number;
  totalChunks: number;
  totalEntities: number;
  totalRelationships: number;
  queriesPerDay: { date: string; count: number }[];
  latencyBreakdown: { name: string; ms: number }[];
}

export interface ObservabilityMetrics {
  neo4jHealth: string;
  redisHealth: string;
  ollamaHealth: string;
  workerStatus: string;
  queueSize: number;
  activeJobs: number;
  uploadLatencyMs: number;
  retrievalLatencyMs: number;
  cacheHitRate: number;
  graphExtractionProgress: number;
}

export const AnalyticsService = {
  getMetrics: async (): Promise<AnalyticsMetrics> => {
    const response = await apiClient.get<AnalyticsMetrics>('/analytics/metrics');
    return response.data;
  },

  getObservability: async (): Promise<ObservabilityMetrics> => {
    const response = await apiClient.get<ObservabilityMetrics>('/analytics/observability');
    return response.data;
  },
};
