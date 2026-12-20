import type { Category } from '../model'

export type Property = 'BUILDING_HEIGHT' | 'BUILDING_WIDTH' | 'BUILDING_DEPTH' | 'POSITION_X' | 'POSITION_Z' | 'BUILDING_ROTATION'
export type Arithmetic = 'ADD' | 'SUBTRACT' | 'MULTIPLY' | 'DIVIDE'
export type Comparison = 'GREATER_THAN' | 'LESS_THAN' | 'EQUAL_TO'

export type Expr =
  | { op: 'CONSTANT', value: number }
  | { op: Property }
  | { op: Arithmetic, left: Expr, right: Expr }

export type Predicate =
  | { op: Comparison, left: Expr, right: Expr }
  | { op: 'BUILDING_TYPE_IS', category: Category }
  | { op: 'AND', left: Predicate, right: Predicate }
  | { op: 'OR', left: Predicate, right: Predicate }
  | { op: 'NOT', condition: Predicate }

export type Transform =
  | { op: 'MOVE' | 'SET_POSITION', x: Expr, z: Expr }
  | { op: 'SET_HEIGHT' | 'SET_WIDTH' | 'SET_DEPTH' | 'ROTATE' | 'SCALE', value: Expr }
  | { op: 'SET_COLOR', color: string }

export type Instruction =
  | Transform
  | { op: 'IF', condition: Predicate, then: Instruction, otherwise?: Instruction | null }
  | { op: 'SEQUENCE', steps: Instruction[] }

export const constant = (value: number): Expr => ({ op: 'CONSTANT', value })
export const belowThirty = (): Predicate => ({
  op: 'LESS_THAN', left: { op: 'BUILDING_HEIGHT' }, right: constant(30),
})
export const sequence = (...steps: Instruction[]): Instruction => ({ op: 'SEQUENCE', steps })
const moveOneWidth = (): Transform => ({ op: 'MOVE', x: { op: 'BUILDING_WIDTH' }, z: constant(0) })
const widen = (): Transform => ({
  op: 'SET_WIDTH', value: { op: 'MULTIPLY', left: { op: 'BUILDING_WIDTH' }, right: constant(1.25) },
})

// Hand-authored starting points. Their ASTs use exactly the same editing and
// interpreter paths as a new rule or one retrieved from the saved library.
export const examples: { name: string, program: Instruction }[] = [
  {
    name: 'Double height below 30 m',
    program: {
      op: 'IF', condition: belowThirty(),
      then: sequence({
        op: 'SET_HEIGHT', value: { op: 'MULTIPLY', left: { op: 'BUILDING_HEIGHT' }, right: constant(2) },
      }),
    },
  },
  { name: 'Increase width by 25%', program: sequence(widen()) },
  { name: 'Move by one width', program: sequence(moveOneWidth()) },
  { name: 'Rotate by 45°', program: sequence({ op: 'ROTATE', value: constant(45) }) },
  {
    name: 'Recolour commercial buildings',
    program: {
      op: 'IF', condition: { op: 'BUILDING_TYPE_IS', category: 'Commercial' },
      then: sequence({ op: 'SET_COLOR', color: '#328b97' }),
    },
  },
  { name: 'Resize then move', program: sequence(widen(), moveOneWidth()) },
]

// Block excessive edits in the form. The server independently validates
// every submitted tree, including programs created outside this editor.
export function editError(program: Instruction, checkNumbers = true): string | null {
  let nodes = 0
  let instructions = 0
  let deepest = 0
  let error = ''
  function visit(node: Instruction | Predicate | Expr, depth = 1) {
    nodes++
    deepest = Math.max(deepest, depth)
    const child = (next: Instruction | Predicate | Expr) => visit(next, depth + 1)
    switch (node.op) {
      case 'SEQUENCE':
        instructions++
        if (!node.steps.length) error = 'A sequence needs at least one step.'
        node.steps.forEach(child)
        break
      case 'IF':
        instructions++
        child(node.condition)
        child(node.then)
        if (node.otherwise) child(node.otherwise)
        break
      case 'MOVE': case 'SET_POSITION':
        instructions++
        child(node.x)
        child(node.z)
        break
      case 'SET_WIDTH': case 'SET_DEPTH': case 'SET_HEIGHT': case 'ROTATE': case 'SCALE':
        instructions++
        child(node.value)
        break
      case 'SET_COLOR':
        instructions++
        break
      case 'CONSTANT':
        if (checkNumbers && (!Number.isFinite(node.value) || Math.abs(node.value) > 1_000_000)) {
          error = 'Enter a number from −1,000,000 to 1,000,000.'
        }
        break
      case 'NOT':
        child(node.condition)
        break
      default:
        if ('left' in node) {
          child(node.left)
          child(node.right)
        }
    }
  }
  visit(program)
  if (deepest > 16) return 'Rules can be nested up to 16 levels deep.'
  if (instructions > 64) return 'A rule can contain up to 64 instructions, including branches and sequences.'
  if (nodes > 256) return 'A rule can contain up to 256 total operations, conditions and values.'
  return error || null
}
