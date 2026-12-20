import { Matrix4, Object3D } from 'three'
import { sequence } from './surfaces'

export interface Placement {
  matrix: Matrix4
  color: number
}

const leaves = [0x91a651, 0xa1b861, 0x7f9f5a, 0x84a674, 0x728e45, 0xb2bc6d]
const paints = [0xe5e8ea, 0x536477, 0xb0b6b8, 0x34414c, 0xfaf8ee, 0x852d22, 0xd5a64e, 0x282b31]
const parks = new Set(['0,82', '-82,-82', '164,0'])
const lots = new Set(['82,-82', '-164,82', '82,164'])

export function layout() {
  const random = sequence(125)
  const pick = (colors: number[]) => colors[Math.floor(random() * colors.length)]
  const dummy = new Object3D()
  const blocks: Placement[] = []
  const lawns: Placement[] = []
  const parking: Placement[] = []
  const trees: Placement[] = []
  const cars: Placement[] = []
  const lamps: Placement[] = []
  const signals: Placement[] = []
  const stops: Placement[] = []
  const seats: Placement[] = []
  const details: Placement[] = []
  const occlusion: Placement[] = []
  const pools: Placement[] = []
  const halfPi = Math.PI / 2

  function add(list: Placement[], x: number, y: number, z: number, angle = 0,
               width = 1, height = 1, depth = 1, color = 0xffffff) {
    dummy.position.set(x, y, z)
    dummy.rotation.y = angle
    dummy.scale.set(width, height, depth)
    dummy.updateMatrix()
    list.push({ matrix: dummy.matrix.clone(), color })
  }

  function tree(x: number, z: number, size = 1, y = 0) {
    const s = (0.81 + random() * 0.41) * size
    add(trees, x, y, z, random() * 6, s, s * (0.9 + random() * 0.3), s, pick(leaves))
    add(occlusion, x, y + 0.035, z, 0, 8 * s, 1, 8 * s)
    if (!y) {
      add(details, x, 0.02, z, 0, 1.65, 0.04, 1.65, 0x68655a)
      add(details, x, 0.04, z, 0, 1.46, 0.04, 1.46, 0x786554)
    }
  }

  function car(x: number, y: number, z: number, angle: number) {
    add(cars, x, y, z, angle, 1, 0.94 + random() * 0.21, 0.95 + random() * 0.09, pick(paints))
    add(occlusion, x, y + 0.035, z, angle, 4.5, 1, 8.6)
  }

  function park(x: number, z: number) {
    add(lawns, x, 0.012, z)
    // Stone terraces framing a shallow pool.
    add(details, x, 0.08, z, 0, 18, 0.16, 11, 0xd8cfbd)
    add(details, x, 0.22, z, 0, 17, 0.18, 10, 0xafa897)
    add(details, x, 0.4, z, 0, 16.2, 0.22, 9.2, 0xe3dfd3)
    add(pools, x, 0.545, z, 0, 15.5, 1, 8.5)
    if (x === 0) {
      for (const sign of [-1, 1]) {
        add(details, sign * 2.6, 0.84, z, 0, 4, 0.67, 2.1, 0x92816f)
        for (let i = 0; i < 8; i++) {
          const height = 4.9 - i * 0.4
          add(details, sign * (1 + i * 0.45), 1.12 + height * 0.5, z, sign * 0.42,
            0.14, height, 1.45, 0xa66744)
        }
      }
    }
    for (let side = 0; side < 4; side++) {
      const angle = halfPi * side
      const dx = Math.cos(angle)
      const dz = -Math.sin(angle)
      for (const t of [-18, -11, -5, 5, 11, 18]) {
        const offset = 26.7 + random()
        tree(x + dx * t - dz * offset, z + dz * t + dx * offset, 1.16, 0.012)
      }
      for (const sign of [-1, 1]) {
        for (const [t, r] of [[5, 14], [11, 18], [4, 19]]) {
          tree(x + dx * t * sign - dz * r, z + dz * t * sign + dx * r, 1.04, 0.012)
        }
        const setback = side % 2 ? 10 : 7.7
        add(seats, x + dx * 4 * sign - dz * setback, 0.012, z + dz * 4 * sign + dx * setback, angle)
      }
    }
  }

  function carPark(x: number, z: number) {
    add(parking, x, 0.012, z)
    for (const row of [-20, 0, 20]) {
      for (let i = -19; i < 20; i += 9.5) tree(x + i, z + row, 0.83, 0.012)
      for (let i = -19.5; i < 21; i += 3) {
        for (const sign of [-1, 1]) {
          if (random() < 0.34) car(x + i, 0.012, z + row + 3.6 * sign, random() < 0.5 ? 0 : Math.PI)
        }
      }
    }
  }

  const centers = [-164, -82, 0, 82, 164]
  for (const x of centers) {
    for (const z of centers) {
      add(blocks, x, 0, z)
      const key = [x, z].join(',')
      if (parks.has(key)) park(x, z)
      if (lots.has(key)) carPark(x, z)
      for (const s of [-1, 1]) {
        for (const offset of [-25, 0, 25]) {
          if (offset === s * 25) {
            add(signals, x + s * 33, 0, z + s * 27.35, s === 1 ? 0 : Math.PI)
          } else add(lamps, x + s * 33, 0, z + offset, s * halfPi)
          if (offset === -s * 25) {
            add(stops, x - s * 27.35, 0, z + s * 33, -s * halfPi)
          } else add(lamps, x + offset, 0, z + s * 33, s === 1 ? 0 : Math.PI)
        }
        if (parks.has(key)) continue
        for (const t of [-20, -9, 9, 20]) {
          tree(x + s * 31.6, z + t, 0.9)
          tree(x + t, z + s * 31.6, 0.9)
        }
      }
    }
  }
  car(36, -0.15, -8, 0)
  car(46, -0.15, 8, Math.PI)

  // Leave the centre of the approach to the street camera clear.
  for (let road = -205; road <= 205; road += 82) {
    for (const z of centers) {
      for (const lane of [-5, -1.75, 1.75, 5]) {
        const flow = lane < 0 ? 0 : Math.PI
        if (random() < 0.43 && !(road === 41 && z === 0)) {
          car(road + lane, -0.15, z + random() * 43 - 21.5, flow)
        }
        if (random() < 0.43) car(z + random() * 43 - 21.5, -0.15, road + lane, flow - halfPi)
      }
    }
  }

  // Waterfront promenade and quay walls. The island ends outside the
  // editable region, keeping the outer lots accessible in every view.
  for (let i = 0; i < 4; i++) {
    const angle = i * halfPi
    const dx = Math.cos(angle)
    const dz = -Math.sin(angle)
    const edge = (t: number, y: number, r: number, w: number, h: number, d: number, color: number) =>
      add(details, dx * t - dz * r, y, dz * t + dx * r, angle, w, h, d, color)
    edge(-10, -1.5, 222, 444, 3, 20, 0xbcb8ac)
    edge(-10, 0.04, 221, 424, 0.1, 7, 0x859462)
    edge(0, 0.16, 231.4, 461, 0.32, 1, 0x858788)
    edge(0, 1, 231.4, 462, 0.07, 0.09, 0x4a4f50)
    for (let t = -230; t <= 230; t += 5) {
      edge(t, 0.64, 231.4, 0.1, 0.74, 0.1, 0x4a4f50)
    }
    for (let t = -212; t < 212; t += 12) {
      tree(dx * t - dz * 221, dz * t + dx * 221, 1.21, 0.09)
    }
  }
  return { blocks, lawns, parking, trees, cars, lamps, seats, details, occlusion, pools, signals, stops }
}
