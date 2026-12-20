import { useLayoutEffect, useMemo, useRef } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { ACESFilmicToneMapping, InstancedMesh, MathUtils, Quaternion, Vector3 } from 'three'
import type { Building } from '../model'
import { modelFor } from '../scene/Architecture'
import { applyFacade } from '../scene/architecture/facades'
import { ChamberPlatform } from './ChamberPlatform'

type Comparison = {
  original: Building
  outcomes: Building[]
  page: number
  perPage: number
  selected: number | null
  eliminated: number[]
}

// An orthographic pixel is one scene unit. Offset stations along the camera
// axes, then scale all buildings by the same number of pixels per metre.
const yaw = MathUtils.degToRad(34)
const tilt = MathUtils.degToRad(25)
const right = new Vector3(Math.cos(yaw), 0, -Math.sin(yaw))
const eye = new Vector3().setFromSphericalCoords(1, Math.PI / 2 - tilt, yaw)
const up = eye.clone().cross(right)
const camera = { position: eye.clone().multiplyScalar(5000), near: 1, far: 11000, zoom: 1 }
const vertical = new Vector3(0, 1, 0)

function Model({ building, removed }: { building: Building, removed: boolean }) {
  const model = modelFor(building)
  const mesh = useRef<InstancedMesh>(null!)
  const cut = useMemo(() => ({ value: 1000 }), [])
  const start = useRef<number | null>(null)
  const invalidate = useThree(s => s.invalidate)
  useLayoutEffect(() => {
    mesh.current.instanceMatrix.array.set(model.matrices)
    mesh.current.instanceMatrix.needsUpdate = true
    cut.value = 1000
    start.current = removed ? performance.now() : null
    if (removed && matchMedia('(prefers-reduced-motion: reduce)').matches) {
      cut.value = -1
      start.current = null
    }
    invalidate()
  }, [model, removed, cut, invalidate])

  // Sweep the incompatible model away from the top. Never change the building
  // or record an intermediate value as an answer.
  useFrame(() => {
    if (start.current === null) return
    const t = MathUtils.smootherstep(performance.now() - start.current, 0, 670)
    cut.value = (building.height + 2) * (1 - t) - 1
    if (t < 1) invalidate()
    else start.current = null
  })

  return <instancedMesh ref={mesh} args={[undefined, undefined, model.count]}
    position={[-building.x, 0, -building.z]} frustumCulled={false}>
    <boxGeometry>
      <instancedBufferAttribute attach="attributes-design" args={[model.design, 4]}/>
    </boxGeometry>
    <instancedBufferAttribute attach="instanceColor" args={[model.colors, 3]}/>
    <meshStandardMaterial roughness={0.76} onBeforeCompile={(shader, renderer) => {
      applyFacade(shader, renderer)
      shader.uniforms.cut = cut
      shader.fragmentShader = 'uniform float cut;\n' + shader.fragmentShader.replace(
        '#include <tonemapping_fragment>', `
          if (facadePosition.y > cut) discard;
          #include <tonemapping_fragment>
          float edge = smoothstep(0.0, 0.65, cut - facadePosition.y);
          gl_FragColor.rgb = mix(vec3(0.76, 0.63, 1.0), gl_FragColor.rgb, edge);
        `)
    }}/>
  </instancedMesh>
}

function Motion({ dx, dz, distance, y, accent }: {
  dx: number, dz: number, distance: number, y: number, accent: string
}) {
  // Direction follows the same X/Z basis as the platform. A minimum length
  // keeps very short motions readable. The question lists the exact deltas.
  const direction = new Vector3(dx, 0, dz).normalize()
  const length = Math.max(distance, 22)
  return <group position-y={y} quaternion={new Quaternion().setFromUnitVectors(vertical, direction)}>
    <mesh position-y={-length / 2}>
      <sphereGeometry args={[2.9, 12, 10]}/>
      <meshBasicMaterial color="#64e3fa" toneMapped={false}/>
    </mesh>
    <mesh position-y={-4.5}>
      <cylinderGeometry args={[1.2, 1.2, length - 9, 12]}/>
      <meshBasicMaterial color={accent} toneMapped={false}/>
    </mesh>
    <mesh position-y={(length - 9) / 2}>
      <coneGeometry args={[4.7, 10, 16]}/>
      <meshBasicMaterial color={accent} toneMapped={false}/>
    </mesh>
  </group>
}

function Bearing({ bearing, change, radius, accent }: {
  bearing: number, change: number, radius: number, accent: string
}) {
  const r = radius * 0.90
  const angle = MathUtils.degToRad(bearing - 90)
  const turn = MathUtils.clamp(MathUtils.degToRad(change), -Math.PI * 2, Math.PI * 2)
  const point = (a: number) => new Vector3(Math.cos(a) * r, 1.5, -Math.sin(a) * r)
  const tangent = new Vector3(-Math.sin(angle), 0, -Math.cos(angle)).multiplyScalar(Math.sign(turn))
  return <group>
    <mesh position={point(angle - turn)} renderOrder={2}>
      <sphereGeometry args={[3.4, 12, 10]}/>
      <meshBasicMaterial color="#64e3fa" transparent toneMapped={false} depthTest={false}/>
    </mesh>
    {!!turn && <>
      <mesh rotation-x={-Math.PI / 2} position-y={1} renderOrder={1}>
        <ringGeometry args={[r - 1.7, r + 1.7, 96, 1, angle - Math.max(0, turn), Math.abs(turn)]}/>
        <meshBasicMaterial color={accent} transparent toneMapped={false} depthTest={false}/>
      </mesh>
      <mesh position={point(angle)} quaternion={new Quaternion().setFromUnitVectors(vertical, tangent)} renderOrder={3}>
        <coneGeometry args={[5, 12, 16]}/>
        <meshBasicMaterial color={accent} transparent toneMapped={false} depthTest={false}/>
      </mesh>
    </>}
  </group>
}

function Stations({ original, outcomes, page, perPage, selected, eliminated }: Comparison) {
  const { width, height } = useThree(s => s.size)
  const column = width / (perPage + 1)
  const station = Math.min(column * 0.43, height * 0.51)
  // Fit the whole question, including off-page alternatives. Compress only
  // travel distances when comparing large jumps across the district.
  const all = [original, ...outcomes]
  const radius = (b: Building) => Math.hypot(b.width, b.depth) / 2
  const move = (b: Building) => Math.hypot(b.x - original.x, b.z - original.z)
  const maxMove = Math.max(...all.map(move))
  const rotates = all.some(b => b.rotation !== original.rotation)
  const envelope = Math.max(...all.map(radius))
  const tall = Math.max(...all.map(b => b.height * Math.cos(tilt) + radius(b) * Math.sin(tilt)))
  const motionSpace = maxMove ? Math.min(48, height * 0.18) : 0
  const ground = station * Math.sin(tilt)
  const scale = Math.min(station * (maxMove ? 0.63 : 0.84) / envelope,
    (height * 0.90 - ground - motionSpace) / tall)
  const travel = maxMove ? Math.min(scale, station * 0.27 / maxMove) : 0
  const baseline = (ground - scale * tall - motionSpace) / 2
  const offset = page * perPage
  const visible = [original, ...outcomes.slice(offset, offset + perPage)]

  return visible.map((b, i) => {
    const index = offset + i - 1
    const removed = i > 0 && eliminated.includes(index)
    const accent = !i ? '#5adff4' : removed ? '#556079' : selected === index ? '#44f4b0' : '#b593ff'
    const center = right.clone().multiplyScalar((i - perPage / 2) * column).addScaledVector(up, baseline)
    const dx = b.x - original.x, dz = b.z - original.z
    const x = dx * travel, z = dz * travel
    return <group key={i} position={center}>
      <ChamberPlatform building={b} radius={station} scale={scale} x={x} z={z} accent={accent}/>
      <group scale={scale} position={[x, 0, z]}>
        <Model building={b} removed={removed}/>
      </group>
      {!removed && rotates && <Bearing bearing={b.rotation} change={b.rotation - original.rotation}
        radius={station} accent={accent}/>}
      {!removed && move(b) > 0 && <Motion dx={dx} dz={dz} distance={move(b) / maxMove * station * 0.64}
        y={(scale * tall + motionSpace * 0.48) / Math.cos(tilt)} accent={accent}/>}
    </group>
  })
}

export function ChamberModels(props: Comparison) {
  return <Canvas orthographic camera={camera} frameloop="demand" dpr={[1.5, 2]}
    style={{ position: 'absolute', inset: 0, pointerEvents: 'none' }} aria-hidden="true"
    gl={{ alpha: true, antialias: true, toneMapping: ACESFilmicToneMapping, toneMappingExposure: 1.06 }}>
    <hemisphereLight args={['#e0eeff', '#ffe6d6', 1.85]}/>
    <directionalLight position={[5, 6, -2.5]} color="#fff1dd" intensity={2.6}/>
    <directionalLight position={[-3, 2, 1]} color="#bcd8ff" intensity={1.05}/>
    <Stations {...props}/>
  </Canvas>
}
