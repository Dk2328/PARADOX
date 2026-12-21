import { useEffect, useState } from 'react'
import { AlertCircle, CheckCircle2, X } from 'lucide-react'
import { dirty, selectedBuilding, useEditor } from './store'
import { Viewport } from './scene/Viewport'
import { Dialog, Header, Overlay } from './ui/Chrome'
import { Inspector } from './ui/Inspector'
import { History } from './ui/History'
import { Laboratory } from './lab/Laboratory'
import { IntelligenceStudio } from './intelligence/Studio'
import { CompositionStudio } from './composition/Studio'
import { ParadoxStudio } from './paradox/Studio'
import { Tour } from './ui/Tour'
import { api } from './api'

export function App() {
  const [panel,showPanel] = useState(innerWidth >= 760)
  const [guide,preset] = useState<{step:string}>()
  const [dialog,setDialog] = useState<'reset'|'help'|null>(null)
  const loaded = useEditor(s=>s.loaded)
  const error = useEditor(s=>s.error)
  const notice = useEditor(s=>s.notice)
  const busy = useEditor(s=>s.busy)
  const selected = useEditor(s=>s.selected)
  const lab = useEditor(s=>s.labOpen)
  const studio = useEditor(s=>s.studioOpen)
  const composition = useEditor(s=>s.compositionOpen)
  const paradox = useEditor(s=>s.paradoxOpen)
  useEffect(()=>{if(!paradox)preset(undefined)},[paradox])
  const help = ()=>setDialog('help')

  useEffect(()=>{
    const end = document.querySelector<HTMLButtonElement>('#end-demo')
    if (!loaded || !end) return
    end.hidden = false
    const finish = async () => {
      if (!window.confirm('End this temporary demo in all tabs of this browser? All temporary work will be deleted.')) return
      end.disabled = true
      try {
        await api.end()
        window.location.replace('https://dk2328.github.io/PARADOX/')
      } catch (err) {
        end.disabled = false
        useEditor.setState({error:(err as Error).message})
      }
    }
    end.addEventListener('click',finish)
    const events = ['pointerdown','keydown','wheel']
    events.forEach(name=>window.addEventListener(name,api.interact,{passive:true}))
    return ()=>{
      end.removeEventListener('click',finish)
      events.forEach(name=>window.removeEventListener(name,api.interact))
    }
  },[loaded])

  useEffect(()=>{
    if (notice) {
      const timer = window.setTimeout(()=>useEditor.setState({notice:''}),2500)
      return ()=>clearTimeout(timer)
    }
  },[notice,busy])
  useEffect(()=>{
    if (selected && innerWidth>=760) showPanel(true)
  }, [selected])
  useEffect(()=>{
    function warn(e:BeforeUnloadEvent) {
      if (dirty(useEditor.getState()) && !document.querySelector('#end-demo:disabled')) { e.preventDefault(); e.returnValue = true }
    }
    function keyboard(e:KeyboardEvent) {
      if (document.querySelector('dialog[open]')) return
      const s = useEditor.getState()
      if (!s.loaded || s.busy==='Resetting' || s.busy==='Applying') return
      if (dialog) {
        if (e.key==='Escape') setDialog(null)
        return
      }
      const key = e.key.toLowerCase()
      if ((e.ctrlKey || e.metaKey) && key==='s') {
        e.preventDefault()
        if (document.activeElement instanceof HTMLInputElement) document.activeElement.blur()
        void s.save()
        return
      }
      if (e.target instanceof HTMLInputElement && ['number','search','text'].includes(e.target.type)) return
      if (e.target instanceof HTMLTextAreaElement || e.target instanceof HTMLSelectElement) return
      if (e.repeat) return
      if (e.ctrlKey || e.metaKey) {
        if (key==='z' || key==='y') {e.preventDefault(); s.step(key==='y'||e.shiftKey?'redo':'undo')}
        if (key==='d') {e.preventDefault(); s.startPlacement(true)}
        return
      }
      if (key==='escape') s.cancel()
      if (key==='home') s.camera()
      if (key==='l') s.toggleLab()
      if (key==='i') s.toggleStudio()
      if (key==='c') s.toggleComposition()
      if (key==='p') s.toggleParadox()
      if (key==='a') s.startPlacement()
      if (key==='?') help()
      if (s.selected) {
        if (key==='delete') s.remove()
        if (key==='f') s.camera('Perspective',selectedBuilding(s))
        if (key==='v') s.tool('select')
        if (key==='g') s.tool('translate')
        if (key==='r') s.tool('rotate')
        if (key==='s') s.tool('scale')
      }
    }
    window.addEventListener('keydown',keyboard)
    window.addEventListener('beforeunload',warn)
    return ()=>{
      window.removeEventListener('keydown',keyboard)
      window.removeEventListener('beforeunload',warn)
    }
  },[dialog])

  if (!loaded) return <main className="fatal">
    <img src="/paradox.svg" alt="" width="44"/><h1>PARADOX</h1>
    <p role={error?'alert':'status'}>{error || 'Opening Harbor District…'}</p>
    {error && <button className="primary" onClick={()=>void useEditor.getState().init()}>Retry connection</button>}
    <a style={{color:'#80deed'}} href="https://dk2328.github.io/PARADOX/#showcase">Try the interactive preview · No session needed</a>
    <a style={{color:'#80deed'}} href="https://dk2328.github.io/PARADOX/#film">Watch the premium showcase · 5:22</a>
  </main>
  return <main className="studio flex flex-col" inert={busy==='Applying' || busy==='Resetting'}>
    <Header reset={()=>setDialog('reset')} help={help}/>
    <div className="workspace flex flex-1 min-h-0 relative">
      <div className="flex-1 min-w-0 flex flex-col">
        <div className="stage relative flex-1 min-h-0 overflow-hidden">
          <Viewport/>
          <Overlay reopen={panel||lab||studio||composition||paradox?undefined:()=>showPanel(true)} help={help}/>
          <Tour go={step=>preset({step})}/>
          {(error||notice) && <div role="status" className={'toast glass flex items-center gap-2 '+(error?'error':'')}>
            {error?<AlertCircle/>:<CheckCircle2/>} {error||notice}
            {error && <button className="icon" aria-label="Dismiss" onClick={()=>useEditor.setState({error:''})}><X/></button>}
          </div>}
        </div>
        <History/>
      </div>
      {paradox ? <ParadoxStudio key={guide?.step} preset={guide?.step}/> : composition ? <CompositionStudio/> : studio ? <IntelligenceStudio/> : lab ? <Laboratory/> : panel && <Inspector close={()=>showPanel(false)}/>}
    </div>
    {dialog && <Dialog kind={dialog} close={()=>setDialog(null)}/>}
    {busy==='Resetting' && <div className="scrim"/>}
  </main>
}
