<script setup lang="ts">
import {computed} from 'vue'
import {ArrowRight,CheckCheck,ChevronLeft,ChevronRight,Clock3,Files,UsersRound} from 'lucide-vue-next'
import {delay,overdue,taskName,title} from '../workflow'
import {fmt} from '../store'
import type {Row} from '../api'

const props=defineProps<{row?:Row,index:number,count:number,filtered:boolean}>()
const emit=defineEmits<{open:[row:Row],switch:[step:number],clear:[]}>()
const nextStep=computed(()=>{
  const row=props.row
  if (!row?.round_id) return ''
  if (row.assist) return row.available_slot?'部门可面试 · '+row.available_slot:'请先核对双方的面试时间，再登记安排。'
  if (row.status==='need_supplement')return '查看待补内容，补充材料后继续核验。'
  if (row.status==='tracking')return '当前结果 · '+row.result
  if (row.analysis_status==='未分析')return '核对简历原文，确认后发起分析。'
  if (row.analysis_status==='分析失败')return '可重试分析，或对照原件手动核验。'
  if (row.analysis_status==='分析中')return '分析完成后，可核对引用的原文。'
  if (row.analysis_status==='已失效')return '分析已失效，请核对当前标准和简历版本。'
  return (row.score==null?row.analysis_status:'采用分 '+row.score)+(row.gaps?' · 有待核实项':' · 核对推荐依据')
})
const person=computed(()=>{
  const x=props.row
  return x?.round_id?(x.handlers?.join('、')||x.next||'待分配'):(x?.assigned?.join('、')||'待分配')
})
</script>
<template>
<aside class="focus-panel" aria-label="待办预览" @keydown.left.prevent="emit('switch',-1)" @keydown.right.prevent="emit('switch',1)">
    <div v-if="count" class="selectors">
      <span class="now">当前待办<b>{{index+1}} / {{count}}</b></span>
      <div class="actions" v-if="count>1">
        <button class="arrow" aria-label="预览上一项" title="预览上一项（←）" @click="emit('switch',-1)"><ChevronLeft :size="19"/></button>
        <button class="arrow" aria-label="预览下一项" title="预览下一项（→）" @click="emit('switch',1)"><ChevronRight :size="19"/></button>
      </div>
    </div>
  <section v-if="row" class="focus-body" :data-focus="row.id">
    <div class="focus-main" :key="row.id">
      <div class="intro" aria-live="polite" aria-atomic="true">
        <h2>{{title(row)}}</h2>
        <p>{{row.job||row.org}}</p>
      </div>
      <div class="trail">
        <div class="note">
          <div><Clock3 :size="16"/><b>{{row.label}}</b><span :class="{alarm:overdue(row)}">{{overdue(row)?'已超时 · ':''}}{{delay(row)}}</span></div>
          <p>{{fmt(row.entered)==='—'?'进入时间未知':fmt(row.entered).slice(0,16)+' 进入此环节'}}</p>
        </div>
        <div class="note">
          <div><Files :size="16"/><b>岗位标准 V{{row.version}}</b><span v-if="row.round_id">{{row.analysis_status}}</span></div>
          <p v-if="row.file_version">简历原件 V{{row.file_version}}</p>
          <p v-else>计划招聘 {{row.headcount||'—'}} 人</p>
        </div>
        <div class="note">
          <div><UsersRound :size="16"/><b>{{row.round_id?'办理提示':'负责专员'}}</b></div>
          <p>{{nextStep||person}}</p>
        </div>
      </div>
    </div>
    <button class="handle" :aria-label="'办理当前待办，'+taskName(row)" @click="emit('open',row)">{{taskName(row)}}<ArrowRight :size="17"/></button>
  </section>
  <section v-else class="focus-body calm">
    <CheckCheck :size="28"/>
    <h2>{{filtered?'这个时段没有待办':'暂无待办'}}</h2>
    <button v-if="filtered" class="handle" @click="emit('clear')">查看全部时段<ArrowRight :size="17"/></button>
  </section>
</aside>
</template>
<style scoped>
.focus-panel{--inset:clamp(18px,1.55vw,25px);min-width:0;border-radius:var(--r);background:var(--navy);color:white;padding:var(--inset)}
.selectors,.now,.arrow{display:flex;gap:10px;align-items:center}
.selectors{justify-content:space-between;border-bottom:1px solid #ffffff23;padding-bottom:14px;margin-bottom:17px}
.now{font-size:15px;font-weight:565}
.now b{font-size:13px;color:#c9d9f5;font-weight:480}
.arrow{width:34px;height:34px;min-height:34px;padding:0;background:#ffffff14;color:white;border:none;border-radius:50%}
.arrow:enabled:hover{background:#ffffff2b;color:white}
.focus-body{min-width:0}
.focus-body h2{color:white;font-size:clamp(20px,1.65vw,27px);line-height:1.35;overflow-wrap:anywhere}
.focus-body p{color:#c6d7f1;margin-top:6px;font-size:13px;overflow-wrap:anywhere}
.trail{margin-top:18px;display:grid;gap:8px}
.note{min-width:0;background:#ffffff0f;padding:13px 15px;border-radius:13px}
.note>div{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.note svg,.calm svg{color:#adcaff}
.alarm{color:#ffc179}
.note b{font-weight:540;font-size:14px}
.note span{font-size:12px;margin-left:auto}
.note p{margin-top:5px;padding-left:24px;font-size:12px}
.handle{color:var(--navy);display:flex;justify-content:space-between;background:white;border:0;border-radius:13px;width:100%;padding:10px 16px;min-height:44px;font-weight:640;margin-top:18px}
.handle:enabled:hover{background:#e7f0ff;color:var(--link)}
.focus-panel button:focus-visible{outline:2px solid white;outline-offset:3px}
.calm{display:grid;gap:12px}
@media(max-width:1180px){
  .focus-panel{--inset:16px}
  .note{padding:10px 11px}
  .note>div{gap:6px}
  .note b{font-size:13px}
}
@media(min-width:1230px){.note p,.note span{font-size:13px}}
@media(min-width:960px) and (max-height:865px){
  .focus-panel{--inset:clamp(14px,1.25vw,20px)}
  .selectors{padding-bottom:9px;margin-bottom:11px}
  .focus-body h2{font-size:21px}
  .focus-body p{margin-top:3px}
  .trail{margin-top:12px;gap:7px}
  .note{padding:clamp(6px,3dvh - 15.6px,11px) 12px}
  .handle{margin-top:12px;min-height:40px;padding-block:8px}
}
@media(prefers-reduced-motion:no-preference){
  .focus-main{animation:focus-change .26s var(--ease)}
  .note{animation:notes-in .31s var(--ease) backwards}
  .note:nth-child(2){animation-delay:.03s}.note:nth-child(3){animation-delay:.06s}
  .handle svg{transition:transform .34s var(--ease)}
  .handle:hover svg{transform:translateX(4px)}
  @keyframes focus-change{from{opacity:.47;transform:translateY(4px)}}
  @keyframes notes-in{from{opacity:.35;transform:translateX(6px)}}
}
</style>
