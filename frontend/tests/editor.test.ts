import assert from 'node:assert/strict'
import { afterEach, beforeEach, test } from 'node:test'
import type { Building, Scene } from '../src/model'
import { record, replay } from '../src/recorder'
import { dirty, selectedBuilding, useEditor } from '../src/store'

const tower: Building = {
  id: 'BLD-001', name: 'Meridian Tower', category: 'Skyscraper', material:'Glass',
  x: 16, z: 16, height: 80, width: 25, depth: 22, rotation: 0, color: '#537889',
}
const second: Building = { ...tower, id: 'BLD-002', name: 'West House', x: -16 }
const initial: Scene = { revision: 3, buildings: [tower, second], demonstrations: [] }
const state = useEditor.getState
const selected = () => selectedBuilding(state())
const originalFetch = globalThis.fetch

beforeEach(() => {
  useEditor.setState({
    ...useEditor.getInitialState(), ...structuredClone(initial), loaded: true, selected: tower.id,
  }, true)
  globalThis.fetch = async () => { throw new Error('No API running during unit tests') }
})
afterEach(() => { globalThis.fetch = originalFetch })

test('a drag previews every frame but creates one complete demonstration', () => {
  state().preview({ height: 44 })
  assert.equal(selected()?.height, 44)
  assert.equal(dirty(state()), true)
  state().preview({ height: 40, x: 19.88 })
  assert.equal(state().demonstrations.length, 0)
  state().commit()
  state().commit()
  assert.equal(state().demonstrations.length, 1)
  const [action] = state().demonstrations
  assert.equal(action.type, 'update')
  assert.equal(action.buildingId, tower.id)
  assert.ok(action.id)
  assert.equal(new Date(action.timestamp).toISOString(), action.timestamp)
  assert.deepEqual(action.before, tower)
  assert.deepEqual(action.after, { ...tower, height: 40, x: 19.9 })
  assert.deepEqual([...action.changedProperties].sort(), ['height', 'x'])
  assert.deepEqual(state().buildings[1], second)
})

test('cancel, returning to baseline and no-op edits leave no history', () => {
  state().preview({ rotation: 30, depth: 18 })
  state().cancel()
  assert.deepEqual(selected(), tower)
  state().preview({ height: 90 })
  state().preview({ height: tower.height })
  state().commit()
  state().startPlacement()
  state().cancel()
  state().place(10, 10)
  assert.equal(record('update', tower, { ...tower }), null)
  assert.deepEqual(state().buildings, initial.buildings)
  assert.equal(dirty(state()), false)
  assert.equal(state().past.length, 0)
})

test('dimensions, location and orientation are bounded before committing on selection', () => {
  state().preview({ width: -1, depth: 70, height: NaN, x: -260, z: 300, rotation: 380 })
  state().select(second.id)
  assert.deepEqual(state().buildings[0], { ...tower, width: 6, depth: 60, x: -230, z: 230, rotation: 360 })
  assert.deepEqual(selected(), second)
  assert.equal(state().demonstrations[0].buildingId, tower.id)
  state().select(null)
  state().preview({ color: '#cccccc' })
  state().remove()
  assert.equal(state().demonstrations.length, 1)
})

test('create, duplicate and delete record complete snapshots and reversible identities', () => {
  state().startPlacement()
  state().place(240, -100)
  const created = selected()!
  assert.equal(created.x, 230)
  state().startPlacement(true)
  state().place(5, -33)
  const copy = selected()!
  assert.notEqual(created.id, copy.id)
  assert.deepEqual(copy, { ...created, id: copy.id, name: created.name + ' copy', x: 5, z: -33 })
  state().remove()
  const actions = state().demonstrations
  assert.deepEqual(actions.map(a => a.type), ['create', 'duplicate', 'delete'])
  assert.deepEqual(actions.map(a => [a.before, a.after]), [[null, created], [null, copy], [copy, null]])
  for (const a of actions) {
    assert.deepEqual([...a.changedProperties].sort(), Object.keys(tower).filter(k => k !== 'id').sort())
  }
  state().step('undo')
  assert.deepEqual(selected(), copy)
  state().step('undo')
  assert.equal(state().buildings.length, 3)
  state().step('undo')
  assert.deepEqual(state().buildings, initial.buildings)
  state().step('redo')
  assert.deepEqual(selected(), created)
  state().step('redo')
  assert.deepEqual(selected(), copy)
  state().step('redo')
  assert.equal(state().buildings.length, 3)
  assert.equal(new Set(state().demonstrations.map(a => a.id)).size, 9)
})

test('undo and redo are recorded and a fresh edit discards the redo branch', () => {
  state().step('undo')
  state().preview({ color: '#fffefe', category: 'Commercial' })
  state().commit()
  const edited = selected()
  state().step('undo')
  assert.deepEqual(selected(), tower)
  assert.deepEqual(state().demonstrations[1].before, edited)
  state().step('redo')
  assert.deepEqual(selected(), edited)
  state().step('undo')
  state().preview({ width: 30 })
  state().commit()
  state().step('redo')
  const { demonstrations, past, future } = state()
  assert.deepEqual(demonstrations.map(a => a.type), ['update', 'undo', 'redo', 'undo', 'update'])
  assert.deepEqual(selected(), { ...tower, width: 30 })
  assert.deepEqual(future, [])
  assert.deepEqual(replay(demonstrations), { past, future })
})

test('saving commits a pending edit and preserves edits made during the request', async () => {
  let sent: Scene | undefined
  globalThis.fetch = async (url, init) => {
    assert.equal(url, '/api/scene')
    assert.equal(init?.method, 'PUT')
    sent = JSON.parse(String(init.body))
    return Response.json({ ...sent, revision: 4 })
  }
  state().preview({ height: 50 })
  const pending = state().save()
  state().preview({ height: 60 })
  state().commit()
  await pending
  assert.equal(sent?.revision, 3)
  assert.equal(sent?.buildings[0].height, 50)
  assert.equal(sent?.demonstrations.length, 1)
  assert.equal(state().revision, 4)
  assert.equal(state().savedCount, 1)
  assert.equal(selected()?.height, 60)
  assert.equal(dirty(state()), true)
  await state().save()
  assert.equal(sent?.revision, 4)
  assert.equal(sent?.demonstrations.length, 2)
  assert.equal(dirty(state()), false)
})

test('loading reconstructs the redo stack and reset replaces the whole timeline', async () => {
  const changed = { ...tower, width: 32 }
  const update = record('update', tower, changed)!
  const undo = record('undo', changed, tower)!
  globalThis.fetch = async (url, init) => {
    if (url === '/api/scene' && init?.method === 'GET') {
      return Response.json({ ...initial, demonstrations: [update, undo] })
    }
    assert.equal(url, '/api/reset')
    assert.equal(init?.method, 'POST')
    assert.deepEqual(JSON.parse(String(init.body)), { revision: 3 })
    return Response.json({ ...initial, revision: 4 })
  }
  await state().init()
  assert.equal(dirty(state()), false)
  assert.deepEqual(state().future, [update])
  state().step('redo')
  assert.deepEqual(selected(), changed)
  await state().init(true)
  assert.equal(state().revision, 4)
  assert.deepEqual(selected(), tower)
  assert.deepEqual(state().demonstrations, [])
  assert.deepEqual(state().past, [])
  assert.deepEqual(state().future, [])
  assert.equal(dirty(state()), false)
})

test('connection errors, conflicts and malformed replies leave local work intact', async () => {
  state().preview({ height: 91 })
  await state().save()
  assert.match(state().error, /reach the local API/)
  globalThis.fetch = async () => Response.json({}, { status: 409 })
  await state().save()
  assert.match(state().error, /Another session/)
  globalThis.fetch = async () => Response.json({ revision: 4 })
  await state().init()
  assert.match(state().error, /Unexpected scene/)
  assert.equal(state().revision, 3)
  assert.equal(state().busy, null)
  assert.equal(selected()?.height, 91)
  assert.equal(state().demonstrations.length, 1)
  assert.equal(dirty(state()), true)
})

test('gateway errors and startup HTML leave the current city available for retry', async () => {
  for (const status of [502, 200]) {
    globalThis.fetch = async () => new Response('<html>Starting</html>', {status})
    await state().init()
    assert.match(state().error, status === 502 ? /temporarily unavailable.*502/ : /web page instead/)
    assert.equal(state().busy, null)
    assert.equal(state().revision, 3)
    assert.equal(selected()?.height, 80)
  }
  globalThis.fetch = async () => Response.json({detail:'Temporary visitor slots are full.'}, {status:503})
  await state().init()
  assert.match(state().error,/visitor slots are full/)
  globalThis.fetch = async () => Response.json(initial)
  await state().init()
  assert.equal(state().error, '')
  assert.equal(state().loaded, true)
})
