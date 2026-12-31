<script setup lang="ts">
import ConflictLink from './components/ConflictLink.vue'
import {computed, ref} from 'vue'
import {Clock3, CalendarDays, Check} from 'lucide-vue-next'
import type {Row} from './api'
import {act,busy,fmt,fields,role,error,clear} from './store'
import ReasonDialog from './components/ReasonDialog.vue'
const props=defineProps<{a:Row,allow:boolean}>()
const emit=defineEmits<{dirty:[value:boolean]}>()
const kind=ref(props.a.assist?'arranged':''),at=ref(''),date=ref(''),proof=ref(''),note=ref('')
const popup=ref(false), warning=ref('')
const arranged=computed(()=>kind.value==='arranged')
const enabled=computed(()=>props.allow&&(props.a.assist||Object.keys(props.a.options).length))
const timeLabel=computed(()=>arranged.value?'面试时间':kind.value==='onboarded'?'实际入职时间':'发生时间')
const help:Record<string,string>={
  arranged:'登记你和候选人已经确认的面试时间，不会发送邀约。',
  passed:'记录面试通过后，由专员继续跟进录用结果。',
  failed:'需进一步选择未通过原因，提交后本轮结束。',
  offered:'请填写实际发出录用通知的时间。',accepted:'记录候选人接受录用的时间。',
  declined:'录用被拒后仍可登记后续接受或放弃。',expected:'预计入职不会计入到岗人数。',
  onboarded:'请核对实际到岗事实。提交后会计入岗位到岗人数。',
  withdrew:'该应聘将在本轮结束。',no_show:'该应聘将在本轮结束，不计入到岗人数。'
}
function fillNow() {
  const d=new Date()
  at.value=new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,19)
  emit('dirty',true)
  warning.value=''
}
function save(reason?:Row) {
  const t=new Date(at.value)
  if (Number.isNaN(t.getTime())) {warning.value='请填写有效时间。';return}
  if (!arranged.value && t.getTime()>Date.now()) {warning.value='实际发生时间不能晚于当前时间。';return}
  if(kind.value==='failed'&&!reason){clear();popup.value=true;return}
  return act(arranged.value?'arrange':'outcome',{kind:kind.value,at:t.toISOString(),date:date.value,
    proof:proof.value.trim(),note:note.value.trim(),...reason})
}
</script>
<template>
<div class="stack">
  <div v-if="a.status==='pending_arrange'" class="notice line">
    <span><CalendarDays :size="16"/> 待面试 · 部门可用时段 {{a.rounds[0].slot||'未指定'}}</span>
    <span v-if="a.rounds[0].assistance">已请专员协助，部门仍可直接反馈</span>
    <button v-else-if="allow&&role==='selector'" :disabled="busy" @click="act('assist')">请专员协助约面</button>
  </div>
  <div class="split" :class="{readonly:!enabled}">
    <section class="card stack history">
      <div class="line"><h3>安排与实际结果</h3><span v-if="a.kind" class="badge">{{a.result}}</span></div>
      <p class="sub" v-if="!a.outcomes.length">最近一轮尚未登记面试或实际结果。</p>
      <div v-else class="timeline">
        <div v-for="x in a.outcomes" :key="x.id">
          <div class="line"><b>{{x.label}}</b><small>{{fmt(x.occurred_at)}}</small></div>
          <p v-if="x.detail.date">预计日期　{{x.detail.date}}</p>
          <p v-if="x.detail.proof">核实依据　{{x.detail.proof}}</p>
          <p v-if="x.reason_labels?.length">关联要求 · {{x.reason_labels.join('、')}}</p>
          <p v-if="x.detail.note" class="wrap">{{x.detail.note}}</p>
          <small>{{x.name}} 登记于 {{fmt(x.recorded_at)}}</small>
        </div>
      </div>
    </section>
    <form v-if="enabled" class="card stack entry" @submit.prevent="save()" @input="emit('dirty',true);warning=''">
      <h3>登记面试与结果</h3>
      <small>{{help[kind]||'登记已经发生的事项，不会发送邀约。'}}按本机时区输入。</small>
      <label>登记类型 *
        <select required v-model="kind">
          <option value="" disabled>请选择实际进展</option>
          <option v-if="a.assist" value="arranged">登记面试安排</option>
          <option v-for="(s,k) in a.options" :key="k" :value="k">{{s}}</option>
        </select>
      </label>
      <div>
        <div class="line">
          <label for="outcome-date">{{timeLabel}} *</label>
          <button v-if="!arranged" type="button" class="link" @click="fillNow"><Clock3 :size="14"/>填入当前时间</button>
        </div>
        <input id="outcome-date" v-model="at" type="datetime-local" step="1" required>
        <em>{{fields.at}}</em>
      </div>
      <label v-if="kind==='expected'">预计入职日期 *<input v-model="date" type="date" required><em>{{fields.date}}</em></label>
      <label v-if="kind==='onboarded'">核实依据 *<input v-model="proof" required placeholder="如人事已核实入职名单"><em>{{fields.proof}}</em></label>
      <label>{{arranged?'地点及说明':'备注'}}<textarea v-model="note" rows="2" placeholder="选填"/></label>
      <p v-if="warning||error" class="error" role="alert">{{warning||error}}<ConflictLink v-if="!warning"/></p>
      <button class="primary" :disabled="busy"><Check :size="16"/>{{arranged?'保存面试安排':'登记结果'}}</button>
    </form>
  </div>
  <ReasonDialog :candidate="a" v-if="popup" title="面试未通过" :standard="a.rounds[0].standard" :initial="note" @close="popup=false;clear()" @submit="save"/>
</div>
</template>
<style scoped>
.entry{gap:13px}
.entry .line{margin-bottom:7px}
.split{grid-template-columns:minmax(0,1.55fr) minmax(320px,1fr)}
.readonly{grid-template-columns:1fr}
.timeline>div>small{display:block;margin-top:6px}
@media(max-width:879px){.split{grid-template-columns:1fr}.entry{grid-row:1}}
</style>
