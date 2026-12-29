<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import {
  CalendarCheck, CalendarDays, CarFront, ChevronRight, Clock3, History, MapPin,
  Plus, ShieldCheck, Wrench,
} from 'lucide-vue-next'
import { api, notify } from './api'
import ServiceOrder from './ServiceOrder.vue'
import ServiceSignature from './ServiceSignature.vue'

const props = defineProps({
  vehicles: { type: Array, default: () => [] },
  vehicle: Object,
  initialTab: { type: String, default: 'book' },
})
const emit = defineEmits(['changed'])
const tab = ref(props.initialTab)
const loading = ref(true)
const loadError = ref('')
const saving = ref(false)
const stations = ref([])
const plans = ref([])
const orders = ref([])
const sheet = ref(null)
const statusFilter = ref('全部')
const planPanel = ref(null)
const signaturePanel = ref(null)
const signature = ref('')
const selectedIds = ref([])
const kinds = [
  { title: '常规保养', icon: ShieldCheck },
  { title: '车辆维修', icon: Wrench },
]
const slots = Array.from({ length: 21 }, (_, i) =>
  String(8 + Math.floor(i / 2)).padStart(2, '0') + (i % 2 ? ':30' : ':00'))

function localDate(offset = 0) {
  const date = new Date()
  date.setDate(date.getDate() + offset)
  return [date.getFullYear(), date.getMonth() + 1, date.getDate()]
    .map(n => String(n).padStart(2, '0')).join('-')
}

const form = reactive({
  type: '常规保养', city: '天津市', stationId: null,
  date: localDate(1), time: '10:00', vehicleId: props.vehicle?.id,
  contact: props.vehicle?.owner || '林沐', phone: '13800000000',
})
const repair = computed(() => form.type === '车辆维修')
const cities = computed(() => [...new Set(stations.value.map(s => s.city))])
const localStations = computed(() => stations.value.filter(s => s.city === form.city))
const station = computed(() => localStations.value.find(s => s.id === form.stationId))
const car = computed(() => props.vehicles.find(v => v.id === form.vehicleId))
const selected = computed(() => plans.value.filter(p => selectedIds.value.includes(p.id)))
const price = computed(() => repair.value ? selected.value.reduce((sum, p) => sum + p.price, 0) : 299)
const duration = computed(() => Math.max(0, ...selected.value.map(p => p.days)))
const visibleOrders = computed(() => statusFilter.value === '全部' ? orders.value :
  orders.value.filter(item => item.status === statusFilter.value))
const visitDate = computed(() => form.date ? new Date(form.date + 'T12:00').toLocaleDateString(
  'zh-CN', { month: 'long', day: 'numeric', weekday: 'short' }) : '请选择日期')
const freeSlots = computed(() => {
  const taken = orders.value.filter(row => row.vehicleId === form.vehicleId && row.date === form.date &&
    ['已预约', '待支付'].includes(row.status))
  return slots.filter(t => new Date(form.date + 'T' + t) > new Date() && !taken.some(row => row.time === t))
})

watch(() => props.vehicle?.id, id => { if (id) form.vehicleId = id })
watch(localStations, list => {
  if (!list.some(s => s.id === form.stationId)) form.stationId = list[0]?.id
})
watch(freeSlots, list => {
  if (!list.includes(form.time)) form.time = list[0] ?? ''
})
// A signature confirms one specific repair plan for one car.
const signatureKey = computed(() => [form.type, form.vehicleId, ...selectedIds.value].join('/'))
watch(signatureKey, () => { signature.value = '' })

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    const [locations, options, history] = await Promise.all([
      api('/service/stations'), api('/service/plans'), api('/service/orders'),
    ])
    stations.value = locations
    plans.value = options
    orders.value = history
    if (!cities.value.includes(form.city)) form.city = cities.value[0]
    if (!car.value) form.vehicleId = props.vehicles[0]?.id
  } catch (error) {
    loadError.value = error.message
  } finally {
    loading.value = false
  }
}

function setTab(next) {
  if (tab.value === next) return
  tab.value = next
  history.replaceState(null, '', next === 'history' ? '#/service/history' : '#/service')
  statusFilter.value = '全部'
  // The canvas is unmounted while viewing history. Never reuse invisible strokes.
  signature.value = ''
  window.scrollTo(0, 0)
}
watch(() => props.initialTab, setTab)
defineExpose({ setTab })
onMounted(load)

function applyOrder(order) {
  const index = orders.value.findIndex(row => row.id === order.id)
  if (index < 0) orders.value.unshift(order)
  else orders.value[index] = order
  statusFilter.value = '全部'
  emit('changed')
}

let previousBody = ''
let requestId
async function submit() {
  if (saving.value) return
  if (repair.value && (!selected.value.length || !signature.value)) {
    const needsPlan = !selected.value.length
    const area = needsPlan ? planPanel.value : signaturePanel.value
    area?.scrollIntoView({ block: 'center', behavior: 'smooth' })
    return notify(needsPlan ? '请至少选择一项维修方案' : '请在签名区手写签名', 'error')
  }
  const body = { ...form }
  if (repair.value) Object.assign(body, { planIds: [...selectedIds.value], signature: signature.value })
  // Retry the same request after a timeout without creating another order.
  const serialized = JSON.stringify(body)
  if (serialized !== previousBody) {
    requestId = globalThis.crypto?.randomUUID?.() ?? Date.now() + '-' + Math.random()
    previousBody = serialized
  }
  saving.value = true
  try {
    const order = await api('/service/orders', { method: 'POST', body: { ...body, requestId } })
    previousBody = ''
    applyOrder(order)
    setTab('history')
    selectedIds.value = []
    form.type = '常规保养'
    await nextTick()
    if (order.status === '待支付') sheet.value.open(order, 'pay')
    else notify('预约已提交，可在维保历史中查看')
  } catch (error) {
    notify(error.message, 'error')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="svc">
    <div v-if="loading || loadError" class="svc-card empty" role="status">
      {{ loadError || '正在加载维保信息…' }}
      <button v-if="loadError" class="secondary" @click="load">重新加载</button>
    </div>

    <form v-else-if="tab === 'book'" class="booking" @submit.prevent="submit">
      <div class="svc-card form-card">
        <div class="section-title">
          <h2>维保预约</h2>
          <button class="text-link" type="button" :disabled="saving" @click="setTab('history')">
            <History :size="16" />维保历史<ChevronRight :size="15" />
          </button>
        </div>
        <fieldset :disabled="saving">
          <legend>维保类型</legend>
          <div class="kind-options">
            <button v-for="kind in kinds" :key="kind.title" type="button"
              :aria-pressed="kind.title === form.type" @click="form.type = kind.title">
              <component :is="kind.icon" :size="21" />
              {{ kind.title }}
              <span class="selection-dot" />
            </button>
          </div>
          <div class="svc-fields">
            <label>城市
              <select v-model="form.city" required>
                <option v-for="city in cities" :key="city">{{ city }}</option>
              </select>
            </label>
            <label>维保服务站
              <select v-model="form.stationId" required>
                <option v-for="item in localStations" :key="item.id" :value="item.id">{{ item.name }}</option>
              </select>
            </label>
            <label>预约日期<input v-model="form.date" type="date" :min="localDate()" required></label>
            <label>预约时间
              <select v-model="form.time" required>
                <option v-if="!freeSlots.length" value="" disabled>该日无可预约时段</option>
                <option v-for="time in freeSlots" :key="time">{{ time }}</option>
              </select>
            </label>
            <label>维保车辆
              <select v-model="form.vehicleId" required>
                <option v-for="v in vehicles" :key="v.id" :value="v.id">{{ v.model }}{{ vehicles.length > 1 ? ' · ' + v.plate : '' }}</option>
              </select>
            </label>
            <label>车牌号码<input :value="car?.plate" readonly></label>
            <label>联系人姓名
              <input v-model.trim="form.contact" required maxlength="20" autocomplete="off" pattern=".*\S.*" placeholder="请输入模拟姓名">
            </label>
            <label>联系电话
              <input v-model.trim="form.phone" type="tel" inputmode="numeric" autocomplete="off"
                required maxlength="11" pattern="1[3-9][0-9]{9}" title="请输入 11 位手机号" placeholder="请输入模拟手机号">
            </label>
          </div>
          <template v-if="repair">
            <div ref="planPanel" class="plan-panel">
              <div class="section-title">
                <strong>维修方案</strong>
                <small>更换零件，可多选</small>
              </div>
              <label v-for="p in plans" :key="p.id" class="part-option">
                <input v-model="selectedIds" type="checkbox" :value="p.id">
                <span>{{ p.part }}</span><small>{{ p.category }}</small>
                <small>{{ p.days }} 天</small><b>¥{{ p.price.toLocaleString() }}</b>
              </label>
            </div>
            <div ref="signaturePanel" class="signature-panel">
              <ServiceSignature :key="signatureKey" @change="signature = $event" />
            </div>
          </template>
        </fieldset>
      </div>
      <div class="svc-card summary">
        <div class="visit-time">
          <CalendarDays class="date-mark" :size="128" :stroke-width="1.35" />
          <span>预计到店时间</span>
          <strong>{{ form.time || '—' }}</strong>
          <span>{{ visitDate }}</span>
        </div>
        <div class="summary-content">
          <div class="summary-line">
            <MapPin :size="19" /><div><strong>{{ station?.name }}</strong><small>{{ station?.address }}</small></div>
          </div>
          <div class="summary-line">
            <CarFront :size="19" /><div><strong>{{ car?.model }}</strong><small>{{ car?.plate }}</small></div>
          </div>
          <div class="total">
            <span>{{ repair ? '维修总价' : '常规保养' }}</span>
            <b>{{ repair && !selected.length ? '待选方案' : '¥ ' + price.toLocaleString() }}</b>
          </div>
          <div v-if="repair && duration" class="cycle">
            <Clock3 :size="14" />预计维修周期 {{ duration }} 天
          </div>
          <button type="submit" class="primary submit" :disabled="saving || !freeSlots.length">
            <CalendarCheck :size="18" />{{ saving ? '提交中…' : '提交预约' }}
          </button>
          <small class="demo-hint">本地演示，请使用模拟信息{{ repair ? '和签名' : '' }}</small>
        </div>
      </div>
    </form>

    <div v-else class="svc-card history-card">
      <div class="section-title">
        <h2>维保历史 <small>共 {{ orders.length }} 条</small></h2>
        <button type="button" class="text-link" @click="setTab('book')"><Plus :size="17" />维保预约</button>
      </div>
      <div class="filters">
        <button v-for="status in ['全部', '已预约', '待支付', '已完成', '已取消']" :key="status"
          :aria-pressed="statusFilter === status" @click="statusFilter = status">{{ status }}</button>
      </div>
      <div v-if="!visibleOrders.length" class="empty">暂无{{ statusFilter === '全部' ? '' : statusFilter }}记录</div>
      <button v-for="row in visibleOrders" :key="row.id" class="order-row" @click="sheet.open(row)">
        <span class="row-icon"><component :is="row.type === '车辆维修' ? Wrench : ShieldCheck" :size="21" /></span>
        <span class="order-main"><strong>{{ row.type }}</strong><small>工单号 {{ row.id }}</small></span>
        <span class="order-visit">{{ row.date }} {{ row.time }}<small>{{ row.station }} · {{ row.plate }}</small></span>
        <b class="order-price">¥ {{ row.price.toLocaleString() }}</b>
        <span class="order-status" :data-state="row.status">{{ row.status }}</span>
        <ChevronRight class="detail-arrow" :size="18" />
      </button>
    </div>
    <ServiceOrder ref="sheet" @saved="applyOrder" />
  </div>
</template>

<style scoped>
.svc {
  container: service / inline-size;
  --svc-blue: #2864ec;
  --svc-muted: #758197;
  --svc-gap: clamp(18px, 2.2vw, 30px);
  color: #182235;
  font-size: 14px;
  line-height: 1.5;
}
.svc-card {
  background: #fff;
  border-radius: 20px;
  min-width: 0;
  padding: var(--svc-gap);
  box-shadow: 0 3px 16px rgb(36 58 97 / 4%);
}
.section-title, .text-link, .kind-options button, .summary-line, .total, .cycle,
.part-option, .filters, .visit-time, .empty {
  display: flex;
  align-items: center;
}
.section-title, .total { justify-content: space-between; gap: 8px; }
.section-title { margin-bottom: 22px; }
.section-title h2 { margin: 0; font-size: 19px; font-weight: 650; }
.section-title strong { font-size: 16px; }
.svc small { color: var(--svc-muted); font-size: 13px; font-weight: 400; }
.text-link { color: var(--svc-blue); gap: 5px; font-size: 14px; font-weight: 500; padding-block: 4px; }
.text-link:hover { color: #1549c1; }
.booking { display: grid; align-items: start; grid-template-columns: minmax(0, 1fr) 31%; gap: 22px; }
.form-card fieldset, .form-card legend { margin: 0; border: 0; min-width: 0; padding: 0; }
.form-card legend, .svc-fields label { font-weight: 500; color: #414f66; }
.svc-fields, .kind-options { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px 20px; }
.kind-options { margin: 8px 0 20px; }
.kind-options button, .svc-fields input, .svc-fields select {
  font: inherit;
  font-weight: 400;
  color: #182235;
  background: #fff;
  border: 1px solid #dfe5ee;
  border-radius: 11px;
  width: 100%;
  min-width: 0;
  transition: border-color .18s, background .18s;
}
.kind-options button { gap: 10px; padding: 0 15px; height: 58px; font-weight: 600; font-size: 15px; }
.selection-dot { height: 16px; width: 16px; border-radius: 50%; border: 1px solid #c7d0de; margin-left: auto; }
.kind-options button[aria-pressed="true"] { background: #f2f7ff; color: var(--svc-blue); border-color: var(--svc-blue); }
.kind-options button[aria-pressed="true"] .selection-dot { background: #fff; border: 5px solid var(--svc-blue); }
.svc-fields label { display: grid; min-width: 0; gap: 8px; }
.svc-fields input, .svc-fields select { height: 44px; padding: 0 12px; }
.svc-fields select { padding-left: 9px; cursor: pointer; text-overflow: ellipsis; }
.svc-fields input[readonly] { color: #68778e; background: #f6f8fb; }
.svc-fields :is(input, select):focus {
  outline: none;
  border-color: var(--svc-blue);
  box-shadow: 0 0 0 3px #2864ec12;
}
.plan-panel, .signature-panel { margin-top: 24px; padding-top: 20px; border-top: 1px solid #e8ecf3; }
.plan-panel .section-title { margin-bottom: 8px; }
.part-option { cursor: pointer; gap: 12px; padding: 10px 0; }
.part-option input { margin: 0; width: 16px; height: 16px; cursor: pointer; accent-color: var(--svc-blue); }
.part-option span { min-width: 84px; }
.part-option small + small { margin-left: auto; }
.part-option b { min-width: 68px; text-align: right; font-weight: 600; }
.part-option:hover { color: var(--svc-blue); }
.summary { padding: 0; overflow: hidden; }
@media (min-height: 690px) {
  .summary { position: sticky; top: 96px; }
}
.visit-time {
  color: #fff;
  background: linear-gradient(120deg, #255fde, #4789f6);
  isolation: isolate;
  position: relative;
  overflow: hidden;
  flex-direction: column;
  align-items: start;
  padding: 22px var(--svc-gap);
}
.date-mark { position: absolute; z-index: -1; right: -5px; bottom: -12px; transform: rotate(14deg); opacity: .16; }
.visit-time strong { font-size: 36px; line-height: 1.3; margin-block: 4px; letter-spacing: -.8px; }
.visit-time span { opacity: .93; }
.summary-content { padding: var(--svc-gap); }
.summary-line { gap: 11px; align-items: flex-start; margin-bottom: 20px; overflow-wrap: anywhere; }
.summary-line svg { flex-shrink: 0; color: var(--svc-muted); margin-top: 2px; }
.summary-line strong { font-size: 15px; font-weight: 600; }
.summary-line small, .order-row small { display: block; margin-top: 4px; }
.total { padding-top: 19px; border-top: 1px solid #e8ecf3; }
.total b { font-size: 20px; font-weight: 650; }
.cycle { font-size: 13px; color: var(--svc-muted); gap: 5px; margin-top: 5px; }
.summary .submit { width: 100%; margin-top: 20px; height: 46px; gap: 8px; }
.svc .demo-hint { text-align: center; display: block; margin-top: 13px; font-size: 12px; }
.history-card h2 small { margin-left: 5px; }
.filters { gap: 8px; margin-bottom: 20px; }
.filters button { padding: 7px 15px; border-radius: 9px; font-size: 14px; color: #66728a; }
.filters button[aria-pressed="true"] { background: #ecf3ff; color: var(--svc-blue); font-weight: 600; }
.order-row {
  display: grid;
  grid-template-columns: auto 1fr 1.5fr .5fr auto auto;
  align-items: center;
  gap: 18px;
  width: 100%;
  text-align: left;
  color: inherit;
  padding: 22px 0;
  border-top: 1px solid #e8ecf3;
  font-size: 14px;
}
.order-row:last-child { padding-bottom: 5px; }
.row-icon { width: 45px; height: 45px; display: grid; place-items: center; color: var(--svc-blue); background: #f0f5ff; border-radius: 14px; }
.order-main strong, .order-price { font-size: 16px; font-weight: 600; }
.order-main small { overflow-wrap: anywhere; }
.order-status { color: var(--svc-muted); background: #f4f6fa; font-size: 13px; padding: 4px 11px; border-radius: 8px; }
.order-status[data-state="已预约"] { color: var(--svc-blue); background: #ecf3ff; }
.order-status[data-state="待支付"] { color: #b35f0d; background: #fff4e5; }
.order-status[data-state="已完成"] { color: #148365; background: #eaf9f3; }
.detail-arrow { color: #9ba6ba; }
.order-row:hover .detail-arrow, .order-row:hover .order-main strong, .filters button:hover { color: var(--svc-blue); }
.empty { padding: 52px 8px; color: var(--svc-muted); justify-content: center; gap: 14px; flex-direction: column; }
@container service (max-width: 820px) {
  .booking { grid-template-columns: 1fr; gap: 16px; }
  .summary { position: static; }
  .visit-time { padding-block: 18px; }
  .visit-time strong { font-size: 30px; }
  .order-row { grid-template-columns: auto 1fr auto auto; gap: 6px 12px; }
  .row-icon { grid-row: 1 / span 2; }
  .order-visit { grid-row: 2; grid-column: 2; font-size: 13px; }
  .order-price { grid-column: 3; grid-row: 2; text-align: right; }
  .order-status { grid-column: 3; grid-row: 1; justify-self: end; }
  .detail-arrow { grid-column: 4; grid-row: 1 / span 2; }
}
@container service (max-width: 530px) {
  .svc-card { border-radius: 16px; }
  .section-title { margin-bottom: 16px; }
  .section-title h2 { font-size: 17px; }
  .svc-fields { grid-template-columns: 1fr; gap: 14px; }
  .svc-fields label { gap: 6px; }
  .kind-options { gap: 10px; }
  .kind-options button { height: 50px; padding: 0 6px; gap: 6px; font-size: 14px; justify-content: center; }
  .selection-dot, .row-icon { display: none; }
  .part-option { gap: 8px; font-size: 13px; }
  .part-option span { min-width: 65px; }
  .part-option b { min-width: 48px; }
  .part-option small { font-size: 12px; }
  .filters { justify-content: space-between; gap: 0; margin-bottom: 10px; }
  .filters button { padding: 7px 5px; font-size: 13px; }
  .order-row { grid-template-columns: 1fr auto auto; gap: 8px; padding-block: 18px; }
  .order-visit { grid-column: 1; }
  .order-visit small { font-size: 12px; }
  .order-status { grid-column: 2; }
  .detail-arrow { grid-column: 3; }
  .order-price { grid-column: 2 / span 2; align-self: start; font-size: 14px; }
  .order-main small { font-size: 12px; }
}
</style>
