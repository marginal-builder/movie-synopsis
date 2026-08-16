import { useEffect, useState } from "react"
import { Film, Library } from "lucide-react"

import { AnswerPanel } from "@/components/AnswerPanel"
import { EvalPanel } from "@/components/EvalPanel"
import { ResultList } from "@/components/ResultList"
import { SearchBar, type SearchControls } from "@/components/SearchBar"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { api, type CorpusInfo, type SearchResult } from "@/lib/api"

export default function App() {
  const [corpus, setCorpus] = useState<CorpusInfo | null>(null)
  const [query, setQuery] = useState("")
  const [results, setResults] = useState<SearchResult[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [controls, setControls] = useState<SearchControls>({
    mode: "hybrid",
    limit: 10,
    rerank: "none",
  })

  useEffect(() => {
    api.corpus("movies").then(setCorpus).catch(() => setCorpus(null))
  }, [])

  const runSearch = async (q: string) => {
    setQuery(q)
    setLoading(true)
    setError(null)
    try {
      const res = await api.search(
        q,
        controls.mode,
        controls.limit,
        controls.rerank === "none" ? undefined : controls.rerank
      )
      setResults(res.results)
    } catch (e) {
      setError((e as Error).message)
      setResults([])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-10 border-b border-border/70 bg-background/80 backdrop-blur">
        <div className="mx-auto flex w-full max-w-5xl items-center justify-between px-6 py-3">
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-sm bg-primary/15">
              <Film className="h-4 w-4 text-primary" />
            </span>
            <span className="font-serif text-lg tracking-tight">
              Movie<span className="text-primary">·</span>Synopsis
            </span>
          </div>
          {corpus && (
            <div className="flex items-center gap-4 text-xs text-muted-foreground">
              <span className="hidden items-center gap-1.5 sm:flex">
                <Library className="h-3.5 w-3.5" />
                {corpus.stats.documents.toLocaleString()} films
              </span>
              <span className="hidden items-center gap-1.5 md:flex">
                {corpus.stats.chunks.toLocaleString()} scenes
              </span>
              <span className="font-mono uppercase tracking-[0.2em] text-primary/80">
                {corpus.name}
              </span>
            </div>
          )}
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col items-center px-6 pb-20 pt-14">
        <Tabs defaultValue="search" className="w-full">
          <TabsList className="mb-10 rounded-sm border border-border bg-transparent">
            <TabsTrigger value="search" className="rounded-sm uppercase tracking-[0.2em] text-xs">
              Search
            </TabsTrigger>
            <TabsTrigger value="evaluate" className="rounded-sm uppercase tracking-[0.2em] text-xs">
              Evaluate
            </TabsTrigger>
          </TabsList>

          <TabsContent value="search" className="flex flex-col items-center gap-8">
            <div className="flex flex-col items-center gap-3 text-center">
              <p className="text-[11px] uppercase tracking-[0.35em] text-primary/70">
                the movie-synopsis index
              </p>
              <h1 className="max-w-2xl font-serif text-4xl leading-tight tracking-tight sm:text-5xl">
                Find the film behind
                <span className="italic text-primary"> the scene you remember</span>
              </h1>
            </div>

            <SearchBar
              onSearch={runSearch}
              controls={controls}
              onControlsChange={setControls}
              loading={loading}
            />

            {error && <p className="text-sm text-destructive-foreground">{error}</p>}

            {query && !loading && !error && results.length === 0 && (
              <p className="text-sm text-muted-foreground">
                No matches for “{query}” — try rephrasing or describing the scene differently.
              </p>
            )}

            {query && (
              <AnswerPanel
                query={query}
                results={results}
                mode={controls.mode}
                limit={controls.limit}
                rerank={controls.rerank}
              />
            )}

            <ResultList results={results} corpus="movies" loading={loading} />
          </TabsContent>

          <TabsContent value="evaluate" className="flex flex-col items-center">
            <EvalPanel />
          </TabsContent>
        </Tabs>
      </main>

      <footer className="border-t border-border/60 py-5 text-center text-[11px] uppercase tracking-[0.25em] text-muted-foreground/60">
        hybrid vector × keyword · pglite
        {corpus ? ` · ${corpus.stats.chunks.toLocaleString()} scenes` : ""}
      </footer>
    </div>
  )
}
