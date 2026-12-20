import { request } from '../api'
import type { Axis, Building, Category, Scene } from '../model'
import type { Expr, Instruction } from '../lab/ast'
import type { Call, Dependency } from '../composition/client'
import type { Evaluation } from '../lab/client'

export type Kind = 'min'|'max'|'position'|'preservePosition'|'preserveDimensions'|'preserveCategory'|
  'unchanged'|'spacing'|'noOverlap'|'district'|'restricted'|'originalWidth'|'finalWidth'|'heightFormula'
export interface Scope {ids:string[],category:Category|null}
export interface Box {minX:number,maxX:number,minZ:number,maxZ:number}
export interface RuleDraft {
  name:string,description:string,kind:Kind,scope:Scope,timing:'final'|'each',enabled:boolean,
  field:string|null,limit:number|null,box:Box|null,expr:Expr|null
}
export interface Ref {id:string,version:number}
export interface Constraint extends RuleDraft,Ref {createdAt:string}
export interface Check {
  ids:string[],status:'satisfied'|'violated'|'invalid'|'unsupported'|'not_applicable',
  actual:number|string|null,required:number|string|null,magnitude:number|null,unit:string,detail:string,
  line:[number,number][],polygon:[number,number][],relation:string
}
export type Method = 'boundary'|'random'|'z3'
export type Domain = Record<Axis,[number,number]> & {categories:Category[]}
export interface Budget {candidates:number,timeoutMs:number,solverMs:number,maxPairs:number,seed:number}
export interface Source {
  calls?:Call[],programId?:string,ruleId?:string,demo?:'movement'|'spacing',reverse?:boolean,
  factor?:number,clearance?:number
}
interface Block {name:string,program:Instruction,pseudocode:string,reads:string[],writes:string[],constraints:string[]}
interface Plan {name:string,source:Source,blocks:Block[],versions:Ref[],dependencies:Dependency[]}
export interface Observation {ruleId:string,step:number,check:Check}
export interface Trace {
  original:Building[],frames:{after:Building[],steps:Record<string,Evaluation['steps']>}[],outcomes:Observation[]
}
export type Status = 'confirmed'|'verified'|'not_found'|'inconclusive'|'unsupported'|'invalid'|'not_applicable'|'satisfied'|'cancelled'
export interface Report {
  id:string,createdAt:string,mode:'city'|'example'|'search'|'replay',plan:Plan,rules:Constraint[],targets:string[]|null,
  sceneRevision:number|null,parentId:string|null,domain:Domain|null,templates:Building[],budget:Budget,
  requested:string,method:string,status:Status,reason:string,trace:Trace|null,tested:number,valid:number,
  replayed:boolean,solverTimeout:boolean,elapsedMs:number
}
export interface Evidence {samples:Check[],firstStep:number|null,contributors:number[],explanation:string}
export interface History {id:string,createdAt:string,subject:string,name:string|null,status:Status,regression:boolean}
export interface Job {id:string,state:'running'|'done'|'cancelled'|'error',tested:number,elapsedMs:number,error:string,reportId:string|null}
interface Analysis {source:Source,rules:Ref[],budget:Budget,inputs?:Building[],targets?:string[]|null,scene?:Scene}
const base='paradox/'
const record=(id:string)=>base+'reports/'+id
export const paradox={
  rules:()=>request<Constraint[]>('constraints'),
  saveRule:(draft:RuleDraft,prior?:Constraint)=>prior
    ? request<Constraint>('constraints/'+prior.id+'?expected='+prior.version,'PUT',draft)
    : request<Constraint>('constraints','POST',draft),
  analyze:(data:Analysis)=>request<Report>(base+'analyze','POST',data),
  search:(data:Analysis & {domain:Domain,method:Method})=>request<Job>(base+'search','POST',data),
  job:(id:string)=>request<Job>(base+'jobs/'+id),
  cancel:(id:string)=>request<Job>(base+'jobs/'+id,'DELETE'),
  history:()=>request<History[]>(base+'reports'),
  load:(id:string)=>request<Report>(record(id)),
  evidence:(id:string,index:number)=>request<Evidence>(record(id)+'/evidence?index='+index),
  save:(id:string,name:string,regression:boolean)=>request(record(id)+'/save','POST',{name,regression}),
  replay:(id:string,inputs?:Building[])=>request<Report>(record(id)+'/replay','POST',{inputs}),
}
