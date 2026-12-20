import { useState } from 'react'
import { ArrowRight, Check, ChevronRight } from 'lucide-react'
import type { Report, Check as Measurement, Constraint } from '../paradox/client'
import type { Candidate, Result, Inspection, Preview } from './client'
import type { Track } from './Comparison'

const strategies: Record<string, string> = {
  reorder:'Reorder functions', constant:'Change a constant', parameter:'Adjust a parameter',
  expression:'Replace an expression', condition:'Add a condition', insert:'Insert a correction',
  move:'Move buildings', resize:'Resize buildings', combined:'Combined changes',
}
const statuses = { validated:'Validated repairs', no_repair:'No repair found', inconclusive:'Inconclusive',
  unsupported:'Unsupported', cancelled:'Cancelled' }
export const strategy = (c: Candidate) => strategies[c.strategy] ?? c.strategy
export const cost = (n: number | null) => n === null ? '—' : Number(n.toFixed(6))
const format = (value: Measurement['actual'], unit: string) => typeof value === 'number'
  ? cost(value) + (unit === 'm' ? ' m' : unit) : value ?? '—'

function Card({ item, pick, active }: { item: Candidate, pick: () => void, active: boolean }) {
  return <button className="rm-card" aria-pressed={active} onClick={pick}>
    <strong>{item.rank ? '#' + item.rank + ' · ' : ''}{strategy(item)}</strong>
    {item.rank && <span>Cost {cost(item.cost)}</span>}
    <div>{item.status === 'validated' ? item.edits.join(' · ') : item.reason}</div>
    <small>{item.method} · {item.status} · {item.testsPassed} tests passed</small>
    <ChevronRight size={13}/>
  </button>
}

export function Alternatives({ result: r, selected, choose }: {
  result: Result, selected?: Candidate, choose: (candidate: Candidate) => void
}) {
  const valid = r.candidates.filter(c => c.status === 'validated').sort((a, b) => a.rank! - b.rank!)
  return <div className="rm-results">
    <div className="rm-section">
      <h2>{statuses[r.status]} · {valid.length}</h2>
      <p>{r.candidates.length} candidates · {Math.round(r.elapsedMs)} ms · {r.counterexamples} additional counterexamples</p>
      {r.firstMs !== null && <p>First validated repair at {Math.round(r.firstMs)} ms</p>}
      {r.solverTimeout && <p>Solver timeout reached.</p>}
      {r.truncated && <p>Search stopped at its configured limit.</p>}
      {r.notes.map((note, i) => <p key={i}>{note}</p>)}
      {valid.length > 0 && <p>Lower cost ranks first. Validation covers the declared tests only.</p>}
    </div>
    {(['validated', 'provisional', 'rejected'] as const).map(status => {
      const list = status === 'validated' ? valid : r.candidates.filter(c => c.status === status)
      const cards = list.map(c => <Card key={c.id} item={c} pick={() => choose(c)} active={selected?.id === c.id}/>)
      return status === 'validated' ? cards : list.length ? <details key={status}>
        <summary>{status === 'rejected' ? 'Rejected' : 'Provisional'} · {list.length}</summary>
        {cards}
      </details> : null
    })}
  </div>
}

function Reading({ check, label }: { check: Measurement, label: string }) {
  return <div className="rm-reading" data-check={check.status}>
    <b>{label}</b><span>Actual {format(check.actual, check.unit)}</span>
    <span>Required {format(check.required, check.unit)}</span>
    <strong>{check.status === 'violated' ? 'Violation ' + format(check.magnitude, check.unit) : check.status.replace('_', ' ')}</strong>
  </div>
}

export function Inspector({ report, row, rule, result, selected: c, inspection, left, right, preview, focus, reference, other }: {
  report: Report, row: Measurement, rule: Constraint, result?: Result, selected?: Candidate,
  inspection?: Inspection, left: Track, right?: Track, preview: boolean
  focus: string, reference?: Track, other?: Candidate
}) {
  const [view, tab] = useState('Outcome')
  const final = right?.stages.at(-1)
  const alternate = reference?.stages.at(-1)
  const first = left.stages[0].buildings
  const original = left.stages.at(-1)!.buildings
  const prior = preview ? left.stages.at(-1)!.check : row
  const checks = inspection?.trace.outcomes ?? []
  return <div className="rm-audit">
    <div className="rm-tabs">{['Outcome','Program','Validation','Cost','Trace'].map(label =>
      <button key={label} aria-pressed={view === label} onClick={() => tab(label)}>{label}</button>)}</div>
    <div className="rm-audit-scroll" key={view + c?.id + preview}>
      {view === 'Outcome' && <>
        <h2>{rule.name}</h2>
        <p>{prior?.detail ?? row.detail}</p>
        {prior && <Reading check={prior} label={preview ? 'City program' : 'Original'}/>}
        {alternate?.check && <Reading check={alternate.check} label={reference!.title}/>}
        {final?.check && <Reading check={final.check} label={right!.title}/>}
        {focus && <p className="rm-selected">{first.find(b => b.id === focus)?.name} · final properties</p>}
        <table><thead><tr><th>Building</th><th>Input</th><th>{left.title}</th>
          {reference && <th>{reference.title}</th>}{final && <th>{right!.title}</th>}</tr></thead>
          <tbody>{first.flatMap((a, i) => {
            if (focus && a.id !== focus) return []
            const b = original[i], d = final?.buildings.find(item => item.id === b.id)
            const alt = alternate?.buildings.find(item => item.id === b.id)
            const items = [a, b, ...(alt ? [alt] : []), ...(d ? [d] : [])]
            return (['width','height','depth','x','z','rotation','color'] as const).filter(k =>
              focus || items.some(item => item[k] !== b[k])).map(k =>
              <tr key={a.id + k} data-inspect={!!focus}><td>{a.name} · {k}</td>
                {items.map((item, n) => <td key={n} data-edit={n >= 2 && item[k] !== b[k]}>
                  {format(item[k], k === 'rotation' ? '°' : 'm')}</td>)}</tr>)
          })}</tbody>
        </table>
        {c && <p className="rm-amber">{c.edits.join(' · ')}</p>}
      </>}
      {view === 'Program' && <>
        <div className="rm-code">
          <div><h3>Original program</h3>{report.plan.blocks.map((b, i) =>
            <pre key={i}><b>{i + 1} · {b.name}</b>{'\n'}{b.pseudocode}</pre>)}</div>
          {c && <div><h3>Proposed program</h3>{c.pseudocode.map((code, i) => {
            const op = c.operations[i]
            return <pre key={i} data-edit={op?.origin !== i || code !== report.plan.blocks[i]?.pseudocode}>
              <b>{i + 1} · {op?.name}{op?.ids && ' · ' + op.ids.join(', ')}</b>{'\n'}{code}</pre>
          })}</div>}
        </div>
        {c?.edits.map((edit, i) => <p key={i}>{edit}</p>)}
        {c && Object.entries(c.parameters).map(([key, n]) => <p key={key}>{key} = {n}</p>)}
      </>}
      {view === 'Validation' && <>
        <h2>{c ? c.status + ' · ' + c.method : 'Original contradiction'}</h2>
        {c && <>
          <p>{c.reason}</p>
          <p>{c.replayed ? 'Interpreter replay passed' : 'Replay unconfirmed'} · {c.testsPassed} tests passed · {c.evidencePassed} / {result?.evidenceCount} protected examples passed</p>
          {c.limitations.map((item, i) => <p key={i}>{item}</p>)}
          {c.counterexample.map(b => <p key={b.id}>Failing input · {b.name} · {b.width} × {b.depth} × {b.height} m · ({b.x}, {b.z}) · {b.rotation}°</p>)}
          <p>{c.affected.length} affected · {c.affected.map(id => report.trace!.original.find(b => b.id === id)?.name ?? id).join(', ')}</p>
        </>}
        {inspection?.rules.map(rule => {
          const found = checks.filter(o => o.ruleId === rule.id)
          const passed = found.filter(o => o.check.status === 'satisfied').length
          return <p key={rule.id}>{passed > 0 && passed === found.length && <Check size={12}/>}
            {rule.name} · {passed} / {found.length} satisfied
            {found.some(o => o.check.status === 'not_applicable') && ' · Includes out-of-scope inputs'}</p>
        })}
        {!inspection && <Reading check={row} label="Original"/>}
      </>}
      {view === 'Cost' && (c && c.rank != null ? <div className="rm-costs">
        <h2>Rank {c.rank} · Cost {cost(c.cost)}</h2>
        <p>Only validated alternatives are ranked. Smaller costs indicate less change under the selected weights.</p>
        {[c, ...(other ? [other] : [])].map(item => <div key={item.id}>
          <h3>#{item.rank} · {strategy(item)} · <b>Cost {cost(item.cost)}</b></h3>
          <div className={item === c ? 'rm-breakdown' : 'rm-other-cost'}>{Object.entries(item.breakdown).map(([k, v]) =>
            <div key={k}>{k}<strong>{cost(v)}</strong></div>)}</div>
        </div>)}
        {result && <p>Weights · {Object.entries(result.policy.weights).map(([k, n]) => k + ' ' + n).join(' · ')}</p>}
      </div> : <p>Choose a validated repair to inspect its ranking.</p>)}
      {view === 'Trace' && <div className="rm-code">
        {[preview ? (inspection as Preview).originalTrace : report.trace!, ...(inspection ? [inspection.trace] : [])].map((trace, side) =>
          <div key={side}><h3>{side ? preview ? 'City preview' : 'Repair' : 'Original trace'}</h3>
            {trace.frames.map((frame, i) => <div key={i}><b>Step {i + 1}</b>
              {(side ? final?.buildings ?? [] : first).map(b =>
                <div key={b.id}>{b.name}{frame.steps[b.id]?.map((s, n) =>
                  <p key={n}>{s.op} · {s.expression} <ArrowRight size={11}/> {s.result}</p>) ?? ' · Unchanged'}</div>)}
            </div>)}
          </div>)}
      </div>}
    </div>
  </div>
}
