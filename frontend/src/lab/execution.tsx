import { useLayoutEffect, useRef, useState } from 'react'
import { ChevronDown, Layers, ListFilter } from 'lucide-react'
import { selectedBuilding, useEditor } from '../store'
import type { Instruction } from './ast'
import { programs, isChanged, type Report, type Run } from './client'

export type Scope = 'all' | 'current' | 'list'
export function Targets({scope, setScope, ids, pick, title='Apply to'}: {
  title?:string
  scope:Scope, setScope:(s:Scope)=>void, ids:string[], pick:(ids:string[])=>void
}) {
  const buildings = useEditor(s=>s.buildings)
  const selected = useEditor(selectedBuilding)
  const [filter,setFilter] = useState('')
  const [expanded,expand] = useState(true)
  return <div className="target-picker">
    <h3><Layers/>{title}</h3>
    <div className="lab-tabs">
      {(['current','list','all'] as Scope[]).map(s=>
        <button key={s} aria-pressed={scope===s}
          onClick={()=>{setScope(s);expand(true)}}>
          {s==='current'?'Selected':s==='list'?'Choose…':'Entire scene'}
        </button>)}
    </div>
    {scope==='all' && <div className="scope-note">{buildings.length} buildings in Harbor District</div>}
    {scope==='current' && <div className="scope-note truncate">
      {selected ? selected.name+' · '+selected.id : 'Click a building in the city to select it.'}
    </div>}
    {scope==='list' && <>
      <button className="scope-note flex gap-2 items-center" onClick={()=>expand(!expanded)}>
        <ListFilter size={14}/>{ids.length} selected<ChevronDown size={14}/>
      </button>
      {expanded && <div className="scope-list">
        <input type="search" placeholder="Filter by name, ID or category" aria-label="Filter buildings" value={filter}
          onChange={e=>setFilter(e.target.value)}/>
        <div>{buildings.filter(b=>(b.id+' '+b.name+' '+b.category).toLowerCase().includes(filter.toLowerCase().trim())).map(b=>
          <label key={b.id}><input type="checkbox" checked={ids.includes(b.id)}
            onChange={e=>pick(e.target.checked?[...ids,b.id]:ids.filter(id=>id!==b.id))}/>
            <span className="truncate">{b.name}</span><small>{b.id}</small>
          </label>)}</div>
      </div>}
    </>}
  </div>
}

interface Session { run:Run, report:Report }
const sceneData = () => {
  const {buildings,demonstrations,revision} = useEditor.getState()
  return {buildings,demonstrations,revision}
}

export function useExecution(program:Instruction|null, targets:string[]|null, fail:(error:string)=>void) {
  const buildings = useEditor(s=>s.buildings)
  const revision = useEditor(s=>s.revision)
  const busy = useEditor(s=>s.busy)
  const placing = useEditor(s=>s.placing)
  const original = useEditor(s=>s.original)
  const [working,setWorking] = useState(false)
  const [session,setSession] = useState<Session|null>(null)
  const serial = useRef(0)
  const targetKey = JSON.stringify(targets)
  const preview = session?.report.preview
  const changed = session?.report.results.filter(isChanged) ?? []
  const disabled = !!busy || working || !!placing || !!original

  // Any edit, save, reset or target change invalidates the comparison. A late
  // HTTP response must never put old ghosts back into the scene.
  useLayoutEffect(()=>{
    serial.current++
    setWorking(false)
    setSession(existing=>{
      if (!existing) return null
      const {run} = existing
      if (run.scene.buildings===buildings && run.scene.revision===revision &&
          run.program===program && JSON.stringify(run.targets)===targetKey && !placing) return existing
      return null
    })
    return ()=>{serial.current++; useEditor.setState({ghosts:[]})}
  },[program,buildings,revision,targetKey,placing])

  async function compare() {
    if (!program || disabled) return
    const ticket = ++serial.current
    setWorking(true)
    fail('')
    const run = {program,targets,scene:sceneData()}
    try {
      const report = await programs.preview(run)
      if (serial.current!==ticket) return
      setSession({run,report})
      useEditor.setState({ghosts: report.results.filter(isChanged)})
    } catch (e) {if(serial.current===ticket) fail((e as Error).message)}
    finally {if(serial.current===ticket)setWorking(false)}
  }

  async function apply() {
    if (!session || !preview || disabled || !changed.length) return
    const {run,report} = session
    const current = sceneData()
    if (run.scene.buildings!==current.buildings || run.scene.revision!==current.revision) return
    fail('')
    useEditor.setState({busy:'Applying'})
    try {
      const response = await programs.execute(run,report.traceId)
      useEditor.getState().acceptProgram(response.scene,response.report.results.filter(isChanged))
      setSession({run:{...run,scene:sceneData()},report:response.report})
    } catch (e) {
      useEditor.setState({busy:null})
      fail((e as Error).message)
    }
  }
  function cancel() {
    serial.current++
    setSession(null)
    setWorking(false)
    useEditor.setState({ghosts:[]})
    fail('')
  }

  return {session, preview, changed, disabled, working, compare, apply, cancel}
}
