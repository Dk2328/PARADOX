import assert from 'node:assert/strict'

// Paired ranking requests reuse the same manual history in the disposable DB.
export async function exerciseModelLab({page,target,errors,button,get}) {
  const initialErrors = errors.length
  const scene = async ()=>(await fetch(target+'/api/scene')).json()
  const original = await scene()
  const examples = [20,30].map(height=>original.demonstrations.find(a=>
    a.type==='update' && a.before.height===height && a.after.height===2*height))
  assert.ok(examples.every(Boolean),'missing manual teaching examples from the Studio suite')
  const click = name=>button(name).click()
  const read = async (path,name)=>{
    const [res] = await Promise.all([
      page.waitForResponse(r=>r.url()===target+'/api/intelligence/'+path),
      click(name),
    ])
    assert.ok(res.ok(),path)
    return {body:res.request().postDataJSON(),data:await res.json()}
  }
  const text = sel=>page.locator(sel).allTextContents()
  const ms = n=>(n>0 && n<.01?'<0.01':n.toFixed(2))+' ms'
  const ids = values=>values.map(c=>c.id).sort()
  const verifyOrder = async data=>{
    const r = data.ranking
    const label = r.mode==='ml'?'ML-guided':'Symbolic'
    const row = button('Inspect '+label+' order')
    await row.waitFor()
    assert.equal(await row.getAttribute('aria-pressed'),'true')
    assert.deepEqual(await row.locator('span').allTextContents(),
      [r.firstVerified===null?'—':'#'+r.firstVerified,ms(r.rankMs),ms(r.totalMs)])
    assert.deepEqual(await text('.ml-results .ml-facts b'),
      [r.generated,data.evaluated,data.rejected.length,data.consistent.length].map(String))
    const candidates = new Map([...data.rejected,...data.consistent].map(c=>[c.id,c]))
    assert.deepEqual(r.order.toSorted(),[...candidates.keys()].sort())
    const sequence = r.order.map(id=>candidates.get(id))
    assert.equal(r.firstVerified,sequence.findIndex(c=>c.consistent)+1)
    const first = sequence.slice(0,4)
    assert.deepEqual(await text('.ml-cards code'),first.map(c=>c.pseudocode))
    const statuses = await page.locator('.ml-cards svg').evaluateAll(icons=>icons.map(i=>i.getAttribute('aria-label')))
    assert.deepEqual(statuses,first.map(c=>c.consistent?'Verified':'Rejected'))
    const current = page.locator('.ml-cards [aria-current=step] code')
    await click('Next evaluation')
    assert.equal(await current.textContent(),sequence[1].pseudocode)
    assert.equal(await page.locator('.ml-replay .lab-row small').innerText(),ms(r.elapsedMs[1]))
    await get('Evaluation step').press('End')
    assert.equal(await current.textContent(),sequence.at(-1).pseudocode)
    await click('Replay evaluations')
    await click('Pause replay')
    const index = Number(await get('Evaluation step').inputValue())-1
    assert.equal(await current.textContent(),sequence[index].pseudocode)
  }

  await page.reload()
  await click('Intelligence Studio')
  const {data:info} = await read('model','ML Laboratory')
  if (info.available) {
    await page.locator('.ml-model').waitFor()
    assert.equal(await page.locator('.ml-model .lab-row b').textContent(),info.model)
    assert.deepEqual(await text('.ml-model .ml-facts b'),
      [info.trainingTasks,info.trainingRows,info.featureCount].map(n=>n.toLocaleString('en-US')))
    await page.locator('.ml-model summary').click()
    const v = info.validation
    assert.deepEqual(await text('.ml-validation dd'),
      [v.top1.toFixed(3),v.top5.toFixed(3),v.mrr.toFixed(3),v.budgetRecovery.toFixed(3),ms(v.rankMs)])
    assert.deepEqual(await text('.ml-features code'),info.importance.toSorted((a,b)=>b.value-a.value).map(f=>f.name))
    await page.locator('.ml-model summary').click()
    console.log('PASS model identity, training counts, validation and importance from server')
  } else {
    await get('Model unavailable').waitFor()
    assert.ok(await button('ML-guided').isDisabled())
    console.log('PASS unavailable model reported and ML selection disabled')
  }
  await click('Symbolic')
  await page.locator('summary').filter({hasText:'Previous edits'}).click()
  for (const a of examples) await get('Use demonstration '+a.id).check()
  const symbolic = await read('discover','Discover rules')
  assert.equal(symbolic.body.mode,'symbolic')
  assert.equal(symbolic.data.ranking.mode,'symbolic')
  await verifyOrder(symbolic.data)
  assert.deepEqual(await scene(),original)
  console.log('PASS symbolic order, counts, latency, replay and unchanged scene')

  if (info.available) {
    const pair = await read('discover','Compare methods')
    assert.deepEqual(pair.body,{...symbolic.body,mode:'ml'})
    assert.equal(pair.data.ranking.mode,'ml')
    assert.equal(pair.data.ranking.model,info.model)
    for (const key of ['consistent','rejected']) assert.deepEqual(ids(pair.data[key]),ids(symbolic.data[key]))
    await verifyOrder(pair.data)
    await click('Inspect Symbolic order')
    await verifyOrder(symbolic.data)
    await click('ML-guided')
    const rerun = await read('discover','Discover again')
    assert.deepEqual(rerun.body,pair.body)
    assert.equal(rerun.data.ranking.mode,'ml')
    assert.deepEqual(rerun.data.ranking.order,pair.data.ranking.order)
    await button('Inspect Symbolic order').waitFor({state:'detached'})
    await verifyOrder(rerun.data)
    console.log('PASS identical evidence and verdicts across modes, ML order replay and fresh ML discovery')
  } else {
    await click('Default')
    const fallback = await read('discover','Discover again')
    assert.equal(fallback.data.ranking.mode,'symbolic')
    assert.deepEqual(ids(fallback.data.consistent),ids(symbolic.data.consistent))
    console.log('PASS default search falls back to the verified symbolic candidates')
  }
  await click('Teaching')
  await page.locator('summary').filter({hasText:'Previous edits'}).click()
  await get('Use demonstration '+examples[0].id).uncheck()
  assert.ok(await button('Hypotheses').isDisabled())
  await click('Clear teaching session')
  assert.equal(await page.locator('.ml-results').count(),0)
  assert.deepEqual(await scene(),original)
  assert.deepEqual(errors.slice(initialErrors),[])
  console.log('PASS edited selection clears stale ranking, city and demonstration log preserved')
}
