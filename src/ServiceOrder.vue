<script setup>
import { computed, nextTick, ref } from 'vue'
import { CreditCard, FileText, X, CalendarX2 } from 'lucide-vue-next'
import { api, notify } from './api'

const emit = defineEmits(['saved'])
const dialog = ref(null)
const order = ref(null)
const view = ref('detail')
const message = ref('')
const busy = ref(false)
const paying = computed(() => view.value === 'pay')
const canceling = computed(() => view.value === 'cancel')
const pending = computed(() => order.value?.status === '待支付')

async function open(row, mode = 'detail') {
  order.value = row
  view.value = mode
  message.value = ''
  await nextTick()
  dialog.value.showModal()
  if (mode === 'detail') {
    // Fetch the signature only when needed. An old response must not replace a newer order.
    try {
      const data = await api('/service/orders/' + row.id)
      if (order.value?.id === row.id && view.value === 'detail') order.value = data
    } catch (error) {
      if (order.value?.id === row.id && view.value === 'detail') message.value = error.message
    }
  }
}

function switchView(mode) {
  message.value = ''
  view.value = mode
}

async function save() {
  if (busy.value) return
  busy.value = true
  message.value = ''
  try {
    const saved = await api('/service/orders/' + order.value.id + '/' + view.value, {
      method: 'POST', body: {},
    })
    dialog.value.close()
    emit('saved', saved)
    notify(paying.value ? '模拟支付成功，预约已确认' : '预约已取消')
  } catch (error) {
    message.value = error.message
  } finally {
    busy.value = false
  }
}

defineExpose({ open })
</script>

<template>
  <dialog ref="dialog" aria-labelledby="order-title" @cancel="busy && $event.preventDefault()">
    <div v-if="order" class="order-sheet">
      <div class="sheet-heading">
        <component :is="paying ? CreditCard : canceling ? CalendarX2 : FileText" :size="21" />
        <strong id="order-title">{{ paying ? '模拟支付' : canceling ? '取消预约' : '工单详情' }}</strong>
        <button type="button" aria-label="关闭" :disabled="busy" @click="dialog.close()"><X :size="21" /></button>
      </div>
      <div class="order-amount">
        <span>{{ paying ? '应付金额' : order.type + ' · ' + order.status }}</span>
        <b>¥ {{ order.price.toLocaleString() }}</b>
      </div>
      <dl>
        <dt>工单号</dt><dd>{{ order.id }}</dd>
        <dt>维保车辆</dt><dd>{{ order.model }} · {{ order.plate }}</dd>
        <dt>服务站</dt><dd>{{ order.station }}</dd>
        <dt>预约时间</dt><dd>{{ order.date }} {{ order.time }}</dd>
        <dt>联系人</dt><dd>{{ order.contact }} · {{ order.phone }}</dd>
        <template v-if="order.plans?.length">
          <dt>维修方案</dt>
          <dd>
            <div v-for="item in order.plans" :key="item.id">{{ item.part }} · ¥{{ item.price }}</div>
          </dd>
          <dt>维修周期</dt><dd>{{ order.days }} 天</dd>
        </template>
        <template v-if="view === 'detail' && order.signature">
          <dt>电子签名</dt><dd><img :src="order.signature" alt="工单签名"></dd>
        </template>
      </dl>
      <p v-if="paying">仅模拟支付流程，不会发生实际扣款。</p>
      <p v-if="canceling">确认取消该预约？取消后可重新预约。</p>
      <p v-if="message" class="sheet-error" role="alert">{{ message }}</p>
      <div v-if="view === 'detail'" class="sheet-actions">
        <button v-if="pending || order.status === '已预约'" class="secondary" @click="switchView('cancel')">取消预约</button>
        <button v-if="pending" class="primary" @click="switchView('pay')">去支付</button>
        <button v-else class="primary" @click="dialog.close()">关闭</button>
      </div>
      <div v-else class="sheet-actions">
        <button class="secondary" :disabled="busy" @click="paying ? dialog.close() : switchView('detail')">
          {{ paying ? '稍后支付' : '保留预约' }}
        </button>
        <button class="primary" :class="{ danger: canceling }" :disabled="busy" @click="save">
          {{ busy ? '处理中…' : paying ? '确认模拟支付' : '确认取消' }}
        </button>
      </div>
    </div>
  </dialog>
</template>

<style scoped>
dialog {
  position: fixed;
  inset: 0;
  margin: auto;
  width: min(448px, 92vw);
  max-height: 90dvh;
  padding: 0;
  border: 0;
  border-radius: 20px;
  color: #182235;
  background: #fff;
  box-shadow: 0 24px 90px #0a234d35;
}
dialog::backdrop { background: #11203c60; backdrop-filter: blur(4px); }
.order-sheet { padding: clamp(19px, 4vw, 28px); }
.sheet-heading, .sheet-actions { display: flex; align-items: center; gap: 10px; }
.sheet-heading { color: #2864ec; }
.sheet-heading strong { font-size: 18px; color: #182235; }
.sheet-heading button { display: grid; margin-left: auto; color: #758197; padding: 5px; }
.order-amount { background: #f1f6ff; padding: 20px; margin-top: 20px; text-align: center; border-radius: 14px; }
.order-amount span, dt, p { color: #65728a; font-size: 13px; }
.order-amount b { display: block; font-size: 32px; margin-top: 5px; }
dl { display: grid; grid-template-columns: auto 1fr; gap: 12px 16px; font-size: 14px; line-height: 1.55; margin: 20px 0; }
dd { margin: 0; text-align: right; overflow-wrap: anywhere; }
img { width: 100%; max-width: 225px; border-radius: 8px; background: #f7f9fc; }
p { margin: 8px 0; }
.sheet-error { color: #c03535; }
.sheet-actions { margin-top: 20px; }
.sheet-actions button { flex: 1; min-width: 0; padding-inline: 5px; }
.sheet-actions .danger { background: #cb4747; color: white; }
</style>
