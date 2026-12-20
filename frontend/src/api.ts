import type { Scene } from './model'

export async function request<T>(path: string, method = 'GET', data?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch('/api/' + path, {
      method, headers: data ? { 'Content-Type': 'application/json' } : {},
      body: JSON.stringify(data), signal: AbortSignal.timeout(15000),
    })
  } catch {
    throw new Error('Could not reach the local API. Check the backend and retry.')
  }
  if (response.status === 409 && !/^(programs|intelligence\/active|functions|compositions|constraints|paradox|repairs|verification)/.test(path))
    throw new Error('Another session changed this scene. Export your history before reloading.')
  if (!response.ok) {
    const reason = (await response.json().catch(() => null))?.detail
    throw new Error(typeof reason === 'string' ? reason :
      response.status >= 500 ? 'API unavailable. Start FastAPI on port 8000 and retry.' :
        'The server rejected the scene (' + response.status + '). Check the backend logs.')
  }
  return response.json()
}

async function documentRequest(path:string, method = 'GET', data?:unknown) {
  const scene = await request<Scene>(path,method,data)
  if (!Array.isArray(scene.buildings) || !Array.isArray(scene.demonstrations) || !Number.isInteger(scene.revision))
    throw new Error('Unexpected scene data from the local API.')
  return scene
}

export const api = {
  load: () => documentRequest('scene'),
  save: (scene: Scene) => documentRequest('scene', 'PUT', scene),
  reset: (revision: number) => documentRequest('reset', 'POST', { revision }),
}
