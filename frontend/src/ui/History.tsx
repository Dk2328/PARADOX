import { useMemo, useState } from 'react'
import { ChevronDown, ChevronUp, Download, History as Clock, Redo2, Undo2 } from 'lucide-react'
import type { Action } from '../model'
import { useEditor } from '../store'
import { useTeaching } from '../intelligence/session'

function describe(a:Action) {
  if (!a.before || !a.after) return (a.after ? 'Added ' : 'Removed ') + a.buildingId
  return a.changedProperties.map(k=>{
    const unit = k==='rotation' ? '°' : typeof a.before![k]==='number' ? ' m' : ''
    return k+' '+a.before![k]+unit+' → '+a.after![k]+unit
  }).join(', ')
}

function download() {
  const log = useEditor.getState().demonstrations
  const blob = new Blob([JSON.stringify(log,null,2)], {type:'application/json'})
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = 'harbor-demonstrations.json'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),1000)
}

export function History() {
  const log = useEditor(s=>s.demonstrations)
  const marked = useTeaching(s=>s.marked)
  const evidence = useMemo(()=>new Set(marked),[marked])
  const undo = useEditor(s=>s.past.length)
  const redo = useEditor(s=>s.future.length)
  const [open,toggle] = useState(false)
  const {step} = useEditor.getState()
  return <div className={'history '+(open?'open':'')}>
    <div className="history-bar flex items-center gap-1">
      <button className="expand flex items-center gap-2.5" aria-expanded={open} onClick={()=>toggle(!open)}>
        <Clock size={17}/> Demonstrations <span className="count">{log.length}</span>
        {open?<ChevronDown size={15}/>:<ChevronUp size={15}/>}
      </button>
      <div className="ml-auto flex items-center gap-1">
        {open && <button title="Export action history as JSON" className="icon" onClick={download}><Download/></button>}
        <button className="step" disabled={!undo} title="Undo (Ctrl+Z)" onClick={()=>step('undo')}><Undo2/>Undo</button>
        <button className="step" disabled={!redo} title="Redo (Ctrl+Y)" onClick={()=>step('redo')}><Redo2/>Redo</button>
      </div>
    </div>
    {open && <div className="log">
      {!log.length ? <p>Edits appear here when you finish changing a building.</p> :
        log.slice().reverse().map(a=><details key={a.id}>
          <summary><time>{new Date(a.timestamp).toLocaleTimeString([], {hour12:false})}</time>
            <strong className="capitalize">{a.type}
              {evidence.has(a.id) && <span role="img" aria-label="Teaching demonstration"
                title="Teaching demonstration" className="ml-2 text-violet-300">◆</span>}
            </strong>
            <b className="truncate">{(a.after??a.before)?.name}</b>
            <span className="truncate">{describe(a)}</span>
          </summary>
          {Object.entries(a.differences).map(([key,delta])=>{
            const ratio = a.ratios[key as keyof typeof a.ratios]
            return <div key={key} className="metric">{key} Δ {delta>0?'+':''}{+delta.toPrecision(10)}{key==='rotation'?'°':' m'}
              {ratio!==undefined && ' · '+(+ratio.toPrecision(8))+'×'}</div>
          })}
          <pre>{JSON.stringify(a,null,2)}</pre>
        </details>)}
    </div>}
  </div>
}
