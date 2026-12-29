<script setup>
import { ref, watch, nextTick } from 'vue'
import { X, Plus, Check, CarFront, BatteryCharging, Info, Cpu, CircleDot, Disc3 } from 'lucide-vue-next'
import { modal, show, vehicles, car, plate, chooseVehicle, pathFor, command, busy, chargers, chooseCharger, broadcast, cities, weather, changeCity } from './store'
import { api, post, notify } from './api'

const titles = { garage:'我的车库', newVehicle:'添加车辆', newCharger:'添加充电桩', events:'车辆动态', specs:'车辆信息', city:'切换城市' }
const icons = [Info, Cpu, BatteryCharging, CarFront, CircleDot, Disc3]
const dialog = ref(null)
const items = ref([])
const form = ref({})
const error = ref('')
const loading = ref(false)

watch(modal, async name => {
  if (!name) return dialog.value.close()
  form.value = name === 'newVehicle' ? { model:'', brand:'', plate:'' } : { name:'', location:'', power:7 }
  error.value = ''
  await nextTick()
  if (!dialog.value.open) dialog.value.showModal()
  dialog.value.scrollTop = 0
  if (name === 'specs' || name === 'events') {
    loading.value = true
    try {
      const data = await api(pathFor('/' + name))
      if (modal.value === name) items.value = data
    } catch(e) { error.value = e.message }
    finally { loading.value = false }
  }
})
function submit() {
  error.value = ''
  command(async () => {
    try {
      const body = { ...form.value }
      if (modal.value === 'newVehicle') {
        if (!body.brand) delete body.brand
        const data = await post('/vehicles', body)
        vehicles.value.push(data)
        chooseVehicle(data.id)
        notify('已添加并切换至 ' + data.model)
      } else {
        if (!body.location) delete body.location
        const device = await post('/chargers', body)
        chargers.value.push(device)
        chooseCharger(device.id)
        show('')
        notify('充电桩已添加')
      }
      broadcast()
    } catch (e) { error.value = e.message }
  })
}
</script>

<template>
  <dialog ref="dialog" class="sheet" :class="{wide:modal==='specs'}" @click.self="show('')" @cancel.prevent="show('')" :aria-label="titles[modal]">
    <div class="sheet-inner">
      <div class="sheet-head">
        <h2>{{titles[modal]}}</h2><button class="icon-button" aria-label="关闭" @click="show('')"><X :size="20"/></button>
      </div>
      <p v-if="error" class="form-error" role="alert">{{error}}</p>
      <template v-if="modal==='garage'">
        <button v-for="v in vehicles" :key="v.id" class="select-car" :class="{chosen:v.id===car.id}" @click="chooseVehicle(v.id)">
          <CarFront/><span><strong>{{v.model}}</strong><small>{{plate(v.plate)}} · {{v.range}} km</small></span><Check v-if="v.id===car.id"/>
        </button>
        <button class="outline-add" @click="show('newVehicle')"><Plus/>添加车辆</button>
      </template>
      <form v-else-if="['newVehicle','newCharger'].includes(modal)" class="fields" @submit.prevent="submit">
        <template v-if="modal==='newVehicle'">
          <label>品牌<input v-model.trim="form.brand" placeholder="例如 曜行" maxlength="32" /></label>
          <label>车辆名称<input v-model.trim="form.model" required placeholder="例如 曜行 S7" maxlength="32" /></label>
          <label>车牌号码<input v-model.trim="form.plate" required placeholder="例如 津AD12345" maxlength="12" /></label>
          <small>演示车辆共用示意图和基础参数，车控与充电记录独立保存。</small>
        </template>
        <template v-else>
          <label>充电桩名称<input v-model.trim="form.name" required maxlength="32" placeholder="例如 公司充电桩" /></label>
          <label>安装位置<input v-model.trim="form.location" maxlength="48" placeholder="例如 地下车库 B1"/></label>
          <label>额定功率 (kW)<input v-model.number="form.power" type="number" min="1" max="180" step="0.1" required /></label>
        </template>
        <button class="primary" :disabled="busy">确认添加</button>
      </form>
      <div v-else-if="modal==='city'" class="city-list">
        <button v-for="name in cities" :key="name" :class="{chosen:weather.city===name}" @click="changeCity(name);show('')">{{name}}</button>
      </div>
      <p v-else-if="loading" class="muted">加载中…</p>
      <div v-else-if="modal==='specs' && !error">
        <div class="spec-car">{{car.model}} · {{plate(car.plate)}} · 总里程 {{car.mileage.toLocaleString()}} km</div>
        <div class="spec-grid">
          <section v-for="(group,i) in items" :key="group.title">
            <h3><component :is="icons[i]" :size="19"/>{{group.title}}</h3>
            <div v-for="item in group.items" :key="item.label"><span>{{item.label}}</span>{{item.value}}</div>
          </section>
        </div>
      </div>
      <div v-else-if="modal==='events' && !error" class="timeline">
        <div class="spec-car">{{car.model}} · {{plate(car.plate)}}</div>
        <p v-if="!items.length">暂无动态</p>
        <div v-for="item in items" :key="item.id" class="event"><strong>{{item.action}}</strong><time>{{item.createdAt}}</time></div>
      </div>
    </div>
  </dialog>
</template>
