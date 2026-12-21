import { Component, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource-variable/inter'
import './style.css'
import { App } from './App'
import { useEditor } from './store'

class Boundary extends Component<{children: ReactNode}> {
  state = { error: '' }
  static getDerivedStateFromError(error: Error) { return {error:error.message} }
  render() {
    if (this.state.error) return <main className="fatal">
      <h1>Workspace stopped</h1><p>{this.state.error}</p>
      <p>Check WebGL 2 and browser hardware acceleration, then reload the workspace.</p>
      <button onClick={()=>location.reload()}>Reload</button>
      <a style={{color:'#80deed'}} href="https://dk2328.github.io/PARADOX/#showcase">Open the preview without WebGL</a></main>
    return this.props.children
  }
}

void useEditor.getState().init()
createRoot(document.getElementById('root')!).render(<Boundary><App/></Boundary>)
