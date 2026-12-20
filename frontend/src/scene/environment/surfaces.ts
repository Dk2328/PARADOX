import { CanvasTexture, RepeatWrapping, SRGBColorSpace } from 'three'

export function sequence(seed: number) {
  return () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0
    return seed / 4294967296
  }
}

// All the maps below are generated locally. Draw in metres, with the origin
// at the centre of the tile, so geometry can use the same coordinates.
function paint(size: number, metres: number, draw: (ctx: CanvasRenderingContext2D) => void) {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = size
  const ctx = canvas.getContext('2d')!
  ctx.translate(size / 2, size / 2)
  ctx.scale(size / metres, size / metres)
  draw(ctx)
  const map = new CanvasTexture(canvas)
  map.colorSpace = SRGBColorSpace
  map.anisotropy = 8
  return map
}

// Layer low-frequency stains and a fine grain. Let the browser interpolate
// small noise tiles instead of running a noise function on millions of pixels.
function grain(ctx: CanvasRenderingContext2D, strength: number) {
  const random = sequence(42)
  const tile = document.createElement('canvas')
  const noise = tile.getContext('2d')!
  ctx.save()
  ctx.resetTransform()
  ctx.globalCompositeOperation = 'soft-light'
  for (const size of [16, 128, ctx.canvas.width]) {
    tile.width = tile.height = size
    const pixels = noise.createImageData(size, size)
    for (let i = 0; i < pixels.data.length; i += 4) {
      const value = Math.floor(random() * 256)
      pixels.data[i] = pixels.data[i + 1] = pixels.data[i + 2] = value
      pixels.data[i + 3] = 255
    }
    noise.putImageData(pixels, 0, 0)
    ctx.globalAlpha = size === ctx.canvas.width ? strength : strength * 0.45
    ctx.drawImage(tile, 0, 0, ctx.canvas.width, ctx.canvas.height)
  }
  ctx.restore()
}

function fourSides(ctx: CanvasRenderingContext2D, draw: () => void) {
  ctx.save()
  for (let i = 0; i < 4; i++) {
    draw()
    ctx.rotate(Math.PI / 2)
  }
  ctx.restore()
}

export function roadMap() {
  const map = paint(2048, 82, ctx => {
    ctx.fillStyle = '#494a4c'
    ctx.fillRect(-41, -41, 82, 82)
    fourSides(ctx, () => {
      const edge = ctx.createLinearGradient(33.8, 0, 35, 0)
      edge.addColorStop(0, '#111518')
      edge.addColorStop(1, '#383e4000')
      ctx.fillStyle = edge
      ctx.fillRect(33.8, -31, 1.2, 62)
      for (const x of [35.25, 36.85, 38.6, 40.15]) {
        const tire = ctx.createLinearGradient(x - 0.5, 0, x + 0.5, 0)
        tire.addColorStop(0, '#23232600')
        tire.addColorStop(0.5, '#15171a35')
        tire.addColorStop(1, '#23232600')
        ctx.fillStyle = tire
        ctx.fillRect(x - 0.5, -41, 1, 82)
      }

      ctx.fillStyle = '#d6ae62'
      ctx.fillRect(40.78, -26, 0.13, 52)
      ctx.fillStyle = '#d1d0c8'
      ctx.fillRect(34.39, -25.9, 0.11, 51.8)
      for (let z = -25; z < 25; z += 6) ctx.fillRect(37.58, z, 0.15, 2.35)
      ctx.fillRect(34.4, 25.55, 6.17, 0.35)
      for (const side of [-1, 1]) {
        for (let x = 34.36; x < 40.9; x += 0.97) {
          ctx.fillRect(x, side * 28.65 - 1.5, 0.51, 3)
        }
      }
      for (const x of [36, 39.28]) {
        ctx.fillRect(x - 0.12, 17, 0.24, 2.8)
        ctx.beginPath()
        ctx.moveTo(x - 0.65, 19.6)
        ctx.lineTo(x + 0.65, 19.6)
        ctx.lineTo(x, 21.25)
        ctx.fill()
      }
      for (const z of [-23, -1, 21]) {
        ctx.fillStyle = '#303234'
        ctx.fillRect(34, z, 0.36, 0.8)
        ctx.fillStyle = '#686a6c'
        for (let i = 0; i < 7; i++) ctx.fillRect(34.01, z + i / 9, 0.32, 0.04)
      }
    })
    grain(ctx, 0.27)
  })
  map.wrapS = map.wrapT = RepeatWrapping
  // Centre the repeated tile on the origin. Continue it under the quay.
  const repeats = 428 / 82
  map.repeat.set(repeats, repeats)
  map.offset.setScalar((1 - repeats) / 2)
  return map
}

export function pavementMap() {
  return paint(1024, 68, ctx => {
    const random = sequence(73)
    ctx.fillStyle = '#999992'
    ctx.fillRect(-34, -34, 68, 68)
    for (let x = -34; x < 34; x++) {
      for (let z = -34; z < 34; z += 2) {
        const v = 173 + Math.floor(random() * 14)
        ctx.fillStyle = 'rgb(' + v + ',' + (v - 3) + ',' + (v - 10) + ')'
        ctx.fillRect(x, z, 0.965, 1.96)
      }
    }
    for (const [width, color] of [[1.3, '#84857f'], [1, '#c8c6bc']] as const) {
      ctx.lineWidth = width
      ctx.strokeStyle = color
      ctx.beginPath()
      ctx.roundRect(-34, -34, 68, 68, 3)
      ctx.stroke()
    }
    grain(ctx, 0.19)
  })
}

export function parkMap() {
  return paint(1024, 60, ctx => {
    ctx.fillStyle = '#80965b'
    ctx.fillRect(-30, -30, 60, 60)
    ctx.lineCap = 'round'
    ctx.strokeStyle = '#d4c9b1'
    ctx.lineWidth = 2.7
    ctx.beginPath()
    ctx.roundRect(-23, -23, 46, 46, 8)
    ctx.stroke()
    // A pair of diagonal alleys and broad steps around the reflecting pool.
    fourSides(ctx, () => {
      ctx.beginPath()
      ctx.moveTo(30, 30)
      ctx.lineTo(0, 0)
      ctx.moveTo(0, 30)
      ctx.lineTo(0, 0)
      ctx.stroke()
    })
    ctx.fillStyle = '#c5beae'
    ctx.fillRect(-11, -9, 22, 18)
    grain(ctx, 0.46)
  })
}

export function lotMap() {
  return paint(1024, 60, ctx => {
    ctx.fillStyle = '#606266'
    ctx.fillRect(-30, -30, 60, 60)
    for (const z of [-20, 0, 20]) {
      ctx.fillStyle = '#dfded2'
      for (const side of [-1, 1]) {
        for (let x = -21; x <= 21; x += 3) ctx.fillRect(x, z + side, 0.12, 5.2 * side)
      }
      ctx.fillStyle = '#c7c4b8'
      ctx.fillRect(-21, z - 1, 42, 2)
      ctx.fillStyle = '#839658'
      ctx.fillRect(-20.8, z - 0.8, 41.6, 1.6)
    }
    grain(ctx, 0.23)
  })
}

export function shadowMap() {
  return paint(64, 2, ctx => {
    const gradient = ctx.createRadialGradient(0, 0, 0, 0, 0, 1)
    gradient.addColorStop(0, '#171914b8')
    gradient.addColorStop(0.38, '#1719145a')
    gradient.addColorStop(1, '#17191400')
    ctx.fillStyle = gradient
    ctx.fillRect(-1, -1, 2, 2)
  })
}

export function waterMap() {
  const map = paint(512, 1, ctx => {
    const random = sequence(11)
    ctx.fillStyle = '#497884'
    ctx.fillRect(-0.5, -0.5, 1, 1)
    ctx.fillStyle = '#9dc6ce2a'
    for (let i = 0; i < 5400; i++) {
      ctx.fillRect(random() - 0.52, random() - 0.5, 0.05 * random(), 0.003)
    }
    grain(ctx, 0.16)
  })
  map.wrapS = map.wrapT = RepeatWrapping
  map.repeat.set(40, 40)
  return map
}

// A cut-out spray of leaves is shared by all of the tree branches.
export function leafMap() {
  return paint(256, 2, ctx => {
    const random = sequence(78)
    // Tint the transparent fringe. Otherwise mipmaps on distant trees
    // average leaf colours with black and create a dark, jagged outline.
    ctx.fillStyle = 'rgba(193,193,193,0.04)'
    ctx.fillRect(-1, -1, 2, 2)
    for (let i = 0; i < 80; i++) {
      const a = random() * Math.PI * 2
      const r = Math.sqrt(random()) * 0.83
      const x = Math.cos(a) * r
      const z = Math.sin(a) * r
      for (let j = 0; j < 14; j++) {
        const shade = Math.round(130 + random() * 125)
        ctx.fillStyle = 'rgb(' + shade + ',' + shade + ',' + shade + ')'
        ctx.beginPath()
        ctx.ellipse(
          x + random() * 0.27 - 0.135, z + random() * 0.27 - 0.135,
          0.022 + random() * 0.037, 0.028, Math.PI * random(), 0, Math.PI * 2,
        )
        ctx.fill()
      }
    }
  })
}
