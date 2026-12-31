<script setup lang="ts">
import {nextTick,ref, reactive} from 'vue'
import {ArrowRight,CheckCircle2} from 'lucide-vue-next'
import {api} from '../api'

const safe=window.isSecureContext
const form=reactive({company:'',contact:'',channel:'',scale:'',needs:'',consent:false})
const receipt=ref(''),error=ref(''),busy=ref(false),invalid=ref('')
const element=ref<HTMLFormElement>(),success=ref<HTMLElement>()
const labels={company:'企业名称',contact:'联系人',channel:'工作邮箱或电话',scale:'招聘规模',needs:'想解决的问题'}
const shortFields = [
  {key:'company', max:100, autocomplete:'organization', hint:'公司全称'},
  {key:'contact', max:50, autocomplete:'name', hint:'您的姓名'},
  {key:'channel', max:120, autocomplete:'on', hint:'方便联系您的邮箱或电话'},
  {key:'scale', max:60, autocomplete:'off', hint:'如每月招聘 20 人'},
] as const
function validChannel(value:string){
  return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(value)||(/^\+?[\d ()-]{7,24}$/.test(value)&&value.replace(/\D/g,'').length>=7)
}
async function showIssue(key:string,text:string){
  invalid.value=key
  error.value=text
  await nextTick()
  element.value?.querySelector<HTMLElement>('[name="'+key+'"]')?.focus()
}
async function submit(){
  if(busy.value||!safe||receipt.value)return
  for(const key of Object.keys(labels) as (keyof typeof labels)[]){
    if(!form[key].trim())return showIssue(key,'请填写'+labels[key]+'。')
    if(key==='channel'&&!validChannel(form.channel))return showIssue(key,'请填写有效的工作邮箱或联系电话。')
  }
  if(!form.consent)return showIssue('consent','请先确认同意本次联系。')
  busy.value=true
  error.value=invalid.value=''
  try{
    const result=await api('/leads',form)
    receipt.value=result.receipt
    Object.assign(form,{company:'',contact:'',channel:'',scale:'',needs:'',consent:false})
    await nextTick()
    success.value?.focus({preventScroll:true})
    success.value?.scrollIntoView({block:'nearest'})
  }catch(e:any){error.value=e.message}
  finally{busy.value=false}
}
</script>
<template>
  <section id="demo" class="block" aria-labelledby="demo-title">
    <div class="wrap chapter contact">
      <div class="invite" data-enter>
        <h2 id="demo-title">预约产品演示</h2>
        <p>选一个您正在招聘的岗位，我们用示例简历演示如何核对岗位要求、安排面试和跟进入职。</p>
        <small>信息仅用于沟通本次需求。请勿填写候选人的姓名、联系方式或简历原文。</small>
      </div>
      <div v-if="receipt" class="receipt" role="status" tabindex="-1" ref="success">
        <CheckCircle2 :size="36" aria-hidden="true" />
        <h3>需求已收到</h3>
        <p>回执编号 {{ receipt }}</p>
        <p>演示时间以双方后续确认为准。</p>
      </div>
      <form v-else ref="element" novalidate @submit.prevent="submit" @input="invalid=error=''" :aria-busy="busy" aria-labelledby="demo-title">
        <div class="wide" role="alert" v-if="!safe">当前连接未加密，暂不接收联系信息。请使用 HTTPS 访问。</div>
        <div v-for="field in shortFields" :key="field.key">
          <label :for="'booking-'+field.key">{{ labels[field.key] }}</label>
          <input :id="'booking-'+field.key" :name="field.key" required v-model.trim="form[field.key]" :maxlength="field.max"
            :autocomplete="field.autocomplete" :placeholder="field.hint" :disabled="busy || !safe"
            :aria-invalid="invalid===field.key" :aria-describedby="invalid===field.key?'field-issue':undefined">
          <span v-if="invalid===field.key" id="field-issue" role="alert">{{ error }}</span>
        </div>
        <div class="wide">
          <label for="booking-needs">想解决的问题</label>
          <textarea id="booking-needs" name="needs" required v-model.trim="form.needs" maxlength="1000" rows="3"
            placeholder="如核对设备工程师的调试经验，跟进各部门的面试反馈" :disabled="busy || !safe"
            :aria-invalid="invalid==='needs'" :aria-describedby="invalid==='needs'?'needs-issue':undefined" />
          <span v-if="invalid==='needs'" id="needs-issue" role="alert">{{ error }}</span>
        </div>
        <div class="wide">
          <label class="agree">
            <input name="consent" type="checkbox" required v-model="form.consent" :disabled="busy || !safe" :aria-invalid="invalid==='consent'"
              :aria-describedby="invalid==='consent'?'consent-issue':undefined">
            同意 MatchGrid 就本次演示与我联系
          </label>
          <span v-if="invalid==='consent'" id="consent-issue" role="alert">{{ error }}</span>
        </div>
        <div class="wide" role="alert" v-if="error && !invalid">{{ error }}</div>
        <button class="btn wide" :disabled="!safe || busy">{{ busy ? '正在提交…' : '提交预约' }}<ArrowRight :size="18" aria-hidden="true" /></button>
      </form>
    </div>
  </section>
</template>
<style scoped>
.invite p,.invite small {display:block;max-width:21em;margin-top:20px}
.invite small {line-height:1.8;font-size:16px;color:var(--body);max-width:24em}
form {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:22px 20px}
label {font-weight:530}
input:not([type=checkbox]),textarea {
  display:block;width:100%;min-height:50px;margin-top:8px;
  border:1px solid #b6c3d3;border-radius:4px;padding:11px 14px;background:white;
}
input,textarea,.receipt {scroll-margin-block:24px}
textarea {resize:vertical;min-height:108px}
::placeholder {color:#65748a;opacity:1}
input[aria-invalid=true],textarea[aria-invalid=true] {border-color:var(--warning)}
.agree {display:flex;align-items:start;gap:10px;cursor:pointer;font-weight:430}
input[type=checkbox] {accent-color:var(--blue);width:19px;height:19px;flex:none;margin:4px 0;cursor:pointer}
[role=alert] {display:block;color:var(--warning);overflow-wrap:anywhere}
span[role=alert] {margin-top:5px;font-size:15px}
.wide {grid-column:1/-1}
.btn {justify-self:start}
.receipt {display:grid;align-content:center;gap:12px;overflow-wrap:anywhere}
.receipt svg {color:var(--blue)}
@media(max-width:960px){
  .contact {grid-template-columns:1fr;gap:32px}
  .invite p,.invite small {max-width:40em;margin-top:14px}
}
@media(max-width:600px){
  form {grid-template-columns:1fr;gap:18px}
  .btn {justify-self:stretch}
  .invite small,.agree {font-size:15px}
}
</style>
