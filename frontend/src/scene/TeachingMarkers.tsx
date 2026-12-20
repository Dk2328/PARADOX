import { useLayoutEffect, useMemo, useRef } from 'react'
import { InstancedMesh, MathUtils, Matrix4 } from 'three'
import { useTeaching } from '../intelligence/session'
import { useEditor } from '../store'

const ignore = () => {}

// Two thin violet bands leave the facade, cyan selection and handles visible.
// All evidence buildings share a single draw call, regardless of edit count.
function Bands({ marked }: { marked: string[] }) {
  const log = useEditor(s => s.demonstrations)
  const buildings = useEditor(s => s.buildings)
  const mesh = useRef<InstancedMesh>(null!)
  const ids = useMemo(() => {
    const actions = new Set(marked)
    return new Set(log.filter(a => actions.has(a.id)).map(a => a.buildingId))
  }, [log, marked])

  useLayoutEffect(() => {
    const frame = new Matrix4()
    const bar = new Matrix4()
    let count = 0
    for (const b of buildings) {
      if (!ids.has(b.id)) continue
      frame.makeRotationY(MathUtils.degToRad(b.rotation)).setPosition(b.x, 0, b.z)
      const w = b.width + 2.4, d = b.depth + 2.4
      const stroke = 0.8
      for (const y of [0.7, b.height + 1.2]) {
        for (const side of [-1, 1]) {
          mesh.current.setMatrixAt(count++, bar.makeScale(w + stroke, stroke, stroke)
            .setPosition(0, y, side * d / 2).premultiply(frame))
          mesh.current.setMatrixAt(count++, bar.makeScale(stroke, stroke, d - stroke)
            .setPosition(side * w / 2, y, 0).premultiply(frame))
        }
      }
    }
    mesh.current.count = count
    mesh.current.instanceMatrix.needsUpdate = true
  }, [buildings, ids])

  return <instancedMesh ref={mesh} args={[undefined, undefined, ids.size * 8]}
    frustumCulled={false} raycast={ignore} renderOrder={2}>
    <boxGeometry/>
    <meshBasicMaterial color="#995aff" transparent opacity={0.91} toneMapped={false} depthWrite={false}/>
  </instancedMesh>
}

export function TeachingMarkers() {
  const marked = useTeaching(s => s.marked)
  const preview = useEditor(s => s.ghosts.length > 0)
  return marked.length && !preview ? <Bands marked={marked}/> : null
}
