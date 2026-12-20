import { useState, type CSSProperties } from 'react'
import { BrainCircuit, Check, ChevronDown, ArrowUpRight, Crosshair, Cuboid, MousePointer2, Palette, PanelRightClose, Scan, SlidersHorizontal, SwatchBook } from 'lucide-react'
import { categories, limits, type Axis, type Building, type Category } from '../model'
import { selectedBuilding, useEditor } from '../store'

const palette = ['#537889','#334352','#8a968e','#d8d8ce','#c49e78','#b8785e','#8b829f']
const fields = {height:'Height',width:'Width',depth:'Depth',rotation:'Rotation',x:'Position X',z:'Position Z'}

export function NumberInput({axis,value}:{axis:Axis,value:number}) {
  const {preview,commit,cancel} = useEditor.getState()
  const [draft, setDraft] = useState<string|null>(null)
  const [min,max] = limits[axis]
  return <label className="num-field">
    {(axis === 'x' || axis === 'z') && <span className={'coord '+axis}>{axis.toUpperCase()}</span>}
    <input aria-label={fields[axis]} type="number" min={min} max={max} step={0.1}
      value={draft ?? value} onFocus={e=>e.currentTarget.select()}
      onChange={e=>{
        const n = e.target.valueAsNumber
        setDraft(e.target.value)
        if (Number.isFinite(n)) preview({[axis]:n})
      }}
      onBlur={()=>{setDraft(null); commit()}}
      onKeyDown={e=>{
        if (e.key==='Enter') e.currentTarget.blur()
        if (e.key==='Escape') { cancel(); e.currentTarget.blur() }
      }}/>
    <span>{axis === 'rotation' ? '°' : 'm'}</span>
  </label>
}

function Measure({axis,value}:{axis:Axis,value:number}) {
  const {preview,commit} = useEditor.getState()
  const [min,max] = limits[axis]
  const percent = (value-min)/(max-min)*100
  return <div className="measure">
    <span>{fields[axis]}</span>
    <input aria-label={fields[axis]+' slider'} type="range" min={min} max={max} step={0.5} value={value}
      style={{'--fill':percent+'%'} as CSSProperties}
      onChange={e=>preview({[axis]:e.target.valueAsNumber})}
      onPointerUp={commit} onPointerCancel={commit} onKeyUp={commit} onBlur={commit}/>
    <NumberInput axis={axis} value={value}/>
  </div>
}

function Properties({b}:{b:Building}) {
  const {preview,commit,camera} = useEditor.getState()
  const setColor = (color:string) => {preview({color}); commit()}
  return <>
    <section>
      <div className="identity flex items-center gap-3">
        <div className="blueprint">
          <svg width="32" height="32" fill="none" viewBox="0 0 32 32" stroke="currentColor" strokeWidth="1.25" strokeLinejoin="round">
            <path d="m4 26 11 4 13-4M7 26V8l10-4 8 3v19M7 8l8 3 10-4M15 11v19M10 10v16m2.5-15v16M18 12l5-2m-5 6 5-2m-5 6 5-2m-5 6 5-2"/>
          </svg>
        </div>
        <div className="flex-1 min-w-0"><h2 className="truncate" title={b.name}>{b.name}</h2>
          <div className="building-meta truncate"><span className="mono">{b.id}</span> · <span>{b.material}</span></div></div>
        <button className="icon" title="Focus building (F)" aria-label="Focus building" onClick={()=>camera('Perspective',b)}><Crosshair/></button>
      </div>
      <label className="category flex items-center justify-between gap-3">Category
        <span className="relative flex items-center">
          <select aria-label="Category" value={b.category} onChange={e=>{ preview({category:e.target.value as Category}); commit() }}>
            {categories.map(category=><option key={category}>{category}</option>)}
          </select><ChevronDown className="absolute right-2 pointer-events-none" size={14}/>
        </span>
      </label>
    </section>
    <section>
      <h3><Cuboid/>Dimensions</h3>
      <Measure axis="height" value={b.height}/>
      <Measure axis="width" value={b.width}/>
      <Measure axis="depth" value={b.depth}/>
    </section>
    <section>
      <h3><Scan/>Transform</h3>
      <div className="position-row flex items-center gap-2"><span>Position</span>
        <NumberInput axis="x" value={b.x}/><NumberInput axis="z" value={b.z}/>
      </div>
      <Measure axis="rotation" value={b.rotation}/>
    </section>
    <section>
      <h3><Palette/>Appearance</h3>
      <div className="flex items-center justify-between">
        <span>Colour</span>
        <label className="colour-field relative flex items-center gap-2" title="Choose a custom colour">
          <i style={{background:b.color}}/><span className="font-mono uppercase">{b.color}</span>
          <SwatchBook size={14}/>
          <input type="color" aria-label="Custom colour" className="absolute inset-0 opacity-0" value={b.color}
            onChange={e=>preview({color:e.target.value})}
            ref={node=>{ if(node) node.onchange = () => setColor(node.value) }}
            onBlur={commit}/>
        </label>
      </div>
      <div className="palette flex justify-between">
        {palette.map(color=><button key={color} onClick={()=>setColor(color)} aria-label={'Set colour '+color}
          title={color.toUpperCase()} style={{background:color}} aria-pressed={b.color===color}>
          {b.color===color && <Check size={15} strokeWidth={2.5}/>}</button>)}
      </div>
    </section>
  </>
}

export function Inspector({close}:{close:()=>void}) {
  const selected = useEditor(selectedBuilding)
  const count = useEditor(s=>s.buildings.length)
  return <aside className="flex flex-col">
    <div className="panel-head flex items-center justify-between">
      <h2 className="flex items-center gap-2.5"><SlidersHorizontal/>Inspector</h2>
      <button aria-label="Hide inspector" title="Hide inspector" className="icon" onClick={close}><PanelRightClose/></button>
    </div>
    <div className="property-scroll flex-1 overflow-y-auto min-h-0">
      {selected ? <Properties key={selected.id} b={selected}/> :
        <div className="nothing flex flex-col items-center text-center">
          <MousePointer2 size={26}/><h2>No selection</h2>
          <p>Select a building in the scene to edit its properties.</p>
          <button className="secondary" onClick={()=>useEditor.getState().startPlacement()}>Add building</button>
          <span>{count} buildings</span>
        </div>}
    </div>
    <div className="intelligence">
      <button onClick={useEditor.getState().toggleStudio} aria-label="Open Intelligence Studio" className="flex items-center gap-2.5 w-full">
        <BrainCircuit size={18}/> Intelligence Studio <span className="tag ml-auto">Teach</span>
        <ArrowUpRight size={15}/>
      </button>
    </div>
  </aside>
}
