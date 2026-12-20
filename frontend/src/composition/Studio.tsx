import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { AlertCircle, ArrowDownUp, Check, Eye, Undo2, Workflow, X } from 'lucide-react'
import { useEditor } from '../store'
import { Targets, type Scope } from '../lab/execution'
import { isChanged } from '../lab/client'
import { scene } from '../intelligence/client'
import { Editor } from './Editor'
import { Author } from './Author'
import { Playback } from './Playback'
import { dna, type Call, type Compiled, type DNA, type Run, type Seed, type Trace, type Comparison } from './client'
import './studio.css'

interface Preview { run:Run, a:Trace, pair?:Comparison }

export function CompositionStudio() {
  const selected = useEditor(s=>s.selected)
  const buildings = useEditor(s=>s.buildings)
  const revision = useEditor(s=>s.revision)
  const log = useEditor(s=>s.demonstrations)
  const editing = useEditor(s=>!!(s.original||s.placing))
  const lock = useEditor(s=>!!s.busy)
  const [library,update] = useState<DNA[]>([])
  const [author,edit] = useState<Seed|null>(()=>useEditor.getState().compositionSeed)
  const [calls,change] = useState<Call[]>([])
  const [alternate,compare] = useState<Call[]|null>(null)
  const [scope,setScope] = useState<Scope>('current')
  const [ids,pick] = useState<string[]>(selected?[selected]:[])
  const [plan,show] = useState<Compiled|null>(null)
  const [issue,explain] = useState('')
  const [error,fail] = useState('')
  const [working,wait] = useState(false)
  const [session,setSession] = useState<Preview|null>(null)
  const [order,inspect] = useState<'a'|'b'>('a')
  const [applied,done] = useState<Trace|null>(null)
  const [atEnd,ready] = useState(true)
  const scroll = useRef<HTMLDivElement>(null)
  const ticket = useRef(0)
  const targets = scope==='all'?null:scope==='current'?(selected?[selected]:[]):ids.filter(id=>buildings.some(b=>b.id===id))
  const targetKey = JSON.stringify(targets)
  const report = session?.pair?.[order] ?? session?.a
  const changed = report?.results.filter(isChanged).length ?? 0
  const same = alternate && JSON.stringify(alternate)===JSON.stringify(calls)
  const busy = lock || working || editing
  const targetName = targets===null?'Entire scene · '+buildings.length:
    scope==='list'?targets.length+' selected buildings':buildings.find(b=>b.id===selected)?.name??'Select a building'

  async function refresh() { update(await dna.list()) }
  useEffect(()=>{void refresh().catch(e=>fail(e.message))},[])
  useEffect(()=>{
    let active = true
    show(null)
    explain('')
    if (!calls.length) return
    if (calls.some(c=>Object.values(c.args).some(n=>!Number.isFinite(n)))) {
      explain('Fill in every parameter before previewing.')
      return
    }
    const timer = setTimeout(()=>dna.validate(calls)
      .then(result=>{if(active)show(result)})
      .catch(e=>{if(active)explain(e.message)}),100)
    return ()=>{active=false;clearTimeout(timer)}
  },[calls,library])

  useLayoutEffect(()=>{
    ticket.current++
    setSession(null)
    wait(false)
    fail('')
    return ()=>{ticket.current++}
  },[buildings,revision,log,calls,alternate,targetKey,editing])
  useLayoutEffect(()=>{if (scroll.current) scroll.current.scrollTop=0},[author,session,alternate!==null])

  function cancel() {
    ticket.current++
    setSession(null)
    wait(false)
    fail('')
  }
  async function preview() {
    if (busy || !plan || same) return
    const id = ++ticket.current
    fail('')
    wait(true)
    done(null)
    const run = {scene:scene(),calls,targets}
    try {
      const pair = alternate ? await dna.compare(run,alternate) : undefined
      const a = pair?.a ?? await dna.preview(run)
      if (ticket.current===id) {
        inspect('a')
        ready(true)
        setSession({run,a,pair})
      }
    } catch(e) { if (id===ticket.current) fail((e as Error).message) }
    finally { if (id===ticket.current) wait(false) }
  }
  async function apply() {
    if (busy || !session || !report || !changed || !atEnd) return
    const run = {...session.run,calls:report.calls}
    const current = scene()
    if (run.scene.buildings!==current.buildings || run.scene.revision!==current.revision) return
    useEditor.setState({busy:'Applying'})
    fail('')
    try {
      const result = await dna.execute(run,report.traceId)
      useEditor.getState().acceptProgram(result.scene,result.report.results.filter(isChanged))
      if (order==='b') change(report.calls)
      compare(null)
      done(result.report)
      setSession(null)
    } catch(e) {
      useEditor.setState({busy:null})
      fail((e as Error).message)
    }
  }

  return <aside className="laboratory composition flex flex-col" aria-label="Composition Studio">
    <div className="panel-head flex items-center justify-between">
      <h2 className="flex items-center gap-2.5"><Workflow/>Composition Studio</h2>
      <button className="icon" aria-label="Close Composition Studio" title="Return to inspector"
        onClick={()=>useEditor.getState().toggleComposition()}><X/></button>
    </div>
    <div className="lab-scroll flex-1 min-h-0 overflow-y-auto" ref={scroll}>
      <div hidden={!!author||!!session}>
        {applied && log.at(-1)?.groupId===applied.traceId && <div className="dna-applied">
          <Check size={15}/>Saved · {applied.results.filter(isChanged).length} changed
          <button className="dna-link" onClick={()=>useEditor.getState().step('undo')}><Undo2/>Undo composition</button>
        </div>}
        <Editor library={library} calls={calls} change={next=>{show(null);change(next)}} alternate={alternate}
          compare={compare} author={edit} refresh={refresh} plan={plan} issue={issue} busy={busy}/>
        <Targets scope={scope} setScope={setScope} ids={ids} pick={pick}/>
      </div>
      {author && <Author seed={author} cancel={()=>edit(null)} saved={item=>{
        update(list=>[item,...list])
        edit(null)
        useEditor.setState({notice:item.name+' · v'+item.version+' saved to Function DNA'})
      }}/>}
      {report && <Playback library={library} report={report} pair={session?.pair} order={order}
        inspect={inspect} ready={ready}/>}
    </div>
    {(!author || error) && <div className="lab-foot">
      {error && <div role="alert"><AlertCircle size={15}/>{error}</div>}
      {report ? <>
        <p>{!changed?'No final changes in this order.':!atEnd?'Return to the final step to apply.':
          'Apply saves '+changed+' building'+(changed===1?'':'s')+' and all pending edits.'}</p>
        <div className="flex gap-2">
          <button className="secondary flex-1" onClick={cancel}>Cancel</button>
          <button className="primary flex-[2]" disabled={busy||!changed||!atEnd} onClick={()=>void apply()}>
            <Check size={16}/>{session?.pair?'Apply order '+order.toUpperCase():'Apply composition'}</button>
        </div>
      </>:!author && <>
        <button className="preview-target" title="Change target" onClick={()=>
          scroll.current?.querySelector('.target-picker')?.scrollIntoView({block:'nearest'})}>
          <span className="truncate">Target · {targetName}</span><span>Change</span>
        </button>
        <button className="primary w-full" disabled={busy||!plan||!!same||targets?.length===0||!buildings.length}
          onClick={()=>void preview()}>
          {alternate?<ArrowDownUp size={16}/>:<Eye size={16}/>}
          {working?'Evaluating…':alternate?'Compare orders':'Preview composition'}
        </button>
      </>}
    </div>}
  </aside>
}
