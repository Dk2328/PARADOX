import { Crosshair, MousePointer2, Square, CircleDot, ListChecks } from 'lucide-react'
import { selectedBuilding, useEditor } from '../store'
import { NumberInput } from '../ui/Inspector'
import type { Action } from '../model'
import { manual, maxEvidence, selectEvidence, unsupported, useTeaching } from './session'

export function describe(a:Action) {
  if (!a.before || !a.after) return a.type
  return a.changedProperties.map(key=>{
    const unit = key==='rotation'?'°':typeof a.after![key]==='number'?' m':''
    return key+' '+a.before![key]+unit+' → '+a.after![key]+unit
  }).join(' · ')
}

function Example({action:a,disabled}:{action:Action,disabled:boolean}) {
  const selected = useTeaching(s=>s.selected)
  const checked = selected.includes(a.id)
  const reason = unsupported(a)
  return <label className={'evidence'+(checked?' chosen':'')+(reason?' unsupported':'')}>
    {!reason && <input type="checkbox" aria-label={'Use demonstration '+a.id} checked={checked}
      disabled={disabled || (!checked && selected.length>=maxEvidence)}
      onChange={()=>selectEvidence(checked?selected.filter(id=>id!==a.id):[...selected,a.id])}/>}
    <span><b>{(a.after??a.before)?.name} <small>{a.buildingId}</small></b>
      <span>{describe(a)}</span>{reason && <small>{reason}</small>}</span>
  </label>
}

export function Evidence({start,disabled}:{start:()=>void,disabled:boolean}) {
  const {active,captured,selected} = useTeaching()
  const log = useEditor(s=>s.demonstrations)
  const building = useEditor(selectedBuilding)
  const ids = new Set(captured)
  const edits = log.filter(manual).reverse()
  const recent = edits.filter(a=>ids.has(a.id))
  const previous = edits.filter(a=>!ids.has(a.id))
  const example = (action:Action)=><Example key={action.id} action={action} disabled={disabled}/>
  return <>
    <section className="teach-session">
      <div className="lab-row">
        <h3><CircleDot/>{active?'Recording edits':'Manual examples'}</h3>
        {active?<button className="secondary pause" onClick={()=>{
          useEditor.getState().commit()
          useTeaching.setState({active:false})
        }}><Square size={12} fill="currentColor"/>Stop teaching</button>:
          <button className="primary teach-btn" disabled={disabled} onClick={start}>
            <CircleDot size={15}/>Start teaching</button>}
      </div>
      {active ? <>
        <p>Pick a building and edit one property. Press Enter to record each change.</p>
        {building ? <div key={building.id} className="teach-fields">
          <div className="lab-row"><b className="truncate">{building.name}</b><small>{building.id}</small>
            <button className="icon ml-auto" title="Focus building" aria-label="Focus building"
              onClick={()=>useEditor.getState().camera('Perspective',building)}><Crosshair size={15}/></button>
          </div>
          <div>{(['height','width','depth','rotation','x','z'] as const).map(k=>
            <div key={k}><span>{k==='x'||k==='z'?'Position':k}</span><NumberInput axis={k} value={building[k]}/></div>)}</div>
        </div>:<p>Select a building in the city to edit it.</p>}
      </>:<p>Teach a transformation with numeric edits, or select previous edits. Each search compares changes to the same property.</p>}
    </section>
    <section className="teach-evidence">
      <div className="lab-row"><h3><ListChecks/>Demonstrations</h3>
        <span className="tally">{selected.length} selected</span>
      </div>
      {selected.length>=maxEvidence && <p>Limit reached. Deselect an example to include another.</p>}
      {recent.length ? recent.map(example) : <div className="session-empty">
        <MousePointer2 size={19}/>
        <span>{active?'Waiting for a completed edit':'No edits recorded in this session'}</span>
      </div>}
      {previous.length>0 && <details className="previous">
        <summary>Previous edits · {previous.length}</summary>
        {previous.map(example)}
      </details>}
    </section>
  </>
}
