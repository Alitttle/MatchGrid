<script setup lang="ts">
import {computed} from 'vue'
import {ArrowLeft, ArrowRight} from 'lucide-vue-next'
import {backLabel, backToList, busy, detail, item, queue} from '../store'
import {tasks, title} from '../workflow'

const next = computed(() => {
  const pos = queue.value.indexOf(item.value?.id)
  if (pos<0) return
  const waiting=new Map(tasks.value.map(row=>[row.id,row]))
  for(let i=1;i<queue.value.length;i++){
    const row=waiting.get(queue.value[(pos+i)%queue.value.length])
    if(row)return row
  }
})
</script>
<template>
<div class="line return-bar">
  <button class="link" :disabled="busy" @click="backToList"><ArrowLeft :size="15"/>{{backLabel}}</button>
  <button class="link to-next" v-if="next" :disabled="busy" @click="detail(next,false,queue)">
    下一项<span class="ellipsis">{{title(next)}}</span><ArrowRight :size="14"/>
  </button>
</div>
</template>
<style scoped>
.return-bar{margin-top:-6px;gap:6px}
.return-bar .link{color:var(--sub)}
.return-bar .link:hover{color:var(--ink)}
.to-next{max-width:56%;white-space:nowrap!important}
.to-next span{max-width:200px;color:var(--ink)}
@media(max-width:639px){.return-bar{margin-block:-9px -12px}.to-next{max-width:52%}}
</style>
