import { useState } from 'react'

// URL del backend. Si está vacía, se usa la ruta relativa (proxy de Vite en dev).
const API = (import.meta.env.VITE_BACKEND_URL || '').replace(/\/+$/, '')

async function translate(text, direction) {
  const res = await fetch(`${API}/translate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, direction }),
  })
  if (!res.ok) {
    const detail = await res.text()
    throw new Error(`Error ${res.status}: ${detail}`)
  }
  return res.json()
}

const DIRECTIONS = [
  { value: 'kch_es', label: 'Kichwa → Español' },
  { value: 'es_kch', label: 'Español → Kichwa' },
]

export default function App() {
  const [text, setText] = useState('')
  const [direction, setDirection] = useState('kch_es')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(false)

  async function onTranslate() {
    if (!text.trim()) return
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      setResult(await translate(text.trim(), direction))
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  function copy() {
    if (result) navigator.clipboard?.writeText(result.translation)
  }

  return (
    <div className="app">
      <header className="header">
        <h1>Traductor Kichwa <span className="sub">(referencia kichwa_ecuador)</span></h1>
        <p className="note">
          Motor contextual híbrido. No es un traductor Yanakona/Caquiona definitivo.
        </p>
      </header>

      <main className="card">
        <label className="field">
          <span>Dirección</span>
          <select value={direction} onChange={(e) => setDirection(e.target.value)}>
            {DIRECTIONS.map((d) => (
              <option key={d.value} value={d.value}>{d.label}</option>
            ))}
          </select>
        </label>

        <label className="field">
          <span>Texto</span>
          <textarea
            rows={4}
            value={text}
            placeholder="Escribe aquí la frase a traducir…"
            onChange={(e) => setText(e.target.value)}
          />
        </label>

        <button className="btn" onClick={onTranslate} disabled={loading || !text.trim()}>
          {loading ? 'Traduciendo…' : 'Traducir'}
        </button>

        {error && <p className="error">{error}</p>}

        {result && (
          <section className="result">
            <div className="result-row">
              <span className="result-label">Traducción</span>
              <span className="translation">{result.translation}</span>
            </div>

            <div className="meta">
              <span className="chip">confianza: {result.confidence}</span>
              <span className="chip">evidencia: {result.evidence}</span>
              <span className="chip">método: {result.method}</span>
              {result.inferred && <span className="chip warn">inferido</span>}
            </div>

            {result.analysis && (
              <div className="analysis">
                <span className="result-label">Análisis</span>
                <p>respaldo: {result.analysis.porcentaje_respaldado ?? '—'}%</p>
                <p>reglas: {(result.analysis.reglas || []).join(', ') || '—'}</p>
              </div>
            )}

            {result.unsupported && result.unsupported.length > 0 && (
              <div className="unsupported">
                <span className="result-label">Sin evidencia</span>
                <div className="chips">
                  {result.unsupported.map((u) => (
                    <span key={u} className="chip bad">{u}</span>
                  ))}
                </div>
              </div>
            )}

            <button className="btn ghost" onClick={copy}>Copiar traducción</button>
          </section>
        )}
      </main>

      <footer className="footer">
        provenance: kichwa_ecuador · los datos Caquiona/Yanakona, si existen, tienen prioridad
      </footer>
    </div>
  )
}
