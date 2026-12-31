<script setup lang="ts">
import ConflictLink from './ConflictLink.vue'
import {computed,nextTick,onMounted,ref,watch} from 'vue'
import {X} from 'lucide-vue-next'
import {busy,clear,error} from '../store'
import type {Row} from '../api'
const props=defineProps<{standard:Row,title:string,initial:string,candidate:Row}>()
const emit=defineEmits<{close:[],submit:[reason:Row],dirty:[changed:boolean]}>()
const dialog=ref<HTMLDialogElement>(),ids=ref<string[]>([]),other=ref(false),note=ref(props.initial),warning=ref('')
const count=computed(()=>ids.value.length+Number(other.value))
const changed=computed(()=>!!count.value||note.value!==props.initial)
watch(changed,flag=>emit('dirty',flag),{flush:'sync'})
onMounted(()=>dialog.value?.showModal())
function close() {
  if(busy.value || (changed.value&&!confirm('放弃本次填写的原因？打开窗口前的意见会保留。')))return
  dialog.value?.close()
  emit('dirty',false)
  emit('close')
}
function edit(){
  warning.value=''
  if (error.value) clear()
}
async function submit(){
  if(busy.value)return
  if(!count.value||!note.value.trim()){
    warning.value=!count.value?'请至少选择一项原因':'请填写原因说明'
    await nextTick()
    dialog.value?.querySelector<HTMLElement>(!count.value?'input':'textarea')?.focus()
    return
  }
  warning.value=''
  emit('submit',{reason_ids:[...ids.value],other_reason:other.value,note:note.value.trim()})
}
</script>
<template>
<dialog ref="dialog" aria-labelledby="reason-title" aria-describedby="reason-tip" @cancel.prevent="close">
  <form class="stack" @submit.prevent="submit" @change="edit">
    <div class="line dialog-bar">
      <h2 id="reason-title">{{title}} · 标准 V{{standard.version}}</h2>
      <button type="button" class="bare" aria-label="关闭原因选择窗口" :disabled="busy" @click="close"><X :size="19"/></button>
    </div>
    <div>
      <h3>{{candidate.name}} · {{candidate.job}}</h3>
      <p id="reason-tip">{{title==='退回补充'?'退回后由专员补充并重新送审。':title==='面试未通过'?'登记后本轮面试结束，可继续筛选其他人选。':'确认后本轮不再推进。'}}</p>
    </div>
    <div>
      <div class="line"><b>关联原因 * <small>可多选</small></b><small role="status">已选 {{count}} 项</small></div>
      <div class="reasons">
        <label class="check" v-for="x in standard.criteria" :key="x.id">
          <input type="checkbox" :disabled="busy" v-model="ids" :value="x.id"><span>{{x.label}}</span>
          <small>{{x.kind==='required'?'必备':'加分'}}</small>
        </label>
        <label class="check"><input type="checkbox" :disabled="busy" v-model="other">其他原因</label>
      </div>
    </div>
    <label>原因说明 *<textarea @input="edit" v-model="note" :disabled="busy" rows="3" placeholder="写明本次处理的具体依据"/></label>
    <div class="dialog-actions stack">
      <p v-if="warning||error" role="alert" class="error">{{warning||error}}<ConflictLink v-if="!warning"/></p>
      <div class="actions">
        <button type="button" :disabled="busy" @click="close">取消</button>
        <button class="primary" :disabled="busy">{{busy?'正在提交…':'确认'+title}}</button>
      </div>
    </div>
  </form>
</dialog>
</template>
<style scoped>
h3,p,.reasons span{overflow-wrap:anywhere}
#reason-tip{color:var(--sub);margin-top:4px}
.reasons{border:1px solid var(--line);margin-top:10px;border-radius:8px;overflow:hidden}
.reasons label{min-height:44px;padding:10px 12px}
.reasons label+label{border-top:1px solid var(--rule)}
.reasons label:hover,.reasons label:has(:checked){background:var(--raised)}
.reasons small{flex:none;margin-left:auto}
.reasons input,textarea{scroll-margin-block:86px 155px}
.dialog-actions{gap:10px}
.dialog-bar{flex-wrap:nowrap}
.dialog-bar button{flex:none}
</style>
