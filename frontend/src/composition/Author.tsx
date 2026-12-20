import { useEffect, useState } from 'react'
import { AlertCircle, Braces, ChevronDown, CircleCheck, Dna, Save, SlidersHorizontal } from 'lucide-react'
import { intelligence } from '../intelligence/client'
import { constant, editError, type Expr, type Instruction, type Predicate } from '../lab/ast'
import { Builder } from '../lab/Builder'
import { programs } from '../lab/client'
import { callFor, dna, type DNA, type Parameter, type Seed } from './client'
import './author.css'

interface Props {
  seed:Seed
  saved:(item:DNA)=>void
  cancel:()=>void
}
interface Source {
  name:string
  program:Instruction
  description?:string
  parameters?:Parameter[]
  ruleId?:string
}

// These starting points are editable drafts. They become manual functions only
// when the user explicitly saves them. A learned rule always uses its server ID.
const presets:Source[] = [
  { name:'GROW', description:'Scale the current height.',
    program:{op:'SET_HEIGHT',value:{op:'MULTIPLY',left:{op:'BUILDING_HEIGHT'},right:constant(2)}},
    parameters:[{path:'value.right',name:'factor',default:2,min:0.01,max:10}] },
  { name:'DOUBLE_WIDTH', description:'Double the current width.',
    program:{op:'SET_WIDTH',value:{op:'MULTIPLY',left:{op:'BUILDING_WIDTH'},right:constant(2)}} },
  { name:'MOVE_BY_WIDTH', description:'Move along X by a multiple of the current width.',
    program:{op:'MOVE',x:{op:'MULTIPLY',left:{op:'BUILDING_WIDTH'},right:constant(1)},z:constant(0)},
    parameters:[{path:'x.right',name:'multiplier',default:1,min:-10,max:10}] },
  { name:'EXPAND', description:'Scale the current width.',
    program:{op:'SET_WIDTH',value:{op:'MULTIPLY',left:{op:'BUILDING_WIDTH'},right:constant(1.5)}},
    parameters:[{path:'value.right',name:'factor',default:1.5,min:0.01,max:10}] },
  { name:'ADD_HEIGHT', description:'Change the current height by a fixed number of metres.',
    program:{op:'SET_HEIGHT',value:{op:'ADD',left:{op:'BUILDING_HEIGHT'},right:constant(10)}},
    parameters:[{path:'value.right',name:'amount',default:10,min:-176,max:176}] },
  { name:'ROTATE', description:'Turn around the vertical axis in degrees.',
    program:{op:'ROTATE',value:constant(45)},
    parameters:[{path:'value',name:'angle',default:45,min:-360,max:360}] },
]
const blank:Source = {name:'',program:{op:'SET_HEIGHT',value:constant(40)}}

interface Literal {
  path:string
  node:Extract<Expr,{op:'CONSTANT'}>
  operator:string
}

// Follow the wire tree, including expressions in conditions and both branches.
function literals(program:Instruction) {
  const found:Literal[] = []
  function visit(node:Instruction|Predicate|Expr, path:string, operator:string) {
    if (node.op==='CONSTANT') return found.push({path,node,operator})
    for (const [key,child] of Object.entries(node)) {
      const address = path ? path+'.'+key : key
      if (Array.isArray(child)) child.forEach((n,i)=>visit(n,address+'.'+i,node.op))
      else if (child && typeof child==='object') visit(child,address,node.op)
    }
  }
  visit(program,'','')
  return found
}

function parameterIssue(parameters:Parameter[]) {
  if (parameters.some(p=>!/^[_a-zA-Z][_a-zA-Z0-9]{0,31}$/.test(p.name)))
    return 'Use letters, digits and underscores for each parameter. Start with a letter or underscore.'
  if (new Set(parameters.map(p=>p.name)).size!==parameters.length) return 'Use a unique name for each parameter.'
  for (const p of parameters) {
    if (![p.min,p.max].every(n=>Number.isFinite(n)&&Math.abs(n)<=1e6) || p.min>p.max)
      return 'Enter an ordered range within ±1,000,000 for '+p.name+'.'
    if (p.default<p.min || p.default>p.max) return 'The range for '+p.name+' must include '+p.default+'.'
  }
  return ''
}

function Adjustable({items,parameters,change}:{
  items:Literal[], parameters:Parameter[], change:(next:Parameter[])=>void
}) {
  function enable({node,path,operator}:Literal) {
    const base = operator==='ROTATE'?'angle':operator==='MULTIPLY'?'factor':operator==='ADD'?'amount':'value'
    let name:string = base
    for (let i=2;parameters.some(p=>p.name===name);i++) name=base+i
    change([...parameters,{path,name,default:node.value,min:-1e6,max:1e6}])
  }
  return <div className="fa-parameters">
    <h3><SlidersHorizontal/>Adjustable parameters<span>{parameters.length} of {items.length}</span></h3>
    <p>Check a number to let each block override it. Edit the program to change defaults.</p>
    {items.map(item=>{
      const {node,path,operator}=item
      const param=parameters.find(p=>p.path===path)
      const remove=()=>change(parameters.filter(p=>p!==param))
      const patch=(values:Partial<Parameter>)=>change(parameters.map(p=>p===param?{...p,...values}:p))
      return <div key={path} className="fa-constant">
        <label className="fa-choice">
          <input type="checkbox" aria-label={'Expose '+path} checked={!!param}
            onChange={()=>param?remove():enable(item)}/>
          <span>{operator}</span><code title={path}>{path}</code>
          <b>{Number.isFinite(node.value)?node.value:'—'}</b>
        </label>
        {param && <div className="fa-bounds">
          <label>Name<input type="text" aria-label={'Name for '+path} maxLength={32}
            value={param.name} onChange={e=>patch({name:e.target.value})}/></label>
          {(['min','max'] as const).map(key=>{
            const label = key==='min'?'Minimum':'Maximum'
            return <label key={key}>{label}
              <input type="number" aria-label={label+' for '+path} step="any" min={-1e6} max={1e6}
                value={Number.isFinite(param[key])?param[key]:''} onFocus={e=>e.currentTarget.select()}
                onChange={e=>patch({[key]:e.target.valueAsNumber})}/>
            </label>
          })}
        </div>}
      </div>
    })}
  </div>
}

function Definition({source,seed,saved,cancel,saving,setSaving}:Props & {
  source:Source, saving:boolean, setSaving:(saving:boolean)=>void
}) {
  const original=seed.edit
  const variant=original?.provenance.source==='discovered'
  const update=variant?undefined:original
  const [name,rename]=useState(variant?source.name.slice(0,62)+' · variant':source.name)
  const [description,describe]=useState(source.description??'')
  const [program,write]=useState(source.program)
  const [parameters,setParams]=useState(source.parameters??[])
  const [validation,setValidation]=useState<{program:Instruction,code?:string,error?:string}|null>(null)
  const [error,fail]=useState('')
  const [dropped,warn]=useState(false)
  const items=literals(program)
  const code=validation?.program===program?validation.code:null
  const issue=editError(program) || (validation?.program===program && validation.error) || parameterIssue(parameters)
  const disabled=saving || !!issue || !code || !name.trim()

  useEffect(()=>{
    if (editError(program)) return
    let alive=true
    const timer=setTimeout(()=>{
      programs.validate(program).then(({pseudocode})=>{
        if (alive) setValidation({program,code:pseudocode})
      }).catch(e=>{if (alive) setValidation({program,error:e.message})})
    },130)
    return ()=>{alive=false;clearTimeout(timer)}
  },[program])

  function change(next:Instruction) {
    // The shared builder preserves node identity when moving steps. Follow each
    // bound constant through moves and unbind it if its operand was removed.
    const values=literals(next)
    const retained=parameters.flatMap(p=>{
      const old=items.find(x=>x.path===p.path)!
      const match=values.find(x=>x.node===old.node && x.operator===old.operator)
        ?? values.find(x=>x.path===p.path && x.operator===old.operator && !items.some(i=>i.node===x.node))
      return match?[{...p,path:match.path,default:match.node.value}]:[]
    })
    if (retained.length!==parameters.length) warn(true)
    setParams(retained)
    write(next)
    fail('')
  }

  async function save() {
    if (disabled) return
    setSaving(true)
    fail('')
    const details={name:name.trim(),description:description.trim()}
    try {
      const item=source.ruleId
        ? await dna.importRule({...details,ruleId:source.ruleId})
        : await dna.save({...details,program,parameters,...(variant?{derivedFrom:callFor(original)}:{})},update)
      saved(item)
    } catch(e) {
      fail((e as Error).message)
      setSaving(false)
    }
  }

  return <fieldset disabled={saving}>
    {source.ruleId && <p className="fa-note fa-learned">The verified rule keeps its original evidence. Create a manual variant in the library to adjust its numbers.</p>}
    {variant && <p className="fa-note">This saves a separate manual variant linked to {original.name} v{original.version}. The learned rule stays unchanged.</p>}
    {update && <p className="fa-note">A new version preserves v{update.version} for existing compositions.</p>}
    <div className="fa-meta">
      <label>Function name<input type="text" maxLength={72} placeholder="Name this function"
        value={name} onChange={e=>rename(e.target.value)}/></label>
      <label>Description<textarea rows={2} maxLength={500} placeholder="What does this function do?"
        value={description} onChange={e=>describe(e.target.value)}/></label>
    </div>
    <div className="lab-code">
      <h3><Braces/>Pseudocode{code&&<span><CircleCheck size={13}/>Validated DSL</span>}</h3>
      <pre>{code || (issue?'Check the program below.':'Validating…')}</pre>
    </div>
    {!source.ruleId && <>
      <details className="fa-builder" open={source===blank || !!update}>
        <summary>Edit program<ChevronDown size={14}/></summary>
        <Builder program={program} onChange={change}/>
      </details>
      {dropped && <p className="fa-note">An edited operation lost a parameter. Check the bindings below.</p>}
      {items.length>0 && <Adjustable items={items} parameters={parameters}
        change={next=>{setParams(next);warn(false);fail('')}}/>}
    </>}
    <div className="fa-actions">
      {(issue||error) && <p role="alert"><AlertCircle size={14}/>{issue||error}</p>}
      <div>
        <button className="secondary" onClick={cancel}>Cancel</button>
        <button className="primary" disabled={disabled} onClick={()=>void save()}>
          <Save size={15}/>{saving?'Saving…':update?'Save version':'Save function'}
        </button>
      </div>
    </div>
  </fieldset>
}

export function Author(props:Props) {
  const {seed}=props
  const [saving,setSaving]=useState(false)
  const [selection,select]=useState(presets[0].name)
  const [manual,setManual]=useState<Source[]>([])
  const [learned,setLearned]=useState<Source[]>([])
  const [error,fail]=useState('')
  const direct=!!(seed.program||seed.edit)

  useEffect(()=>{
    if (direct) return
    let alive=true
    const missed=(e:Error)=>{if (alive) fail(e.message)}
    programs.list().then(rows=>{if (alive) setManual(rows)}).catch(missed)
    intelligence.list().then(rows=>{
      if (alive) setLearned(rows.map(row=>({...row,ruleId:row.id})))
    }).catch(missed)
    return ()=>{alive=false}
  },[direct])

  const preset=presets.find(p=>p.name===selection)
  const source:Source=seed.edit ?? (seed.program?{program:seed.program,name:seed.name??'',ruleId:seed.ruleId}
    : preset ?? (selection==='custom'?blank:selection.startsWith('ai')?learned[+selection.slice(2)]:manual[+selection.slice(2)]))
  const label=seed.edit?(seed.edit.provenance.source==='discovered'?'Manual variant':'New version')
    : source.ruleId?'AI-discovered':!direct&&preset?'Manual example':'Manual'
  return <div className="dna-author">
    <h3><Dna/>Function DNA<span className={source.ruleId?'fa-learned':''}>{label}</span></h3>
    {!direct && <div className="lab-select">
      <select aria-label="Function source" disabled={saving} value={selection} onChange={e=>select(e.target.value)}>
        <option value="custom">Custom program</option>
        <optgroup label="Predefined examples · manual">
          {presets.map(p=><option key={p.name}>{p.name}</option>)}
        </optgroup>
        {manual.length>0 && <optgroup label="Saved programs">
          {manual.map((p,i)=><option key={i} value={'pr'+i}>{p.name}</option>)}
        </optgroup>}
        {learned.length>0 && <optgroup label="AI discoveries">
          {learned.map((p,i)=><option key={p.ruleId} value={'ai'+i}>{p.name}</option>)}
        </optgroup>}
      </select><ChevronDown size={14}/>
    </div>}
    {error && <p role="alert">{error}</p>}
    <Definition key={selection} source={source} saving={saving} setSaving={setSaving} {...props}/>
  </div>
}
