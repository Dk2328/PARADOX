import { useRef, useState, type ReactNode } from 'react'
import { ArrowRight, ChevronDown, Layers, ListChecks, Pencil, Plus, Save, SlidersHorizontal } from 'lucide-react'
import { Expression } from '../lab/Builder'
import { constant, editError } from '../lab/ast'
import { categories, type Category } from '../model'
import { selectedBuilding, useEditor } from '../store'
import { type RuleDraft, type Constraint, type Kind, type Box, type Scope, paradox } from './client'
import './laboratory.css'

const types: Record<Kind, string> = {
  max:'Maximum value', min:'Minimum value', position:'Position range',
  preservePosition:'Preserve position', preserveDimensions:'Preserve dimensions',
  preserveCategory:'Preserve category', unchanged:'Keep a property unchanged',
  spacing:'Minimum spacing', noOverlap:'No footprint overlap',
  district:'Stay within district', restricted:'Avoid restricted region',
  originalWidth:'Move by original width', finalWidth:'Move by final width',
  heightFormula:'Height formula',
}
const groups: Record<string, Kind[]> = {
  Building:['max','min','position','preservePosition','preserveDimensions','preserveCategory','unchanged'],
  Spatial:['spacing','noOverlap','district','restricted'],
  Computational:['originalWidth','finalWidth','heightFormula'],
}
const numeric = {height:'Height', width:'Width', depth:'Depth', x:'Position X', z:'Position Z', rotation:'Rotation'}
const fields: Record<string,string> = {...numeric, category:'Category', material:'Material', color:'Colour', name:'Name'}
const hints: Partial<Record<Kind, string>> = {
  position:'The building centre must stay inside these coordinates.',
  preservePosition:'Keep both X and Z at their original values.',
  preserveDimensions:'Keep the original height, width and depth.',
  spacing:'Measure edge to edge, including neighbours outside the scope.',
  noOverlap:'Check footprints against all neighbours. Touching edges are allowed.',
  district:'The entire rotated footprint must stay within these bounds.',
  restricted:'Footprints may touch the boundary but must stay out of this region.',
  originalWidth:'The absolute change in X must equal the original width.',
  finalWidth:'The absolute change in X must equal the resulting width.',
  heightFormula:'Compute the required height in metres from the original building.',
}
const modes = {all:'Entire scene', selected:'Selected', group:'Choose…', category:'Category'}
type Mode = keyof typeof modes

function defaults(kind: Kind): RuleDraft {
  const bound = kind==='min' || kind==='max'
  const size = kind==='restricted' ? 20 : 230
  return {
    name:'', description:'', kind, timing:'final', enabled:true, scope:{ids:[],category:null},
    field:bound || kind==='unchanged' ? 'height' : null,
    limit:bound ? (kind==='max' ? 60 : 10) : kind==='spacing' ? 5 : null,
    box:['position','district','restricted'].includes(kind) ? {minX:-size,maxX:size,minZ:-size,maxZ:size} : null,
    expr:kind==='heightFormula' ? {op:'MULTIPLY',left:{op:'BUILDING_HEIGHT'},right:constant(2)} : null,
  }
}

// Keep server-owned identity, timestamp and version out of every write.
function asDraft({id, version, createdAt, ...draft}: Constraint): RuleDraft {
  return draft
}

function summary({kind,field,limit}: RuleDraft) {
  if (kind==='unchanged') return 'Preserve ' + fields[field!].toLowerCase()
  const name = field ? fields[field] + (kind==='max'?' ≤':' ≥') : types[kind]
  return limit===null || !Number.isFinite(limit) ? name : name + ' ' + limit + (field==='rotation' ? '°' : ' m')
}

function scopeLabel(scope: Scope) {
  return scope.category ?? (scope.ids.length===0 ? 'Entire scene' :
    scope.ids.length===1 ? scope.ids[0] : scope.ids.length+' buildings')
}

function Choice({label,value,change,children}: {
  label:string, value:string, change:(value:string)=>void, children:ReactNode
}) {
  return <label className="cl-field">{label}
    <span className="lab-select">
      <select aria-label={label} value={value} onChange={e=>change(e.target.value)}>{children}</select>
      <ChevronDown size={14} aria-hidden/>
    </span>
  </label>
}

function NumberInput({label,value,change,min=-1e6,unit='m'}: {
  label:string, value:number, change:(value:number)=>void, min?:number, unit?:string
}) {
  return <label className="cl-field">{label}
    <span className="num-field">
      <input aria-label={label} type="number" step="any" required min={min} max={1e6}
        value={Number.isFinite(value)?value:''} onFocus={e=>e.target.select()}
        onChange={e=>change(e.target.valueAsNumber)}/>
      <span>{unit}</span>
    </span>
  </label>
}

function BuildingList({ids,pick}: {ids:string[],pick:(next:string[])=>void}) {
  const buildings = useEditor(s=>s.buildings)
  const [query,search] = useState('')
  const shown = buildings.filter(b=>(b.id+' '+b.name+' '+b.category).toLowerCase().includes(query.trim().toLowerCase()))
  const missing = ids.filter(id=>!buildings.some(b=>b.id===id))
  return <div className="scope-list">
    <div className="lab-row">
      <input type="search" placeholder="Filter by name, ID or category" aria-label="Filter buildings"
        value={query} onChange={e=>search(e.target.value)}/>
      <button type="button" onClick={()=>pick([])}>Clear ({ids.length})</button>
    </div>
    <div>
      {missing.map(id=><label key={id}>
        <input type="checkbox" checked onChange={()=>pick(ids.filter(item=>item!==id))}/>
        <span className="truncate">{id}</span><small>Outside city</small>
      </label>)}
      {shown.map(b=><label key={b.id}>
        <input type="checkbox" checked={ids.includes(b.id)}
          onChange={e=>pick(e.target.checked ? [...ids,b.id] : ids.filter(id=>id!==b.id))}/>
        <span className="truncate">{b.name}</span><small>{b.id}</small>
      </label>)}
      {!shown.length && !missing.length && <p>No matching buildings.</p>}
    </div>
  </div>
}

export function Laboratory({rules,saved,chamber}: {
  rules:Constraint[], saved:(rule:Constraint)=>void, chamber:()=>void
}) {
  const buildings = useEditor(s=>s.buildings)
  const selected = useEditor(selectedBuilding)
  const [prior,edit] = useState<Constraint>()
  const [draft,write] = useState(()=>defaults('max'))
  const [mode,setMode] = useState<Mode>('all')
  const [customName,setCustomName] = useState(false)
  const [error,fail] = useState('')
  const [switchError,setSwitchError] = useState('')
  const [pending,setPending] = useState(false)
  const editor = useRef<HTMLFormElement>(null)
  const start = useRef<HTMLDivElement>(null)
  const enabled = rules.filter(r=>r.enabled).length
  const {kind,box,field,expr} = draft
  const name = customName ? draft.name : summary(draft)
  const scope: Scope = {
    ids:mode==='selected' && selected ? [selected.id] : mode==='group' ? draft.scope.ids : [],
    category:mode==='category' ? draft.scope.category ?? categories[0] : null,
  }
  const invalidScope = (mode==='selected' || mode==='group') && !scope.ids.length
  const invalidBox = box && (box.minX>=box.maxX || box.minZ>=box.maxZ)
  const formulaError = expr && editError({op:'SET_HEIGHT',value:expr})
  const problem = invalidScope ? 'Select at least one building.' : invalidBox ?
    'Each maximum must exceed its minimum.' : formulaError

  function update(patch: Partial<RuleDraft>) {
    write({...draft,...patch})
    fail('')
  }

  function begin(rule?: Constraint) {
    edit(rule)
    setCustomName(!!rule && rule.name!==summary(rule))
    const next = rule ? asDraft(rule) : defaults('max')
    write(next)
    setMode(next.scope.category ? 'category' : next.scope.ids.length ? 'group' : 'all')
    fail('')
    setSwitchError('')
    editor.current?.scrollIntoView({block:'nearest'})
  }

  async function persist(next: RuleDraft, original?: Constraint, toggle=false) {
    if (pending) return
    setPending(true)
    fail('')
    setSwitchError('')
    try {
      const result = await paradox.saveRule(next,original)
      saved(result)
      if (!toggle) {
        begin()
        start.current?.scrollIntoView({block:'start'})
      }
    } catch(e) {
      if (toggle) setSwitchError((e as Error).message)
      else fail((e as Error).message)
    }
    finally { setPending(false) }
  }

  function changeType(value:string) {
    const type = value as Kind
    const {field,limit,expr,box} = defaults(type)
    update({kind:type,field,limit,expr,box})
  }

  return <div className="constraint-lab" ref={start}>
    <div className="cl-library">
      <div className="lab-row">
        <h3><ListChecks/>Requirements</h3>
        <span>{enabled} of {rules.length} enabled</span>
        <button type="button" className="cl-link" disabled={pending} onClick={()=>begin()}><Plus size={14}/>New</button>
      </div>
      {rules.length>0 && <div className="cl-list">
        {rules.map(rule=><div key={rule.id} className="cl-row" data-edit={rule.id===prior?.id}>
          <button role="switch" type="button" aria-label={'Enable '+rule.name} aria-checked={rule.enabled}
            title={rule.enabled?'Disable requirement':'Enable requirement'} disabled={pending || rule.id===prior?.id}
            onClick={()=>persist({...asDraft(rule),enabled:!rule.enabled},rule,true)}/>
          <button className="cl-edit" type="button" aria-label={'Edit '+rule.name} disabled={pending} onClick={()=>begin(rule)}>
            <span className="truncate">{rule.name}</span><small>v{rule.version}</small><Pencil size={14}/>
            <small className="truncate">{summary(rule)===rule.name ? '' : summary(rule)+' · '}
              {scopeLabel(rule.scope)} · {rule.timing==='each'?'Every step':'Final state'}</small>
          </button>
        </div>)}
      </div>}
      {switchError && <p role="alert">{switchError}</p>}
      <p>{rules.length ? 'The chamber checks all enabled requirements together.' :
        'Save a requirement to check the city or search for a failure.'}</p>
      <button className="secondary" type="button" disabled={pending} onClick={chamber}>
        Open Paradox Chamber<ArrowRight size={15}/>
      </button>
    </div>

    <form ref={editor} onSubmit={e=>{
      e.preventDefault()
      if (!problem && name.trim()) void persist({...draft,name:name.trim(),scope},prior)
    }}>
      <fieldset disabled={pending}>
        <h3><SlidersHorizontal/>{prior?'Edit requirement · v'+prior.version:'New requirement'}</h3>
        <Choice label="Constraint type" value={kind} change={changeType}>
          {Object.entries(groups).map(([group,kinds])=><optgroup key={group} label={group}>
            {kinds.map(k=><option key={k} value={k}>{types[k]}</option>)}
          </optgroup>)}
        </Choice>
        {(field || draft.limit!==null) && <div className="cl-columns">
          {field && <Choice label="Property" value={field} change={field=>update({field})}>
            {Object.entries(kind==='unchanged'?fields:numeric).map(([key,label])=>
              <option key={key} value={key}>{label}</option>)}
          </Choice>}
          {draft.limit!==null && <NumberInput label="Limit" value={draft.limit} min={kind==='spacing'?0:-1e6}
            unit={field==='rotation'?'°':'m'} change={limit=>update({limit})}/>}
        </div>}
        {box && <div className="cl-coordinates">
          {(['minX','maxX','minZ','maxZ'] as (keyof Box)[]).map(key=>
            <NumberInput key={key} label={(key.startsWith('min')?'Min ':'Max ')+key[3]}
              value={box[key]} change={value=>update({box:{...box,[key]:value}})}/>)}
        </div>}
        {expr && <div className="rule-builder">
          <Expression label="Height formula" node={expr} change={value=>{
            const issue = editError({op:'SET_HEIGHT',value},false)
            if (issue) fail(issue)
            else update({expr:value})
          }}/>
        </div>}
        {hints[kind] && <p>{hints[kind]}</p>}
        <Choice label="Evaluation timing" value={draft.timing} change={timing=>update({timing:timing as RuleDraft['timing']})}>
          <option value="final">Final state only</option>
          <option value="each">After every execution step</option>
        </Choice>
      </fieldset>
      <fieldset disabled={pending}>
        <h3><Layers/>Building scope</h3>
        <div className="lab-tabs">
          {(Object.keys(modes) as Mode[]).map(key=>
            <button key={key} type="button" aria-pressed={mode===key} onClick={()=>setMode(key)}>{modes[key]}</button>)}
        </div>
        {mode==='all' && <p>Harbor District · {buildings.length} buildings</p>}
        {mode==='selected' && selected && <p className="truncate">{selected.name} · {selected.id}</p>}
        {mode==='group' && <BuildingList ids={scope.ids} pick={ids=>update({scope:{ids,category:null}})}/>}
        {mode==='category' && <Choice label="Building category" value={scope.category!}
          change={category=>update({scope:{ids:[],category:category as Category}})}>
          {categories.map(c=><option key={c}>{c}</option>)}
        </Choice>}
      </fieldset>
      <fieldset disabled={pending}>
        <label className="cl-field">Requirement name
          <input type="text" required maxLength={72} value={name} onFocus={e=>e.target.select()}
            onChange={e=>{setCustomName(true);update({name:e.target.value})}}/>
        </label>
        <label className="cl-field">Description (optional)
          <textarea rows={2} maxLength={500} value={draft.description} onChange={e=>update({description:e.target.value})}/>
        </label>
        <div className="lab-row">
          <label className="cl-enable"><input type="checkbox" checked={draft.enabled}
            onChange={e=>update({enabled:e.target.checked})}/>Enabled</label>
          {prior && <button type="button" className="cl-link" onClick={()=>begin()}>Cancel</button>}
          <button className="primary" type="submit" disabled={!!problem || !name.trim()}>
            <Save size={14}/>{prior?'Save changes':'Save requirement'}
          </button>
        </div>
        {(error || problem) && <p role="alert">{error || problem}</p>}
      </fieldset>
    </form>
  </div>
}
