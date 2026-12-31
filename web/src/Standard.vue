<script setup lang="ts">
import {computed} from 'vue'
import {ChevronDown} from 'lucide-vue-next'
import type {Row} from './api'
import {fmt} from './store'
import {weightTotal} from './criteria'

const props=defineProps<{s:Row,previous?:Row}>()
const required=computed(()=>props.s.criteria.filter((x:Row)=>x.kind==='required').length)
const total=computed(()=>weightTotal(props.s.criteria))
const incomplete=computed(()=>props.s.criteria.some((x:Row)=>x.weight==null))
const status=computed(()=>{
  const s=props.s
  if(s.status==='superseded')return '历史版本'
  if(s.status==='active')return '生效中'
  if(s.return_note)return '待修改'
  if(s.priority===null)return '待确认'
  return s.dept_confirmed_by?'待审核':'草稿'
})
const names=(items:Row[])=>items.map(x=>x.label).join('、')
function explain(x:Row) {
  return [x.kind==='required'?'必备':'加分','第 '+x.group_no+' 组',x.logic==='or'?'任一满足':'全部满足',
    '权重 '+(x.weight??'待补'),x.redline?'红线':''].filter(Boolean).join(' · ')
}
const diff=computed(()=>{
  const before=props.previous,after=props.s
  if (!before) return []
  const a:Row[]=before.criteria,b:Row[]=after.criteria
  const added=b.filter(x=>!a.some(y=>y.label===x.label))
  const removed=a.filter(x=>!b.some(y=>y.label===x.label))
  const changes=[]
  if(before.jd!==after.jd)changes.push('岗位职责已调整。')
  if(before.priority!==after.priority)changes.push('岗位类型已调整。')
  if(added.length)changes.push('本版新增要求　'+names(added))
  if(removed.length)changes.push('上版独有要求　'+names(removed))
  for (const x of b) {
    const same=a.filter(y=>y.label===x.label)
    if (same.length===1&&b.filter(y=>y.label===x.label).length===1&&explain(same[0])!==explain(x))
      changes.push(x.label+'　'+explain(same[0])+' → '+explain(x))
  }
  return changes
})
</script>
<template>
<div class="standard stack">
  <div class="line">
    <h3>岗位标准 V{{s.version}} <span class="badge" :class="{gray:s.status==='superseded',good:s.status==='active',warn:s.return_note}">{{status}}</span></h3>
    <span class="type">{{s.priority===null?'历史标准 · 经理复核':s.priority?'重点岗位':'普通岗位'}}</span>
  </div>
  <details v-if="previous&&diff.length">
    <summary>与 V{{previous.version}} 相比 <ChevronDown :size="14"/></summary>
    <p v-for="(v,i) in diff" :key="i">{{v}}</p>
  </details>
  <div><small>岗位职责</small><p class="wrap">{{s.jd||'待补充岗位职责'}}</p></div>
  <div v-if="s.criteria.length">
    <div class="line conditions-title"><h4>筛选条件</h4><small>必备 {{required}} · 加分 {{s.criteria.length-required}} · {{incomplete?'权重待补':'总权重 '+total}}</small></div>
    <div v-for="c in s.criteria" :key="c.id" class="requirement">
      <span class="badge" :class="{gray:c.kind==='bonus'}">{{c.kind==='required'?'必备':'加分'}}</span>
      <div>
        <b v-if="c.redline" class="danger">红线 · </b>{{c.label}}
        <small>第 {{c.group_no}} 组 · {{c.logic==='or'?'任一满足':'全部满足'}}</small>
      </div>
      <div class="weight"><small>权重 {{c.weight??'待补'}}</small>
        <progress v-if="!incomplete&&total>0" :value="c.weight" :max="total" :aria-label="c.label+'权重占比'"/>
      </div>
    </div>
  </div>
  <p v-else class="notice warn">请在提交审核前补齐必备条件及权重。</p>
  <div class="signatures">
    <p><span>{{s.priority===null?'部门确认':'部门提交'}}　{{s.dept_name||(status==='草稿'?'待提交':'待确认')}}</span><small v-if="s.dept_confirmed_at">{{fmt(s.dept_confirmed_at)}}</small></p>
    <p v-if="s.priority===null"><span>专员确认　{{s.spec_name||'待确认'}}</span><small v-if="s.spec_confirmed_at">{{fmt(s.spec_confirmed_at)}}</small></p>
    <p v-else><span>经理审核　{{s.manager_name||(s.return_note?'已退回':status==='草稿'?'未提交':'待审核')}}</span><small v-if="s.approved_at">{{fmt(s.approved_at)}}</small></p>
  </div>
</div>
</template>
<style scoped>
.standard+.standard{border-top:1px solid var(--border);padding-top:24px}
h3{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.type{font-size:13px;color:var(--sub)}
.wrap{margin-top:5px;font-size:14px;line-height:1.7}
.conditions-title{padding-bottom:6px;border-bottom:1px solid var(--line)}
.requirement{display:grid;align-items:start;grid-template-columns:auto minmax(0,1fr) auto;gap:12px;padding-block:13px;border-bottom:1px solid var(--rule)}
.requirement small{display:block;margin-top:3px}
.weight{min-width:70px;text-align:right}
.weight progress{width:70px;height:4px;margin:5px 0 0 auto}
.signatures{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;font-size:13px}
.signatures small{display:block;margin-top:3px}
details{background:var(--raised);padding:10px 14px;border-radius:var(--r);font-size:13px;line-height:1.7}
summary{cursor:pointer;color:var(--link);list-style:none}
details[open] svg{transform:rotate(180deg)}
details p{margin-top:6px}
@media(max-width:550px){
  .requirement{gap:8px;font-size:13px}
  .weight,.weight progress{min-width:0;width:57px}
  .signatures{grid-template-columns:1fr}
  .signatures p{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap}
  .signatures small{margin:0}
}
</style>
