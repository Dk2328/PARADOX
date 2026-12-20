import { useLayoutEffect, useRef } from 'react'
import { useThree, type ThreeEvent } from '@react-three/fiber'
import { Edges, TransformControls } from '@react-three/drei'
import { MathUtils, Group, BoxGeometry } from 'three'
import { clamp, type Building, type Mode } from '../model'
import { selectedBuilding, useEditor } from '../store'

const box = new BoxGeometry(1,1,1)
const radians = MathUtils.degToRad
const ignore = () => null

function Gizmo({b, mode}:{b:Building, mode: Exclude<Mode,'select'>}) {
  const proxy = useRef<Group>(null!)
  const active = useRef(false)
  const {preview,commit} = useEditor.getState()
  useLayoutEffect(() => {
    if (active.current) return
    proxy.current.position.set(b.x, b.height * 0.52, b.z)
    proxy.current.rotation.set(0,radians(b.rotation),0)
    proxy.current.scale.set(b.width,b.height,b.depth)
  }, [b,mode])
  return <>
    <group ref={proxy} />
    <TransformControls object={proxy} mode={mode} showX={mode !== 'rotate'}
      showY={mode !== 'translate'} showZ={mode !== 'rotate'} size={0.91}
      space={mode === 'scale' ? 'local' : 'world'}
      onMouseDown={() => {active.current = true}}
      onObjectChange={() => {
        if (!active.current) return
        const {position,quaternion,scale} = proxy.current
        if (mode === 'translate') preview({x:position.x,z:position.z})
        // Euler Y folds at 90°. This grip is restricted to yaw, so read the
        // full angle from the quaternion, including the second half-turn.
        if (mode === 'rotate') preview({rotation:MathUtils.radToDeg(2*Math.atan2(quaternion.y,quaternion.w))})
        if (mode === 'scale') preview({width:scale.x,height:scale.y,depth:scale.z})
      }}
      onMouseUp={() => {
        active.current = false
        commit()
      }} />
  </>
}

function Selection({b, mode}:{b:Building, mode:Mode}) {
  return <>
    <group position={[b.x,0,b.z]} rotation-y={radians(b.rotation)}>
      <mesh geometry={box} position-y={b.height/2} scale={[b.width+0.42,b.height+0.45,b.depth+0.42]} raycast={ignore}>
        <meshBasicMaterial color="#14e4ff" transparent opacity={0.075} depthWrite={false} toneMapped={false}/>
        <Edges linewidth={1.65} color="#45eeff" transparent opacity={0.98} toneMapped={false}/>
      </mesh>
    </group>
    {mode !== 'select' && <Gizmo key={mode} b={b} mode={mode}/>}
  </>
}

function Placement({b}:{b:Building}) {
  const ghost = useRef<Group>(null!)
  const invalidate = useThree(s=>s.invalidate)
  function hover(e:ThreeEvent<PointerEvent>) {
    ghost.current.visible = true
    ghost.current.position.set(clamp('x',e.point.x), b.height/2, clamp('z',e.point.z))
    invalidate()
  }
  return <>
    <group ref={ghost} rotation-y={radians(b.rotation)} visible={false}>
      <mesh geometry={box} scale={[b.width,b.height,b.depth]}>
        <meshBasicMaterial color="#26e4f5" transparent opacity={0.38} depthWrite={false} toneMapped={false}/>
        <Edges color="#52faff" linewidth={2} toneMapped={false}/>
      </mesh>
    </group>
    <mesh rotation-x={-Math.PI/2} onPointerMove={hover}
      onPointerOut={() => {ghost.current.visible = false; invalidate()}}
      onClick={e=>{if (e.delta < 4) useEditor.getState().place(e.point.x,e.point.z)}}>
      <planeGeometry args={[460,460]}/>
      <meshBasicMaterial visible={false}/>
    </mesh>
  </>
}

export function Interaction() {
  const showingPreview = useEditor(s=>s.ghosts.length>0)
  const selected = useEditor(selectedBuilding)
  const mode = useEditor(s=>s.mode)
  const buildings = useEditor(s=>s.buildings)
  const placing = useEditor(s=>s.placing)
  const {select,camera} = useEditor.getState()
  if (placing) return <Placement b={placing.template}/>
  return <>
    {buildings.map(b=>
      <mesh key={b.id} geometry={box} position={[b.x,b.height/2,b.z]}
        rotation-y={radians(b.rotation)} scale={[b.width,b.height,b.depth]}
        onClick={e=>{e.stopPropagation(); if (e.delta < 4) select(b.id)}}
        onDoubleClick={e=>{e.stopPropagation(); select(b.id); camera('Perspective',b)}}>
        <meshBasicMaterial visible={false}/>
      </mesh>)}
    {selected && !showingPreview && <Selection key={selected.id} b={selected} mode={mode}/>}
  </>
}
