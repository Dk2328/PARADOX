import {
  BoxGeometry, BufferGeometry, Color, CylinderGeometry, Float32BufferAttribute, Shape,
  ExtrudeGeometry, Vector3,
} from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { sequence } from './surfaces'

// Small props use a single material. Bake their part colours into vertices
// once, then instance the finished model at each location in the district.
function tint(geometry: BufferGeometry, hex: number) {
  const color = new Color(hex)
  const rgb = new Float32Array(geometry.attributes.position.count * 3)
  for (let i = 0; i < rgb.length; i += 3) color.toArray(rgb, i)
  return geometry.setAttribute('color', new Float32BufferAttribute(rgb, 3))
}

function box(color: number, x: number, y: number, z: number, w: number, h: number, d: number) {
  return tint(new BoxGeometry(w, h, d).translate(x, y, z), color)
}

export function cityBlock() {
  const outline = new Shape()
  outline.moveTo(-31, -34)
  outline.lineTo(31, -34)
  outline.quadraticCurveTo(34, -34, 34, -31)
  outline.lineTo(34, 31)
  outline.quadraticCurveTo(34, 34, 31, 34)
  outline.lineTo(-31, 34)
  outline.quadraticCurveTo(-34, 34, -34, 31)
  outline.lineTo(-34, -31)
  outline.quadraticCurveTo(-34, -34, -31, -34)
  const slab = new ExtrudeGeometry(outline, {
    depth: 0.2, bevelEnabled: false, curveSegments: 6,
  })
  const { uv, position } = slab.attributes
  for (let i = 0; i < position.count; i++) {
    uv.setXY(i, position.getX(i) / 68 + 0.5, position.getY(i) / 68 + 0.5)
  }
  return slab.translate(0, 0, -0.2).rotateX(-Math.PI / 2)
}

export function trunk() {
  const wood = 0x655649
  const parts = [
    tint(new CylinderGeometry(0.084, 0.19, 4.75, 7).translate(0, 2.375, 0), wood),
  ]
  for (let i = 0; i < 4; i++) {
    const limb = new CylinderGeometry(0.04, 0.105, 2.25, 5)
    limb.translate(0, 1.125, 0).rotateX(0.65).rotateY(1.7 * i).translate(0, 1.8 + i * 0.21, 0)
    parts.push(tint(limb, wood))
  }
  return mergeGeometries(parts)
}

export function crown() {
  const random = sequence(310)
  const pos: number[] = []
  const uv: number[] = []
  const indices: number[] = []
  const normals: number[] = []
  const shades: number[] = []
  const up = new Vector3(0, 1, 0)
  // Orient each cut-out branch around the crown. Radial normals let the
  // entire tree respond as one soft volume under directional sunlight.
  for (let i = 0; i < 66; i++) {
    const normal = new Vector3().setFromSphericalCoords(1, Math.acos(2 * random() - 1), 2.4 * i)
    const center = normal.clone().multiplyScalar(0.7 + random() * 1.55)
    center.x *= 1.16
    center.y = 5.25 + center.y + (center.x < -0.3 ? 0.48 : -0.18)
    const across = normal.clone().cross(up).normalize()
    const along = normal.clone().cross(across).normalize()
    const size = 0.76 + random() * 0.55
    const shade = 0.78 + random() * 0.23 + normal.y * 0.19
    for (const [u, v] of [[0, 0], [1, 0], [1, 1], [0, 1]]) {
      const p = center.clone()
        .addScaledVector(across, (2 * u - 1) * size)
        .addScaledVector(along, (2 * v - 1) * size)
      pos.push(p.x, p.y, p.z)
      normals.push(normal.x, normal.y + 0.3, normal.z)
      uv.push(u, v)
      shades.push(shade, shade, shade)
    }
    const j = i * 4
    indices.push(j, j + 1, j + 2, j, j + 2, j + 3)
  }
  return new BufferGeometry()
    .setAttribute('position', new Float32BufferAttribute(pos, 3))
    .setAttribute('normal', new Float32BufferAttribute(normals, 3))
    .setAttribute('uv', new Float32BufferAttribute(uv, 2))
    .setAttribute('color', new Float32BufferAttribute(shades, 3))
    .setIndex(indices)
}

export function streetLamp() {
  const frame = 0x424a4d
  return mergeGeometries([
    tint(new CylinderGeometry(0.06, 0.105, 7.3, 7).translate(0, 3.65, 0), frame),
    box(frame, 0, 0.3, 0, 0.26, 0.6, 0.26),
    box(frame, 0, 7.24, 0.68, 0.11, 0.12, 1.36),
    box(frame, 0, 7.21, 1.68, 0.41, 0.17, 0.95),
    box(0xf3f1da, 0, 7.11, 1.68, 0.32, 0.06, 0.83),
  ])
}

export function signal(go: boolean) {
  const dark = 0x262e33
  const parts = [
    tint(new CylinderGeometry(0.07, 0.125, 5.9, 7).translate(0, 2.95, 0), 0x424a4d),
    box(0x424a4d, 3, 5.77, 0, 6, 0.14, 0.14),
    box(0x236558, 1.25, 5.34, 0, 2.2, 0.66, 0.14),
    box(0xdbe6df, 1.25, 5.34, -0.08, 1.55, 0.08, 0.03),
    box(0xdbe6df, 0, 0, 0, 0.33, 0.08, 0.03).rotateZ(-0.64).translate(1.91, 5.43, -0.08),
    box(0xdbe6df, 0, 0, 0, 0.33, 0.08, 0.03).rotateZ(0.64).translate(1.91, 5.25, -0.08),
  ]
  for (const x of [3.1, 5.7]) {
    parts.push(box(dark, x, 5.11, 0, 0.51, 1.32, 0.35))
    const colors = [go ? 0x772929 : 0xff3925, 0x7d6430, go ? 0x37f098 : 0x275f49]
    colors.forEach((hex, i) => {
      const disk = new CylinderGeometry(0.15, 0.15, 0.08, 8)
      parts.push(tint(disk.rotateX(Math.PI / 2).translate(x, 5.51 - 0.4 * i, -0.2), hex))
    })
  }
  return mergeGeometries(parts)
}

export function bench() {
  const slats = [0, 1, 2].map(i => box(0xa3754d, 0, 0.47, -0.2 + i * 0.2, 2.5, 0.09, 0.17))
  return mergeGeometries([
    ...slats,
    box(0x414044, -0.95, 0.22, 0, 0.14, 0.44, 0.52),
    box(0x414044, 0.95, 0.22, 0, 0.14, 0.44, 0.52),
  ])
}

// Shell and trim are instanced separately so paint can vary per vehicle.
export function carShell() {
  const body = new RoundedBoxGeometry(1.86, 0.69, 4.32, 1, 0.18).translate(0, 0.62, 0)
  const roof = new BoxGeometry(1.54, 0.1, 1.79).translate(0, 1.47, -0.18)
  const pillar = new BoxGeometry(1.74, 0.55, 0.12).translate(0, 1.17, -0.29)
  return mergeGeometries([body, roof.toNonIndexed(), pillar.toNonIndexed()])
}

export function carTrim() {
  const glass = new BoxGeometry(1.77, 0.63, 2.97)
  const { position } = glass.attributes
  for (let i = 0; i < position.count; i++) {
    if (position.getY(i) > 0) {
      position.setX(i, position.getX(i) * 0.84)
      position.setZ(i, position.getZ(i) * 0.58 - 0.18)
    }
  }
  glass.computeVertexNormals()
  const parts = [
    tint(glass.translate(0, 1.14, 0), 0x34454e),
    box(0x21252a, 0, 0.37, 0, 1.73, 0.24, 4.33),
    box(0x292d2f, 0, 0.68, 2.15, 0.91, 0.2, 0.03),
    box(0xe9e7dc, 0, 0.61, -2.165, 0.49, 0.17, 0.04),
    box(0xe9e7dc, 0, 0.47, 2.18, 0.49, 0.15, 0.04),
  ]
  for (const s of [-1, 1]) {
    parts.push(
      box(0xf1f0df, s * 0.66, 0.72, 2.115, 0.41, 0.17, 0.16),
      box(0xbc392b, s * 0.66, 0.72, -2.115, 0.41, 0.17, 0.16),
      box(0x2b2c2f, s * 0.97, 1, 0.8, 0.21, 0.12, 0.14),
    )
    for (const z of [-1.43, 1.43]) {
      const wheel = new CylinderGeometry(0.35, 0.35, 0.24, 9)
      parts.push(tint(wheel.rotateZ(Math.PI / 2).translate(s * 0.84, 0.35, z), 0x252629))
      parts.push(tint(new CylinderGeometry(0.2, 0.2, 0.02, 9)
        .rotateZ(Math.PI / 2).translate(s * 0.961, 0.35, z), 0xb4b3ac))
    }
  }
  return mergeGeometries(parts)
}
