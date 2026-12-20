import type { Report } from '../paradox/client'
import type { Config, Policy } from './client'

const permissions = {
  reorder: 'Reorder functions', parameters: 'Adjust parameters', constants: 'Edit constants',
  expressions: 'Replace expressions', conditions: 'Add conditions', insert: 'Insert operations',
  move: 'Move buildings', resize: 'Resize buildings', combined: 'Combine edits', symmetric: 'Symmetric adjustments',
}
const bounds = {
  candidates: ['Candidate limit', 1, 256], tests: ['Generated tests', 1, 32], timeoutMs: ['Time limit (ms)', 1, 20000],
  solverMs: ['Solver limit (ms)', 1, 4000], seed: ['Random seed', 0, 2147483647],
} as const
const fields = ['x', 'z', 'width', 'depth', 'height', 'rotation', 'category', 'material', 'color', 'name']
const groups = { positions: ['x', 'z'], dimensions: ['width', 'height', 'depth'], categories: ['category'] }
const toggle = <T,>(list: T[], id: T) => list.includes(id) ? list.filter(k => k !== id) : [...list, id]
const exclude = (items: string[], remove: string[]) => items.filter(k => !remove.includes(k))
const finite = (n: number) => Number.isFinite(n) ? n : ''

export function PolicyForm({ config, report, policy: p, update, run, busy }: {
  config: Config, report: Report, policy: Policy, update: (p: Policy) => void, run: () => void, busy: boolean
}) {
  const set = (patch: Partial<Policy>) => update({ ...p, ...patch })
  const flag = (key: keyof Policy, label: string) => <label key={key}>
    <input type="checkbox" checked={!!p[key]} onChange={() => set({ [key]: !p[key] })}/>{label}</label>
  const rules = [...report.rules, ...config.extra.filter(c => !report.rules.some(item => item.id === c.id))]
  return <form id="rm-policy" onSubmit={e => { e.preventDefault(); run() }}>
    <fieldset className="rm-policy" disabled={busy}>
      <div className="rm-section">
        <h3>Permitted changes</h3>
        <div className="rm-checks">{Object.entries(permissions).map(([k, label]) => flag(k as keyof Policy, label))}</div>
        {config.params.map(parameter => <p key={parameter.index + parameter.path}>
          Step {parameter.index + 1} · {parameter.name} {parameter.value} ({parameter.min} … {parameter.max})</p>)}
      </div>
      <div className="rm-section">
        <h3>Mandatory protections</h3>
        <p>Locks preserve the original program’s output, including any expansion or movement.</p>
        <div className="rm-checks">
          {Object.entries(groups).map(([name, keys]) => {
            const all = keys.every(k => p.protect.includes(k))
            return <label key={name}><input type="checkbox" checked={all} onChange={() => set({
              protect: [...exclude(p.protect, keys), ...all ? [] : keys], prefer: exclude(p.prefer, keys),
            })}/>Protect {name}</label>
          })}
          {flag('lockOrder', 'Lock operation order')}
          {flag('protectLearned', 'Learned operations (' + config.learned.length + ')')}
          {flag('protectDemos', 'Linked demos (' + config.linkedDemos + ')')}
          {flag('protectClarifications', 'Clarifications (' + config.clarifications + ')')}
        </div>
      </div>
      <details><summary>Protected fields and preferences</summary>
        <p>A preference affects cost. A protected field must match.</p>
        <div className="rm-fields">{fields.map(field =>
          <label key={field}>{field}
            <select aria-label={field + ' policy'} value={p.protect.includes(field) ? 'protect' : p.prefer.includes(field) ? 'prefer' : ''}
              onChange={e => set({
                protect: [...exclude(p.protect, [field]), ...e.target.value === 'protect' ? [field] : []],
                prefer: [...exclude(p.prefer, [field]), ...e.target.value === 'prefer' ? [field] : []],
              })}>
              <option value="">Allow changes</option><option value="prefer">Prefer unchanged</option>
              <option value="protect">Protect</option>
            </select>
          </label>)}</div>
      </details>
      <details><summary>Operations and movable buildings</summary>
        <p>Lock individual operations</p>
        {report.plan.blocks.map((block, i) => <label key={i}><input type="checkbox" checked={p.locked.includes(i)}
          onChange={() => set({ locked: toggle(p.locked, i) })}/>{i + 1} · {block.name}</label>)}
        <label><input type="checkbox" checked={p.movable !== null}
          onChange={() => set({ movable: p.movable ? null : [] })}/>Limit movement to selected buildings</label>
        {p.movable && <div className="rm-options">{report.trace!.original.map(b =>
          <label key={b.id}><input type="checkbox" checked={p.movable!.includes(b.id)}
            onChange={() => set({ movable: toggle(p.movable!, b.id) })}/>{b.name}</label>)}</div>}
      </details>
      <details><summary>Protect demonstrations · {p.demonstrationIds.length}</summary>
        {config.manual.length ? <div className="rm-options">{config.manual.map(item =>
          <label key={item.id}><input type="checkbox" checked={p.demonstrationIds.includes(item.id)}
            disabled={p.demonstrationIds.length >= 64 && !p.demonstrationIds.includes(item.id)}
            onChange={() => set({ demonstrationIds: toggle(p.demonstrationIds, item.id) })}/>{item.label}</label>)}</div>
          : <p>No eligible manual demonstrations.</p>}
      </details>
      <details><summary>Mandatory requirements · {rules.length}</summary>
        {rules.map(r => <p key={r.id}>{r.name} · v{r.version} · {r.timing === 'each' ? 'Each step' : 'Final state'}</p>)}
      </details>
      <details><summary>Ranking weights</summary>
        <div className="rm-fields">{(Object.keys(p.weights) as (keyof Policy['weights'])[]).map(key =>
          <label key={key}>{key}<input type="number" min={0} max={100} step="any" required value={finite(p.weights[key])}
            onChange={e => set({ weights: { ...p.weights, [key]: e.target.valueAsNumber } })}/></label>)}</div>
      </details>
      <details><summary>Search budget and solver</summary>
        {flag('solver', 'Use Z3 where supported')}
        <div className="rm-fields">{(Object.keys(bounds) as (keyof typeof bounds)[]).map(k =>
          <label key={k}>{bounds[k][0]}<input type="number" min={bounds[k][1]} max={bounds[k][2]} step="1"
            required value={finite(p[k])} onChange={e => set({ [k]: e.target.valueAsNumber })}/></label>)}</div>
      </details>
      <button type="button" className="rm-link" onClick={() => update(config.policy)}>Restore defaults</button>
    </fieldset>
  </form>
}
