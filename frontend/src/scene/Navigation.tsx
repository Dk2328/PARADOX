import { useLayoutEffect, useMemo, useRef, type ComponentRef } from 'react'
import { useFrame, useThree } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import { MathUtils, OrthographicCamera, PerspectiveCamera, Vector3 } from 'three'
import { useEditor } from '../store'

export const home = new Vector3(139, 138, 189)
const centre = new Vector3(11, 30, 12)

// Normalize both projection matrices at the orbit target so the image scale
// is continuous as parallel lines converge or straighten during the flight.
function blendProjection(camera:PerspectiveCamera, ortho:OrthographicCamera, distance:number, mix:number) {
  camera.updateProjectionMatrix()
  if (mix<=0) return
  const p = camera.projectionMatrix.elements
  const o = ortho.projectionMatrix.elements
  for (let i=0;i<16;i++) p[i] = MathUtils.lerp(p[i]/distance,o[i],mix)
  camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert()
}

export function Navigation() {
  const orbit = useRef<ComponentRef<typeof OrbitControls>>(null)
  const view = useEditor(s => s.view)
  const {camera, invalidate, size, set} = useThree()
  const perspective = useRef(camera as PerspectiveCamera).current
  const ortho = useMemo(()=>new OrthographicCamera(-1,1,1,-1,0.25,3000),[])
  const pivot = useRef<Vector3|null>(null)
  const travel = useRef<{
    elapsed: number, from: Vector3, to: Vector3, origin: Vector3, target: Vector3
    startParallel: boolean, endParallel: boolean
  } | null>(null)
  const first = useRef(true)
  const compass = useRef<HTMLElement | null>(null)

  useLayoutEffect(()=>{
    if (pivot.current) {
      orbit.current!.target.copy(pivot.current)
      orbit.current!.update()
      pivot.current = null
    }
  },[camera])

  useLayoutEffect(() => {
    const controls = orbit.current!
    let to = home.clone()
    let target = centre.clone()
    if (view.focus) {
      const b = view.focus
      target = new Vector3(b.x,b.height * 0.49,b.z)
      const span = Math.max(b.height, Math.max(b.depth,b.width)*size.height/size.width, 25)
      to = new Vector3(0.55,0.48,0.81).normalize().multiplyScalar(span*1.95 + 34).add(target)
    } else if (view.preset === 'Isometric') {
      target.set(0,16,0)
      to.set(253,269,253)
      ortho.left = -size.width/2
      ortho.right = size.width/2
      ortho.top = size.height/2
      ortho.bottom = -size.height/2
      ortho.zoom = Math.min(size.height/440, size.width/690)
      ortho.updateProjectionMatrix()
    } else if (view.preset === 'Bird’s-eye') {
      target.set(0,0,0)
      to.set(0,Math.min(1040,650 * Math.max(size.height/size.width,1)),0.1)
    } else if (view.preset === 'Street level') {
      target.set(41,5,-22)
      to.set(41,2.3,32)
    }
    if (first.current) {
      controls.target.copy(target)
      camera.position.copy(to)
      controls.update()
      first.current = false
    } else {
      travel.current = { elapsed:0, from:camera.position.clone(), origin:controls.target.clone(), to, target,
        startParallel:camera===ortho, endParallel:view.preset==='Isometric' }
      if (camera===ortho) {
        perspective.position.copy(camera.position)
        pivot.current = controls.target.clone()
        set({camera:perspective})
      }
    }
    invalidate()
  }, [view, invalidate])

  useFrame(({scene},delta) => {
    const controls = orbit.current!
    const trip = travel.current
    let parallel = camera===ortho ? 1 : 0
    if (trip && camera===perspective) {
      trip.elapsed += Math.min(delta,0.08)
      const t = MathUtils.smootherstep(trip.elapsed,0,0.8)
      controls.target.lerpVectors(trip.origin,trip.target,t)
      camera.position.lerpVectors(trip.from,trip.to,t)
      controls.update()
      parallel = MathUtils.lerp(Number(trip.startParallel),Number(trip.endParallel),t)
      blendProjection(perspective,ortho,camera.position.distanceTo(controls.target),parallel)
      if (t >= 1) {
        travel.current = null
        if (trip.endParallel) {
          ortho.position.copy(camera.position)
          pivot.current = trip.target.clone()
          set({camera:ortho})
        }
      }
      else invalidate()
    }
    if (camera.position.y < 1.5) {
      camera.position.y = 1.5
      controls.target.y = Math.max(1.5,controls.target.y)
      controls.update()
    }
    if (scene.fog && 'near' in scene.fog) {
      const offset = Math.max(0,camera.position.y - 150) + 235*parallel
      scene.fog.near = 135 + offset
      scene.fog.far = 710 + offset
    }
    compass.current ??= document.getElementById('compass-needle')
    if (compass.current) compass.current.style.transform = 'rotate(' + controls.getAzimuthalAngle() + 'rad)'
  })
  return <OrbitControls ref={orbit} makeDefault enableDamping dampingFactor={0.12}
    rotateSpeed={0.6} zoomSpeed={0.85} panSpeed={0.85} minDistance={5} maxDistance={1100}
    minPolarAngle={0.0001} maxPolarAngle={Math.PI * 0.55} screenSpacePanning={false}
    minZoom={0.25} maxZoom={40}
    onStart={() => {
      if (travel.current) perspective.updateProjectionMatrix()
      travel.current = null
    }} />
}
