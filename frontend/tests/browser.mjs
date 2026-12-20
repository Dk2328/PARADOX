// Real WebGL + FastAPI round trip, with its own ports and disposable database.
import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { mkdtemp, rm } from 'node:fs/promises'
import { createServer } from 'node:net'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { setTimeout as wait } from 'node:timers/promises'
import { chromium } from 'playwright-core'
import { exerciseLaboratory } from './laboratory.mjs'
import { exerciseIntelligence } from './intelligence.mjs'
import { exerciseActive } from './active.mjs'
import { exerciseModelLab } from './ml.mjs'
import { exerciseComposition } from './composition.mjs'
import { exerciseParadox } from './paradox.mjs'
import { exerciseRepair } from './repair.mjs'

const host = '127.0.0.1'
const backend = resolve('../backend')
const python = join(backend,'.venv',process.platform==='win32'?'Scripts/python.exe':'bin/python')
async function freePort() {
  const socket = createServer().listen(0,host)
  await once(socket,'listening')
  const {port} = socket.address()
  await new Promise(done=>socket.close(done))
  return port
}
const dir = await mkdtemp(join(tmpdir(),'paradox-test-'))
const port = await freePort()
const target = 'http://' + host + ':' + port
const api = spawn(python, ['-m','uvicorn','app.main:app','--host',host,'--port',String(port),'--log-level','warning'],{
  cwd:backend,env:{...process.env,PARADOX_DB:join(dir,'test.sqlite3')},stdio:'inherit',windowsHide:true,
})
let browser
try {
  for (let i=0;i<100;i++) {
    if (api.exitCode !== null) throw Error('FastAPI stopped unexpectedly')
    if ((await fetch(target+'/api/health').catch(()=>null))?.ok) break
    await wait(100)
  }
  assert.ok((await fetch(target)).ok,'Build the frontend with npm run build before running this test.')
  browser = await chromium.launch({channel:process.env.BROWSER_CHANNEL || 'chrome',headless:true})
  const page = await browser.newPage({viewport:{width:1440,height:900}})
  page.setDefaultTimeout(6000)
  const errors = []
  page.on('pageerror',e=>errors.push(e.message))
  page.on('console',e=>{
    if(e.type()==='error')errors.push({url:e.location().url,message:e.text()})
  })
  const get = label=>page.getByLabel(label,{exact:true})
  const button = name=>page.getByRole('button',{name,exact:true})
  const buildings = n=>page.locator('.scene-stat').filter({hasText:n+' buildings'}).waitFor()
  const field = async (name,value)=>{
    await get(name).fill(String(value))
    await get(name).press('Enter')
    assert.equal(await get(name).inputValue(),String(value))
  }
  const changeView = async name=>{
    await page.locator('.camera-button').click()
    await page.locator('.popup').getByText(name,{exact:true}).click()
    await wait(1200)
  }
  const drag = async (x,y,dx,dy,button='left')=>{
    await page.mouse.move(x,y)
    await page.mouse.down({button})
    await page.mouse.move(x+dx,y+dy,{steps:12})
    await page.mouse.up({button})
    await wait(180)
  }
  await page.goto(target)
  await buildings(76)
  await page.locator('canvas').waitFor()
  await wait(1000)
  assert.equal(await get('Height').inputValue(),'80')
  assert.deepEqual(errors,[])
  await page.mouse.click(437,391)
  assert.notEqual(await page.locator('.mono').innerText(),'BLD-001')
  await page.mouse.click(555,420)
  assert.equal(await page.locator('.mono').innerText(),'BLD-001')
  console.log('PASS WebGL and picking')
  for (const [key,grip,axis,value] of [
    ['g',[646,442,24,7],'Position X','16'],
    ['r',[567,462,30,-5],'Rotation','0'],
    ['s',[566,346,0,-12],'Height','80'],
  ]) {
    await page.keyboard.press(key)
    await wait(300)
    await drag(...grip)
    assert.notEqual(await get(axis).inputValue(),value,'gizmo '+axis)
    await button('Undo').click()
    assert.equal(await get(axis).inputValue(),value)
  }
  await page.keyboard.press('v')
  assert.equal(await page.locator('.count').innerText(),'6')
  console.log('PASS move, rotation, resize and undo with real pointer events')
  await field('Height',94)
  await button('Undo').click()
  await button('Redo').click()
  assert.equal(await get('Height').inputValue(),'94')
  for (const [k,v] of [['Width',24],['Depth',23],['Rotation',130],['Position X',15],['Position Z',17]]) await field(k,v)
  await get('Category').selectOption('Residential')
  await button('Set colour #b8785e').click()
  await button('Duplicate building').click()
  await page.mouse.click(345,690)
  await buildings(77)
  await button('Delete building').click()
  await buildings(76)
  await get('Add building').click()
  await page.mouse.click(355,680)
  await buildings(77)
  await button('Save').click()
  await page.getByText('Scene saved locally').waitFor()
  const state = await (await fetch(target+'/api/scene')).json()
  const edits = state.demonstrations
  assert.equal(edits.length,19)
  assert.equal(edits[6].before.height,80)
  assert.equal(edits[6].after.height,94)
  assert.deepEqual(edits[6].changedProperties,['height'])
  assert.deepEqual(edits.slice(-3).map(a=>a.type),['duplicate','delete','create'])
  assert.equal(new Set(edits.map(a=>a.id)).size,edits.length)
  await page.reload()
  await buildings(77)
  assert.equal(await get('Height').inputValue(),'94')
  assert.equal(await get('Category').inputValue(),'Residential')
  await page.locator('.expand').click()
  assert.equal(await page.locator('details').count(),19)
  await page.locator('summary').first().click()
  assert.match(await page.locator('pre').first().innerText(),/changedProperties/)
  await page.locator('.expand').click()
  await button('Undo').click()
  await buildings(76)
  await button('Reset scene').click()
  await page.getByRole('dialog').getByText('Reset scene',{exact:true}).click()
  await page.getByText('Default district restored').waitFor()
  assert.equal(await get('Height').inputValue(),'80')
  assert.equal(await page.locator('.count').innerText(),'0')
  console.log('PASS inspector, CRUD, action snapshots, save, reload, history and reset')
  await page.locator('.scene-stat').click()
  await get('Find building').fill('BLD-076')
  await page.locator('.finder button').click()
  assert.equal(await page.locator('.mono').innerText(),'BLD-076')
  await wait(1000)
  for (const preset of ['Bird’s-eye','Street level','Isometric']) await changeView(preset)
  await page.mouse.click(558,458)
  assert.equal(await page.locator('.mono').innerText(),'BLD-001')
  await changeView('Perspective')
  for(const q of ['Economy','High','Balanced']) {
    await button('Graphics quality').click()
    await page.locator('.popup').getByText(q).click()
    await wait(300)
  }
  await page.mouse.dblclick(540,430)
  await wait(1100)
  await button('Reset camera').click()
  await wait(1100)
  await drag(270,500,40,40,'right')
  await page.mouse.wheel(0,-100)
  await wait(800)
  await button('Reset camera').click()
  await wait(1100)
  // Count canvas clears during active orbit. One main framebuffer clear per
  // rendered frame. Exclude offscreen shadow maps and the initial warm-up.
  const renderer = await page.evaluate(()=>{
    const gl=document.querySelector('canvas').getContext('webgl2')
    const ext=gl.getExtension('WEBGL_debug_renderer_info')
    const clear=gl.clear.bind(gl)
    window.framesAt=[]
    gl.clear=mask=>{
      if((mask & gl.COLOR_BUFFER_BIT) && gl.getParameter(gl.FRAMEBUFFER_BINDING)===null)
        window.framesAt.push(performance.now())
      clear(mask)
    }
    return ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):'WebGL2'
  })
  const heading = ()=>page.locator('#compass-needle').getAttribute('style')
  const initial = await heading()
  await page.mouse.move(380,390)
  await page.mouse.down()
  const start = performance.now()
  while (performance.now()-start<3500) {
    await page.mouse.move(380+Math.round(220*Math.sin((performance.now()-start)/680)),390)
    await wait(13)
  }
  await page.mouse.up()
  assert.notEqual(await heading(),initial)
  await wait(1200)
  const timing = await page.evaluate(()=>{
    const t=window.framesAt.filter(ms=>ms-window.framesAt[0]<3400)
    return {frames:t.length,ms:Math.round(t.at(-1)-t[0])}
  })
  assert.ok(timing.frames>4)
  console.log('PASS camera controls.',renderer,timing)
  assert.deepEqual(errors,[])
  await exerciseLaboratory(page,target)
  // This suite deliberately submits one division by zero. Chromium also
  // reports that rejected HTTP response on its error console.
  assert.equal(errors.length,1, JSON.stringify(errors))
  assert.equal(errors[0].url,target+'/api/programs/preview')
  assert.match(errors[0].message,/^Failed to load resource: .*status of 422\b/)
  await exerciseIntelligence({page,target,errors,button,get,field})
  await exerciseActive({page,target,errors,button,get,field})
  await exerciseModelLab({page,target,errors,button,get})
  await exerciseComposition({page,target,errors,button,get})
  await exerciseParadox({page,target,errors,button,get})
  await exerciseRepair({page,target,errors,button,get})
} finally {
  await browser?.close()
  if (api.exitCode===null) {
    const ended=once(api,'exit')
    api.kill()
    await ended
  }
  await rm(dir,{force:true,recursive:true,maxRetries:4})
}
