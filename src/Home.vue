<script setup>
import { computed, ref, onUnmounted } from 'vue'
import { LockKeyhole, LockKeyholeOpen, ChevronDown, ChevronRight, Zap, MapPin, Wind, Droplets, Gauge, CalendarCheck2, ClipboardList, Volume2, Lightbulb } from 'lucide-vue-next'
import { car, charger, weather, charge, orders, plate, command, show, go, pathFor, broadcast, busy, status } from './store'
import { post, notify, offline } from './api'
import Sky from './Sky.vue'

const flashing = ref('')
let timer
onUnmounted(() => clearTimeout(timer))
const controls = computed(() => {
  const c = car.value
  return [
    { key:'lock', title:'车锁', icon:c.locked ? LockKeyhole : LockKeyholeOpen, state:c.locked ? '已上锁' : '已开锁', active:!c.locked, body:{locked:!c.locked} },
    { key:'windows', title:'车窗', state:c.windows ? '已打开' : '已关闭', active:c.windows, body:{open:!c.windows} },
    { key:'trunk', title:'后备厢', state:c.trunk ? '已打开' : '已关闭', active:c.trunk, body:{open:!c.trunk} },
    { key:'horn', title:'闪灯鸣笛', icon:Volume2, state:flashing.value === 'horn' ? '鸣笛中' : '点击执行' },
    { key:'lights', title:'闪灯', icon:Lightbulb, state:flashing.value === 'lights' ? '闪灯中' : '点击执行' },
  ]
})
const openOrder = computed(() => orders.value.filter(o => o.vehicleId===car.value.id && ['待支付','已预约'].includes(o.status)).sort((a,b)=>(a.date+a.time).localeCompare(b.date+b.time))[0])
function control(action) {
  command(async () => {
    const data = await post(pathFor('/' + action.key), action.body)
    Object.assign(car.value, data)
    if (!action.body) {
      flashing.value = action.key
      clearTimeout(timer)
      timer = setTimeout(() => { flashing.value = '' }, 2200)
      notify('已' + action.title)
    } else notify(action.key==='lock' ? (data.locked ? '已上锁' : '已开锁') : action.title + (action.body.open ? '已打开' : '已关闭'))
    broadcast()
  })
}
</script>

<template>
  <section class="vehicle panel">
    <div class="panorama" :class="{flash:flashing}">
      <div class="identity">
        <button class="model" @click="show('garage')" :title="car.model"><span>{{car.model}}</span><ChevronDown :size="21" stroke-width="2.4" /></button>
        <div class="plate"><span>{{plate(car.plate)}}</span><i></i><b :class="{dormant:offline}"></b>{{offline ? '离线' : '车辆在线'}}</div>
      </div>
      <div class="metrics">
        <div>
          <strong>{{car.range}}</strong><em>km</em>
          <small><Gauge/>剩余续航</small>
        </div>
        <div>
          <strong>{{car.battery}}</strong><em>%</em>
          <small><i class="battery"><i :style="{width:car.battery+'%'}"></i></i>{{car.charging ? '正在充电' : '剩余电量'}}</small>
        </div>
      </div>
      <div class="hero-actions">
        <button class="primary" @click="car.battery >= 100 ? go('charge') : charge(100,true)" :disabled="busy">
          <Zap :size="18" fill="currentColor"/>{{car.charging ? '查看充电' : car.battery>=100 ? '充电管理' : '一键充电'}}
        </button>
        <button class="secondary" @click="show('specs')">车辆信息<ChevronRight :size="16"/></button>
      </div>
    </div>
    <div class="controls">
      <button v-for="action in controls" :key="action.key" :class="{active:action.active || flashing===action.key}"
        @click="control(action)" :disabled="busy || flashing===action.key" :aria-pressed="action.active">
        <span class="control-icon">
          <component v-if="action.icon" :is="action.icon" />
          <svg v-else-if="action.key==='windows'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round">
            <path d="M3 13.5 8 7a4 4 0 0 1 3-1.5h9a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1zM3 15h18"/>
            <path :d="car.windows?'M12 11h5':'m11 11 2-2m2 2 2-2'"/>
          </svg>
          <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round">
            <path d="m2 16.5.8-3.7q.3-1.2 4.1-1.8l2.7-3.4a2 2 0 0 1 1.5-.6H16l3.4 4 1.6.6q1 .4 1 2v3h-1.9M2 16.5h2m4 0h8M17 7l4-3M20 4h2"/>
            <circle cx="6" cy="16.5" r="2"/><circle cx="18" cy="16.5" r="2"/>
          </svg>
        </span>
        <span class="cmd-copy"><strong>{{action.title}}</strong><small>{{action.state}}</small></span>
      </button>
    </div>
  </section>
  <div class="highlights">
    <section class="panel glance sky-card">
      <div class="card-title">
        <button @click="show('city')"><MapPin :size="19"/>{{weather.city}}<ChevronDown :size="16"/></button>
        <button class="more" @click="go('weather')">七日天气<ChevronRight/></button>
      </div>
      <button class="conditions" @click="go('weather')">
        <span class="temperature">{{weather.temp}}<sup>°C</sup></span>
        <span class="condition">{{weather.condition}}<small>{{weather.low}}° ~ {{weather.high}}°</small></span>
        <Sky :condition="weather.condition"/>
      </button>
      <div class="air"><span><Droplets/>湿度 {{weather.humidity}}%</span><span><Wind/>风速 {{weather.wind}} km/h</span></div>
    </section>
    <section class="panel glance power-card">
      <div class="card-title">
        <h2>智能充电</h2>
        <button class="more" @click="go('charge','history')">充电记录<ChevronRight/></button>
      </div>
      <button v-if="charger" class="device-info" @click="go('charge')">
        <span class="device-data">
          <b><i class="dot" :class="{dormant:offline || (charger.busy && !car.charging)}"></i>{{offline ? '离线' : car.charging ? '充电中' : charger.busy ? '使用中' : '待机中'}}</b>
          <strong>{{charger.name}}</strong>
          <small v-if="car.charging && status">{{status.power}} kW · 已充 {{status.energy}} kWh</small>
          <small v-else>{{charger.location}} · {{charger.power}} kW</small>
        </span>
        <img src="/charger.png" alt=""/>
      </button>
    </section>
    <section class="panel glance service-card">
      <div class="card-title"><h2>维保服务</h2><button class="more" @click="go('service')">全部服务<ChevronRight/></button></div>
      <button class="service-link" @click="go('service')">
        <span class="service-icon"><CalendarCheck2/></span><span><strong>维保预约</strong><small>常规保养、车辆维修</small></span><ChevronRight/>
      </button>
      <button class="service-link" @click="go('service','history')">
        <span class="service-icon purple"><ClipboardList/></span><span><strong>维保历史</strong><small>{{openOrder ? openOrder.status+' · '+openOrder.date+' '+openOrder.time : '查看工单与服务记录'}}</small></span><ChevronRight/>
      </button>
    </section>
  </div>
</template>
