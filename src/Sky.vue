<script setup>
import { Cloud, CloudRain, CloudSnow } from 'lucide-vue-next'
defineProps({condition:String})
</script>
<template>
  <span class="sky-symbol">
    <img v-if="condition==='晴间多云'" src="/weather.png" alt="" />
    <i v-else-if="condition==='晴'" class="sunball"></i>
    <component v-else :is="condition.includes('雨') ? CloudRain : condition.includes('雪') ? CloudSnow : Cloud" stroke-width="1.25" :fill="condition==='阴'?'#bed1e4':'#f8fbff'"/>
  </span>
</template>
