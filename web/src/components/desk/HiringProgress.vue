<script setup lang="ts">
import {computed} from 'vue'
import {ChevronRight} from 'lucide-vue-next'
import {detail,go} from '../../store'
import {title,vacancy} from '../../workflow'
import type {Row} from '../../api'
import DeskPanel from './DeskPanel.vue'
const props=defineProps<{rows:Row[],owned?:boolean,limit:number}>()
const ordered=computed(()=>[...props.rows].sort((a,b)=>vacancy(b)-vacancy(a)||title(a).localeCompare(title(b),'zh')))
</script>

<template>
<DeskPanel heading="在招岗位" :count="rows.length" :more="rows.length>limit?'全部在招':'查看岗位'"
  :empty="!rows.length?'暂无招聘中的岗位。岗位审核通过并分配专员后，可在此跟进到岗人数。':''"
  @more="go('/jobs',{status:'招聘中',owned:!!owned})">
  <button v-for="j in ordered.slice(0,limit)" :key="j.id" :data-row="j.id" class="desk-row job-progress" @click="detail(j)">
    <span class="desk-who">
      <b :title="title(j)">{{title(j)}}</b>
      <small>{{j.assigned.join('、')||'暂未分配专员'}}</small>
    </span>
    <span class="capacity">
      <span>到岗 {{j.hired}} / {{j.headcount??'—'}}</span>
      <progress v-if="j.headcount" :aria-label="title(j)+'到岗进度'" :max="j.headcount" :value="j.hired"/>
    </span>
    <span class="desk-next" :class="{filled:j.headcount&&!vacancy(j)}">
      {{j.headcount?vacancy(j)?'还缺 '+vacancy(j)+' 人':'已招满':'待定'}}<ChevronRight :size="14"/>
    </span>
  </button>
</DeskPanel>
</template>
<style scoped>
.job-progress .capacity{display:grid;gap:6px;font-size:13px;color:var(--sub);text-align:right;min-width:84px}
.job-progress progress{height:5px;width:100%;accent-color:var(--signal)}
.job-progress .filled{color:var(--good)}
@media(max-width:420px){
  .job-progress .capacity{min-width:60px;font-size:12px}
  .job-progress .desk-next svg{display:none}
}
</style>
