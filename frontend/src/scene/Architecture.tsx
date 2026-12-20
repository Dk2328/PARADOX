import { memo, useLayoutEffect, useMemo, useRef, type RefObject } from 'react'
import { useFrame } from '@react-three/fiber'
import { Color, InstancedMesh, Matrix4, MathUtils, type DirectionalLight } from 'three'
import type { Building, Change } from '../model'
import { useEditor } from '../store'
import { buildingParts } from './architecture/building'
import { applyFacade } from './architecture/facades'

/** Pre-pack one immutable building into the arrays expected by InstancedMesh. */
function pack(building: Building) {
  const parts = buildingParts(building)
  const matrices = new Float32Array(parts.length * 16)
  const colors = new Float32Array(parts.length * 3)
  const design = new Float32Array(parts.length * 4)
  const paint: number[] = []
  const transform = new Matrix4().makeRotationY(MathUtils.degToRad(building.rotation))
    .setPosition(building.x, 0, building.z)
  const local = new Matrix4()
  const color = new Color()
  parts.forEach((part, i) => {
    local.makeScale(part.width, part.height, part.depth).setPosition(part.x, part.y, part.z)
      .premultiply(transform).toArray(matrices, 16 * i)
    color.set(part.color).toArray(colors, 3 * i)
    if (part.color === building.color) paint.push(i)
    design.set([part.bay, part.floors, part.finish, part.seed], 4 * i)
  })
  const shade = new Matrix4().makeScale(building.width * 1.32, 1, building.depth * 1.32)
    .multiply(local.makeRotationX(-Math.PI / 2)).setPosition(0, 0.025, 0).premultiply(transform)
  return { count: parts.length, matrices, colors, design, shade, paint }
}

// Edits in Zustand replace just the changed building. Reuse the other models
// without keeping deleted buildings alive.
const cache = new WeakMap<Building, ReturnType<typeof pack>>()
export function modelFor(building: Building) {
  let model = cache.get(building)
  if (!model) {
    model = pack(building)
    cache.set(building, model)
  }
  return model
}
const capacityFor = (n: number) => 2 ** Math.ceil(Math.log2(Math.max(1, n)))

// The interpreter has already committed the exact destination. Interpolate
// only its GPU instances, never intermediate scene states or recorder events.
function transition(changes: Change[], buildings: Building[], models: ReturnType<typeof pack>[]) {
  const sources = new Map(changes.map(c => [c.after.id, c.before]))
  let cursor = 0
  const items = models.flatMap((model, index) => {
    const offset = cursor
    cursor += model.count
    const after = buildings[index]
    const before = sources.get(after.id)
    if (!before) return []
    const inverse = new Matrix4().makeRotationY(MathUtils.degToRad(after.rotation))
      .setPosition(after.x, 0, after.z).invert()
    const geometry = before.x !== after.x || before.z !== after.z || before.rotation !== after.rotation ||
      before.width !== after.width || before.depth !== after.depth || before.height !== after.height
    const recolor = before.color !== after.color
    return [{ before, after, index, offset, model, inverse, geometry, recolor,
              from: new Color(before.color), to: new Color(after.color) }]
  })
  const transform = new Matrix4()
  const part = new Matrix4()
  const paint = new Color()
  let elapsed = 0
  const moves = items.some(item => item.geometry)
  const paints = items.some(item => item.recolor)

  return (delta: number, mesh: InstancedMesh, contacts: InstancedMesh, light: DirectionalLight) => {
    // A demand-driven canvas can sleep for minutes between frames.
    elapsed += Math.min(delta, 0.08)
    const t = MathUtils.smootherstep(elapsed, 0, 0.78)
    for (const item of items) {
      const { before: a, after: b, model, offset, index } = item
      if (t === 1) {
        mesh.instanceMatrix.array.set(model.matrices, offset * 16)
        mesh.instanceColor!.array.set(model.colors, offset * 3)
        contacts.setMatrixAt(index, model.shade)
        continue
      }
      if (item.geometry) {
        // Scale in the building's local axes. Blending matrix elements directly
        // would collapse a building half-way through a 180-degree turn.
        const lerp = MathUtils.lerp
        transform.makeRotationY(MathUtils.degToRad(lerp(a.rotation, b.rotation, t)))
          .setPosition(lerp(a.x, b.x, t), 0, lerp(a.z, b.z, t))
          .multiply(part.makeScale(lerp(a.width / b.width, 1, t), lerp(a.height / b.height, 1, t),
                                   lerp(a.depth / b.depth, 1, t)))
          .multiply(item.inverse)
        for (let i = 0; i < model.count; i++) {
          part.fromArray(model.matrices, i * 16).premultiply(transform)
          mesh.setMatrixAt(offset + i, part)
        }
        contacts.setMatrixAt(index, part.multiplyMatrices(transform, model.shade).setPosition(
          lerp(a.x, b.x, t), 0.025, lerp(a.z, b.z, t)))
      }
      if (item.recolor) {
        paint.lerpColors(item.from, item.to, t)
        for (const i of model.paint) mesh.setColorAt(offset + i, paint)
      }
    }
    if (moves) {
      mesh.instanceMatrix.needsUpdate = contacts.instanceMatrix.needsUpdate = true
      light.shadow.needsUpdate = true
    }
    if (paints) mesh.instanceColor!.needsUpdate = true
    return t === 1
  }
}

/** One batch for architecture, a second for soft contact shading on pavement. */
export const Architecture = memo(function Architecture({ buildings, light }: {
  buildings: Building[], light: RefObject<DirectionalLight>
}) {
  const blocks = useRef<InstancedMesh>(null!)
  const contacts = useRef<InstancedMesh>(null!)
  const animation = useEditor(s => s.animation)
  const last = useRef(animation)
  const advance = useRef<ReturnType<typeof transition> | null>(null)
  const models = useMemo(() => buildings.map(modelFor), [buildings])
  const capacity = capacityFor(models.reduce((n, m) => n + m.count, 0))
  const designBuffer = useMemo(() => new Float32Array(capacity * 4), [capacity])

  useLayoutEffect(() => {
    const mesh = blocks.current
    const design = mesh.geometry.getAttribute('design')
    if (!mesh.instanceColor) mesh.setColorAt(0, new Color())
    let offset = 0
    models.forEach((model, i) => {
      mesh.instanceMatrix.array.set(model.matrices, offset * 16)
      mesh.instanceColor!.array.set(model.colors, offset * 3)
      design.array.set(model.design, offset * 4)
      contacts.current.setMatrixAt(i, model.shade)
      offset += model.count
    })
    mesh.count = offset
    contacts.current.count = models.length
    mesh.instanceMatrix.needsUpdate = mesh.instanceColor!.needsUpdate = true
    contacts.current.instanceMatrix.needsUpdate = design.needsUpdate = true
    advance.current = animation?.length && animation !== last.current
      ? transition(animation, buildings, models) : null
    last.current = animation
  }, [animation, buildings, models])

  useFrame((state, delta) => {
    if (!advance.current) return
    if (advance.current(delta, blocks.current, contacts.current, light.current)) advance.current = null
    else state.invalidate()
  })

  return (
    <group>
      <instancedMesh ref={blocks} args={[undefined, undefined, capacity]}
        frustumCulled={false} castShadow receiveShadow>
        <boxGeometry>
          <instancedBufferAttribute attach="attributes-design" args={[designBuffer, 4]} />
        </boxGeometry>
        <meshStandardMaterial roughness={0.76} onBeforeCompile={applyFacade} />
      </instancedMesh>
      <instancedMesh ref={contacts} args={[undefined, undefined, capacityFor(models.length)]}
        frustumCulled={false}>
        <planeGeometry />
        <shaderMaterial transparent depthWrite={false} polygonOffset
          polygonOffsetFactor={-1} polygonOffsetUnits={-1}
          vertexShader={`
            varying vec2 footprint;
            void main() {
              footprint = uv;
              gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.0);
            }
          `}
          fragmentShader={`
            varying vec2 footprint;
            void main() {
              float dist = length(max(abs(footprint - 0.5) - 0.33, 0.0));
              gl_FragColor = vec4(0.035, 0.053, 0.06, 0.48 * (1.0 - smoothstep(0.0, 0.16, dist)));
            }
          `}
        />
      </instancedMesh>
    </group>
  )
})
