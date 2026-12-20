import { useState } from 'react'
import { ArrowLeft, ArrowRight, Braces, CheckCircle2, ChevronDown, Crosshair, ListTree } from 'lucide-react'
import { isChanged, type Report } from './client'
import { useEditor } from '../store'

const fields = ['height','width','depth','x','z','rotation','color'] as const
export function Trace({report,edit,discovered=false}:{report:Report,edit:()=>void,discovered?:boolean}) {
  const selected = useEditor(s=>s.selected)
  const changed = report.results.filter(isChanged)
  const sorted = [...changed,...report.results.filter(result=>!isChanged(result))]
  const [id,choose] = useState(()=>changed.find(r=>r.before.id===selected)?.before.id ?? sorted[0].before.id)
  const current = sorted.find(r=>r.before.id===id) ?? sorted[0]
  const {before,after,steps} = current
  return <div className="lab-trace">
    <div className="lab-row">
      <button className="text-btn" onClick={edit}><ArrowLeft size={14}/>{report.preview&&!discovered?'Edit rule':'Back to rule'}</button>
      <span className="run-status"><CheckCircle2 size={14}/>{report.preview?'Preview ready':'Applied'}</span>
    </div>
    <h2>{changed.length} of {report.results.length} {report.results.length===1?'building':'buildings'} {report.preview?'affected':'changed'}</h2>
    {!changed.length && <p>This rule leaves the selected buildings unchanged.</p>}
    <div className="lab-row">
      <div className="lab-select">
        <select aria-label="Inspect result" value={before.id} onChange={e=>choose(e.target.value)}>
          {sorted.map(result=><option key={result.before.id} value={result.before.id}>
            {result.before.name} · {result.before.id}{!isChanged(result)?' · Unchanged':''}
          </option>)}
        </select><ChevronDown size={14}/>
      </div>
      <button className="icon" title="Focus on this building" aria-label="Focus on this building"
        onClick={()=>useEditor.getState().camera('Perspective',report.preview?before:after)}><Crosshair/></button>
    </div>
    <div className="comparison">
      <div><span>Property</span><span>Original</span><i/><span>{report.preview?'Proposed':'Applied'}</span></div>
      {fields.filter(k=>['height','width','depth'].includes(k)||(discovered&&['x','z'].includes(k))||before[k]!==after[k]).map(k=>{
        const unit = k==='rotation'?'°':k==='color'?'':' m'
        const diff = before[k]!==after[k]
        return <div key={k} className={diff?'diff':''}>
          <span>{k==='color'?'Colour':k}</span><b>{before[k]}{unit}</b>
          {diff ? <ArrowRight size={14}/> : <i/>}<b>{after[k]}{unit}</b>
        </div>
      })}
    </div>
    <div className="lab-steps">
      <h3><ListTree/>Execution trace</h3>
      {steps.map((step,i)=><div className="lab-step" key={i}>
        <div className="trace-index">{i+1}</div>
        <div><strong>{step.op}</strong><code>{step.expression}</code><output>{step.result}</output></div>
      </div>)}
    </div>
    <div className="lab-code">
      <h3><Braces/>Pseudocode</h3>
      <pre>{report.pseudocode}</pre>
    </div>
  </div>
}
