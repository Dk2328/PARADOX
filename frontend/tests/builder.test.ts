import assert from 'node:assert/strict'
import { test } from 'node:test'
import { constant, editError, examples, sequence, type Expr, type Instruction } from '../src/lab/ast'

test('the six built-in examples survive a JSON round trip', () => {
  assert.equal(examples.length, 6)
  for (const { program } of examples) {
    assert.equal(editError(program), null)
    assert.deepEqual(JSON.parse(JSON.stringify(program)), program)
  }
  const resize = examples[5].program
  assert.equal(resize.op, 'SEQUENCE')
  assert.deepEqual(resize.steps.map(s => s.op), ['SET_WIDTH', 'MOVE'])
  assert.deepEqual(resize.steps[1], { op: 'MOVE', x: { op: 'BUILDING_WIDTH' }, z: constant(0) })
})

test('invalid and unfinished drafts are not eligible for preview or save', () => {
  for (const value of [NaN, Infinity, -Infinity, 1_000_001, -1_000_001]) {
    const program: Instruction = { op: 'MOVE', x: constant(0), z: constant(value) }
    assert.ok(editError(program))
    assert.equal(editError(program, false), null, 'draft remains editable')
  }
  assert.equal(editError({ op: 'MOVE', x: constant(-1e6), z: constant(1e6) }), null)
})

test('instruction budget counts sequences, branches and both alternatives', () => {
  const rotate: Instruction = { op: 'ROTATE', value: constant(1) }
  const rule = (count: number): Instruction => ({
    op: 'IF', condition: { op: 'BUILDING_TYPE_IS', category: 'Commercial' },
    then: sequence(...Array<Instruction>(count).fill(rotate)), otherwise: rotate,
  })
  assert.ok(editError(sequence()))
  assert.equal(editError(rule(61)), null)
  assert.match(editError(rule(62))!, /64/)
})

test('expression depth and total node budgets are independent', () => {
  const add = (left: Expr): Expr => ({ op: 'ADD', left, right: constant(1) })
  let value = constant(0)
  for (let i = 0; i < 14; i++) value = add(value)
  assert.equal(editError({ op: 'SET_HEIGHT', value }), null)
  assert.match(editError({ op: 'SET_HEIGHT', value: add(value) })!, /16/)
  const step: Instruction = { op: 'MOVE', x: add(constant(2)), z: constant(0) }
  const steps = Array<Instruction>(51).fill(step)
  assert.equal(editError(sequence(...steps)), null) // 1 + 51 × 5 = 256
  assert.match(editError(sequence(...steps, step))!, /256/)
})
