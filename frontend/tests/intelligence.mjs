import assert from 'node:assert/strict'

// browser.mjs supplies a private temporary database and an ephemeral port.
export async function exerciseIntelligence({page,target,errors,button,get,field}) {
  const errorCount = errors.length
  const api = target+'/api/'
  const click = name=>button(name).click()
  const request = async (path,method='GET',body)=>{
    const response = await fetch(api+path,{
      method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body),
    })
    assert.ok(response.ok,path)
    return response.json()
  }
  const send = async (path,name)=>{
    const [response] = await Promise.all([
      page.waitForResponse(r=>r.url()===api+path && r.request().method()!=='GET'),
      click(name),
    ])
    const data = await response.json()
    assert.ok(response.ok(),data.detail || path)
    return {body:response.request().postDataJSON(),data}
  }
  const find = async id=>{
    await page.locator('.scene-stat').click()
    await get('Find building').fill(id)
    await page.locator('.finder button').click()
  }
  const count = async n=>assert.equal(await page.locator('.history .count').innerText(),String(n))
  const hypothesis = code=>page.locator('.hypothesis').filter({hasText:code})
  const multiply = 'SET_HEIGHT(height × 2)'
  const competing = ['SET_HEIGHT(height + 20)','SET_HEIGHT(40)']
  const discover = async ()=>{
    const response = await send('intelligence/discover','Discover rules')
    await hypothesis(multiply).waitFor()
    return response
  }
  const saveScene = async ()=>{
    const {data} = await send('scene','Save')
    await page.locator('.saved:not(.dirty)').filter({hasText:/^Saved$/}).waitFor()
    return data
  }

  // Seed three unrelated manual edits. None should automatically enter training.
  const {revision} = await request('scene')
  let original = await request('reset','POST',{revision})
  for (const [index,height] of [20,30,35].entries()) {
    const b = original.buildings[index]
    original = await request('buildings/'+b.id,'PUT',{...b,height})
  }
  assert.equal(original.buildings.length,76)
  assert.equal(original.demonstrations.length,3)
  await page.reload()
  await click('Intelligence Studio')
  await click('Start teaching')
  await button('Stop teaching').waitFor()
  await get('Height').fill('33')
  await get('Height').press('Escape')
  assert.equal(await get('Height').inputValue(),'20')
  await count(3)
  await field('Height',40)
  await click('Undo')
  await click('Redo')
  await count(6)
  await page.locator('.history .expand').click()
  const marked = page.locator('.log summary').filter({has:page.getByLabel('Teaching demonstration',{exact:true})})
  assert.equal(await marked.count(),1)
  assert.match(await marked.innerText(),/20 m → 40 m/)
  await page.locator('.history .expand').click()
  await click('Stop teaching')
  const first = await discover()
  const example = first.body.scene.demonstrations[3]
  assert.equal(example.type,'update')
  assert.deepEqual(first.body.demonstrationIds,[example.id])
  await page.getByText(/ambiguous/i).first().waitFor()
  for (const code of competing) await hypothesis(code).waitFor()
  assert.deepEqual(await request('scene'),original)
  console.log('PASS teaching markers, prior history and cancelled edits excluded, ambiguous first example')

  await click('Teaching')
  await click('Start teaching')
  await button('Stop teaching').waitFor()
  await find('BLD-002')
  assert.equal(await get('Height').inputValue(),'30')
  await field('Height',60)
  await click('Stop teaching')
  await page.getByText('2 selected',{exact:true}).waitFor()
  const second = await discover()
  const evidence = [example.id,second.body.scene.demonstrations[6].id]
  assert.equal(second.body.sessionId,first.body.sessionId)
  assert.deepEqual(second.body.demonstrationIds.toSorted(),evidence.toSorted())
  assert.equal(second.data.consistent.find(c=>c.pseudocode===multiply).matched,2)
  for (const code of competing) {
    assert.equal(await hypothesis(code).count(),0)
    assert.equal(second.data.rejected.find(c=>c.pseudocode===code).matched,1)
  }
  await click('Rejected')
  for (const code of competing) await hypothesis(code).waitFor()
  await click('Consistent')
  await hypothesis(multiply).click()
  await click('Save discovered rule')
  const name = 'Double taught heights'
  await get('Rule name').fill(name)
  const {data:rule} = await send('intelligence/rules','Save rule')
  assert.equal(rule.name,name)
  assert.equal(rule.pseudocode,multiply)
  assert.deepEqual(rule.demonstrationIds.toSorted(),evidence.toSorted())
  assert.deepEqual(await request('intelligence/rules/'+rule.id),rule)
  assert.deepEqual(await request('scene'),original)
  console.log('PASS second example eliminates fixed and additive rules, selected program saved separately')

  await find('BLD-003')
  const preview = async ()=>{
    const {data} = await send('programs/preview','Preview discovered rule')
    assert.deepEqual(data.program,rule.program)
    assert.equal(data.results.length,1)
    const unseen = original.buildings[2]
    assert.deepEqual(data.results[0].before,unseen)
    assert.deepEqual(data.results[0].after,{...unseen,height:70})
    await button('Apply discovered rule').waitFor()
    assert.deepEqual(await page.locator('.lab-trace .comparison .diff b').allTextContents(),['35 m','70 m'])
    return data
  }
  await preview()
  await click('Cancel')
  await count(7)
  assert.deepEqual(await request('scene'),original)
  const proposed = await preview()
  const {data:applied} = await send('programs/execute','Apply discovered rule')
  await button('Undo program').waitFor()
  assert.deepEqual(applied.report.results,proposed.results)
  assert.deepEqual(applied.scene,await request('scene'))
  assert.equal(applied.scene.demonstrations.length,8)
  const event = applied.scene.demonstrations.at(-1)
  assert.equal(event.type,'program')
  assert.equal(event.groupId,applied.report.traceId)
  assert.deepEqual(event.changedProperties,['height'])
  assert.deepEqual(applied.scene.buildings,second.body.scene.buildings.map(b=>b.id==='BLD-003'?{...b,height:70}:b))
  await click('Undo program')
  assert.deepEqual((await saveScene()).buildings,second.body.scene.buildings)
  await click('Redo')
  const restored = await saveScene()
  assert.deepEqual(restored.buildings,applied.scene.buildings)
  console.log('PASS unseen height 35 → 70, immutable preview, cancellation, trace, apply, undo and redo')

  await click('Teaching')
  await click('Clear teaching session')
  await count(10)
  await page.locator('summary').filter({hasText:'Previous edits'}).click()
  for (const a of restored.demonstrations) {
    const choice = get('Use demonstration '+a.id)
    if (a.type==='update') assert.equal(await choice.isChecked(),false)
    else assert.equal(await choice.count(),0)
  }
  await get('Use demonstration '+example.id).check()
  const prior = await discover()
  assert.notEqual(prior.body.sessionId,first.body.sessionId)
  assert.deepEqual(prior.body.demonstrationIds,[example.id])
  assert.deepEqual(await request('scene'),restored)
  await page.reload()
  await click('Intelligence Studio')
  await click('Saved rules')
  await page.getByRole('button').filter({hasText:name}).click()
  const {data:again} = await send('programs/preview','Preview discovered rule')
  assert.deepEqual(again.program,rule.program)
  assert.deepEqual(again.results[0].after,{...restored.buildings[0],height:80})
  await click('Cancel')
  assert.deepEqual(await request('scene'),restored)
  assert.deepEqual(errors.slice(errorCount),[])
  console.log('PASS clear preserves history, manual evidence reselected, saved rule reloaded and reused')
}
