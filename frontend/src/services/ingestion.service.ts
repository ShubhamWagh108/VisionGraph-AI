import { apiClient } from '@/lib/axios';

export interface IngestionJob {
  id: string;
  filename: string;
  status: string;
  progress: number;
  modality: string;
  startedAt: string;
  parser: string;
  embedding_model: string;
  chunk_count: number;
  entity_count: number;
  relationship_count: number;
  indexing_status: string;
  logs: string[];
}

interface BackendJobStatus {
  job_id?: string;
  id?: string;
  filename?: string;
  files?: string[];
  status?: string;
  progress?: number;
  modality?: string;
  startedAt?: string;
  created_at?: number;
  parser?: string;
  embedding_model?: string;
  chunk_count?: number;
  entity_count?: number;
  entities_extracted?: number;
  relationship_count?: number;
  relationships_extracted?: number;
  indexing_status?: string;
  logs?: string[];
  message?: string;
}

export interface IngestApiResponse {
  status: string;
  message: string;
  entities_extracted: number;
  relationships_extracted: number;
  files_processed: string[];
  job_id?: string;
  progress_url?: string;
}

const mapJob = (j: BackendJobStatus): IngestionJob => ({
  id: j.job_id || j.id || '',
  filename: j.filename || (j.files && j.files[0]) || '',
  status: j.status || '',
  progress: j.progress ?? 0,
  modality: j.modality || '',
  startedAt: j.startedAt || (j.created_at ? new Date(j.created_at * 1000).toLocaleDateString() : ''),
  parser: j.parser || '',
  embedding_model: j.embedding_model || '',
  chunk_count: j.chunk_count ?? 0,
  entity_count: j.entity_count ?? (j.entities_extracted ?? 0),
  relationship_count: j.relationship_count ?? (j.relationships_extracted ?? 0),
  indexing_status: j.indexing_status || '',
  logs: j.logs || (j.message ? [j.message] : []),
});

export const IngestionService = {
  getJobs: async (): Promise<IngestionJob[]> => {
    const response = await apiClient.get<BackendJobStatus[]>('/ingestion/jobs');
    const data = response.data || [];
    return data.map(mapJob);
  },

  getDocuments: async (): Promise<IngestionJob[]> => {
    const response = await apiClient.get<BackendJobStatus[]>('/ingestion/documents');
    const data = response.data || [];
    return data.map(mapJob);
  },

  getJob: async (jobId: string): Promise<IngestionJob> => {
    const response = await apiClient.get<BackendJobStatus>(`/ingestion/jobs/${jobId}`);
    return mapJob(response.data || {});
  },

  uploadFiles: async (files: File[]): Promise<IngestApiResponse> => {
    const formData = new FormData();
    files.forEach((file) => {
      formData.append('files', file);
    });
    const response = await apiClient.post<IngestApiResponse>('/ingestion/', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  }
};
