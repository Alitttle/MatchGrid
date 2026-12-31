<script setup lang="ts">
import {computed, nextTick, onMounted, onUnmounted, ref, watch} from 'vue'
import {ArrowLeft, ArrowRight, ArrowUpRight, Columns2, LoaderCircle, Search, X} from 'lucide-vue-next'
import {api, type Row} from '../api'
import {detail, filters, load, statusClass} from '../store'
import {apps, comparisonGroups} from '../workflow'

const props=defineProps<{standardId?:string, preselect?:string[]}>()
const emit=defineEmits(['close'])
const dialog=ref<HTMLDialogElement>(),body=ref<HTMLElement>(),heading=ref<HTMLElement>()
const selected=ref<string[]>([]),query=ref(''),more=ref(12),pending=ref(false),error=ref('')
const compared=ref<Row[]>([])
let alive=true
const buckets=computed(()=>comparisonGroups(apps.value))
const groupId=ref(buckets.value.find(list=>props.standardId?list[0].standard_id===props.standardId:
  list[0].job_id===filters.job&&(!filters.version||String(list[0].version)===filters.version))?.[0]?.standard_id || buckets.value[0]?.[0]?.standard_id || '')
const group=computed(()=>buckets.value.find(list=>list[0].standard_id===groupId.value)||[])
if(props.standardId===groupId.value&&props.preselect){
  const matches=props.preselect.filter(id=>group.value.some(x=>x.id===id))
  if(matches.length<=3) selected.value=matches
}
const shown=computed(()=>{
  const q=query.value.trim().toLowerCase()
  const rows=group.value.filter(a=>[a.name,a.label,a.analysis_status].join(' ').toLowerCase().includes(q))
  // 从选人工作台进入时优先显示该岗位待选记录，避免默认勾选落到下一页。
  if(props.standardId===groupId.value) rows.sort((a,b)=>Number(b.todo&&b.status==='pending_dept')-Number(a.todo&&a.status==='pending_dept'))
  return rows
})
const chosen=computed(()=>selected.value.map(id=>group.value.find(a=>a.id===id)).filter((a):a is Row=>!!a))
const criteria=computed<Row[]>(()=>compared.value[0]?.rounds[0].standard.criteria||[])
const facts=computed<Row[]>(()=>compared.value.map(a=>{
  const r=a.rounds[0]
  const byId=Object.fromEntries((r.analysis?.evidence||[]).map((e:Row)=>[e.criterion_id,e]))
  return {id:a.id,name:a.name,byId,manual:r.manual,analysis:r.analysis,decision:r.decisions.at(-1)}
}))
watch(groupId,()=>{selected.value=[];query.value=error.value='';more.value=12})
watch(query,()=>more.value=12)
onMounted(()=>dialog.value?.showModal())
onUnmounted(()=>{alive=false})
function remove(id:string){selected.value=selected.value.filter(x=>x!==id)}
async function switchBody(rows:Row[]) {
  compared.value=rows
  await nextTick()
  body.value?.scrollTo(0,0)
  heading.value?.focus({preventScroll:true})
}
async function compare(){
  if(chosen.value.length<2||chosen.value.length>3||pending.value)return
  error.value=''
  pending.value=true
  const rows=[...chosen.value]
  try {
    const details:Row[]=await Promise.all(rows.map(x=>api('/applications/'+x.id)))
    if(!alive)return
    if(details.some((a,i)=>a.id!==rows[i].id||a.round_id!==rows[i].round_id||!a.current||
       a.standard_id!==groupId.value||a.job_id!==rows[0].job_id||a.rev!==rows[i].rev)){
      throw Object.assign(new Error('应聘记录有更新，请核对后重新对照。'),{status:409})
    }
    await switchBody(details)
  } catch(e:any){
    if (!alive)return
    error.value=e.message
    if([403,404,409].includes(e.status)){
      await load(location.pathname,true)
      if(!alive)return
      if(!group.value.length)groupId.value=buckets.value[0]?.[0]?.standard_id||''
      selected.value=chosen.value.map(a=>a.id)
    }
  } finally{pending.value=false}
}
function open(a:Row){
  dialog.value?.close()
  detail(a)
}
</script>
<template>
<dialog ref="dialog" aria-labelledby="compare-title" class="comparison" :class="{expanded:compared.length}" @close="emit('close')">
  <div class="panel">
    <header class="line">
      <h2 id="compare-title" ref="heading" tabindex="-1"><Columns2 :size="18"/>候选人对照</h2>
      <button class="bare" aria-label="关闭对照" @click="dialog?.close()"><X :size="18"/></button>
    </header>
    <div class="body" ref="body">
      <div v-if="!compared.length" class="stack choose">
        <p v-if="error" role="alert" class="error">{{error}}</p>
        <template v-if="buckets.length">
          <p class="sub">从你有权查看的当前轮次中，选取同一岗位、同一版标准下的 2 至 3 份应聘。</p>
          <label>岗位与标准<select v-model="groupId" :disabled="pending">
            <option v-for="list in buckets" :key="list[0].standard_id" :value="list[0].standard_id">{{list[0].job}} · V{{list[0].version}} · {{list.length}} 份</option>
          </select></label>
          <label class="search"><Search :size="15"/><input type="search" aria-label="在候选人中查找" placeholder="搜索姓名或当前环节" v-model="query" :disabled="pending"></label>
          <div>
            <label class="entry" v-for="x in shown.slice(0,more)" :class="{picked:selected.includes(x.id)}" :key="x.id">
              <input type="checkbox" v-model="selected" :value="x.id" :disabled="pending||selected.length>=3&&!selected.includes(x.id)">
              <span><b>{{x.name}}</b><small>原件 V{{x.file_version}} · {{x.analysis_status}}</small></span>
              <span class="badge" :class="statusClass(x.label)">{{x.label}}</span>
            </label>
            <p v-if="!shown.length" role="status" class="empty">未找到匹配的应聘记录。</p>
          </div>
          <button v-if="more<shown.length" @click="more+=12">查看更多（{{more}} / {{shown.length}}）</button>
        </template>
        <p v-else class="empty">同一岗位、同一版标准下至少需要两份可见的当前应聘记录。</p>
      </div>
      <div v-else class="matrix" :style="{'--count':compared.length}">
        <div class="line intro"><b>{{compared[0].job}} · 标准 V{{compared[0].version}}</b><small>按选择顺序展示，分析结果仅供核验。</small></div>
        <div class="columns names">
          <div v-for="a in compared" :key="a.id">
            <button class="link" :aria-label="'查看'+a.name+'的完整记录'" @click="open(a)">{{a.name}}<ArrowUpRight :size="14"/></button>
            <small>{{a.label}}<span class="original">原件 V{{a.file_version}}</span></small>
          </div>
        </div>
        <section>
          <h4>当前采用分</h4>
          <div class="columns">
            <div v-for="(a,i) in compared" :key="a.id">
              <span class="sr-only">{{a.name}}</span>
              <strong>{{a.score??'—'}}</strong><small>{{a.analysis_status}}{{facts[i].analysis?.score_corrected?' · 已修正':''}}</small>
            </div>
          </div>
        </section>
        <section v-for="c in criteria" :key="c.id">
          <h4>{{c.label}} <span>{{c.redline?'红线':c.kind==='required'?'必备':'加分'}} · 权重 {{c.weight??'未设定'}}</span></h4>
          <div class="columns">
            <div v-for="x in facts" :key="x.id">
              <span class="sr-only">{{x.name}}</span>
              <template v-if="x.byId[c.id]">
                <span class="badge" :class="x.byId[c.id].finding==='met'?'good':'warn'">{{x.byId[c.id].finding_label}}</span>
                <p v-if="x.byId[c.id].quote" class="wrap">{{x.byId[c.id].quote}}</p>
                <small>{{[x.byId[c.id].location,x.byId[c.id].gap].filter(Boolean).join(' · ')}}</small>
              </template>
              <small v-else>{{x.manual?'见下方人工核验':'暂无逐项依据'}}</small>
            </div>
          </div>
        </section>
        <section v-if="facts.some(x=>x.manual)">
          <h4>人工核验</h4>
          <div class="columns">
            <div v-for="x in facts" :key="x.id"><span class="sr-only">{{x.name}}</span>
              <p v-if="x.manual">{{x.manual.facts}} · {{x.manual.items}}</p><small v-if="x.manual">待核实　{{x.manual.unknowns}}</small>
              <small v-else>暂无人工核验</small>
            </div>
          </div>
        </section>
        <section>
          <h4>最近可见意见</h4>
          <div class="columns">
            <div v-for="x in facts" :key="x.id"><span class="sr-only">{{x.name}}</span>
              <p class="wrap">{{x.decision?.opinion||'暂无意见'}}</p><small v-if="x.decision">{{x.decision.name}}</small>
            </div>
          </div>
        </section>
      </div>
    </div>
    <footer v-if="compared.length" class="line">
      <button @click="switchBody([])"><ArrowLeft :size="15"/>重新选择</button>
      <button class="primary" @click="dialog?.close()">完成对照</button>
    </footer>
    <footer v-else-if="buckets.length" class="line">
      <div class="chosen">
        <small aria-live="polite">已选 {{chosen.length}} / 3</small>
        <button v-for="a in chosen" :key="a.id" :title="'取消选择'+a.name" :disabled="pending" @click="remove(a.id)">{{a.name}}<X :size="12"/></button>
      </div>
      <button class="primary" :disabled="chosen.length<2||pending" @click="compare">
        <LoaderCircle v-if="pending" :size="15" class="spin"/>{{pending?'读取中…':'开始对照'}}<ArrowRight v-if="!pending" :size="14"/>
      </button>
    </footer>
  </div>
</dialog>
</template>
<style scoped>
dialog.comparison{padding:0;width:min(560px,94vw);overflow:hidden}
dialog.expanded{width:min(1050px,95vw)}
.panel{display:flex;flex-direction:column;max-height:90dvh}
.body{overflow:auto;overscroll-behavior:contain}
header,footer{padding:13px var(--card-pad);gap:12px}
header{border-bottom:1px solid var(--line)}
footer{border-top:1px solid var(--line)}
header h2,.chosen{display:flex;gap:8px;align-items:center}
.choose{padding:var(--card-pad);font-size:13px}
.search{position:relative}
.search svg{position:absolute;top:50%;left:12px;transform:translateY(-50%)}
.search input{padding-left:36px}
.entry{display:grid;grid-template-columns:18px minmax(0,1fr) auto;gap:12px;align-items:center;cursor:pointer;padding:10px;border-bottom:1px solid var(--rule);min-height:62px}
.entry:has(input:disabled){color:var(--sub);cursor:default}
.entry:hover{background:var(--raised)}
.entry.picked{background:var(--soft)}
.entry small,.columns small{display:block;margin-top:3px;font-weight:400}
.chosen{flex-wrap:wrap;gap:6px}
.chosen button{padding:4px 7px;min-height:30px;font-size:12px}
.matrix{font-size:14px}
.intro{padding:14px var(--card-pad);gap:4px}
.columns{display:grid;grid-template-columns:repeat(var(--count),minmax(0,1fr))}
.columns>div{padding:14px var(--card-pad);overflow-wrap:anywhere}
.columns>div+div{border-left:1px solid var(--line)}
.columns strong{font-size:20px;font-weight:570}
.columns p{font-size:13px;line-height:1.7}
.columns .badge+p{margin-top:6px}
.names{position:sticky;top:0;background:white;border-top:1px solid var(--line);border-bottom:1px solid var(--line);z-index:1}
.original{white-space:nowrap}
.original::before{content:' · '}
.names .link{font-size:16px;font-weight:600;text-align:left;white-space:normal;justify-content:flex-start}
h4{background:var(--raised);padding:10px var(--card-pad);font-size:14px}
h4 span{margin-left:8px;font-weight:430;font-size:12px;color:var(--sub)}
@media(max-width:640px){
  dialog.comparison{width:100vw;max-width:100vw;height:100dvh;max-height:100dvh;border-radius:0}
  .panel{height:100dvh;max-height:100dvh}
  .body{flex:1}
  .columns>div{padding:10px}
  .columns .badge{padding-inline:5px;font-size:12px}
  .columns small{font-size:12px}
  .names .link{font-size:14px}
  .original{display:block}
  .original::before{content:''}
  .names .link svg{display:none}
  footer{padding-bottom:max(14px,env(safe-area-inset-bottom))}
  .chosen{flex:auto}
  .chosen+.primary{margin-left:auto}
  .chosen button{min-height:36px!important}
}
</style>
