import { ref } from 'vue'

export const base = (import.meta.env.VITE_API_BASE || '/api').replace(/\/$/, '')
export const offline = ref(false)
export const toast = ref(null)
let toastTimer
export function notify(text, type = 'success') {
  clearTimeout(toastTimer)
  toast.value = { text, type }
  toastTimer = setTimeout(() => { toast.value = null }, 2700)
}

// Only cache read-only summaries. Orders, contact details and signatures stay out of localStorage.
const canCache = path => /^\/(weather\/current|weather\/cities|vehicles|vehicles\/\d+\/specs|chargers|analytics\/summary)$/.test(path)
export async function api(path, { method = 'GET', body, signal } = {}) {
  const key = 'yj:v1:' + base + path
  const timer = new AbortController()
  const timeout = setTimeout(() => timer.abort(), 5000)
  const abort = () => timer.abort()
  signal?.addEventListener('abort', abort, { once: true })
  let response
  try {
    response = await fetch(base + path, {
      method, signal: timer.signal, cache: 'no-store',
      ...(body !== undefined && {
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }),
    })
  } catch (err) {
    if (signal?.aborted) throw err
    offline.value = true
    if (method === 'GET' && canCache(path)) {
      try {
        const cached = localStorage.getItem(key)
        if (cached) return JSON.parse(cached)
      } catch { /* unavailable browser storage */ }
    }
    throw new Error(timer.signal.aborted ? '连接超时，请稍后重试' : '本地服务未连接，请检查 Python 服务')
  } finally {
    clearTimeout(timeout)
    signal?.removeEventListener('abort', abort)
  }
  const data = await response.json().catch(() => { throw new Error('接口返回异常，请检查服务地址') })
  offline.value = false
  if (!response.ok) throw Object.assign(new Error(data.message || '请求失败'), {status:response.status})
  if (method === 'GET' && canCache(path)) {
    try { localStorage.setItem(key, JSON.stringify(data)) } catch { /* optional cache */ }
  }
  return data
}
export const post = (path, body = {}) => api(path, { method: 'POST', body })
