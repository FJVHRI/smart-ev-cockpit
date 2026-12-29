<script setup>
import { Expand, Wind, Droplets, MapPin, Monitor, ChevronDown } from 'lucide-vue-next'
import { weather, cities, changeCity, show } from './store'
import Sky from './Sky.vue'
defineProps({display:Boolean})
const dayName = (d, i) => i===0 ? '今天' : i===1 ? '明天' : '周'+'日一二三四五六'[new Date(d+'T12:00').getDay()]
async function fullscreen() {
  if (document.fullscreenElement) await document.exitFullscreen()
  else await document.documentElement.requestFullscreen()
}
</script>
<template>
  <section class="weather-panel panel" :class="{projected:display}">
    <div class="weather-main">
      <button class="weather-name" @click="display ? null : show('city')" :disabled="display"><MapPin/>{{weather.city}}<ChevronDown v-if="!display" :size="18"/></button>
      <div class="weather-now">{{weather.temp}}°<small>{{weather.condition}} <span>{{weather.low}}° ~ {{weather.high}}°</span></small></div>
      <div class="air"><span><Droplets/>湿度 {{weather.humidity}}%</span><span><Wind/>风速 {{weather.wind}} km/h</span></div>
    </div>
    <Sky :condition="weather.condition"/>
    <div class="weather-menu" v-if="!display">
      <h3>切换城市</h3>
      <div class="city-list">
        <button v-for="city in cities" :key="city" :class="{chosen:weather.city===city}" @click="changeCity(city)">{{city}}</button>
      </div>
    </div>
    <div class="screen-role" v-else><Monitor :size="20"/>天气副屏<button class="icon-button" @click="fullscreen" aria-label="切换全屏"><Expand :size="20"/></button></div>
  </section>
  <section class="panel forecast">
    <div class="card-title"><h2>未来七天</h2><small>{{ display ? '随主屏城市同步' : '本地模拟天气' }}</small></div>
    <div class="forecast-row">
      <div v-for="(day,i) in weather.forecast" :key="day.date">
        <b>{{dayName(day.date,i)}}</b>
        <small>{{day.date.slice(5).replace('-','/')}}</small>
        <Sky :condition="day.condition"/>
        <strong>{{day.low}}° ~ {{day.high}}°</strong>
        <span>{{day.condition}}</span>
      </div>
    </div>
  </section>
</template>
