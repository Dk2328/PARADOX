import { memo, useEffect, useMemo } from 'react'
import {
  BoxGeometry, BufferGeometry, Color, DoubleSide, Group, InstancedMesh, Matrix4,
  MeshBasicMaterial, MeshLambertMaterial, MeshStandardMaterial, PlaneGeometry,
} from 'three'
import { layout, type Placement } from './environment/layout'
import { bench, carShell, carTrim, cityBlock, crown, signal, streetLamp, trunk } from './environment/models'
import { leafMap, lotMap, parkMap, pavementMap, roadMap, shadowMap, waterMap } from './environment/surfaces'

type Surface = MeshStandardMaterial | MeshBasicMaterial | MeshLambertMaterial

// All streetscape objects are static. Upload one transform buffer per
// repeating model and keep them independent of the editable building store.
function createEnvironment() {
  const group = new Group()
  const scene = layout()
  const meshes: InstancedMesh<BufferGeometry, Surface>[] = []
  function batch(geometry: BufferGeometry, material: Surface, placements: Placement[],
                 casts = true, tinted = false) {
    const mesh = new InstancedMesh(geometry, material, placements.length)
    placements.forEach(({ matrix, color }, i) => {
      mesh.setMatrixAt(i, matrix)
      if (tinted) mesh.setColorAt(i, new Color(color))
    })
    mesh.castShadow = casts
    mesh.receiveShadow = true
    mesh.raycast = () => {}
    meshes.push(mesh)
    group.add(mesh)
  }
  const tile = (size: number) => new PlaneGeometry(size, size).rotateX(-Math.PI / 2)
  const paint = () => new MeshLambertMaterial({ vertexColors: true })
  const ground = (map: ReturnType<typeof roadMap>, overlay = false) => new MeshStandardMaterial({
    map, roughness: 0.9, polygonOffset: overlay, polygonOffsetUnits: -1,
  })
  const center = [{ matrix: new Matrix4(), color: 0xffffff }]
  batch(tile(3500).translate(0, -2, 0), new MeshStandardMaterial({
    map: waterMap(), roughness: 0.41,
  }), center, false)
  batch(tile(428).translate(0, -0.15, 0), ground(roadMap()), center, false)
  batch(cityBlock(), ground(pavementMap()), scene.blocks, false)
  batch(tile(60), ground(parkMap(), true), scene.lawns, false)
  batch(tile(60), ground(lotMap(), true), scene.parking, false)
  const ripple = waterMap()
  ripple.repeat.set(1.8, 1)
  batch(tile(1), ground(ripple, true), scene.pools, false)
  batch(new BoxGeometry(), new MeshLambertMaterial(), scene.details, true, true)
  batch(streetLamp(), paint(), scene.lamps)
  batch(signal(true), paint(), scene.signals)
  batch(signal(false), paint(), scene.stops)
  batch(bench(), paint(), scene.seats)
  batch(carShell(), new MeshStandardMaterial({ roughness: 0.48 }), scene.cars, true, true)
  batch(carTrim(), paint(), scene.cars)
  batch(trunk(), paint(), scene.trees)
  batch(crown(), new MeshLambertMaterial({
    map: leafMap(), alphaTest: 0.39, vertexColors: true, side: DoubleSide,
  }), scene.trees, true, true)
  batch(tile(1), new MeshBasicMaterial({
    map: shadowMap(), transparent: true, depthWrite: false,
    polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1,
  }), scene.occlusion, false)

  function dispose() {
    for (const mesh of meshes) {
      mesh.material.map?.dispose()
      mesh.material.dispose()
      mesh.geometry.dispose()
      mesh.dispose()
    }
  }
  return { group, dispose }
}

export const Environment = memo(function Environment() {
  const world = useMemo(createEnvironment, [])
  useEffect(() => world.dispose, [world])
  return <primitive object={world.group} />
})
