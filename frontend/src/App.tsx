import { useCallback, useEffect, useRef, useState } from 'react'
import './App.css'
import {
  ApiError,
  fetchLog,
  submitAppeal,
  submitText,
  type LogEntry,
  type SubmitResponse,
} from './api'
import { SAMPLES } from './samples'

const VERDICT_META = {
  likely_ai: { stamp: 'AI-GENERATED', tone: 'ai', article: 'Machine hand suspected' },
  likely_human: { stamp: 'HUMAN HAND', tone: 'human', article: 'Human authorship indicated' },
  uncertain: { stamp: 'UNRESOLVED', tone: 'uncertain', article: 'Origin could not be settled' },
} as const

/** Animate a number from 0 to its target, for the confidence readout. */
function useCountUp(target: number | null, durationMs = 900) {
  const [value, setValue] = useState(0)
  useEffect(() => {
    if (target === null) return
    let frame: number
    const start = performance.now()
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / durationMs)
      const eased = 1 - Math.pow(1 - t, 3)
      setValue(target * eased)
      if (t < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [target, durationMs])
  return value
}

function SignalRow({
  name,
  note,
  score,
}: {
  name: string
  note: string
  score: number | null
}) {
  return (
    <div className="signal-row">
      <div className="signal-head">
        <span className="signal-name">{name}</span>
        <span className="signal-score">
          {score === null ? 'offline' : score.toFixed(3)}
        </span>
      </div>
      <div className="signal-track">
        <div
          className={`signal-fill ${score === null ? 'signal-fill-offline' : ''}`}
          style={{ width: `${score === null ? 100 : score * 100}%` }}
        />
      </div>
      <span className="signal-note">{note}</span>
    </div>
  )
}

function Verdict({ result, onAppealed }: { result: SubmitResponse; onAppealed: () => void }) {
  const meta = VERDICT_META[result.attribution]
  const confidence = useCountUp(result.confidence)
  const [appealOpen, setAppealOpen] = useState(false)
  const [reasoning, setReasoning] = useState('')
  const [appealState, setAppealState] = useState<'idle' | 'sending' | 'done' | 'error'>('idle')
  const [appealMessage, setAppealMessage] = useState('')

  useEffect(() => {
    setAppealOpen(false)
    setReasoning('')
    setAppealState('idle')
    setAppealMessage('')
  }, [result.content_id])

  const sendAppeal = async () => {
    setAppealState('sending')
    try {
      const res = await submitAppeal(result.content_id, reasoning)
      setAppealState('done')
      setAppealMessage(res.message)
      onAppealed()
    } catch (err) {
      setAppealState('error')
      setAppealMessage(err instanceof Error ? err.message : 'Appeal failed')
    }
  }

  return (
    <div className="verdict" key={result.content_id}>
      <div className="verdict-top">
        <div className={`stamp stamp-${meta.tone}`}>{meta.stamp}</div>
        <div className="confidence">
          <span className="confidence-value">{(confidence * 100).toFixed(1)}</span>
          <span className="confidence-unit">/100 AI-likelihood</span>
        </div>
      </div>

      <p className="verdict-article">{meta.article}</p>

      <div className="signals">
        <SignalRow
          name="I. Language model"
          note="semantic gestalt — does it read like AI?"
          score={result.signal_scores.llm}
        />
        <SignalRow
          name="II. Stylometry"
          note="sentence rhythm, vocabulary, typographic mess"
          score={result.signal_scores.stylometric}
        />
        <SignalRow
          name="III. Lexical tells"
          note={
            Object.keys(result.signal_details.lexical_matches.matched_markers).length > 0
              ? `matched: ${Object.keys(result.signal_details.lexical_matches.matched_markers)
                  .slice(0, 5)
                  .join(', ')}${
                  Object.keys(result.signal_details.lexical_matches.matched_markers).length > 5
                    ? '…'
                    : ''
                }`
              : 'no known AI markers found'
          }
          score={result.signal_scores.lexical}
        />
      </div>

      {result.warning && <p className="degraded-note">⚠ {result.warning}</p>}

      <figure className="label-card">
        <figcaption>What the reader would see</figcaption>
        <blockquote>{result.label}</blockquote>
      </figure>

      <div className="appeal-zone">
        {appealState === 'done' ? (
          <p className="appeal-confirm">✓ {appealMessage} Status: under review.</p>
        ) : appealOpen ? (
          <div className="appeal-form">
            <label htmlFor="appeal-reason">Why is this classification wrong?</label>
            <textarea
              id="appeal-reason"
              rows={3}
              value={reasoning}
              onChange={(e) => setReasoning(e.target.value)}
              placeholder="e.g. I wrote this myself from personal experience…"
            />
            <div className="appeal-actions">
              <button
                className="btn btn-primary"
                disabled={!reasoning.trim() || appealState === 'sending'}
                onClick={sendAppeal}
              >
                {appealState === 'sending' ? 'Filing…' : 'File appeal'}
              </button>
              <button className="btn btn-ghost" onClick={() => setAppealOpen(false)}>
                Cancel
              </button>
            </div>
            {appealState === 'error' && <p className="appeal-error">{appealMessage}</p>}
          </div>
        ) : (
          <button className="btn btn-ghost appeal-open" onClick={() => setAppealOpen(true)}>
            Contest this verdict →
          </button>
        )}
      </div>

      <p className="docket-id">docket {result.content_id}</p>
    </div>
  )
}

function Ledger({ entries }: { entries: LogEntry[] }) {
  if (entries.length === 0) {
    return <p className="ledger-empty">No decisions on record yet. Submit a manuscript above.</p>
  }
  return (
    <table className="ledger">
      <thead>
        <tr>
          <th>Time</th>
          <th>Event</th>
          <th>Docket</th>
          <th>Verdict</th>
          <th>Score</th>
          <th>Status / note</th>
        </tr>
      </thead>
      <tbody>
        {entries.map((e, i) => (
          <tr key={i} className={e.event === 'appeal' ? 'ledger-appeal' : ''}>
            <td>{new Date(e.timestamp).toLocaleTimeString()}</td>
            <td>{e.event}</td>
            <td className="ledger-id">{e.content_id.slice(0, 8)}</td>
            <td>{e.attribution ?? e.original_attribution ?? '—'}</td>
            <td>{(e.confidence ?? e.original_confidence)?.toFixed(3) ?? '—'}</td>
            <td className="ledger-note">
              {e.event === 'appeal' ? `“${e.appeal_reasoning}”` : (e.status ?? '')}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default function App() {
  const [text, setText] = useState('')
  const [creatorId, setCreatorId] = useState('desk-tester')
  const [result, setResult] = useState<SubmitResponse | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<{ status?: number; message: string } | null>(null)
  const [entries, setEntries] = useState<LogEntry[]>([])
  const textRef = useRef<HTMLTextAreaElement>(null)

  const refreshLog = useCallback(() => {
    fetchLog(20)
      .then((r) => setEntries(r.entries))
      .catch(() => {})
  }, [])

  useEffect(refreshLog, [refreshLog])

  const wordCount = text.trim() ? text.trim().split(/\s+/).length : 0

  const submit = async () => {
    setBusy(true)
    setError(null)
    try {
      const res = await submitText(text, creatorId.trim() || 'desk-tester')
      setResult(res)
      refreshLog()
    } catch (err) {
      if (err instanceof ApiError) {
        setError({ status: err.status, message: err.message })
      } else {
        setError({ message: 'Could not reach the backend. Is Flask running on :5000?' })
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="desk">
      <header className="masthead">
        <div className="masthead-rule" />
        <h1>Provenance Guard</h1>
        <p className="masthead-sub">
          The Attribution Desk — three signals, one honest verdict
        </p>
        <div className="masthead-rule" />
      </header>

      <main className="bench">
        <section className="manuscript">
          <div className="panel-title">
            <span>Exhibit A — the manuscript</span>
            <span className="word-count">{wordCount} words</span>
          </div>

          <textarea
            ref={textRef}
            className="manuscript-paper"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Paste a poem, an essay, a suspiciously polished blog post…"
            spellCheck={false}
          />

          <div className="sample-tray">
            <span className="sample-label">Case files:</span>
            {SAMPLES.map((s) => (
              <button
                key={s.name}
                className="sample-chip"
                title={s.hint}
                onClick={() => {
                  setText(s.text)
                  textRef.current?.focus()
                }}
              >
                {s.name}
              </button>
            ))}
          </div>

          <div className="submit-row">
            <label className="creator-field">
              <span>Creator</span>
              <input
                value={creatorId}
                onChange={(e) => setCreatorId(e.target.value)}
                spellCheck={false}
              />
            </label>
            <button
              className="btn btn-primary btn-examine"
              disabled={!text.trim() || busy}
              onClick={submit}
            >
              {busy ? 'Examining…' : 'Examine'}
            </button>
          </div>

          {error && (
            <div className={`notice ${error.status === 429 ? 'notice-limit' : ''}`}>
              {error.status === 429 ? (
                <>
                  <strong>Docket full.</strong> {error.message} This is the rate limiter doing
                  its job — wait a minute and resubmit.
                </>
              ) : (
                error.message
              )}
            </div>
          )}
        </section>

        <section className="dossier">
          <div className="panel-title">
            <span>Examiner's dossier</span>
          </div>
          {result ? (
            <Verdict result={result} onAppealed={refreshLog} />
          ) : (
            <div className="dossier-empty">
              <p className="dossier-empty-mark">¶</p>
              <p>
                No manuscript under examination. Paste text on the left, or pull a case file
                from the tray, and the desk will weigh it against three independent signals.
              </p>
            </div>
          )}
        </section>
      </main>

      <section className="ledger-section">
        <div className="panel-title">
          <span>The ledger — every decision on record</span>
          <button className="btn btn-ghost" onClick={refreshLog}>
            Refresh
          </button>
        </div>
        <Ledger entries={entries} />
      </section>

      <footer className="colophon">
        Verdicts require ≥0.75 to accuse and ≤0.35 to clear — everything between is honestly
        unresolved. False accusations cost more than misses.
      </footer>
    </div>
  )
}
