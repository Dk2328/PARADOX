import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { AlertCircle, ArrowLeft, BookMarked, BrainCircuit, Check, Dna, Eraser, Eye, GitBranch, Save, Undo2, X } from 'lucide-react'
import { useEditor } from '../store'
import { Targets, useExecution, type Scope } from '../lab/execution'
import { Trace } from '../lab/Trace'
import { intelligence, type Candidate, type Discovery, type Mode } from './client'
import { ModelLab } from './ModelLab'
import { clearSession, useTeaching } from './session'
import { Evidence } from './Evidence'
import { Hypotheses } from './Hypotheses'
import { useActiveLearning } from './active'
import { LearningPanel } from './Learning'
import { Chamber } from './Chamber'
import './studio.css'

const tabs = ['Teaching','Hypotheses','Active Learning','Saved rules'] as const
type Tab = typeof tabs[number]

export function IntelligenceStudio() {
  const {active,selected,report} = useTeaching()
  const busy = useEditor(s=>s.busy)
  const building = useEditor(s=>s.selected)
  const buildings = useEditor(s=>s.buildings)
  const placing = useEditor(s=>s.placing)
  const [tab,show] = useState<Tab>('Teaching')
  const [working,waitFor] = useState('')
  const [mode,setMode] = useState<Mode>('default')
  const [error,fail] = useState('')
  const [candidate,pick] = useState<Candidate|null>(null)
  const [library,updateLibrary] = useState<Discovery[]>([])
  const [saved,open] = useState<Discovery|null>(null)
  const [name,rename] = useState<string|null>(null)
  const [scope,setScope] = useState<Scope>('current')
  const [ids,setIds] = useState<string[]>(building?[building]:[])
  const serial = useRef(0)
  const scroll = useRef<HTMLDivElement>(null)
  const learning = useActiveLearning()
  const learn = tab==='Active Learning'
  const rule = learn?learning.chosen:tab==='Saved rules'?saved:tab==='Hypotheses' && report && candidate?.consistent?candidate:null
  const targets = scope==='all'?null:scope==='current'?(building?[building]:[]):ids.filter(id=>buildings.some(b=>b.id===id))
  const targetName = scope==='all'?'Entire district · '+buildings.length:scope==='current'?
    buildings.find(b=>b.id===building)?.name??'Select a building':targets?.length+' selected buildings'
  const run = useExecution(rule?.program??null,targets,fail)
  const {session,preview,changed,cancel} = run
  const disabled = !!busy || !!working || !!placing || run.working || learning.working

  useEffect(()=>{
    let alive = true
    intelligence.list().then(items=>{if(alive)updateLibrary(items)}).catch(e=>{if(alive)fail(e.message)})
    return ()=>{alive=false; serial.current++}
  },[])
  useLayoutEffect(()=>{
    if (!report) {
      pick(null)
      if (tab==='Hypotheses') show('Teaching')
    }
    if (scroll.current) scroll.current.scrollTop=0
  },[tab,session,report])

  function changeTab(next:Tab) {
    show(next)
    fail('')
    rename(null)
  }

  function startLearning() {
    changeTab('Active Learning')
    void learning.start()
  }

  function transfer(item:Discovery) {
    useEditor.getState().toggleComposition({program:item.program,name:item.name,ruleId:item.id})
  }

  async function submit(action:'start'|'discover'|'save', toLibrary=false) {
    if (disabled) return
    const ticket = ++serial.current
    waitFor(action)
    fail('')
    try {
      if(action==='save' && learn && name?.trim()) {
        const item = await learning.save(name.trim())
        if (serial.current!==ticket) return
        updateLibrary(items=>[item,...items.filter(entry=>entry.id!==item.id)])
        rename(null)
        useEditor.setState({notice:'Clarified rule saved'})
        if (toLibrary) transfer(item)
        return
      }
      let sessionId = useTeaching.getState().id
      if (!sessionId) {
        sessionId = (await intelligence.start()).id
        if (serial.current!==ticket) return
        useTeaching.setState({id:sessionId})
      }
      if (action==='start') {
        useTeaching.setState({active:true})
      } else if (action==='discover') {
        if (!selected.length) throw Error('Select at least one manual edit to discover rules.')
        const result = await intelligence.discover(sessionId,selected,mode)
        if (serial.current!==ticket || selected!==useTeaching.getState().selected) return
        useTeaching.setState({report:result})
        pick(null)
        changeTab('Hypotheses')
      } else if (candidate?.consistent && name?.trim()) {
        const item = await intelligence.save(sessionId,selected,candidate.program,name.trim())
        if (serial.current!==ticket) return
        updateLibrary(items=>[item,...items.filter(entry=>entry.id!==item.id)])
        rename(null)
        useEditor.setState({notice:'Discovered rule saved'})
        if (toLibrary) transfer(item)
      }
    } catch(e) {
      if (serial.current===ticket) fail((e as Error).message)
    } finally {
      if (serial.current===ticket) waitFor('')
    }
  }

  return <aside className="laboratory discovery flex flex-col" aria-label="Intelligence Studio">
    <div className="panel-head flex items-center justify-between">
      <h2 className="flex items-center gap-2.5"><BrainCircuit/>Intelligence Studio</h2>
      <button className="icon" aria-label="Close studio" title="Return to inspector"
        onClick={useEditor.getState().toggleStudio}><X/></button>
    </div>
    {!session && <div className="lab-tabs studio-tabs">
      {tabs.map(label=><button key={label} aria-pressed={label===tab}
        disabled={!!working || learning.working || run.working || (active && label!=='Teaching') || (label==='Hypotheses' && !report)}
        onClick={()=>changeTab(label)}>{label}</button>)}
    </div>}
    <div ref={scroll} className="lab-scroll flex-1 min-h-0 overflow-y-auto">
      {session?<Trace report={session.report} edit={cancel} discovered/>:<>
        {(tab==='Teaching'||tab==='Hypotheses') && <ModelLab mode={mode} setMode={setMode}
          report={tab==='Hypotheses'?report:null} disabled={disabled}
          rerun={()=>void submit('discover')}/>}
        {tab==='Teaching' && <Evidence start={()=>void submit('start')} disabled={disabled}/>}
        {learn && <LearningPanel learning={learning} start={startLearning} teach={()=>changeTab('Teaching')}/>}
        {tab==='Hypotheses' && report && <>
          {report.consistent.length>1 && <button className="secondary learn-launch w-full" disabled={disabled}
            onClick={startLearning}><BrainCircuit size={16}/>Start active learning</button>}
          <Hypotheses report={report} selected={candidate} choose={c=>{pick(c);rename(null);fail('')}}/>
        </>}
          {rule && (learn||tab==='Hypotheses') && (name===null?
            <button className="save-discovery" disabled={disabled} onClick={()=>rename('')}>
              <Save size={14}/>Save discovered rule</button>:
            <form className="lab-save" onSubmit={e=>{e.preventDefault();void submit('save')}}>
              <input type="text" maxLength={72} aria-label="Rule name" value={name} autoFocus placeholder="Name this rule"
                onChange={e=>rename(e.target.value)}/>
              <button type="submit" className="secondary" disabled={!name.trim()||disabled}>Save rule</button>
              <button type="button" className="icon" aria-label="Cancel naming" onClick={()=>rename(null)}><X size={14}/></button>
            </form>)}
        {tab==='Saved rules' && <div className="discoveries">
          <h3><BookMarked/>Discovered programs</h3>
          {!library.length && <p>Select a consistent hypothesis and save it here for reuse.</p>}
          {library.map(item=><button key={item.id} aria-pressed={saved?.id===item.id}
            onClick={()=>{open(item);fail('')}}>
            <b>{item.name}</b><small>{item.demonstrationIds.length} examples</small>
            <code>{item.pseudocode}</code>
          </button>)}
        </div>}
        {tab==='Saved rules' && saved && <button className="dna-transfer" disabled={disabled}
          onClick={()=>transfer(saved)}><Dna size={15}/>Save to Function DNA</button>}
        {rule && name!==null && <button className="dna-transfer" disabled={disabled||!name.trim()}
          onClick={()=>void submit('save',true)}><Dna size={15}/>Save and open Function DNA</button>}
        {rule && <Targets scope={scope} setScope={setScope} ids={ids} pick={setIds}/>}
      </>}
    </div>
    <div className="lab-foot">
      {error && <div role="alert"><AlertCircle size={15}/>{error}</div>}
      {placing && <p>Finish placing the building or press Esc.</p>}
      {session ? preview ? <>
        <p>Apply saves the program run and all pending edits.</p>
        <div className="flex gap-2">
          <button className="secondary flex-1" onClick={cancel}>Cancel</button>
          <button className="primary flex-[2]" disabled={run.disabled || !changed.length} onClick={()=>void run.apply()}>
            <Check size={16}/>Apply discovered rule</button>
        </div>
      </>:<div className="flex gap-2">
        <button className="secondary flex-1" onClick={()=>useEditor.getState().step('undo')}><Undo2 size={14}/>Undo program</button>
        <button className="primary flex-1" onClick={cancel}><ArrowLeft size={14}/>Back to rule</button>
      </div>:rule?<div>
        <button className="preview-target" title="Change target" onClick={()=>
          scroll.current?.querySelector('.target-picker')?.scrollIntoView({block:'nearest'})}>
          <span className="truncate">Target · {targetName}</span><span>Change</span>
        </button>
        <button className="primary w-full" disabled={disabled||run.disabled||targets?.length===0||!buildings.length}
          onClick={()=>void run.compare()}><Eye size={16}/>Preview discovered rule</button>
      </div>:
        tab==='Teaching'?<>
          <button className="primary teach-btn w-full" disabled={disabled||active||!selected.length}
            onClick={()=>void submit('discover')}><GitBranch size={16}/>{working==='discover'?'Evaluating programs…':'Discover rules'}</button>
          <button className="clear-teaching" disabled={disabled} onClick={()=>{clearSession();fail('')}}
            title="Keep scene edits and saved rules"><Eraser size={14}/>Clear teaching session</button>
        </>:<button className="secondary w-full" onClick={()=>changeTab('Teaching')}><ArrowLeft size={14}/>Back to evidence</button>}
    </div>
    {learn && learning.open && learning.current?.question &&
      <Chamber learning={learning} question={learning.current.question}/>}
  </aside>
}
