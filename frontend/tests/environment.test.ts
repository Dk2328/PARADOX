import assert from 'node:assert/strict'
import { test } from 'node:test'
import { layout, type Placement } from '../src/scene/environment/layout'
import { carShell, carTrim, cityBlock, crown, signal, trunk } from '../src/scene/environment/models'

function center({ matrix }: Placement) {
  return [matrix.elements[12], matrix.elements[14]].join(',')
}

test('seeded streets reserve six distinct blocks for parks and parking', () => {
  const city = layout()
  assert.deepEqual(city, layout())
  const blocks = new Set(city.blocks.map(center))
  assert.equal(blocks.size, 25)
  const reserved = [...city.lawns, ...city.parking].map(center)
  assert.equal(new Set(reserved).size, 6)
  for (const key of reserved) assert.ok(blocks.has(key))
  assert.deepEqual(city.pools.map(center), city.lawns.map(center))
  for (const batch of Object.values(city)) {
    assert.ok(batch.length > 0)
    for (const { matrix } of batch) assert.ok(matrix.elements.every(Number.isFinite))
  }
})

test('street models produce valid geometry and the sidewalk meets building bases', () => {
  const block = cityBlock()
  block.computeBoundingBox()
  assert.ok(Math.abs(block.boundingBox!.max.y) < 1e-6)
  for (const mesh of [block, carShell(), carTrim(), crown(), trunk(), signal(true)]) {
    mesh.computeBoundingSphere()
    assert.ok(Number.isFinite(mesh.boundingSphere!.radius))
    assert.ok(mesh.boundingSphere!.radius > 0)
    assert.equal(mesh.attributes.normal.count, mesh.attributes.position.count)
    assert.equal(mesh.attributes.uv.count, mesh.attributes.position.count)
    mesh.dispose()
  }
})
