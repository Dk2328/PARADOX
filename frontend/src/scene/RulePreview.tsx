import { useLayoutEffect, useMemo, useRef, type ReactNode } from 'react'
import { useFrame } from '@react-three/fiber'
import { InstancedMesh, MathUtils, Matrix4, Quaternion, Vector3, type MeshStandardMaterial } from 'three'
import type { Building, Change } from '../model'
import { useEditor } from '../store'
import { modelFor } from './Architecture'
import { applyFacade } from './architecture/facades'

const ignore = () => {}

/** The preview layer never participates in picking or lighting the scene. */
type Ghost = Change & {origin?:Building}

function Batch({ transforms, order, children, transition }: {
  transforms: Float32Array, order: number, children: ReactNode, transition?:Ghost[]
}) {
  const mesh = useRef<InstancedMesh>(null!)
  useLayoutEffect(() => {
    mesh.current.instanceMatrix.array.set(transforms)
    mesh.current.instanceMatrix.needsUpdate = true
  }, [transforms])
  return <instancedMesh ref={mesh} args={[undefined, undefined, transforms.length / 16]}
    renderOrder={order} frustumCulled={false} raycast={ignore}>
    {children}
    {transition && <Motion mesh={mesh} ghosts={transition}/>}
  </instancedMesh>
}

// Animate only the changed ghost instances. The destination's architectural
// components stay in local coordinates throughout the rotation and resize.
function Motion({mesh,ghosts}:{mesh:{current:InstancedMesh},ghosts:Ghost[]}) {
  const tween = useMemo(()=>{
    let offset = 0
    const items = ghosts.map(({after:b,origin})=>{
      const model = modelFor(b)
      const inverse = new Matrix4().makeRotationY(MathUtils.degToRad(b.rotation)).setPosition(b.x,0,b.z).invert()
      const entry = {a:origin??b,b,inverse,model,offset}
      offset += model.count
      return entry
    })
    const transform = new Matrix4(), part = new Matrix4()
    return {items,transform,part,time:0}
  },[ghosts])
  useFrame(({invalidate},delta)=>{
    if (tween.time>=0.68) return
    tween.time+=Math.min(delta,0.06)
    const t = MathUtils.smootherstep(tween.time,0,0.68)
    const {items,transform,part} = tween
    const lerp = MathUtils.lerp
    for (const {a,b,inverse,model,offset} of items) {
      if (t===1) {
        mesh.current.instanceMatrix.array.set(model.matrices,offset*16)
        continue
      }
      transform.makeRotationY(MathUtils.degToRad(lerp(a.rotation,b.rotation,t)))
        .setPosition(lerp(a.x,b.x,t),0,lerp(a.z,b.z,t))
        .multiply(part.makeScale(lerp(a.width/b.width,1,t),lerp(a.height/b.height,1,t),lerp(a.depth/b.depth,1,t)))
        .multiply(inverse)
      for (let i=0;i<model.count;i++)
        mesh.current.setMatrixAt(offset+i,part.fromArray(model.matrices,16*i).premultiply(transform))
    }
    mesh.current.instanceMatrix.needsUpdate = true
    if (t!==1) invalidate()
  })
  return null
}

function bounds(building: Building) {
  const { width, height, depth, x, z, rotation } = building
  return new Matrix4().makeRotationY(MathUtils.degToRad(rotation))
    .scale(new Vector3(width + 0.12, height, depth + 0.12)).setPosition(x, height / 2 + 0.05, z)
}

// Build these buffers only when a response from the interpreter changes.
function previewBuffers(changes: Change[]) {
  const models = changes.map(change => modelFor(change.after))
  const count = models.reduce((n, model) => n + model.count, 0)
  const panels = new Float32Array(count * 16)
  const design = new Float32Array(count * 4)
  const paint = new Float32Array(count * 4)
  const sources: number[] = []
  const targets: number[] = []
  const enclosed: number[] = []
  const shafts: number[] = []
  const tips: number[] = []
  const up = new Vector3(0, 1, 0)
  let offset = 0
  changes.forEach(({ before, after }, i) => {
    const model = models[i]
    panels.set(model.matrices, offset * 16)
    design.set(model.design, offset * 4)
    // Vertex colour alpha differentiates painted surfaces from the cyan wash.
    for (let j = 0; j < model.count; j++) {
      paint.set(model.colors.subarray(j * 3, j * 3 + 3), (offset + j) * 4)
    }
    if (before.color !== after.color) {
      for (const j of model.paint) paint[(offset + j) * 4 + 3] = 1
    }
    offset += model.count
    const source = bounds(before)
    const target = bounds(after)
    // A colour-only operation has a single shared silhouette.
    if (!source.equals(target)) source.toArray(sources, sources.length)
    const nested = after.x === before.x && after.z === before.z &&
      after.width <= before.width && after.depth <= before.depth && after.height <= before.height &&
      (after.width < before.width || after.depth < before.depth || after.height < before.height)
    const outlines = nested ? enclosed : targets
    target.toArray(outlines, outlines.length)

    const direction = new Vector3(after.x - before.x, 0, after.z - before.z)
    const distance = direction.length()
    if (!distance) return
    // Tiny moves still need a legible direction marker ending over the target.
    const length = Math.max(7, distance)
    const rotation = new Quaternion().setFromUnitVectors(up, direction.normalize())
    const start = new Vector3(after.x, Math.max(before.height, after.height) + 5.8, after.z)
      .addScaledVector(direction, -length)
    const head = Math.min(4.6, length * 0.4)
    const radius = Math.min(0.47, head * 0.14)
    const point = (t: number) => start.clone().addScaledVector(direction, t)
    new Matrix4().compose(point((length - head) / 2), rotation,
      new Vector3(radius, length - head, radius)).toArray(shafts, shafts.length)
    new Matrix4().compose(point(length - head / 2), rotation,
      new Vector3(radius * 3.8, head, radius * 3.8)).toArray(tips, tips.length)
  })
  return {
    panels, design, paint, sources: new Float32Array(sources), targets: new Float32Array(targets),
    shafts: new Float32Array(shafts), tips: new Float32Array(tips), enclosed: new Float32Array(enclosed),
  }
}

// Reuse the exact facade shader so SET_COLOR previews retain windows,
// reflections and trim. Apply the cyan wash after mapping the daylight.
const ghostFacade: MeshStandardMaterial['onBeforeCompile'] = (shader, renderer) => {
  applyFacade(shader, renderer)
  shader.fragmentShader = shader.fragmentShader.replace('#include <tonemapping_fragment>', `
    #include <tonemapping_fragment>
    vec3 cyan = mix(vec3(0.0, 0.84, 1.0), vec3(0.0, 0.34, 0.56), glazing);
    float painted = diffuseColor.a;
    gl_FragColor.rgb = mix(cyan, gl_FragColor.rgb, mix(0.035, 0.99, painted));
    gl_FragColor.a = mix(0.25 - glazing * 0.075, 0.81, painted);
  `)
}

// Screen-space edge widths avoid a thicket of heavy lines at district scale.
// Show an X-ray envelope for small selections so nested (shrunken) proposals
// are still visible through their originals from all camera angles.
function Envelope({ transforms, proposed, district, nested = false }: {
  transforms: Float32Array, proposed: boolean, district: boolean, nested?: boolean
}) {
  if (transforms.length === 0) return null
  return <Batch transforms={transforms} order={proposed ? 5 : 4}>
    <boxGeometry />
    <shaderMaterial transparent depthTest={district && !nested} depthWrite={false}
      vertexShader={`
        varying vec2 face;
        void main() {
          face = uv;
          gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.);
        }
      `}
      fragmentShader={`
        varying vec2 face;
        void main() {
          vec2 d = min(face, 1. - face) / max(fwidth(face), vec2(0.00001));
          float border = 1. - smoothstep(0.15, ${district ? '1.1' : '1.85'}, min(d.x, d.y));
          float alpha = ${nested ? '0.113' : proposed && !district ? '0.055' : '0.0'} + border * ${district ? '0.68' : '0.86'};
          gl_FragColor = vec4(${proposed ? '0.08, 0.98, 1.0' : '0.54, 0.32, 1.0'}, alpha);
          #include <colorspace_fragment>
        }
      `}
    />
  </Batch>
}

function Layers({ changes }: { changes: Ghost[] }) {
  const batch = useMemo(() => previewBuffers(changes), [changes])
  const district = changes.length > 4
  return <>
    <Batch transforms={batch.panels} order={3} transition={changes.some(c=>c.origin)?changes:undefined}>
      <boxGeometry>
        <instancedBufferAttribute attach="attributes-design" args={[batch.design, 4]} />
        <instancedBufferAttribute attach="attributes-color" args={[batch.paint, 4]} />
      </boxGeometry>
      <meshStandardMaterial transparent vertexColors depthWrite={false} polygonOffset polygonOffsetFactor={-1}
        depthTest={district || batch.enclosed.length === 0} polygonOffsetUnits={-1}
        roughness={0.76} onBeforeCompile={ghostFacade}/>
    </Batch>
    <Envelope transforms={batch.sources} proposed={false} district={district}/>
    <Envelope transforms={batch.targets} proposed district={district}/>
    <Envelope transforms={batch.enclosed} proposed district={district} nested/>
    {!!batch.shafts.length && <>
      <Batch transforms={batch.shafts} order={6}>
        <cylinderGeometry args={[1, 1, 1, 12]} />
        <meshBasicMaterial transparent depthWrite={false} depthTest={district} toneMapped={false} color="#21e9fc"/>
      </Batch>
      <Batch transforms={batch.tips} order={7}>
        <coneGeometry args={[1, 1, 16]} />
        <meshBasicMaterial transparent depthWrite={false} depthTest={district} toneMapped={false} color="#69faff"/>
      </Batch>
    </>}
  </>
}

export function RulePreview() {
  const changes = useEditor(s => s.ghosts)
  return changes.length ? <Layers changes={changes}/> : null
}
