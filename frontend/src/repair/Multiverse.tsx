import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { ArrowLeft, Check, Eye, GitBranch, History, Save, Search, ShieldCheck, X } from 'lucide-react'
import { scene } from '../intelligence/client'
import { useEditor } from '../store'
import type { Scene } from '../model'
import type { Report } from '../paradox/client'
import { repair, type Candidate, type Config, type Entry, type Inspection, type Job, type Policy,
  type Preview, type Result } from './client'
import { Comparison, track } from './Comparison'
import { Alternatives, Inspector, strategy } from './Inspector'
import { PolicyForm } from './PolicyForm'
import './multiverse.css'

interface Props {
  report: Report, index: number, close: () => void, applied: () => void
  onVerify?: (runId: string, candidateId: string) => void
  verification?: { runId: string, candidateId: string, label: string }
}
type Page = 'Policy' | 'Alternatives' | 'History' | 'Save' | 'Preview'
type Session = { token?: number, report: Report, index: number, result?: Result, candidate?: string }
type Live = { snapshot: Scene, response: Preview }
const errorText = (e: unknown) => e instanceof Error ? e.message : 'Repair request failed.'
const best = (r?: Result) => r?.candidates.find(c => c.rank === 1)

export function Multiverse(props: Props) {
  const [session, open] = useState<Session>({ report: props.report, index: props.index })
  return <Workspace key={session.token ?? 0} {...props} {...session} open={next => open({ ...next, token: (session.token ?? 0) + 1 })}/>
}

function Workspace({ report, index, result: initial, candidate, close, applied, open, onVerify, verification }:
  Props & Session & { open: (s: Session) => void }) {
  const modal = useRef<HTMLDialogElement>(null!)
  const [page, pageTo] = useState<Page>(initial ? 'Alternatives' : 'Policy')
  const [config, configure] = useState<Config>()
  const [policy, change] = useState<Policy | undefined>(initial?.policy)
  const [policyError, problem] = useState('')
  const [job, update] = useState<Job>()
  const [result, finish] = useState(initial)
  const [selected, select] = useState(initial?.candidates.find(c => c.id === candidate) ?? best(initial))
  const [replay, inspected] = useState<Inspection>()
  const [comparison, compare] = useState<Inspection>()
  const [building, pick] = useState('')
  const [pending, wait] = useState('')
  const [error, fail] = useState('')
  const [notice, notify] = useState('')
  const [entries, history] = useState<Entry[]>([])
  const [name, rename] = useState('')
  const [targets, map] = useState<string[]>([])
  const [preview, previewing] = useState<Live>()
  const buildings = useEditor(s => s.buildings)
  const revision = useEditor(s => s.revision)
  const demonstrations = useEditor(s => s.demonstrations)
  const blocked = useEditor(s => !!(s.busy || s.original || s.placing))
  const input = report.trace!.original
  const city = report.mode === 'city' || input.length > 2
  const row = report.trace!.outcomes[index]
  const rule = report.rules.find(r => r.id === row.ruleId)!
  const inspectedCandidate = replay?.candidate.id === selected?.id ? replay : undefined
  const others = result?.candidates.filter(c => c.status === 'validated' && c.id !== selected?.id) ?? []
  const inspection = preview?.response ?? inspectedCandidate
  const stale = !!preview && (preview.snapshot.revision !== revision ||
    preview.snapshot.buildings !== buildings || preview.snapshot.demonstrations !== demonstrations)
  const ready = !!(selected?.status === 'validated' && inspectedCandidate)
  const busy = !!pending || !!job
  const originalNames = useMemo(() => report.plan.blocks.map(b => b.name), [report])
  const ids = useMemo(() => preview && !city ? row.check.ids.map(id =>
    targets[input.findIndex(b => b.id === id)]) : row.check.ids, [preview, city, row, input, targets])
  const focus = ids.includes(building) ? building : ''
  const left = useMemo(() => {
    if (preview) {
      return track('Original program', preview.response.originalTrace, rule, ids, originalNames)
    }
    return track('Violation', report.trace!, rule, ids, originalNames, [], row.step)
  }, [report, preview, rule, ids, originalNames, row.step])
  const right = useMemo(() => inspection && track(preview ? 'City preview' : 'Repair #' + inspection.candidate.rank,
    inspection.trace, rule, ids, inspection.candidate.operations.map(op => op.name)), [inspection, preview, rule, ids])
  const reference = useMemo(() => !preview && right && comparison ? track('Repair #' + comparison.candidate.rank,
    comparison.trace, rule, ids, comparison.candidate.operations.map(op => op.name)) : undefined,
    [preview, right, comparison, rule, ids])
  function navigate(next: Page) {
    pageTo(next); fail(''); notify(''); previewing(undefined)
  }
  function leave() {
    if (pending === 'Applying' || pending === 'Starting search') return
    if (job?.state === 'running') void repair.cancel(job.id).catch(() => {})
    close()
  }
  function choose(c?: Candidate) {
    if (c && inspectedCandidate?.candidate.id === c.id) return
    if (!c || c.id === comparison?.candidate.id || c.status !== 'validated') compare(undefined)
    pick('')
    select(c && c === selected ? { ...c } : c); inspected(undefined); fail(''); notify('')
  }
  useLayoutEffect(() => {
    const dialog = modal.current
    dialog.showModal()
    return () => dialog.close()
  }, [])
  useEffect(() => {
    let active = true
    repair.config(report.id).then(c => {
      if (active) { configure(c); change(old => old ?? c.policy) }
    }).catch(e => { if (active) problem(errorText(e)) })
    return () => { active = false }
  }, [report.id])
  useEffect(() => {
    if (!result || selected?.status !== 'validated') return
    let active = true
    repair.inspect(result.id, selected.id).then(info => {
      if (active) inspected(info)
    }).catch(e => { if (active) fail(errorText(e)) })
    return () => { active = false }
  }, [result, selected])
  useEffect(() => {
    if (!job || pending) return
    let active = true
    const timer = setTimeout(async () => {
      try {
        if (job.state === 'running') {
          const next = await repair.job(job.id)
          if (active) update(next)
          return
        }
        if (job.resultId) {
          const next = await repair.result(job.resultId)
          if (active) { finish(next); choose(best(next)); navigate('Alternatives') }
        } else if (job.state === 'cancelled') notify('Search cancelled')
        else fail(job.error || 'Search ended without a result.')
        if (active) update(undefined)
      } catch (e) { if (active) { update(undefined); fail(errorText(e)) } }
    }, job.state === 'running' ? 300 : 0)
    return () => { active = false; clearTimeout(timer) }
  }, [job, pending])

  async function task(label: string, fn: () => Promise<void>) {
    if (pending) return
    wait(label); fail(''); notify('')
    try { await fn() } catch (e) { fail(errorText(e)) } finally { wait('') }
  }
  const start = () => task('Starting search', async () => {
    if (!policy || job) return
    const next = await repair.start(report.id, index, policy)
    finish(undefined); choose(); update(next)
  })
  const viewHistory = () => task('Loading runs', async () => {
    const runs = await repair.history()
    history(runs); navigate('History')
  })
  const resume = (id: string, cid?: string) => task('Opening repair', async () => {
    const [result, source] = await Promise.all([repair.result(id), repair.original(id)])
    if (modal.current?.open) open({ result, index: result.index, report: source, candidate: cid })
  })
  const save = () => task('Saving version', async () => {
    const version = await repair.save(result!.id, selected!.id, name.trim())
    navigate('Alternatives')
    notify('Saved ' + version.name + ' · v' + version.version + (version.functionId ? ' in Function DNA' : ' in repair history'))
  })
  const prepare = () => {
    const active = useEditor.getState().selected
    const choices = [...buildings].sort((a, b) => Number(b.id === active) - Number(a.id === active))
    map(city ? [] : input.map((_, i) => choices[i]?.id ?? ''))
    pick(''); navigate('Preview')
  }
  const verify = () => task('Checking city', async () => {
    const snapshot = scene()
    const response = await repair.preview(result!.id, selected!.id, snapshot, city ? null : targets)
    previewing({ snapshot, response })
  })
  const apply = () => task('Applying', async () => {
    if (!preview || stale || blocked || !preview.response.changes.length || !ready) return
    useEditor.setState({ busy: 'Applying' })
    try {
      const out = await repair.apply(result!.id, selected!.id, scene(), preview.response.id)
      useEditor.getState().acceptProgram(out.scene, out.changes)
      applied()
    } catch (e) {
      useEditor.setState({ busy: null })
      previewing(undefined)
      throw e
    }
  })

  return <dialog ref={modal} className="rm-dialog" aria-label="Repair Multiverse" onKeyDown={e => e.stopPropagation()}
    onCancel={e => { e.preventDefault(); leave() }}>
    <div className="rm-header">
      <div className="rm-emblem"><GitBranch size={21}/></div>
      <div><h2>Repair Multiverse</h2><p>{report.plan.name} · {rule.name}</p></div>
      <button className="secondary" disabled={busy} onClick={leave}><ArrowLeft size={15}/>Back to report</button>
      <button className="icon" aria-label="Close repairs" disabled={busy} onClick={leave}><X/></button>
    </div>
    <div className="rm-body">
      <div className="rm-main">
        <Comparison left={left} right={right} reference={reference} constraint={rule} focus={focus} pick={pick}
          session={preview?.response.id ?? (selected?.id ?? report.id) + (comparison?.candidate.id ?? '')}/>
        <Inspector report={report} row={row.check} rule={rule} result={result} selected={selected}
          inspection={inspection} left={left} right={right} preview={!!preview} focus={focus}
          reference={reference} other={reference && comparison?.candidate}/>
      </div>
      <div className="rm-sidebar">
        <div className="rm-tabs">{(['Policy', 'Alternatives', 'History'] as const).map(t =>
          <button key={t} aria-pressed={page === t} disabled={busy || !!preview}
            onClick={() => t === 'History' ? viewHistory() : navigate(t)}>
            {t === 'History' && <History size={13}/>}{t}</button>)}</div>
        {error && <div className="rm-alert" role="alert">{error}</div>}
        {notice && <div className="rm-notice" role="status"><Check size={14}/>{notice}</div>}
        <div className="rm-scroll" key={page} inert={!!pending}>
          {page === 'Alternatives' && ready && result && selected && <div className="rm-validation">
            <div><strong>Repair #{selected.rank} · {strategy(selected)}</strong>
              <span>{verification && verification.runId === result.id && verification.candidateId === selected.id
                ? verification.label : selected.testsPassed + ' declared tests passed'}</span></div>
            {onVerify && <button className="secondary" disabled={busy} onClick={() => onVerify(result.id, selected.id)}>
              <ShieldCheck size={15}/>Verify repair</button>}
          </div>}
          {page === 'Policy' && (config && policy ?
            <PolicyForm config={config} policy={policy} report={report} busy={busy} run={start}
              update={p => { change(p); choose(); finish(undefined) }}/> :
            <p>{policyError || 'Loading repair policy…'}</p>)}
          {page === 'Alternatives' && ready && others.length > 0 && <label className="rm-compare">
            Compare alongside selected repair
            <select aria-label="Compare against" disabled={busy} value={comparison?.candidate.id ?? ''}
              onChange={e => {
                const id = e.target.value
                if (!id) compare(undefined)
                else void task('Comparing', async () => compare(await repair.inspect(result!.id, id)))
              }}>
              <option value="">Original input</option>
              {others.sort((a, b) => a.rank! - b.rank!).map(c =>
                <option key={c.id} value={c.id}>#{c.rank} · {strategy(c)} · cost {c.cost}</option>)}
            </select>
          </label>}
          {page === 'Alternatives' && (result ? <Alternatives result={result} selected={selected} choose={choose}/> :
            <p>Choose the allowed changes in Policy, then run a repair search.</p>)}
          {page === 'History' && <>
            <h3>Repair history</h3>
            {!entries.length && <p>No stored repair runs.</p>}
            {entries.map(entry => <div className="rm-entry" key={entry.id}>
              <button disabled={busy} onClick={() => resume(entry.id)}>{entry.subject}
                <small>{new Date(entry.createdAt).toLocaleString()} · {entry.status.replace('_', ' ')}</small></button>
              {entry.saved.map(v => <button key={v.name + v.version} disabled={busy}
                onClick={() => resume(entry.id, v.candidateId)}><Save size={13}/>{v.name} · v{v.version}</button>)}
            </div>)}
          </>}
          {page === 'Save' && <form className="rm-section" id="rm-save" onSubmit={e => { e.preventDefault(); void save() }}>
            <h3>Save repaired composition</h3>
            <label>Repair name<input autoFocus required maxLength={72} value={name} onChange={e => rename(e.target.value)}/></label>
            <p>Save this version separately. The original function and the city remain unchanged.</p>
          </form>}
          {page === 'Preview' && <div className="rm-section">
            <h3>{preview ? 'Review city changes' : 'City targets'}</h3>
            <h2>{strategy(selected!)}</h2>
            {city ? <p>The original city snapshot and its transformation targets must still match.</p> :
              input.map((b, i) => <label key={b.id}>{b.name}
                <select aria-label={'City target ' + (i + 1)} disabled={busy || !!preview} value={targets[i]}
                  onChange={e => map(targets.map((id, j) => j === i ? e.target.value : id))}>
                  <option value="">Select building</option>
                  {buildings.map(item => <option key={item.id} value={item.id}>{item.name} · W {item.width} m</option>)}
                </select></label>)}
            {preview ? <>
              <p>{preview.response.changes.length} changes · revision {preview.response.revision}</p>
              {preview.response.changes.map(({ before, after }) => <div className="rm-delta" key={after.id}>
                <b>{after.name}</b>
                {(['width','depth','height','x','z','rotation','color'] as const).filter(k => before[k] !== after[k]).map(k =>
                  <p key={k}>{k} · {before[k]} → {after[k]}{k === 'rotation' ? '°' : k === 'color' ? '' : ' m'}</p>)}
              </div>)}
              {stale && <p role="alert">The city changed. Cancel this preview and run it again.</p>}
              <p>Apply repair revalidates this preview and saves the changes together. Undo restores the previous city.</p>
            </> : <p>Preview checks the repair against the full current city before approval.</p>}
          </div>}
        </div>
        <div className="rm-actions">
          {job ? <><div role="status">{job.tested} tested · {Math.round(job.elapsedMs)} ms</div>
            <button className="secondary" disabled={!!pending || job.state !== 'running'}
              onClick={() => task('Cancelling', async () => update(await repair.cancel(job.id)))}>Cancel search</button></>
          : pending ? <p role="status">{pending}…</p>
          : page === 'Policy' ? <button className="primary" form="rm-policy" disabled={!config}><Search size={14}/>Find repairs</button>
          : page === 'Preview' ? <>
            <button className="secondary" onClick={() => navigate('Alternatives')}>Cancel preview</button>
            {preview ? <button className="primary" onClick={apply} disabled={blocked || stale || !ready || !preview.response.changes.length}>Apply repair</button>
              : <button className="primary" onClick={verify} disabled={blocked || targets.includes('') || new Set(targets).size !== targets.length}>Preview in city</button>}
          </> : page === 'Save' ? <>
            <button className="secondary" onClick={() => navigate('Alternatives')}>Cancel</button>
            <button className="primary" disabled={!name.trim()} form="rm-save">Save version</button>
          </> : page === 'Alternatives' && result && selected?.status === 'validated' ? <>
            <button className="secondary" disabled={!ready} onClick={() => {
              rename((report.plan.name + ' · repair ' + selected.rank).slice(0, 72)); navigate('Save')
            }}><Save size={14}/>Save repair</button>
            <button className="primary" disabled={!ready} onClick={prepare}><Eye size={14}/>Preview</button>
          </> : <button className="secondary" onClick={() => navigate('Policy')}>Configure search</button>}
        </div>
      </div>
    </div>
  </dialog>
}
