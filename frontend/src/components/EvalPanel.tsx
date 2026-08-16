import { Fragment, useState } from "react"
import { ChevronDown, ChevronRight, Play } from "lucide-react"

import { Button } from "@/components/ui/button"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { api, type EvalResponse } from "@/lib/api"

const GOLDEN_PATH = "data/golden_dataset.json"
const MODES = [
  { value: "hybrid", label: "Hybrid" },
  { value: "vector", label: "Vector" },
  { value: "fts", label: "Keyword" },
]

interface ModeResult {
  mode: string
  label: string
  response: EvalResponse
}

async function runEval(mode: string): Promise<EvalResponse> {
  try {
    return await api.evalRun("golden", mode, 10)
  } catch (e) {
    const msg = (e as Error).message
    if (msg.includes("Golden set not found")) {
      try {
        await api.evalImport("golden", GOLDEN_PATH)
        return api.evalRun("golden", mode, 10)
      } catch {
        /* fall through to the original error */
      }
    }
    throw e
  }
}

function bestCell(best: number, value: number, cls: string): string {
  return value === best && best > 0 ? `${cls} font-semibold text-primary` : cls
}

export function EvalPanel() {
  const [running, setRunning] = useState(false)
  const [progress, setProgress] = useState<string | null>(null)
  const [results, setResults] = useState<ModeResult[] | null>(null)
  const [expanded, setExpanded] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const run = async () => {
    setRunning(true)
    setError(null)
    setResults(null)
    setExpanded(null)
    const out: ModeResult[] = []
    try {
      for (const m of MODES) {
        setProgress(m.label)
        out.push({ mode: m.value, label: m.label, response: await runEval(m.value) })
      }
      setResults(out)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setProgress(null)
      setRunning(false)
    }
  }

  return (
    <div className="flex w-full max-w-3xl flex-col gap-4">
      <div className="flex items-center gap-3">
        <Button size="sm" onClick={run} disabled={running}>
          <Play className="h-3.5 w-3.5" />
          {running ? `Running ${progress}…` : "Run full evaluation"}
        </Button>
        {!running && !results && (
          <span className="text-xs text-muted-foreground">
            Compares hybrid, vector, and keyword retrieval on the 10-query golden set.
          </span>
        )}
      </div>

      {error && <p className="text-sm text-destructive-foreground">{error}</p>}

      {results && (
        <>
          <div className="overflow-hidden rounded-md border border-border">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-[11px] uppercase tracking-[0.2em] text-muted-foreground">
                  <th className="px-3 py-2 font-medium">Mode</th>
                  <th className="px-3 py-2 text-right font-medium">Cases</th>
                  <th className="px-3 py-2 text-right font-medium">With hits</th>
                  <th className="px-3 py-2 text-right font-medium">Recall</th>
                  <th className="px-3 py-2 text-right font-medium">F1</th>
                </tr>
              </thead>
              <tbody>
                {results.map(({ label, response }) => {
                  const s = response.summary
                  const maxHits = Math.max(...results.map((r) => r.response.summary.cases_with_hits))
                  const maxRecall = Math.max(...results.map((r) => r.response.summary.avg_recall))
                  const maxF1 = Math.max(...results.map((r) => r.response.summary.avg_f1))
                  return (
                    <tr key={label} className="border-b border-border/60 last:border-0">
                      <td className="px-3 py-2 font-medium">{label}</td>
                      <td className="px-3 py-2 text-right font-mono text-xs">{s.cases}</td>
                      <td className={bestCell(maxHits, s.cases_with_hits, "px-3 py-2 text-right font-mono text-xs")}>
                        {s.cases_with_hits}/{s.cases}
                      </td>
                      <td className={bestCell(maxRecall, s.avg_recall, "px-3 py-2 text-right font-mono text-xs")}>
                        {s.avg_recall.toFixed(3)}
                      </td>
                      <td className={bestCell(maxF1, s.avg_f1, "px-3 py-2 text-right font-mono text-xs")}>
                        {s.avg_f1.toFixed(3)}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>

          <div className="flex flex-col gap-1">
            <div className="flex items-center justify-between text-[11px] uppercase tracking-[0.2em] text-muted-foreground">
              <span>Per query</span>
              <span>top-10 · P/R/F1 vs {results[0].response.summary.cases} hand-written queries</span>
            </div>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Query</TableHead>
                  <TableHead className="text-right">Rel</TableHead>
                  {results.map(({ label }) => (
                    <TableHead key={label} className="text-right">
                      {label}
                    </TableHead>
                  ))}
                </TableRow>
              </TableHeader>
              <TableBody>
                {results[0].response.cases.map((c) => {
                  const isOpen = expanded === c.query
                  const hitsByMode = results.map((r) => {
                    const cs = r.response.cases.find((x) => x.query === c.query)
                    return cs ? cs.hits : 0
                  })
                  const maxHits = Math.max(...hitsByMode)
                  return (
                    <Fragment key={c.query}>
                      <TableRow
                        className="cursor-pointer"
                        onClick={() => setExpanded(isOpen ? null : c.query)}
                      >
                        <TableCell className="font-medium">
                          <span className="mr-1.5 inline-block text-muted-foreground">
                            {isOpen ? (
                              <ChevronDown className="h-3.5 w-3.5" />
                            ) : (
                              <ChevronRight className="h-3.5 w-3.5" />
                            )}
                          </span>
                          {c.query}
                        </TableCell>
                        <TableCell className="text-right text-muted-foreground">{c.relevant}</TableCell>
                        {results.map((r, i) => {
                          const cs = r.response.cases.find((x) => x.query === c.query)
                          return (
                            <TableCell
                              key={r.mode}
                              className={bestCell(maxHits, hitsByMode[i], "text-right font-mono text-xs")}
                            >
                              {cs ? `${cs.hits}/${cs.relevant}` : "–"}
                            </TableCell>
                          )
                        })}
                      </TableRow>
                      {isOpen && (
                        <TableRow>
                          <TableCell colSpan={2 + results.length} className="bg-card/40 py-4">
                            <div className="grid gap-5 md:grid-cols-3">
                              {results.map(({ label, response }) => {
                                const cs = response.cases.find((x) => x.query === c.query)
                                return (
                                  <div key={label}>
                                    <div className="mb-2 text-[11px] uppercase tracking-[0.2em] text-muted-foreground">
                                      {label}
                                    </div>
                                    <ol className="flex flex-col gap-1 text-[13px] leading-snug">
                                      {cs?.retrieved_titles.map((d, i) => (
                                        <li
                                          key={i}
                                          className={d.hit ? "font-medium text-primary" : "text-muted-foreground"}
                                        >
                                          <span className="mr-1.5 font-mono text-[10px]">
                                            {String(i + 1).padStart(2, "0")}
                                          </span>
                                          {d.hit ? "●" : "○"} {d.title}
                                        </li>
                                      ))}
                                    </ol>
                                  </div>
                                )
                              })}
                            </div>
                          </TableCell>
                        </TableRow>
                      )}
                    </Fragment>
                  )
                })}
              </TableBody>
            </Table>
          </div>
        </>
      )}
    </div>
  )
}
