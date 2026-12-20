import assert from 'node:assert/strict'

// Use the existing isolated browser fixture, never the developer's project.
export async function exerciseLaboratory(page, target) {
  const get = label=>page.getByLabel(label,{exact:true})
  const button = name=>page.getByRole('button',{name,exact:true})
  const click = name=>button(name).click()
  const read = async path=>{
    const response = await fetch(target+'/api/'+path)
    assert.ok(response.ok, path)
    return response.json()
  }
  const send = async (endpoint,name,status=200)=>{
    const [res] = await Promise.all([
      page.waitForResponse(r=>r.url()===target+'/api/'+endpoint && r.request().method()!=='GET'),
      click(name),
    ])
    const data = await res.json()
    assert.equal(res.status(),status, data.detail || endpoint)
    return data
  }
  const preview = async ()=>{
    const report = await send('programs/preview','Preview rule')
    await page.getByText('Preview ready',{exact:true}).waitFor()
    assert.equal(await page.locator('.lab-code pre').textContent(),report.pseudocode)
    return report
  }
  const apply = async report=>{
    const data = await send('programs/execute','Apply & save')
    await button('Undo program').waitFor()
    assert.deepEqual(data.report.results,report.results)
    assert.deepEqual(await read('traces/'+data.report.traceId),data.report)
    assert.deepEqual(await read('scene'),data.scene)
    return data.scene
  }
  const save = async ()=>{
    const scene = await send('scene','Save')
    await page.locator('.saved:not(.dirty)').filter({hasText:/^Saved$/}).waitFor()
    return scene
  }
  const example = n=>get('Program').selectOption('ex'+(n-1))
  const original = await read('scene')
  assert.equal(original.buildings.length,76)
  assert.equal(original.demonstrations.length,0)
  await page.reload()
  await click('Rule Laboratory')
  assert.equal(await get('Program').locator('optgroup').first().locator('option').count(),6)
  const district = await preview()
  assert.equal(district.results.length,76)
  const affected = original.buildings.filter(b=>b.height<30)
  for (const [index,result] of district.results.entries()) {
    const b = original.buildings[index]
    assert.deepEqual(result.before,b)
    assert.deepEqual(result.after,b.height<30?{...b,height:b.height*2}:b)
    assert.equal(result.steps[0].result,b.height<30?'TRUE':'FALSE')
    assert.equal(result.steps.length,b.height<30?2:1)
  }
  await get('Inspect result').selectOption('BLD-001')
  assert.equal(await page.locator('.lab-step output').innerText(),'FALSE')
  const heading = ()=>page.locator('#compass-needle').getAttribute('style')
  const initial = await heading()
  await page.mouse.move(385,394)
  await page.mouse.down()
  await page.mouse.move(508,394,{steps:12})
  await page.mouse.up()
  assert.notEqual(await heading(),initial)
  await click('Cancel')
  assert.deepEqual(await read('scene'),original)
  assert.equal(await page.locator('.count').innerText(),'0')
  await click('Selected')
  await preview()
  assert.ok(await button('Apply & save').isDisabled(),'Meridian Tower is already taller than 30 m')
  await click('Cancel')
  await click('Entire scene')
  const saved = await apply(await preview())
  const events = saved.demonstrations
  assert.equal(events.length,affected.length)
  assert.equal(new Set(events.map(a=>a.groupId)).size,1)
  for(const a of events) {
    assert.equal(a.type,'program')
    assert.equal(a.category,'program')
    assert.deepEqual(a.changedProperties,['height'])
    assert.equal(a.differences.height,a.before.height)
    assert.equal(a.ratios.height,2)
  }
  await click('Undo program')
  const undone = await save()
  assert.deepEqual(undone.buildings,original.buildings)
  assert.equal(undone.demonstrations.length,events.length*2)
  await page.reload()
  await click('Redo')
  const redone = await save()
  assert.deepEqual(redone.buildings,saved.buildings)
  assert.equal(redone.demonstrations.length,events.length*3)
  console.log('PASS district condition, orbit, preview isolation, Apply, group undo, reload and redo',affected.length,'changes')

  await click('Rule Laboratory')
  await example(6)
  const sequence = await preview()
  const [tower] = sequence.results
  assert.equal(tower.before.width,25)
  assert.equal(tower.after.width,31.25)
  assert.equal(tower.after.x,47.25)
  assert.deepEqual(await page.locator('.lab-step output').allTextContents(),tower.steps.map(s=>s.result))
  await click('Cancel')
  await click('Choose…')
  await page.locator('.scope-list label').filter({hasText:'BLD-002'}).locator('input').check()
  const pair = await preview()
  assert.deepEqual(pair.results.map(r=>r.before.id),['BLD-001','BLD-002'])
  const resized = await apply(pair)
  assert.equal(resized.demonstrations.length,redone.demonstrations.length+2)
  await click('Undo program')
  assert.deepEqual((await save()).buildings,redone.buildings)
  console.log('PASS selection, sequential width and movement, trace comparison and two-building undo')

  await example(2)
  await get('Set width right number').fill('')
  await page.getByRole('alert').waitFor()
  assert.ok(await button('Preview rule').isDisabled())
  await get('Set width right number').fill('0')
  await get('Set width operator').selectOption('DIVIDE')
  const beforeFailure = await read('scene')
  const error = await send('programs/preview','Preview rule',422)
  assert.match(error.detail,/BLD-001, step 1: Division by zero/)
  await page.getByRole('alert').filter({hasText:'Division by zero'}).waitFor()
  assert.deepEqual(await read('scene'),beforeFailure)
  await get('Set width right number').fill('2')
  await click('Add step')
  await get('Operation 2').selectOption('ROTATE')
  await get('Rotate number').fill('32')
  await click('Save as')
  await get('Program name').fill('Halve and turn')
  const item = await send('programs','Save program',201)
  assert.deepEqual(await read('programs/'+item.id),item)
  await page.reload()
  await click('Rule Laboratory')
  await get('Program').selectOption(item.id)
  assert.equal(await get('Set width right number').inputValue(),'2')
  const custom = await preview()
  assert.equal(custom.results.length,1)
  assert.equal(custom.results[0].after.width,12.5)
  assert.equal(custom.results[0].after.rotation,32)
  await click('Cancel')
  await example(3)
  const movement = await preview()
  assert.equal(movement.results[0].after.x,41)
  await click('Cancel')
  await example(4)
  assert.equal((await preview()).results[0].after.rotation,45)
  await click('Cancel')
  await example(5)
  const color = await preview()
  for (const {before,after} of color.results)
    assert.equal(after.color,before.category==='Commercial'?'#328b97':before.color)
  await click('Cancel')
  assert.deepEqual(await read('scene'),beforeFailure)
  console.log('PASS custom editing, invalid draft and division rejection, library persistence and all six examples')
}
