import { useState } from "react"
import { BookOpen, Sparkles } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Skeleton } from "@/components/ui/skeleton"
import { api, type SearchResult } from "@/lib/api"

interface ResultListProps {
  results: SearchResult[]
  corpus: string
  loading: boolean
}

export function ResultList({ results, corpus, loading }: ResultListProps) {
  const [open, setOpen] = useState<SearchResult | null>(null)
  const [chunks, setChunks] = useState<string[] | null>(null)

  const openDoc = async (result: SearchResult) => {
    setOpen(result)
    setChunks(null)
    try {
      const rows = await api.chunks(corpus, result.id)
      setChunks(rows.map((c) => c.content))
    } catch {
      setChunks([])
    }
  }

  if (loading) {
    return (
      <div className="flex w-full max-w-3xl flex-col gap-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-24 w-full rounded-md" />
        ))}
      </div>
    )
  }

  if (results.length === 0) return null

  return (
    <>
      <div className="flex w-full max-w-3xl flex-col">
        <div className="mb-2 flex items-center justify-between text-xs uppercase tracking-[0.2em] text-muted-foreground">
          <span>{results.length} results</span>
        </div>
        <ol className="flex flex-col divide-y divide-border">
          {results.map((r, i) => (
            <li key={r.id}>
              <button
                onClick={() => openDoc(r)}
                className="group flex w-full items-start gap-5 rounded-sm px-2 py-5 text-left transition-colors hover:bg-card/50"
              >
                <span className="w-10 shrink-0 pt-0.5 font-serif text-2xl text-primary/70">
                  {String(i + 1).padStart(2, "0")}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block font-serif text-xl leading-snug tracking-tight text-foreground group-hover:text-primary">
                    {r.title}
                  </span>
                  <span className="mt-2 block line-clamp-3 text-sm leading-relaxed text-muted-foreground">
                    {r.best_chunk || r.content}
                  </span>
                </span>
                <span className="flex shrink-0 flex-col items-end gap-1.5">
                  <Badge variant="secondary" className="rounded-sm font-mono text-[11px]">
                    {r.score.toFixed(4)}
                  </Badge>
                  <span className="flex items-center gap-1 text-[11px] text-muted-foreground/70">
                    <BookOpen className="h-3 w-3" /> full synopsis
                  </span>
                </span>
              </button>
            </li>
          ))}
        </ol>
      </div>

      <Dialog open={!!open} onOpenChange={(o) => !o && setOpen(null)}>
        <DialogContent className="max-h-[80vh] overflow-y-auto rounded-md">
          <DialogHeader>
            <DialogTitle className="font-serif text-3xl tracking-tight">
              {open?.title}
            </DialogTitle>
          </DialogHeader>
          {chunks === null ? (
            <div className="flex flex-col gap-2">
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-3/4" />
            </div>
          ) : (
            <div className="flex flex-col gap-3 text-sm leading-relaxed text-foreground/90">
              {chunks.map((c, i) => (
                <p key={i} className="text-[15px]">
                  {c}
                </p>
              ))}
              <p className="flex items-center gap-1.5 pt-2 text-xs uppercase tracking-[0.2em] text-muted-foreground">
                <Sparkles className="h-3 w-3" /> {chunks.length} chunks
              </p>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </>
  )
}
