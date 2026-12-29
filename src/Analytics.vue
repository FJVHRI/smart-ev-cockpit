<script setup>
import { computed, onMounted, ref } from 'vue'
import { CarFront, Files, ChartNoAxesColumn } from 'lucide-vue-next'
import { api } from './api'
const rows = ref([])
const error = ref('')
const loading = ref(true)
const table = ref(false)
const counts = ref('percent')
const totals = computed(() => rows.value.reduce((prev, r) => [prev[0]+r.total,prev[1]+r.violated,prev[2]+r.clean], [0,0,0]))
const metrics = computed(() => [
  [CarFront, '样本车辆', totals.value[0]], [Files, '有违章车辆', totals.value[1]], [ChartNoAxesColumn, '无违章车辆', totals.value[2]]
])
const series = [['violated','violationRate','违章'],['clean','cleanRate','未违章']]
const scale = computed(() => counts.value === 'percent' ? 100 : Math.max(5, Math.ceil(Math.max(...rows.value.map(d=>d.total))/5)*5))
async function load(){
  loading.value = true
  error.value = ''
  try { rows.value = await api('/analytics/summary') }
  catch(e) { error.value=e.message }
  finally { loading.value = false }
}
onMounted(load)
</script>
<template>
  <section v-if="loading || error || !totals[0]" class="panel empty-page">
    {{loading ? '正在汇总车辆数据…' : error || '暂无样本'}}
    <button v-if="!loading" class="secondary" @click="load">重新加载</button>
  </section>
  <template v-else>
    <div class="summary-grid">
      <article v-for="[icon,title,value] in metrics" :key="title" class="panel">
        <span class="service-icon"><component :is="icon"/></span>
        <span>{{title}}<strong>{{value}} <em>辆</em></strong></span>
      </article>
    </div>
    <section class="panel analysis">
      <div class="card-title"><h2>各年龄段车辆违章情况</h2>
        <div class="segment"><button :class="{chosen:counts==='percent'}" @click="counts='percent'">百分比</button><button :class="{chosen:counts==='total'}" @click="counts='total'">车辆数</button></div>
      </div>
      <div class="legend"><span v-for="[,key,name] in series" :key="key" :class="key">{{name}}</span></div>
      <div class="plot">
        <div class="axis" aria-hidden="true"><span v-for="n in 6" :key="n">{{(n-1)*scale/5}}{{counts==='percent' ? '%' : ''}}</span></div>
        <div class="cohort" v-for="row in rows" :key="row.group">
          <b>{{row.group}}</b>
          <div v-for="[num,key,label] in series" :key="key" class="bar-line" :class="key" :title="label + ' ' +row[num]+' 辆'">
            <i :style="{width:row[counts==='percent'?key:num]/scale*100+'%'}"></i>
            <span>{{counts==='percent' ? row[key].toFixed(1)+'%' : row[num]+' 辆'}}</span>
          </div>
        </div>
      </div>
      <p>按车主出生年代分组，每辆车计一次。同一车主的多辆车分别统计，同一辆车有多条违章记录也只计为一辆违章车。</p>
      <button class="text-action" @click="table=!table">{{table?'收起明细':'查看统计明细'}}</button>
      <div class="data-table" v-if="table">
        <table><thead><tr><th>年龄段</th><th>样本</th><th>违章</th><th>未违章</th><th>违章占比</th><th>未违章占比</th></tr></thead>
          <tbody><tr v-for="r in rows" :key="r.group"><td>{{r.group}}</td><td>{{r.total}}</td><td>{{r.violated}}</td><td>{{r.clean}}</td><td>{{r.violationRate.toFixed(1)}}%</td><td>{{r.cleanRate.toFixed(1)}}%</td></tr></tbody>
        </table>
      </div>
    </section>
    <small class="source">数据来自本地模拟样本，与个人车库相互独立。百分比按四舍五入保留一位小数，两项之和可能相差 0.1 个百分点。</small>
  </template>
</template>
