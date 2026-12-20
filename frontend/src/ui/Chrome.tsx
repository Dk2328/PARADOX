import { useEffect, useState, type ReactNode } from 'react'
import {
  Axis3D, Box, BrainCircuit, Building2, Check, ChevronDown, CircleHelp, Copy, FlaskConical, Focus, Footprints, Grid2X2,
  Layers3, Maximize, Minimize, MousePointer2, Move, PanelRightOpen, Plus, Rotate3D, RotateCcw,
  Save, Scaling, Settings2, ShieldAlert, Trash2, View, Workflow, X, type LucideIcon
} from 'lucide-react'
import { cameras, type Mode, type Quality } from '../model'
import { dirty, useEditor } from '../store'

const modes: [Mode,string,LucideIcon][] = [
  ['select','Select (V)',MousePointer2], ['translate','Move (G)',Move],
  ['rotate','Rotate (R)',Rotate3D], ['scale','Resize (S)',Scaling],
]

export function Toolbar() {
  const selected = useEditor(s=>s.selected)
  const mode = useEditor(s=>s.mode)
  const placing = useEditor(s=>s.placing)
  const {tool,startPlacement,remove,cancel} = useEditor.getState()
  return <nav className="toolbox glass flex flex-col" aria-label="Building tools">
    {modes.map(([kind,title,Icon])=><button className="icon" key={kind} data-tip={title} aria-label={title}
      disabled={!selected && kind!=='select'} aria-pressed={!placing && mode===kind}
      onClick={()=>tool(kind)}><Icon/></button>)}
    <hr/>
    <button className="icon" aria-label="Add building" aria-pressed={placing?.kind==='create'}
      data-tip="Add building (A)" onClick={()=>placing?.kind==='create'?cancel():startPlacement()}><Plus/></button>
    <button className="icon" aria-label="Duplicate building" disabled={!selected} aria-pressed={placing?.kind==='duplicate'}
      data-tip="Duplicate (Ctrl+D)" onClick={()=>placing?.kind==='duplicate'?cancel():startPlacement(true)}><Copy/></button>
    <button className="icon danger" aria-label="Delete building" disabled={!selected} data-tip="Delete (Del)" onClick={remove}><Trash2/></button>
  </nav>
}

function Popup({children,close}:{children:ReactNode,close:()=>void}) {
  return <><div className="fixed inset-0 z-20" onClick={close}/>
    <div className="popup absolute right-0 z-30" onClick={close}>{children}</div></>
}

export function Header({reset,help}:{reset:()=>void,help:()=>void}) {
  const [menu,setMenu] = useState('')
  const view = useEditor(s=>s.view)
  const quality = useEditor(s=>s.quality)
  const busy = useEditor(s=>s.busy)
  const changed = useEditor(dirty)
  const laboratory = useEditor(s=>s.labOpen)
  const studio = useEditor(s=>s.studioOpen)
  const composition = useEditor(s=>s.compositionOpen)
  const paradox = useEditor(s=>s.paradoxOpen)
  const {save,camera} = useEditor.getState()
  const close = ()=>setMenu('')
  useEffect(()=>{
    const dismiss = (e:KeyboardEvent)=>{if (e.key==='Escape') close()}
    window.addEventListener('keydown',dismiss)
    return ()=>window.removeEventListener('keydown',dismiss)
  },[])
  return <header className="flex items-center">
    <div className="logo flex items-center"><img src="/paradox.svg" alt=""/>PARADOX</div>
    <span className="divider"/>
    <div className="project flex items-center gap-2.5"><Layers3 size={17}/>Harbor District
      <span className={'saved '+(changed?'dirty':'')}>{busy || (changed?'Unsaved':'Saved')}</span></div>
    <div className="ml-auto flex items-center gap-1">
      <button className="lab-entry secondary" aria-label="Rule Laboratory" title="Rule Laboratory (L)"
        aria-pressed={laboratory} onClick={useEditor.getState().toggleLab}>
        <FlaskConical size={16}/><span>Rule Laboratory</span>
      </button>
      <button className="lab-entry secondary studio-entry" aria-label="Intelligence Studio" title="Intelligence Studio (I)"
        aria-pressed={studio} onClick={useEditor.getState().toggleStudio}>
        <BrainCircuit size={16}/><span>Intelligence Studio</span>
      </button>
      <button className="lab-entry secondary composition-entry" aria-label="Composition Studio" title="Composition Studio (C)"
        aria-pressed={composition} onClick={()=>useEditor.getState().toggleComposition()}>
        <Workflow size={16}/><span>Composition Studio</span>
      </button>
      <button className="lab-entry secondary paradox-entry" aria-label="Paradox Chamber" title="Paradox Chamber (P)"
        aria-pressed={paradox} onClick={useEditor.getState().toggleParadox}>
        <ShieldAlert size={16}/><span>Paradox Chamber</span>
      </button>
      <div className="relative">
        <button className="camera-button secondary" onClick={()=>setMenu('camera')} aria-expanded={menu==='camera'}>
          <Box size={16}/><span>{view.preset}</span><ChevronDown size={14}/></button>
        {menu==='camera' && <Popup close={close}>{cameras.map((preset,i)=>{
          const Icon = [Box,Axis3D,Grid2X2,Footprints][i]
          return <button key={preset} onClick={()=>camera(preset)}><Icon/>{preset}
            {view.preset===preset && <Check className="ml-auto accent"/>}</button>
        })}</Popup>}
      </div>
      <button className="icon" title="Reset camera (Home)" aria-label="Reset camera" onClick={()=>camera()}><Focus/></button>
      <div className="relative">
        <button className="icon" title="Graphics quality" aria-label="Graphics quality" onClick={()=>setMenu('quality')}><Settings2/></button>
        {menu==='quality' && <Popup close={close}><h3>Graphics quality</h3>
          {(['Economy','Balanced','High'] as Quality[]).map(q=>
            <button key={q} onClick={()=>useEditor.setState({quality:q})}>{q}
              {quality===q && <Check className="ml-auto accent"/>}</button>)}
          <hr/><button onClick={help}><CircleHelp/>Controls & keys</button></Popup>}
      </div>
      <span className="divider"/>
      <button className="reset flex items-center gap-2" aria-label="Reset scene" title="Reset scene" disabled={!!busy} onClick={reset}><RotateCcw size={16}/><span>Reset</span></button>
      <button className="primary" title="Save scene (Ctrl+S)" disabled={!!busy} onClick={()=>void save()}><Save size={16}/>{busy==='Saving'?'Saving…':'Save'}</button>
    </div>
  </header>
}

function BuildingFinder() {
  const [open,toggle] = useState(false)
  const [query,search] = useState('')
  const count = useEditor(s=>s.buildings.length)
  const buildings = useEditor(s=>open ? s.buildings : null)
  const hits = buildings?.filter(b=>[b.name,b.id,b.category].join(' ').toLowerCase().includes(query.toLowerCase().trim()))
  const close = ()=>{toggle(false);search('')}
  return <>
    <button className="scene-stat glass flex items-center gap-2" title="Find building"
      aria-expanded={open} onClick={()=>toggle(true)}>
      <Building2 size={15}/>{count} buildings<ChevronDown size={13}/>
    </button>
    {open && <>
      <div className="absolute inset-0 z-10" onClick={close}/>
      <div className="finder glass absolute z-20" onKeyDown={e=>{if(e.key==='Escape')close()}}>
        <input type="search" aria-label="Find building" autoFocus value={query} onChange={e=>search(e.target.value)}
          placeholder="Search name, ID or category"/>
        <div className="overflow-y-auto">
          {hits?.map(b=><button key={b.id} className="flex items-center gap-2" title={b.name}
            onClick={()=>{
              useEditor.getState().select(b.id)
              useEditor.getState().camera('Perspective',b)
              close()
            }}>
            <i style={{background:b.color}}/><span className="truncate">{b.name}</span><small className="ml-auto">{b.id}</small>
          </button>)}
          {!hits?.length && <p className="p-3">No matching buildings</p>}
        </div>
      </div>
    </>}
  </>
}

export function Overlay({reopen,help}:{reopen?:()=>void,help:()=>void}) {
  const placing = useEditor(s=>s.placing)
  const [full,setFull] = useState(!!document.fullscreenElement)
  useEffect(()=>{
    const sync=()=>setFull(!!document.fullscreenElement)
    document.addEventListener('fullscreenchange',sync)
    return ()=>document.removeEventListener('fullscreenchange',sync)
  },[])
  return <>
    <Toolbar/>
    <BuildingFinder/>
    <div className="stage-tools flex gap-2">
      {reopen && <button className="icon glass" title="Show inspector" aria-label="Show inspector" onClick={reopen}><PanelRightOpen/></button>}
      {document.fullscreenEnabled && <button className="icon glass" title="Toggle fullscreen"
        onClick={()=>void (full?document.exitFullscreen():document.documentElement.requestFullscreen()).catch(()=>useEditor.setState({notice:'Fullscreen unavailable'}))}>
        {full?<Minimize/>:<Maximize/>}</button>}
    </div>
    <button className="compass glass" title="North-up overhead view" onClick={()=>useEditor.getState().camera('Bird’s-eye')}>
      <div id="compass-needle"><span>N</span>
        <svg width="22" height="32" viewBox="0 0 22 32"><path d="M11 0 20 20 11 16 2 20Z" fill="#51e6f6"/><path d="M11 32 3 21 11 18 19 21Z" fill="#a8b3c0"/></svg>
      </div>
    </button>
    {placing ? <button className="hint glass" onClick={useEditor.getState().cancel}>
      Click the ground to place {placing.kind==='duplicate'?'a copy':'a building'} <span>Esc to cancel</span></button> :
      <button className="hint glass" onClick={help} title="Show controls">
        <span><MouseIcon side="left"/>Orbit</span>
        <span><MouseIcon side="right"/>Pan</span>
        <span><MouseIcon side="wheel"/>Zoom</span>
      </button>}
    <button className="icon glass help" title="Controls and shortcuts" onClick={help}><CircleHelp/></button>
  </>
}

function MouseIcon({side}:{side:string}) {
  return <svg width="14" height="17" viewBox="0 0 14 18" fill="none" stroke="currentColor">
    <rect x="1" y="1" width="12" height="16" rx="6"/>
    {side==='wheel'?<path d="M7 4.5v3" strokeWidth="2.4" strokeLinecap="round"/>:
      <path d={side==='left'?'M6 2.5Q2 3 2.5 8H6Z':'M8 2.5Q12 3 11.5 8H8Z'} fill="currentColor"/>}
  </svg>
}

export function Dialog({kind,close}:{kind:'reset'|'help',close:()=>void}) {
  return <div className="scrim flex items-center justify-center" onClick={close}>
    <div role="dialog" aria-modal="true" className="dialog" onClick={e=>e.stopPropagation()}>
      <button className="icon float-right" aria-label="Close" onClick={close}><X/></button>
      {kind==='reset'?<>
        <h2>Reset Harbor District?</h2>
        <p>This will replace the saved scene with the original 76 buildings and clear all demonstrations, including unsaved changes. You can't undo a reset.</p>
        <div className="flex justify-end gap-3"><button className="secondary" autoFocus onClick={close}>Cancel</button>
          <button className="primary destructive" onClick={()=>{close(); void useEditor.getState().init(true)}}>Reset scene</button></div>
      </>:<>
        <h2 className="flex items-center gap-2"><View size={20}/>Workspace controls</h2>
        <p>Teach it. Break it. Let intelligence rebuild it.</p>
        {[['Orbit / pan','Left / right drag'],['Zoom','Scroll wheel'],['Focus building','Double-click or F'],['Reset camera','Home'],['Select / move / rotate / resize','V / G / R / S'],['Add / duplicate','A / Ctrl+D, then click'],['Delete / cancel','Del / Esc'],['Undo / redo','Ctrl+Z / Ctrl+Y'],['Save scene','Ctrl+S'],['Rule Laboratory','L'],['Intelligence Studio','I'],['Composition Studio','C'],['Paradox Chamber','P']].map(([a,b])=>
          <div className="shortcut flex justify-between" key={a}>{a}<b>{b}</b></div>)}
      </>}
    </div>
  </div>
}
