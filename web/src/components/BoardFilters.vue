<script setup lang="ts">
import {computed, ref} from 'vue'
import {Search, SlidersHorizontal, X} from 'lucide-vue-next'
import {filters as f, reset, role, section} from '../store'
import {apps, comparable, isApp, isTask, jobs, roleGroups, taskGroups, versions, waitGroups} from '../workflow'
import type {Row} from '../api'
const props=defineProps<{rows:Row[]}>()
const more=ref(false)
const people=computed(()=>[...new Set(jobs.value.flatMap(x=>x.assigned as string[]))])
const statuses=computed(()=>[...new Set([...props.rows.flatMap(x=>[x.label,x.result]),f.status].filter(x=>x&&x!=='—'))])
const tokens=computed(()=>[
  f.person&&{text:'负责专员 '+f.person,clear:()=>f.person=''},
  f.org&&{text:f.org,clear:()=>f.org=''},
  f.version&&{text:'标准 V'+f.version,clear:()=>{f.version='';clearScore()}},
  f.ai&&{text:f.ai,clear:()=>f.ai=''},
  f.minScore!==''&&comparable.value&&{text:'采用分 ≥ '+f.minScore,clear:()=>f.minScore=''},
  f.gap&&{text:'有待核实项',clear:()=>f.gap=false},
  f.sort&&{text:({score:'采用分从高到低',wait:'等待最长',new:'最近更新'} as Record<string,string>)[f.sort],clear:()=>f.sort=''},
  f.taskGroup&&{text:taskGroups[f.taskGroup].label,clear:()=>f.taskGroup=''},
  f.owned&&{text:'我发起的',clear:()=>f.owned=false},
  f.pending&&{text:'审核与确认中',clear:()=>f.pending=false},
  f.mine&&{text:'只看我的待办',clear:()=>f.mine=false},
  f.age&&{text:'等待'+waitGroups.find(x=>x.id===f.age)?.label,clear:()=>f.age=''},
  f.over&&{text:'仅看超时',clear:()=>f.over=false},
  f.inProgress&&{text:'进行中',clear:()=>f.inProgress=false}
].filter((entry):entry is {text:string,clear:()=>any}=>!!entry))
const extended=computed(()=>tokens.value.length)
const active=computed(()=>Object.values(f).some(v=>v!==''&&v!==false))
function clearScore() {
  f.minScore=''
  if (f.sort==='score') f.sort=''
}
</script>
<template>
<div class="board-filters">
  <div class="filters">
    <div class="searchbox">
      <Search :size="16"/>
      <input type="search" aria-label="搜索" v-model="f.search" autocomplete="off" :placeholder="section==='jobs'||role==='dept'?'搜索岗位或负责人':'搜索姓名或岗位'">
    </div>
    <select class="short-filter" aria-label="岗位" v-model="f.job" @change="f.version='';clearScore()">
      <option value="">全部岗位</option><option v-for="x in jobs" :key="x.id" :value="x.id">{{x.title||'未命名草稿'}}</option>
    </select>
    <select class="short-filter" v-model="f.status" aria-label="状态">
      <option value="">全部状态</option><option v-for="s in statuses" :key="s">{{s}}</option>
    </select>
    <button class="more-btn" :class="{selected:more||extended}" :aria-expanded="more" aria-controls="additional-filters" @click="more=!more">
      <SlidersHorizontal :size="15"/>筛选{{extended?' ('+extended+')':''}}
    </button>
    <button v-if="active" class="link reset" @click="reset()"><X :size="14"/>重置</button>
    <div v-if="!more&&extended" class="tokens">
      <button v-for="(t,i) in tokens" :key="i" :aria-label="'移除筛选 '+t.text" @click="t.clear()">{{t.text}}<X :size="13"/></button>
    </div>
  </div>
  <div v-show="more" id="additional-filters" class="filters secondary">
    <select v-if="isTask&&roleGroups.length" aria-label="办理事项" v-model="f.taskGroup">
      <option value="">全部事项</option><option v-for="k in roleGroups" :key="k" :value="k">{{taskGroups[k].label}}</option>
    </select>
    <template v-if="section==='jobs'">
      <label class="check" v-if="role==='dept'"><input type="checkbox" v-model="f.owned">我发起的</label>
      <label class="check" v-if="role==='dept'"><input type="checkbox" v-model="f.pending">审核与确认中</label>
      <select v-model="f.org" aria-label="部门"><option value="">全部部门</option><option v-for="x in new Set(jobs.map(j=>j.org))" :key="x">{{x}}</option></select>
      <select v-model="f.person" aria-label="专员"><option value="">负责专员</option><option v-for="x in people" :key="x">{{x}}</option></select>
    </template>
    <template v-if="isApp">
      <select v-model="f.ai" aria-label="分析状态"><option value="">分析状态</option><option v-for="x in new Set(apps.map(a=>a.analysis_status))" :key="x">{{x}}</option></select>
      <select v-model="f.version" :disabled="!f.job" aria-label="标准版本" @change="clearScore()"><option value="">全部标准</option><option v-for="v in versions" :key="v" :value="v">V{{v}}</option></select>
      <input v-if="comparable" type="number" aria-label="最低采用分" placeholder="最低采用分" v-model.number="f.minScore" min="0" max="100">
      <label class="check"><input type="checkbox" v-model="f.gap">有待核实项</label>
      <label class="check"><input type="checkbox" v-model="f.inProgress">进行中</label>
    </template>
    <select v-if="isTask" aria-label="等待时长" v-model="f.age">
      <option v-for="opt in waitGroups" :key="opt.id" :value="opt.id">{{opt.id?opt.label:'全部时长'}}</option>
    </select>
    <label v-if="isTask" class="check"><input type="checkbox" v-model="f.over">仅看超时</label>
    <label v-if="!isTask&&section!=='history'" class="check"><input type="checkbox" v-model="f.mine">只看我的待办</label>
    <select v-if="isTask||isApp" v-model="f.sort" aria-label="排序">
      <option value="">{{isTask?'超时优先':'最近更新'}}</option>
      <option v-if="comparable" value="score">采用分从高到低</option>
      <option v-if="isTask" value="new">最近更新</option>
      <option v-else value="wait">等待最长</option>
    </select>
    <small v-if="isApp&&!comparable" class="help">{{!f.job||!f.version?'选择同一岗位和标准版本后，可按采用分筛选、排序。':'这个版本暂无可比较的采用分。'}}</small>
  </div>
</div>
</template>
<style scoped>
.board-filters{padding:16px var(--card-pad) 12px;border-bottom:1px solid var(--rule)}
.filters{padding:0;gap:10px}
.filters>*{max-width:178px}
.searchbox{position:relative;flex:1 1 185px;max-width:315px}
.searchbox input{padding-left:34px}
.searchbox svg{position:absolute;left:11px;top:50%;transform:translateY(-50%);color:var(--sub);pointer-events:none}
.more-btn{font-size:13px}
.more-btn.selected{background:var(--active);border-color:var(--border);color:var(--ink)}
.tokens{display:flex;gap:6px;flex-wrap:wrap;flex:1 1 100%;max-width:none}
.tokens button{font-size:12px;min-height:29px;padding:3px 8px;background:var(--soft);color:var(--link);border-color:transparent}
.tokens button:hover{border-color:var(--link)}
.secondary{margin-top:14px;font-size:13px}
.secondary .check{padding-inline:6px}
.help{max-width:none;flex:1 1 245px}
@media(max-width:810px){
  .filters{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px}
  .filters>*{width:100%;max-width:100%;grid-column:span 3}
  .searchbox{grid-column:span 4}
  .more-btn{grid-area:1/5/2/7}
  .reset{justify-self:start;width:auto}
  .tokens{grid-column:1/-1}
  .filters .reset{grid-column:1/-1;justify-self:end;width:auto}
  .reset:has(+.tokens){grid-column:5/-1;grid-row:3}
  .reset+.tokens{grid-column:1/5;grid-row:3}
  .help{grid-column:1/-1}
}
@media(max-width:639px){
  .board-filters{padding:12px}
  .filters>.searchbox input{font-size:15px}
  .filters select{font-size:14px}
  .tokens button{min-height:36px;font-size:13px}
  .reset{grid-column:1/-1;justify-self:end}
}
</style>
