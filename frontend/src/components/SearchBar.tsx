import { useState } from "react"
import { ChevronDown, Search, SlidersHorizontal } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"

export interface SearchControls {
  mode: string
  limit: number
  rerank: string
}

interface SearchBarProps {
  onSearch: (query: string) => void
  controls: SearchControls
  onControlsChange: (c: SearchControls) => void
  loading: boolean
}

export function SearchBar({ onSearch, controls, onControlsChange, loading }: SearchBarProps) {
  const [query, setQuery] = useState("")
  const [showAdvanced, setShowAdvanced] = useState(false)

  const submit = () => {
    if (query.trim()) onSearch(query.trim())
  }

  return (
    <div className="flex w-full max-w-2xl flex-col gap-3">
      <div className="flex gap-2">
        <Input
          autoFocus
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && submit()}
          placeholder="Describe a scene, a genre, a feeling…"
          aria-label="Search query"
          className="h-12 flex-1 rounded-md border-border bg-card/60 px-4 text-base shadow-sm backdrop-blur placeholder:text-muted-foreground/70 focus-visible:ring-primary/60"
        />
        <Button
          onClick={submit}
          disabled={loading || !query.trim()}
          size="lg"
          className="h-12 rounded-md px-6"
        >
          <Search className="h-4 w-4" />
          {loading ? "Searching…" : "Search"}
        </Button>
      </div>

      <button
        type="button"
        onClick={() => setShowAdvanced((v) => !v)}
        aria-expanded={showAdvanced}
        className="flex items-center gap-1.5 self-start text-xs uppercase tracking-[0.2em] text-muted-foreground transition-colors hover:text-foreground"
      >
        <SlidersHorizontal className="h-3.5 w-3.5" />
        Advanced
        <ChevronDown
          className={`h-3.5 w-3.5 transition-transform ${showAdvanced ? "rotate-180" : ""}`}
        />
      </button>

      {showAdvanced && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="uppercase tracking-[0.2em] text-muted-foreground">mode</span>
          <Select
            value={controls.mode}
            onValueChange={(v) => onControlsChange({ ...controls, mode: v })}
          >
            <SelectTrigger aria-label="Retrieval mode" className="h-7 w-[110px] rounded-sm text-xs">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="hybrid">Hybrid</SelectItem>
              <SelectItem value="vector">Vector</SelectItem>
              <SelectItem value="fts">Keyword</SelectItem>
            </SelectContent>
          </Select>

          <span className="ml-3 uppercase tracking-[0.2em] text-muted-foreground">top</span>
          <Select
            value={String(controls.limit)}
            onValueChange={(v) => onControlsChange({ ...controls, limit: Number(v) })}
          >
            <SelectTrigger aria-label="Result count" className="h-7 w-[70px] rounded-sm text-xs">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {[5, 10, 20].map((n) => (
                <SelectItem key={n} value={String(n)}>
                  {n}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>

          <span className="ml-3 uppercase tracking-[0.2em] text-muted-foreground">rerank</span>
          <Select
            value={controls.rerank}
            onValueChange={(v) => onControlsChange({ ...controls, rerank: v })}
          >
            <SelectTrigger aria-label="Reranker" className="h-7 w-[120px] rounded-sm text-xs">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="none">None</SelectItem>
              <SelectItem value="individual">LLM scores</SelectItem>
              <SelectItem value="batch">LLM batch</SelectItem>
              <SelectItem value="cross">Cross-encoder</SelectItem>
            </SelectContent>
          </Select>
        </div>
      )}
    </div>
  )
}
