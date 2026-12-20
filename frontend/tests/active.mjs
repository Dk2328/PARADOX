import assert from 'node:assert/strict'

// Use the browser suite's disposable FastAPI instance and real Studio controls.
export async function exerciseActive({page,target,errors,button,get}) {
  const initialErrors = errors.length
  const api = target+'/api/'
  const root = 'intelligence/active'
  const click = name=>button(name).click()
  const request = async (path,building)=>{
    const response = await fetch(api+path,building ? {
      method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(building),
    } : {})
    assert.ok(response.ok,path)
    return response.json()
  }
  const send = async (path,name,method='POST')=>{
    const [response] = await Promise.all([
      page.waitForResponse(r=>r.url()===api+path && r.request().method()===method),
      click(name),
    ])
    const data = await response.json()
    assert.ok(response.ok(),data.detail || path)
    return data
  }
  const ids = candidates=>candidates.map(c=>c.id)
  const chamber = async state=>{
    if (state.question) {
      const q = state.question
      await page.locator('.chamber[data-question-id="'+q.id+'"] canvas').waitFor()
      await button('Choose outcome 1').waitFor()
      const visible = [q.original,...q.outcomes.slice(0,3).map(o=>o.building)]
      assert.deepEqual(await page.locator('.chamber .prediction b').allTextContents(),
        visible.map(b=>b.height+' m'))
      assert.equal(await page.locator('.ch-gain strong').textContent(),q.gain.toFixed(2)+' bits')
      assert.deepEqual(await page.locator('.ch-stats b').allTextContents(),
        [String(state.survivors.length),String(state.eliminated.length)])
      assert.ok(await button('Select intended outcome').isDisabled())
    } else {
      await page.locator('.chamber').waitFor({state:'hidden'})
    }
  }

  // Only the last edit is evidence. The second tower is a held-out example.
  let original = await request('scene')
  for (const [index,height] of [[1,45],[0,20],[0,40]]) {
    const b = original.buildings[index]
    if (b.height!==height) original = await request('buildings/'+b.id,{...b,height})
  }
  const example = original.demonstrations.at(-1)
  assert.deepEqual([example.before.height,example.after.height],[20,40])
  await page.reload()
  await click('Intelligence Studio')
  await page.locator('summary').filter({hasText:'Previous edits'}).click()
  await get('Use demonstration '+example.id).check()
  const search = await send('intelligence/discover','Discover rules')
  const start = await send(root,'Start active learning')
  const path = root+'/'+start.id
  assert.deepEqual(start.demonstrations,[example])
  assert.deepEqual(ids(start.survivors),ids(search.consistent))
  assert.ok(start.question.gain>0)
  await chamber(start)
  assert.ok(start.question.outcomes.length>3)
  await click('Next outcomes')
  await button('Choose outcome 4').waitFor()
  await get('Find outcome').selectOption(String(start.question.outcomes.length-1))
  assert.equal(await button('Choose outcome '+start.question.outcomes.length).getAttribute('aria-pressed'),'true')
  await get('Find outcome').selectOption('3')
  await click('Previous outcomes')
  await button('Choose outcome 1').waitFor()
  let state = await send(path+'/skip','Skip question')
  assert.deepEqual(state.survivors,start.survivors)
  assert.deepEqual(state.eliminated,[])
  assert.deepEqual(state.answers,[])
  assert.notDeepEqual(state.question.original,start.question.original)
  assert.deepEqual(await request('scene'),original)
  console.log('PASS live chamber canvas, alternative pages and skip without evidence or elimination')

  const intended = start.survivors.find(c=>c.pseudocode==='SET_HEIGHT(height × 2)')
  assert.ok(intended)
  let previous
  while (state.question) {
    assert.ok(state.answers.length<start.survivors.length)
    await chamber(state)
    const q = state.question
    const index = q.outcomes.findIndex(o=>o.candidateIds.includes(intended.id))
    assert.ok(index>=0)
    const choice = q.outcomes[index]
    assert.deepEqual(choice.building,{...q.original,height:q.original.height*2})
    for (let i=0;i<Math.floor(index/3);i++) await click('Next outcomes')
    await click('Choose outcome '+(index+1))
    previous = state
    state = await send(path+'/answer','Select intended outcome')
    assert.deepEqual(ids(state.survivors),choice.candidateIds)
    assert.ok(state.survivors.length<previous.survivors.length)
    assert.equal(state.eliminated.length,start.survivors.length-state.survivors.length)
    const answer = state.answers.at(-1)
    assert.equal(answer.outcomeId,choice.id)
    assert.deepEqual(answer.before,q.original)
    assert.deepEqual(answer.after,choice.building)
  }
  assert.equal(state.status,'resolved')
  assert.deepEqual(ids(state.survivors),[intended.id])
  await chamber(state)
  await button('Preview discovered rule').waitFor()
  assert.equal(await page.locator('.learn-pane .lab-code pre').textContent(),intended.pseudocode)
  assert.deepEqual(await page.locator('.learn-counts b').allTextContents(),
    ['1',String(state.eliminated.length),String(state.answers.length)])
  assert.deepEqual(await request(path+'/history'),state.history)
  assert.deepEqual(await request('scene'),original)
  console.log('PASS answers match interpreter predictions, elimination, singleton and separate session history')

  await page.reload()
  await click('Intelligence Studio')
  await click('Active Learning')
  const restored = await send(path,'Resume session '+state.id,'GET')
  assert.deepEqual(restored,state)
  await click('Save discovered rule')
  await get('Rule name').fill('Clarified height rule')
  const saved = await send(path+'/save','Save rule')
  assert.deepEqual(saved.program,intended.program)
  assert.deepEqual(saved.demonstrationIds,[example.id])
  assert.deepEqual(await request('intelligence/rules/'+saved.id),saved)
  await page.locator('.scene-stat').click()
  await get('Find building').fill('BLD-002')
  await page.locator('.finder button').click()
  const preview = await send('programs/preview','Preview discovered rule')
  assert.equal(preview.results.length,1)
  assert.deepEqual(preview.program,intended.program)
  assert.deepEqual(preview.results[0].before,original.buildings[1])
  assert.deepEqual(preview.results[0].after,{...original.buildings[1],height:90})
  await button('Apply discovered rule').waitFor()
  assert.deepEqual(await page.locator('.lab-trace .comparison .diff b').allTextContents(),['45 m','90 m'])
  await click('Cancel')
  assert.deepEqual(await request('scene'),original)
  console.log('PASS active session restored, confirmed rule saved and unseen 45 → 90 preview cancelled')

  const undone = await send(path+'/undo','Undo last answer')
  assert.deepEqual(undone.survivors,previous.survivors)
  assert.deepEqual(undone.eliminated,previous.eliminated)
  assert.deepEqual(undone.answers,previous.answers)
  assert.deepEqual(undone.question.original,previous.question.original)
  assert.notEqual(undone.question.id,previous.question.id)
  await chamber(undone)
  await click('None of these')
  const options = undone.question.outcomes
  const height = [73,74,75,76].find(n=>options.every(o=>o.building.height!==n))
  assert.ok(height)
  await get('Correct height').fill(String(height))
  const corrected = await send(path+'/correct','Submit correction')
  const answer = corrected.answers.at(-1)
  assert.equal(answer.outcomeId,null)
  assert.deepEqual(answer.after,{...undone.question.original,height})
  assert.equal(answer.resynthesized,true)
  await chamber(corrected)
  const reverted = await send(path+'/undo','Undo last answer')
  assert.deepEqual(reverted.survivors,undone.survivors)
  assert.deepEqual(reverted.answers,undone.answers)
  assert.deepEqual(reverted.eliminated,undone.eliminated)
  await chamber(reverted)
  await click('Close chamber')
  await page.locator('.chamber').waitFor({state:'hidden'})
  assert.deepEqual(await request(path),reverted)
  assert.deepEqual(await request('scene'),original)
  assert.equal(await page.locator('.history .count').innerText(),String(original.demonstrations.length))
  assert.deepEqual(errors.slice(initialErrors),[])
  console.log('PASS undo, custom correction, bounded resynthesis, exact restoration and city immutability')
}
