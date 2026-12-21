import {useRef,useState} from 'react'
import {Compass,X} from 'lucide-react'
import {useEditor} from '../store'

const stops=[
  ['teach','Teach a transformation','Start teaching. Double a height you can safely edit, for example 20 → 40. Stop teaching, then discover rules.'],
  ['clarify','Clarify intent','Open Active Learning on ambiguous evidence. Choose an interpreter outcome, inspect survivors and save your rule.'],
  ['compose','Compose functions','Save or import movement by width and width expansion in Function DNA. Add both to a sequence and play both orders.'],
  ['requirements','Define requirements','Choose a final displacement or minimum clearance requirement. Set its scope before saving.'],
  ['movement','Break an execution order','Editable preset · X 10 m, width 20 m. Run Analysis, inspect the final displacement, then Generate Repairs → Find repairs.'],
  ['spacing','Resolve a clearance conflict','Editable preset · 20 m widths, 30 m apart. Run Analysis and generate repairs. Protect positions, then try protecting dimensions instead.'],
  ['verify','Verify a solution','Select a program or repair. Check its bounds, run formal verification and inspect the certificate or replayed counterexample.'],
  ['compare','Compare and approve','Open a failed report → Generate Repairs → History. Compare results and verify your selection. Preview in city before approving or cancelling.'],
]
export function Tour({go}:{go:(key:string)=>void}) {
  const ref=useRef<HTMLDialogElement>(null!)
  const [visible,show]=useState(false)
  const disabled=useEditor(s=>!!s.busy||!!s.original||!!s.placing)
  function open(step:string) {
    ref.current.close()
    const s=useEditor.getState()
    if(step==='teach'||step==='clarify'){if(!s.studioOpen)s.toggleStudio()}
    else if(step==='compose'){if(!s.compositionOpen)s.toggleComposition()}
    else {
      go(step)
      if(!s.paradoxOpen)s.toggleParadox()
    }
  }
  return <>
    <button className="glass tour-entry" disabled={disabled} onClick={()=>{show(true);ref.current.showModal()}} aria-label="Guided demo" title="Guided demo">
      <Compass size={17}/><span>Guided demo</span></button>
    <dialog ref={ref} className="tour" aria-label="Guided demo" onClose={()=>show(false)}>
      {visible&&<>
      <div className="flex items-center justify-between"><h2>Teach it. Break it. Let intelligence rebuild it.</h2>
      <button aria-label="Close guide" className="icon" onClick={()=>ref.current.close()}><X/></button></div>
      <p>Teach rules with your own edits or try a built-in example without changing the city.</p>
      <button className="quick-example" onClick={()=>open('movement')}>
        <strong>Quick experience · About 1 minute</strong>
        <span>What happens if a building moves before it doubles in width?</span>
        <small>Open preset 05 · Run Analysis → Generate Repairs → Find repairs → Verify repair</small>
      </button>
      <div className="tour-grid">{stops.map(([id,title,body],i)=>
        <button key={id} onClick={()=>open(id)}><b>0{i+1}</b><span>{title}<small>{body}</small></span></button>)}</div>
      </>}
    </dialog>
  </>
}
