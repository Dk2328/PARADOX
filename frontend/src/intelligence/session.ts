import { create } from 'zustand'
import { limits, type Action } from '../model'
import { useEditor } from '../store'
import type { Search } from './client'

export const maxEvidence = 24
export const manual = (a:Action)=>!['program','undo','redo'].includes(a.type)
// Mirror the API for immediate feedback on pending, unsaved edits.
export function unsupported(a:Action) {
  if (a.type!=='update') return 'Only manual changes to existing buildings can be used.'
  if (a.changedProperties.some(k=>!(k in limits))) return 'Appearance and category edits are unsupported.'
  if (a.changedProperties.length>1 && !a.changedProperties.every(k=>k==='x'||k==='z'))
    return 'Change one dimension, rotation or the X/Z position per edit.'
  return ''
}

interface Teaching {
  id:string
  active:boolean
  captured:string[]
  selected:string[]
  marked:string[]
  report:Search|null
}
const empty = ():Teaching=>({id:'',active:false,captured:[],selected:[],marked:[],report:null})
export const useTeaching = create<Teaching>(()=>empty())
export const clearSession = ()=>useTeaching.setState(empty())

export function selectEvidence(selected:string[]) {
  useTeaching.setState({selected,marked:selected,report:null})
}

// The recorder is the only source of evidence. A preview changes buildings,
// never the action array. Loading, navigation and program commits cannot teach.
useEditor.subscribe((state,prev)=>{
  if (prev.busy==='Resetting' && !state.busy && !state.error) return clearSession()
  if (state.studioOpen!==prev.studioOpen) {
    useTeaching.setState(s=>({active:false,marked:state.studioOpen?s.selected:[]}))
  }
  const {active,selected,captured} = useTeaching.getState()
  if (!active || state.demonstrations===prev.demonstrations) return
  const added = state.demonstrations.slice(prev.demonstrations.length).filter(manual)
  if (!added.length) return
  const ids = added.filter(a=>!unsupported(a)).map(a=>a.id)
  const next = [...selected,...ids].slice(0,maxEvidence)
  useTeaching.setState({
    captured:[...captured,...added.map(a=>a.id)], selected:next, marked:next, report:null,
  })
})
