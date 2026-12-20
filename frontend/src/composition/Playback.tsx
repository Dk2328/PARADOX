import { useEffect, useLayoutEffect, useState, type CSSProperties } from 'react'
import { CheckCircle2, Crosshair, Pause, Play, SkipBack, SkipForward, StepBack, StepForward } from 'lucide-react'
import type { Building } from '../model'
import { useEditor } from '../store'
import { ChamberModels } from '../intelligence/ChamberModels'
import { isChanged } from '../lab/client'
import type { Comparison, DNA, Journey, Trace } from './client'

const fields = ['height','width','depth','x','z','rotation','color'] as const
const display = (b:Building, key:typeof fields[number]) =>
  String(b[key])+(key==='rotation'?'°':key==='color'?'':' m')
const snapshot = (r:Journey, step:number)=>step===0?r.before:r.stages[step-1].after

function Outcomes({pair,index,order,inspect}:{
  pair:Comparison,index:number,order:'a'|'b',inspect:(o:'a'|'b')=>void
}) {
  const {before,after:a} = pair.a.results[index]
  const b = pair.b.results[index].after
  const differences = pair.differences[index].properties
  return <section className="dna-comparison">
    <h3>Execution order · final states</h3>
    <div className="dna-models">
      <ChamberModels original={before} outcomes={[a,b]} page={0} perPage={2}
        selected={order==='a'?0:1} eliminated={[]}/>
      <div><span>Original</span><span>Order A</span><span>Order B</span></div>
    </div>
    <table aria-label="Final outcomes">
      <thead><tr><th>Property</th><th>Original</th><th>A</th><th>B</th><th>B − A</th></tr></thead>
      <tbody>{fields.filter(k=>before[k]!==a[k]||before[k]!==b[k]).map(k=>
        <tr key={k} className={differences.includes(k)?'changed':''}>
          <th>{k}</th>{[before,a,b].map((v,i)=><td key={i}>{display(v,k)}</td>)}
          <td>{a[k]===b[k]?'—':k==='color'?'Changed':
            (b[k]>a[k]?'+':'')+Number((b[k]-a[k]).toFixed(6))+(k==='rotation'?'°':' m')}</td>
        </tr>)}</tbody>
    </table>
    <p>{differences.length?'Execution differences · '+differences.map(k=>k==='x'||k==='z'?k.toUpperCase():k).join(', ')+'.':'Same final state for both orders.'}
      {(a.x!==before.x||b.x!==before.x||a.z!==before.z||b.z!==before.z)&&' Travel is scaled to fit.'}</p>
    <div className="lab-tabs">
      {(['a','b'] as const).map(key=><button key={key} aria-pressed={order===key} onClick={()=>inspect(key)}>
        Inspect order {key.toUpperCase()}</button>)}
    </div>
  </section>
}

export function Playback({library,report,pair,order,inspect,ready}:{
  library:DNA[], report:Trace, pair?:Comparison, order:'a'|'b',
  inspect:(o:'a'|'b')=>void, ready:(v:boolean)=>void
}) {
  const selected = useEditor(s=>s.selected)
  const [id,choose] = useState(()=>report.results.find(r=>r.before.id===selected)?.before.id??
    report.results.find(isChanged)?.before.id??report.results[0].before.id)
  const [playing,play] = useState(false)
  const last = report.calls.length
  const [cursor,seek] = useState({step:last,from:0})
  const {step,from} = cursor
  const index = Math.max(0,report.results.findIndex(r=>r.before.id===id))
  const r = report.results[index]
  const state = snapshot(r,step)
  const stage = r.stages[step-1]
  const names = report.calls.map(c=>library.find(f=>f.id===c.functionId && f.version===c.version)?.name??c.functionId)
  function jump(next:number,animate=false) {
    play(false)
    seek({step:next,from:animate?step:next})
  }
  useLayoutEffect(()=>{
    if (report.results.some(v=>v.before.id===selected) && selected) choose(selected)
  },[selected])
  useLayoutEffect(()=>{
    // Only the ghost layer receives intermediate states. The recorder and
    // editor buildings retain the exact pre-preview snapshot.
    const ghosts = report.results.map(row=>({
      before:row.before, after:snapshot(row,step),
      origin:from!==step?snapshot(row,from):undefined,
    })).filter(isChanged)
    useEditor.setState({ghosts})
    return ()=>{useEditor.setState({ghosts:[]})}
  },[report,step,from])
  useLayoutEffect(()=>{ready(!playing&&step===last)},[playing,step,last,ready])
  useEffect(()=>{
    if (!playing) return
    const timer = setTimeout(()=>{
      if (step===last) play(false)
      else seek({step:step+1,from:step})
    },step===0?520:1300)
    return ()=>clearTimeout(timer)
  },[playing,step,last])

  return <div className="dna-playback">
    <div className="lab-row">
      <h3>Execution preview</h3>
      <span className="run-status"><CheckCircle2 size={14}/>{report.results.filter(isChanged).length} of {report.results.length} changed</span>
    </div>
    <div className="lab-row dna-inspect">
      <select aria-label="Inspect building" value={id} onChange={e=>choose(e.target.value)}>
        {report.results.map(row=><option key={row.before.id} value={row.before.id}>
          {row.before.name} · {row.before.id}{isChanged(row)?'':' · unchanged'}
        </option>)}
      </select>
      <button className="icon" aria-label="Focus inspected building" title="Focus building"
        onClick={()=>useEditor.getState().camera('Perspective',r.before)}><Crosshair size={16}/></button>
    </div>
    {pair && <Outcomes pair={pair} index={index} order={order} inspect={key=>{
      if (key!==order) {jump(last);inspect(key)}
    }}/>}
    <section className="dna-transport">
      <div className="lab-row">
        <h3>{pair?'Order '+order.toUpperCase()+' · ':''}Step {step} / {last}</h3>
        <strong>{step===0?'Original state':names[step-1]}</strong>
      </div>
      <input type="range" aria-label="Execution step" min="0" max={last} step="1" value={step}
        style={{'--fill':(step/last*100)+'%'} as CSSProperties}
        onChange={e=>jump(e.target.valueAsNumber)}/>
      <div className="dna-controls">
        <button aria-label="Initial state" title="Initial state" disabled={!step} onClick={()=>jump(0)}><SkipBack/></button>
        <button aria-label="Previous step" title="Previous step" disabled={!step} onClick={()=>jump(step-1,true)}><StepBack/></button>
        <button className="dna-play" aria-label={playing?'Pause playback':'Play sequence'} onClick={()=>{
          if (!playing && step===last) jump(0)
          play(!playing)
        }}>{playing?<Pause/>:<Play/>}{playing?'Pause':'Play'}</button>
        <button aria-label="Next step" title="Next step" disabled={step===last} onClick={()=>jump(step+1,true)}><StepForward/></button>
        <button aria-label="Final state" title="Final state" disabled={step===last} onClick={()=>jump(last)}><SkipForward/></button>
      </div>
    </section>
    <table className="dna-metrics" aria-label="Building properties by step">
      <thead><tr><th>Property</th><th>Initial</th><th>Step {step}</th><th>Final</th></tr></thead>
      <tbody>{fields.map(k=><tr key={k} data-property={k} className={state[k]!==r.before[k]?'changed':''}>
        <th>{k}</th>{[r.before,state,r.after].map((b,i)=><td key={i}>{display(b,k)}</td>)}
      </tr>)}</tbody>
    </table>
    <h3>Interpreter trace</h3>
    <div className="dna-timeline">
      {names.map((name,i)=><button key={i} aria-current={step===i+1?'step':undefined}
        onClick={()=>jump(i+1,true)}>
        <CheckCircle2/><span>{i+1}</span><strong>{name}</strong><small>v{report.calls[i].version}</small>
      </button>)}
    </div>
    {stage ? <ol className="dna-trace">
      {stage.steps.map((s,i)=><li key={i}>
        <b>{s.op}</b><code>{s.expression}</code><output>{s.result}</output>
      </li>)}
    </ol>:<p>Before the first function.</p>}
    <details className="dna-script"><summary>Compiled pseudocode</summary><pre>{report.pseudocode}</pre></details>
  </div>
}
