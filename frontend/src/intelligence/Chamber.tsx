import { useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { ArrowRight, Box, Check, ChevronLeft, ChevronRight, CircleHelp, RefreshCw, RotateCcw, SkipForward, X } from 'lucide-react'
import { limits, type Axis, type Building } from '../model'
import { ChamberModels } from './ChamberModels'
import { summary, value, type Learning, type Question } from './active'
import './chamber.css'

const columns = ()=>window.innerWidth>=920?3:window.innerWidth>=650?2:1
const letters = (i:number)=>i<26?String.fromCharCode(65+i):String(i+1)
const allAxes:Axis[] = ['height','width','depth','rotation','x','z']

function Prediction({fields,b,original}:{fields:Axis[],b:Building,original:Building}) {
  return <div className="prediction">
    {fields.map(k=>{
      const delta = b[k]-original[k]
      return <div key={k}><span>{k}</span><b>{value(k,b[k])}</b>
        {b!==original && <small>{delta>0?'+':''}{value(k,delta)}</small>}</div>
    })}
  </div>
}

export function Chamber({learning:l,question:q}:{learning:Learning,question:Question}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [page,go] = useState(0)
  const [per,resize] = useState(columns)
  const [selected,select] = useState<number|null>(null)
  const [correct,edit] = useState(false)
  const state = l.current!
  const {fields} = state
  const {original,outcomes} = q
  const perPage = Math.min(per,outcomes.length)
  const pages = Math.ceil(outcomes.length/perPage)
  const start = page*perPage
  const visible = outcomes.slice(start,start+perPage)
  function close() { if(!l.working) l.display(false) }
  useLayoutEffect(()=>{
    const el = dialog.current!
    el.showModal()
    const update = ()=>{resize(columns());go(0);select(null)}
    window.addEventListener('resize',update)
    return ()=>{window.removeEventListener('resize',update);el.close()}
  },[])
  useLayoutEffect(()=>{select(null);edit(false);go(0)},[q.id])
  function move(n:number){go(n);select(null);edit(false)}
  function pick(i:number){if(!l.working){select(i);edit(false)}}
  const heading = fields.length===2?'Where should this building move?':
    fields[0]==='x'||fields[0]==='z'?'Which position should it reach?':
      'Which '+fields[0]+' should this building have?'
  const name = selected===null?'':letters(selected)
  return createPortal(<dialog ref={dialog} className="chamber" data-question-id={q.id}
    aria-labelledby="chamber-title" onCancel={e=>{e.preventDefault();close()}}>
    <div className="ch-head">
      <div className="ch-symbol"><Box size={20}/></div>
      <div><h2>Hypothesis Chamber</h2><span>Active Learning · Session {state.id.slice(0,8)}</span></div>
      <div className="ch-stats"><b>{state.survivors.length}</b> surviving <i/><b>{state.eliminated.length}</b> eliminated</div>
      <button className="icon" disabled={l.working} aria-label="Close chamber" onClick={close}><X/></button>
    </div>
    <div className="ch-content">
      <div className="ch-question">
        <div><h2 id="chamber-title">{heading}</h2>
          <p>Hypothetical {original.category.toLowerCase()} building · Choose the result you intended. Your city stays unchanged.</p>
        </div>
        <div className="ch-gain" title={q.tested+' inputs checked. '+q.invalid+' excluded because at least one prediction was invalid.'}>
          <span>Information gain</span><strong>{q.gain.toFixed(2)} bits</strong>
          <small>{q.entropy.toFixed(2)} → {q.expectedEntropy.toFixed(2)} expected</small>
        </div>
      </div>
      <div className="ch-facts">{allAxes.map(k=><span key={k}>{k} <b>{value(k,original[k])}</b></span>)}</div>
      <div className="ch-stage" style={{gridTemplateColumns:'repeat('+(perPage+1)+',minmax(0,1fr))'}}>
        <div className="ch-station original">
          <span className="ch-label">Original</span>
          <Prediction b={original} fields={fields} original={original}/>
        </div>
        {visible.map(({id,building,candidateIds},j)=>{
          const i = start+j
          const chosen = i===selected
          return <button key={id} className={'ch-station alternative'+(l.removed.includes(i)?' removed':'')}
            aria-pressed={chosen} aria-label={'Choose outcome '+(i+1)} onClick={()=>pick(i)}
            aria-disabled={l.working} title={summary(fields,building)}>
            <div className="ch-label"><span>{letters(i)}</span>Outcome {i+1}
              {chosen?<Check size={16}/>:<small>{candidateIds.length} rule{candidateIds.length===1?'':'s'}</small>}
            </div>
            <Prediction b={building} fields={fields} original={original}/>
          </button>
        })}
        <div className="ch-models">
          <ChamberModels original={original} outcomes={outcomes.map(o=>o.building)} page={page}
            perPage={perPage} selected={selected} eliminated={l.removed}/>
        </div>
      </div>
      <div className="ch-pagination">
        <span>{fields.some(k=>k==='x'||k==='z')?'Direction arrows · exact distances below models':'Shared camera and scale'}</span>
        {pages>1 && <select aria-label="Find outcome" value={selected??''} disabled={l.working}
          onChange={e=>{const i=Number(e.target.value);go(Math.floor(i/perPage));pick(i)}}>
          <option disabled value="">Find outcome by value</option>
          {outcomes.map((o,i)=><option key={o.id} value={i}>{letters(i)} · {summary(fields,o.building)}</option>)}
        </select>}
        <div>
          <button className="icon" onClick={()=>move(page-1)} disabled={!page||l.working} aria-label="Previous outcomes"><ChevronLeft/></button>
          {start+1}–{start+visible.length} of {outcomes.length} outcomes
          <button className="icon" onClick={()=>move(page+1)} disabled={page+1>=pages||l.working} aria-label="Next outcomes"><ChevronRight/></button>
        </div>
      </div>
      {correct && <form className="ch-correct" onSubmit={e=>{
        e.preventDefault()
        const form = new FormData(e.currentTarget)
        const correction = Object.fromEntries(fields.map(k=>[k,Number(form.get(k))]))
        void l.change('correct',{correction})
      }}>
        <b>Enter the expected result</b>
        {fields.map(k=><label key={k}>{k}<input autoFocus={k===fields[0]} type="number" name={k}
          aria-label={'Correct '+k} required min={limits[k][0]} max={limits[k][1]} step="any"
          placeholder={String(original[k])}/>{k==='rotation'?'°':'m'}</label>)}
        <button className="secondary" disabled={l.working}>Submit correction</button>
      </form>}
      {l.error && <div className="ch-error" role="alert">{l.error}
        <button className="learn-link" onClick={()=>l.resume(state.id)}>Reload session</button></div>}
    </div>
    <div className="ch-footer">
      <button className="ch-text" disabled={l.working||!state.answers.length} onClick={()=>l.change('undo')}><RotateCcw/>Undo last answer</button>
      <button className="ch-text" disabled={l.working} onClick={()=>l.change('next')} aria-label="Request another question"><RefreshCw/>Another question</button>
      <div className="ch-spacer"/>
      <button className="ch-text" disabled={l.working} onClick={()=>l.change('skip')}><SkipForward/>Skip question</button>
      <button className="secondary" disabled={l.working} aria-pressed={correct}
        onClick={()=>{edit(!correct);select(null)}}><CircleHelp/>None of these</button>
      <button className="primary ch-confirm" disabled={selected===null||l.working}
        onClick={()=>selected!==null && l.change('answer',{outcomeId:outcomes[selected].id})}
        title={name?'Confirm outcome '+name:'Choose an outcome first'}>
        {l.working?'Evaluating…':'Select intended outcome'}<ArrowRight/>
      </button>
    </div>
  </dialog>,document.body)
}
