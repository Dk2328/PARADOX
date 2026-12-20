import { useEffect, useRef, useState } from 'react'
import { request } from '../api'
import type { Action, Axis, Building } from '../model'
import { scene, type Candidate, type Discovery } from './client'
import { useTeaching } from './session'

export type SessionSummary = {
  id:string, sessionId:string, status:string, version:number, surviving:number, answers:number
}
type Answer = {before:Building,after:Building,outcomeId:string|null,resynthesized:boolean}
export type Question = {
  id:string, original:Building, outcomes:{id:string,building:Building,candidateIds:string[]}[],
  entropy:number, expectedEntropy:number, gain:number, tested:number, invalid:number
}
export type LearningSession = {
  id:string, sessionId:string, version:number, fields:Axis[], status:string,
  message:string, question:Question|null, demonstrations:Action[],
  answers:Answer[], survivors:Candidate[], eliminated:Candidate[],
  history:{operation:string,remaining:number,question:Question|null,answer:Answer|null}[]
}
export type Operation = 'answer'|'correct'|'skip'|'next'|'complete'|'undo'
const root = 'intelligence/active'

export function useActiveLearning() {
  const [list,setList] = useState<SessionSummary[]>([])
  const [current,setCurrent] = useState<LearningSession|null>(null)
  const [chosen,choose] = useState<Candidate|null>(null)
  const [open,display] = useState(false)
  const [working,setWorking] = useState(false)
  const [removed,remove] = useState<number[]>([])
  const [error,fail] = useState('')
  const ticket = useRef(0)
  const listTicket = useRef(0)

  async function refresh() {
    const n = ++listTicket.current
    try {
      const states = await request<SessionSummary[]>(root)
      if(n===listTicket.current) setList(states)
    } catch(e) { if(n===listTicket.current) fail((e as Error).message) }
  }
  useEffect(()=>()=>{ticket.current++;listTicket.current++},[])

  async function load(fetchState:()=>Promise<LearningSession>, animate=false) {
    const serial = ++ticket.current
    setWorking(true)
    fail('')
    try {
      const result = await fetchState()
      if(serial!==ticket.current) return
      if (animate && current?.question) {
        const keep = new Set(result.survivors.map(c=>c.id))
        remove(current.question.outcomes.flatMap((o,i)=>o.candidateIds.some(id=>keep.has(id))?[]:[i]))
        if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches)
          await new Promise(done=>setTimeout(done,830))
        if(serial!==ticket.current) return
      }
      setCurrent(result)
      choose(result.survivors.length===1?result.survivors[0]:null)
      display(!!result.question)
      void refresh()
    } catch(e) {if(serial===ticket.current)fail((e as Error).message)}
    finally {if(serial===ticket.current){setWorking(false);remove([])}}
  }
  function start() {
    const {id,selected} = useTeaching.getState()
    return load(()=>request<LearningSession>(root,'POST',{sessionId:id,demonstrationIds:selected,scene:scene()}))
  }
  function resume(id:string) {
    return load(()=>request<LearningSession>(root+'/'+id))
  }
  function change(op:Operation, data:object={}) {
    if(!current||working) return
    const question = op==='undo'||op==='complete'?{}:{questionId:current.question?.id}
    return load(()=>request<LearningSession>(root+'/'+current.id+'/'+op,'POST',
      {version:current.version,...question,...data}),op==='answer'||op==='correct')
  }
  function save(name:string) {
    if(!current||!chosen) throw Error('Choose a surviving rule.')
    return request<Discovery>(root+'/'+current.id+'/save','POST',
      {version:current.version,candidateId:chosen.id,name})
  }
  return {list,current,chosen,choose,open,display,working,removed,error,refresh,start,resume,change,save}
}
export type Learning = ReturnType<typeof useActiveLearning>
export const value = (axis:Axis,n:number)=>String(+n.toFixed(6))+(axis==='rotation'?'°':' m')
export const summary = (fields:Axis[],b:Building)=>fields.map(k=>k.toUpperCase()+' '+value(k,b[k])).join(' · ')
