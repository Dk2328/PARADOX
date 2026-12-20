import { request } from '../api'
import type { Building, Change, Scene } from '../model'
import type { Instruction } from '../lab/ast'
import type { Evaluation } from '../lab/client'

export interface Parameter { name:string, path:string, min:number, max:number, default:number }
export interface Call { functionId:string, version:number, args:Record<string,number> }
export interface DNA {
  id:string
  version:number
  createdAt:string
  name:string
  description:string
  program:Instruction
  pseudocode:string
  parameters:Parameter[]
  calls:Call[]|null
  provenance:{
    source:'manual'|'discovered'
    ruleId:string|null
    sessionId:string|null
    demonstrationIds:string[]
    activeId:string|null
    activeVersion:number|null
    clarifications:unknown[]
    derivedFrom:Call|null
  }
  reads:string[]
  writes:string[]
  valid:boolean
}
export interface Seed { edit?:DNA, name?:string, program?:Instruction, ruleId?:string }
export interface Dependency { fromIndex:number, toIndex:number, properties:string[], shared:string[] }
export interface Compiled {
  program:Instruction
  pseudocode:string
  dependencies:Dependency[]
  reads:string[]
  writes:string[]
}

interface Definition {name:string, description:string, program?:Instruction, calls?:Call[], parameters?:Parameter[], derivedFrom?:Call}
export interface Run { calls:Call[], targets:string[]|null, scene:Scene }
export interface Journey extends Change { stages:Evaluation[] }
export interface Trace {
  traceId:string
  preview:boolean
  calls:Call[]
  revision:number
  pseudocode:string
  results:Journey[]
}
export interface Difference { id:string, properties:(keyof Building)[] }
export interface Comparison { a:Trace, b:Trace, differences:Difference[] }
export const callFor = (item:DNA):Call=>({
  functionId:item.id, version:item.version,
  args:Object.fromEntries(item.parameters.map(p=>[p.name,p.default])),
})
export const dna = {
  list:()=>request<DNA[]>('functions?history=true'),
  save:(data:Definition, edit?:DNA)=>edit
    ? request<DNA>('functions/'+edit.id+'?expected='+edit.version,'PUT',data)
    : request<DNA>(data.calls?'compositions':'functions','POST',data),
  remove:async(item:DNA)=>{ await request('functions/'+item.id+'?expected='+item.version,'DELETE') },
  importRule:(data:{name:string,description:string,ruleId:string})=>
    request<DNA>('functions/discovered','POST',data),
  validate:(calls:Call[])=>request<Compiled>('compositions/validate','POST',{calls}),
  preview:(run:Run)=>request<Trace>('compositions/preview','POST',run),
  compare:(run:Run, alternate:Call[])=>request<Comparison>('compositions/compare','POST',{...run,alternate}),
  execute:(run:Run, previewId:string)=>request<{scene:Scene,report:Trace}>('compositions/execute','POST',{...run,previewId}),
}
