<script setup lang="ts">
import {ref,watch} from 'vue'
import {ArrowUpRight,ChevronLeft,ChevronRight,RefreshCw,X} from 'lucide-vue-next'
import {api,type Row} from '../api'
import {fmt,go} from '../store'

const props=defineProps<{job:Row}>()
const version=ref(''),action=ref(''),data=ref<Row>(),selected=ref<Row>(),records=ref<Row>()
const page=ref(1),error=ref(''),loading=ref(false)
let ticket=0
async function read(group?:Row,n=1){
  const t=++ticket
  const params=new URLSearchParams({action:action.value,page:String(n)})
  if(group||version.value)params.set('version',String(group?.version||version.value))
  if(group)params.set('item',group.id)
  records.value=undefined
  selected.value=group
  error.value=''
  loading.value=true
  page.value=n
  if(!group)data.value=undefined
  try{
    const x=await api('/jobs/'+props.job.id+'/reason-'+(group?'records':'summary')+'?'+params)
    if(t!==ticket)return
    if(group)records.value=x
    else data.value=x
  }catch(e:any){
    if(t===ticket){
      error.value=e.message
      if(e.status===403||e.status===404)data.value=undefined
    }
  }finally{if(t===ticket)loading.value=false}
}
watch([version,action],()=>read(),{immediate:true})
</script>
<template>
<div class="stack" :aria-busy="loading">
  <div class="filters-row">
    <select v-model="version" aria-label="筛选标准版本">
      <option value="">全部版本</option><option v-for="s in job.standards" :key="s.id" :value="s.version">标准 V{{s.version}}</option>
    </select>
    <select v-model="action" aria-label="筛选退回动作">
      <option value="">全部动作</option><option v-for="a in ['不选送','退回补充','不选择','面试未通过']" :key="a">{{a}}</option>
    </select>
  </div>
  <p v-if="error" role="alert" class="error line">{{error}}<button @click="read(data?selected:undefined,page)"><RefreshCw :size="14"/>重试</button></p>
  <p v-if="loading&&!data" class="sub" role="status">正在读取原因统计…</p>
  <template v-if="data">
    <div class="line"><b>共 {{data.total}} 次处理</b>
      <span class="badge gray">{{data.anonymous?'仅展示本岗位匿名统计':'当前角色可见记录'}}</span>
    </div>
    <small v-if="data.total">一次处理可选择多项原因，每个条目单独计数。</small>
    <div v-else class="empty">暂无匹配的退回记录。<button class="link" v-if="action||version" @click="action=version=''">清空筛选</button></div>
    <div v-for="g in data.groups" :key="g.version+'-'+g.id" class="group">
      <div class="line">
        <span>V{{g.version}} · {{g.label}}</span><b>{{g.count}} 次</b>
        <button v-if="!data.anonymous" class="link" :aria-expanded="selected===g" @click="selected===g?selected=undefined:read(g)">{{selected===g?'收起记录':'查看记录'}}</button>
      </div>
      <progress :value="g.count" :max="data.total" :aria-label="g.label+'涉及次数'"/>
      <div v-if="selected===g" class="stack drill">
        <p role="status" v-if="loading">正在读取…</p>
        <template v-else-if="records">
          <div class="inset" v-for="r in records.records" :key="r.id">
            <div class="line"><button class="link" @click="go('/applications/'+r.application_id)">{{r.candidate}}<ArrowUpRight :size="13"/></button><small>{{fmt(r.at)}}</small></div>
            <p>{{r.actor}} · {{r.action}}</p><p class="wrap sub">{{r.opinion||'未记录'}}</p>
          </div>
          <p v-if="!records.total" class="sub">暂无可见的处理记录。</p>
          <div class="actions" v-if="records.total>20">
            <button :disabled="page===1" @click="read(g,page-1)"><ChevronLeft :size="14"/>上一页</button>
            <small>{{page}} / {{Math.ceil(records.total/20)}}</small>
            <button :disabled="page*20>=records.total" @click="read(g,page+1)">下一页<ChevronRight :size="14"/></button>
          </div>
          <button v-if="records.total>5" class="link" @click="selected=undefined"><X :size="14"/>收起记录</button>
        </template>
      </div>
    </div>
  </template>
</div>
</template>
<style scoped>
.filters-row{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.group .line>span{flex:1}
.group .line{gap:8px}
.group progress{height:4px;margin-bottom:0}
.drill{margin-top:12px;font-size:13px}
.drill p{margin-top:4px}
</style>
