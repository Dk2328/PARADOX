import { lazy, Suspense, memo, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import type {Binding} from './Verification'
import { AlertTriangle, ArrowRight, Check, CircleCheck, Download, Focus, GitBranch, Pause, Pencil,
  Play, RotateCcw, Save, ScanSearch, SkipBack, SkipForward, X } from 'lucide-react'
import { limits, type Axis, type Building } from '../model'
import { paradox, type Check as Measurement, type Evidence, type Report, type Status } from './client'
import { WitnessView, type Overlay } from './Visual'
import { Multiverse } from '../repair/Multiverse'
import './viewer.css'

const Stage = memo(WitnessView)
const Verification=lazy(()=>import('./Verification'))

type Props = {
  report: Report
  close: () => void
  focus: (overlay: Overlay) => void
  show: (report: Report) => void
  saved: () => void
}
type Tab = 'Findings' | 'Execution' | 'Run details' | 'Save' | 'Edit'
export const statuses: Record<Status, string> = {
  confirmed: 'Confirmed violation', satisfied: 'Satisfied', verified: 'Verified within supported domain',
  not_found: 'No violation found', invalid: 'Invalid execution', unsupported: 'Unsupported',
  not_applicable: 'Not applicable', inconclusive: 'Inconclusive', cancelled: 'Cancelled',
}
const method = (value: string) => ({
  boundary: 'Boundary-guided search', random: 'Seeded random search', z3: 'Z3 symbolic search',
  concrete: 'Interpreter execution',
}[value] ?? value)
const axes: Record<Axis, string> = {
  width: 'Width', height: 'Height', depth: 'Depth', x: 'Position X', z: 'Position Z', rotation: 'Rotation',
}
const keys = Object.keys(axes) as Axis[]
const fmt = (n: number | string | null, unit = '') => typeof n === 'number'
  ? Number(n.toFixed(8)) + (unit === 'm' ? ' m' : unit) : n ?? '—'
const message = (e: unknown) => e instanceof Error ? e.message : 'The request failed.'
const state = (n: number) => n ? 'Step ' + n : 'Input'
const tone = (status?: string) => status === 'violated' || status === 'confirmed' ? 'danger' :
  status === 'satisfied' || status === 'verified' ? 'pass' : 'warn'

function download(report: Report) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' }))
  const a = document.createElement('a')
  a.href = url
  a.download = 'paradox-' + report.id + '.json'
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function RunDetails({ report: r }: { report: Report }) {
  const { budget: b, domain: d } = r
  return <div className="pv-list">
    <h3>Analysis</h3>
    {r.reason && <p>{r.reason}</p>}
    <dl>
      <dt>Recorded</dt><dd>{new Date(r.createdAt).toLocaleString()}</dd>
      <dt>Requested</dt><dd>{method(r.requested)}</dd>
      <dt>Executed</dt><dd>{method(r.method)}</dd>
      <dt>Concrete inputs</dt><dd>{r.tested} · {r.valid} valid</dd>
      <dt>Duration</dt><dd>{Number(r.elapsedMs.toFixed(3))} ms</dd>
      <dt>Replay validated</dt><dd>{r.replayed ? 'Yes' : !r.trace ? 'No trace' : 'No'}</dd>
      {r.sceneRevision != null && <><dt>City revision</dt><dd>{r.sceneRevision}</dd></>}
      <dt>Targets</dt><dd>{r.targets?.join(', ') ?? 'All input buildings'}</dd>
      <dt>Maximum pairs</dt><dd>{b.maxPairs.toLocaleString()}</dd>
    </dl>
    {d && <>
      <h3>Integer input domain</h3>
      <dl>
        {keys.map(k => <div key={k}><dt>{axes[k]}</dt><dd>{d[k].join(' … ')}{k === 'rotation' ? '°' : ' m'}</dd></div>)}
        <dt>Categories</dt><dd>{d.categories.join(', ')}</dd>
        <dt>Fixed ID and colour</dt><dd>{r.templates.map(t=>t.id+' · '+t.color).join(', ')}</dd>
      </dl>
      <h3>Search budget</h3>
      <dl>
        <dt>Candidate limit</dt><dd>{b.candidates}</dd>
        <dt>Time limit</dt><dd>{b.timeoutMs} ms</dd>
        <dt>Solver limit</dt><dd>{b.solverMs} ms{r.solverTimeout && ' · Timed out'}</dd>
        <dt>Random seed</dt><dd>{b.seed}</dd>
      </dl>
    </>}
    <h3>Requirements</h3>
    {r.rules.map(rule => <div key={rule.id}><b>{rule.name}</b> · v{rule.version}
      {rule.limit !== null && <p>{rule.field ?? 'clearance'} {rule.kind === 'max' ? '≤' : '≥'} {fmt(rule.limit, rule.field === 'rotation' ? '°' : 'm')}</p>}
      {rule.box && <p>X {rule.box.minX} … {rule.box.maxX} m · Z {rule.box.minZ} … {rule.box.maxZ} m</p>}
      <p>{rule.timing === 'each' ? 'Each step' : 'Final state'} · {rule.scope.category ??
        (rule.scope.ids.length ? rule.scope.ids.join(', ') : 'All buildings')}</p></div>)}
    {r.plan.versions.length > 0 && <><h3>Function versions</h3>
      {r.plan.versions.map(v => <p key={v.id + v.version}>{v.id} · v{v.version}</p>)}</>}
  </div>
}

// Window the native selector. A full city analysis can contain 40,000 observations.
function Picker({ report, index, pick }: { report: Report, index: number, pick: (i: number) => void }) {
  const size = 100
  const [query, filter] = useState('')
  const list = useMemo(() => {
    const rules = new Map(report.rules.map(r => [r.id, r.name]))
    const names = new Map(report.trace!.original.map(b => [b.id, b.name]))
    return report.trace!.outcomes.map(({ ruleId, step, check }, i) => {
      const buildings = check.ids.map(id => names.get(id) ?? id).join(' / ')
      const label = [i + 1, check.status.replace('_', ' '), buildings, rules.get(ruleId), state(step)].filter(Boolean).join(' · ')
      return { label, i, key: (label + ' ' + check.ids.join(' ')).toLowerCase() }
    })
  }, [report])
  const rows = useMemo(() => query.trim() ? list.filter(o => o.key.includes(query.trim().toLowerCase())) : list, [list, query])
  const position = rows.findIndex(o => o.i === index)
  const page = Math.max(0, Math.floor(position / size))
  const pages = Math.ceil(rows.length / size)
  return <div className="pv-picker">
    {list.length > 12 && <input type="search" aria-label="Filter observations" placeholder="Filter by building, requirement or status"
      value={query} onChange={e => filter(e.target.value)}/>}
    <div>
      <select aria-label="Observation" value={position < 0 ? '' : index} onChange={e => pick(Number(e.target.value))}>
        {position < 0 && <option value="" disabled>{rows.length ? 'Select a match' : 'No matches'}</option>}
        {rows.slice(page * size, (page + 1) * size).map(o => <option key={o.i} value={o.i}>{o.label}</option>)}
      </select>
      {pages > 1 && <select aria-label="Observation range" value={page}
        onChange={e => pick(rows[Number(e.target.value) * size].i)}>
        {Array.from({ length: pages }, (_, i) => <option key={i} value={i}>
          {i * size + 1}–{Math.min((i + 1) * size, rows.length)}</option>)}
      </select>}
    </div>
  </div>
}

function Measurements({ check }: { check: Measurement }) {
  return <div className="pv-metrics" data-tone={tone(check.status)}>
    <div>Actual<b>{fmt(check.actual, check.unit)}</b></div>
    <div>Required<b>{fmt(check.required, check.unit)}</b></div>
    <div>Violation<b>{fmt(check.magnitude, check.unit)}</b></div>
  </div>
}

function Changes({ original, previous, current }: { original: Building[], previous: Building[], current: Building[] }) {
  return original.map((b, i) => <div key={b.id}>
    <b>{b.name}</b> · {b.category}
    <table>
      <thead><tr><th>Property</th><th>Input</th><th>Previous</th><th>Current</th></tr></thead>
      <tbody>{keys.map(k => {
        const unit = k === 'rotation' ? '°' : 'm'
        return <tr key={k}><td>{axes[k]}</td>
          <td>{fmt(b[k], unit)}</td><td>{fmt(previous[i][k], unit)}</td>
          <td data-changed={b[k] !== current[i][k]}>{fmt(current[i][k], unit)}</td></tr>
      })}
      {b.color !== current[i].color && <tr><td>Colour</td><td>{b.color}</td>
        <td>{previous[i].color}</td><td data-changed>{current[i].color}</td></tr>}</tbody>
    </table>
  </div>)
}

function Execution({ report, ids, step, jump }: {
  report: Report, ids: string[], step: number, jump: (n: number) => void
}) {
  const { plan, trace } = report
  return <>
    <h3><GitBranch/>Program and trace</h3>
    {!plan.blocks.length && <p>The check uses the unmodified input. No program ran.</p>}
    {plan.blocks.map((block, i) => {
      const frame = trace?.frames[i]
      const linked = report.rules.filter(c => block.constraints.includes(c.id))
      return <div key={i} className="pv-block" data-current={i + 1 === step}>
        {frame?<button type="button" onClick={() => jump(i + 1)}>{i + 1} · {block.name}</button>:
          <b>{i + 1} · {block.name}</b>}
        <pre>{block.pseudocode}</pre>
        <p>Reads {block.reads.join(', ') || '—'} · Writes {block.writes.join(', ') || '—'}</p>
        {linked.length > 0 && <p>Touches {linked.map(c => c.name).join(', ')}</p>}
        {frame && ids.map(id => <div key={id} className="pv-trace">
          <strong>{frame.after.find(b => b.id === id)?.name}</strong>
          {frame.steps[id]?.map((s, n) =>
            <div key={n}>{s.op} · {s.expression} <ArrowRight size={11}/> {s.result}</div>) ??
            <p>Outside the transformation targets</p>}
        </div>)}
      </div>
    })}
    {plan.blocks.length > 1 && <>
      <h3>Shared properties</h3>
      {!plan.dependencies.length && <p>No shared properties between these steps.</p>}
      {plan.dependencies.map(d => <p key={d.fromIndex + '-' + d.toIndex}>
        {d.fromIndex + 1} → {d.toIndex + 1} · {d.shared.join(', ')}
        {d.properties.length ? ' · Writes ' + d.properties.join(', ') : ' · Read only'}</p>)}
    </>}
  </>
}

function EditInputs({ initial, run, busy }: { initial: Building[], run: (values: Building[]) => void, busy: boolean }) {
  const [buildings, set] = useState(initial)
  return <form className="pv-list" onSubmit={e => { e.preventDefault(); run(buildings) }}>
    <h3>Edit hypothetical inputs</h3>
    <p>The view shows the recorded inputs until you run the edited values. The city stays unchanged.</p>
    {buildings.map((b, i) => <fieldset key={b.id}><legend>{b.name}</legend>
      {keys.map(k => <label key={k}>{axes[k]} ({k === 'rotation' ? '°' : 'm'})
        <input type="number" required step="any" min={limits[k][0]} max={limits[k][1]}
          aria-label={b.name + ' ' + axes[k]} value={Number.isFinite(b[k]) ? b[k] : ''}
          onChange={e => set(buildings.map((item, j) => i === j ? { ...b, [k]: e.target.valueAsNumber } : item))}/>
      </label>)}
    </fieldset>)}
    <button className="primary" disabled={busy}><Play size={15}/>Run edited inputs</button>
  </form>
}

export function Viewer(props: Props) {
  const [repair,setRepair] = useState<number|null>(null)
  const [binding,verify]=useState<Binding>()
  const [checked,confirm]=useState<Binding&{label:string}>()
  return repair===null ? <ReportDialog key={props.report.id} {...props} generate={setRepair}/> :
    <><Multiverse report={props.report} index={repair} close={()=>setRepair(null)} applied={props.close}
      onVerify={(runId,candidateId)=>verify({runId,candidateId})} verification={checked}/>
      {binding&&<Suspense fallback={null}><Verification binding={binding} confirmed={confirm} close={()=>verify(undefined)}/></Suspense>}</>
}

function ReportDialog({ report, close, focus, show, saved, generate }: Props & {generate:(index:number)=>void}) {
  const { trace, plan, status } = report
  const ref = useRef<HTMLDialogElement>(null!)
  const [index, select] = useState(0)
  const row = trace?.outcomes[index]
  const [step, move] = useState(row?.step ?? 0)
  const [playing, play] = useState(false)
  const [panel, setPanel] = useState<Tab>(row ? 'Findings' : 'Execution')
  const [data, setData] = useState<{ index: number, value?: Evidence, error?: string }>()
  const [attempt, retry] = useState(0)
  const [busy, wait] = useState(false)
  const [warning, warn] = useState('')
  const [notice, notify] = useState('')
  const [name, rename] = useState(plan.name.slice(0, 100))
  const [regression, mark] = useState(false)
  const violations = useMemo(() => trace?.outcomes.filter(o => o.check.status === 'violated').length, [trace])
  const steps = trace?.frames.length ?? 0
  const evidence = data?.index === index ? data : null
  const info = evidence?.value
  const constraint = report.rules.find(c => c.id === row?.ruleId)
  const check = row?.step === step ? row.check : info?.samples[step] ?? null
  const stages = useMemo(() => {
    if (!trace || !row?.check.ids.length) return null
    const ids = new Set(row.check.ids)
    const groups = [trace.original, ...trace.frames.map(f => f.after)].map(group => group.filter(b => ids.has(b.id)))
    return { groups, frame: groups.flat() }
  }, [trace, row])
  const overlay = stages && constraint && stages.groups[0].length ? {
    original: stages.groups[0], current: stages.groups[step], frame: stages.frame, constraint, check,
  } : null
  const tabs: Tab[] = [...(row ? ['Findings' as const] : []), 'Execution', ...(overlay ? ['Run details' as const] : [])]
  const tab = (next: Tab) => { setPanel(next); warn(''); notify('') }
  const jump = (n: number) => { play(false); move(n) }

  useLayoutEffect(() => {
    const dialog = ref.current
    dialog.showModal()
    return () => dialog.close()
  }, [])
  useEffect(() => {
    if (!row) return
    let live = true
    paradox.evidence(report.id, index).then(value => {
      if (live) setData({ index, value })
    }).catch(e => { if (live) setData({ index, error: message(e) }) })
    return () => { live = false }
  }, [report.id, row, index, attempt])
  useEffect(() => {
    if (!playing) return
    if (step >= steps) { play(false); return }
    const timer = setTimeout(() => move(step + 1), 1250)
    return () => clearTimeout(timer)
  }, [playing, step, steps])

  async function run(inputs?: Building[]) {
    wait(true); warn(''); notify(''); play(false)
    try {
      const next = await paradox.replay(report.id, inputs)
      if (ref.current?.open) show(next)
    } catch (e) { warn(message(e)) }
    finally { wait(false) }
  }
  async function save() {
    wait(true); warn('')
    try {
      await paradox.save(report.id, name.trim(), regression)
      saved()
      tab(tabs[0])
      notify(regression ? 'Regression saved' : 'Report saved')
    } catch (e) { warn(message(e)) }
    finally { wait(false) }
  }

  const active = tone(status)
  const StatusIcon = active === 'danger' ? AlertTriangle : active === 'pass' ? CircleCheck : ScanSearch
  return <dialog className="pv-viewer" aria-label="Paradox Chamber report" ref={ref} data-tone={active}
    onKeyDown={e => e.stopPropagation()} onCancel={e => { e.preventDefault(); close() }}>
    <div className="pv-heading">
      <div className="pv-symbol"><StatusIcon size={21}/></div>
      <div className="pv-title"><h3>Paradox Chamber · {report.mode}</h3><h2 title={plan.name}>{plan.name}</h2></div>
      <button className="secondary" onClick={() => download(report)} aria-label="Export JSON">
        <Download size={14}/><span>Export JSON</span></button>
      <button className="secondary" onClick={() => tab('Save')} disabled={busy} aria-label="Save report">
        <Save size={14}/><span>Save report</span></button>
      <button className="icon" aria-label="Close report" onClick={close}><X/></button>
    </div>
    <div className="pv-verdict">
      <strong>{statuses[status]}</strong>
      {trace && <span>{violations} violated · {trace.outcomes.length.toLocaleString()} {trace.outcomes.length===1?'observation':'observations'}</span>}
      <span>{method(report.method)}</span>
      <span>{report.method==='z3' && !report.tested ? '0 concrete proposals' : report.tested+' tested · '+report.valid+' valid'}</span>
      <span>{Number(report.elapsedMs.toFixed(2))} ms</span>
      {report.replayed && <span><Check size={13}/>Replay validated</span>}
    </div>
    <div className="pv-body">
      {overlay && stages ? <div className="pv-stage">
        <div className="pv-targets">
          <span>{overlay.original.map(b => b.name).join('  /  ')}</span>
          {report.mode === 'city' && <button disabled={!check} onClick={() => focus(overlay)}>
            <Focus size={14}/>Focus in city</button>}
        </div>
        <Stage {...overlay}/>
        <div className="pv-transport">
          {steps > 0 && <>
            <button className="icon" aria-label="Previous step" disabled={!step} onClick={() => jump(step - 1)}><SkipBack/></button>
            <button className="icon" aria-label={playing ? 'Pause trace' : 'Play trace'}
              onClick={() => { if (step === steps) move(0); play(!playing) }}>{playing ? <Pause/> : <Play/>}</button>
            <button className="icon" aria-label="Next step" disabled={step === steps} onClick={() => jump(step + 1)}><SkipForward/></button>
          </>}
          <div>
            <div><b>{state(step)}{step > 0 && ' · ' + plan.blocks[step - 1].name}</b>
              <span>{step} / {steps}</span></div>
            {steps > 0 && <input type="range" aria-label="Execution step" value={step} min={0} max={steps}
              onChange={e => jump(e.target.valueAsNumber)}/>}
          </div>
        </div>
      </div> : <div className="pv-scroll pv-summary"><RunDetails report={report}/></div>}
      <div className="pv-inspector">
        <div className="pv-tabs">{tabs.map(t => <button key={t} aria-pressed={panel === t}
          onClick={() => tab(t)}>{t}</button>)}</div>
        <div key={panel} className="pv-scroll pv-list">
          {warning && <p role="alert">{warning}</p>}
          {notice && <p role="status"><Check size={14}/>{notice}</p>}
          {panel === 'Findings' && row && constraint && <>
            <Picker report={report} index={index} pick={i => { select(i); jump(trace!.outcomes[i].step) }}/>
            <div className="pv-rule"><h2>{constraint.name}</h2>
              <span data-tone={tone(row.check.status)}>{row.check.status.replace('_', ' ')}</span></div>
            {constraint.description && <p>{constraint.description}</p>}
            {check && <>
              <p>{state(step)} · {check.detail}{step !== row.step && constraint.timing === 'final' && ' · Diagnostic only'}</p>
              <Measurements check={check}/>
            </>}
            {step !== row.step && <button className="pv-link" onClick={() => jump(row.step)}>
              Return to reported {state(row.step).toLowerCase()} <ArrowRight size={12}/></button>}
            {info ? <>
              <div className="pv-explain">
                <p>{info.explanation}</p>
                {info.firstStep != null && <button onClick={() => jump(info.firstStep!)}>
                  First violation · {state(info.firstStep)}</button>}
                {info.contributors.length > 0 && <div>Contributors {info.contributors.map(n =>
                  <button key={n} onClick={() => jump(n)} title={plan.blocks[n - 1].name}>{n}</button>)}</div>}
              </div>
            </> : evidence?.error ? <p role="alert">{evidence.error} <button className="pv-link"
              onClick={() => retry(attempt + 1)}>Retry</button></p> : <p>Loading execution evidence…</p>}
            {overlay && stages && <Changes original={overlay.original}
              previous={stages.groups[Math.max(0, step - 1)]} current={overlay.current}/>}
            {report.reason && overlay && <p>{report.reason}</p>}
          </>}
          {panel === 'Run details' && <RunDetails report={report}/>}
          {panel === 'Execution' && <Execution report={report} step={step} ids={row?.check.ids ?? []} jump={jump}/>}
          {panel === 'Edit' && trace && <EditInputs initial={trace.original} run={run} busy={busy}/>}
          {panel === 'Save' && <form className="pv-list" onSubmit={e => { e.preventDefault(); void save() }}>
            <h3>Save analysis</h3>
            <label>Report name<input required maxLength={100} value={name} onChange={e => rename(e.target.value)}/></label>
            {status === 'confirmed' && report.replayed && <label className="pv-checkbox">
              <input type="checkbox" checked={regression} onChange={e => mark(e.target.checked)}/>Save as regression</label>}
            <button className="primary" disabled={busy || !name.trim()}><Save size={15}/>Save</button>
          </form>}
        </div>
        {status==='confirmed' && report.replayed && row?.check.status==='violated' &&
          <button className="secondary pv-repairs" disabled={busy} onClick={()=>generate(index)}>
            <GitBranch size={15}/>Generate Repairs<ArrowRight size={14}/>
          </button>}
        {trace && <div className="pv-actions">
          {report.mode !== 'city' && trace.original.length <= 2 && <button className="secondary" disabled={busy}
            onClick={() => { play(false); tab('Edit') }}><Pencil size={14}/>Edit inputs</button>}
          <button className="primary" disabled={busy} onClick={() => run()}><RotateCcw size={14}/>Replay</button>
        </div>}
      </div>
    </div>
  </dialog>
}
