<script setup lang="ts">
import {computed, ref, watch} from 'vue'
import {ArrowRight,Search} from 'lucide-vue-next'
import {fmt} from './store'
import type {Row} from './api'

const props=defineProps<{events:Row[]}>()
const query=ref(''),version=ref(''),limit=ref(30)
const versions=computed(()=>[...new Set(props.events.map(x=>x.version).filter(Boolean))])
const found=computed(()=>props.events.filter(e=>
  (!version.value||String(e.version)===version.value)&&
  [e.action,e.actor_name,e.role,e.before_ref,e.after_ref,fmt(e.at)].join(' ').toLowerCase().includes(query.value.trim().toLowerCase())))
watch([query,version],()=>limit.value=30)
</script>
<template>
<div class="stack">
  <div class="line"><h3>操作记录</h3><small role="status">共 {{found.length}} 条 · 最近在前</small></div>
  <div v-if="events.length>=5||versions.length>1" class="find">
    <label><Search :size="15"/><input v-model="query" aria-label="搜索操作记录" type="search" placeholder="搜索操作、经办人或日期"></label>
    <select v-if="versions.length>1" v-model="version" aria-label="筛选历史版本">
      <option value="">全部版本</option><option v-for="v in versions" :key="v" :value="String(v)">标准 V{{v}}</option>
    </select>
  </div>
  <div v-if="found.length" class="timeline">
    <div v-for="e in found.slice(0,limit)" :key="e.id">
      <div class="line event"><b>{{e.action}}</b><small>{{fmt(e.at)}}</small></div>
      <p class="actor">{{e.actor_name||'系统'}}<span v-if="e.role"> · {{e.role}}</span>
        <small v-if="e.version">标准 V{{e.version}}<span v-if="e.file_version"> · 原件 V{{e.file_version}}</span></small>
      </p>
      <p class="transition" v-if="e.before_ref||e.after_ref">
        <span v-if="e.before_ref&&e.before_ref!==e.after_ref">{{e.before_ref}}</span>
        <ArrowRight v-if="e.before_ref&&e.after_ref&&e.before_ref!==e.after_ref" :size="13"/>
        <span>{{e.after_ref}}</span>
      </p>
    </div>
  </div>
  <p v-else-if="events.length" class="empty">没有匹配的记录。<button class="link" @click="query=version=''">清空筛选</button></p>
  <p v-else class="sub">暂无可查看的历史。</p>
  <button v-if="limit<found.length" @click="limit+=30">查看更早记录（剩余 {{found.length-limit}} 条）</button>
</div>
</template>
<style scoped>
.find{display:flex;gap:12px}
.find label{position:relative;flex:1}
.find label svg{position:absolute;top:50%;left:12px;transform:translateY(-50%);color:var(--sub)}
.find input{padding-left:35px}
.find select{width:120px}
.event{gap:4px 10px}
.actor,.transition{font-size:13px;display:flex;flex-wrap:wrap;align-items:center;gap:6px}
.actor small{margin-left:auto}
.transition>span:last-child{color:var(--ink)}
@media(max-width:540px){.find{flex-wrap:wrap;gap:8px}.find label{flex-basis:100%}.find select{width:100%}.actor small{flex-basis:100%}}
</style>
