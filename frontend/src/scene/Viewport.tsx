import { memo, useLayoutEffect, useRef } from 'react'
import { Canvas, useThree } from '@react-three/fiber'
import { ACESFilmicToneMapping, BackSide, DirectionalLight, PCFSoftShadowMap } from 'three'
import { useEditor } from '../store'
import { Architecture } from './Architecture'
import { Environment } from './Environment'
import { Navigation, home } from './Navigation'
import { Interaction } from './Interaction'
import { RulePreview } from './RulePreview'
import { CityConflict } from '../paradox/Visual'
import { TeachingMarkers } from './TeachingMarkers'

const Streets = memo(Environment)
const Buildings = memo(Architecture)
const settings = {
  Economy: {ratio:1, shadow:1024},
  Balanced: {ratio:1.4, shadow:2048},
  High: {ratio:2, shadow:4096},
}

function City() {
  const buildings = useEditor(s=>s.buildings)
  const quality = useEditor(s=>s.quality)
  const light = useRef<DirectionalLight>(null!)
  const resolution = settings[quality].shadow
  const invalidate = useThree(s=>s.invalidate)
  useLayoutEffect(()=>{
    // Lighting is fixed while orbiting. Refresh the depth map only after edits.
    light.current.shadow.needsUpdate = true
    invalidate()
  },[buildings,resolution,invalidate])
  return <>
    <color attach="background" args={['#dbe9ef']}/>
    <fog attach="fog" args={['#dbe8ef',135,710]}/>
    <mesh scale={1800}>
      <sphereGeometry args={[1,32,24]}/>
      <shaderMaterial side={BackSide} depthWrite={false} toneMapped={false}
        vertexShader={`varying float up;
          void main(){ up=position.y; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`}
        fragmentShader={`varying float up;
          void main(){
            gl_FragColor=vec4(mix(vec3(.72,.81,.87),vec3(.11,.37,.67),smoothstep(0.,.61,up)),1.);
            #include <colorspace_fragment>
          }`}/>
    </mesh>
    <hemisphereLight args={['#e0eeff','#ffe6d6',1.9]}/>
    <directionalLight key={quality} ref={light} position={[195,235,-105]} color="#fff1dd" intensity={2.6}
      castShadow shadow-autoUpdate={false} shadow-mapSize={[resolution,resolution]}
      shadow-camera-left={-286} shadow-camera-right={286}
      shadow-camera-top={286} shadow-camera-bottom={-286}
      shadow-camera-near={1} shadow-camera-far={680} shadow-normalBias={0.17} shadow-bias={-0.00012}/>
    <Streets/>
    <Buildings buildings={buildings} light={light}/>
    <TeachingMarkers/>
    <RulePreview/>
    <CityConflict/>
    <Navigation/>
    <Interaction/>
  </>
}

export function Viewport() {
  const quality = useEditor(s=>s.quality)
  const placing = useEditor(s=>!!s.placing)
  return <div className={'absolute inset-0 ' + (placing ? 'cursor-crosshair' : 'cursor-grab active:cursor-grabbing')}>
    <Canvas frameloop="demand" shadows={{type:PCFSoftShadowMap}}
      dpr={[1,settings[quality].ratio]}
      camera={{position:home,near:0.25,far:3000,fov:40}}
      gl={{antialias:true,powerPreference:'high-performance',toneMapping:ACESFilmicToneMapping,toneMappingExposure:1.04}}
      onPointerMissed={e=>{
        const s = useEditor.getState()
        if (e.button===0 && !s.placing && !s.original && s.mode==='select') s.select(null)
      }}
      fallback={<p>WebGL 2 is required. Enable browser hardware acceleration and reload.</p>}>
      <City/>
    </Canvas>
  </div>
}
