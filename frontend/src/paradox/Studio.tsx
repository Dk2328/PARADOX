import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { ArrowLeft, ArrowRight, BookMarked, ChevronRight, ListChecks, ScanSearch, ShieldAlert, X } from 'lucide-react'
import { useEditor } from '../store'
import { programs, type Saved } from '../lab/client'
import { Targets, type Scope } from '../lab/execution'
import { dna, callFor, type DNA } from '../composition/client'
import { intelligence, scene, type Discovery } from '../intelligence/client'
import { paradox, type Constraint, type History, type Method, type Job, type Report, type Source } from './client'
import { Numeric, BudgetControls, DemoControls, SearchControls, initialDomain, initialBudget, probe } from './Inputs'
import { Laboratory } from './Laboratory'
import { Viewer, statuses } from './Viewer'
import { useConflict, type Overlay } from './Visual'
import './studio.css'

const modes = ['Check Current City','Search for Failure','Built-in demos'] as const
type Mode = typeof modes[number]
const builtins = {movement:'Movement',spacing:'Clearance'}
const clearFocus = ()=>useConflict.setState({overlay:null})
const token = (v:DNA)=>v.id+'@'+v.version
const display = (v:number|string|null,unit:string)=>typeof v==='number'?Number(v.toFixed(6))+' '+unit:v??'—'

const Verification=lazy(()=>import('./Verification'))
export function ParadoxStudio({preset}:{preset?:string}) {
  const [verify,setVerify]=useState(preset==='verify')
  const [lab,setLab] = useState(false)
  const [mode,setMode] = useState<Mode>(modes[0])
  const [rules,updateRules] = useState<Constraint[]>([])
  const [skipped,skip] = useState<string[]>([])
  const [items,library] = useState<DNA[]>([])
  const [manual,loadManual] = useState<Saved[]>([])
  const [discoveries,loadDiscoveries] = useState<Discovery[]>([])
  const [history,records] = useState<History[]>([])
  const [choice,choose] = useState('')
  const [source,change] = useState<Source>({})
  const [inputs,update] = useState([probe('A',10)])
  const [scope,setScope] = useState<Scope>('current')
  const [ids,pick] = useState<string[]>([])
  const [budget,limit] = useState(initialBudget)
  const [domain,bounds] = useState(initialDomain)
  const [method,select] = useState<Method>('boundary')
  const [report,view] = useState<Report|null>(null)
  const [job,track] = useState<Job|null>(null)
  const [pending,wait] = useState(false)
  const [error,fail] = useState('')
  const panel = useRef<HTMLDivElement>(null)
  const active = useRef(true)
  const task = useRef<string|null>(null)
  const generation = useRef(0)
  const overlay = useConflict(s=>s.overlay)
  const buildings = useEditor(s=>s.buildings)
  const selected = useEditor(s=>s.selected)
  const revision = useEditor(s=>s.revision)
  const busy = useEditor(s=>!!s.busy || !!s.original || !!s.placing)
  const searching = mode===modes[1]
  const demo = mode===modes[2]
  const fn = items.find(f=>token(f)===choice)
  const targets = scope==='all'?null:scope==='current'?(selected?[selected]:[]):ids.filter(id=>buildings.some(b=>b.id===id))
  const enabled = rules.filter(r=>r.enabled)
  const requirements = source.demo?[]:enabled.filter(r=>!skipped.includes(r.id))
  const ready = source.demo || (requirements.length && (searching || !choice || targets===null || targets.length))

  const refresh = ()=>void paradox.history().then(records).catch(e=>fail(e.message))
  useEffect(()=>{
    if(preset==='movement'||preset==='spacing') {
      setLab(false)
      configure(preset)
      setMode(modes[2])
    } else if(preset==='verify')setVerify(true)
    else if(preset==='requirements')workspace(true)
  },[preset])
  useEffect(()=>{
    active.current=true
    Promise.all([paradox.rules(),dna.list(),programs.list(),intelligence.list(),paradox.history()])
      .then(([r,f,m,d,h])=>{
        if (!active.current) return
        updateRules(r);library(f);loadManual(m);loadDiscoveries(d);records(h)
      }).catch(e=>fail(e.message))
    return ()=>{
      active.current=false
      if(task.current) void paradox.cancel(task.current).catch(()=>{})
    }
  },[])
  useEffect(()=>clearFocus,[buildings,revision])
  function saved(rule:Constraint) {
    updateRules(old=>[rule,...old.filter(r=>r.id!==rule.id)])
    skip(old=>old.filter(id=>id!==rule.id))
  }
  function configure(key:string) {
    choose(key)
    const item = items.find(v=>token(v)===key)
    if (key==='movement'||key==='spacing') {
      const move=key==='movement'
      update(move?[probe('A',10)]:[probe('A',0),probe('B',30)])
      change({demo:key,factor:move?2:1.5,clearance:5})
    } else if (item) change({calls:[callFor(item)]})
    else if (key.startsWith('program:')) change({programId:key.slice(8)})
    else if (key.startsWith('rule:')) change({ruleId:key.slice(5)})
    else change({})
  }
  function switchMode(next:Mode) {
    if (next===modes[2] && !source.demo) configure('movement')
    if (next===modes[0] && source.demo) configure('')
    fail('');setMode(next);clearFocus()
  }
  function workspace(edit:boolean) {
    setLab(edit);fail('');clearFocus()
    panel.current?.scrollTo(0,0)
  }
  function show(r:Report) {
    clearFocus();view(r);refresh()
  }
  function focus(value:Overlay) {
    view(null)
    const original=report?.trace?.original
    if (revision!==report?.sceneRevision || !original || original.length!==buildings.length ||
        original.some((b,i)=>Object.keys(b).some(k=>b[k as keyof typeof b]!==buildings[i][k as keyof typeof b]))) {
      fail('The city changed since this report. Run a new city check before focusing.')
      return
    }
    useConflict.setState({overlay:value})
    const points=[...value.current,...value.original]
    const left=Math.min(...points.map(b=>b.x-b.width/2)), right=Math.max(...points.map(b=>b.x+b.width/2))
    const back=Math.min(...points.map(b=>b.z-b.depth/2)), front=Math.max(...points.map(b=>b.z+b.depth/2))
    useEditor.getState().camera('Perspective',{...points[0],x:(left+right)/2,z:(back+front)/2,
      height:Math.max(...points.map(b=>b.height)),width:right-left,depth:front-back})
  }
  async function open(id:string) {
    wait(true);fail('')
    try {view(await paradox.load(id));clearFocus()}
    catch(e){fail((e as Error).message)}
    finally{wait(false)}
  }
  async function cancel() {
    if (!task.current) return
    const id=task.current
    try {
      const stopped=await paradox.cancel(id)
      if (stopped.state==='cancelled' && task.current===id) {
        generation.current++;task.current=null;track(null);wait(false);fail('Search cancelled.')
      }
    } catch(e){fail((e as Error).message)}
  }
  async function run() {
    const invalid = panel.current?.querySelector<HTMLInputElement>('input:invalid')
    if(invalid) {
      invalid.closest('details')?.setAttribute('open','')
      invalid.reportValidity()
      return
    }
    const id=++generation.current
    const current=()=>active.current && generation.current===id
    fail('');wait(true);clearFocus()
    const data={source,budget,rules:requirements.map(({id,version})=>({id,version}))}
    try {
      if(!searching) {
        const result = await paradox.analyze(demo?{...data,inputs}:{...data,scene:scene(),targets:choice?targets:null})
        if(current())show(result)
        return
      }
      let state=await paradox.search({...data,domain,method})
      if(!current()){await paradox.cancel(state.id);return}
      track(state);task.current=state.id
      while(state.state==='running') {
        await new Promise(resolve=>setTimeout(resolve,180))
        if(!current())return
        state=await paradox.job(state.id)
        if(!current())return
        track(state)
      }
      if(!state.reportId) throw new Error(state.error||'Search cancelled.')
      const result=await paradox.load(state.reportId)
      if(current())show(result)
    } catch(e){if(current())fail((e as Error).message)}
    finally {if(current()){task.current=null;track(null);wait(false)}}
  }

  return <aside className="laboratory pc-studio flex flex-col" aria-label={lab?'Constraint Laboratory':'Paradox Chamber'}>
    <div className="panel-head flex items-center justify-between">
      <h2 className="flex items-center gap-2.5">{lab?<><ListChecks/>Constraint Laboratory</>:<><ShieldAlert/>Paradox Chamber</>}</h2>
      <button className="icon" aria-label="Close analysis workspace" onClick={useEditor.getState().toggleParadox}><X/></button>
    </div>
    <div className="lab-scroll flex-1 min-h-0 overflow-y-auto" ref={panel}>
      {verify&&<Suspense fallback={null}><Verification close={()=>setVerify(false)}/></Suspense>}
      {lab?<><button className="pc-link pc-back" onClick={()=>workspace(false)}><ArrowLeft size={14}/>Back to chamber</button>
        <Laboratory rules={rules} saved={saved} chamber={()=>{switchMode(modes[0]);workspace(false)}}/></>:
      <>
        {overlay && <div className="pc-focus"><span>{overlay.constraint.name}<small>{overlay.current.map(b=>b.id).join(' · ')}</small>
          {overlay.check && <small>Actual {display(overlay.check.actual,overlay.check.unit)} · Required {display(overlay.check.required,overlay.check.unit)}</small>}</span>
          <button className="pc-link" onClick={clearFocus}>Clear focus</button></div>}
        <fieldset disabled={pending}>
          <button className="pc-link pc-back" style={{color:'#7ce7c1'}} onClick={()=>setVerify(true)}>
            <ListChecks size={15}/>Verification Laboratory<ArrowRight size={14}/></button>
          <div className="pc-mode">
            <div className="lab-tabs">{modes.map(m=><button key={m} aria-pressed={mode===m} onClick={()=>switchMode(m)}>{m}</button>)}</div>
            <p>{demo&&source.demo==='movement'?'Move, then expand. The distance should equal the final width. Run Analysis to compare them, then choose Generate Repairs. This example leaves your city unchanged.':demo?'Run an editable example in isolation.':searching?'Generate hypothetical buildings and test for violations.':
              'Check all '+buildings.length+' buildings against the selected requirements. Changes stay in the report.'}</p>
          </div>
          {demo?<div className="lab-tabs">{Object.entries(builtins).map(([k,v])=><button key={k}
            aria-pressed={source.demo===k} onClick={()=>configure(k)}>{v}</button>)}</div>:
            <section className="pc-part"><label>Function or composition
              <select aria-label="Function or composition" value={choice} onChange={e=>configure(e.target.value)}>
                <option value="">{searching?'Input state only':'Current state · no transformation'}</option>
                {items.length>0 && <optgroup label="Function DNA">{items.map(f=><option key={token(f)} value={token(f)}>
                  {f.calls?'Sequence · ':''}{f.name} · v{f.version}</option>)}</optgroup>}
                {manual.length>0 && <optgroup label="Rule Laboratory">{manual.map(v=><option key={v.id} value={'program:'+v.id}>{v.name}</option>)}</optgroup>}
                {discoveries.length>0 && <optgroup label="Intelligence Studio">{discoveries.map(v=><option key={v.id} value={'rule:'+v.id}>{v.name}</option>)}</optgroup>}
                {searching && <optgroup label="Built-in demonstrations">{Object.entries(builtins).map(([k,v])=>
                  <option key={k} value={k}>{v}</option>)}</optgroup>}
              </select></label>
              {fn && source.calls && <>
                <details><summary>View pseudocode</summary><pre>{fn.pseudocode}</pre></details>
                {fn.parameters.map(p=><Numeric key={p.name} label={p.name} min={p.min} max={p.max}
                  n={source.calls![0].args[p.name]} set={n=>{const c=source.calls![0];change({calls:[{...c,args:{...c.args,[p.name]:n}}]})}}/>)}
              </>}
              {!searching && !choice && !items.length && !manual.length && !discoveries.length &&
                <p>Save a program in Rule Laboratory or Composition Studio to test its effects here.</p>}
            </section>}
          {source.demo && <DemoControls source={source} change={change} inputs={inputs} update={update} searching={searching}/>}
          {!demo && !searching && choice && <Targets scope={scope} setScope={setScope} ids={ids} pick={pick} title="Transform in report"/>}
          {!source.demo && <section className="pc-part">
            <div className="lab-row"><h3>Requirements · {requirements.length}</h3>
              <button className="pc-link" onClick={()=>workspace(true)}>Constraint Laboratory<ArrowRight size={14}/></button></div>
            {enabled.map(c=><label className="pc-check pc-rule" key={c.id}><input type="checkbox" checked={!skipped.includes(c.id)}
              onChange={e=>skip(e.target.checked?skipped.filter(id=>id!==c.id):[...skipped,c.id])}/>
              <span>{c.name}<small>{c.scope.category || (c.scope.ids.length?c.scope.ids.length+' selected':'All buildings')} · {c.timing==='each'?'Every step':'Final state'}</small></span>
              <small>v{c.version}</small></label>)}
            {!enabled.length && <div className="pc-empty"><ListChecks size={20}/><div><strong>No enabled requirements</strong>
              <p>Create a requirement in the laboratory or try a built-in demo.</p></div></div>}
          </section>}
          {searching && <SearchControls domain={domain} change={bounds} method={method} select={select}/>}
          <BudgetControls searching={searching} budget={budget} change={limit}/>
          <details className="pc-history"><summary>Analysis history · {history.length}</summary>
            {history.length===0 && <p>Runs appear here. Save a report to keep it beyond the last 24 unsaved runs.</p>}
            {history.map(h=><button key={h.id} onClick={()=>void open(h.id)} aria-label={'Open '+(h.name||h.subject)}>
              {h.regression && <BookMarked size={14}/>}<span>{h.name||h.subject}
                <small data-status={h.status}>{statuses[h.status]} · {new Date(h.createdAt).toLocaleString()}</small></span>
              <ChevronRight size={15}/></button>)}
          </details>
        </fieldset>
      </>}
    </div>
    <div className="pc-bottom">
      {error && <p role="alert">{error}</p>}
      {!lab && (job?<div className="pc-running"><span role="status">{job.tested} tested · {Math.round(job.elapsedMs)} ms</span>
        <button className="secondary" onClick={()=>void cancel()}>Cancel search</button></div>:
        <button className="primary w-full" disabled={pending||busy||!ready} onClick={()=>void run()}>
          <ScanSearch size={16}/>{pending?'Analyzing…':'Run Analysis'}</button>)}
    </div>
    {report && <Viewer report={report} close={()=>view(null)} saved={refresh} focus={focus} show={show}/>}
  </aside>
}
