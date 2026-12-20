import { SlidersHorizontal } from 'lucide-react'
import { categories, limits, type Axis, type Building } from '../model'
import { type Budget, type Domain, type Method, type Source } from './client'

export const initialDomain:Domain = {width:[6,30],height:[10,90],depth:[8,34],x:[-60,60],z:[-50,50],
  rotation:[0,0],categories:['Residential','Commercial','Skyscraper']}
export const initialBudget:Budget = {candidates:128,seed:4050,solverMs:1000,timeoutMs:3000,maxPairs:12000}
export const probe = (id:string,x:number):Building => ({id,name:'Probe '+id,color:'#7296ae',x,z:0,
  width:20,height:40,depth:20,rotation:0,category:'Commercial',material:'Composite'})

export function Numeric({label,n,set,min,max,step='any'}:{
  label:string,n:number,set:(n:number)=>void,min:number,max:number,step?:number|'any'
}) {
  return <label>{label}<input type="number" required value={Number.isFinite(n)?n:''} min={min} max={max} step={step}
    onChange={e=>set(e.target.valueAsNumber)}/></label>
}

export function DemoControls({source,change,inputs,update,searching}:{
  source:Source, change:(s:Source)=>void, inputs:Building[],update:(rows:Building[])=>void,searching:boolean
}) {
  const movement=source.demo==='movement'
  const operations=['Move by width','Resize width']
  return <section className="pc-part">
    <h3>Built-in demonstration</h3>
    {movement?<div className="pc-flow">{(source.reverse?operations.reverse():operations).join('   →   ')}</div>:
      <p>Resize both widths while keeping the centres fixed.</p>}
    <div className="pc-numbers">
      <Numeric label="Width factor" min={0.000001} max={10} n={source.factor!} set={factor=>change({...source,factor})}/>
      {movement?<label className="pc-check"><input type="checkbox" checked={!!source.reverse}
        onChange={e=>change({...source,reverse:e.target.checked})}/>Reverse order</label>:
        <Numeric label="Minimum gap (m)" min={0} max={500} n={source.clearance!} set={clearance=>change({...source,clearance})}/>}
    </div>
    {movement && <p>Absolute X displacement must equal the final width.</p>}
    {!searching && inputs.map(b=><div className="pc-numbers" key={b.id}>
      {(['width','x'] as const).map(k=><Numeric key={k} label={b.id+' · '+(k==='x'?'X position':'Width')+' (m)'}
        min={limits[k][0]} max={limits[k][1]} n={b[k]} set={n=>update(inputs.map(a=>a===b?{...b,[k]:n}:a))}/>)}
    </div>)}
  </section>
}

const axes:Axis[]=['width','height','depth','x','z','rotation']
export function SearchControls({domain,change,method,select}:{
  domain:Domain, change:(v:Domain)=>void, method:Method,select:(v:Method)=>void
}) {
  return <section className="pc-part">
    <label>Search method<select aria-label="Search method" value={method} onChange={e=>select(e.target.value as Method)}>
      <option value="boundary">Boundary-guided</option>
      <option value="random">Seeded random</option>
      <option value="z3">Z3 symbolic</option>
    </select></label>
    <p>{method==='z3'?'Z3 checks valid executions on the integer domain. Unsupported cases use boundary-guided search.':
      'Samples valid inputs within the bounds below. A search can miss violations.'}</p>
    <details><summary>Input domain · integer bounds</summary>
      {axes.map(k=><div key={k} className="pc-numbers pc-axis"><span>{k} {k==='rotation'?'°':'m'}</span>
        {domain[k].map((n,i)=><Numeric key={i} label={(i?'Max ':'Min ')+k} min={limits[k][0]} max={limits[k][1]}
          n={n} step={1} set={value=>change({...domain,[k]:i?[domain[k][0],value]:[value,domain[k][1]]})}/>)}
      </div>)}
      <div className="pc-categories">{categories.map(c=><label key={c} className="pc-check">
        <input type="checkbox" checked={domain.categories.includes(c)} onChange={e=>change({...domain,
          categories:e.target.checked?[...domain.categories,c]:domain.categories.filter(v=>c!==v)})}/>{c}
      </label>)}</div>
      <button className="pc-link" onClick={()=>change(initialDomain)}>Reset domain</button>
    </details>
  </section>
}

export function BudgetControls({searching,budget,change}:{searching:boolean,budget:Budget,change:(v:Budget)=>void}) {
  function param(label:string,k:keyof Budget,max:number) {
    return <Numeric label={label} min={k==='seed'?0:1} max={max} step={1} n={budget[k]} set={v=>change({...budget,[k]:v})}/>
  }
  return <details className="pc-budgets"><summary><SlidersHorizontal size={13}/>Analysis limits</summary>
    <div className="pc-numbers">
      {searching && <>
        {param('Candidate limit','candidates',2000)}{param('Seed','seed',2147483647)}
        {param('Time limit (ms)','timeoutMs',15000)}{param('Z3 limit (ms)','solverMs',5000)}
      </>}
      {param('Pairs per input','maxPairs',30000)}
    </div>
  </details>
}
