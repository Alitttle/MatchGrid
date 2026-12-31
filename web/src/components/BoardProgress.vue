<script setup lang="ts">
import {computed} from 'vue'
import {ArrowUpRight, ChevronRight} from 'lucide-vue-next'
import {detail, go, role} from '../store'
import {apps, jobsOpen, stages, stageCounts, title} from '../workflow'
defineProps<{full:boolean,compact?:boolean}>()
const ratio = computed(() => Math.max(...stageCounts.value,1))
</script>
<template>
<aside class="stack progress-rail" v-if="full||role!=='dept'" :class="{flat:!full,compact}">
  <section v-if="role!=='dept'" class="card distribution">
    <div class="line">
      <h3>候选人进展</h3>
      <button class="link" @click="go('/applications')">{{apps.length}} 份应聘<ArrowUpRight :size="14"/></button>
    </div>
    <div v-if="apps.length" class="bar-list" role="group" aria-label="各环节应聘数量">
      <button v-for="(name,i) in stages" :key="name" class="stage" :class="{zero:!stageCounts[i]}"
        :aria-label="name+' '+stageCounts[i]+' 份应聘'" @click="go('/applications',{status:name})">
        <span>{{name}}</span><i><em :style="{width:stageCounts[i]/ratio*100+'%'}"/></i><b>{{stageCounts[i]}}</b>
      </button>
    </div>
    <p v-else class="sub">{{role==='specialist'?'上传简历后，可按核验、面试和入职阶段查看进展。':'收到专员推荐后，这里会显示各阶段的人选数量。'}}</p>
  </section>
  <section v-if="full" class="card jobs-progress">
    <div class="line"><h3>岗位进度</h3><button class="link" @click="go('/jobs')">全部岗位<ArrowUpRight :size="14"/></button></div>
    <button v-for="j in jobsOpen.slice(0,5)" :key="j.id" class="job" @click="detail(j)">
      <span class="line"><b>{{title(j)}}</b><ChevronRight :size="14"/></span>
      <progress :value="j.hired" :max="j.headcount||1" :aria-label="title(j)+'到岗进度'"/>
      <span class="line"><small>{{j.label}}</small><small>到岗 {{j.hired}} / {{j.headcount||'—'}} 人</small></span>
    </button>
    <p v-if="!jobsOpen.length" class="sub">暂无进行中的岗位。</p>
  </section>
</aside>
</template>
<style scoped>
.progress-rail{min-width:0;grid-column:1/-1}
@media(min-width:640px){
  .progress-rail.flat{display:block}
  .flat .bar-list{grid-template-columns:repeat(2,minmax(0,1fr));column-gap:36px}
}
@media(min-width:1190px){
  .flat .bar-list{grid-template-columns:repeat(4,minmax(0,1fr))}
}
.progress-rail .link{color:var(--sub);gap:4px;font-size:12px}
.progress-rail .sub{margin-top:12px;font-size:13px}
.bar-list{margin-top:10px;display:grid;gap:1px}
.stage,.job{background:none;border:0;padding:0;width:100%;text-align:left}
.stage{display:grid;grid-template-columns:80px minmax(0,1fr) max-content;gap:10px;font-size:13px;min-height:30px}
.stage span{font-weight:430;color:var(--text-secondary)}
.stage i{display:block;height:7px;border-radius:3px;background:var(--raised);overflow:hidden}
.stage em:empty{height:100%;display:block;background:var(--brand);border-radius:3px}
.stage:nth-last-child(-n+2) em:empty{background:#91a2b9}
.stage b{text-align:right}
.zero :is(b,span){color:var(--sub)}
.job{display:block;white-space:normal;padding:12px 0;border-bottom:1px solid var(--rule);border-radius:0}
.job:last-child{border:0;padding-bottom:0}
.job .line{gap:4px}
.job .line b{font-size:13px;font-weight:540;flex:1}
.job svg{color:var(--sub)}
.job progress{height:5px}
@media(min-width:700px) and (max-width:979px){.progress-rail:not(.flat):has(.distribution){display:grid;grid-template-columns:1fr 1fr;align-items:start}}
@media(max-width:639px){.stage{min-height:44px;font-size:14px}}
.progress-rail.compact.flat .bar-list{grid-template-columns:1fr 1fr;gap:2px 15px;margin-top:9px}
.compact .distribution{padding:17px var(--tile-pad)}
.compact .distribution .line{gap:4px}
.compact .distribution h3{font-size:16px}
.compact .stage{grid-template-columns:1fr auto;gap:3px;padding:3px 4px;min-height:31px;border-radius:6px}
.compact .stage i{display:none}
.compact .stage span{font-size:12px}
.compact .stage:enabled:hover{background:var(--soft)}
.compact .stage b{color:var(--link)}
.compact .stage.zero b{color:var(--muted)}
@media(min-width:1230px){.compact .stage span,.compact .link{font-size:13px}}
@media(min-width:960px) and (max-height:865px){
  .compact .distribution{padding-block:10px}
  .compact .stage{min-height:27px;padding:2px}
  .progress-rail.compact.flat .bar-list{margin-top:5px}
}
</style>
