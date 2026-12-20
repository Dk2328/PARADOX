import {useEffect,useLayoutEffect,useRef,useState} from 'react'
import {Download,ShieldCheck,X} from 'lucide-react'
import {request} from '../api'
import {categories,limits,type Axis,type Building} from '../model'
import {programs} from '../lab/client'
import {intelligence} from '../intelligence/client'
import {callFor,dna} from '../composition/client'
import {repair,type Entry,type Candidate} from '../repair/client'
import {paradox,type Report,type Job,type Domain,type Source,type Trace,type Constraint} from './client'
import {Numeric} from './Inputs'
import './verification.css'

export type Binding={runId:string,candidateId:string}
type Choice={key:string,name:string,source:Source}
type Scope={roles:string[],domains:Domain[],rules:Constraint[],plan:Report['plan'],
  evidence:{id:string,kind:string,before:Building,after:Building}[]}
const labels={verified:'Formally verified within supported domain',passed:'Passed declared test cases',
  counterexample:'Confirmed counterexample',violated:'Requirement violated',inconclusive:'Inconclusive',unsupported:'Unsupported'}
type Summary={id:string,name:string,timestamp:string,status:keyof typeof labels}
type Certificate=Omit<Scope,'roles'|'domains'> & Summary & {
  request:Partial<Binding>&{domains:Domain[],method:string,samples:number},roles:Building[],
  solver:string,solverVersion:string,reason:string,stale:boolean,elapsedMs:number,semantics:string,
  evidencePassed:number,tested:number,passed:number,trace:Trace|null,counterexample:Building[]|null,replayed:boolean,
  operations:{ids:string[]|null}[],supported:string[],unsupported:string[]
}
const root='verification/'
const records=root+'reports'
const jobs=root+'jobs'
const axes:Axis[]=['width','height','depth','x','z','rotation']
const shown=(v:unknown)=>JSON.stringify(v,null,2)
const message=(e:unknown)=>(e as Error).message

function exportReport(c:Certificate) {
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([shown(c)],{type:'application/json'}))
  a.download='verification-'+c.id+'.json'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}

function Outcome({c}:{c:Certificate}) {
  const o=c.trace?.outcomes[0]
  return <article data-status={c.stale?'stale':c.status}>
    <div className="vf-row"><span>{new Date(c.timestamp).toLocaleString()}</span>
      <button className="secondary" onClick={()=>exportReport(c)}><Download size={14}/>Export JSON</button></div>
    <h2>{c.plan.name}</h2>
    <h3 role="status">{c.stale?'Stale certificate · ':''}{labels[c.status]}</h3>
    <p>{c.reason}</p>
    <div className="vf-stats"><span>Z3 {c.solverVersion}<b>{c.solver}</b></span>
      <span>{c.request.method==='formal'?'Witness replay':'Samples passed'}<b>{c.request.method==='formal'?(c.replayed?'Confirmed':'—'):c.passed+' / '+c.tested}</b></span>
      <span>Evidence passed<b>{c.evidence.length?c.evidencePassed+' / '+c.evidence.length:'None linked'}</b></span>
      <span>Elapsed<b>{c.elapsedMs.toFixed(2)} ms</b></span></div>
    {c.counterexample && <section className="vf-witness"><b>{c.replayed?'Interpreter replay confirmed':'Witness'}</b>
      {c.counterexample.map(b=><p key={b.id}>{b.id} · W {b.width} · H {b.height} · D {b.depth} · X {b.x} · Z {b.z} · {b.rotation}°</p>)}
      {o && <p>Step {o.step} · {o.check.detail} · Actual {o.check.actual} / Required {o.check.required} {o.check.unit}</p>}</section>}
    <h4>Certified scope · {c.request.method}</h4>
    {c.request.domains.map((d,i)=><p key={i}>{c.roles[i].id} · {axes.map(k=>k+' '+d[k].join('…')).join(' · ')}<br/>{d.categories.join(' / ')}</p>)}
    {!c.request.domains.length && <p>Frozen city · {c.roles.length} buildings</p>}
    {c.rules.map(r=><p key={r.id}>{r.name} · v{r.version} · {r.timing==='each'?'each block':'final'}</p>)}
    <h4>Program</h4>
    <pre>{c.plan.blocks.map((b,i)=>(i+1)+'  '+b.name+'  '+(c.operations[i].ids?.join(', ')??'')+'\n'+b.pseudocode).join('\n')}</pre>
    <p>{c.semantics}</p>
    {c.trace && <details><summary>Execution trace</summary><pre>{shown(c.trace)}</pre></details>}
    <details><summary>Evidence and version pins</summary><pre>{shown({evidence:c.evidence,functions:c.plan.versions,rules:c.rules,supported:c.supported,unsupported:c.unsupported})}</pre></details>
  </article>
}

export default function Verification({binding,close,confirmed}:{binding?:Binding,close:()=>void,
  confirmed?:(v:Binding&{label:string})=>void}) {
  const modal=useRef<HTMLDialogElement>(null!)
  const [choices,setChoices]=useState<Choice[]>([
    {name:'Movement · original',key:'move',source:{demo:'movement'}},
    {name:'Movement · reversed',key:'reverse',source:{demo:'movement',reverse:true}},
    {name:'Clearance · expansion',key:'space',source:{demo:'spacing'}}])
  const [key,select]=useState(binding?'run:'+binding.runId:'move')
  const [entries,setEntries]=useState<Entry[]>([])
  const [options,setOptions]=useState<Candidate[]>([])
  const [candidate,choose]=useState(binding?.candidateId??'')
  const [rules,requirements]=useState<Constraint[]>([])
  const [ids,check]=useState<string[]>([])
  const [scope,describe]=useState<Scope>()
  const [domains,edit]=useState<Domain[]>([])
  const [report,show]=useState<Certificate>()
  const [history,refresh]=useState<Summary[]>([])
  const [error,fail]=useState('')
  const [busy,wait]=useState(false)
  const [job,update]=useState<Job>()
  const jobRef=useRef('')
  const runId=key.startsWith('run:')?key.slice(4):''
  const source=choices.find(c=>c.key===key)?.source
  const spec=runId?{runId,candidateId:candidate}:{source,rules:rules.filter(r=>ids.includes(r.id)).map(({id,version})=>({id,version}))}
  const signature=JSON.stringify(spec)
  function cancel() {
    if(jobRef.current) void request(jobs+'/'+jobRef.current,'DELETE').catch(()=>{})
  }
  useLayoutEffect(()=>{
    const el=modal.current
    el.showModal()
    return ()=>{el.close();cancel()}
  },[])
  useEffect(()=>{
    let active=true
    Promise.all([dna.list(),intelligence.list(),programs.list(),paradox.rules(),repair.history(),request<Summary[]>(records)])
      .then(([f,d,p,r,runs,h])=>{
        if(!active)return
        setChoices(old=>[...old,...f.map(x=>({name:x.name+' · v'+x.version,key:x.id+'@'+x.version,source:{calls:[callFor(x)]}})),
          ...d.map(x=>({name:'Learned · '+x.name,key:'r'+x.id,source:{ruleId:x.id}})),
          ...p.map(x=>({name:'Program · '+x.name,key:'p'+x.id,source:{programId:x.id}}))])
        requirements(r.filter(x=>x.enabled));setEntries(runs.filter(x=>x.status==='validated'));refresh(h)
      }).catch(e=>fail(message(e)))
    return ()=>{active=false}
  },[])
  useEffect(()=>{
    if(!runId)return
    let active=true
    repair.result(runId).then(r=>{
      if(!active)return
      const list=r.candidates.filter(c=>c.rank)
      setOptions(list);choose(old=>list.find(x=>x.id===old)?.id??list[0]?.id??'')
    }).catch(e=>fail(message(e)))
    return ()=>{active=false}
  },[runId])
  useEffect(()=>{
    let active=true
    describe(undefined);show(undefined);fail('')
    if(runId?!candidate:!source?.demo&&!ids.length)return
    request<Scope>(root+'scope','POST',spec).then(s=>{if(active){describe(s);edit(s.domains)}})
      .catch(e=>{if(active)fail(message(e))})
    return ()=>{active=false}
  },[signature])
  async function load(id:string) {
    const c=await request<Certificate>(records+'/'+id)
    show(c)
    const {runId,candidateId}=c.request
    if(runId&&candidateId)confirmed?.({runId,candidateId,label:c.stale?'Stale certificate':labels[c.status]})
  }
  async function run(method:string) {
    const invalid=modal.current.querySelector<HTMLInputElement>('input:invalid')
    if(invalid){invalid.closest('details')?.setAttribute('open','');invalid.reportValidity();return}
    wait(true);fail('');show(undefined)
    try {
      let j=await request<Job>(jobs,'POST',{...spec,domains,method})
      jobRef.current=j.id
      if(!modal.current?.open){cancel();return}
      while(j.state==='running'){
        update(j)
        await new Promise(resolve=>setTimeout(resolve,120))
        j=await request<Job>(jobs+'/'+j.id)
      }
      if(!j.reportId)throw new Error(j.error||'Verification cancelled.')
      await load(j.reportId)
      refresh(await request<Summary[]>(records))
    } catch(e){fail(message(e))} finally {wait(false);update(undefined);jobRef.current=''}
  }
  function change(i:number,d:Domain) {
    edit(domains.map((old,j)=>i===j?d:old));show(undefined)
  }
  return <dialog className="vf" ref={modal} aria-label="Verification Laboratory" onCancel={e=>{e.preventDefault();close()}}>
    <div className="vf-title"><ShieldCheck size={22}/><h2>Verification Laboratory</h2>
      <button className="icon ml-auto" aria-label="Close verification" onClick={close}><X/></button></div>
    <div className="vf-body">
    <div className="vf-left">
    <fieldset disabled={busy}>
      <h4>Program or repair</h4>
      <select aria-label="Verification source" value={key} onChange={e=>{select(e.target.value);choose('');setOptions([]);check([])}}>
        {choices.map(o=><option key={o.key} value={o.key}>{o.name}</option>)}
        <optgroup label="Repair history">{entries.map(e=><option value={'run:'+e.id} key={e.id}>{e.subject} · {new Date(e.createdAt).toLocaleString()}</option>)}</optgroup>
      </select>
      {runId&&<select aria-label="Repair candidate" value={candidate} onChange={e=>choose(e.target.value)}>
        {options.map(o=><option key={o.id} value={o.id}>#{o.rank} · {o.edits.join(' · ')}</option>)}</select>}
      <h4>Mandatory requirements</h4>
      {runId?scope?.rules.map(c=><p key={c.id}>{c.name} · v{c.version}</p>):<>
        {source?.demo&&<p>{source.demo==='movement'?'X displacement equals final width':'Minimum clearance · 5 m'} · preset</p>}
        {rules.map(c=><label key={c.id}><input type="checkbox" checked={ids.includes(c.id)}
          onChange={e=>check(e.target.checked?[...ids,c.id]:ids.filter(k=>k!==c.id))}/> {c.name} · v{c.version}</label>)}
        {!source?.demo&&!ids.length&&<p>Select an enabled requirement or create one in Constraint Laboratory.</p>}</>}
      {scope&&<>
        <h4>Integer domain · inclusive</h4>
        {domains.map((d,i)=><details key={i} open={domains.length===1}>
          <summary>Role {scope.roles[i]} · width {d.width.join('–')} m · X {d.x.join('–')} m</summary>
          {axes.map(k=><div className="vf-input" key={k}><b>{k}</b>{d[k].map((n,j)=>
            <Numeric key={j} label={(j?'Max ':'Min ')+k} min={limits[k][0]} max={limits[k][1]} step={1} n={n}
              set={v=>change(i,{...d,[k]:j?[d[k][0],v]:[v,d[k][1]]})}/>)}</div>)}
          {categories.map(x=><label key={x}><input type="checkbox" checked={d.categories.includes(x)}
            onChange={e=>change(i,{...d,categories:e.target.checked?[...d.categories,x]:d.categories.filter(y=>x!==y)})}/>{x}</label>)}
        </details>)}
        {!domains.length&&<p>Frozen city snapshot · {scope.roles.length} buildings</p>}
        <details><summary>Protected evidence · {scope.evidence.length}</summary><pre>{shown(scope.evidence)}</pre></details>
      </>}
    </fieldset>
    {error&&<p role="alert">{error}</p>}
    {busy?<button className="secondary" onClick={cancel}>Cancel verification · {job?.tested??0} tested</button>:<>
      <button className="primary" disabled={!scope} onClick={()=>void run('formal')}>Run formal verification</button>
      <button className="secondary" disabled={!scope} onClick={()=>void run('bounded')}>Run bounded tests</button></>}
    <p>Completed runs save automatically. The city stays unchanged.</p>
    </div>
    <div className="vf-right">
    {report?<Outcome c={report}/>:<>
      <h2>{scope?.plan.name||'Select a program'}</h2>
      {scope&&<pre>{scope.plan.blocks.map((b,i)=>(i+1)+'  '+b.name+'\n'+b.pseudocode).join('\n')}</pre>}
      <h4>Formal verification</h4>
      <p>Z3 searches for any failing input, including execution errors. Exact arithmetic and unrotated footprints only. An empty scope cannot pass.</p>
      <h4>Bounded tests</h4>
      <p>Check 64 inputs with the interpreter, including both corners of the domain, or one frozen city snapshot. Results cover only tested cases.</p>
    </>}
    <h4>Saved certificates · {history.length}</h4>
    {history.map(h=><button className="vf-record" key={h.id} disabled={busy} onClick={()=>void load(h.id).catch(e=>fail(message(e)))}>
      <b>{h.name}</b><span>{new Date(h.timestamp).toLocaleString()} ›</span></button>)}
    </div></div>
  </dialog>
}
