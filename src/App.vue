<script setup>
import { onMounted, onUnmounted, watchEffect, computed, ref } from 'vue'
import { House, PlugZap, CalendarCheck, CloudSun, ChartNoAxesCombined, Bell, ChevronDown, CircleCheck, CircleAlert, RotateCw, WifiOff } from 'lucide-vue-next'
import { car, vehicles, page, tab, show, go, sync, refresh, pollCharge, refreshOrders, readWeather, broadcast, weather } from './store'
import { toast, offline } from './api'
import Home from './Home.vue'
import Charge from './Charge.vue'
import Service from './Service.vue'
import Weather from './Weather.vue'
import Analytics from './Analytics.vue'
import Dialogs from './Dialogs.vue'

const nav = [
  ['home','车辆总览', House, '爱车'], ['charge','智能充电', PlugZap, '充电'],
  ['service','维保服务', CalendarCheck, '服务'], ['weather','座舱天气', CloudSun, '天气'],
  ['analytics','数据分析', ChartNoAxesCombined, '分析'],
]
const title = computed(() => nav.find(n => page.value === n[0])?.[1] || '天气副屏')
const display = computed(() => page.value === 'display')
const loading = ref(true)
const service = ref(null)
const navigate = key => {
  if (key === page.value && key === 'service') service.value?.setTab('book')
  go(key)
}
watchEffect(() => { document.title = '驭境智联 · ' + title.value })
let interval, ticks = 0
async function start() {
  loading.value = true
  await sync()
  loading.value = false
}
function tick() {
  if (document.hidden && !display.value) return
  ++ticks
  if (offline.value) {
    if (ticks % 4 === 0) sync()
    return
  }
  if (display.value) { if (ticks % 2 === 0) readWeather(); return }
  if (ticks % 8 === 0) {
    refresh()
    readWeather()
    refreshOrders()
  } else pollCharge()
}
function visible() { if (!document.hidden) sync() }
onMounted(() => {
  start()
  interval = setInterval(tick, 1000)
  document.addEventListener('visibilitychange', visible)
})
onUnmounted(() => { clearInterval(interval); document.removeEventListener('visibilitychange', visible) })
</script>

<template>
  <header v-if="!display" class="site-head">
    <div class="wrap bar">
      <a class="brand" href="#/home"><img src="/mark.svg" alt="" />驭境智联</a>
      <nav aria-label="主导航">
        <a v-for="[key, text, icon, short] in nav" :key="key" :href="'#/'+key"
          :class="{ current: page === key }" :aria-current="page === key ? 'page' : null" @click.prevent="navigate(key)">
          <component :is="icon" :size="22"/><span>{{text}}</span><small>{{short}}</small>
        </a>
      </nav>
      <div class="user-actions" v-if="car">
        <button class="bell icon-button" aria-label="车辆动态" title="车辆动态" @click="show('events')"><Bell :size="21"/></button>
        <i class="divider"></i>
        <button class="user" @click="show('garage')" aria-label="我的车库">
          <img src="/avatar.svg" alt="" /><span>{{car.owner}}</span><ChevronDown :size="15"/>
        </button>
      </div>
    </div>
  </header>
  <main class="wrap" :class="{display}">
    <div v-if="offline" class="offline" role="status"><WifiOff :size="17"/>本地服务离线，当前为上次读取的数据<button @click="sync">重连</button></div>
    <section v-if="!car || !weather" class="panel empty-page">
      <RotateCw v-if="loading" class="spin"/><p>{{ loading ? '正在连接座舱…' : '无法读取数据，请确认已启动本地服务' }}</p>
      <button v-if="!loading" class="primary" @click="start">重新连接</button>
    </section>
    <template v-else>
      <div class="page-title" v-if="!['home','display'].includes(page)">
        <h1>{{title}}</h1>
        <button v-if="page === 'charge' || page === 'service'" class="change-car" @click="show('garage')">{{car.model}} <ChevronDown :size="16" /></button>
        <a v-if="page === 'weather'" class="secondary" href="#/display" target="_blank" rel="noopener"><CloudSun :size="18"/>打开天气副屏</a>
      </div>
      <Home v-if="page==='home'"/>
      <Charge v-if="page==='charge'"/>
      <Service v-if="page==='service'" ref="service" :vehicles="vehicles" :vehicle="car" :initial-tab="tab || 'book'"
        @changed="refreshOrders();broadcast('orders')"/>
      <Weather v-if="page==='weather' || display" :display="display"/>
      <Analytics v-if="page==='analytics'"/>
      <Dialogs />
    </template>
  </main>
  <Transition name="toast">
    <div v-if="toast" class="notice" role="status"><CircleAlert v-if="toast.type==='error'" color="#ff9c8b"/><CircleCheck v-else color="#5fe8bc"/>{{toast.text}}</div>
  </Transition>
</template>
