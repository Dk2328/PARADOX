import { createRef, memo, useEffect, useMemo, useRef, useState, type RefObject } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { Line } from '@react-three/drei'
import { ACESFilmicToneMapping, Box3, MathUtils, Matrix4, Raycaster, Vector2, Vector3, type Group } from 'three'
import { Box, Columns2, Grid2X2, Link2, Maximize2, Minimize2, Pause, Play, Scan, SkipBack, SkipForward } from 'lucide-react'
import type { Building } from '../model'
import type { Check, Constraint, Trace } from '../paradox/client'
import { corners, Evidence, Framing, type Overlay } from '../paradox/Visual'
import './comparison.css'

type Stage = { buildings: Building[], name: string, check: Check | null }
export type Track = { title: string, stages: Stage[] }
type Pane = Overlay & { title: string, name: string, role: string }
const camera = { position: new Vector3(420, 480, 1150), near: 0.1, far: 5000, zoom: 1 }
const fmt = (n: number | string | null, unit = '') => typeof n === 'number'
  ? Number(n.toFixed(6)) + (unit === 'm' ? ' m' : unit) : n ?? '—'

// Keep only the measured buildings. Intermediate results must match this
// requirement and these IDs, even if a different neighbour ranks first.
export function track(title: string, trace: Trace, rule: Constraint, ids: string[], names: string[],
  samples: Check[] = [], end = trace.frames.length): Track {
  const states = [trace.original, ...trace.frames.slice(0, end).map(frame => frame.after)]
  const relevant = new Map(trace.outcomes.filter(o => o.ruleId === rule.id &&
    o.check.ids.length === ids.length && o.check.ids.every(id => ids.includes(id))).map(o => [o.step, o.check]))
  const stages = states.map((group, i) => ({
    buildings: group.filter(b => ids.includes(b.id)), name: i ? names[i - 1] ?? 'Step ' + i : 'Input',
    check: relevant.get(i) ?? samples[i] ?? null,
  }))
  return { title, stages }
}

const line = { depthTest: false, depthWrite: false, toneMapped: false, transparent: true, renderOrder: 29 }
function Changes({ before: a, after: b }: { before: Building, after: Building }) {
  const y = Math.max(a.height, b.height) * 1.08
  const start = new Vector3(a.x, y, a.z), end = new Vector3(b.x, y, b.z)
  const direction = end.clone().sub(start)
  const distance = direction.length()
  const head = Math.min(distance * 0.33, Math.max(b.width, b.depth) * 0.16)
  const back = end.clone().addScaledVector(direction.normalize(), -head)
  const side = new Vector3(-direction.z, 0, direction.x).multiplyScalar(head * 0.65)
  const p = corners(b)
  const segments: Vector3[] = []
  if (a.width !== b.width) segments.push(p[7], p[6])
  if (a.depth !== b.depth) segments.push(p[5], p[6])
  if (a.height !== b.height) segments.push(p[3], p[7])
  return <>
    {!!segments.length && <Line {...line} segments points={segments} lineWidth={2.7} color="#ffc36c"/>}
    {distance > 0 && <>
      <Line {...line} points={[start, end]} lineWidth={2.5} color="#74efff"/>
      <Line {...line} points={[back.clone().add(side), end, back.sub(side)]} lineWidth={3} color="#74efff"/>
    </>}
  </>
}

// The scissored regions share one orthographic camera. Cast in the chosen
// region's coordinates, then intersect the measured, rotated building bounds.
// Ignore architectural details and allow picking either an input or its ghost.
function Picker({ panes, wipe, pick }: { panes: Pane[], wipe?: number, pick: (id: string) => void }) {
  const { gl, camera } = useThree()
  useEffect(() => {
    const node = gl.domElement
    let start: PointerEvent | null = null
    const down = (e: PointerEvent) => { start = e.isPrimary && e.button === 0 ? e : null }
    const up = (e: PointerEvent) => {
      const from = start
      start = null
      if (!from || e.pointerId !== from.pointerId || Math.hypot(e.clientX - from.clientX, e.clientY - from.clientY) > 4) return
      const rect = node.getBoundingClientRect()
      const x = (e.clientX - rect.left) / rect.width, y = (e.clientY - rect.top) / rect.height
      if (x < 0 || x >= 1 || y < 0 || y >= 1) return
      const index = wipe == null ? Math.floor(x * panes.length) : Number(x * 100 >= wipe)
      const u = wipe == null ? x * panes.length - index : x
      const caster = new Raycaster()
      caster.setFromCamera(new Vector2(u * 2 - 1, 1 - y * 2), camera)
      let nearest = Infinity, id = ''
      for (const b of [...panes[index].current, ...panes[index].original]) {
        const transform = new Matrix4().makeRotationY(MathUtils.degToRad(b.rotation)).setPosition(b.x, 0, b.z)
        const ray = caster.ray.clone().applyMatrix4(transform.invert())
        const bounds = new Box3(new Vector3(-b.width / 2, 0, -b.depth / 2), new Vector3(b.width / 2, b.height, b.depth / 2))
        const point = ray.intersectBox(bounds, new Vector3())
        if (point && point.distanceTo(ray.origin) < nearest) {
          nearest = point.distanceTo(ray.origin)
          id = b.id
        }
      }
      pick(id)
    }
    node.addEventListener('pointerdown', down)
    node.addEventListener('pointerup', up)
    return () => {
      node.removeEventListener('pointerdown', down)
      node.removeEventListener('pointerup', up)
    }
  }, [gl, camera, panes, wipe, pick])
  return null
}

// Normal panes share a scale. Wipe mode uses the same full viewport for both
// renders, revealing only a strip of each. Moving the divider never rescales.
function Passes({ panes, labels, wipe, focus }: {
  panes: Pane[], labels: RefObject<HTMLDivElement | null>[], wipe?: number, focus: string
}) {
  const groups = useRef<(Group | null)[]>([])
  const columns = wipe == null ? panes.length : 1
  const invalidate = useThree(s => s.invalidate)
  useEffect(() => { invalidate() }, [wipe, invalidate])
  useFrame(({ gl, scene, camera, size: { width, height } }) => {
    gl.setScissorTest(true)
    const edge = (i: number) => Math.round(width * (wipe != null && i === 1 ? wipe / 100 : i / panes.length))
    for (let i = 0; i < panes.length; i++) {
      groups.current.forEach((g, j) => { if (g) g.visible = i === j })
      const x = edge(i), w = edge(i + 1) - x
      gl.setScissor(x, 0, w, height)
      gl.setViewport(wipe == null ? x : 0, 0, wipe == null ? w : width, height)
      gl.render(scene, camera)
    }
    gl.setScissorTest(false)
    gl.setViewport(0, 0, width, height)
  }, 1)
  return panes.map((pane, i) => <group key={pane.role} ref={group => { groups.current[i] = group }}>
    <Evidence {...pane} isolated label={labels[i]} columns={columns}/>
    {pane.current.map((b, j) => {
      const roof = b.id === focus ? corners(b).slice(4) : null
      return <group key={b.id}>
        <Changes before={pane.original[j]} after={b}/>
        {roof && <Line {...line} points={[...roof, roof[0]]} color="#d4bcff" lineWidth={3.4} renderOrder={30}/>}
      </group>
    })}
  </group>)
}

function Dimensions({ original, current, focus }: Pane & { focus: string }) {
  return current.map((b, i) => {
    const source = original[i]
    const keys = (['width', 'height', 'depth', 'x', 'z', 'rotation'] as const)
    const changed = keys.filter(k => b[k] !== source[k])
    if (focus && b.id !== focus) return null
    const shown = keys.filter(k => focus || k === 'width' || k === 'height' || changed.includes(k) || (!changed.length && k === 'x'))
    return <div className="rm-size" key={b.id} title={b.name} data-selected={!!focus}>
      {current.length > 1 && <b>{String.fromCharCode(65 + i)}</b>}
      {shown.map(k => <span key={k} data-edit={b[k] !== source[k]}>
        {k === 'rotation' ? 'R' : k[0].toUpperCase()} {fmt(b[k], k === 'rotation' ? '°' : 'm')}</span>)}
    </div>
  })
}

export const Comparison = memo(function Comparison({ constraint, left, right, reference, session, focus, pick }: {
  constraint: Constraint, left: Track, right?: Track, reference?: Track, session: string
  focus: string, pick: (id: string) => void
}) {
  const [plan, setPlan] = useState(false)
  const [reset, refocus] = useState(0)
  const [input, include] = useState(true)
  const [mode, layout] = useState<{ session: string, role: string }>()
  const [divider, slide] = useState(50)
  const [playback, set] = useState<{ session: string, step: number, playing: boolean }>()
  const end = Math.max(left.stages.length, right?.stages.length ?? 0, reference?.stages.length ?? 0) - 1
  const playing = playback?.session === session && playback.playing
  const step = playback?.session === session ? Math.min(end, playback.step) : end
  const move = (n: number, play = false) => set({ session, step: n, playing: play && n < end })
  useEffect(() => {
    if (!playing) return
    const timer = setTimeout(() => move(step + 1, true), 1320)
    return () => clearTimeout(timer)
  }, [playing, step, session, end])

  const images = useMemo(() => [...left.stages, ...(right?.stages ?? []), ...(reference?.stages ?? [])]
    .flatMap(s => s.buildings), [left, right, reference])
  const labels = useMemo(() => [createRef<HTMLDivElement>(), createRef<HTMLDivElement>(), createRef<HTMLDivElement>()], [])
  const pane = (track: Track, role: string): Pane => {
    const stage = track.stages[Math.min(step, track.stages.length - 1)]
    return { role, constraint, original: track.stages[0].buildings, current: stage.buildings,
      title: track.title, name: stage.name, check: stage.check }
  }
  const base = pane(left, 'base')
  const group = [base]
  if (reference) group.push(pane(reference, 'reference'))
  if (right) group.push(pane(right, 'repair'))
  if (!reference && (input || !right)) group.unshift({ ...base, role: 'start', title: 'Original', name: 'Input',
    current: base.original, check: null })
  const active = mode?.session === session ? mode.role : ''
  const solo = group.find(p => p.role === active)
  const wipe = active === 'wipe' && right ? divider : undefined
  const panes = solo ? [solo] : wipe == null ? group : [reference ? group[1] : group[0], group.at(-1)!]
  const columns = wipe == null ? panes.length : 1
  const names = base.original.map(b => b.name).join(' / ')
  return <div className="rm-comparison">
    <div className="rm-toolbar">
      <select aria-label="Inspect building" value={focus} onChange={e => pick(e.target.value)}
        title="Click a building or select one here to inspect it across realities">
        <option value="">{names}</option>
        {base.original.map((b, i) => <option key={b.id} value={b.id}>{String.fromCharCode(65 + i)} · {b.name}</option>)}
      </select>
      <span className="rm-linked" title="Drag to orbit all views together. Scroll to zoom."><Link2/>Linked camera</span>
      {right && !reference && !solo && <button aria-pressed={input} onClick={() => include(!input)}>Show input</button>}
      {right && <button aria-label="Comparison slider" title="Slide between two aligned realities"
        aria-pressed={wipe != null} onClick={() => layout(wipe == null ? { session, role: 'wipe' } : undefined)}><Columns2/></button>}
      <button title="3D view · drag to orbit" aria-label="3D view" aria-pressed={!plan} onClick={() => setPlan(false)}><Box/></button>
      <button title="Footprint plan" aria-label="Footprint plan" aria-pressed={plan} onClick={() => setPlan(true)}><Grid2X2/></button>
      <button title="Focus comparison" aria-label="Focus comparison" onClick={() => refocus(reset + 1)}><Scan/></button>
    </div>
    <div className="rm-scene" data-wipe={wipe != null} data-views={panes.length}>
      <Canvas orthographic frameloop="demand" camera={camera} dpr={[1, 1.75]}
        style={{ position: 'absolute', inset: 0 }}
        gl={{ alpha: true, antialias: true, toneMapping: ACESFilmicToneMapping, toneMappingExposure: 1.06 }}>
        <hemisphereLight args={['#e0eeff', '#ffe6d6', 1.85]}/>
        <directionalLight position={[5, 6, -2.5]} color="#fff1dd" intensity={2.6}/>
        <directionalLight position={[-3, 2, 1]} color="#bcd8ff" intensity={1.05}/>
        <Framing images={images} plan={plan} reset={reset} columns={columns}/>
        <Passes panes={panes} labels={labels} wipe={wipe} focus={focus}/>
        <Picker panes={panes} wipe={wipe} pick={pick}/>
      </Canvas>
      {panes.map((p, i) => <div className="rm-pane" key={p.role} data-role={p.role} data-state={p.check?.status}>
        <div className="rm-project" style={wipe == null ? undefined : {
          clipPath: i ? 'inset(0 0 0 ' + wipe + '%)' : 'inset(0 ' + (100 - wipe) + '% 0 0)',
        }}><div ref={labels[i]} className="px-measure" hidden/></div>
        <div className="rm-caption"><b>{p.title}</b><span title={p.name}>{p.name}</span></div>
        {wipe == null && <button className="rm-expand" aria-label={solo ? 'Restore comparison' : 'Expand ' + p.title}
          title={solo ? 'Restore comparison' : 'Expand ' + p.title}
          onClick={() => layout(solo ? undefined : { session, role: p.role })}>
          {solo ? <Minimize2/> : <Maximize2/>}</button>}
        <div className="rm-dimensions">
          {p.check && p.check.actual != null && <div className="rm-value">
            <b>{fmt(p.check.actual, p.check.unit)}</b> / {fmt(p.check.required, p.check.unit)} required</div>}
          <Dimensions {...p} focus={focus}/>
        </div>
      </div>)}
      {wipe != null && <>
        <div className="rm-divider" style={{ left: wipe + '%' }}/>
        <input className="rm-wipe" aria-label="Reality divider" type="range" min={0} max={100}
          aria-valuetext={wipe + '% ' + panes[0].title + ', ' + (100 - wipe) + '% ' + panes[1].title}
          value={wipe} onChange={e => slide(e.currentTarget.valueAsNumber)}/>
      </>}
    </div>
    <div className="rm-transport">
      <button aria-label="Previous step" disabled={!step} onClick={() => move(step - 1)}><SkipBack/></button>
      <button aria-label={playing ? 'Pause comparison' : 'Play comparison'} disabled={!end}
        onClick={() => move(step === end ? 0 : step, !playing)}>{playing ? <Pause/> : <Play/>}</button>
      <button aria-label="Next step" disabled={step === end} onClick={() => move(step + 1)}><SkipForward/></button>
      <input type="range" min={0} max={end} disabled={!end} aria-label="Comparison step"
        value={step} onChange={e => move(e.target.valueAsNumber)}/>
      <span>Step {step} / {end}</span>
    </div>
  </div>
})
