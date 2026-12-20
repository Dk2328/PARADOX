export const categories = ['Skyscraper', 'Residential', 'Commercial'] as const
export type Category = typeof categories[number]
export const materials = {Skyscraper:'Glass', Residential:'Masonry', Commercial:'Composite'} as const

export interface Building {
  id: string
  name: string
  category: Category
  material: typeof materials[Category]
  x: number
  z: number
  width: number
  depth: number
  height: number
  rotation: number
  color: string
}

export const limits = {
  x: [-230, 230],
  z: [-230, 230],
  width: [6, 60],
  depth: [6, 60],
  height: [4, 180],
  rotation: [-360, 360],
} as const

export type Axis = keyof typeof limits
export const clamp = (key: Axis, n: number) =>
  Math.min(limits[key][1], Math.max(limits[key][0], Math.round(n * 10) / 10))

export interface Action {
  id: string
  buildingId: string
  type: 'create' | 'duplicate' | 'delete' | 'update' | 'undo' | 'redo' | 'program'
  category: 'lifecycle' | 'appearance' | 'transform' | 'mixed' | 'program' | 'history'
  groupId: string | null
  differences: Partial<Record<Axis,number>>
  ratios: Partial<Record<Axis,number>>
  before: Building | null
  after: Building | null
  timestamp: string
  changedProperties: Exclude<keyof Building, 'id'>[]
}

export interface Scene {
  buildings: Building[]
  demonstrations: Action[]
  revision: number
}

export interface Change { before: Building, after: Building }

export const cameras = ['Perspective', 'Isometric', "Bird’s-eye", 'Street level'] as const
export type CameraPreset = typeof cameras[number]
export type Mode = 'select' | 'translate' | 'rotate' | 'scale'
export type Quality = 'Economy' | 'Balanced' | 'High'
