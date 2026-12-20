import { useEffect } from 'react'
import { ArrowUpRight, Box, Check, History, Layers3, RotateCcw, Sparkles } from 'lucide-react'
import { useTeaching } from './session'
import { describe } from './Evidence'
import { summary, type Learning } from './active'

export function LearningPanel({learning:l,start,teach}:{learning:Learning,start:()=>void,teach:()=>void}) {
  const state = l.current
  const report = useTeaching(s=>s.report)
  useEffect(()=>{void l.refresh()},[])
  return <div className="learn-pane">
    {l.error && <div role="alert">{l.error}
      {state && <button className="learn-link" onClick={()=>l.resume(state.id)}>Reload session</button>}
    </div>}
    {!state?<div className="learn-intro">
      <h3><Sparkles/>Active learning</h3>
      <p>Compare hypothetical buildings to distinguish rules that fit the same manual edits. Answers stay separate from the city.</p>
      {report?.consistent.length?<button className="primary teach-btn w-full" disabled={l.working}
        onClick={start}>Start active learning</button>:<button className="secondary w-full" onClick={teach}>Choose demonstrations</button>}
    </div>:<>
      <div className="lab-row"><h3><Layers3/>Session · {state.id.slice(0,8)}</h3>
        <span className="tally">{state.status}</span></div>
      <div className="learn-counts">
        <div><b>{state.survivors.length}</b>Surviving</div>
        <div><b>{state.eliminated.length}</b>Eliminated</div>
        <div><b>{state.answers.length}</b>{state.answers.length===1?'Answer':'Answers'}</div>
      </div>
      <p role="status">{state.message}</p>
      {state.answers.at(-1)?.resynthesized && <p>The correction triggered a fresh search using all evidence.</p>}
      {state.question && <button className="primary teach-btn w-full" disabled={l.working}
        onClick={()=>l.display(true)}><Box size={15}/>Open Hypothesis Chamber</button>}
      <div className="learn-links">
        {state.answers.length>0 && !l.open && <button className="learn-link" disabled={l.working}
          onClick={()=>l.change('undo')}><RotateCcw size={13}/>Undo last answer</button>}
        {state.status!=='completed' && !!state.survivors.length && <button className="learn-link" disabled={l.working}
          onClick={()=>l.change('complete')}><Check size={14}/>Complete session</button>}
      </div>
      {!!state.survivors.length && <>
        <h3>Surviving programs</h3>
        <div className="learn-list">
          {state.survivors.map(c=><button className="hypothesis" key={c.id} onClick={()=>l.choose(c)}
            aria-pressed={c===l.chosen}><code>{c.pseudocode}</code><small>{c.nodes} nodes</small></button>)}
        </div>
      </>}
      {l.chosen && <div className="lab-code">
        <h3>Discovered pseudocode</h3><pre>{l.chosen.pseudocode}</pre>
      </div>}
      <details><summary>Evidence and questions</summary>
        {state.demonstrations.map(a=><p key={a.id}>Manual · {a.before?.name} · {describe(a)}</p>)}
        {state.answers.map((a,i)=><p key={i}>{a.outcomeId?'Human answer':'Correction'} · {summary(state.fields,a.before)} → {summary(state.fields,a.after)}</p>)}
        {state.history.map((event,i)=><div key={i} className="learn-event">
          <b>{event.operation} · {event.remaining} remaining</b>
          {event.question && <span>Generated · {summary(state.fields,event.question.original)} · {event.question.gain.toFixed(2)} bits</span>}
        </div>)}
      </details>
      {!!state.eliminated.length && <details><summary>Eliminated programs · {state.eliminated.length}</summary>
        <div className="learn-list">{state.eliminated.map(c=><code key={c.id}>{c.pseudocode}</code>)}</div></details>}
      {state.status==='ambiguous'||state.status==='unsupported'?<button className="learn-link"
        onClick={teach}>Add a manual example<ArrowUpRight size={13}/></button>:null}
    </>}
    {l.working && <p role="status">Evaluating hypotheses…</p>}
    {!!l.list.length && <div className="learn-recent">
      <h3><History/>Saved sessions</h3>
      {l.list.map(item=><button key={item.id} aria-label={'Resume session '+item.id} disabled={l.working}
        onClick={()=>l.resume(item.id)}>
        <div><b>{item.id.slice(0,8)} · {item.status}</b>
        <small>{item.surviving} surviving · {item.answers} {item.answers===1?'answer':'answers'}</small></div><ArrowUpRight size={15}/>
      </button>)}
    </div>}
  </div>
}
