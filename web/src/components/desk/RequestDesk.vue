<script setup lang="ts">
import {computed} from 'vue'
import {ChevronRight, Plus} from 'lucide-vue-next'
import {concise, detail, go} from '../../store'
import {delay, jobs, overdue, pendingJob, recruiting, tasks, title, vacancy} from '../../workflow'
import type {Row} from '../../api'
import DeskFrame from './DeskFrame.vue'
import DeskPanel from './DeskPanel.vue'
import HiringProgress from './HiringProgress.vue'

defineProps<{editing:string}>()
defineEmits<{refresh:[],create:[],edit:[row:Row]}>()
const owned=computed(()=>jobs.value.filter(j=>j.mine))
const active=computed(()=>recruiting.value.filter(j=>j.mine))
const submitted=computed(()=>owned.value.filter(pendingJob))
const drafts=computed(()=>owned.value.filter(j=>j.status==='draft'))
const staffing=computed(()=>{
  const demand=active.value.reduce((n,j)=>n+j.headcount,0)
  const hired=active.value.reduce((n,j)=>n+j.hired,0)
  // 每个岗位的缺口单独核算。某岗超招不抵扣其他岗位。
  const gap=active.value.reduce((n,j)=>n+vacancy(j),0)
  return {demand,hired,gap}
})
</script>

<template>
<DeskFrame @refresh="$emit('refresh')">
  <template #action>
    <button class="primary major" :disabled="!!editing" @click="$emit('create')"><Plus :size="16"/>新建招聘需求</button>
  </template>
  <div class="desk-grid requests">
    <div class="desk-column">
      <section class="staffing" aria-label="我发起的在招岗位到岗进度">
        <div class="staff-summary">
          <div><b>{{staffing.gap}}</b> 人<small>还需到岗</small></div>
          <div><b>{{staffing.hired}}</b> 人<small>实际到岗</small></div>
          <div><b>{{staffing.demand}}</b> 人<small>计划招聘</small></div>
        </div>
        <p>仅统计我发起的 {{active.length}} 个在招岗位，按实际到岗核算。</p>
      </section>
      <HiringProgress :rows="active" owned :limit="6"/>
    </div>

    <div class="desk-column pending-column">
      <DeskPanel heading="待我处理的需求" :count="tasks.length" :more="tasks.length>3?'全部待办':''" @more="go('/tasks')"
        :empty="!tasks.length?'暂无需要你修改或确认的岗位标准。':''">
        <div class="revision" v-for="j in tasks.slice(0,3)" :key="j.id" :data-row="j.id">
          <div class="revision-title">
            <button class="desk-who" @click="detail(j)"><b>{{title(j)}}</b><small>{{j.label}} · V{{j.version}}</small></button>
            <small :class="{late:overdue(j)}">{{overdue(j)?'已超时 · ':''}}{{delay(j)}}</small>
          </div>
          <p v-if="j.revision_note"><strong>退回原因</strong>　{{j.revision_note}}</p>
          <button v-if="j.label==='待修改标准'" class="revision-action" :disabled="!!editing" @click="$emit('edit',j)">
            {{editing===j.id?'正在打开':'修改后重提'}}<ChevronRight :size="15"/>
          </button>
          <button v-else class="revision-action" @click="detail(j)">确认岗位标准<ChevronRight :size="15"/></button>
        </div>
      </DeskPanel>

      <DeskPanel v-if="drafts.length" heading="草稿" :count="drafts.length" :more="drafts.length>3?'全部草稿':''"
        @more="go('/jobs',{owned:true,status:'草稿'})">
        <button v-for="j in drafts.slice(0,3)" :key="j.id" :data-row="j.id" class="desk-row" :disabled="!!editing" @click="$emit('edit',j)">
          <span class="desk-who"><b>{{title(j)}}</b><small>{{j.headcount?'计划招聘 '+j.headcount+' 人':'人数未填写'}}</small></span>
          <span class="desk-next">{{editing===j.id?'正在打开':'继续填写'}}<ChevronRight :size="15"/></span>
        </button>
      </DeskPanel>

      <DeskPanel heading="审核与确认中" :count="submitted.length" :more="submitted.length>4?'查看进度':''"
        @more="go('/jobs',{pending:true,owned:true})" :empty="!submitted.length?'暂无等待经理或专员处理的需求。':''">
        <button v-for="j in submitted.slice(0,4)" :key="j.id" :data-row="j.id" class="desk-row" @click="detail(j)">
          <span class="desk-who"><b>{{title(j)}}</b><small>{{concise(j.entered)}} · 标准 V{{j.version}}</small></span>
          <span class="desk-next">{{j.label}}<ChevronRight :size="15"/></span>
        </button>
      </DeskPanel>
    </div>
  </div>
</DeskFrame>
</template>
<style scoped>
.staffing{background:var(--navy);color:white;padding:clamp(21px,2.25vw,34px);border-radius:var(--r)}
.staff-summary{display:grid;grid-template-columns:1.15fr 1fr 1fr;align-items:baseline;gap:12px}
.staff-summary>div{min-width:0;font-size:14px}
.staff-summary small{display:block;margin-top:7px;color:#d6e3f9;font-size:14px}
.staff-summary b{font-size:clamp(24px,2.2vw,33px);font-weight:550;line-height:1.2;letter-spacing:-.03em;overflow-wrap:anywhere}
.staff-summary div:first-child b{font-size:clamp(32px,3vw,40px)}
.staffing p{color:#c2d4ef;font-size:13px;margin:22px 0 0}
.revision{padding-block:12px;border-top:1px solid var(--rule)}
.revision:last-child{padding-bottom:0}
.revision-title{display:flex;justify-content:space-between;align-items:baseline;gap:12px}
.revision-title button{padding:0;background:none;border:none;text-align:left;white-space:normal}
.revision-title button:enabled:hover b{color:var(--link)}
.revision-title>small{flex:none}
.revision p{font-size:14px;line-height:1.65;color:var(--text-secondary);margin:10px 0 0;overflow-wrap:anywhere;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}
.revision p strong{color:var(--amber);font-size:13px;font-weight:550}
.revision-action{margin-top:15px;min-height:36px;border-radius:999px;background:var(--soft);color:var(--link);font-size:13px;border:0;padding-inline:15px}
.revision-action:enabled:hover{background:var(--accent-soft);color:var(--link)}
@media(max-width:860px){
  .requests:has(.revision,.pending-column [aria-label="草稿"]) .pending-column{order:-1}
}
@media(max-width:639px){
  .revision-action{min-height:44px}
  .staffing{padding:18px}
  .staffing p{margin-top:14px}
  .staff-summary{gap:8px}
  .staff-summary small{font-size:13px}
}
</style>
