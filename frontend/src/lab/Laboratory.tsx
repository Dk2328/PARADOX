import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { AlertCircle, ArrowLeft, BookMarked, Braces, Check, ChevronDown, CircleCheck,
  Dna, Eye, FlaskConical, Plus, Save, Undo2, X } from 'lucide-react'
import { useEditor } from '../store'
import { Builder } from './Builder'
import { constant, editError, examples, sequence, type Instruction } from './ast'
import { programs, type Saved } from './client'
import { Targets, useExecution, type Scope } from './execution'
import { Trace } from './Trace'
import './lab.css'

const fresh = () => sequence({op:'SET_HEIGHT',value:constant(40)})
export function Laboratory() {
  const buildings = useEditor(s=>s.buildings)
  const selected = useEditor(s=>s.selected)
  const busy = useEditor(s=>s.busy)
  const placing = useEditor(s=>s.placing)
  const [scope,setScope] = useState<Scope>('all')
  const [ids,pick] = useState<string[]>(selected?[selected]:[])
  const [preset,setPreset] = useState('ex0')
  const [program,write] = useState<Instruction>(examples[0].program)
  const [library,setLibrary] = useState<Saved[]>([])
  const [name,setName] = useState('')
  const [saving,setSaving] = useState(false)
  const [code,setCode] = useState('')
  const [issue,validation] = useState('')
  const [error,fail] = useState('')
  const [working,setWorking] = useState(false)
  const scroll = useRef<HTMLDivElement>(null)
  const targets = scope==='all' ? null : scope==='current' ? (selected?[selected]:[]) : ids.filter(id=>buildings.some(b=>b.id===id))
  const run = useExecution(program,targets,fail)
  const {session,preview,changed,compare,apply,cancel} = run
  const disabled = working || run.disabled
  const invalid = !!issue || !code

  useEffect(()=>{
    let ignore = false
    programs.list().then(items=>{if(!ignore)setLibrary(items)}).catch(e=>{if(!ignore)fail(e.message)})
    return ()=>{ignore=true}
  },[])

  useEffect(()=>{
    setCode('')
    const invalidTree = editError(program)
    validation(invalidTree ?? '')
    if (invalidTree) return
    let ignore = false
    const timer = setTimeout(()=>{
      programs.validate(program)
        .then(r=>{if(!ignore)setCode(r.pseudocode)})
        .catch(e=>{if(!ignore)validation(e.message)})
    },150)
    return ()=>{ignore=true;clearTimeout(timer)}
  },[program])

  useLayoutEffect(()=>{
    if (scroll.current) scroll.current.scrollTop = 0
  },[session])

  function choose(value:string) {
    let next:Instruction
    if (value==='new') next = fresh()
    else if (value.startsWith('ex')) next = examples[Number(value.slice(2))].program
    else next = library.find(entry=>entry.id===value)!.program
    setPreset(value)
    setScope(['ex0','ex4'].includes(value)?'all':selected?'current':'all')
    write(next)
    setSaving(false)
    fail('')
  }

  async function saveRule() {
    setWorking(true)
    fail('')
    try {
      const item = await programs.save(name.trim(),program)
      setLibrary(existing=>[item,...existing])
      setPreset(item.id)
      setSaving(false)
      useEditor.setState({notice:'Program saved to library'})
    } catch (e) {fail((e as Error).message)}
    finally {setWorking(false)}
  }

  const showError = error || issue
  return <aside className="laboratory flex flex-col" aria-label="Rule Laboratory">
    <div className="panel-head flex items-center justify-between">
      <h2 className="flex items-center gap-2.5"><FlaskConical/>Rule Laboratory</h2>
      <button className="icon" aria-label="Close laboratory" title="Return to inspector" onClick={useEditor.getState().toggleLab}><X/></button>
    </div>
    <div className="lab-scroll flex-1 min-h-0 overflow-y-auto" ref={scroll}>
      {session ? <Trace report={session.report} edit={cancel}/> : <>
        <div className="lab-source">
          <div className="lab-row">
            <h3><BookMarked/>{preset.startsWith('ex')?'Built-in example':preset==='new'?'Custom program':'Saved program'}</h3>
            <button className="text-btn" title="Create program" onClick={()=>choose('new')}><Plus size={14}/>New</button>
            <button className="text-btn" disabled={invalid||working} onClick={()=>{
              setName(preset==='new'?'':preset.startsWith('ex')?examples[Number(preset.slice(2))].name:
                library.find(item=>item.id===preset)?.name??'')
              setSaving(!saving)
            }}><Save size={13}/>Save as</button>
          </div>
          <div className="lab-select">
            <select aria-label="Program" value={preset} onChange={e=>choose(e.target.value)}>
              <option value="new">Custom program</option>
              <optgroup label="Built-in examples · hand-authored">
                {examples.map(({name},i)=><option key={i} value={'ex'+i}>{name}</option>)}
              </optgroup>
              {library.length>0 && <optgroup label="Saved programs">
                {library.map(item=><option value={item.id} key={item.id}>{item.name}</option>)}
              </optgroup>}
            </select><ChevronDown size={14}/>
          </div>
          {saving && <form className="lab-save" onSubmit={e=>{e.preventDefault();void saveRule()}}>
            <input aria-label="Program name" autoFocus type="text" placeholder="Name this program" maxLength={72}
              value={name} onChange={e=>setName(e.target.value)}/>
            <button disabled={working||!name.trim()||invalid} type="submit" className="secondary">Save program</button>
          </form>}
        </div>
        <button className="dna-transfer" disabled={invalid||working} onClick={()=>
          useEditor.getState().toggleComposition({program,name:preset==='new'?'':preset.startsWith('ex')
            ?examples[Number(preset.slice(2))].name:library.find(item=>item.id===preset)?.name})}>
          <Dna size={15}/>Save to Function DNA</button>
        <Targets scope={scope} setScope={setScope} ids={ids} pick={pick}/>
        <Builder program={program} onChange={p=>{write(p);fail('');setPreset('new')}}/>
        <div className="lab-code">
          <h3><Braces/>Pseudocode{!invalid&&<span><CircleCheck size={13}/>Validated</span>}</h3>
          <pre>{code || (issue ? 'Check the rule below.' : 'Validating…')}</pre>
        </div>
      </>}
    </div>
    <div className="lab-foot">
      {showError && <div role="alert"><AlertCircle size={15}/>{showError}</div>}
      {placing && <p>Finish placing the building or press Esc.</p>}
      {!session ? <button className="primary w-full" disabled={disabled || invalid || targets?.length===0 || !buildings.length}
        onClick={()=>void compare()}><Eye size={17}/>{working||run.working?'Working…':'Preview rule'}</button> :
        preview ? <>
          {changed.length>0 && <p>Apply saves this run and any pending edits.</p>}
          <div className="flex items-center gap-2.5">
            <button className="secondary flex-1" onClick={cancel}>Cancel</button>
            <button className="primary flex-[1.5]" disabled={disabled || !changed.length} onClick={()=>void apply()}>
              <Check size={16}/>{busy==='Applying'?'Applying…':'Apply & save'}</button>
          </div>
        </> : <div className="flex gap-2">
          <button className="secondary flex-1" onClick={()=>useEditor.getState().step('undo')}><Undo2 size={15}/>Undo program</button>
          <button className="primary flex-1" onClick={cancel}><ArrowLeft size={15}/>Edit rule</button>
        </div>}
    </div>
  </aside>
}
