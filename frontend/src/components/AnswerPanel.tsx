import { Fragment, type ReactNode, useEffect, useState } from "react"
import { Loader2, Sparkles } from "lucide-react"
import ReactMarkdown, { type Components } from "react-markdown"
import remarkGfm from "remark-gfm"

import { Button } from "@/components/ui/button"
import { api, type SearchResult } from "@/lib/api"

interface AnswerPanelProps {
  query: string
  results: SearchResult[]
  mode: string
  limit: number
  rerank: string
}

function Citations({ text }: { text: string }) {
  const parts = text.split(/(\[\d+\])/g)
  return (
    <>
      {parts.map((part, i) => {
        const m = /^\[(\d+)\]$/.exec(part)
        if (m) {
          return (
            <sup key={i} className="ml-0.5 font-mono text-[11px] font-semibold text-primary">
              {m[1]}
            </sup>
          )
        }
        return <Fragment key={i}>{part}</Fragment>
      })}
    </>
  )
}

function renderRich(children: ReactNode): ReactNode {
  if (typeof children === "string") return <Citations text={children} />
  if (Array.isArray(children)) {
    return children.map((child, i) =>
      typeof child === "string" ? (
        <Citations key={i} text={child} />
      ) : (
        <Fragment key={i}>{child}</Fragment>
      )
    )
  }
  return children
}

const markdownComponents: Components = {
  p: ({ children }) => (
    <p className="whitespace-pre-wrap leading-relaxed text-foreground/90">{renderRich(children)}</p>
  ),
  strong: ({ children }) => <strong className="font-semibold text-foreground">{children}</strong>,
  em: ({ children }) => <em className="italic text-foreground/80">{children}</em>,
  ul: ({ children }) => <ul className="my-2 list-disc space-y-1 pl-5">{children}</ul>,
  ol: ({ children }) => <ol className="my-2 list-decimal space-y-1 pl-5">{children}</ol>,
  li: ({ children }) => <li className="leading-relaxed">{renderRich(children)}</li>,
  blockquote: ({ children }) => (
    <blockquote className="my-2 border-l-2 border-primary/40 pl-4 italic text-foreground/80">
      {children}
    </blockquote>
  ),
  code: ({ children }) => (
    <code className="rounded-sm bg-muted px-1.5 py-0.5 font-mono text-[13px]">{children}</code>
  ),
  a: ({ children, node: _node, ...props }) => (
    <a {...props} className="underline underline-offset-2" target="_blank" rel="noreferrer">
      {children}
    </a>
  ),
  h1: ({ children }) => (
    <h1 className="mb-2 font-serif text-2xl font-semibold tracking-tight">{children}</h1>
  ),
  h2: ({ children }) => (
    <h2 className="mb-1.5 mt-3 font-serif text-xl font-semibold tracking-tight">{children}</h2>
  ),
  h3: ({ children }) => (
    <h3 className="mb-1.5 mt-3 font-serif text-lg font-semibold tracking-tight">{children}</h3>
  ),
  table: ({ children }) => (
    <table className="my-2 w-full border-collapse text-sm">{children}</table>
  ),
  th: ({ children }) => (
    <th className="border border-border px-2 py-1 text-left font-medium">{children}</th>
  ),
  td: ({ children }) => <td className="border border-border px-2 py-1">{children}</td>,
  hr: () => <hr className="my-3 border-border" />,
}

export function AnswerPanel({ query, results, mode, limit, rerank }: AnswerPanelProps) {
  const [loading, setLoading] = useState(false)
  const [answer, setAnswer] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setAnswer(null)
    setError(null)
  }, [results])

  const generate = async () => {
    setLoading(true)
    setError(null)
    setAnswer(null)
    try {
      const res = await api.ask(query, mode, limit, rerank === "none" ? undefined : rerank)
      setAnswer(res.answer)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex w-full max-w-3xl flex-col gap-3">
      <div className="flex items-center gap-3">
        <Button size="sm" onClick={generate} disabled={loading || results.length === 0}>
          {loading ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <Sparkles className="h-3.5 w-3.5" />
          )}
          {loading ? "Writing…" : "Answer with AI"}
        </Button>
        {results.length === 0 && !loading && (
          <span className="text-xs text-muted-foreground">Run a search to ground the answer.</span>
        )}
      </div>

      {error && <p className="text-sm text-destructive-foreground">{error}</p>}

      {answer && (
        <div className="rounded-md border border-primary/20 bg-card/60 p-5">
          <div className="mb-3 flex items-center gap-2 text-[11px] uppercase tracking-[0.2em] text-primary">
            <Sparkles className="h-3.5 w-3.5" /> answer
          </div>
          <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
            {answer}
          </ReactMarkdown>
        </div>
      )}
    </div>
  )
}
