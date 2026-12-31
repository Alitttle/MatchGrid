<script setup lang="ts">
import {computed,ref,reactive,watch} from 'vue'
import {ChevronDown,Download,Search} from 'lucide-vue-next'
import {api,type Row} from '../api'
import {fmt} from '../store'

const props=defineProps<{data:Row}>()
const filters=reactive({job:'',version:'',start:'',end:''})
const states:Record<string,string[]>={'待联系':['跟进中','已关闭'],'跟进中':['已转化','已关闭'],'已转化':[],'已关闭':['跟进中']}
const stateName:Record<string,string>={pending:'待复核',adopted:'已采纳',rejected:'已驳回',expired:'已失效'}
const leadFilter=ref(''),query=ref(''),count=ref(10),pending=ref(false),err=ref(''),notice=ref('')
const savedId=ref(''),failedId=ref(''),saveProblem=ref('')
const all=ref<Row[]>(props.data.leads.map((x:Row)=>({...x,next:x.state,savedNote:x.note})))
const changed=(x:Row)=>x.state!==x.next||x.note!==x.savedNote
const edits=computed(()=>all.value.filter(changed).length)
const modified=computed(()=>edits.value>0)
const stateTotals=computed(()=>Object.keys(states).map(name=>({name,count:all.value.filter(x=>x.state===name).length})))
function changeFilter(name:string){
  leadFilter.value=leadFilter.value===name?'':name
  if(name==='draft') query.value=''
}
const leads=computed(()=>all.value.filter(x=>(!leadFilter.value||(leadFilter.value==='draft'?changed(x):x.state===leadFilter.value))&&
  [x.company,x.contact,x.needs].join(' ').toLowerCase().includes(query.value.trim().toLowerCase())))
const waiting=computed(()=>all.value.filter(x=>x.state==='待联系').length)
function showWaiting(){
  query.value=''
  leadFilter.value='待联系'
  count.value=10
}
defineExpose({modified,pending,waiting,showWaiting})
watch([leadFilter,query],()=>{count.value=10})
watch(filters,()=>{err.value=notice.value=''})
async function follow(x:Row){
  if(pending.value||!changed(x))return
  pending.value=true
  saveProblem.value=failedId.value=savedId.value=''
  try{
    const {lead}=await api('/platform/leads/'+x.id,{state:x.next,note:x.note,updated_at:x.updated_at})
    Object.assign(x,lead,{next:lead.state,savedNote:lead.note})
    savedId.value=x.id
  }catch(e:any){failedId.value=x.id;saveProblem.value=e.message}
  finally{pending.value=false}
}
async function download(format:string){
  if(pending.value)return
  err.value=notice.value=''
  if(filters.start&&filters.end&&filters.start>filters.end){err.value='起始日期不能晚于结束日期。';return}
  if(!confirm('确认导出范围内已复核的改分记录？文件不含姓名、联系方式、简历和自由文本。'))return
  pending.value=true
  try{
    const rows:Row[]=await api('/platform/export',{...filters,confirmed:true})
    if(!rows.length){notice.value='当前范围暂无已复核改分记录。';return}
    const cols=Object.keys(rows[0])
    const body=format==='csv'?'\ufeff'+[cols.join(','),...rows.map(row=>cols.map(k=>row[k]??'').join(','))].join('\r\n'):rows.map(row=>JSON.stringify(row)).join('\n')
    const link=document.createElement('a')
    link.href=URL.createObjectURL(new Blob([body],{type:format==='csv'?'text/csv;charset=utf-8':'application/x-ndjson'}))
    link.download='MatchGrid-feedback.'+format
    link.click()
    setTimeout(()=>URL.revokeObjectURL(link.href),5000)
    notice.value='已生成 '+rows.length+' 条记录'
  }catch(e:any){err.value=e.message}
  finally{pending.value=false}
}
</script>
<template>
<div class="stack">
  <section class="card stack">
    <div class="line"><h3>试用与合作线索 <small>{{leads.length}} 条匹配</small></h3>
      <small v-if="waiting">{{waiting}} 条预约等待联系</small></div>
    <div class="statuses" v-if="all.length" role="group" aria-label="按跟进状态筛选">
      <button v-for="t in stateTotals" :key="t.name" :aria-pressed="leadFilter===t.name" @click="changeFilter(t.name)">{{t.name}}<b>{{t.count}}</b></button>
      <button v-if="edits||leadFilter==='draft'" :aria-pressed="leadFilter==='draft'" @click="changeFilter('draft')">未保存<b>{{edits}}</b></button>
    </div>
    <div class="find">
      <label><Search :size="16"/><input v-model="query" type="search" aria-label="搜索线索" placeholder="搜索企业、联系人或需求"></label>
      <select v-model="leadFilter" aria-label="筛选线索"><option value="">全部状态</option><option v-if="edits||leadFilter==='draft'" value="draft">未保存</option><option v-for="(_,s) in states" :key="s">{{s}}</option></select>
    </div>
    <p v-if="savedId" role="status" class="notice good">跟进记录已更新</p>
    <p v-if="!leads.length" class="empty">{{all.length?'暂无匹配的线索。':'暂无预约。访客可从官网预约产品演示。'}}
      <button v-if="all.length" class="link" @click="query=leadFilter=''">清空筛选</button></p>
    <div v-else>
      <details v-for="x in leads.slice(0,count)" :key="x.id">
        <summary>
          <b>{{x.company}} <small v-if="changed(x)" class="late">未保存</small></b>
          <small>{{fmt(x.created_at)}}</small>
          <span class="badge" :class="x.state==='已转化'?'good':x.state==='待联系'?'warn':'gray'">{{x.state}}</span>
          <ChevronDown :size="15"/>
        </summary>
        <form class="inset stack" :inert="pending" @submit.prevent="follow(x)" @input="savedId=failedId=''">
          <div class="line"><span>{{x.contact}}　{{x.channel}}</span><small>招聘规模 {{x.scale||'未填写'}}</small></div>
          <p class="wrap">{{x.needs}}</p>
          <div class="edit">
            <label>跟进状态<select v-model="x.next"><option>{{x.state}}</option><option v-for="s in states[x.state]" :key="s">{{s}}</option></select></label>
            <label>跟进备注<textarea maxlength="1000" v-model="x.note" rows="2" placeholder="记录沟通结果和下次跟进事项"/></label>
          </div>
          <p v-if="failedId===x.id" class="error" role="alert">{{saveProblem}}</p>
          <div class="actions"><button class="primary" :disabled="pending||!changed(x)">保存跟进</button>
            <button v-if="changed(x)" type="button" @click="x.next=x.state;x.note=x.savedNote;failedId=''">撤销修改</button></div>
        </form>
      </details>
    </div>
    <button v-if="count<leads.length" @click="count+=10">查看更多线索</button>
  </section>
  <section class="card stack export">
    <div class="line"><h3>改分反馈</h3>
      <div class="actions"><span v-for="r in data.feedback" :key="r.status" class="badge">{{stateName[r.status]}} {{r.n}}</span></div>
    </div>
    <p class="sub" v-if="!data.feedback.length">暂无改分记录。经理复核分数修正后，可导出数值对照样本。</p>
    <p class="sub" v-else>仅导出已复核的数值对照。所选日期按北京时间计算。</p>
    <div class="range">
      <label>起始日期<input type="date" v-model="filters.start"></label><label>结束日期<input type="date" v-model="filters.end"></label>
      <label>岗位<select v-model="filters.job"><option value="">全部岗位</option><option v-for="j in data.jobs" :key="j.id" :value="j.id">{{j.title}}</option></select></label>
      <label>提示词<select v-model="filters.version"><option value="">所有版本</option><option v-for="p in data.prompts" :key="p.version" :value="p.version">V{{p.version}}</option></select></label>
    </div>
    <div class="actions"><button v-for="f in ['jsonl','csv']" :key="f" @click="download(f)" :disabled="pending"><Download :size="14"/>导出 {{f.toUpperCase()}}</button>
      <button v-if="Object.values(filters).some(Boolean)" class="link" @click="filters.start=filters.end=filters.job=filters.version=''">清空筛选</button>
    </div>
    <p v-if="notice" role="status" class="notice">{{notice}}</p><p v-if="err" role="alert" class="error">{{err}}</p>
  </section>
</div>
</template>
<style scoped>
.sub{font-size:13px}
h3 small{margin-left:8px;font-weight:400}
.find,.edit,.range{display:grid;grid-template-columns:minmax(0,1fr) 155px;gap:12px}
.edit{grid-template-columns:180px minmax(0,1fr)}
.find label{position:relative}
.find svg{position:absolute;top:50%;left:12px;transform:translateY(-50%);color:var(--sub)}
.find input{padding-left:36px}
.range{grid-template-columns:repeat(2,minmax(145px,1fr)) minmax(0,1.3fr) minmax(118px,.8fr)}
details{border-top:1px solid var(--line)}
summary{display:grid;grid-template-columns:minmax(0,1fr) 150px 64px 18px;gap:10px;align-items:center;cursor:pointer;padding:15px 0}
summary .badge{justify-self:start}
details[open] summary svg{transform:rotate(180deg)}
details form{margin-bottom:14px}
@media(max-width:1190px){.range{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:680px){summary{grid-template-columns:minmax(0,1fr) 60px 18px;gap:6px}summary>small{grid-area:2/1/-1/4}.edit{grid-template-columns:1fr}.find{grid-template-columns:minmax(0,1fr) 110px}}
@media(max-width:440px){.range,.find{grid-template-columns:1fr}}
.statuses{display:flex;gap:10px;flex-wrap:wrap}
.statuses button{display:flex;justify-content:center;align-items:center;border-radius:999px;gap:8px;font-size:13px;background:var(--raised);border:1px solid transparent}
.statuses button:enabled:hover{border-color:var(--border)}
.statuses button[aria-pressed=true]{background:var(--signal);color:white}
.statuses b{min-width:22px;height:22px;padding-inline:6px;display:grid;place-items:center;border-radius:999px;background:white;font-size:12px}
.statuses [aria-pressed=true] b{background:var(--ink);color:white}
.find input,.find select,.export button:not(.link){border-radius:999px}
.export .actions button:not(.link){border:0;background:var(--ink);color:white}
.export .actions button:not(.link):enabled:hover{background:var(--primary-hover)}
.export .actions button svg{color:#b5d2ff}
summary:hover b{color:var(--link)}
details[open] summary{font-size:15px}
details[open] summary svg{color:var(--link)}
@media(max-width:680px){
  .statuses{gap:6px}
  .statuses button{gap:6px;min-height:35px;padding:5px 10px}
}
@media(prefers-reduced-motion:no-preference){
  summary svg{transition:transform .25s var(--ease)}
  details[open] form{animation:show-panel .22s var(--ease)}
}
</style>
