<script setup lang="ts">
import {computed, nextTick, onMounted, ref, watchEffect} from 'vue'
import {ArrowUpRight, Building2, ChartNoAxesCombined, GitCompare, Inbox, RefreshCw, SlidersHorizontal} from 'lucide-vue-next'
import {api,type Row} from './api'
import {dirty,busy,canLeave,me} from './store'
import Admin from './Admin.vue'
import UsagePanel from './components/UsagePanel.vue'
import TenantSettings from './components/TenantSettings.vue'
import PromptVersions from './components/PromptVersions.vue'
import LeadFeedback from './components/LeadFeedback.vue'

const tabs=[
  {id:'tenant',short:'企业',name:'企业配置',icon:Building2,sub:'设置工作台外观、筛选条件限制词和用量单价。'},
  {id:'rules',short:'规则',name:'评分规则管理',icon:SlidersHorizontal,sub:''},
  {id:'prompts',short:'提示词',name:'提示词版本',icon:GitCompare,sub:'对照历史版本，复核后再应用到新的分析任务。'},
  {id:'usage',short:'用量',name:'AI 用量与成本',icon:ChartNoAxesCombined,sub:'查看已记录的调用量、耗时、估算费用和分析失败记录。'},
  {id:'feedback',short:'线索',name:'评测与线索',icon:Inbox,sub:'导出已复核的改分记录，跟进官网提交的预约。'}
]
const current=ref(tabs[0]),rulesVisited=ref(false),revision=ref(0)
const data=ref<Row>(),loading=ref(false),err=ref('')
const rules=ref<InstanceType<typeof Admin>>(),tenant=ref<InstanceType<typeof TenantSettings>>()
const prompts=ref<InstanceType<typeof PromptVersions>>(),feedback=ref<InstanceType<typeof LeadFeedback>>()
const main=ref<HTMLElement>()
const failures=computed(()=>data.value?.calls.filter((c:Row)=>c.status==='failed').length||0)
async function openWork(id:'usage'|'feedback'){
  if(busy.value)return
  if(id==='feedback') feedback.value?.showWaiting()
  await change(id)
  if(id==='usage'){
    const heading=main.value?.querySelector<HTMLElement>('#analysis-failures')
    heading?.focus({preventScroll:true})
    heading?.scrollIntoView({block:'start'})
  }
}
const edited=computed<Record<string,boolean>>(()=>({
  tenant:!!tenant.value?.modified,rules:!!rules.value?.modified,prompts:!!prompts.value?.modified,feedback:!!feedback.value?.modified
}))
watchEffect(()=>{
  dirty.value=Object.values(edited.value).some(Boolean)
  busy.value=!!(loading.value||tenant.value?.pending||rules.value?.pending||prompts.value?.pending||feedback.value?.pending)
})
async function change(id:string){
  if(busy.value||id===current.value.id)return
  const target=tabs.find(s=>s.id===id)
  if(!target)return
  current.value=target
  if(id==='rules')rulesVisited.value=true
  document.title=target.name+' · MatchGrid'
  err.value=''
  await nextTick()
  main.value?.querySelector<HTMLElement>('h1')?.focus({preventScroll:true})
  window.scrollTo(0,0)
}
async function refresh(){
  if (loading.value||!canLeave())return
  loading.value=true
  err.value=''
  try {
    data.value=await api('/platform/overview')
    revision.value++
    rulesVisited.value=false
    if(me.value){
      const {name,color,logo}=data.value!.tenant
      me.value.brand={name,color,logo}
    }
  } catch(e:any){err.value=e.message}
  finally{loading.value=false}
}
onMounted(refresh)
</script>
<template>
<div class="platform">
  <Teleport defer to="#platform-menu">
    <nav aria-label="平台导航" :style="{'--steps':tabs.length,'--position':tabs.findIndex(t=>t.id===current.id)}">
      <button v-for="t in tabs" :key="t.id" :aria-label="t.name" :aria-description="edited[t.id]?'存在未保存的修改':undefined" :disabled="busy" :aria-current="current.id===t.id?'page':undefined" :aria-pressed="current.id===t.id" @click="change(t.id)">
        <component :is="t.icon" :size="17"/><span class="long">{{t.name}}</span><span class="short">{{t.short}}</span><i v-if="edited[t.id]" aria-hidden="true" title="存在未保存的修改"/>
      </button>
    </nav>
  </Teleport>
  <main ref="main" class="stack">
    <div class="line heading" v-if="current.id!=='rules'" :key="current.id">
      <div class="platform-title">
        <h1 tabindex="-1">{{current.name}}</h1>
        <div class="work-links" v-if="current.id==='tenant'&&(feedback?.waiting||failures)" role="group" aria-label="平台跟进">
          <button type="button" v-if="feedback?.waiting" :disabled="busy" @click="openWork('feedback')">
            待联系预约 {{feedback.waiting}}<ArrowUpRight :size="14"/>
          </button>
          <button type="button" v-if="failures" :disabled="busy" @click="openWork('usage')">
            分析失败记录 {{failures}}<ArrowUpRight :size="14"/>
          </button>
        </div>
        <p v-else class="sub">{{current.sub}}</p>
      </div>
      <div v-if="current.id==='tenant'&&tenant" class="jump-metrics" aria-label="当前表单概览">
        <button v-for="(s,i) in tenant.stats" :key="s.label" :title="'定位'+s.label" @click="tenant?.jump(i)">
          <strong>{{s.value}}</strong>{{s.label}}
        </button>
      </div>
      <button :disabled="busy" @click="refresh"><RefreshCw :size="15" :class="{spin:loading}"/>刷新</button>
    </div>
    <p v-if="err" role="alert" class="error">{{err}}</p>
    <div v-if="loading&&!data" class="skeleton" role="status">正在读取管理设置…</div>
    <div v-if="data" class="admin-panels" :key="revision" :inert="loading">
      <TenantSettings v-show="current.id==='tenant'" :tenant="data.tenant" ref="tenant" @rules="change('rules')"/>
      <PromptVersions v-show="current.id==='prompts'" :prompts="data.prompts" ref="prompts" @updated="data.prompts=$event"/>
      <UsagePanel v-if="current.id==='usage'" :calls="data.calls"/>
      <LeadFeedback v-show="current.id==='feedback'" :data="data" ref="feedback"/>
      <Admin v-if="rulesVisited" v-show="current.id==='rules'" ref="rules" embedded/>
    </div>
  </main>
</div>
</template>
<style scoped>
.work-links{display:flex;gap:16px;align-items:center;flex-wrap:wrap;margin-top:4px}
.work-links button{background:none;border:none;padding:0;min-height:25px;font-size:13px;color:var(--link);gap:3px}
.work-links button:enabled:hover{background:none;text-decoration:underline;text-underline-offset:3px}
@media(max-width:720px){
  .platform-title{display:contents}
  .work-links{order:3;flex-basis:100%;margin:-8px 0;gap:0 16px}
  .work-links button{min-height:44px}
}
.jump-metrics{display:flex;align-items:center;gap:clamp(18px,3.2vw,52px);margin-left:auto;margin-right:3vw}
.jump-metrics button{display:flex;background:none;border:0;border-radius:14px;gap:10px;color:var(--sub);font-size:13px;padding:7px 10px}
.jump-metrics button:enabled:hover{background:white}
.jump-metrics strong{color:var(--ink);font-size:clamp(26px,2.52vw,40px);line-height:1.1;font-weight:650;letter-spacing:-.04em}
@media(max-width:1140px){
  .jump-metrics{gap:14px;margin-right:10px}
  .jump-metrics button{gap:6px;padding:6px}
}
@media(max-width:959px){.jump-metrics{display:none}}
</style>
