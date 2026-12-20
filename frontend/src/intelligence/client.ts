import { request } from '../api'
import { useEditor } from '../store'
import type { Instruction } from '../lab/ast'

interface Check {
  demonstrationId:string
  matched:boolean
  predicted:Record<string,number>
  unexpected:string[]
  error:string|null
}
export interface Rule {
  program:Instruction
  pseudocode:string
}
export interface Candidate extends Rule {
  id:string
  status:'consistent'|'rejected'|'eliminated'
  score:number[]
  matched:number
  preserved:number
  invalid:number
  nodes:number
  depth:number
  constants:number
  consistent:boolean
  checks:Check[]
}
export type Method = 'ml'|'symbolic'
export type Mode = Method|'default'
export interface ModelInfo {
  available:boolean
  model:string
  defaultMode:Method
  reason:string
  featureCount:number
  trainingTasks:number
  trainingRows:number
  sizeBytes:number
  schema:string
  validation:{top1:number,top5:number,mrr:number,budgetRecovery:number,rankMs:number}|null
  importance:{name:string,value:number}[]
}
export interface Ranking {
  requested:Mode
  mode:Method
  model:string
  reason:string
  generated:number
  rankMs:number
  totalMs:number
  firstVerified:number|null
  order:string[]
  elapsedMs:number[]
}
export interface Search {
  ranking:Ranking
  evaluated:number
  checks:number
  executions:number
  exhausted:boolean
  tolerance:number
  message:string
  consistent:Candidate[]
  rejected:Candidate[]
}
export interface Discovery extends Rule {
  name:string
  id:string
  sessionId:string
  demonstrationIds:string[]
}

export const scene = ()=>{
  const {revision,buildings,demonstrations} = useEditor.getState()
  return {revision,buildings,demonstrations}
}
const post = <T>(path:string,data:object)=>request<T>('intelligence/'+path,'POST',{scene:scene(),...data})
export const intelligence = {
  model:()=>request<ModelInfo>('intelligence/model'),
  start:()=>post<{id:string}>('sessions',{}),
  discover:(sessionId:string,demonstrationIds:string[],mode:Mode)=>
    post<Search>('discover',{sessionId,demonstrationIds,mode}),
  list:()=>request<Discovery[]>('intelligence/rules'),
  save:(sessionId:string,demonstrationIds:string[],program:Instruction,name:string)=>
    post<Discovery>('rules',{sessionId,demonstrationIds,program,name}),
}
