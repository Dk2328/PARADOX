import { useState } from 'react'
import { Braces, CheckCircle2, CircleX, GitBranch } from 'lucide-react'
import type { Candidate, Search } from './client'
import { useEditor } from '../store'
import { describe } from './Evidence'

export function Evaluation({candidate:c}:{candidate:Candidate}) {
  const log = useEditor(s=>s.demonstrations)
  const byId = new Map(log.map(a=>[a.id,a]))
  return <div className="candidate-detail">
    <div className="lab-code">
      <h3><Braces/>Pseudocode</h3>
      <pre>{c.pseudocode}</pre>
    </div>
    <div className="rank-values">{c.nodes} nodes · depth {c.depth} · {c.constants} constant{c.constants===1?'':'s'}
      <br/>Other properties preserved in {c.preserved}/{c.checks.length} · {c.invalid} invalid</div>
    <div className="candidate-checks">
      {c.checks.map(check=>{
        const a = byId.get(check.demonstrationId)
        if (!a) return null
        return <div key={a.id} className={check.matched?'pass':'miss'}>
          {check.matched?<CheckCircle2 size={15}/>:<CircleX size={15}/>}
          <div><b>{a.before?.name}</b> · {a.buildingId}
            <div>Observed {describe(a)}</div>
            <div>{check.error || 'Predicted '+Object.entries(check.predicted).map(([k,v])=>
              k+' '+v+(k==='rotation'?'°':' m')).join(' · ')}</div>
            {!!check.unexpected.length && <div>Also changed {check.unexpected.join(', ')}</div>}
          </div>
        </div>
      })}
    </div>
  </div>
}

export function Hypotheses({report,selected,choose}:{report:Search,selected:Candidate|null,choose:(c:Candidate|null)=>void}) {
  const [rejected,showRejected] = useState(selected?!selected.consistent:!report.consistent.length)
  const rows = rejected?report.rejected:report.consistent
  return <>
    <div className="search-report">
      <div className="lab-row"><h3><GitBranch/>Search results</h3><b>{report.evaluated} evaluated</b></div>
      <p>{report.message}</p>
      <details><summary>How these rules are ranked</summary>
        <p>{report.checks} comparisons · {report.executions} interpreter runs. The ML Laboratory shows evaluation order. These results are sorted by matches, unchanged properties preserved, fewer invalid runs, fewer nodes, shallower trees and fewer constants. Numeric tolerance ±{report.tolerance}. Only full matches can be used.</p>
      </details>
    </div>
    <div className="lab-tabs">
      {['Consistent','Rejected'].map((label,i)=><button key={label} aria-label={label}
        aria-pressed={rejected===!!i} onClick={()=>{showRejected(!!i);choose(null)}}>
        {label} · {i?report.rejected.length:report.consistent.length}
      </button>)}
    </div>
    <div className={'hypotheses'+(selected?' compact':'')}>
      {rows.map((c,i)=><button key={i} className="hypothesis" aria-pressed={selected===c}
        onClick={()=>choose(c)}>
        <code>{c.pseudocode}</code><small>{c.matched}/{c.checks.length}</small>
      </button>)}
      {!rows.length && <p>No rules in this group.</p>}
    </div>
    {selected?<Evaluation candidate={selected}/>:rows.length>0 && <p>Select a rule to inspect its predictions for each demonstration.</p>}
  </>
}
