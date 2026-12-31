<script setup lang="ts">
import {computed, ref} from 'vue'
import {ArrowRight, ChevronRight} from 'lucide-vue-next'
import {detail, go} from '../../store'
import {canRemind, delay, grouped, inProgress, jobs, overdue, recruiting, taskName, tasks, title, waitOrder} from '../../workflow'
import type {Row} from '../../api'
import DeskFrame from './DeskFrame.vue'
import DeskPanel from './DeskPanel.vue'
import HiringProgress from './HiringProgress.vue'

defineProps<{sending:string, reminded:(x:Row)=>boolean}>()
const emit=defineEmits<{refresh:[],remind:[row:Row],score:[row:Row]}>()
const showAll=ref(false)
const corrections=computed(()=>grouped.value.correction??[])
const reviews=computed(()=>grouped.value.review??[])
const approvals=computed(()=>grouped.value.jobReview??[])
const follow=computed(()=>[...inProgress.value,...jobs.value].filter(canRemind).sort(waitOrder))
const first=computed(()=>tasks.value[0])
function check(row:Row,group:Row[]){
  detail(row,false,group.map(x=>x.id))
}
function reason(x:Row){
  if(x.needs_score_review)return x.disputed?'改分与争议':'改分申请'
  if(x.disputed)return '争议推荐'
  return x.priority?'重点岗位':'推荐复核'
}
</script>

<template>
<DeskFrame @refresh="$emit('refresh')">
  <template #action>
    <button v-if="first" class="primary major" :title="'优先处理 '+title(first)+'，按等待时间继续下一项'" @click="check(first,tasks)">开始审核<ArrowRight :size="16"/></button>
    <button v-else @click="go('/jobs')">查看岗位<ArrowRight :size="16"/></button>
  </template>
  <div class="desk-grid approvals">
    <div class="desk-column">
      <DeskPanel heading="岗位审核与分配" :count="approvals.length" :more="approvals.length>3?'全部待审':'招聘需求'"
        @more="approvals.length>3?go('/tasks',{taskGroup:'jobReview'}):go('/jobs')" :empty="!approvals.length?'没有待审核的岗位。新需求和标准修订提交后会出现在这里。':''">
        <button v-for="j in approvals.slice(0,3)" :key="j.id" class="desk-row" :data-row="j.id" @click="check(j,approvals)">
          <span class="desk-who">
            <b :title="title(j)">{{title(j)}}</b>
            <small>{{j.owner}} · 招 {{j.headcount}} 人 · <span class="standard">标准 V{{j.version}}</span></small>
          </span>
          <span class="desk-meta" :class="{late:overdue(j)}">{{overdue(j)?'已超时 · ':''}}{{delay(j)}}</span>
          <span class="desk-next">审核分配<ChevronRight :size="15"/></span>
        </button>
      </DeskPanel>

      <DeskPanel heading="推荐复核" :count="reviews.length" :more="reviews.length>5?'全部复核':'候选人列表'"
        @more="reviews.length>5?go('/tasks',{taskGroup:'review'}):go('/applications')" :empty="!reviews.length?'暂时没有需要复核的推荐。':''">
        <button class="review-note" v-if="corrections.length"
          @click="corrections.length===1?emit('score',corrections[0]):go('/tasks',{taskGroup:'correction'})">
          <span>{{corrections.length===1?corrections[0].name+' 的改分申请待复核':corrections.length+' 份推荐需先复核改分'}}</span><ArrowRight :size="15"/>
        </button>
        <button v-for="x in reviews.slice(0,5)" :key="x.id" class="desk-row" :data-row="x.id" @click="check(x,reviews)">
          <span class="desk-who">
            <b>{{x.name}}</b>
            <small :title="x.job">{{x.job}} · V{{x.version}}</small>
          </span>
          <span class="desk-meta" :class="{late:overdue(x)}">{{reason(x)}}<small>{{overdue(x)?'已超时 · ':''}}{{delay(x)}}</small></span>
          <span class="desk-next">{{taskName(x)}}<ChevronRight :size="15"/></span>
        </button>
      </DeskPanel>
    </div>

    <div class="desk-column">
      <DeskPanel heading="超时协作" :count="follow.length"
        :empty="!follow.length?'目前没有可催办的超时事项。':''">
        <div v-for="x in showAll?follow:follow.slice(0,4)" :key="x.id" class="desk-row reminder-item" :data-row="x.id">
          <button class="desk-who" @click="detail(x)">
            <b>{{title(x)}}<span v-if="x.job"> · {{x.job}}</span></b>
            <small>{{x.label}} · {{x.handlers?.join('、')||(x.status==='pending_dept'?x.owner:x.assigned.join('、'))||x.next||'待分配'}}</small>
          </button>
          <span class="desk-meta late">{{delay(x)}}</span>
          <button class="nudge" :aria-label="(reminded(x)?'已催办':'催办')+' '+title(x)" :disabled="!!sending||reminded(x)" :title="reminded(x)?'一小时内已发过提醒':'向当前处理人发送站内催办'"
            @click="$emit('remind',x)">{{reminded(x)?'已催办':'催办'}}</button>
        </div>
        <button v-if="follow.length>4" class="link" :aria-expanded="showAll" @click="showAll=!showAll">
          {{showAll?'收起':'查看其余 '+(follow.length-4)+' 项'}}
        </button>
      </DeskPanel>
      <HiringProgress :rows="recruiting" :limit="4"/>
    </div>
  </div>
</DeskFrame>
</template>
<style scoped>
.review-note{font-size:13px;color:var(--link);background:var(--soft);width:100%;border:0;justify-content:space-between;padding:10px 14px;margin:4px 0}
.review-note span{white-space:normal;overflow-wrap:anywhere;text-align:left}
.standard{white-space:nowrap}
.review-note:enabled:hover{background:var(--accent-soft);color:var(--link)}
.reminder-item .desk-who{border:0;padding:0;background:none;text-align:left;white-space:normal;min-height:44px}
.reminder-item .desk-who:enabled:hover b{color:var(--link)}
.desk-who b span{color:var(--sub);font-size:13px;font-weight:450}
.nudge{min-width:68px;min-height:34px;font-size:13px;border-radius:999px}
.nudge:disabled{color:var(--sub);border-color:transparent}
@media(max-width:639px){.nudge,.review-note{min-height:44px}}
</style>
