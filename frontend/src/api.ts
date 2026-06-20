import type {
  ChatResponse,
  ChatTurn,
  ConceptType,
  ConceptTypeLink,
  ConceptTypeProperty,
  DocumentInput,
  DocumentRecord,
  Feed,
  FeedGraph,
  JobRecord,
  PromoteResult,
  SourceProfile,
} from './types';

const API_BASE = '';

async function jsonFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
  });
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`${resp.status} ${resp.statusText}: ${text}`);
  }
  return (await resp.json()) as T;
}

export async function listFeeds(): Promise<Feed[]> {
  return jsonFetch<Feed[]>('/api/feeds');
}

export async function getMultiFeedGraph(feedIds: number[]): Promise<FeedGraph> {
  return jsonFetch<FeedGraph>('/api/graph', {
    method: 'POST',
    body: JSON.stringify({ feed_ids: feedIds }),
  });
}

export async function chatWithFeeds(
  feedIds: number[],
  message: string,
  history: ChatTurn[],
  trustGroups?: string[],
  dateFrom?: string | null,
  dateTo?: string | null,
): Promise<ChatResponse> {
  return jsonFetch<ChatResponse>('/api/chat', {
    method: 'POST',
    body: JSON.stringify({
      feed_ids: feedIds,
      message,
      history: history.map((t) => ({ role: t.role, content: t.content })),
      trust_groups: trustGroups && trustGroups.length > 0 ? trustGroups : null,
      date_from: dateFrom ?? null,
      date_to: dateTo ?? null,
    }),
  });
}

export async function runCommand(
  command: string,
  feedIds: number[],
): Promise<{ result: string }> {
  return jsonFetch<{ result: string }>('/api/command', {
    method: 'POST',
    body: JSON.stringify({ command, feed_ids: feedIds }),
  });
}

export async function startProcessing(
  feedId: number,
  options: {
    onlyNew?: boolean;
    documentIds?: number[];
    conceptTypeIds?: number[];
    linkTypeIds?: number[];
    propertyIds?: number[];
  } = {},
): Promise<{ job_id: string }> {
  return jsonFetch<{ job_id: string }>('/api/process', {
    method: 'POST',
    body: JSON.stringify({
      feed_id: feedId,
      only_new: options.onlyNew ?? true,
      document_ids: options.documentIds,
      selected_concept_type_ids: options.conceptTypeIds,
      selected_link_type_ids: options.linkTypeIds,
      selected_property_ids: options.propertyIds,
    }),
  });
}

export async function listConceptTypes(): Promise<ConceptType[]> {
  return jsonFetch<ConceptType[]>('/api/ontology/concept-types');
}

export async function listLinkTypes(): Promise<ConceptTypeLink[]> {
  return jsonFetch<ConceptTypeLink[]>('/api/ontology/links');
}

export async function listProperties(): Promise<ConceptTypeProperty[]> {
  return jsonFetch<ConceptTypeProperty[]>('/api/ontology/properties');
}

export async function getJob(jobId: string): Promise<JobRecord> {
  return jsonFetch<JobRecord>(`/api/jobs/${jobId}`);
}

export async function listSources(): Promise<SourceProfile[]> {
  return jsonFetch<SourceProfile[]>('/api/sources');
}

export async function upsertSource(profile: SourceProfile): Promise<SourceProfile> {
  return jsonFetch<SourceProfile>(`/api/sources/${encodeURIComponent(profile.source_id)}`, {
    method: 'PUT',
    body: JSON.stringify(profile),
  });
}

export async function patchSource(
  sourceId: string,
  patch: Partial<Pick<SourceProfile, 'status' | 'prior_trust' | 'known_source' | 'notes'>>,
): Promise<SourceProfile> {
  return jsonFetch<SourceProfile>(`/api/sources/${encodeURIComponent(sourceId)}`, {
    method: 'PATCH',
    body: JSON.stringify(patch),
  });
}

export async function resetSourceStats(sourceId: string): Promise<SourceProfile> {
  return jsonFetch<SourceProfile>(`/api/sources/${encodeURIComponent(sourceId)}/reset-stats`, {
    method: 'POST',
  });
}

export async function addDocuments(
  feedId: number,
  docs: DocumentInput[],
): Promise<DocumentRecord[]> {
  return jsonFetch<DocumentRecord[]>(`/api/feeds/${feedId}/documents`, {
    method: 'POST',
    body: JSON.stringify(docs),
  });
}

export async function runPromotion(options: {
  min_corroborations?: number;
  min_trust_score?: number;
  dry_run?: boolean;
}): Promise<PromoteResult> {
  return jsonFetch<PromoteResult>('/api/promote', {
    method: 'POST',
    body: JSON.stringify(options),
  });
}
