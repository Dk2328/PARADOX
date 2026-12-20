import { limits, type Action, type Axis, type Building } from './model'

export function record(
  type: Action['type'], before: Building | null, after: Building | null, groupId:string|null = null
): Action | null {
  const subject = after ?? before
  if (!subject) return null
  const keys = Object.keys(subject) as (keyof Building)[]
  const changedProperties = keys.filter((key): key is Exclude<keyof Building, 'id'> =>
    key !== 'id' && before?.[key] !== after?.[key])
  if (!changedProperties.length) return null
  const differences:Action['differences'] = {}
  const ratios:Action['ratios'] = {}
  const numeric = changedProperties.filter((key):key is Axis=>key in limits)
  if (before && after) for (const key of numeric) {
    differences[key] = after[key] - before[key]
    const ratio = after[key] / before[key]
    if (before[key] !== 0 && Number.isFinite(ratio)) ratios[key] = ratio
  }
  const category = type==='program' ? 'program' : ['undo','redo'].includes(type) ? 'history'
    : !before || !after ? 'lifecycle' : !numeric.length ? 'appearance'
    : numeric.length === changedProperties.length ? 'transform' : 'mixed'
  return {
    differences, ratios, category, groupId,
    id: crypto.randomUUID(), buildingId: subject.id, type,
    timestamp: new Date().toISOString(), before, after, changedProperties,
  }
}

export function apply(buildings: Building[], id: string, next: Building | null) {
  if (!next) return buildings.filter(b => b.id !== id)
  if (!buildings.some(b => b.id === id)) return [...buildings, next]
  return buildings.map(b => b.id === id ? next : b)
}

// Navigation through the edit history is itself observable. Keep it in the log
// but only move original edits between the two stacks.
export interface Timeline { past: Action[], future: Action[] }

export function replay(demonstrations: Action[]): Timeline {
  const past: Action[] = []
  const future: Action[] = []
  for (const action of demonstrations) {
    if (action.type === 'undo') {
      const last = past.pop()
      if (last) future.push(last)
    } else if (action.type === 'redo') {
      const next = future.pop()
      if (next) past.push(next)
    } else {
      past.push(action)
      future.length = 0
    }
  }
  return { past, future }
}
