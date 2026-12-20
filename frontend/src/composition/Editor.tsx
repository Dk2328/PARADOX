import { useRef, useState, type DragEvent, type ReactNode } from 'react'
import {
  ArrowDown, ArrowDownUp, ArrowRight, ArrowUp, Braces, CheckCircle2, ChevronDown,
  CircleAlert, Copy, Dna, GitBranch, GripVertical, Layers, Pencil, Plus, RefreshCw,
  RotateCcw, Save, Search, Trash2, Workflow, X,
} from 'lucide-react'
import { callFor, dna, type Call, type Compiled, type DNA, type Seed } from './client'
import './editor.css'

interface Props {
  library: DNA[]
  calls: Call[]
  change: (next: Call[]) => void
  alternate: Call[] | null
  compare: (next: Call[] | null) => void
  author: (seed: Seed) => void
  refresh: () => Promise<void>
  plan: Compiled | null
  issue: string
  busy: boolean
}

const MAX_BLOCKS = 63 // An outer SEQUENCE occupies the first DSL instruction.
const key = (f: DNA) => f.id + '@' + f.version
const pinned = (c: Call) => c.functionId + '@' + c.version
const learned = (f: DNA) => f.provenance.source === 'discovered'
const source = (f: DNA) => learned(f) ? 'AI-discovered' : f.provenance.derivedFrom ? 'Manual variant' : 'Manual'
const fields = (keys: string[]) => keys.map(k => k === 'x' || k === 'z' ? k.toUpperCase() : k).join(', ') || '—'

function operation(f: DNA) {
  if (f.calls) return 'Composition'
  let node = f.program
  while (node.op === 'SEQUENCE' && node.steps.length === 1) node = node.steps[0]
  return node.op
}

function moved(calls: Call[], from: number, to: number) {
  const list = calls.slice()
  const [item] = list.splice(from, 1)
  list.splice(to, 0, item)
  return list
}

function signature(c: Call) {
  return pinned(c) + JSON.stringify(Object.entries(c.args).sort(([a],[b]) => a.localeCompare(b)))
}

function otherOrder(calls: Call[]) {
  const reversed = calls.slice().reverse()
  if (calls.some((c,i) => signature(c) !== signature(reversed[i]))) return reversed
  // For a palindrome, move the first distinct call to the front.
  const index = calls.findIndex(c => signature(c) !== signature(calls[0]))
  return index < 0 ? null : moved(calls, index, 0)
}

function Tool({label, children, click, disabled = false}: {
  label: string, children: ReactNode, click: () => void, disabled?: boolean
}) {
  return <button type="button" className="icon" title={label} aria-label={label}
    disabled={disabled} onClick={click}>{children}</button>
}

function Metadata({f}: {f: DNA}) {
  return <>
    <div className="dna-meta">
      <span>{source(f)}</span><code>{operation(f)}</code>
      {f.valid ? <span><CheckCircle2/>Validated</span> : <span className="dna-attention"><CircleAlert/>Invalid</span>}
    </div>
    <div className="dna-access">
      <span>Reads <b>{fields(f.reads)}</b></span>
      <span>Writes <b>{fields(f.writes)}</b></span>
    </div>
  </>
}

function Detail({item, versions, inspect, find, add, remove, edit, load, used, full}: {
  item: DNA, versions: DNA[], inspect: (key: string) => void, find: (c: Call) => DNA | undefined,
  add: () => void, remove: () => void, edit: () => void, load: () => void, used: boolean, full: boolean
}) {
  const [deleting, confirm] = useState(false)
  const latest = versions[0] === item
  const p = item.provenance
  return <div className={'dna-detail' + (learned(item) ? ' learned' : '')}>
    <div className="dna-row">
      <strong>{item.name}</strong>
      <div className="lab-select">
        <select aria-label="Function version" value={key(item)} onChange={e=>inspect(e.target.value)}>
          {versions.map(v=><option key={v.version} value={key(v)}>v{v.version}{v===versions[0]?' · Latest':''}</option>)}
        </select><ChevronDown size={13}/>
      </div>
      <Tool label="Close function details" click={()=>inspect('')}><X/></Tool>
    </div>
    <Metadata f={item}/>
    {item.description && <p>{item.description}</p>}
    <pre>{item.pseudocode}</pre>
    {item.parameters.map(a=><div className="dna-range" key={a.name}>
      <code>{a.name} = {a.default}</code> · {a.min} to {a.max}
    </div>)}
    <details>
      <summary>Version &amp; origin</summary>
      <p>Created {new Date(item.createdAt).toLocaleString()}<br/>ID {item.id}</p>
      {p.derivedFrom && <p>Derived from {find(p.derivedFrom)?.name ?? p.derivedFrom.functionId} v{p.derivedFrom.version}</p>}
      {p.ruleId && <p>Rule {p.ruleId}</p>}
      {p.sessionId && <p>Teaching session {p.sessionId}</p>}
      {p.activeId && <p>Active session {p.activeId} v{p.activeVersion} · {p.clarifications.length} clarifications</p>}
      {p.demonstrationIds.length > 0 && <p>Demonstrations<br/>{p.demonstrationIds.join(', ')}</p>}
      {item.calls?.map((c,i)=><p key={i}>{i+1}. {find(c)?.name ?? c.functionId} v{c.version}</p>)}
    </details>
    <div className="dna-row dna-actions">
      <button className="dna-link" disabled={full} onClick={add}><Plus/>Add v{item.version}</button>
      {item.calls ? <button className="dna-link" onClick={load}><Layers/>Load sequence</button> :
        (latest || learned(item)) && <button className="dna-link" onClick={edit}
          title={learned(item)?'Create a separate manual variant. The learned original stays unchanged.':'Create a new version'}>
          <Pencil/>{learned(item)?'Create variant':'Edit function'}
        </button>}
      {latest && <Tool label={used?'Remove from draft before deleting':'Delete function'}
        disabled={used} click={()=>confirm(!deleting)}><Trash2/></Tool>}
    </div>
    {deleting && !used && <div className="dna-row dna-confirm">
      <span>Delete all versions?</span>
      <button onClick={()=>confirm(false)}>Cancel</button>
      <button className="dna-danger" onClick={remove}>Delete</button>
    </div>}
  </div>
}

function Parameters({f, call, index, update}: {
  f: DNA, call: Call, index: number, update?: (c: Call) => void
}) {
  return f.parameters.map(p=>{
    const value = call.args[p.name]
    const invalid = !Number.isFinite(value) || value < p.min || value > p.max
    const write = (n: number) => update?.({...call, args:{...call.args, [p.name]:n}})
    return <div className="dna-argument" key={p.name}>
      <code>{p.name}</code>
      {update ? <>
        <small className={invalid?'dna-attention':''}>{p.min} to {p.max}</small>
        <input type="number" step="any" min={p.min} max={p.max} required
          aria-label={'Block '+(index+1)+' '+p.name} aria-invalid={invalid}
          value={Number.isFinite(value)?value:''} onFocus={e=>e.target.select()}
          onChange={e=>write(e.target.valueAsNumber)}/>
        <Tool label={'Reset '+p.name+' to '+p.default} disabled={value===p.default}
          click={()=>write(p.default)}><RotateCcw/></Tool>
      </> : <b>{value}</b>}
    </div>
  })
}

function Analysis({plan}: {plan: Compiled}) {
  const [expanded, expand] = useState(false)
  const sensitive = plan.dependencies.filter(d=>d.properties.length)
  return <div className="dna-analysis">
    <details onToggle={e=>expand(e.currentTarget.open)}>
      <summary className={sensitive.length?'dna-attention':''}>
        <GitBranch/>{sensitive.length?'Order-sensitive properties':'Property dependencies'}
        <ChevronDown/>
      </summary>
      <div className="dna-access">
        <span>Reads <b>{fields(plan.reads)}</b></span>
        <span>Writes <b>{fields(plan.writes)}</b></span>
      </div>
      {plan.dependencies.length ? <>
        <p>Order can matter when two blocks share a property and either block writes it. Conditional branches are included.</p>
        {expanded && plan.dependencies.map(d=><div key={d.fromIndex+'-'+d.toIndex} className="dna-pair">
          <code>{d.fromIndex+1} → {d.toIndex+1}</code>
          <span>Shared · {fields(d.shared)}
            {!!d.properties.length && <span className="dna-attention">Order-sensitive · {fields(d.properties)}</span>}
          </span>
        </div>)}
      </> : <p>No properties shared between blocks.</p>}
    </details>
    <details>
      <summary><Braces/>Compiled pseudocode<ChevronDown/></summary>
      <pre>{plan.pseudocode}</pre>
    </details>
  </div>
}

type Drag = {kind:'add', item: DNA} | {kind:'move', index: number}

export function Editor({library,calls,change,alternate,compare,author,refresh,plan,issue,busy}: Props) {
  const [query, search] = useState('')
  const [browse, expand] = useState(true)
  const [detail, inspect] = useState('')
  const [base, setBase] = useState<DNA>()
  const [form, setForm] = useState<'new'|'update'|null>(null)
  const [working, wait] = useState(false)
  const [status, notify] = useState('')
  const [error, fail] = useState('')
  const [drop, mark] = useState<number|null>(null)
  const drag = useRef<Drag|null>(null)
  const disabled = busy || working
  const byVersion = new Map(library.map(item=>[key(item),item]))
  const latest = new Map<string,DNA>()
  for (const item of library) {
    if ((latest.get(item.id)?.version ?? 0) < item.version) latest.set(item.id,item)
  }
  const matches = [...latest.values()].filter(f=>f.name.toLowerCase().includes(query.trim().toLowerCase()))
  const selected = byVersion.get(detail)
  const find = (c: Call) => byVersion.get(pinned(c))
  const list = alternate ?? calls
  const update = alternate ? compare : change
  const full = list.length >= MAX_BLOCKS
  const different = otherOrder(calls)
  const identical = alternate?.every((c,i)=>signature(c)===signature(calls[i]))
  const loaded = base && byVersion.get(key(base))
  const canUpdate = loaded && loaded === latest.get(loaded.id)
  const valid = !!plan && !issue && !!calls.length

  async function modify(task?: ()=>Promise<void>) {
    wait(true)
    fail('')
    notify('')
    try {
      await task?.()
      await refresh()
    } catch (e) {
      fail((e as Error).message)
    } finally {
      wait(false)
    }
  }

  function save(data: FormData) {
    if (!valid || !form || (form==='update' && !canUpdate)) return
    const name = String(data.get('name')).trim()
    const description = String(data.get('description')).trim()
    if (!name) {fail('Enter a composition name.');return}
    void modify(async()=>{
      const saved = await dna.save({name,description,calls},form==='update'?loaded:undefined)
      setForm(null)
      setBase(saved)
      search('')
      inspect('')
      notify('Saved '+saved.name+' v'+saved.version+' in Function DNA.')
    })
  }

  function open(f?: DNA) {
    if (calls.length && JSON.stringify(calls)!==JSON.stringify(loaded?.calls)
        && !window.confirm('Replace the current unsaved sequence?')) return
    setBase(f)
    change(f?.calls ?? [])
    inspect('')
    setForm(null)
    fail('')
    notify('')
  }

  function add(f: DNA, index = calls.length) {
    if (full || alternate) return
    inspect('')
    change([...calls.slice(0,index),callFor(f),...calls.slice(index)])
  }

  // The drag payload never deserializes external programs or HTML.
  function start(e: DragEvent, data: Drag) {
    if (disabled || (data.kind==='add' && full)) {e.preventDefault();return}
    drag.current = data
    e.dataTransfer.effectAllowed = data.kind==='add'?'copy':'move'
    e.dataTransfer.setData('application/x-paradox-function', data.kind)
  }
  function end() {
    drag.current = null
    mark(null)
  }
  function over(e: DragEvent, i: number) {
    if (!drag.current || disabled) return
    e.preventDefault()
    e.stopPropagation()
    const copying = drag.current.kind==='add'
    e.dataTransfer.dropEffect = copying?'copy':'move'
    // A reordered block takes the target's position. New calls can be
    // inserted on either side of a card or at the end of the stack.
    const bounds = e.currentTarget.getBoundingClientRect()
    const below = drag.current.kind==='move' ? drag.current.index<i : e.clientY>bounds.top+bounds.height/2
    mark(Math.min(i+Number(below),list.length))
  }
  function place(e: DragEvent) {
    const data = drag.current
    if (!data || drop===null || disabled) return
    e.preventDefault()
    if (data.kind==='add') add(data.item,drop)
    else update(moved(list,data.index,drop-Number(data.index<drop)))
    end()
  }

  return <fieldset className="dna-editor" disabled={disabled}>
    {!alternate && <div className="dna-library">
      <div className="dna-row">
        <h3><button className="dna-title" aria-expanded={browse} onClick={()=>expand(!browse)}>
          <Dna/>Function DNA <span>{latest.size}</span><ChevronDown/>
        </button></h3>
        <Tool label="Refresh functions" click={()=>void modify()}><RefreshCw/></Tool>
        <button className="dna-link" onClick={()=>author({})}><Plus/>New function</button>
      </div>
      {browse && <>
        {latest.size ? <>
          <label className="dna-search">
            <Search size={14}/>
            <input type="search" placeholder="Search functions" aria-label="Search functions"
              value={query} onChange={e=>{search(e.target.value);inspect('')}}/>
          </label>
          <div className="dna-list" role="list" aria-label="Function DNA">
            {matches.map(f=><div key={f.id} role="listitem" className={'dna-row dna-item'+(learned(f)?' learned':'')}
              draggable={!full} onDragStart={e=>start(e,{kind:'add',item:f})} onDragEnd={end}>
              <GripVertical size={14}/>
              <button aria-label={'Inspect '+f.name} title={f.name+' · '+operation(f)}
                onClick={()=>inspect(selected?.id===f.id?'':key(f))} aria-expanded={selected?.id===f.id}>
                {f.calls?<Layers/>:<Braces/>}<b>{f.name}</b><small>v{f.version}</small>
                <span>{source(f)}</span>
              </button>
              <Tool label={'Add '+f.name} click={()=>add(f)} disabled={full}><Plus/></Tool>
            </div>)}
            {!matches.length && <p>No matching functions.</p>}
          </div>
          {selected && <Detail key={detail} item={selected}
            versions={library.filter(f=>f.id===selected.id).sort((a,b)=>b.version-a.version)}
            inspect={inspect} find={find} used={calls.some(c=>c.functionId===selected.id)} full={full}
            add={()=>add(selected)} load={()=>open(selected)} edit={()=>author({edit:selected})}
            remove={()=>void modify(async()=>{
              await dna.remove(selected)
              inspect('')
              notify('Deleted '+selected.name+'.')
            })}/>}
        </> : <p>Choose <b>New function</b> to start with an example, a saved program or a discovered rule.</p>}
      </>}
    </div>}
    {error && <div className="dna-message dna-attention" role="alert">{error}
      <Tool label="Dismiss library error" click={()=>fail('')}><X/></Tool></div>}
    {status && <div className="dna-message" role="status">{status}
      <Tool label="Dismiss library notice" click={()=>notify('')}><X/></Tool></div>}
    {alternate && <div className="dna-reference">
      <div className="dna-row">
        <h3><ArrowDownUp/>Order A</h3>
        <button className="dna-link" onClick={()=>compare(null)}>Back to sequence</button>
      </div>
      <div>{calls.map((c,i)=><span key={i}>
        {i>0 && <ArrowRight size={13}/>}
        {find(c)?.name ?? 'Missing'} v{c.version}
        {Object.keys(c.args).length>0 && ' (' + Object.entries(c.args).map(([k,v])=>k+' = '+v).join(', ') + ')'}
      </span>)}</div>
      <p>Reorder B to compare the same functions and parameters.</p>
    </div>}
    <div className="dna-row dna-sequence-head">
      <h3><Workflow/>{alternate?'Order B':'Sequence'}<span>{list.length}</span></h3>
      {alternate ? <button className="dna-link" onClick={()=>compare(alternate.slice().reverse())}><ArrowDownUp/>Reverse</button> : <>
        {!!calls.length && <Tool label="Clear sequence" click={()=>open()}><X/></Tool>}
        <button className="dna-link" disabled={!valid}
          onClick={()=>setForm(form?null:'new')} aria-expanded={!!form}><Save/>Save composition</button>
      </>}
    </div>
    {!alternate && loaded && <div className="dna-row dna-base">
      <span>{loaded.name} · v{loaded.version}</span>
      {canUpdate && <button className="dna-link" disabled={!valid} onClick={()=>setForm('update')}>Update composition</button>}
    </div>}
    {!alternate && form && <form className="dna-save" key={form} onSubmit={e=>{
      e.preventDefault()
      save(new FormData(e.currentTarget))
    }}>
      <input type="text" name="name" required placeholder="Composition name" maxLength={72}
        autoFocus aria-label="Composition name" defaultValue={form==='update'?loaded?.name:''}/>
      <input type="text" name="description" placeholder="Description (optional)" maxLength={500}
        aria-label="Composition description" defaultValue={loaded?.description}/>
      <div className="dna-row">
        <span>Manual · pinned versions</span>
        <button type="button" onClick={()=>setForm(null)}>Cancel</button>
        <button className="secondary" type="submit" disabled={!valid || (form==='update'&&!canUpdate)}>
          {form==='update'?'Save version':'Save function'}
        </button>
      </div>
    </form>}
    <ol className="dna-stack" aria-label={alternate?'Order B':'Sequence'} onDrop={place}
      onDragOver={e=>over(e,list.length)} onDragLeave={e=>{
        if(!e.currentTarget.contains(e.relatedTarget as Node|null)) mark(null)
      }}>
      {!list.length && <li className={'dna-empty'+(drop===0?' dna-over':'')}>
        <Workflow size={21}/>
        <span><strong>Add the first block</strong>Drag a function here or use its + button.</span>
      </li>}
      {list.map((call,i)=>{
        const f = find(call)
        const position = (alternate?'B block ':'block ')+(i+1)
        const dependency = !alternate && plan?.dependencies.find(d=>d.fromIndex===i-1 && d.toIndex===i)
        return <li key={i} onDragOver={e=>over(e,i)} className={drop===i?'dna-before':''}>
          {i>0 && <div className="dna-connector">
            <ArrowDown size={16}/>
            {dependency && !!dependency.properties.length &&
              <span className="dna-attention">Order-sensitive · {fields(dependency.properties)}</span>}
          </div>}
          <div className={'dna-block'+(f && learned(f)?' learned':'')}>
            <div className="dna-row dna-block-head" draggable onDragStart={e=>start(e,{kind:'move',index:i})} onDragEnd={end}>
              <GripVertical size={14}/><small>{String(i+1).padStart(2,'0')}</small>
              <strong title={f?.name}>{f?.name ?? 'Missing function'}</strong>
              <small>v{call.version}</small>
              <Tool label={'Move '+position+' up'} disabled={i===0} click={()=>update(moved(list,i,i-1))}><ArrowUp/></Tool>
              <Tool label={'Move '+position+' down'} disabled={i===list.length-1} click={()=>update(moved(list,i,i+1))}><ArrowDown/></Tool>
              {!alternate && <>
                <Tool label={'Duplicate '+position} disabled={full}
                  click={()=>change([...calls.slice(0,i+1),call,...calls.slice(i+1)])}><Copy/></Tool>
                <Tool label={'Remove '+position} click={()=>change(calls.filter((_,j)=>i!==j))}><X/></Tool>
              </>}
            </div>
            {f ? <>
              <Metadata f={f}/>
              <Parameters f={f} call={call} index={i}
                update={alternate?undefined:next=>change(calls.map((c,j)=>i===j?next:c))}/>
            </> : <p className="dna-attention">Refresh Function DNA or remove this block.</p>}
          </div>
        </li>
      })}
      {!!list.length && drop===list.length && <li className="dna-before"/>}
    </ol>
    {full && <p className="dna-attention">Sequence limit reached.</p>}
    {issue && <p className="dna-attention" role="alert">{issue}</p>}
    {alternate ? identical && <p className="dna-attention">Choose a different order for B.</p> :
      !!calls.length && <>
        {calls.length>1 && <button className="secondary dna-compare"
          disabled={!valid||!different} onClick={()=>compare(different)}>
          <ArrowDownUp size={15}/>Compare Execution Order
        </button>}
        {calls.length>1 && !different && <p>Use distinct functions or parameters to compare orders.</p>}
        {plan && <Analysis plan={plan}/>}
      </>}
  </fieldset>
}
