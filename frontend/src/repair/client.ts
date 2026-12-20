import {request} from '../api'
import type {Building,Change,Scene} from '../model'
import type {Constraint,Job as AnalysisJob,Ref,Report,Trace} from '../paradox/client'
import type {Instruction} from '../lab/ast'

export interface Policy {
  reorder:boolean,constants:boolean,parameters:boolean,expressions:boolean,conditions:boolean,
  insert:boolean,move:boolean,resize:boolean,combined:boolean,symmetric:boolean,
  protectLearned:boolean,protectDemos:boolean,protectClarifications:boolean,lockOrder:boolean,
  locked:number[],protect:string[],prefer:string[],movable:string[]|null,demonstrationIds:string[],
  weights:{program:number,geometry:number,parameter:number,complexity:number,preference:number},
  candidates:number,tests:number,timeoutMs:number,solverMs:number,seed:number,solver:boolean
}
export interface Config {
  policy:Policy,manual:{id:string,label:string}[],learned:number[],extra:Constraint[],
  params:{index:number,path:string,name:string,min:number,max:number,value:number}[],
  linkedDemos:number,clarifications:number
}
export interface Candidate {
  id:string,reportId:string,strategy:string,method:string,edits:string[],parameters:Record<string,number>,
  operations:{name:string,program:Instruction,origin:number|null,ids:string[]|null}[],
  limitations:string[],versions:Ref[],requirements:Ref[],status:'validated'|'provisional'|'rejected',
  reason:string,affected:string[],pseudocode:string[],replayed:boolean,testsPassed:number,
  evidencePassed:number,counterexample:Building[],cost:number|null,breakdown:Record<string,number>,rank:number|null
}
export interface Result {
  id:string,createdAt:string,reportId:string,index:number,policy:Policy,
  status:'validated'|'no_repair'|'inconclusive'|'unsupported'|'cancelled',candidates:Candidate[],
  notes:string[],elapsedMs:number,firstMs:number|null,evidenceCount:number,counterexamples:number,
  solverTimeout:boolean,truncated:boolean
}
export interface Inspection {candidate:Candidate,trace:Trace,rules:Constraint[]}
export interface Preview extends Inspection {id:string,changes:Change[],revision:number,originalTrace:Trace}
export interface Entry {id:string,reportId:string,createdAt:string,subject:string,status:string,
  saved:{candidateId:string,name:string,version:number}[]}
export type Job=Omit<AnalysisJob,'reportId'> & {resultId:string|null}
const root='repairs/'
const run=(id:string)=>root+'runs/'+id
const item=(id:string,cid:string)=>run(id)+'/candidates/'+cid
export const repair={
  config:(id:string)=>request<Config>(root+'policy/'+id),
  start:(reportId:string,index:number,policy:Policy)=>request<Job>(root+'search','POST',{reportId,index,policy}),
  job:(id:string)=>request<Job>(root+'jobs/'+id),
  cancel:(id:string)=>request<Job>(root+'jobs/'+id,'DELETE'),
  history:()=>request<Entry[]>(root+'runs'),
  result:(id:string)=>request<Result>(run(id)),
  original:(id:string)=>request<Report>(run(id)+'/original'),
  inspect:(id:string,cid:string)=>request<Inspection>(item(id,cid)+'/replay','POST',{}),
  preview:(id:string,cid:string,scene:Scene,targets:string[]|null)=>
    request<Preview>(item(id,cid)+'/preview','POST',{scene,targets}),
  apply:(id:string,cid:string,scene:Scene,previewId:string)=>
    request<{scene:Scene,changes:Change[]}>(item(id,cid)+'/apply','POST',{scene,previewId,approved:true}),
  save:(id:string,cid:string,name:string)=>
    request<{name:string,version:number,functionId:string|null}>(item(id,cid)+'/save','POST',{name}),
}
