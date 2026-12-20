// Run after npm run build, from frontend. Only the temporary SQLite project is used.
import assert from 'node:assert/strict'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {mkdtemp, rm, writeFile} from 'node:fs/promises'
import {createServer} from 'node:net'
import {cpus, tmpdir, totalmem, release, platform} from 'node:os'
import {join, resolve} from 'node:path'
import {setTimeout as wait} from 'node:timers/promises'
import {chromium} from 'playwright-core'

const host = '127.0.0.1'
const backend = resolve('../backend')
const python = join(backend,'.venv',process.platform==='win32'?'Scripts/python.exe':'bin/python')
const socket = createServer().listen(0,host)
await once(socket,'listening')
const {port} = socket.address()
await new Promise(done=>socket.close(done))
const dir = await mkdtemp(join(tmpdir(),'paradox-performance-'))
const origin = 'http://'+host+':'+port
const api = spawn(python,['-m','uvicorn','app.main:app','--host',host,'--port',String(port),'--log-level','warning'],{
  cwd:backend,env:{...process.env,PARADOX_DB:join(dir,'benchmark.sqlite3')},stdio:'inherit',windowsHide:true,
})
const round = x => Math.round(x*1000)/1000
const stats = samples => {
  const ordered = [...samples].sort((a,b)=>a-b)
  const percentile = p => round(ordered[Math.ceil(p*ordered.length)-1])
  return {n:samples.length, mean:round(ordered.reduce((a,b)=>a+b,0)/ordered.length),
    median:round((ordered[Math.floor((ordered.length-1)/2)]+ordered[Math.floor(ordered.length/2)])/2),
    p95:percentile(.95),max:percentile(1)}
}
async function read(path) {
  const r = await fetch(origin+'/api/'+path)
  assert.ok(r.ok,path)
  return r.json()
}
async function latency(path) {
  await read(path)
  const ms=[]
  for(let i=0;i<25;i++){
    const t=performance.now()
    await read(path)
    ms.push(round(performance.now()-t))
  }
  return {...stats(ms),samples:ms}
}
let browser
try {
  for(let i=0;i<150;i++){
    if(api.exitCode!==null) throw Error('Benchmark backend stopped')
    if((await fetch(origin+'/api/health').catch(()=>null))?.ok) break
    await wait(100)
  }
  assert.equal(api.exitCode,null)
  assert.ok((await fetch(origin)).ok,'Run npm run build first')
  const scene = await read('scene')
  assert.equal(scene.buildings.length,76)
  const apiMs = {health:await latency('health'),scene:await latency('scene')}
  const viewport = {width:1440,height:900}
  const channel = process.env.BROWSER_CHANNEL || 'chrome'
  browser = await chromium.launch({channel,headless:true})
  const page = await browser.newPage({viewport,deviceScaleFactor:1})
  page.setDefaultTimeout(20000)
  const errors = []
  page.on('pageerror',e=>errors.push(e.message))
  page.on('response',r=>{if(!r.ok() && r.status()>=400) errors.push(r.status()+' '+r.url())})
  const cdp = await page.context().newCDPSession(page)
  const button = name=>page.getByRole('button',{name,exact:true})
  const dialog = page.getByRole('dialog',{name:'Repair Multiverse'})
  const action = name=>dialog.getByRole('button',{name,exact:true})
  const capture = async id=>{
    if(process.argv.includes('--screenshots')) await page.screenshot({path:'../docs/release-'+id+'.png'})
  }
  async function memory() {
    await cdp.send('HeapProfiler.collectGarbage')
    const {usedSize,totalSize,backingStorageSize} = await cdp.send('Runtime.getHeapUsage')
    const {documents,nodes} = await cdp.send('Memory.getDOMCounters')
    return {usedBytes:usedSize,allocatedBytes:totalSize,backingBytes:backingStorageSize,documents,nodes}
  }
  // Count only the leftmost viewport clear of each submitted frame. Exclude
  // render targets, shadow passes and additional scissored reality views.
  await page.addInitScript(()=>{
    const times = new WeakMap()
    const prototype = WebGL2RenderingContext.prototype
    const clear = prototype.clear
    prototype.clear = function(mask){
      if((mask&this.COLOR_BUFFER_BIT) && this.getParameter(this.FRAMEBUFFER_BINDING)===null &&
        (!this.isEnabled(this.SCISSOR_TEST) || this.getParameter(this.SCISSOR_BOX)[0]===0)) {
        const list = times.get(this.canvas) || []
        list.push(performance.now())
        times.set(this.canvas,list)
      }
      return clear.call(this,mask)
    }
    window.sampleFrames = canvas=>times.get(canvas) || []
  })
  await page.goto(origin)
  await page.locator('.scene-stat').filter({hasText:'76 buildings'}).waitFor()
  await page.waitForFunction(()=>window.sampleFrames(document.querySelector('canvas')).length>0)
  const loadMs = await page.evaluate(()=>({
    windowLoad:performance.getEntriesByType('navigation')[0].loadEventEnd,
    firstCanvasClear:window.sampleFrames(document.querySelector('canvas'))[0],
    districtObserved:performance.now(),
  }))
  const city = page.locator('canvas').first()
  const renderer = await city.evaluate(canvas=>{
    const gl=canvas.getContext('webgl2')
    const ext=gl.getExtension('WEBGL_debug_renderer_info')
    return ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):'WebGL2, renderer hidden'
  })
  const system = {os:platform()+' '+release(),cpu:cpus()[0].model,logicalCPUs:cpus().length,
    ramBytes:totalmem(),renderer,node:process.version,channel,browser:browser.version(),headless:true,
    quality:'Balanced',viewport,deviceScaleFactor:1}
  async function record(canvas,exercise) {
    const start = await canvas.evaluate(()=>performance.now())
    await exercise()
    const {stamps,duration} = await canvas.evaluate((el,start)=>({
      stamps:window.sampleFrames(el).filter(t=>t>=start),
      duration:performance.now()-start,
    }),start)
    assert.ok(stamps.length>2,'Expected active WebGL rendering')
    const intervals=stamps.slice(1).map((ms,i)=>ms-stamps[i])
    return {frames:stamps.length,durationMs:round(duration),submittedFps:round(1000*stamps.length/duration),
      frameIntervalsMs:stats(intervals),intervalsMs:intervals.map(round)}
  }
  async function drag(canvas,x,y,distance) {
    await page.mouse.move(x,y)
    await page.mouse.down()
    const result = await record(canvas, async()=>{
      const t=performance.now()
      while(performance.now()-t<3500){
        await page.mouse.move(x+Math.round(distance*Math.sin((performance.now()-t)/680)),y)
        await wait(13)
      }
    })
    await page.mouse.up()
    await wait(800)
    return result
  }
  await wait(1500)
  const heap = {city:await memory()}
  await capture('harbor')
  const heading = ()=>page.locator('#compass-needle').getAttribute('style')
  const initial = await heading()
  const cityOrbit = await drag(city,380,390,220)
  assert.notEqual(await heading(),initial)
  await button('Reset camera').click()
  await wait(1200)
  await button('Paradox Chamber').click()
  await button('Built-in demos').click()
  await button('Movement').click()
  await button('Run Analysis').click()
  await page.getByRole('dialog',{name:'Paradox Chamber report'}).getByRole('button',{name:'Generate Repairs'}).click()
  await action('Find repairs').click()
  await dialog.locator('.rm-pane[data-role="repair"][data-state="satisfied"]').waitFor()
  const comparison = dialog.locator('.rm-scene canvas')
  await comparison.waitFor()
  await wait(1200)
  heap.comparison=await memory()
  await capture('realities')
  const repairPlayback=await record(comparison,async()=>{
    await action('Play comparison').click()
    await action('Pause comparison').waitFor()
    await action('Play comparison').waitFor()
    await wait(650)
  })
  const {x,y,width,height}=await comparison.boundingBox()
  // The repaired displacement midpoint is on the orbit axis. Also track the
  // off-axis failing midpoint, which must move for this horizontal drag.
  const projection=()=>dialog.locator('.rm-pane .px-measure').evaluateAll(nodes=>nodes.map(el=>el.style.cssText).join('|'))
  const originalProjection=await projection()
  const repairOrbit=await drag(comparison,x+width/2,y+height/2,width/5)
  assert.notEqual(await projection(),originalProjection)
  await action('Focus comparison').click()
  await action('Preview').click()
  const target=scene.buildings.find(b=>b.width<=30 && b.x+2*b.width<=230 && Number.isInteger(b.width) && Number.isInteger(b.x))
  await dialog.getByLabel('City target 1',{exact:true}).selectOption(target.id)
  const t=performance.now()
  await action('Preview in city').click()
  await dialog.locator('.rm-delta').getByText(target.name,{exact:true}).waitFor()
  const previewObservedMs=round(performance.now()-t)
  await wait(1000)
  heap.preview=await memory()
  await capture('preview')
  await action('Cancel preview').click()
  await action('Back to report').click()
  await dialog.waitFor({state:'hidden'})
  await wait(800)
  heap.afterBackToReport=await memory()
  heap.previewMinusCityBytes=heap.preview.usedBytes-heap.city.usedBytes
  heap.previewMinusComparisonBytes=heap.preview.usedBytes-heap.comparison.usedBytes
  if(process.argv.includes('--screenshots')){
    await page.reload()
    await button('Guided demo').click()
    await capture('guide')
    await page.getByRole('button',{name:/Verify a solution/}).click()
    const lab=page.getByRole('dialog',{name:'Verification Laboratory'})
    await lab.locator('option[value^="run:"]').first().waitFor({state:'attached'})
    await lab.getByLabel('Verification source').selectOption({index:3})
    await lab.getByRole('button',{name:'Run formal verification'}).click()
    await lab.getByText('Formally verified within supported domain',{exact:true}).waitFor()
    await capture('verification')
  }
  assert.deepEqual(await read('scene'),scene)
  assert.deepEqual(errors,[])
  const measurements={
    at:new Date().toISOString(),system,buildings:scene.buildings.length,sceneUnchanged:true,
    loadMs,apiMs,heap,cityOrbit,repairOrbit,repairPlayback,previewObservedMs,
    methodology:[
      'One fresh headless page, production bundle on a warm loopback FastAPI process. Timings include instrumentation.',
      'Initial load uses navigation-relative times. District observed waits for the 76-building indicator and first WebGL clear.',
      'GET timings include loopback fetch and JSON parsing. One warm-up and 25 sequential measurements per endpoint.',
      'CDP used JS heap after explicit collection. Excludes GPU and total process memory. Snapshots can include retained code and caches.',
      'Frames count default framebuffer color clears, once per scissored group. Submission rate is not display refresh or GPU completion.',
      'Each orbit uses a 3.5 s sinusoidal pointer drag. Playback includes demand-rendered pauses and a 650 ms final settling window.',
      'Preview observed measures the action click through the first city change row in the dialog. No repair applied.',
    ],
  }
  await writeFile('../docs/performance-benchmark.json',JSON.stringify(measurements,null,2)+'\n')
  console.log(JSON.stringify({system,loadMs,healthMedianMs:apiMs.health.median,sceneMedianMs:apiMs.scene.median,
    heap,previewObservedMs,cityOrbit:cityOrbit.submittedFps,repairOrbit:repairOrbit.submittedFps,repairPlayback:repairPlayback.submittedFps}))
} finally {
  await browser?.close()
  if(api.exitCode===null) {
    const ended=once(api,'exit')
    api.kill()
    await ended
  }
  await rm(dir,{force:true,recursive:true,maxRetries:4})
}
