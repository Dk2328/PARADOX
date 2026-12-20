import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'

// Run against the same temporary database as the earlier suites. Preserve their
// edited buildings, revision and entire demonstration log through every probe.
export async function exerciseParadox({page,target,errors,button,get}) {
  const initialErrors = errors.length
  const url = path=>target+'/api/'+path
  const read = async path=>{
    const response = await fetch(url(path))
    assert.ok(response.ok,path)
    return response.json()
  }
  const original = await read('scene')
  const dialog = page.getByRole('dialog',{name:'Paradox Chamber report'})
  const action = name=>dialog.getByRole('button',{name,exact:true})
  const send = async (path,control,method='POST')=>{
    const [response] = await Promise.all([
      page.waitForResponse(r=>r.url()===url(path) && r.request().method()===method),
      control.click(),
    ])
    const result = await response.json()
    assert.ok(response.ok(),result.detail || path)
    return result
  }
  const open = async ()=>{
    await page.reload()
    await page.locator('.scene-stat').filter({hasText:original.buildings.length+' buildings'}).waitFor()
    await button('Paradox Chamber').click()
    await button('Check Current City').waitFor()
  }
  const close = async ()=>{
    await action('Close report').click()
    await dialog.waitFor({state:'hidden'})
  }
  const verify = async (report,status,actual,required)=>{
    assert.equal(report.status,status,report.reason)
    if (status==='confirmed') assert.ok(report.replayed)
    const check = report.trace.outcomes[0].check
    assert.deepEqual([check.actual,check.required],[actual,required])
    const label = status==='confirmed'?'Confirmed violation':'Satisfied'
    await dialog.locator('.pv-verdict').getByText(label,{exact:true}).waitFor()
    await dialog.locator('.px-witness canvas').waitFor()
    const measurements = [actual,required].map(n=>Number(n.toFixed(6))+' m')
    await dialog.locator('.px-readout strong').first().filter({hasText:measurements[0]}).waitFor()
    assert.deepEqual(await dialog.locator('.px-readout strong').allTextContents(),measurements)
    // The label projects the measured world-space midpoint onto the WebGL canvas.
    await dialog.locator('.px-witness .px-measure').filter({hasText:measurements[0]}).waitFor({state:'visible'})
    assert.ok(await dialog.locator('.px-witness canvas').evaluate(canvas=>{
      const gl = canvas.getContext('webgl2')
      return !!gl && !gl.isContextLost() && gl.drawingBufferWidth>0 && gl.drawingBufferHeight>0
    }))
  }
  const analyze = ()=>send('paradox/analyze',button('Run Analysis'))
  const archive = id=>'paradox/reports/'+id

  await open()
  await button('Built-in demos').click()
  await button('Movement').click()
  await get('Reverse order').uncheck()
  const move = await analyze()
  await verify(move,'confirmed',20,40)
  assert.equal(move.trace.outcomes[0].check.magnitude,20)
  assert.deepEqual(move.plan.blocks.map(b=>b.name),['MOVE_BY_WIDTH','DOUBLE_WIDTH'])
  assert.deepEqual(move.trace.frames.map(f=>[f.after[0].x,f.after[0].width]),[[30,20],[30,40]])
  await action('First violation · Step 2').waitFor()
  const slider = dialog.getByLabel('Execution step')
  await action('Previous step').click()
  assert.equal(await slider.inputValue(),'1')
  await dialog.getByText(/Diagnostic only/).waitFor()
  assert.deepEqual(await dialog.locator('.px-readout strong').allTextContents(),['20 m','20 m'])
  await action('Next step').click()
  assert.equal(await slider.inputValue(),'2')
  await action('Play trace').click()
  await action('Play trace').waitFor({timeout:12000})
  assert.equal(await slider.inputValue(),'2')
  await action('Execution').click()
  await action('1 · MOVE_BY_WIDTH').waitFor()
  await action('Findings').click()

  const name = 'Regression · original versus final width'
  await action('Save report').click()
  await dialog.getByLabel('Report name').fill(name)
  await dialog.getByLabel('Save as regression').check()
  const saved = await send(archive(move.id)+'/save',action('Save'))
  assert.equal(saved.id,move.id)
  await dialog.getByText('Regression saved').waitFor()
  const [download] = await Promise.all([page.waitForEvent('download'),action('Export JSON').click()])
  assert.equal(download.suggestedFilename(),'paradox-'+move.id+'.json')
  assert.deepEqual(JSON.parse(await readFile(await download.path(),'utf8')),move)
  await action('Edit inputs').click()
  await dialog.getByLabel('Probe A Width',{exact:true}).fill('15')
  const modified = await send(archive(move.id)+'/replay',action('Run edited inputs'))
  await verify(modified,'confirmed',15,30)
  assert.equal(modified.parentId,move.id)
  assert.equal(modified.trace.original[0].width,15)
  assert.deepEqual(await read(archive(move.id)),move)
  await close()
  console.log('PASS movement violation, execution controls, edited inputs, immutable report and JSON export')

  await get('Reverse order').check()
  const reverse = await analyze()
  await verify(reverse,'satisfied',40,40)
  assert.deepEqual(reverse.plan.blocks.map(b=>b.name),['DOUBLE_WIDTH','MOVE_BY_WIDTH'])
  await close()
  await button('Clearance').click()
  const spacing = await analyze()
  await verify(spacing,'confirmed',0,5)
  const pair = spacing.trace.outcomes[0].check
  assert.deepEqual([pair.relation,pair.magnitude,pair.line],['touching',5,[[15,0],[15,0]]])
  await action('Footprint plan').click()
  assert.equal(await action('Footprint plan').getAttribute('aria-pressed'),'true')
  await action('3D view').click()
  assert.equal(await action('3D view').getAttribute('aria-pressed'),'true')
  await close()
  console.log('PASS reversed execution and two-building clearance in plan and 3D views')

  await button('Movement').click()
  await get('Reverse order').uncheck()
  await button('Search for Failure').click()
  await get('Search method').selectOption('z3')
  const job = await send('paradox/search',button('Run Analysis'))
  await dialog.waitFor({timeout:20000})
  const done = await read('paradox/jobs/'+job.id)
  assert.equal(done.state,'done',done.error)
  const found = await read(archive(done.reportId))
  assert.deepEqual([found.requested,found.method,found.status],['z3','z3','confirmed'],found.reason)
  const width = found.trace.original[0].width
  await verify(found,'confirmed',width,2*width)
  await action('Run details').click()
  await dialog.getByText('Integer input domain').waitFor()
  await close()
  assert.deepEqual(await read('scene'),original)
  console.log('PASS Z3 search, interpreter-validated witness and city immutability')

  await open()
  const history = page.locator('details').filter({has:page.locator('summary').filter({hasText:'Analysis history'})})
  if (await history.getAttribute('open')===null) await history.locator('summary').click()
  await button('Open '+name).click()
  await verify(move,'confirmed',20,40)
  assert.ok((await read('paradox/reports')).some(r=>r.name===name && r.id===move.id && r.regression))
  const replay = await send(archive(move.id)+'/replay',action('Replay'))
  assert.deepEqual(replay.trace,move.trace)
  assert.equal(replay.parentId,move.id)
  await dialog.getByText('Paradox Chamber · replay').waitFor()
  await close()
  console.log('PASS reload, analysis history and exact regression replay')

  await button('Constraint Laboratory').click()
  const title = 'Harbor height envelope'
  assert.equal(await get('Constraint type').inputValue(),'max')
  assert.equal(await get('Property').inputValue(),'height')
  await get('Limit').fill('')
  assert.ok(await get('Limit').evaluate(input=>!input.validity.valid))
  await get('Limit').fill('60')
  await get('Requirement name').fill(title)
  const rule = await send('constraints',button('Save requirement'))
  assert.deepEqual([rule.version,rule.limit,rule.kind,rule.enabled],[1,60,'max',true])
  const toggle = page.getByRole('switch',{name:'Enable '+title})
  const update = version=>'constraints/'+rule.id+'?expected='+version
  const disabled = await send(update(1),toggle,'PUT')
  assert.equal(disabled.enabled,false)
  await button('Edit '+title).click()
  await page.locator('.constraint-lab').getByLabel('Enabled',{exact:true}).check()
  const enabled = await send(update(2),button('Save changes'),'PUT')
  assert.deepEqual(enabled,{...rule,version:3})
  await button('Open Paradox Chamber').click()
  const city = await analyze()
  assert.equal(city.mode,'city')
  assert.deepEqual(city.rules,[enabled])
  assert.deepEqual(city.trace.frames,[])
  assert.deepEqual(city.trace.original,original.buildings)
  const tall = original.buildings.filter(b=>b.height>60)
  assert.ok(tall.length)
  assert.deepEqual(city.trace.outcomes.filter(o=>o.check.status==='violated').map(o=>o.check.ids[0]),tall.map(b=>b.id))
  await verify(city,'confirmed',tall[0].height,60)
  await action('Focus in city').click()
  await dialog.waitFor({state:'hidden'})
  await button('Clear focus').click()
  assert.deepEqual(await read('scene'),original)
  assert.deepEqual(errors.slice(initialErrors),[])
  console.log('PASS constraint validation, versioned edits, city checks, focus overlay and unchanged history')

  // Use the actual saved outputs of the earlier intelligence and composition tests.
  await button('Search for Failure').click()
  const sources=get('Function or composition')
  await get('Search method').selectOption('boundary')
  const library=await read('functions')
  const composition=library.find(f=>f.name==='Widen and move')
  const discovery=(await read('intelligence/rules')).find(r=>r.name==='Clarified height rule')
  assert.ok(composition.calls.length===2 && discovery.activeId)
  for(const [choice,first] of [[composition.id+'@'+composition.version,'SET_WIDTH'],['rule:'+discovery.id,'SET_HEIGHT']]) {
    await sources.selectOption(choice)
    const queued=await send('paradox/search',button('Run Analysis'))
    await dialog.waitFor()
    const task=await read('paradox/jobs/'+queued.id)
    assert.equal(task.state,'done',task.error)
    const result=await read(archive(task.reportId))
    assert.equal(result.status,'confirmed',result.reason)
    assert.ok(result.replayed)
    assert.equal(result.plan.blocks[0].program.op,first)
    if(first==='SET_WIDTH') {
      assert.equal(result.plan.versions.length,3)
      assert.deepEqual(result.plan.blocks.map(b=>b.name),['DOUBLE_WIDTH','MOVE_BY_WIDTH'])
    } else assert.equal(result.plan.source.ruleId,discovery.id)
    await close()
  }
  assert.deepEqual(await read('scene'),original)
  assert.deepEqual(errors.slice(initialErrors),[])
  console.log('PASS saved composition and active-learning rule searched without modifying the scene')
}
