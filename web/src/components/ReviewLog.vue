<script setup lang="ts">
import type {Row} from '../api'
import {fmt} from '../store'
const props=defineProps<{round:Row}>()
const names:Record<string,string>={specialist:'招聘专员',manager:'招聘经理',dept:'用人部门'}
const labels:Record<string,string>={hold:'待补材料',supplement:'已补充',approve:'选送',return:'要求补充',reject:'未推进'}
const label=(id:string)=>props.round.standard.criteria.find((x:Row)=>x.id===id)?.label
function conclusion(d:Row){
  if(d.delivered) return d.stage==='specialist'?'直推用人部门':'经理复核通过'
  if(d.action==='approve'&&d.snapshot.supplement) return '补充并重新送审'
  if(d.action==='approve'&&d.stage==='dept') return '选择面试'
  return labels[d.action]||d.action
}
</script>
<template>
<section class="card stack review-log">
  <h3>核验与选送意见</h3>
  <p v-if="round.dispute" class="notice warn">争议说明 · {{round.dispute}}</p>
  <div v-if="round.decisions.length" class="timeline">
    <div v-for="d in [...round.decisions].reverse()" :key="d.id">
      <div class="line"><b>{{names[d.stage]}} · {{d.name}}　{{conclusion(d)}}</b><small>{{fmt(d.created_at)}}</small></div>
      <p v-if="d.reason_labels?.length">关联要求 · {{d.reason_labels.join('、')}}</p>
      <p v-if="d.opinion" class="wrap">{{d.opinion}}</p>
      <p v-if="d.snapshot.reason">推荐理由　{{d.snapshot.reason}}　差距　{{d.snapshot.gap||'—'}}</p>
      <details v-if="d.snapshot.analysis">
        <summary>当次材料快照</summary>
        <p>{{d.snapshot.analysis.reason}} · 标准 V{{round.standard.version}} · 原件 V{{round.file.version}}</p>
        <p v-if="d.snapshot.analysis.adopted_score!=null">当次采用分 {{d.snapshot.analysis.adopted_score}}</p>
        <p v-for="v in d.snapshot.analysis.evidence" :key="v.criterion_id">{{label(v.criterion_id)}} · {{v.finding_label}}　{{v.quote||v.gap}}</p>
        <p v-if="d.snapshot.manual">{{d.snapshot.manual.facts}} · {{d.snapshot.manual.items}}</p>
      </details>
    </div>
  </div>
  <small v-if="!round.decisions.length">本轮还没有核验或选送意见。</small>
  <small v-else-if="round.status==='pending_manager'">经理意见待处理</small>
  <small v-else-if="round.status==='pending_dept'">部门选择待处理</small>
</section>
</template>
<style scoped>
.review-log{font-size:13px}
summary{margin-top:8px;color:var(--link)}
details[open]{padding:10px 12px;background:var(--raised);border-radius:6px;margin-top:8px}
details[open] summary{margin-top:0}
</style>
