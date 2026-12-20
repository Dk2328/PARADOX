import { request } from '../api'
import type { Scene, Change } from '../model'
import type { Instruction } from './ast'

export interface Saved { id:string, name:string, program:Instruction }
export interface Run { program:Instruction, scene:Scene, targets:string[]|null }
export interface Evaluation extends Change {
  steps: { op:string, expression:string, result:string }[]
}
export interface Report {
  traceId:string
  preview:boolean
  revision:number
  pseudocode:string
  results:Evaluation[]
}
export interface Applied { scene:Scene, report:Report }

export const programs = {
  list: () => request<Saved[]>('programs'),
  save: (name:string, program:Instruction) => request<Saved>('programs','POST',{name,program}),
  validate: (program:Instruction) => request<{pseudocode:string}>('programs/validate','POST',{program}),
  preview: (run:Run) => request<Report>('programs/preview','POST',run),
  execute: (run:Run, previewId:string) => request<Applied>('programs/execute','POST',{...run,previewId}),
  trace: (id:string) => request<Report>('traces/'+encodeURIComponent(id)),
}

export function isChanged({before,after}: Change) {
  return before.height!==after.height || before.width!==after.width || before.depth!==after.depth ||
    before.x!==after.x || before.z!==after.z || before.rotation!==after.rotation || before.color!==after.color
}
