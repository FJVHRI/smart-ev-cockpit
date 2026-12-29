<script setup>
import { ref } from 'vue'
import { PenLine, RotateCcw } from 'lucide-vue-next'

const emit = defineEmits(['change'])
const canvas = ref(null)
const hasInk = ref(false)
let activePointer = null
let lastPoint
let length = 0

// Draw in the PNG's coordinate system so resizing the page preserves the signature.
function point(event) {
  const pad = canvas.value
  const rect = pad.getBoundingClientRect()
  return [
    (event.clientX - rect.left) * pad.width / rect.width,
    (event.clientY - rect.top) * pad.height / rect.height,
  ]
}

function start(event) {
  if (event.button !== 0 || activePointer !== null) return
  activePointer = event.pointerId
  canvas.value.setPointerCapture(activePointer)
  lastPoint = point(event)
}

function move(event) {
  if (event.pointerId !== activePointer) return
  const ctx = canvas.value.getContext('2d')
  const next = point(event)
  ctx.strokeStyle = '#182235'
  ctx.lineCap = 'round'
  ctx.lineWidth = 4
  ctx.beginPath()
  ctx.moveTo(...lastPoint)
  ctx.lineTo(...next)
  ctx.stroke()
  length += Math.hypot(next[0] - lastPoint[0], next[1] - lastPoint[1])
  lastPoint = next
  hasInk.value = true
}

function finish(event) {
  if (event.pointerId !== activePointer) return
  activePointer = null
  emit('change', length >= 16 ? canvas.value.toDataURL('image/png') : '')
}

function clear() {
  const pad = canvas.value
  activePointer = null
  pad.getContext('2d').clearRect(0, 0, pad.width, pad.height)
  hasInk.value = false
  length = 0
  emit('change', '')
}
</script>

<template>
  <div class="signature">
    <div class="signature-heading">
      <strong>电子签名</strong>
      <button type="button" :disabled="!hasInk" @click="clear">
        <RotateCcw :size="14" />重新签名
      </button>
    </div>
    <div class="pad">
      <span v-if="!hasInk"><PenLine :size="17" />请在此处手写模拟签名</span>
      <canvas ref="canvas" width="1000" height="240" aria-label="电子签名"
        @pointerdown="start" @pointermove="move" @pointerup="finish"
        @pointercancel="finish" @lostpointercapture="finish" />
    </div>
  </div>
</template>

<style scoped>
.signature-heading, .signature-heading button, .pad span {
  display: flex;
  align-items: center;
  gap: 6px;
}
.signature-heading { justify-content: space-between; margin-bottom: 12px; font-size: 16px; }
.signature-heading button { font-size: 13px; color: #2864ec; }
.signature-heading button:disabled { color: #96a2b4; cursor: default; }
.pad {
  position: relative;
  overflow: hidden;
  border: 1px dashed #bdcbe3;
  background: #f8faff;
  border-radius: 12px;
}
.pad span {
  position: absolute;
  inset: 0;
  justify-content: center;
  font-size: 13px;
  color: #78869b;
  pointer-events: none;
}
canvas {
  display: block;
  width: 100%;
  min-height: 120px;
  touch-action: none;
  user-select: none;
  cursor: crosshair;
}
</style>
