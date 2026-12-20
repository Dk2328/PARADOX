import assert from 'node:assert/strict'
import { exerciseRealities } from './realities.mjs'

// This suite is last in the disposable FastAPI + WebGL runner. Use the actual
// modified scene left by earlier suites, without resetting the district or log.
export async function exerciseRepair({page,target,errors,button}) {
  const initialErrors = errors.length
  const url = path=>target+'/api/'+path
  const read = async path=>{
    const r = await fetch(url(path))
    assert.ok(r.ok,path)
    return r.json()
  }
  const send = async (path,control,method='POST')=>{
    const [response] = await Promise.all([
      page.waitForResponse(r=>r.url()===url(path) && r.request().method()===method),
      control.click(),
    ])
    const data = await response.json()
    assert.ok(response.ok(),data.detail || path)
    return data
  }
  const report = page.getByRole('dialog',{name:'Paradox Chamber report'})
  const dialog = page.getByRole('dialog',{name:'Repair Multiverse'})
  const action = name=>dialog.getByRole('button',{name,exact:true})
  const field = name=>dialog.getByLabel(name,{exact:true})
  const original = await read('scene')
  const lab=page.getByRole('dialog',{name:'Verification Laboratory'})
  const labButton=name=>lab.getByRole('button',{name,exact:true})
  const verify=async (method,status)=>{
    const [response]=await Promise.all([
      page.waitForResponse(r=>r.url().startsWith(url('verification/reports/'))),
      labButton(method).click()
    ])
    const cert=await response.json()
    assert.equal(cert.status,status,cert.reason)
    await lab.getByRole('status').waitFor()
    return cert
  }
  const policyRule = (await read('constraints')).find(c=>c.name==='Harbor height envelope')
  if (policyRule?.enabled) {
    // Disable only the deliberately violated height cap created by Phase 7.
    const {id,createdAt,version,...body} = policyRule
    const response = await fetch(url('constraints/'+id+'?expected='+version),{
      method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({...body,enabled:false}),
    })
    assert.equal(response.status,200)
    assert.equal((await response.json()).enabled,false)
  }
  const open = async kind=>{
    await page.reload()
    await page.locator('.scene-stat').filter({hasText:original.buildings.length+' buildings'}).waitFor()
    await button('Paradox Chamber').click()
    await button('Built-in demos').click()
    await button(kind).click()
    const source = await send('paradox/analyze',button('Run Analysis'))
    assert.equal(source.status,'confirmed')
    await report.getByRole('button',{name:'Generate Repairs'}).click()
    await field('Reorder functions').waitFor()
    return source
  }
  const search = async source=>{
    const job = await send('repairs/search',action('Find repairs'))
    await dialog.locator('.rm-results').waitFor({timeout:18000})
    const done = await read('repairs/jobs/'+job.id)
    assert.equal(done.state,'done',done.error)
    const result = await read('repairs/runs/'+done.resultId)
    assert.equal(result.reportId,source.id)
    const validated = result.candidates.filter(c=>c.status==='validated')
    assert.equal(await dialog.locator('.rm-results > .rm-card').count(),validated.length)
    assert.deepEqual(validated.map(c=>c.rank),validated.map((_,i)=>i+1))
    assert.deepEqual(validated.map(c=>c.cost),validated.map(c=>c.cost).sort((a,b)=>a-b))
    if (validated.length) {
      assert.ok(validated.every(c=>c.replayed && c.testsPassed===result.policy.tests))
      await dialog.locator('.rm-pane[data-role="repair"][data-state="satisfied"]').waitFor()
      assert.equal(await dialog.locator('.rm-results > .rm-card').first().getAttribute('aria-pressed'),'true')
    }
    return {result,validated}
  }
  const captions = dialog.locator('.rm-caption b')
  const readings = dialog.locator('.rm-reading')
  await page.reload()
  await button('Guided demo').click()
  await page.getByRole('button',{name:/Verify a solution/}).click()
  const bad=await verify('Run formal verification','counterexample')
  assert.ok(bad.replayed && bad.solver==='sat')
  await lab.getByLabel('Verification source').selectOption('reverse')
  const tested=await verify('Run bounded tests','passed')
  assert.equal(tested.passed,64)
  await labButton('Close verification').click()
  assert.deepEqual(await read('scene'),original)
  console.log('PASS guided verification, counterexample replay, bounded tests and untouched district')
  const source = await open('Clearance')
  const spatial = await search(source)
  const parameter = spatial.validated.find(c=>c.parameters['0.factor']===1.25)
  assert.ok(parameter && spatial.validated.some(c=>c.strategy==='combined'))
  assert.ok(spatial.validated.some(c=>c.strategy==='move'))
  await dialog.locator('.rm-results > .rm-card').nth(parameter.rank-1).click()
  await captions.filter({hasText:'Repair #'+parameter.rank}).waitFor()
  await action('Verify repair').click()
  const space=await verify('Run formal verification','verified')
  assert.equal(space.request.candidateId,parameter.id)
  assert.equal(space.request.domains.length,2)
  await labButton('Close verification').click()
  await readings.last().getByText('Actual 5 m',{exact:true}).waitFor()
  assert.deepEqual(await dialog.locator('.rm-audit tbody tr').first().locator('td').allTextContents(),
    ['Probe A · width','20 m','30 m','25 m'])
  await action('Footprint plan').click()
  assert.equal(await action('Footprint plan').getAttribute('aria-pressed'),'true')
  await action('Policy').click()
  await field('Protect positions').check()
  await field('Protect dimensions').check()
  const impossible = await search(source)
  assert.equal(impossible.result.status,'no_repair')
  assert.equal(impossible.validated.length,0)
  assert.equal(await action('Preview').count(),0)
  await action('Back to report').click()
  await report.waitFor()
  assert.deepEqual(await read('scene'),original)
  console.log('PASS spatial repair alternatives, measured clearance, impossible protections and unchanged scene')

  const movement = await open('Movement')
  const {result,validated} = await search(movement)
  const winner = validated[0]
  assert.equal(winner.strategy,'reorder')
  assert.deepEqual(winner.operations.map(o=>o.origin),[1,0])
  assert.ok(result.counterexamples>0)
  assert.deepEqual(await captions.allTextContents(),['Original','Violation','Repair #1'])
  await exerciseRealities({dialog})
  await action('Verify repair').click()
  const proof=await verify('Run formal verification','verified')
  assert.equal(proof.solver,'unsat')
  assert.equal(proof.request.candidateId,winner.id)
  const [download]=await Promise.all([page.waitForEvent('download'),labButton('Export JSON').click()])
  const chunks=[]
  for await(const chunk of await download.createReadStream())chunks.push(chunk)
  assert.deepEqual(JSON.parse(Buffer.concat(chunks).toString()),proof)
  await labButton('Close verification').click()
  await dialog.getByText('Formally verified within supported domain',{exact:true}).waitFor()
  console.log('PASS spatial and movement repair verification, scoped certificate download and status handoff')
  assert.deepEqual(await dialog.locator('.rm-value b').allTextContents(),['20 m','40 m'])
  await dialog.locator('.rm-scene canvas').waitFor()
  assert.deepEqual(await dialog.locator('.rm-audit tbody tr').last().locator('td').allTextContents(),
    ['Probe A · x','10 m','30 m','50 m'])
  await action('Previous step').click()
  assert.equal(await field('Comparison step').inputValue(),'1')
  await action('Next step').click()
  assert.equal(await field('Comparison step').inputValue(),'2')
  await action('Play comparison').click()
  await action('Play comparison').waitFor({timeout:15000})
  assert.equal(await field('Comparison step').inputValue(),'2')
  await field('Compare against').selectOption(validated[1].id)
  await captions.filter({hasText:'Repair #2'}).waitFor()
  assert.equal(await captions.count(),3)
  await action('Program').click()
  assert.deepEqual(await dialog.locator('.rm-code > div:last-child pre b').allTextContents(),
    ['1 · DOUBLE_WIDTH','2 · MOVE_BY_WIDTH'])
  await action('Validation').click()
  await dialog.getByText(/Interpreter replay passed/).waitFor()
  await action('Cost').click()
  await dialog.getByText('Rank 1 · Cost '+winner.cost,{exact:true}).waitFor()
  assert.deepEqual((await dialog.locator('.rm-breakdown strong').allTextContents()).map(Number),
    Object.values(winner.breakdown))
  console.log('PASS ranked movement repair, synchronized comparison, playback, execution order and cost')

  const base = 'repairs/runs/'+result.id+'/candidates/'+winner.id
  const name = 'Harbor width repair'
  await action('Save repair').click()
  await field('Repair name').fill(name)
  const version = await send(base+'/save',action('Save version'))
  assert.equal(version.version,1)
  const saved = await read('functions/'+version.functionId)
  assert.deepEqual(saved.program.steps,winner.operations.map(o=>o.program))
  assert.deepEqual(await read('paradox/reports/'+movement.id),movement)
  await action('History').click()
  await dialog.getByRole('button',{name:name+' · v1',exact:true}).click()
  await dialog.locator('.rm-pane[data-role="repair"][data-state="satisfied"]').waitFor()
  const before = original.buildings.find(b=>b.width<=30 && b.x+2*b.width<=230 &&
    Number.isInteger(b.width) && Number.isInteger(b.x))
  assert.ok(before,'Expected a building with room to double its width and move')
  const after = {...before,width:2*before.width,x:before.x+2*before.width}
  const preview = async ()=>{
    await action('Preview').click()
    await field('City target 1').selectOption(before.id)
    const view = await send(base+'/preview',action('Preview in city'))
    assert.deepEqual(view.changes,[{before,after}])
    await dialog.locator('.rm-delta').getByText(before.name,{exact:true}).waitFor()
    assert.deepEqual(await read('scene'),original)
    return view
  }
  const cancelled = await preview()
  await action('Cancel preview').click()
  assert.deepEqual(await read('scene'),original)
  const accepted = await preview()
  assert.notEqual(accepted.id,cancelled.id)
  const applied = await send(base+'/apply',action('Apply repair'))
  await dialog.waitFor({state:'hidden'})
  assert.deepEqual(applied.changes,accepted.changes)
  assert.deepEqual(applied.scene.buildings,original.buildings.map(b=>b.id===before.id?after:b))
  assert.deepEqual(applied.scene.demonstrations.slice(0,-1),original.demonstrations)
  const event = applied.scene.demonstrations.at(-1)
  assert.equal(event.type,'program')
  assert.ok(event.groupId)
  assert.deepEqual([event.before,event.after],[before,after])
  await button('Undo').click()
  const undone = await send('scene',button('Save'),'PUT')
  assert.deepEqual(undone.buildings,original.buildings)
  await button('Redo').click()
  const redone = await send('scene',button('Save'),'PUT')
  assert.deepEqual(redone.buildings,applied.scene.buildings)
  assert.deepEqual(redone.demonstrations.slice(-2).map(a=>a.type),['undo','redo'])
  assert.deepEqual(await read('scene'),redone)
  await page.reload()
  await page.locator('.scene-stat').waitFor()
  assert.deepEqual(await read('scene'),redone)
  assert.deepEqual(await read('verification/reports/'+proof.id),proof)
  assert.deepEqual(errors.slice(initialErrors),[])
  console.log('PASS repaired version, history, immutable previews, explicit approval, undo and redo')
}
