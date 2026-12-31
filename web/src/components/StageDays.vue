<script setup lang="ts">
import {computed,onMounted,ref} from 'vue'
import {BellRing, RotateCcw} from 'lucide-vue-next'
import {api,type Row} from '../api'

const config=ref<Row>(), error=ref(''), success=ref(false), saving=ref(false)
const saved=ref<Row>({})
const modified=computed(()=>!!config.value && Object.entries(saved.value).some(([k,v])=>config.value!.days[k]!==v))
const pending=computed(()=>Object.keys(saved.value).filter(k=>config.value?.days[k]!==saved.value[k]).length)
defineExpose({modified,saving,load})
const uniform=ref<number|''>('')
const valid=computed(()=>typeof uniform.value==='number'&&Number.isSafeInteger(uniform.value)&&uniform.value>0)
function fillAll(){
  if(!config.value||!valid.value||saving.value)return
  if(modified.value&&!confirm('批量填入会替换当前表单中的天数，确定继续吗？'))return
  for(const key of Object.keys(config.value.days))config.value.days[key]=uniform.value
  success.value=false
  error.value=''
  uniform.value=''
}
async function load(){
  error.value=''
  success.value=false
  try {
    const result=await api('/admin/stage-days')
    config.value=result
    saved.value={...result.days}
  } catch(e:any){error.value=e.message}
}
onMounted(load)
function reset(){
  if (!config.value) return
  uniform.value=''
  config.value.days={...saved.value}
  error.value=''
  success.value=false
}
async function save(){
  if(!config.value||saving.value) return
  saving.value=true
  error.value=''
  success.value=false
  const snapshot={...config.value.days}
  try {
    await api('/admin/stage-days',snapshot)
    saved.value=snapshot
    success.value=true
  } catch(e:any){error.value=e.message}
  finally{saving.value=false}
}
</script>
<template>
<section class="card stack">
  <div class="line">
    <h3><BellRing :size="16"/>应聘阶段超时提醒</h3>
    <small v-if="pending" class="late">有 {{pending}} 处调整待保存</small>
  </div>
  <p class="sub">进入环节当天算第 0 天。达到提醒天数后，工作台会突出显示该记录，招聘进度保持不变。</p>
  <form v-if="config" class="fill-all" :inert="saving" @submit.prevent="fillAll">
    <label>所有阶段统一为<input type="number" min="1" step="1" aria-label="统一提醒天数" placeholder="天数" v-model.number="uniform">天</label>
    <button :disabled="!valid">批量填入</button>
    <small>填入后仍可单独修改，保存后生效。</small>
  </form>
  <form v-if="config" class="stack" @submit.prevent="save" @input="success=false">
    <div class="periods">
      <div v-for="(label,key) in config.labels" :key="key" :class="{adjusted:config.days[key]!==saved[key]}">
        <div class="period-heading">
          <label :for="'stage-day-'+key">{{label}}（天）</label>
          <small :id="'previous-day-'+key" v-if="config.days[key]!==saved[key]">原 {{saved[key]}} 天</small>
        </div>
        <input type="number" required min="1" step="1" :id="'stage-day-'+key"
          :aria-describedby="config.days[key]!==saved[key]?'previous-day-'+key:undefined" :disabled="saving" v-model.number="config.days[key]">
      </div>
    </div>
    <div class="actions">
      <button class="primary" :disabled="saving||!modified">{{saving?'保存中…':'保存提醒设置'}}</button>
      <button type="button" v-if="modified" :disabled="saving" @click="reset"><RotateCcw :size="14"/>撤销调整</button>
      <span v-if="success" class="notice good" role="status">超时设置已生效</span>
    </div>
  </form>
  <p v-if="error" class="error" role="alert">{{error}} <button class="link" v-if="!config" @click="load">重新读取</button></p>
</section>
</template>
<style scoped>
.periods{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:var(--gap)}
h3{display:flex;align-items:center;gap:8px}
h3 svg{color:var(--link)}
.sub{font-size:13px}
@media(max-width:790px){.periods{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:372px){.periods{grid-template-columns:1fr}}
.fill-all,.fill-all label{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.fill-all label{gap:9px}
.fill-all input{width:96px}
.fill-all{color:white;background:var(--ink);border-radius:15px;padding:14px 18px}
.fill-all small{margin-left:auto;color:#cedffb}
.fill-all button{border:0;background:var(--signal);color:white;border-radius:999px;padding:10px 16px}
.fill-all button:enabled:hover{background:var(--primary-hover);color:white}
.fill-all button:disabled{background:#41557b;color:#e9f0ff}
.periods>div{padding:12px 16px;background:var(--raised);border-radius:15px}
.periods>div.adjusted{background:var(--soft)}
.period-heading{display:flex;align-items:baseline;justify-content:space-between;gap:2px 4px;flex-wrap:wrap;margin-bottom:6px}
.period-heading small{color:var(--link)}
.periods input{scroll-margin-bottom:85px}
@media(max-height:849px),(max-width:790px){
  .actions{position:sticky;bottom:0;z-index:1;background:var(--surface);border-top:1px solid var(--line);padding:10px 0 max(10px,env(safe-area-inset-bottom))}
}
@media(min-width:373px) and (max-width:485px){
  .period-heading{font-size:13px;min-height:42px;flex-direction:column}
}
@media(max-width:760px){
  .fill-all{padding:13px}
  .fill-all label{font-size:13px;gap:5px}
  .fill-all input{width:75px}
  .fill-all small{margin-left:0}
  .periods>div{padding:13px}
}
@media(prefers-reduced-motion:no-preference){
  .periods>div{transition:background-color .28s}
}
</style>
