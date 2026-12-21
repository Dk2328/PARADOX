import type { Scene } from './model'

export async function request<T>(path: string, method = 'GET', data?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch('/api/' + path, {
      method, headers: data ? { 'Content-Type': 'application/json' } : {},
      body: JSON.stringify(data), signal: AbortSignal.timeout(15000),
    })
  } catch {
    if (typeof document === 'undefined' || !document.querySelector('[data-temporary-demo]'))
      throw new Error('Could not reach the local API. Check the backend and retry.')
    throw new Error('The server did not respond. Check your connection and try again. The hosted demo may need a minute to wake up.')
  }
  if (response.status === 409 && !/^(programs|intelligence\/active|functions|compositions|constraints|paradox|repairs|verification)/.test(path))
    throw new Error('Another session changed this scene. Export your history before reloading.')
  if (!response.ok) {
    const reason = (await response.json().catch(() => null))?.detail
    throw new Error(typeof reason === 'string' ? reason :
      response.status >= 500 ? 'The server is temporarily unavailable (' + response.status + '). Try again in a minute.' :
        'The server rejected the request (' + response.status + '). Check the inputs and try again.')
  }
  if (!response.headers.get('content-type')?.includes('application/json'))
    throw new Error('The service returned a web page instead of project data. Wait a moment, then retry.')
  return response.json()
}

async function documentRequest(path:string, method = 'GET', data?:unknown) {
  const scene = await request<Scene>(path,method,data)
  if (!Array.isArray(scene.buildings) || !Array.isArray(scene.demonstrations) || !Number.isInteger(scene.revision))
    throw new Error('Unexpected scene data. Retry the connection before continuing.')
  return scene
}

export const api = {
  load: () => documentRequest('scene'),
  save: (scene: Scene) => documentRequest('scene', 'PUT', scene),
  reset: (revision: number) => documentRequest('reset', 'POST', { revision }),
}
