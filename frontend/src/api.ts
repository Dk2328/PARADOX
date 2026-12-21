import type { Scene } from './model'

let generation = ''
let lastUse = 0

export async function request<T>(path: string, method = 'GET', data?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch('/api/' + path, {
      method, headers: {
        ...(data ? { 'Content-Type': 'application/json' } : {}),
        ...(generation ? { 'X-Demo-Generation': generation } : {}),
      },
      body: JSON.stringify(data), signal: AbortSignal.timeout(15000),
    })
  } catch {
    if (typeof document === 'undefined' || !document.querySelector('[data-temporary-demo]'))
      throw new Error('Could not reach the local API. Check the backend and retry.')
    throw new Error('The server did not respond. Check your connection and try again. The hosted demo may need a minute to wake up.')
  }
  if (response.status === 409 && !/^(session|programs|intelligence\/active|functions|compositions|constraints|paradox|repairs|verification)/.test(path))
    throw new Error('Another session changed this scene. Export your history before reloading.')
  if (!response.ok) {
    if (response.status === 401 && generation) {
      lastUse = Infinity
      const label = document.getElementById('demo-status')
      if (label) label.textContent = 'Session ended · '
      const end = document.getElementById('end-demo')
      if (end) end.hidden = true
      const reload = document.getElementById('new-demo')
      if (reload) reload.hidden = false
    }
    const reason = (await response.json().catch(() => null))?.detail
    throw new Error(typeof reason === 'string' ? reason :
      response.status >= 500 ? 'The server is temporarily unavailable (' + response.status + '). Try again in a minute.' :
        'The server rejected the request (' + response.status + '). Check the inputs and try again.')
  }
  if (!response.headers.get('content-type')?.includes('application/json'))
    throw new Error('The service returned a web page instead of project data. Wait a moment, then retry.')
  if (path === 'scene' && method === 'GET') generation = response.headers.get('X-Demo-Generation') || ''
  lastUse = Date.now()
  return response.json()
}

async function documentRequest(path:string, method = 'GET', data?:unknown) {
  const scene = await request<Scene>(path,method,data)
  if (!Array.isArray(scene.buildings) || !Array.isArray(scene.demonstrations) || !Number.isInteger(scene.revision))
    throw new Error('Unexpected scene data. Retry the connection before continuing.')
  return scene
}

// Serialize first opens until the browser has stored the HttpOnly cookie.
function inBrowserSession<T>(work: () => Promise<T>) {
  if (typeof document !== 'undefined' && document.querySelector('[data-temporary-demo]') && navigator.locks)
    return navigator.locks.request('paradox-demo-session', work)
  return work()
}

export const api = {
  load: () => inBrowserSession(() => documentRequest('scene')),
  end: () => inBrowserSession(() => request('session', 'DELETE')),
  interact: (event: Event) => {
    // Camera and inspector edits can be entirely local. Idle tabs send nothing.
    if (!generation || !event.isTrusted || document.hidden || Date.now() - lastUse < 45000) return
    lastUse = Date.now()
    void request('session').catch(() => {})
  },
  save: (scene: Scene) => documentRequest('scene', 'PUT', scene),
  reset: (revision: number) => documentRequest('reset', 'POST', { revision }),
}
