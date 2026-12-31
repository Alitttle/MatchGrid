<script setup lang="ts">
import ConflictLink from './ConflictLink.vue'
import {ref,onMounted,computed,watch} from 'vue'
import {ArrowRight,FileSearch,RefreshCw,X} from 'lucide-vue-next'
import {api,type Row} from '../api'
import {busy,canLeave,detail,dirty,load,me,message,role} from '../store'
const props=defineProps<{id:string}>()
const emit=defineEmits<{close:[]}>()
const dialog=ref<HTMLDialogElement>(),candidate=ref<Row>(),reading=ref(false),err=ref(''),opinion=ref('')
const input=ref<HTMLInputElement>()
const conflictHere=ref(false)
const round=computed(()=>candidate.value?.rounds[0])
const result=computed(()=>round.value?.analysis)
const pending=computed(()=>round.value?.corrections.find((x:Row)=>x.status==='pending'))
const criterion=(id:string)=>round.value.standard.criteria.find((x:Row)=>x.id===id)
const weightTotal=computed(()=>round.value.standard.criteria.reduce((n:number,x:Row)=>n+Number(x.weight),0))
const reviewable=computed(()=>role.value==='manager'&&candidate.value?.todo&&candidate.value.current
  &&!candidate.value.paused&&round.value?.status==='pending_manager')
watch(opinion,v=>dirty.value=!!v,{flush:'sync'})
async function read(){
  reading.value=true
  err.value=''
  try{candidate.value=await api('/applications/'+props.id)}
  catch(e:any){err.value=e.message}
  finally{reading.value=false}
}
onMounted(()=>{
  dialog.value?.showModal()
  read()
})
function close(){
  if(busy.value||!canLeave())return
  dirty.value=false
  dialog.value?.close()
}
async function resolve(choice:string){
  if(busy.value||!reviewable.value||pending.value?.author_id===me.value?.id)return
  if(!opinion.value.trim()){err.value='请填写修正复核理由';input.value?.focus();input.value?.scrollIntoView({block:'center'});return}
  if(!confirm(choice==='adopted'?'采纳本次改分为 '+pending.value.proposed+' 分？':'驳回本次改分申请？'))return
  conflictHere.value=false
  busy.value=true
  err.value=''
  try{
    await api('/applications/'+props.id+'/resolve',{choice,round_id:round.value.id,rev:candidate.value!.rev,
      correction_id:pending.value.id,opinion:opinion.value.trim()})
    dirty.value=false
    await load(location.pathname,true)
    message('复核结论已保存')
    dialog.value?.close()
  }catch(e:any){conflictHere.value=e.status===409;err.value=e.message}
  finally{busy.value=false}
}
</script>
<template>
<dialog class="sheet" ref="dialog" aria-labelledby="review-title" @cancel.prevent="close" @close="emit('close')">
  <div class="stack">
    <div class="line dialog-bar">
      <h2 id="review-title"><FileSearch :size="18"/> 评分依据</h2>
      <button class="bare" aria-label="关闭评分依据" :disabled="busy" @click="close"><X :size="20"/></button>
    </div>
    <div v-if="err&&!candidate" class="error line" role="alert">
      <span>{{err}}</span><button @click="read"><RefreshCw :size="14"/>重新读取</button>
    </div>
    <p v-else-if="reading" role="status">正在读取评分依据…</p>
    <template v-if="candidate">
      <div><h3>{{candidate.name}} · {{candidate.job}}</h3><small>标准 V{{candidate.version}}　·　简历 V{{candidate.file_version}}　·　{{candidate.label}}</small></div>
      <section class="stack manual-summary" v-if="round?.manual">
        <h3>人工核验材料</h3>
        <div v-for="(label,key) in {facts:'原文依据',items:'核验判断',gaps:'差距',unknowns:'待核实',opinion:'推荐理由'}" :key="key">
          <small>{{label}}</small><p class="wrap">{{round.manual[key]||'—'}}</p>
        </div>
      </section>
      <template v-else>
      <div class="inset stack">
        <div class="line"><b>AI 参考分　{{result?.raw_score??'暂无'}}</b><b>当前采用分　{{candidate.score??'暂无'}}</b></div>
        <small>满足条件的权重之和 ÷ 总权重 × 100。必备组或红线条件尚未满足时，需人工核验。</small>
      </div>
      <div v-if="!result?.evidence?.length" class="notice">{{result?.reason||'暂无分析依据，请先核对岗位与简历。'}}</div>
      <div v-for="x in result?.evidence" :key="x.id" class="stack evidence">
        <div class="line"><b>{{criterion(x.criterion_id)?.label}}</b><span class="badge" :class="x.finding==='met'?'good':'warn'">{{x.finding_label}}</span></div>
        <progress :value="criterion(x.criterion_id)?.weight||0" :max="weightTotal||1" aria-label="条件权重占比"/>
        <small>权重 {{criterion(x.criterion_id)?.weight}} / {{weightTotal}}　{{x.location}}</small>
        <p v-if="x.quote"><mark>{{x.quote}}</mark></p><p v-if="x.gap">{{x.gap}}</p>
      </div>
      </template>
      <template v-if="pending">
        <p class="notice warn">{{pending.author}} 建议调整至 {{pending.proposed}} 分 · {{pending.reason}}</p>
        <template v-if="reviewable">
          <p v-if="pending.author_id===me?.id">请由另一名获授权的招聘经理复核这条修正。</p>
          <template v-else>
            <label>修正复核理由 *<input ref="input" v-model="opinion" @input="err=''" :disabled="busy" placeholder="说明采纳或驳回的依据"></label>
            <p role="alert" v-if="err" class="error">{{err}}<ConflictLink :candidate-id="id" :active="conflictHere"/></p>
            <div class="actions"><button :disabled="busy" @click="resolve('rejected')">驳回改分</button><button class="primary" :disabled="busy" @click="resolve('adopted')">采纳改分</button></div>
          </template>
        </template>
      </template>
      <div class="dialog-actions actions" :class="{flow:pending&&reviewable}">
        <button :disabled="busy" @click="detail(candidate)">{{role==='specialist'&&candidate.todo?'进入核验与改分':'查看完整核验记录'}}<ArrowRight :size="15"/></button>
      </div>
    </template>
  </div>
</dialog>
</template>
<style scoped>
h2{display:flex;align-items:center;gap:8px}
mark{background:var(--brand-ai-bg);color:var(--brand-ai-text)}
p,h3,b{overflow-wrap:anywhere}
.evidence{gap:6px}
.evidence+.evidence{padding-top:14px;border-top:1px solid var(--rule)}
progress{width:100%;height:7px}
.dialog-actions.flow{position:static}
input{scroll-margin-block:120px}
</style>
