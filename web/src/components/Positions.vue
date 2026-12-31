<script setup lang="ts">
import {computed, onMounted, onUnmounted, ref} from 'vue'
import {ArrowUpRight, ChevronLeft, ChevronRight} from 'lucide-vue-next'
import {desk, go, role} from '../store'
import {jobs, tasks, title} from '../workflow'
import type {Row} from '../api'

const emit=defineEmits<{open:[row:Row],upload:[row:Row]}>()
const wide=matchMedia('(min-width:960px)'), small=matchMedia('(max-width:639px)')
const capacity=()=>wide.matches?3:small.matches?1:2
const size=ref(capacity())
function resize(){size.value=capacity()}
onMounted(()=>[wide,small].forEach(m=>m.addEventListener('change',resize)))
onUnmounted(()=>[wide,small].forEach(m=>m.removeEventListener('change',resize)))
const pending=computed(()=>{
  const counts=new Map<string,number>()
  for(const item of tasks.value){
    const key=item.job_id||item.id
    counts.set(key,(counts.get(key)||0)+1)
  }
  return counts
})
const active=computed(()=>jobs.value.filter(j=>j.status!=='closed'))
const last=computed(()=>Math.max(0,Math.ceil(active.value.length/size.value)-1))
const page=computed(()=>Math.min(last.value,desk.jobPage))
const shown=computed(()=>active.value.slice(page.value*size.value,(page.value+1)*size.value))
</script>

<template>
<section v-if="active.length" class="positions" aria-label="在办招聘需求">
  <div class="line">
    <h2>我负责的岗位<small>{{active.length}}</small></h2>
    <div class="actions">
      <button class="more" @click="go('/jobs')">全部岗位<ArrowUpRight :size="14"/></button>
      <template v-if="last">
        <button aria-label="上一组岗位" class="circle" @click="desk.jobPage=page?page-1:last"><ChevronLeft :size="16"/></button>
        <span class="sr-only" role="status">{{page+1}} / {{last+1}}</span>
        <button aria-label="下一组岗位" class="circle" @click="desk.jobPage=page===last?0:page+1"><ChevronRight :size="16"/></button>
      </template>
    </div>
  </div>
  <div class="openings" :style="{'--capacity':size}">
    <article class="opening" v-for="j in shown" :key="j.id">
      <div class="top">
        <h3><button :title="title(j)" :aria-label="'打开岗位 '+title(j)" @click="emit('open',j)"><span>{{title(j)}}</span></button></h3>
        <span class="state" :class="{live:j.status==='recruiting'}">{{j.label}}</span>
      </div>
      <p class="team" :title="j.org+' · '+(j.assigned.join('、')||j.owner||'待分配')">
        <span class="ellipsis">{{j.assigned.join('、')||j.owner||'待分配'}}</span>
        <button type="button" v-if="pending.has(j.id)" class="pending" :aria-label="title(j)+'的 '+pending.get(j.id)+' 项待办'"
          @click="go('/tasks',{job:j.id})">{{pending.get(j.id)}} 项待办</button>
      </p>
      <div class="base">
        <div class="headcount">
          <span>到岗 <b>{{j.hired}}</b> / {{j.headcount||'—'}}</span>
          <span v-if="j.headcount" class="remaining">{{j.headcount>j.hired?'还缺 '+(j.headcount-j.hired)+' 人':'已招满'}}</span>
        </div>
        <button class="quick" v-if="role==='specialist'&&j.status==='recruiting'"
          :title="'为'+title(j)+'上传简历'" :aria-label="'为'+title(j)+'上传简历'" @click="emit('upload',j)">上传简历</button>
        <span v-else class="version">标准 V{{j.version}}</span>
      </div>
    </article>
  </div>
</section>
</template>
<style scoped>
.positions{min-width:0;margin-bottom:10px}
.positions>.line{margin-bottom:12px;gap:5px}
h2{font-size:21px;line-height:34px}
h2 small{margin-left:9px;vertical-align:3px;font-size:13px;font-weight:510}
.more,.circle,.quick{display:inline-flex;align-items:center;justify-content:center;min-height:33px;background:var(--surface);color:var(--ink);border:1px solid var(--line);border-radius:999px;font-size:13px;padding:0 12px;gap:5px}
.circle{flex:none;padding:0;width:33px}
.openings{display:grid;grid-template-columns:repeat(var(--capacity),minmax(0,1fr));gap:var(--spacing)}
.opening{display:flex;flex-direction:column;min-width:0;position:relative;padding:var(--tile-pad);background:white;border-radius:var(--r);box-shadow:var(--edge)}
.top{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:7px;align-items:start}
.opening h3{min-width:0}
.opening h3 button{display:flex;text-align:left;justify-content:flex-start;width:100%;min-height:0;padding:0;background:none;border:none;font-size:clamp(16px,1.21vw,21px);font-weight:660;white-space:normal}
.opening h3 span{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;overflow-wrap:anywhere}
.opening h3 button::after{content:"";position:absolute;inset:0;border-radius:var(--r)}
.opening h3 button:focus-visible{outline:0}
.opening h3 button:focus-visible::after{outline:2px solid var(--link);outline-offset:3px}
.opening .team{color:var(--sub);font-size:13px;margin:6px 0 21px}
.base,.headcount,.state{display:flex;gap:8px;align-items:center;min-width:0;flex-wrap:wrap}
.base{margin-top:auto;justify-content:space-between;gap:5px;font-size:12px}
.state{background:var(--raised);color:var(--text-secondary);font-size:12px;font-weight:540;padding:3px 8px;border-radius:7px}
.state.live{background:#eaf7f2;color:#116249}
.headcount,.version{color:var(--sub)}
.headcount b{color:var(--ink);font-size:17px;line-height:1;font-weight:650}
.remaining{border-left:1px solid var(--line);padding-left:8px}
.quick{position:relative;z-index:1;min-height:31px;padding:0 11px;font-size:12px;color:var(--link);background:var(--soft);border-color:transparent}
.quick:enabled:hover{background:var(--primary);color:white;border-color:transparent}
.opening .team{display:flex;align-items:center;gap:8px;line-height:20px}
.team .ellipsis{min-width:0}
.team .pending{position:relative;z-index:1;padding:0 2px;min-height:24px;flex:none;background:none;color:var(--link);font-size:12px;border:none}
.team .pending:enabled:hover{text-decoration:underline;text-underline-offset:2px}
@media(max-width:369px){.positions .more svg{display:none}.positions h2{font-size:16px}.positions .more{padding-inline:7px}.positions .line{flex-wrap:nowrap}}
.opening h3 button:hover{color:var(--link)}
@media(max-width:1199px) and (min-width:960px){
  .top{display:flex;flex-direction:column-reverse;gap:6px}
  .headcount{flex-direction:column;align-items:flex-start;gap:3px}
  .remaining{border:none;padding:0}
  .opening .team{margin:3px 0 10px}
}
@media(max-width:639px){
  .positions{order:3;margin-top:6px;margin-bottom:0}
  .positions>.line{margin-bottom:8px}
  .more,.circle,.quick{min-height:40px;height:40px}
  .circle{width:40px}
  h2{font-size:18px}
  .opening .team{margin:0 0 6px}
  .team .pending{min-height:40px;padding-inline:6px}
  .quick{font-size:13px;padding-inline:15px}
}
@media(max-width:369px){
  h2 small{margin-left:4px}
  .line .actions{gap:4px}
  .circle{width:36px}
  .more{padding-inline:8px}
}
@media(min-width:1230px){.base,.quick{font-size:13px}}
@media(min-width:960px) and (max-height:865px){
  .positions{margin-bottom:0}
  .positions>.line{margin-bottom:8px}
  .opening .team{margin:3px 0 10px}
}
@media(min-width:960px) and (max-width:1199px) and (max-height:865px){
  .top{display:grid;gap:5px}
  .state{font-size:12px;padding:3px 6px}
  .opening h3 button{font-size:15px}
}
@media(prefers-reduced-motion:no-preference){
  .opening{animation:open-job .32s var(--ease) backwards;transition:transform .27s var(--ease),box-shadow .27s}
  .opening:nth-child(2){animation-delay:.035s}
  .opening:nth-child(3){animation-delay:.07s}
  .opening:focus-within,.opening:has(button:hover){transform:translateY(-2px);box-shadow:0 6px 18px #1c37580d}
  @keyframes open-job{from{opacity:.2;translate:9px 0}}
}
</style>
