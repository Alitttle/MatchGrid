<script setup lang="ts">
import {ref,onMounted,onUnmounted,watch} from 'vue'
import {Eye,EyeOff} from 'lucide-vue-next'
import {api,type Row} from '../api'
import {role} from '../store'
const props=defineProps<{candidate:Row}>()
const data=ref<Row>(),err=ref(''),pending=ref(false)
let timer:number, version=0
function hide(){
  version++
  data.value=undefined
  clearTimeout(timer)
}
function visibility(){if(document.hidden) hide()}
async function reveal(){
  if(data.value)return hide()
  if(pending.value||!confirm('查看候选人的联系方式？本次操作将写入审计记录。'))return
  const ticket=++version
  pending.value=true;err.value=''
  try{
    const result=await api('/applications/'+props.candidate.id+'/contact',{confirmed:true})
    if (version!==ticket||document.hidden) return
    data.value=result
    timer=window.setTimeout(hide,30000)
  }catch(e:any){err.value=e.message}
  finally{pending.value=false}
}
watch(()=>props.candidate.id,hide)
onMounted(()=>document.addEventListener('visibilitychange',visibility))
onUnmounted(()=>{document.removeEventListener('visibilitychange',visibility);hide()})
</script>
<template>
<div v-if="candidate.phone||candidate.email" class="actions">
  <small>{{(data||candidate).phone}}　{{(data||candidate).email}}</small>
  <button class="link" :disabled="pending" v-if="role==='manager'||role==='specialist'" @click="reveal">
    <EyeOff v-if="data" :size="15"/><Eye v-else :size="15"/>{{data?'隐藏联系方式':'查看联系方式'}}
  </button><small v-if="data">30 秒后自动隐藏</small><small v-if="err" role="alert">{{err}}</small>
</div>
</template>
