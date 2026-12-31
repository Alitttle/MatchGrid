<script setup lang="ts">
import {computed} from 'vue'
import {ArrowRight, ChevronRight, Columns2, Search} from 'lucide-vue-next'
import {board, concise, detail, fmt, go, timestamp} from '../../store'
import {apps, comparisonGroups, delay, grouped, overdue, taskName, waitOrder} from '../../workflow'
import type {Row} from '../../api'
import DeskFrame from './DeskFrame.vue'
import DeskPanel from './DeskPanel.vue'

defineEmits<{refresh:[],compare:[candidates?:Row[]],score:[row:Row]}>()
const choices=computed(()=>grouped.value.choose??[])
const interviews=computed(()=>[...(grouped.value.interview??[])].sort((a,b)=>
  (timestamp(a.interview_at)||Infinity)-(timestamp(b.interview_at)||Infinity)||waitOrder(a,b)))
const cohorts=computed(()=>comparisonGroups(apps.value))
const comparisons=computed(()=>cohorts.value
  .filter(bucket=>bucket.some(a=>a.todo&&a.status==='pending_dept'))
  .sort((a,b)=>b.filter(x=>x.todo).length-a.filter(x=>x.todo).length))
function open(row:Row,group:Row[]){
  detail(row,false,group.map(x=>x.id))
}
function basis(x:Row){
  if(x.analysis_status==='人工核验')return '查看人工核验材料'
  const f=x.findings
  if(!f)return '查看核验依据'
  return ['AI 参考',f.met&&f.met+' 项符合',f.unmet&&f.unmet+' 项不符合',f.unknown&&f.unknown+' 项信息不足'].filter(Boolean).join(' · ')
}
function timing(x:Row) {
  if(!x.interview_at)return x.assistance_requested?'已请专员协助':'待约面'
  return timestamp(x.interview_at)>timestamp(board.value.server_time)?'已约面':'待反馈'
}
</script>

<template>
<DeskFrame @refresh="$emit('refresh')">
  <template #action>
    <button v-if="cohorts.length" class="primary major" @click="$emit('compare')"><Columns2 :size="17"/>候选人对照</button>
    <button v-else @click="go('/applications')">查看人选<ArrowRight :size="16"/></button>
  </template>
  <div class="desk-grid selection">
    <DeskPanel heading="待选择的推荐" :count="choices.length" :more="choices.length>5?'全部待选':'所有人选'"
      @more="choices.length>5?go('/tasks',{taskGroup:'choose'}):go('/applications')" :empty="!choices.length?'暂无待选人选。招聘团队送达推荐后，可在这里核对材料。':''">
      <div class="desk-row person-row" v-for="x in choices.slice(0,5)" :key="x.id" :data-row="x.id">
        <button class="desk-who" @click="open(x,choices)">
          <b>{{x.name}}<small v-if="overdue(x)" class="late">已等待 {{delay(x)}}</small></b>
          <small>{{x.job}} · 标准 V{{x.version}}</small>
        </button>
        <button class="basis" :aria-label="'查看'+x.name+'的核验依据'" @click="$emit('score',x)">
          <Search :size="14"/><span>{{basis(x)}}</span>
        </button>
        <button class="desk-next" @click="open(x,choices)">选人<ChevronRight :size="15"/></button>
      </div>
    </DeskPanel>

    <DeskPanel heading="面试安排与反馈" :count="interviews.length" :more="interviews.length>5?'全部待办':'面试与结果'"
      @more="interviews.length>5?go('/tasks',{taskGroup:'interview'}):go('/results')" :empty="!interviews.length?'暂时没有待约面或待反馈的人选。':''">
      <button class="desk-row interview-row" v-for="x in interviews.slice(0,5)" :key="x.id" :data-row="x.id" @click="open(x,interviews)">
        <span class="schedule" :class="{scheduled:x.interview_at}">
          <b>{{timing(x)}}</b>
          <small v-if="x.interview_at" :title="fmt(x.interview_at)">{{concise(x.interview_at)}}</small>
          <small v-else :class="{late:overdue(x)}">{{x.wait_days===0?'不足 1 天':'等待 '+delay(x)}}</small>
        </span>
        <span class="desk-who">
          <b>{{x.name}}</b><small :title="x.job">{{x.job}}</small>
          <small v-if="x.available_slot" class="slot-time" :title="x.available_slot">可约 {{x.available_slot}}</small>
        </span>
        <span class="desk-next" :title="x.assistance_requested?'已请专员协助约面':undefined">{{taskName(x)}}<ChevronRight :size="15"/></span>
      </button>
    </DeskPanel>
  </div>

  <DeskPanel v-if="comparisons.length" heading="同岗人选对照" more="选择其他人选" @more="$emit('compare')">
    <div class="pairs">
      <button v-for="group in comparisons.slice(0,3)" :key="group[0].standard_id" class="pair" @click="$emit('compare',group)">
        <span class="desk-who">
          <b>{{group[0].job}}</b>
          <small>标准 V{{group[0].version}} · {{group.length}} 份可对照</small>
        </span>
        <span class="desk-next">对照<ArrowRight :size="15"/></span>
      </button>
    </div>
  </DeskPanel>
</DeskFrame>
</template>
<style scoped>
.person-row .desk-who,.person-row .desk-next,.basis{padding:0;border:0;background:transparent;text-align:left;min-height:44px}
.person-row{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:0 14px;padding-block:12px}
.person-row .desk-who{white-space:normal}
.person-row .desk-next{grid-area:1/2/3/3;min-width:52px;justify-content:center}
.person-row .desk-who:enabled:hover b,.person-row .desk-next:enabled:hover,.basis:enabled:hover{color:var(--link)}
.person-row b small{display:inline;margin-left:12px;font-weight:430}
.person-row .basis{grid-column:1;justify-content:start;white-space:normal;gap:6px;min-height:28px;font-size:13px;color:var(--link);line-height:1.6}
.basis span{overflow-wrap:anywhere}
.basis:enabled:hover span{text-decoration:underline;text-underline-offset:3px}
.schedule{display:grid;gap:3px;min-width:106px;color:var(--sub);font-size:13px}
.role-desk .slot-time{font-size:12px;color:var(--text-secondary)}
.schedule.scheduled b{color:var(--link)}
.pairs{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:12px}
.pair{border:0;display:flex;justify-content:space-between;gap:12px;background:var(--raised);padding:15px;border-radius:12px;text-align:left;white-space:normal}
.pair:enabled:hover{background:var(--soft)}
@media(max-width:720px){.pairs{grid-template-columns:1fr}}
@media(max-width:550px){
  .schedule{min-width:85px;max-width:95px}
  .person-row{gap:0 6px;padding-block:10px}
  .person-row b small{margin-left:7px}
  .person-row .basis{grid-column:1/-1;min-height:40px;text-align:left;display:flex;font-size:12px}
  .person-row .desk-next{grid-row:1;min-width:48px;background:var(--soft);border-radius:999px}
  .basis svg,.person-row .desk-next svg,.interview-row .desk-next svg{display:none}
}
</style>
