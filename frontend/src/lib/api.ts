export interface Corpus {
  id: string
  name: string
  created_at: string
}

export interface CorpusInfo extends Corpus {
  config?: Record<string, unknown>
  stats: {
    documents: number
    chunks: number
    avg_chunks_per_doc: number
  }
}

export interface SearchResult {
  id: string
  title: string
  content: string
  score: number
  best_chunk?: string
  rank?: number
  nmatched?: number
}

export interface SearchResponse {
  query: string
  mode: string
  results: SearchResult[]
}

export interface AskResponse {
  query: string
  answer: string
  results: SearchResult[]
}

export interface EvalSummary {
  cases: number
  cases_with_hits: number
  avg_precision: number
  avg_recall: number
  avg_f1: number
}

export interface RetrievedDoc {
  title: string
  hit: boolean
}

export interface EvalCase {
  query: string
  relevant: number
  hits: number
  precision: number
  recall: number
  f1: number
  retrieved_titles: RetrievedDoc[]
}

export interface EvalResponse {
  summary: EvalSummary
  cases: EvalCase[]
}

export interface Chunk {
  chunk_index: number
  content: string
  metadata?: Record<string, unknown>
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...init,
  })
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      detail = body.detail ?? detail
    } catch {
      /* ignore */
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export const api = {
  health: () => request<{ status: string }>("/api/health"),
  corpora: () => request<Corpus[]>("/api/corpora"),
  corpus: (name: string) => request<CorpusInfo>(`/api/corpora/${name}`),
  search: (
    q: string,
    mode: string,
    limit: number,
    rerank?: string
  ) =>
    request<SearchResponse>(
      `/api/search?q=${encodeURIComponent(q)}&mode=${mode}&limit=${limit}${
        rerank ? `&rerank=${rerank}` : ""
      }`
    ),
  ask: (query: string, mode: string, limit: number, rerank?: string) =>
    request<AskResponse>("/api/ask", {
      method: "POST",
      body: JSON.stringify({
        query,
        corpus: "movies",
        mode,
        limit,
        rerank: rerank || null,
      }),
    }),
  chunks: (corpus: string, docId: string) =>
    request<Chunk[]>(`/api/corpora/${corpus}/documents/${docId}/chunks`),
  evalImport: (name: string, path: string) =>
    request<{ imported_cases: number }>("/api/eval/import", {
      method: "POST",
      body: JSON.stringify({ corpus: "movies", name, path }),
    }),
  evalRun: (golden: string, mode: string, limit: number) =>
    request<EvalResponse>("/api/eval/run", {
      method: "POST",
      body: JSON.stringify({ corpus: "movies", golden, mode, limit }),
    }),
}
