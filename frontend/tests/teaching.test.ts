import assert from 'node:assert/strict'
import { beforeEach, test } from 'node:test'
import type { Building } from '../src/model'
import { useEditor } from '../src/store'
import { clearSession, maxEvidence, selectEvidence, unsupported, useTeaching } from '../src/intelligence/session'

const tower:Building = {
  id:'T', name:'Tower', category:'Skyscraper', material:'Glass', height:20,
  width:18, depth:19, x:0, z:0, rotation:0, color:'#556677',
}
const editor = useEditor.getState
const session = useTeaching.getState
const start = ()=>useTeaching.setState({id:'session',active:true})
function change(patch:Partial<Building>) {
  editor().preview(patch)
  editor().commit()
  return editor().demonstrations.at(-1)!
}

beforeEach(()=>{
  clearSession()
  useEditor.setState({...useEditor.getInitialState(),loaded:true,buildings:[tower],selected:tower.id},true)
  editor().toggleStudio()
})

test('teaching records completed manual changes and keeps history separate',()=>{
  const unrelated = change({width:20})
  start()
  editor().preview({height:22})
  assert.deepEqual(session().marked,[])
  editor().cancel()
  editor().preview({height:32})
  const demo = change({height:40})
  assert.equal(demo.before!.height,20)
  editor().step('undo')
  editor().step('redo')
  assert.deepEqual(session().captured,[demo.id])
  assert.deepEqual(session().selected,[demo.id])
  const log = editor().demonstrations
  selectEvidence([unrelated.id])
  assert.deepEqual(session().marked,[unrelated.id])
  clearSession()
  assert.equal(session().active,false)
  assert.equal(editor().demonstrations,log)
  assert.equal(log.length,4)
})

test('changing workspaces stops teaching and keeps the prior evidence selectable',()=>{
  start()
  const demo = change({rotation:45})
  editor().toggleLab()
  assert.equal(session().active,false)
  assert.equal(editor().studioOpen,false)
  assert.deepEqual(session().marked,[])
  change({height:50})
  editor().toggleStudio()
  assert.equal(editor().labOpen,false)
  assert.deepEqual(session().marked,[demo.id])
})

test('unsupported or excessive edits remain in the timeline without entering the search',()=>{
  start()
  const paint = change({color:'#aabbcc'})
  const mixed = change({width:26,height:30})
  assert.match(unsupported(paint),/Appearance/)
  assert.match(unsupported(mixed),/dimension/)
  assert.deepEqual(session().selected,[])
  const move = change({x:20,z:-10})
  assert.deepEqual(session().selected,[move.id])
  for(let i=0;i<maxEvidence;i++) change({height:50+i})
  assert.equal(session().selected.length,maxEvidence)
  assert.equal(session().captured.length,maxEvidence+3)
  assert.equal(editor().demonstrations.length,maxEvidence+3)
})
