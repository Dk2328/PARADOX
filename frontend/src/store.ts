import { create } from 'zustand'
import { api } from './api'
import type { Seed } from './composition/client'
import { apply, record, replay, type Timeline } from './recorder'
import { clamp, limits, materials, type Change, type Action, type Axis, type Building, type CameraPreset, type Mode, type Quality, type Scene } from './model'

interface Editor extends Scene, Timeline {
  loaded: boolean
  busy: 'Loading' | 'Saving' | 'Resetting' | 'Applying' | null
  ghosts: (Change & {origin?:Building})[]
  animation: Change[] | null
  labOpen: boolean
  studioOpen: boolean
  compositionOpen: boolean
  paradoxOpen: boolean
  toggleParadox: () => void
  compositionSeed: Seed | null
  toggleComposition: (seed?:Seed) => void
  toggleStudio: () => void
  toggleLab: () => void
  acceptProgram: (scene:Scene, changes:Change[]) => void
  savedCount: number
  error: string
  notice: string
  selected: string | null
  mode: Mode
  placing: { kind: 'create' | 'duplicate', template: Building } | null
  original: Building | null
  view: { preset: CameraPreset, focus?: Building }
  quality: Quality
  init: (reset?: boolean) => Promise<void>
  save: () => Promise<void>
  select: (id: string | null) => void
  tool: (mode: Mode) => void
  camera: (preset?: CameraPreset, focus?: Building) => void
  preview: (patch: Partial<Omit<Building,'id'>>) => void
  commit: () => void
  cancel: () => void
  remove: () => void
  startPlacement: (duplicate?: boolean) => void
  place: (x: number, z: number) => void
  step: (direction: 'undo' | 'redo') => void
}

export const selectedBuilding = (s: Editor) => s.buildings.find(b => b.id === s.selected)
export const dirty = (s: Editor) => s.demonstrations.length !== s.savedCount || !!s.original

export const useEditor = create<Editor>((set, get) => {
  function append(action: Action | null) {
    if (!action) { set({original:null}); return }
    const { buildings, demonstrations, past } = get()
    set({
      past: [...past, action], future: [], original: null, placing: null, notice: '',
      ghosts:[], animation:null,
      demonstrations: [...demonstrations, action],
      buildings: apply(buildings, action.buildingId, action.after),
      selected: action.after?.id ?? null,
      mode: action.after ? get().mode : 'select',
    })
  }

  return {
    buildings: [], demonstrations: [], past: [], future: [], revision: 0,
    ghosts:[], animation:null, labOpen:false, studioOpen:false, compositionOpen:false, compositionSeed:null, paradoxOpen:false,
    loaded: false, busy: null, savedCount: 0, error: '', notice: '',
    selected: null, mode: 'select', placing: null, original: null,
    view: {preset:'Perspective'}, quality: 'Balanced',
    toggleLab() {
      get().tool('select')
      set({labOpen:!get().labOpen, studioOpen:false, compositionOpen:false, compositionSeed:null, paradoxOpen:false, ghosts:[]})
    },
    toggleStudio() {
      get().tool('select')
      set({studioOpen:!get().studioOpen, labOpen:false, compositionOpen:false, compositionSeed:null, paradoxOpen:false, ghosts:[]})
    },
    toggleComposition(seed) {
      get().tool('select')
      set({compositionOpen:!!seed || !get().compositionOpen, compositionSeed:seed??null, labOpen:false, studioOpen:false, paradoxOpen:false, ghosts:[]})
    },
    toggleParadox() {
      get().tool('select')
      set({paradoxOpen:!get().paradoxOpen, compositionOpen:false, compositionSeed:null, labOpen:false, studioOpen:false, ghosts:[]})
    },
    async init(reset = false) {
      if (get().busy) return
      set({busy:reset ? 'Resetting' : 'Loading', error:'', notice:''})
      try {
        const scene = reset ? await api.reset(get().revision) : await api.load()
        set({
          ...scene, ...replay(scene.demonstrations), savedCount:scene.demonstrations.length,
          loaded:true, busy:null, placing:null, original:null, mode:'select', ghosts:[], animation:null,
          selected:scene.buildings[0]?.id ?? null, view:{preset:'Perspective'},
          notice:reset ? 'Default district restored' : '',
        })
      } catch (err) { set({busy:null, error:(err as Error).message}) }
    },
    async save() {
      if (get().busy || !get().loaded) return
      get().commit()
      const {buildings, demonstrations, revision} = get()
      set({busy:'Saving', error:'', notice:''})
      try {
        const scene = await api.save({ buildings, demonstrations, revision })
        // Edits made while saving stay in memory and remain marked as unsaved.
        set({revision:scene.revision, savedCount:demonstrations.length, busy:null,
          notice:get().demonstrations===demonstrations && !get().original ? 'Scene saved locally' : 'Earlier edits saved. New changes pending.'})
      } catch (err) { set({busy:null, error:(err as Error).message}) }
    },
    select(id) {
      get().commit()
      set({ selected:id, placing:null, ...(!id && {mode:'select' as const}) })
    },
    acceptProgram(scene,changes) {
      // Keep unchanged object identities for the renderer's per-building cache.
      const changed = new Map(changes.map(c=>[c.after.id,c.after]))
      set({...scene, ...replay(scene.demonstrations), savedCount:scene.demonstrations.length,
        buildings:get().buildings.map(b=>changed.get(b.id) ?? b),
        ghosts:[], animation:changes, mode:'select', original:null, placing:null, busy:null, error:'',
        notice:'Applied and saved · '+changes.length+' building'+(changes.length===1?'':'s')})
    },
    tool(mode) {
      get().commit()
      set({mode, placing:null})
    },
    camera(preset = 'Perspective', focus) { set({view:{preset,focus}}) },
    preview(patch) {
      const current = selectedBuilding(get())
      if (!current) return
      const next = {...current, ...patch}
      if (patch.category) next.material = materials[patch.category]
      for (const k of Object.keys(limits) as Axis[]) {
        if (patch[k] !== undefined) next[k] = Number.isFinite(next[k]) ? clamp(k, next[k]) : current[k]
      }
      if (Object.keys(patch).every(key => next[key as keyof Building] === current[key as keyof Building])) return
      set({ original:get().original ?? current, buildings:apply(get().buildings,current.id,next), ghosts:[], animation:null })
    },
    commit() {
      const {original} = get()
      if (original) append(record('update', original, selectedBuilding(get())!))
    },
    cancel() {
      const {original, buildings} = get()
      set({
        original:null, placing:null, mode:'select',
        buildings:original ? apply(buildings,original.id,original) : buildings,
      })
    },
    remove() {
      get().commit()
      const current = selectedBuilding(get())
      if (current) append(record('delete', current, null))
    },
    startPlacement(duplicate = false) {
      get().commit()
      const current = selectedBuilding(get())
      if (duplicate && !current) return
      const id = 'BLD-' + crypto.randomUUID().slice(0,8).toUpperCase()
      const template: Building = duplicate && current
        ? {...current, id, name:current.name.slice(0,115) + ' copy'}
        : {id, name:'New building', category:'Commercial', material:materials.Commercial, x:0, z:0, height:24, width:18, depth:18, color:'#a1aab0', rotation:0}
      set({placing:{kind:duplicate?'duplicate':'create', template}, mode:'select'})
    },
    place(x,z) {
      const {placing} = get()
      if (!placing) return
      append(record(placing.kind, null, {...placing.template, x:clamp('x',x), z:clamp('z',z)}))
    },
    step(direction) {
      get().commit()
      const undo = direction === 'undo'
      const {buildings, demonstrations, past, future, selected} = get()
      const stack = undo ? past : future
      const target = stack.at(-1)
      if (!target) return
      // The API emits one action per changed building. Navigate a program as
      // one unit while keeping an exact, replayable per-building history.
      let start = stack.length-1
      while (target.groupId && start>0 && stack[start-1].groupId===target.groupId) start--
      const edits = stack.slice(start).reverse()
      const actions = edits.map(a=>record(direction,undo?a.after:a.before,undo?a.before:a.after,a.groupId)!)
      const first = actions[0]
      const changes = target.groupId ? actions.map(a=>({before:a.before!,after:a.after!})) : null
      const byId = new Map(changes?.map(c=>[c.after.id,c.after]))
      set({
        buildings: changes ? buildings.map(b=>byId.get(b.id) ?? b) : apply(buildings,first.buildingId,first.after),
        demonstrations:[...demonstrations,...actions], ghosts:[], animation:changes,
        past: undo ? past.slice(0,start) : [...past,...edits],
        future: undo ? [...future,...edits] : future.slice(0,start),
        selected:changes ? selected : first.after?.id ?? null, placing:null, notice:'',
        mode:first.after ? get().mode : 'select',
      })
    },
  }
})
