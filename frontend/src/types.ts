export type Stance = "supports" | "contradicts";

export type EvidenceItem = {
  id: string;
  work_id: string;
  stance: Stance;
  quote: string;
  title: string;
  authors: string;
  venue: string;
  year: number | null;
  doi: string | null;
  url: string;
  publication_type: string;
  citation_count: number;
  similarity: number;
  source_signals: string[];
};

export type FactCheckReference = {
  claim_text: string;
  claimant: string | null;
  claim_date: string | null;
  publisher: string;
  url: string;
  title: string;
  review_date: string | null;
  textual_rating: string | null;
  language_code: string | null;
};

export type GraphNode = {
  id: string;
  type: "claim" | "source";
  label: string;
  stance: Stance | null;
};

export type GraphEdge = {
  source: string;
  target: string;
  relation: "SUPPORTS" | "CONTRADICTS";
};

export type ClaimFinding = {
  id: string;
  original: string;
  english: string;
  query: string;
  verdict: "Supported" | "Contradicted" | "Mixed" | "Insufficient evidence";
  confidence_score: number;
  confidence_band: "Low" | "Moderate" | "High";
  explanation: string;
  candidate_count: number;
  reviewed_count: number;
  rejected_quote_count: number;
  evidence: EvidenceItem[];
  fact_check_status: "not_configured" | "searched" | "unavailable";
  fact_checks: FactCheckReference[];
  knowledge_graph: { nodes: GraphNode[]; edges: GraphEdge[] };
};

export type InvestigationResponse = {
  id: string;
  created_at: string;
  input_type: "text" | "image";
  claims: ClaimFinding[];
};
