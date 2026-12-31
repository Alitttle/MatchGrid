<script setup lang="ts">
import {computed} from 'vue'
import {ArrowRight, CalendarDays} from 'lucide-vue-next'
import {board, bottleneck, desk, filters, fmt, go, loading, role} from '../store'
import {inProgress, tasks, waitGroup, waitGroups} from '../workflow'
const counts=computed(()=>{
  const map=new Map<string,number>()
  for(const t of tasks.value){
    const key=waitGroup(t)
    map.set(key,(map.get(key)||0)+1)
  }
  map.set('',tasks.value.length)
  return map
})
const groups=computed(()=>waitGroups.filter(g=>g.id!=='unknown'||filters.age==='unknown'||counts.value.has(g.id)))
const overview=computed(()=>bottleneck.value&&role.value!=='dept')
const date=computed(()=>fmt(board.value.server_time).slice(5,10).replace('-',' / '))
function pick(id:string){
  if(filters.age!==id)desk.picked=''
  filters.age=id
  bottleneck.value=false
}
</script>
<template>
<div class="track" :class="{overview}">
  <span class="date" :title="fmt(board.server_time)+' · '+board.timezone"><CalendarDays :size="15"/>{{date||'—'}}</span>
  <span class="track-name">{{overview?'招聘卡点':'等待时长'}}</span>
  <div v-if="!overview" role="group" aria-label="按等待时长筛选我的待办" class="choices"
       :style="{'--steps':groups.length,'--position':groups.findIndex(g=>g.id===filters.age)}">
    <i aria-hidden="true"/>
    <button v-for="g in groups" :key="g.id" :aria-pressed="g.id===filters.age" :disabled="loading||(!counts.has(g.id)&&filters.age!==g.id)"
       @click="pick(g.id)" :aria-label="g.label+'，'+(counts.get(g.id)||0)+' 项待办'">
      {{g.label}}<b>{{counts.get(g.id)||0}}</b>
    </button>
  </div>
  <div v-else class="all-progress">
    <span>进行中应聘 <b>{{inProgress.length}}</b> 份</span>
    <button @click="bottleneck=false">回到待办</button>
  </div>
  <button class="full" :aria-label="overview?'查看进行中应聘':'打开完整待办列表'" :title="overview?'查看进行中应聘':'打开完整待办列表'"
    :disabled="loading" @click="overview?go('/applications',{inProgress:true}):go('/tasks',{age:filters.age})"><ArrowRight :size="19"/></button>
</div>
</template>
<style scoped>
.track,.choices,.all-progress,.date{display:flex;align-items:center;min-width:0}
.track{flex:1;max-width:1100px;gap:14px;padding:7px 9px;height:58px;background:var(--navy);color:white;border-radius:999px;font-size:13px}
.date{gap:7px;font-weight:535;padding:0 15px;background:#29446e;border-radius:999px;height:42px;flex:none}
.track-name{flex:none}
.choices,.all-progress{flex:1;position:relative;border-radius:999px;background:#243f68;height:100%;isolation:isolate}
.choices{container:wait / inline-size;display:grid;grid-template-columns:repeat(var(--steps),minmax(0,1fr))}
.choices i{position:absolute;left:0;top:0;height:100%;width:calc(100% / var(--steps));border:4px solid transparent;border-radius:999px;background:var(--signal) content-box;transform:translateX(calc(100% * var(--position)));z-index:-1}
.track button{padding:0;gap:8px;min-height:100%;color:white;background:transparent;border:0;border-radius:999px;font-size:13px}
.track .choices button:enabled:hover,.track .full:enabled:hover{color:white;background:transparent}
@media(hover:hover){
  .track .choices button[aria-pressed=false]:enabled:hover{background:#ffffff10}
}
.choices button:focus-visible{outline-offset:-4px;outline-color:white}
.choices b{font-weight:580;background:#ffffff21;min-width:22px;height:22px;display:grid;place-items:center;border-radius:999px;padding:0 5px;font-size:12px}
.choices button[aria-pressed=true]{font-weight:645}
.choices [aria-pressed=true] b{background:white;color:var(--link)}
.choices :disabled{color:#aebfdb}
.track .full{height:40px;width:34px;margin-left:-8px;color:white;flex:none}
.full svg{transition:transform .22s var(--ease)}
.full:enabled:hover svg{transform:translateX(3px)}
.full:focus-visible{outline-color:white}
.all-progress{justify-content:space-between;padding:0 5px 0 18px;color:white}
.all-progress button,.all-progress button:enabled:hover{background:white;color:var(--navy);min-height:34px;padding:0 15px}
@media(prefers-reduced-motion:no-preference){
  .choices i{transition:transform .37s var(--ease)}
  .choices b{transition:background-color .24s,color .24s,transform .24s var(--spring)}
  .choices button:enabled:hover b{transform:scale(1.1)}
  .choices button:enabled:active b{transform:scale(.92)}
}
@media(max-width:1249px){
  .track{gap:9px}
  .choices button{gap:4px}
  .date{padding:0 12px}
  .track:has(.choices button:nth-of-type(6)) .track-name{display:none}
}
@media(max-width:849px){
  .track{max-width:none;font-size:12px}
  .track .date{display:none}
  .track-name{margin-left:7px}
}
@media(max-width:639px){
  .track{height:49px;padding:5px;gap:4px}
  .track .full,.track .date{display:none}
  .track-name{font-size:12px;max-width:2em;line-height:1.2;margin:0 4px}
  .choices button{font-size:12px;gap:0;line-height:1.2;flex-direction:column}
  .choices i{border-width:2px}
  .choices b,.choices [aria-pressed=true] b{height:auto;line-height:1.2;padding:0;font-size:12px;background:none;color:inherit;font-weight:655}
  .choices button:enabled:hover b{transform:none}
}
@media(max-width:389px){
  .track:has(.choices button:nth-of-type(6)) .track-name{display:none}
  .choices button{font-size:11px}
  .track{padding:4px}
}
@container wait (max-width:560px){
  .choices button{font-size:12px;gap:1px;line-height:1.2;flex-direction:column}
  .choices b,.choices [aria-pressed=true] b{height:auto;line-height:1.2;padding:0;font-size:12px;background:none;color:inherit;font-weight:655}
}
@container wait (max-width:340px){
  .choices button{font-size:11px}
}
</style>
