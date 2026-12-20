import { useLayoutEffect, useMemo, useRef, useState, type ComponentRef, type RefObject } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { Grid, Line, OrbitControls } from '@react-three/drei'
import { Box, Grid2X2, Scan } from 'lucide-react'
import { ACESFilmicToneMapping, Box3, DoubleSide, InstancedMesh, MathUtils, Matrix4, Shape,
  Vector2, Vector3, type MeshStandardMaterial } from 'three'
import { create } from 'zustand'
import type { Building } from '../model'
import { modelFor } from '../scene/Architecture'
import { applyFacade } from '../scene/architecture/facades'
import type { Check, Constraint } from './client'
import './visual.css'

export type Overlay = {
  original: Building[]
  current: Building[]
  check: Check | null
  constraint: Constraint
  frame?: Building[]
}
type Witness = Overlay

export const useConflict = create<{ overlay: Witness | null }>(() => ({ overlay: null }))

const ignore = () => {}
const cyan = '#4fe6ff'
const crimson = '#ff4765'
const amber = '#ffbb5f'
const fields = ['width', 'height', 'depth', 'x', 'z', 'rotation', 'category', 'material', 'color'] as const
const differs = (a: Building, b: Building) => fields.some(field => a[field] !== b[field])
const ink = (c: Check | null) => c?.status === 'violated' ? crimson :
  c?.status === 'satisfied' ? '#61e7b5' : !c || c.status === 'not_applicable' ? cyan : amber
const format = (value: Check['actual'], unit: string) => typeof value === 'number'
  ? Number(value.toFixed(6)) + (unit === 'm' ? ' m' : unit) : value ?? '—'

// World-space matrices and the same window / curtain wall shader as Harbor District.
// Keep proposed architecture translucent even inside a taller existing building.
const ghostFacade: MeshStandardMaterial['onBeforeCompile'] = (shader, renderer) => {
  applyFacade(shader, renderer)
  shader.fragmentShader = shader.fragmentShader.replace('#include <tonemapping_fragment>', `
    #include <tonemapping_fragment>
    gl_FragColor.rgb = mix(gl_FragColor.rgb, vec3(0.0, 0.72, 1.0), 0.65);
    gl_FragColor.a = 0.29 - glazing * 0.12;
  `)
}

function Architecture({ building, origin }: { building: Building, origin?: Building }) {
  const model = modelFor(building)
  const mesh = useRef<InstancedMesh>(null!)
  const invalidate = useThree(s => s.invalidate)
  const last = useRef(origin ?? building)
  const motion = useRef<{ from: Building, inverse: Matrix4, scale: Matrix4, time: number } | null>(null)
  useLayoutEffect(() => {
    const target = mesh.current
    target.instanceMatrix.array.set(model.matrices)
    target.instanceMatrix.needsUpdate = true
    target.matrix.identity()
    target.matrixWorldNeedsUpdate = true
    const from = last.current
    last.current = building
    motion.current = origin && differs(from, building) && !matchMedia('(prefers-reduced-motion: reduce)').matches
      ? { from, time: 0, scale: new Matrix4(), inverse: new Matrix4()
          .makeRotationY(MathUtils.degToRad(building.rotation)).setPosition(building.x, 0, building.z).invert() }
      : null
    invalidate()
  }, [model, building, origin, invalidate])

  // Interpolate one render transform per building, never the city or report data.
  useFrame((state, delta) => {
    const tween = motion.current
    if (!tween) return
    const { from: a, inverse, scale } = tween
    const b = building, lerp = MathUtils.lerp
    tween.time += Math.min(delta, 0.06)
    const t = MathUtils.smootherstep(tween.time, 0, 0.54)
    const target = mesh.current
    if (t === 1) {
      target.matrix.identity()
      motion.current = null
    } else {
      target.matrix.makeRotationY(MathUtils.degToRad(lerp(a.rotation, b.rotation, t)))
        .setPosition(lerp(a.x, b.x, t), 0, lerp(a.z, b.z, t))
        .multiply(scale.makeScale(lerp(a.width / b.width, 1, t), lerp(a.height / b.height, 1, t), lerp(a.depth / b.depth, 1, t)))
        .multiply(inverse)
      state.invalidate()
    }
    target.matrixWorldNeedsUpdate = true
  })

  return <instancedMesh ref={mesh} args={[undefined, undefined, model.count]} matrixAutoUpdate={false}
    frustumCulled={false} raycast={ignore} renderOrder={origin ? 20 : 0}>
    <boxGeometry>
      <instancedBufferAttribute attach="attributes-design" args={[model.design, 4]}/>
    </boxGeometry>
    <instancedBufferAttribute attach="instanceColor" args={[model.colors, 3]}/>
    <meshStandardMaterial roughness={0.76} onBeforeCompile={origin ? ghostFacade : applyFacade}
      transparent={!!origin} depthTest={!origin} depthWrite={!origin}/>
  </instancedMesh>
}

const floor = ([x, z]: [number, number]) => new Vector3(x, 0.07, z)
export function corners(b: Building) {
  const matrix = new Matrix4().makeRotationY(MathUtils.degToRad(b.rotation)).setPosition(b.x, 0, b.z)
  return [0, b.height].flatMap(y => [[-1, -1], [1, -1], [1, 1], [-1, 1]]
    .map(([x, z]) => new Vector3(x * b.width / 2, y, z * b.depth / 2).applyMatrix4(matrix)))
}

const overlay = { transparent: true, depthTest: false, depthWrite: false, raycast: ignore, toneMapped: false, fog: false }
function Bounds({ building, color }: { building: Building, color: string }) {
  const points = corners(building)
  const edges = [0, 1, 2, 3].flatMap(i => {
    const j = (i + 1) % 4
    return [points[i], points[j], points[i + 4], points[j + 4], points[i], points[i + 4]]
  })
  return <>
    <Line {...overlay} points={edges} segments color={color} lineWidth={1.4} opacity={0.76} renderOrder={21}/>
    <Line {...overlay} points={[...points.slice(0, 4), points[0]]} color={color} lineWidth={2.7} renderOrder={22}/>
  </>
}

// Use the clipped footprint returned by the engine, including rotated polygons.
function Intersection({ polygon }: { polygon: Check['polygon'] }) {
  const shape = useMemo(() => new Shape(polygon.map(([x, z]) => new Vector2(x, -z))), [polygon])
  return <>
    <mesh rotation-x={-Math.PI / 2} position-y={0.07} renderOrder={23} raycast={ignore}>
      <shapeGeometry args={[shape]}/>
      <shaderMaterial {...overlay} side={DoubleSide}
        vertexShader="void main() { gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }"
        fragmentShader={`void main() {
          float stripe = fract((gl_FragCoord.x - gl_FragCoord.y) / 12.0);
          gl_FragColor = vec4(1.0, 0.13, 0.29, stripe < 0.32 ? 0.95 : 0.45);
        }`}/>
    </mesh>
    <Line {...overlay} points={[...polygon, polygon[0]].map(floor)} color="#ffd1d9" lineWidth={1.8} renderOrder={24}/>
  </>
}

type VisualProps = Witness & { isolated: boolean, label?: RefObject<HTMLDivElement|null>, columns?: number }
// Keep the label in the dialog DOM and project the actual measurement midpoint
// on every rendered frame, including camera orbit and plan-view changes.
function ProjectedLabel({point,label,text,color,columns=1}:{
  point:Vector3,label:RefObject<HTMLDivElement|null>,text:string,color:string,columns?:number
}) {
  const screen = useMemo(()=>new Vector3(),[])
  useLayoutEffect(()=>{
    const node=label.current
    if(!node)return
    node.textContent=text
    node.style.borderColor=color
    node.hidden=false
    return ()=>{node.hidden=true}
  },[label,text,color])
  useFrame(({camera,size})=>{
    const node=label.current
    if (!node) return
    screen.copy(point).project(camera)
    node.style.left=((screen.x+1)*size.width/(2*columns))+'px'
    node.style.top=((1-screen.y)*size.height/2)+'px'
  })
  return null
}

function Measurement({ original, current, check, constraint, label, columns }: VisualProps) {
  if (!check || !current.length) return null
  const b = current.find(item => item.id === check.ids[0]) ?? current[0]
  const color = ink(check)
  const p = corners(b)
  const a = original.find(item => item.id === b.id) ?? b
  // The preservation check reports the largest delta, with width first on ties.
  const field = constraint.kind === 'heightFormula' ? 'height' :
    constraint.kind === 'preserveDimensions' ? (['width', 'height', 'depth'] as const).reduce((k, f) =>
      Math.abs(a[f] - b[f]) > Math.abs(a[k] - b[k]) ? f : k) : constraint.field
  const [start, end] = check.line.length >= 2 ? check.line.map(floor) :
    field === 'height' ? [p[2], p[6]] : field === 'depth' ? [p[1], p[2]] : field === 'width' ? [p[3], p[2]] : []
  if (!start || !end) return null
  const midpoint = start.clone().lerp(end, 0.5)
  const length = start.distanceTo(end)
  const penetration = constraint.kind === 'noOverlap' || constraint.kind === 'restricted'
  const actual = penetration && length > 0 ? 'Gap ' + format(length, 'm') :
    (penetration ? 'Penetration ' : '') + format(check.actual, check.unit)
  const extension = typeof check.required === 'number' && check.unit === 'm' &&
    (constraint.kind === 'spacing' || constraint.kind === 'min') && length > 0 && check.required > length
      ? start.clone().lerp(end, check.required / length) : null
  return <>
    {extension && <Line {...overlay} points={[end, extension]} color={amber} dashed dashSize={0.65}
      gapSize={0.32} lineWidth={3} renderOrder={25}/>}
    {length > 0 && <>
      <Line {...overlay} points={[start, end]} color="#130f19" lineWidth={5} renderOrder={26}/>
      <Line {...overlay} points={[start, end]} color="#fff5ea" lineWidth={2} renderOrder={27}/>
    </>}
    {(length ? [start, end] : [start]).map((pos, i) =>
      <mesh key={i} position={pos} raycast={ignore} renderOrder={28}>
        <sphereGeometry args={[Math.max(0.23, Math.min(b.width, b.depth) * 0.032), 16, 10]}/>
        <meshBasicMaterial {...overlay} color="#fff5ea"/>
      </mesh>)}
    {label && constraint.kind !== 'position' && typeof check.actual === 'number' &&
      <ProjectedLabel point={midpoint} label={label} text={actual} color={color} columns={columns}/>}
  </>
}

export function Evidence(props: VisualProps) {
  const { original, current, check, constraint, isolated } = props
  const box = constraint.box
  return <>
    {current.map((b, i) => {
      const source = original[i] ?? b
      const changed = differs(source, b)
      const color = !check?.ids.length || check.ids.includes(b.id) ? ink(check) : cyan
      return <group key={b.id}>
        {isolated && <>
          <mesh matrix={modelFor(source).shade} matrixAutoUpdate={false} renderOrder={1} raycast={ignore}>
            <planeGeometry/>
            <shaderMaterial transparent depthWrite={false}
              vertexShader={`varying vec2 footprint;
                void main() {
                  footprint = uv;
                  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
                }`}
              fragmentShader={`varying vec2 footprint;
                void main() {
                  float d = length(max(abs(footprint - 0.5) - 0.33, 0.0));
                  gl_FragColor = vec4(0.018, 0.03, 0.06, 0.62 * (1.0 - smoothstep(0.0, 0.16, d)));
                }`}/>
          </mesh>
          <Architecture building={source}/>
        </>}
        {changed && <Architecture building={b} origin={source}/>}
        <Bounds building={b} color={color}/>
      </group>
    })}
    {box && <Line {...overlay} points={[
      floor([box.minX, box.minZ]), floor([box.maxX, box.minZ]), floor([box.maxX, box.maxZ]),
      floor([box.minX, box.maxZ]), floor([box.minX, box.minZ]),
    ]} dashed dashSize={1.2} gapSize={0.6} lineWidth={2} color={amber} renderOrder={22}/>}
    {check && check.polygon.length >= 3 && <Intersection polygon={check.polygon}/>}
    <Measurement {...props}/>
  </>
}

/** The city already draws its own originals. No edit-store writes or picks. */
export function CityConflict() {
  const value = useConflict(s => s.overlay)
  return value ? <Evidence {...value} isolated={false}/> : null
}

// Project every stage into one orthographic frame. Changing a playback step
// therefore keeps the same camera scale, including the user's orbit and zoom.
export function Framing({ images, plan, reset, columns = 1 }: {
  images: Building[], plan: boolean, reset: number, columns?: number
}) {
  const { camera, size, invalidate } = useThree()
  const controls = useRef<ComponentRef<typeof OrbitControls>>(null!)
  const key = images.map(b => [b.id, b.x, b.z, b.height, b.width, b.depth, b.rotation].join(':')).join('|')
  const frame = useMemo(() => {
    const points = images.flatMap(corners)
    const a = images[0]
    const b = images.find(item => item.id !== a?.id)
    const bearing = b ? Math.atan2(a.z - b.z, b.x - a.x) : MathUtils.degToRad(a?.rotation ?? 0)
    const yaw = plan ? 0 : bearing + (b ? 0.27 : 0.54)
    const eye = new Vector3().setFromSphericalCoords(1, plan ? 0.001 : 1.06, yaw)
    const right = new Vector3(Math.cos(yaw), 0, -Math.sin(yaw))
    const up = eye.clone().cross(right)
    const projection = new Box3().setFromPoints(points.map(p => new Vector3(p.dot(right), p.dot(up), p.dot(eye))))
    const span = projection.getSize(new Vector3())
    const center = projection.getCenter(new Vector3())
    const pivot = right.multiplyScalar(center.x).addScaledVector(up, center.y).addScaledVector(eye, center.z)
    return { eye, pivot, span }
  }, [key, plan])
  useLayoutEffect(() => {
    const { eye, pivot, span } = frame
    camera.position.copy(pivot).addScaledVector(eye, 1500)
    if ('left' in camera && 'right' in camera) {
      camera.left = -size.width / (2 * columns)
      camera.right = size.width / (2 * columns)
    }
    camera.zoom = Math.min(size.width * 0.78 / (columns * Math.max(span.x, 1)),
      Math.max(30, size.height - (columns > 1 ? 112 : 134)) / Math.max(span.y, 1))
    camera.updateProjectionMatrix()
    controls.current.target.copy(pivot)
    controls.current.update()
    invalidate()
  }, [camera, frame, reset, size.width, size.height, invalidate, columns])

  const cell = Math.max(frame.span.x, frame.span.y) > 120 ? 5 : 1
  return <>
    <OrbitControls ref={controls} enableRotate={!plan} enablePan={false} enableDamping={false}
      minZoom={0.25} maxZoom={180} maxPolarAngle={Math.PI * 0.47}/>
    <Grid args={[2000, 2000]} cellSize={cell} sectionSize={cell * 5} fadeFrom={0} fadeDistance={900}
      cellThickness={0.52} sectionThickness={0.9} cellColor="#263645" sectionColor="#3c4b60"/>
  </>
}

function Readout({ original, current, check, constraint }: Witness) {
  const index = current.findIndex((b, i) => original[i] && differs(original[i], b))
  const b = current[index >= 0 ? index : 0], a = original[index >= 0 ? index : 0] ?? b
  if (!b) return null
  const field = fields.find(f => a[f] !== b[f]) ?? 'height'
  const unit = field === 'rotation' ? '°' : typeof b[field] === 'number' ? 'm' : ''
  const measured = check && (check.actual != null || check.required != null)
  const title = measured ? constraint.kind === 'spacing' ? 'Clearance' :
    constraint.kind === 'noOverlap' || constraint.kind === 'restricted' ? 'Penetration' :
    constraint.kind === 'heightFormula' ? 'Height' :
    constraint.kind === 'originalWidth' || constraint.kind === 'finalWidth' ? 'X displacement' : check.detail : field
  const actual = measured ? format(check.actual, check.unit) : format(a[field], unit)
  const required = measured ? format(check.required, check.unit) : format(b[field], unit)
  return <div className="px-readout">
    <div title={title}>{title}{check?.relation && <small>{check.relation}</small>}</div>
    <div><small>{measured ? 'Actual' : 'Original'}</small>
      <strong title={actual} style={{ color: measured ? ink(check) : undefined }}>{actual}</strong></div>
    <div><small>{measured ? 'Required' : 'Current'}</small>
      <strong title={required} style={{ color: measured ? undefined : cyan }}>{required}</strong></div>
  </div>
}

const camera = { near: 0.1, far: 5000, zoom: 1, position: new Vector3(420, 480, 1150) }

export function WitnessView(props: Witness) {
  const { original, current, frame } = props
  const label = useRef<HTMLDivElement>(null)
  const [plan, setPlan] = useState(false)
  const [reset, setReset] = useState(0)
  const changed = current.some((b, i) => original[i] && differs(original[i], b))
  return <div className="px-witness">
    <Canvas orthographic camera={camera} frameloop="demand" dpr={[1, 2]}
      style={{ position: 'absolute', inset: 0 }}
      gl={{ alpha: true, antialias: true, toneMapping: ACESFilmicToneMapping, toneMappingExposure: 1.06 }}>
      <hemisphereLight args={['#e0eeff', '#ffe6d6', 1.85]}/>
      <directionalLight position={[5, 6, -2.5]} color="#fff1dd" intensity={2.6}/>
      <directionalLight position={[-3, 2, 1]} color="#bcd8ff" intensity={1.05}/>
      <Framing images={[...original, ...(frame?.length ? frame : current)]} plan={plan} reset={reset}/>
      <Evidence {...props} isolated label={label}/>
    </Canvas>
    <div ref={label} className="px-measure" hidden/>
    <div className="px-legend"><span>Original</span>{changed && <span>Proposed</span>}</div>
    <div className="px-view-tools">
      <button type="button" title="3D view · drag to orbit" aria-label="3D view" aria-pressed={!plan}
        onClick={() => setPlan(false)}><Box size={15}/></button>
      <button type="button" title="Footprint plan" aria-label="Footprint plan" aria-pressed={plan}
        onClick={() => setPlan(true)}><Grid2X2 size={15}/></button>
      <button type="button" title="Focus affected buildings" aria-label="Focus affected buildings"
        onClick={() => setReset(n => n + 1)}><Scan size={15}/></button>
    </div>
    <Readout {...props}/>
  </div>
}
