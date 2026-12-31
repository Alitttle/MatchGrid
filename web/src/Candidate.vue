<script setup lang="ts">
import {computed, nextTick, onUnmounted, reactive, ref, watch} from 'vue'
import {ArrowDown, ArrowRight, ArrowUpRight, Check, RefreshCw} from 'lucide-vue-next'
import {base,api,type Row} from './api'
import {role,item,tab,go,act,fmt,dirty,busy,load,report,statusClass,error,message,send,canLeave} from './store'
import MaskedField from './components/MaskedField.vue'
import ReturnBar from './components/ReturnBar.vue'
import ReviewEvidence from './components/ReviewEvidence.vue'
import ReviewDecision from './components/ReviewDecision.vue'
import ReviewLog from './components/ReviewLog.vue'
import Standard from './Standard.vue'
import History from './History.vue'
import Outcomes from './Outcomes.vue'

const a=computed(()=>item.value!)
const roundId=ref('')
const r=computed<Row>(()=>a.value.rounds.find((v:Row)=>v.id===roundId.value)||a.value.rounds[0])
const historical=computed(()=>r.value.id!==a.value.round_id||!a.value.current)
const mine=computed(()=>!historical.value&&!a.value.paused&&a.value.job_status!=='closed')
const resolving=computed(()=>role.value==='manager'&&r.value.corrections.some((c:Row)=>c.status==='pending'))
const needsDecision=computed(()=>mine.value&&a.value.todo&&!['pending_arrange','tracking'].includes(r.value.status))
const toResults=computed(()=>mine.value&&a.value.todo&&['pending_arrange','tracking'].includes(r.value.status))
const used=computed(()=>r.value.standard)
const stages=['专员核验','按需复核','部门选择','面试反馈','结果跟进','实际入职']
const step=computed(()=>({pending_specialist:0,need_supplement:0,pending_manager:1,pending_dept:2,
  pending_arrange:3,tracking:a.value.kind==='arranged'?3:4,finished:5} as Record<string,number>)[r.value.status])
const stateNote=computed(()=>{
  if (historical.value) return '历史评审 · 第 '+r.value.round_no+' 轮，仅供查阅'
  if (a.value.job_status==='closed') return '本岗位已结束，仅可查阅材料和历史。'
  if (a.value.paused) return '岗位标准正在确认，暂停分析和选送。'
  if (a.value.next) return '下一步由'+a.value.next+'处理'
  return r.value.status==='stopped'?'本轮未推进':a.value.result
})
const edits=reactive({decision:false,evidence:false,results:false})
watch(edits,()=>dirty.value=Object.values(edits).some(Boolean),{flush:'sync'})
const url=(id:string)=>base+'/resume-versions/'+id+'/content'
function confirmPdf(){return confirm('简历原件可能包含联系方式，查看将记入审计记录。确认打开？')}
function showRound(id:string){
  if (r.value.id!==id && !canLeave()) return
  if (r.value.id!==id) Object.assign(edits,{decision:false,evidence:false,results:false})
  roundId.value=id
  tab.value=0
  window.scrollTo(0,0)
}
const evidence=ref<InstanceType<typeof ReviewEvidence>>()
async function jump(id='decision') {
  if (id==='draft-materials') evidence.value?.expandDraft()
  await nextTick()
  const el=document.getElementById(id)
  el?.focus({preventScroll:true})
  el?.scrollIntoView({block:'start'})
}
const pollError=ref('')
let timer=0, alive=true
async function poll() {
  if (!alive||!item.value||role.value!=='specialist'||a.value.rounds[0].analysis?.status!=='running') return
  pollError.value=''
  try{
    const v=await api('/applications/'+a.value.id+'/analyses')
    if(!alive||!item.value) return
    if(v.analysis?.status!=='running'){
      await load(location.pathname,true)
      if(alive&&item.value&&a.value.rounds[0].analysis?.status==='running') {
        pollError.value='读取分析结果失败，请重试。'
      }
      return
    }
    timer=window.setTimeout(poll,1100)
  } catch(e:any) {
    if(!alive)return
    if (e.status===401) report(e)
    else if (e.status===403||e.status===404) await load(location.pathname,true)
    else pollError.value='分析进度暂时无法读取，已保留正在填写的内容。'
  }
}
watch(()=>item.value?.rounds?.[0]?.analysis?.status,status=>{
  clearTimeout(timer)
  if(status==='running') timer=window.setTimeout(poll,550)
},{immediate:true})
onUnmounted(()=>{alive=false;clearTimeout(timer)})
// 分析、补录和改分只更新材料，不能卸载另一栏已经填写的意见。
async function updateMaterials(action:string,payload:Row) {
  const current=a.value
  await send('/applications/'+current.id+'/'+action,{rev:current.rev,round_id:current.round_id,...payload},async()=>{
    if(action==='resolve') edits.decision=false
    else edits.evidence=false
    await load(location.pathname,true)
    await nextTick()
    if(!error.value) message(({analyze:'已提交分析',manual:'人工核验已保存',correct:'已提交修正申请',resolve:'已保存改分结论'} as Record<string,string>)[action])
  })
}
</script>
<template>
<ReturnBar/>
<div class="line applicant-title">
  <div>
    <h1 tabindex="-1">{{a.name}}<span class="badge" :class="statusClass(r.label)">{{r.label}}</span></h1>
    <p class="sub">{{a.job}} · {{used.priority===0?'普通岗位':used.priority?'重点岗位':'历史岗位'}} · 标准 V{{used.version}} · 原件 V{{r.file.version}}<span v-if="r.file.source"> · {{r.file.source}}</span></p>
    <MaskedField :candidate="a"/>
  </div>
  <div class="actions">
    <button @click="go('/jobs/'+a.job_id)">查看岗位标准<ArrowUpRight :size="15"/></button>
    <button v-if="needsDecision&&tab===0" class="jump" @click="jump()">填写意见<ArrowDown :size="14"/></button>
    <button v-if="toResults&&tab!==2" class="primary" @click="tab=2">前往面试与结果<ArrowRight :size="14"/></button>
    <button class="primary" v-if="mine&&role==='specialist'&&r.status==='stopped'&&a.active!==r.standard_id&&a.job_status==='recruiting'" @click="act('reevaluate',{standard_id:a.active})">按新标准重评</button>
  </div>
</div>
<section class="card tracker">
  <div class="line">
    <b :class="{late:a.paused}">{{stateNote}}</b>
    <button v-if="r.id!==a.round_id" class="link" @click="showRound(a.round_id)">返回最近一轮</button>
    <small v-else-if="a.in_progress">进入环节 {{a.entered?fmt(a.entered):'未知'}}<span v-if="a.overdue" class="late"> · 已超时</span></small>
  </div>
  <ol class="steps" v-if="!historical&&r.status!=='stopped'&&(r.status!=='finished'||a.kind==='onboarded')">
    <li v-for="(s,i) in stages" :key="s" :class="{past:i<step||a.kind==='onboarded',now:i===step&&a.kind!=='onboarded'}" :aria-current="i===step?'step':undefined">
      <i><Check v-if="i<step||a.kind==='onboarded'" :size="13"/><template v-else>{{i+1}}</template></i>
      {{i===1&&r.direct?'专员直推':s}}
    </li>
  </ol>
</section>
<nav class="tabs" aria-label="候选人资料">
  <button v-for="(s,i) in ['简历与核验','标准与版本','面试与结果','操作历史']" :key="s" :class="{on:tab===i}" :aria-pressed="tab===i" @click="tab=i">{{s}}</button>
</nav>
<div v-if="pollError" class="notice warn line" role="alert">{{pollError}}<button @click="poll"><RefreshCw :size="14"/>重新读取</button></div>
<div v-show="tab===0" class="review" :class="{reading:!needsDecision}">
  <div class="stack">
    <ReviewEvidence ref="evidence" :key="r.id" :round="r" :allow="mine" :active="tab===0" @dirty="edits.evidence=$event" @refresh="updateMaterials"/>
    <ReviewLog v-if="needsDecision" :round="r"/>
  </div>
  <ReviewDecision v-if="needsDecision" :a="a" :round="r" :blocked="edits.evidence" :key="r.id+'-'+r.status+'-'+resolving"
      @dirty="edits.decision=$event" @materials="jump('draft-materials')" @refresh="updateMaterials"/>
  <ReviewLog v-else :round="r"/>
</div>
<section class="card stack" v-if="tab===1">
  <h3>原件版本</h3>
  <div v-for="x in a.files" :key="x.id" class="line file-row">
    <span v-if="x.unavailable">V{{x.version}} · 原件已失效</span>
    <a v-else @click="!confirmPdf()&&$event.preventDefault()" :href="url(x.id)" target="_blank" rel="noopener">V{{x.version}} · {{x.file_name}} <ArrowUpRight :size="14"/></a>
    <small>{{x.author}} · {{fmt(x.uploaded_at)}} · {{x.source}}</small>
  </div>
  <h3>评审版本</h3>
  <div v-for="v in a.rounds" :key="v.id" class="inset stack">
    <div class="line">第 {{v.round_no}} 轮 · {{v.label}} · 原件 V{{v.file.version}}<button @click="showRound(v.id)">查看本轮核验</button></div>
    <Standard :s="v.standard"/>
  </div>
</section>
<div v-show="tab===2">
  <div v-if="r.id!==a.round_id" class="notice line">
    <span>面试与结果按最近一轮展示。你正在查阅第 {{r.round_no}} 轮的核验材料。</span>
    <button @click="showRound(a.round_id);tab=2">查看最近一轮结果</button>
  </div>
  <Outcomes v-else :a="a" :key="r.id" :allow="mine&&a.todo" @dirty="edits.results=$event"/>
</div>
<section class="card" v-if="tab===3"><History :events="a.history"/></section>
</template>
<style scoped>
.applicant-title h1{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
.applicant-title .sub{margin-top:5px;font-size:13px}
.applicant-title :deep(.actions){justify-content:flex-start}
.jump{display:none}
.tracker{display:grid;gap:15px;padding:16px var(--card-pad)}
.tracker b{font-size:14px}
.steps{display:flex;align-items:center;padding:0;list-style:none;gap:12px;font-size:13px;color:var(--sub)}
.steps li{display:flex;gap:8px;align-items:center;white-space:nowrap}
.steps li:not(:last-child){flex:1}
.steps li:not(:last-child)::after{content:"";height:1px;background:var(--line);flex:1;margin-left:4px}
.steps i{display:grid;place-items:center;width:22px;height:22px;border-radius:50%;font-weight:540;font-style:normal;font-size:12px;background:var(--active)}
.steps .now{color:var(--ink);font-weight:600}
.steps .now i{background:var(--brand);color:white}
.steps .past i{color:var(--link);background:var(--soft)}
.steps .past::after{background:var(--brand)!important}
.review{display:grid;grid-template-columns:minmax(0,1.8fr) minmax(334px,1fr);gap:var(--gap);align-items:start}
.reading{grid-template-columns:minmax(0,1.3fr) minmax(320px,1fr)}
.file-row{border-bottom:1px solid var(--rule);padding-bottom:12px}
.file-row a{text-decoration:none}
@media(max-width:959px){
  .review{grid-template-columns:1fr}
  .jump{display:inline-flex}
}
@media(max-width:820px){
  .steps{display:grid;grid-template-columns:repeat(3,1fr);gap:12px 6px}
  .steps li{font-size:12px;gap:5px}
  .steps li::after{display:none}
}
@media(max-width:639px){
  .applicant-title .actions{gap:8px;width:100%}
  .applicant-title .actions button{flex:1;font-size:13px;padding:6px}
  .tracker{padding:14px;gap:12px}
  .tracker .line{gap:3px}
  .tabs{gap:16px}
  .tabs button{font-size:13px}
  .steps i{width:19px;height:19px}
}
@media(max-width:358px){.steps{grid-template-columns:repeat(2,1fr)}}
</style>
