<script setup lang="ts">
import {computed, ref, watch} from 'vue'
import {ArrowUpRight} from 'lucide-vue-next'
import {conflict, item} from '../store'

const props=defineProps<{jobId?:string, candidateId?:string, active?:boolean}>()
const link=ref<HTMLAnchorElement>()
const target=computed(()=>{
  if(props.candidateId) return '/applications/'+props.candidateId
  if(props.jobId) return '/jobs/'+props.jobId
  const current=item.value
  if(current?.id) return (current.round_id?'/applications/':'/jobs/')+current.id
})
watch(link,el=>el?.scrollIntoView({block:'nearest'}),{flush:'post'})
</script>
<template>
<span v-if="(candidateId?active:conflict)&&target" class="resolve">
  <a :href="target" ref="link" target="_blank" rel="noopener noreferrer">在新标签页核对最新记录 <ArrowUpRight :size="14"/></a>
  <span>本页保留已填内容，请核对后再处理。</span>
</span>
</template>
<style scoped>
.resolve{display:grid;gap:2px;margin-top:6px}
a{width:fit-content;color:var(--link);font-weight:520}
.resolve span{font-size:12px;color:var(--text-secondary)}
</style>
