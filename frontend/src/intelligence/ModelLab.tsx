import { useEffect, useLayoutEffect, useMemo, useState, type CSSProperties } from 'react'
import { ArrowLeftRight, ChevronDown, ChevronLeft, ChevronRight, CheckCircle2, CircleX,
  Cpu, Pause, Play, RotateCw } from 'lucide-react'
import { intelligence, type Method, type Mode, type ModelInfo, type Search } from './client'
import { useTeaching } from './session'
import './modelLab.css'

const labels = {default:'Default', symbolic:'Symbolic', ml:'ML-guided'}
const methods:Method[] = ['symbolic','ml']
const ms = (n:number)=>(n>0 && n<.01?'<0.01':n.toFixed(2))+' ms'
const count = (n:number)=>n.toLocaleString('en-US')

function ModelDetails({info}:{info:ModelInfo}) {
  if (!info.available) return <p className="ml-message" role="status" aria-label="Model unavailable">
    {info.reason || 'Model unavailable. Symbolic search remains available.'}
  </p>
  const v = info.validation
  const features = [...info.importance].sort((a,b)=>b.value-a.value)
  return <div className="ml-model">
    <div className="lab-row"><b>{info.model}</b><small>Available</small></div>
    <div className="ml-facts">
      <span><b>{count(info.trainingTasks)}</b>Training tasks</span>
      <span><b>{count(info.trainingRows)}</b>Training rows</span>
      <span><b>{info.featureCount}</b>Features</span>
    </div>
    <details>
      <summary>Validation &amp; feature importance</summary>
      {v && <>
        <p>Validation results across synthetic tasks</p>
        <dl className="ml-validation">
          <div><dt>Top 1</dt><dd>{v.top1.toFixed(3)}</dd></div>
          <div><dt>Top 5</dt><dd>{v.top5.toFixed(3)}</dd></div>
          <div><dt title="Mean reciprocal rank">MRR</dt><dd>{v.mrr.toFixed(3)}</dd></div>
          <div><dt>Budget recovery</dt><dd>{v.budgetRecovery.toFixed(3)}</dd></div>
          <div><dt>Ranking time</dt><dd>{ms(v.rankMs)}</dd></div>
        </dl>
      </>}
      <p>Schema {info.schema} · {count(info.sizeBytes)} bytes</p>
      {features.length>0?<div className="ml-features" aria-label="Feature importance">
        {features.map(f=><div key={f.name} title={f.name+' · '+f.value}>
          <code>{f.name}</code>
          <i><span style={{width:f.value/(features[0].value||1)*100+'%'}}/></i>
          <span>{Number(f.value.toPrecision(3))}</span>
        </div>)}
      </div>:<p>No importance values reported by this model.</p>}
    </details>
  </div>
}

// Local playback is opt-in. Its clock only moves the cursor through the
// completed response, and never drives elapsed-time or evaluation counters.
function Replay({run}:{run:Search}) {
  const {order,mode} = run.ranking
  const [step,seek] = useState(0)
  const [playing,play] = useState(false)
  const candidates = useMemo(()=>new Map([...run.consistent,...run.rejected].map(c=>[c.id,c])),[run])
  const last = order.length-1
  useLayoutEffect(()=>{seek(0);play(false)},[run])
  useEffect(()=>{
    if (!playing) return
    const timer = window.setTimeout(()=>{
      if (step<last) seek(step+1)
      else play(false)
    },340)
    return ()=>window.clearTimeout(timer)
  },[playing,step,last])
  function move(i:number){play(false);seek(i)}
  if (!order.length) return null
  const start = Math.max(0,Math.min(step-1,order.length-4))
  return <div className={'ml-replay '+mode}>
    <div className="lab-row">
      <h3>{labels[mode]} order</h3>
      {run.ranking.elapsedMs[step]!=null && <small title="Search time through this evaluation">
        {ms(run.ranking.elapsedMs[step])}
      </small>}
      <button className="ml-link" aria-label={playing?'Pause replay':'Replay evaluations'}
        title="Replay recorded order at a fixed viewing speed" onClick={()=>{
          if (!playing && step===last) seek(0)
          play(!playing)
        }}>{playing?<Pause/>:<Play/>}{playing?'Pause':'Replay'}</button>
    </div>
    <div className="ml-cards">
      {order.slice(start,start+4).map((id,i)=>{
        const c = candidates.get(id)!
        const current = start+i===step
        return <button key={id} aria-current={current?'step':undefined} onClick={()=>move(start+i)}
          className={c.consistent?'verified':'rejected'} title={c.pseudocode}>
          <span>{start+i+1}</span>
          <code>{c.pseudocode}</code>
          {c.consistent?<CheckCircle2 aria-label="Verified"/>:<CircleX aria-label="Rejected"/>}
        </button>
      })}
    </div>
    <div className="ml-scrub">
      <button aria-label="Previous evaluation" disabled={!step} onClick={()=>move(step-1)}><ChevronLeft/></button>
      <input aria-label="Evaluation step" type="range" min={1} max={order.length}
        style={{'--fill':(last?step/last*100:0)+'%'} as CSSProperties}
        value={step+1} onChange={e=>move(e.target.valueAsNumber-1)}/>
      <span>{step+1} / {order.length}</span>
      <button aria-label="Next evaluation" disabled={step===last} onClick={()=>move(step+1)}><ChevronRight/></button>
    </div>
  </div>
}

function Results({report,disabled,available}:{report:Search,disabled:boolean,available:boolean}) {
  const [other,setOther] = useState<Search|null>(null)
  const [inspectOther,inspect] = useState(false)
  const [busy,wait] = useState(false)
  const [error,fail] = useState('')
  useLayoutEffect(()=>{setOther(null);inspect(false);wait(false);fail('')},[report])
  const run = inspectOther && other ? other : report
  async function compare() {
    const {id,selected} = useTeaching.getState()
    wait(true)
    fail('')
    try {
      const mode = report.ranking.mode==='ml'?'symbolic':'ml'
      const result = await intelligence.discover(id,selected,mode)
      if (useTeaching.getState().report!==report) return
      if (result.ranking.mode!==mode)
        throw Error(result.ranking.reason || 'The requested ranking method is unavailable.')
      // A comparison is only meaningful if both runs checked the same programs.
      const same = (key:'consistent'|'rejected')=>{
        const ids = new Set(report[key].map(c=>c.id))
        return ids.size===result[key].length && result[key].every(c=>ids.has(c.id))
      }
      if (!same('consistent') || !same('rejected'))
        throw Error('The candidate sets differ. Run discovery again before comparing.')
      setOther(result)
      inspect(true)
    } catch(e) {
      if (useTeaching.getState().report===report) fail((e as Error).message)
    } finally {
      if (useTeaching.getState().report===report) wait(false)
    }
  }
  return <div className="ml-results">
    <div className="lab-row">
      <h3>Search timing</h3>
      {!other && available && <button className="ml-link" disabled={disabled||busy} onClick={()=>void compare()}>
        <ArrowLeftRight/>{busy?'Comparing…':'Compare methods'}
      </button>}
    </div>
    {error && <p className="ml-message" role="alert">{error}</p>}
    <div className="ml-table">
      <div><span>Method</span><span>First match</span><span>Ranking</span><span>Total</span></div>
      {methods.map(method=>{
        const item = report.ranking.mode===method?report:other
        if (!item) return null
        const r = item.ranking
        return <button key={method} aria-pressed={item===run} aria-label={'Inspect '+labels[method]+' order'}
          onClick={()=>inspect(item===other)}>
          <b>{labels[method]}</b><span>{r.firstVerified===null?'—':'#'+r.firstVerified}</span>
          <span>{ms(r.rankMs)}</span><span>{ms(r.totalMs)}</span>
        </button>
      })}
    </div>
    <p>First match fits all examples. Total includes all checks.</p>
    <div className="ml-facts">
      <span><b>{run.ranking.generated}</b>Generated</span>
      <span><b>{run.evaluated}</b>Evaluated</span>
      <span><b>{run.rejected.length}</b>Rejected</span>
      <span><b>{run.consistent.length}</b>Verified</span>
    </div>
    <Replay key={run.ranking.mode} run={run}/>
  </div>
}

export function ModelLab({mode,setMode,report,disabled,rerun}:{
  mode:Mode,setMode:(m:Mode)=>void,report:Search|null,disabled:boolean,rerun:()=>void
}) {
  const [open,expand] = useState(false)
  const [info,setInfo] = useState<ModelInfo|null>(null)
  const [error,fail] = useState('')
  useEffect(()=>{
    if (!open) return
    let alive = true
    fail('')
    intelligence.model().then(result=>{if(alive)setInfo(result)}).catch(e=>{
      if(alive){setInfo(null);fail(e.message)}
    })
    return ()=>{alive=false}
  },[open])
  const actual = report?.ranking.mode ?? (mode==='default'?info?.defaultMode??mode:mode)
  return <div className="model-lab">
    <button className="ml-toggle" aria-label="ML Laboratory" aria-expanded={open} onClick={()=>expand(!open)}>
      <Cpu size={16}/>ML Laboratory
      <span>{report?'Last run · ':''}{labels[actual]}</span><ChevronDown size={14}/>
    </button>
    {open && <div className="ml-body">
      {error?<p className="ml-message" role="alert">{error}</p>:
        info?<ModelDetails info={info}/>:<p>Reading model details…</p>}
      <div className="lab-row">
        <h3>Next search</h3>
        {report && <button className="ml-link" disabled={disabled} onClick={rerun}><RotateCw/>Discover again</button>}
      </div>
      <div className="lab-tabs" aria-label="Ranking method">
        {(['default',...methods] as Mode[]).map(item=><button key={item} aria-pressed={mode===item}
          disabled={disabled||(item==='ml'&&!info?.available)} onClick={()=>setMode(item)}>{labels[item]}</button>)}
      </div>
      {info && <p>Default · {labels[info.defaultMode]}. Every program is checked.</p>}
      {report?.ranking.reason && report.ranking.reason!==info?.reason && <p className="ml-message">{report.ranking.reason}</p>}
      {report && <Results report={report} available={!!info?.available} disabled={disabled}/>}
    </div>}
  </div>
}
