<script setup>
import { ref, computed, watch, onMounted, nextTick } from 'vue'
import { Plus, Zap, Square, CarFront, MapPin } from 'lucide-vue-next'
import { car, status, charger, chargers, charge, pathFor, plate, chooseCharger, busy, show, tab } from './store'
import { api } from './api'

const target = ref(100)
const history = ref([])
const error = ref('')
const records = ref(null)
const time = m => (m >= 60 ? Math.floor(m/60)+' 小时 ' : '') + m%60 + ' 分钟'
const active = computed(() => car.value.charging)
const full = computed(() => car.value.battery >= 100)
const disabled = computed(() => busy.value || !charger.value || (!active.value && (charger.value.busy || full.value || target.value <= car.value.battery)))
let read = 0
async function load() {
  const rev = ++read
  const path = pathFor('/charging/history')
  error.value = ''
  try {
    const data = await api(path)
    if (rev === read) history.value = data
  } catch (e) { error.value = e.message }
}
watch(() => [car.value.id,active.value], ([id,on],[oldId,wasOn]) => {
  if (id !== oldId || (wasOn && !on)) { target.value = 100; load() }
})
onMounted(async () => {
  await load()
  await nextTick()
  if (tab.value === 'history') records.value.scrollIntoView({block:'start'})
})
</script>

<template>
  <div class="charge-layout">
    <section class="panel current-charge">
      <div class="card-title">
        <button @click="show('garage')"><CarFront :size="21"/>{{plate(car.plate)}}</button>
        <span class="status-tag" :class="{running:active}">{{active ? '充电中' : full ? '已充满' : '未充电'}}</span>
      </div>
      <div class="charge-ring" :class="{running:active}" :style="{'--value':car.battery+'%'}">
        <div><Zap :size="25" fill="currentColor"/><strong>{{car.battery}}<small>%</small></strong><span>续航 {{car.range}} km</span></div>
      </div>
      <div class="charge-stats">
        <span><strong>{{active ? status?.power : 0}} <em>kW</em></strong>充电功率</span>
        <span><strong>{{active ? status?.energy : 0}} <em>kWh</em></strong>本次充电量</span>
        <span><strong>{{active && status ? time(status.remainingMinutes) : '—'}}</strong>预计剩余时间</span>
      </div>
    </section>
    <section class="panel device-panel" v-if="charger">
      <div class="card-title">
        <h2>我的充电桩</h2><button class="text-action" @click="show('newCharger')" :disabled="active"><Plus/>添加充电桩</button>
      </div>
      <div class="device-row">
        <img src="/charger.png" alt="" />
        <div>
          <select :value="charger.id" @change="chooseCharger(Number($event.target.value))" :disabled="active" aria-label="选择充电桩">
            <option v-for="c in chargers" :key="c.id" :value="c.id">{{c.name}}{{c.busy && c.id!==status?.chargerId ? '（使用中）' : ''}}</option>
          </select>
          <span><MapPin :size="15"/>{{charger.location}} · {{charger.power}} kW</span>
        </div>
      </div>
      <label class="target-label" for="target">目标电量 <strong>{{active ? status?.target : target}}%</strong></label>
      <input id="target" type="range" :value="active ? status?.target : target" @input="target=Number($event.target.value)" :min="Math.min(100, Math.floor(car.battery)+1)" max="100" :disabled="active || full"/>
      <button class="primary charge-switch" :class="{stop:active}" :disabled="disabled" @click="charge(target)">
        <Square v-if="active" :size="16" fill="currentColor"/><Zap v-else :size="18" fill="currentColor"/>
        {{active ? '停止充电' : full ? '电池已充满' : charger.busy ? '充电桩使用中' : '一键充电'}}
      </button>
      <small class="demo-hint">模拟充电每秒推进 2 分钟，达到目标电量后自动停止。</small>
    </section>
  </div>
  <section class="panel records" ref="records">
    <div class="card-title"><h2>充电记录</h2><button class="text-action" @click="show('newVehicle')"><Plus/>添加车辆</button></div>
    <p class="muted" v-if="error || !history.length">{{error || '暂无充电记录'}}</p>
    <article v-for="entry in history" :key="entry.id">
      <span><strong>{{entry.name}}</strong><small>{{entry.startedAt}}</small></span>
      <span>{{entry.startBattery}}% → {{entry.endBattery}}%</span>
      <span>{{entry.energy}} kWh</span>
      <span>{{time(Math.round(entry.elapsedMinutes))}}</span>
      <span class="status-tag">{{entry.status}}</span>
    </article>
  </section>
</template>
