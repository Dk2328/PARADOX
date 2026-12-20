import type { Building } from '../../model'
import { surface } from './facades'

export interface Part {
  x: number
  y: number
  z: number
  width: number
  height: number
  depth: number
  color: string
  bay: number
  floors: number
  finish: number
  seed: number
}

const metal = '#bac3c4'
const charcoal = '#343f45'
const coping = '#d0cec6'
const signs = ['#985748', '#49726d', '#c69754', '#3b5064']

function designSeed(name: string) {
  let seed = 0
  for (const letter of name.replace(/( copy)+$/i, '')) {
    seed = (Math.imul(seed, 31) + letter.charCodeAt(0)) >>> 0
  }
  return seed % 997
}

/**
 * Construct in local metres. The building's full bounding box includes its
 * overhangs, parapets and plant room so edits agree with the selection gizmo.
 */
export function buildingParts(building: Building): Part[] {
  const { width, depth, height, color, category } = building
  const tower = category === 'Skyscraper'
  const home = category === 'Residential'
  const seed = designSeed(building.name)
  const style = ((seed >> 5) ^ (seed >> 6)) & 3
  const trim = tower ? (style === 2 ? charcoal : metal) : (style === 1 ? '#655d53' : coping)
  const parts: Part[] = []

  // y is the base elevation, x and z are the centre of a part.
  function box(x: number, y: number, z: number, w: number, h: number, d: number,
               paint: string, finish: number = surface.solid, floors = 1, bay = 2.1) {
    parts.push({ x, y: y + h / 2, z, width: w, height: h, depth: d,
                 color: paint, finish, floors, bay, seed })
  }
  const sides = [-1, 1]
  const roofHeight = Math.min(height * 0.105, tower ? [4.7, 2.4, 5.7, 3.1][style] : 2.3)
  const roof = height - roofHeight
  const lobby = height < 7 ? roof : Math.min(roof * 0.5, tower ? 5.7 : home ? 3.1 : 4.2)
  const count = Math.round((roof - lobby) / (tower ? 3.8 : home ? 3.15 : 3.85))
  const storey = (roof - lobby) / Math.max(count, 1)

  // Recessed storefront, a projecting entrance canopy, shop signs and piers.
  box(0, 0, 0, width, 0.2, depth, charcoal)
  box(0, 0.2, 0, width - 1.6, lobby - 0.4, depth - 1.6, tower ? color : '#425868', surface.storefront)
  box(0, lobby - 0.25, 0, width, 0.25, depth, height < 7 ? color : trim)
  for (const side of sides) {
    for (const corner of sides) {
      box(side * (width / 2 - 0.68), 0.2, corner * (depth / 2 - 0.68),
          0.65, lobby - 0.45, 0.65, color)
    }
    const z = side * (depth / 2 - 0.5)
    const canopy = Math.min(width * 0.52, 7.5)
    box(0, lobby * 0.75, z, canopy, 0.18, 1, tower ? charcoal : trim)
    box(0, lobby * 0.75 + 0.18, z, canopy * 0.78, 0.27, 0.14,
        home || tower ? color : signs[style])
    box(0, 0.2, z - side * 0.26, Math.min(3, width * 0.43), lobby * 0.75 - 0.2,
        0.19, '#26343c', surface.storefront, 1, 1.6)
    if (!home && depth > 9) {
      const x = side * (width / 2 - 0.5)
      box(x, lobby * 0.69, 0, 1, 0.23, depth * 0.65, tower ? trim : signs[style])
      for (const end of sides) {
        box(x, 0.2, end * depth * 0.27, 0.24, lobby * 0.69 - 0.2, 0.24, trim)
      }
    }
  }

  const balconies = home && depth >= 10 && width >= 10
  let w = width - 0.8
  let d = depth - (balconies ? 2.8 : 0.8)
  let x = 0
  let z = 0
  const tiered = tower && (style === 0 || style === 3) && count >= 8 && Math.min(w, d) > 10
  const upper = Math.floor(count * (style === 0 ? 0.3 : 0.18))
  const levels = tiered ? [count - upper, upper] : [count]
  const finish = tower ? surface.curtain : home ? surface.apartments :
    style % 2 ? surface.offices : surface.ribbon
  const bay = tower ? [1.65, 2.1, 1.4, 1.95][style] : home ? 3.05 : style % 2 ? 3.55 : 1.95
  let base = lobby
  for (const floors of levels) {
    if (!floors) continue
    if (base > lobby) {
      // Pull back the upper floors on one corner to create a sky terrace.
      x = (style === 0 ? -1 : 1) * w * 0.075
      z = -d * 0.05
      w *= 0.79
      d *= 0.84
    }
    const h = floors * storey
    box(x, base, z, w, h, d, color, finish, floors, bay)
    const spacing = tower ? [5, 1, 6, 3][style] : home ? 3 : style === 1 ? 2 : 1
    for (let i = spacing; i < floors; i += spacing) {
      const band = tower && style === 1 ? 0.52 : 0.22
      box(x, base + storey * i - band / 2, z, w + 0.52, band, d + 0.52, trim)
    }
    box(x, base + h - 0.38, z, w + 0.72, 0.38, d + 0.72, trim)

    // Vertical fins and corner piers produce cast shadows at street scale.
    if (tower ? style !== 1 : !home && style % 2) {
      const step = tower ? [4.7, 0, 10, 2.7][style] : style === 1 ? 3.55 : 10
      const across = Math.max(1, Math.round(w / step))
      const along = Math.max(1, Math.round(d / step))
      for (const side of sides) {
        for (let i = 0; i <= across; i++) {
          box(x + (i / across - 0.5) * w, base, z + side * d * 0.5,
              tower ? 0.28 : 0.51, h - 0.38, 0.67, trim)
        }
        for (let i = 1; i < along; i++) {
          box(x + side * w * 0.5, base, z + (i / along - 0.5) * d, 0.67,
              h - 0.38, tower ? 0.28 : 0.51, trim)
        }
      }
    }
    if (balconies) {
      const stacks = w > 15 && style !== 1 ? 2 : 1
      const length = Math.min(7.2, w * (stacks === 2 ? 0.31 : 0.53))
      for (const side of sides) {
        for (let i = 0; i < stacks; i++) {
          const bx = stacks === 2 ? w * (i - 0.5) * 0.54 : 0
          for (let j = 0; j < floors; j++) {
            const by = base + storey * j
            box(bx, by, side * (d / 2 + 0.61), length, 0.17, 1.52, trim)
            box(bx, by + 0.17, side * (d / 2 + 1.26), length, 0.84, 0.11,
                style % 2 ? '#577076' : '#38474d')
            box(bx, by + 1.01, side * (d / 2 + 1.26), length + 0.04, 0.08, 0.14, coping)
          }
        }
      }
    }
    base += h
  }

  // A membrane roof, parapets and a screened mechanical penthouse.
  const rim = Math.min(0.49, roofHeight * 0.66)
  box(x, roof, z, w, 0.04, d, ['#848683', '#76797b', '#969695', '#706c65'][seed % 4],
      surface.membrane, Math.round(d / 3.6), 3.6)
  for (const side of sides) {
    box(x + side * w / 2, roof, z, 0.19, rim, d, trim)
    box(x, roof, z + side * d / 2, w + 0.19, rim, 0.19, trim)
  }
  const cw = w * (tower ? [0.72, 0.44, 0.62, 0.53][style] : style % 2 ? 0.28 : 0.45)
  const cd = d * (tower ? [0.58, 0.38, 0.51, 0.55][style] : style % 2 ? 0.46 : 0.29)
  const cx = x - (tower ? 0 : w * 0.16)
  const cz = z - (tower ? 0 : d * 0.12)
  box(cx, roof + 0.04, cz, cw + 0.31, 0.07, cd + 0.31, charcoal)
  const mast = tower && style === 2 && height >= 65
  const cap = mast ? height - 2.7 : height
  box(cx, roof + 0.11, cz, cw, cap - roof - 0.24, cd, tower ? '#576976' : color,
      tower ? surface.louvre : surface.solid, Math.ceil((cap - roof) * 2.2))
  box(cx, cap - 0.13, cz, cw + 0.28, 0.13, cd + 0.28, tower ? metal : coping)
  if (mast) {
    box(cx, cap, cz, 0.64, 0.47, 0.64, charcoal)
    box(cx, cap + 0.47, cz, 0.16, 2.23, 0.16, metal)
  }

  if (Math.min(w, d) >= 10 && height > 7) {
    // A bank of packaged air handlers with inset grilles.
    const units = Math.min(2 + seed % 3, Math.floor((tower ? w : d) / 5))
    for (let i = 0; i < units; i++) {
      const u = i - (units - 1) / 2
      const ux = x + (tower ? 2.7 * u : 0.29 * w)
      const uz = z + (tower ? 0.385 * d : 2.7 * u)
      const ah = Math.min(0.93, roofHeight * 0.52)
      box(ux, roof + 0.04, uz, 2.32, 0.09, 1.75, '#464c4d')
      box(ux, roof + 0.13, uz, 2.06, ah, 1.48, '#b3b7b1', surface.louvre, 5)
      box(ux, roof + 0.13 + ah, uz, 1.49, 0.035, 0.95, '#525d60')
    }
    if (tower) {
      // Louver surround with structural uprights and a recessed crown.
      for (const side of sides) {
        for (let i = 0; i <= 4; i++) {
          box(cx + (i / 4 - 0.5) * cw, roof + 0.11, cz + side * cd / 2,
              0.18, cap - roof - 0.24, 0.2, trim)
        }
      }
    } else if (seed % 3 !== 0) {
      // Two rows of flush photovoltaic modules on the south roof terrace.
      for (const side of sides) {
        box(x - w * 0.105, roof + 0.05, z + d * (0.29 + 0.07 * side),
            w * 0.48, 0.22, d * 0.12, '#23384b', surface.photovoltaic, 1, 1.12)
      }
    }
  }
  return parts
}
