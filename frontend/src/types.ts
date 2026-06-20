export interface Feed {
  id: number;
  name: string;
  description: string | null;
  is_active: boolean;
  default_detection_rule_id: number | null;
  selected_concept_type_ids: number[];
  selected_link_type_ids: number[];
  selected_property_ids: number[];
}

export interface GraphNode {
  id: string;
  name: string;
  label: string | null;
  labels: string[];
  summary: string | null;
  aliases: string[];
  attributes: Record<string, unknown>;
  is_community?: boolean;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  name: string;
  fact: string | null;
  valid_at: string | null;
  invalid_at: string | null;
  source_id?: string | null;
  trust_group?: string | null;
  attributes?: Record<string, unknown>;
  is_member_edge?: boolean;
}

export interface FeedGraph {
  feed_ids: number[];
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export type Citation =
  | {
      index: number;
      kind: 'node';
      id: string;
      name: string;
      label: string | null;
    }
  | {
      index: number;
      kind: 'edge';
      id: string;
      name: string;
      trust_group?: string | null;
      source_id: string;
      target_id: string;
      fact: string;
    };

export interface ChatResponse {
  answer: string;
  citations: Citation[];
  used_nodes: number;
  used_edges: number;
}

export interface ChatTurn {
  role: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
}

export interface JobSummary {
  feed_id: number;
  documents_total?: number;
  documents_processed: number;
  concepts: number;
  links: number;
  properties: number;
}

export interface ConceptType {
  id: number;
  name: string;
  alias: string;
  display_name: string | null;
  description: string | null;
  based_id: number | null;
  is_based: boolean;
  is_active: boolean;
  is_event: boolean;
  level: number;
  color: string | null;
  meta_type: string | null;
  property_ids: number[];
  link_type_from_ids: number[];
  link_type_to_ids: number[];
}

export interface ConceptTypeLink {
  id: number;
  name: string;
  alias: string;
  description: string | null;
  from_concept_type_ids: number[];
  to_concept_type_ids: number[];
}

export interface ConceptTypeProperty {
  id: number;
  name: string;
  alias: string;
  display_name: string | null;
  description: string | null;
  value_type: string;
  dict_values: string[] | null;
  is_active: boolean;
  is_basic: boolean;
  concept_type_ids: number[];
}

export interface ProcessSelection {
  conceptTypeIds: number[];
  linkTypeIds: number[];
  propertyIds: number[];
  onlyNew: boolean;
  documentIds?: number[];
}

export interface JobRecord {
  id: string;
  feed_id: number;
  status: 'pending' | 'running' | 'succeeded' | 'failed';
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  document_ids: number[];
  processed_document_ids: number[];
  errors: string[];
  summary: JobSummary | Record<string, never>;
}

export type SourceStatus = 'trusted' | 'probation' | 'watchlist';

export interface SourceStats {
  approved_triplets: number;
  rejected_triplets: number;
  superseded_triplets: number;
  awaiting_evidence_triplets: number;
  quarantine_triplets: number;
  expired_triplets: number;
}

export interface SourceProfile {
  source_id: string;
  known_source: boolean;
  status: SourceStatus;
  prior_trust: number;
  trust_score: number;
  stats: SourceStats;
  created_at: string;
  updated_at: string;
  notes: string;
}

export interface DocumentInput {
  title: string;
  text: string;
  publication_author: string;
  publication_date_datetime: string;
  language_id: string;
}

export interface DocumentRecord {
  id: number;
  uuid: string;
  title: string;
  text: string;
  preview: string | null;
  publication_date_datetime: string;
  publication_author: string | null;
  language_id: string | null;
  feed_ids: number[];
  is_processed: boolean;
}

export interface PromoteResult {
  scanned: number;
  promoted: number;
  promoted_uuids: string[];
  dry_run: boolean;
}
