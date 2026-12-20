import assert from 'node:assert/strict'
import { test } from 'node:test'
import { categories, type Building } from '../src/model'
import { buildingParts } from '../src/scene/architecture/building'

const tower: Building = {
  id: 'BLD-001', name: 'Meridian Tower', category: 'Skyscraper', material:'Glass',
  x: 16, z: 16, height: 80, width: 25, depth: 22, rotation: 0, color: '#537889',
}

test('copies and transforms preserve the local architectural model', () => {
  const expected = buildingParts(tower)
  const moved = { ...tower, x: -83.5, z: 100, rotation: 137 }
  assert.deepEqual(buildingParts(moved), expected)
  assert.deepEqual(buildingParts({ ...moved, id: 'BLD-002', name: tower.name + ' copy' }), expected)
  assert.notDeepEqual(buildingParts({ ...tower, category: 'Residential' }), expected)
  assert.notDeepEqual(buildingParts({ ...tower, color: '#ffaa44' }), expected)
})

test('all four styles stay inside the editable bounds across size and category changes', () => {
  const epsilon = 1e-7
  // Include the smallest lots, balcony threshold, setback cases and full range.
  const lots = [[6, 6], [6, 60], [60, 6], [9, 9], [10, 10], [12, 12], [25, 22], [60, 60]]
  for (const category of categories) {
    for (const suffix of ['Tower', 'Spire', 'Point', 'Heights']) {
      const name = 'Meridian ' + suffix
      for (const [width, depth] of lots) {
        for (const height of [4, 6.9, 7, 12, 35, 50, 65, 73, 80, 180]) {
          const model = buildingParts({ ...tower, name, category, width, depth, height })
          let top = 0
          for (const part of model) {
            assert.ok(part.width > 0 && part.height > 0 && part.depth > 0)
            assert.ok(Math.abs(part.x) + part.width / 2 <= width / 2 + epsilon)
            assert.ok(Math.abs(part.z) + part.depth / 2 <= depth / 2 + epsilon)
            assert.ok(part.y - part.height / 2 >= -epsilon)
            top = Math.max(top, part.y + part.height / 2)
          }
          assert.ok(Math.abs(top - height) < epsilon)
        }
      }
    }
  }
})
