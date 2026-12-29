import { ref, computed } from 'vue'
import { api, post, notify, offline } from './api'

export const vehicles = ref([])
export const vehicleId = ref(Number(localStorage.getItem('yj:vehicle')) || 1)
export const car = computed(() => vehicles.value.find(c => c.id === vehicleId.value) || vehicles.value[0])
export const chargers = ref([])
export const weather = ref(null)
export const cities = ref([])
export const orders = ref([])
export const status = ref(null)
export const selectedCharger = ref(Number(localStorage.getItem('yj:charger')) || 1)
export const charger = computed(() => chargers.value.find(d => d.id === (status.value?.chargerId || selectedCharger.value)) || chargers.value[0])
export const busy = ref(false)
export const modal = ref('')
export const show = name => { modal.value = name }
export const plate = text => text.slice(0, 2) + '·' + text.slice(2)
export const pathFor = path => '/vehicles/' + car.value.id + path

const pages = ['home', 'charge', 'service', 'weather', 'analytics', 'display']
const getPage = () => location.hash.replace(/^#\//, '').split('/')[0]
export const page = ref(pages.includes(getPage()) ? getPage() : 'home')
export const tab = ref(location.hash.split('/')[2])
export function go(name, section) {
  show('')
  location.hash = '/' + name + (section ? '/' + section : '')
}
window.addEventListener('hashchange', () => {
  show('')
  page.value = pages.includes(getPage()) ? getPage() : 'home'
  tab.value = location.hash.split('/')[2]
  window.scrollTo(0, 0)
})

// Ignore in-flight reads whenever a command or a vehicle change supersedes them.
let revision = 0
let weatherRev = 0
let ordersRev = 0
const channel = 'BroadcastChannel' in window ? new BroadcastChannel('yj:sync') : null
export function broadcast(type = 'vehicles') {
  channel?.postMessage(type)
}
if (channel) channel.onmessage = ({data}) => {
  if (data === 'weather') readWeather()
  else if (data === 'orders') refreshOrders()
  else refresh()
}
export async function readWeather() {
  if (busy.value) return
  const rev = ++weatherRev
  try {
    const data = await api('/weather/current')
    if (rev === weatherRev) weather.value = data
  } catch { /* keep last read and show offline banner */ }
}
export async function changeCity(city) {
  if (!city || city === weather.value?.city || busy.value) return
  await command(async () => {
    ++weatherRev
    weather.value = await post('/weather/current', {city})
    ++weatherRev
    broadcast('weather')
    notify('已切换至' + city)
  })
}
export async function refreshOrders() {
  const rev = ++ordersRev
  try {
    const rows = await api('/service/orders')
    if (rev === ordersRev) orders.value = rows
  } catch { /* retain previous snapshot */ }
}
function updateCharge(data) {
  status.value = data
  Object.assign(car.value, { battery: data.battery, range: data.range, charging: data.charging })
}
export async function refresh() {
  if (busy.value) return
  const rev = ++revision
  try {
    const [list, devices] = await Promise.all([api('/vehicles'), api('/chargers')])
    if (rev !== revision) return
    vehicles.value = list
    chargers.value = devices
    if (!offline.value) {
      const data = await api(pathFor('/charging'))
      if (rev === revision) updateCharge(data)
    }
  } catch (err) {
    if (!offline.value) notify(err.message, 'error')
  }
}
export async function sync() {
  await Promise.all([refresh(), readWeather(), refreshOrders(),
    api('/weather/cities').then(v => { cities.value = v }).catch(() => {})])
}
export async function pollCharge() {
  if (!car.value?.charging || busy.value || offline.value) return
  const rev = revision
  try {
    const data = await api(pathFor('/charging'))
    if (rev !== revision) return
    updateCharge(data)
    if (!data.charging) {
      notify('已达到目标电量，充电结束')
      refresh()
    }
  } catch { /* try again on next refresh */ }
}
export async function command(action) {
  if (busy.value) return
  if (offline.value) return notify('本地服务离线，暂时无法操作', 'error')
  ++revision
  busy.value = true
  try { await action() }
  catch (e) { notify(e.message, 'error') }
  finally {
    busy.value = false
    refresh()
  }
}
export function chooseVehicle(id) {
  ++revision
  vehicleId.value = id
  localStorage.setItem('yj:vehicle', id)
  status.value = null
  show('')
  refresh()
}
export function chooseCharger(id) {
  selectedCharger.value = id
  localStorage.setItem('yj:charger', id)
}
export async function charge(target = 100, quick = false) {
  if (quick && car.value.charging) return go('charge')
  await command(async () => {
    const stop = car.value.charging
    const data = await post(pathFor('/charging/' + (stop ? 'stop' : 'start')),
      stop ? {} : {chargerId: charger.value.id, target})
    updateCharge(data)
    if (stop) notify('充电已停止，本次充入 ' + data.energy + ' kWh')
    else notify('已开始充电')
    broadcast()
    if (quick) go('charge')
  })
}
