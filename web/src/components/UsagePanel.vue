<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {ChartNoAxesColumn} from 'lucide-vue-next'
import type {Row} from '../api'
import {fmt} from '../store'

const props=defineProps<{calls:Row[]}>()
const money=(n:number)=>'¥ '+n.toFixed(6)
const selected=ref(''), model=ref(''), limit=ref(0), more=ref(10), failuresShown=ref(10)
const models=computed(()=>[...new Set<string>(props.calls.filter(c=>c.provider==='deepseek'&&c.model).map(c=>c.model))])
const matches=computed(()=>props.calls.filter(c=>!model.value||c.provider==='deepseek'&&c.model===model.value))
const dates=computed(()=>[...new Set<string>(matches.value.map(c=>c.day))].sort().reverse())
const calls=computed(()=>{
  if (!limit.value) return matches.value
  const included=new Set(dates.value.slice(0,limit.value))
  return matches.value.filter(c=>included.has(c.day))
})
const remote=computed(()=>calls.value.filter(c=>c.provider==='deepseek'))
const complete=computed(()=>remote.value.filter(c=>['success','failed'].includes(c.status)))
const successful=computed(()=>complete.value.filter(c=>c.status==='success').length)
const ratio=computed(()=>complete.value.length?(100*successful.value/complete.value.length).toFixed(1)+'%':'—')
const elapsed=computed(()=>complete.value.map(c=>c.elapsed_ms).filter(Number.isFinite).sort((a,b)=>a-b))
const p95=computed(()=>elapsed.value.length?elapsed.value[Math.ceil(elapsed.value.length*.95)-1]+' ms':'—')
const known=computed(()=>remote.value.filter(x=>Number.isFinite(x.cost)))
const cost=computed(()=>known.value.length?money(known.value.reduce((a,b)=>a+b.cost,0)):'未计价')
const failures=computed(()=>calls.value.filter(c=>c.status==='failed'))
const kinds:Record<string,string>={
  no_text:'原件无可用文字',timeout:'分析超时',changed:'分析条件变更',busy:'分析繁忙',unauthorized:'接入未授权',
  service_error:'服务异常',untrusted:'结果未通过校验',restart:'服务重启',file:'原件不可用'
}

type Day={day:string,n:number,ok:number,failed:number,tokens:number,known:number,priced:number,cost:number}
const days=computed(()=>{
  const totals=new Map<string,Day>()
  for (const c of remote.value){
    const d=totals.get(c.day)||{day:c.day,n:0,ok:0,failed:0,tokens:0,known:0,priced:0,cost:0}
    d.n++
    if(c.status==='success')d.ok++
    if(c.status==='failed')d.failed++
    if(Number.isFinite(c.input_tokens)&&Number.isFinite(c.output_tokens)){
      d.tokens+=c.input_tokens+c.output_tokens
      d.known++
    }
    if(Number.isFinite(c.cost)){d.cost+=c.cost;d.priced++}
    totals.set(c.day,d)
  }
  return [...totals.values()].sort((a,b)=>b.day.localeCompare(a.day))
})
const series=computed(()=>days.value.slice(0,30).reverse())
const peak=computed(()=>Math.max(1,...series.value.map(x=>x.n)))
const ticks=computed(()=>{
  const n=Math.min(4,peak.value)
  return Array.from({length:n+1},(_,i)=>Math.round(peak.value*i/n))
})
const active=computed(()=>series.value.find(x=>x.day===selected.value)||days.value[0])
function move(e:KeyboardEvent,i:number) {
  if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return
  e.preventDefault()
  const end=series.value.length-1
  const next=e.key==='Home'?0:e.key==='End'?end:Math.min(end,Math.max(0,i+(e.key==='ArrowLeft'?-1:1)))
  const button=e.currentTarget as HTMLButtonElement
  button.parentElement?.querySelectorAll('button')[next]?.focus()
}
watch([limit,model],()=>{selected.value='';more.value=failuresShown.value=10})
</script>
<template>
<div class="stack usage">
  <div class="line controls" v-if="calls.length||model||limit">
    <div class="actions">
      <select v-model="limit" aria-label="统计范围"><option :value="0">全部日期</option><option :value="7">最近 7 个活跃日</option><option :value="30">最近 30 个活跃日</option></select>
      <select v-if="models.length" v-model="model" aria-label="分析模型">
        <option value="">全部模型</option><option v-for="name in models" :key="name">{{name}}</option>
      </select>
    </div>
    <small>按北京时间汇总，仅统计有任务的日期</small>
  </div>
  <div class="metrics card" aria-live="polite">
    <div><small>DeepSeek 分析任务</small><strong>{{remote.length}}</strong><small>已结束 {{complete.length}} 次</small></div>
    <div><small>成功率</small><strong>{{ratio}}</strong><small>成功 {{successful}} 次</small></div>
    <div><small>P95 处理耗时</small><strong>{{p95}}</strong><small>有耗时记录 {{elapsed.length}} 次</small></div>
    <div><small>已计价费用</small><strong>{{cost}}</strong><small>已计价 {{known.length}} / {{remote.length}} 次</small></div>
  </div>
  <section class="card stack">
    <div class="line"><h3>每日用量</h3><small v-if="days.length">图表最多展示最近 30 个活跃日</small></div>
    <div v-if="!days.length" class="empty">
      <ChartNoAxesColumn :size="24"/><p>暂无 DeepSeek 分析记录。内置规则和未配置模型的任务不计入费用。</p>
    </div>
    <template v-else>
      <div class="readout" role="status"><b>{{active.day}}　{{active.n}} 次</b><span>成功 {{active.ok}}　失败 {{active.failed}}</span>
        <span>{{active.priced?money(active.cost):'未计价'}}</span>
      </div>
      <div class="chart" role="group" aria-label="每天的任务量，选择日期查看详情" :style="{'--axis-space':String(peak).length+'ch'}">
        <span v-for="n in ticks" :key="'line'+n" class="tick" aria-hidden="true" :style="{bottom:n/peak*100+'%'}"><span>{{n}}</span></span>
        <button v-for="(row,i) in series" :key="row.day" :tabindex="row.day===active.day?0:-1" @keydown="move($event,i)" :aria-pressed="row.day===active.day" :aria-label="row.day+'，共 '+row.n+' 次任务'"
          @click="selected=row.day" @focus="selected=row.day" @mouseenter="selected=row.day">
          <i :style="{height:row.n/peak*100+'%'}"/>
        </button>
      </div>
      <div class="line axis"><small>{{series[0].day}}</small><small v-if="series.length>1">{{series.at(-1)?.day}}</small></div>
      <div class="scroll">
        <table aria-label="每日 DeepSeek 调用">
          <thead><tr><th>日期</th><th>任务</th><th>已知 Token</th><th>已计价费用</th></tr></thead>
          <tbody><tr v-for="d in days.slice(0,more)" :key="d.day" :class="{active:d.day===active.day}">
            <td>{{d.day}}</td><td>{{d.n}} 次</td>
            <td><span>{{d.known?d.tokens.toLocaleString():'—'}} Token</span> <small>（{{d.known}} 次）</small></td>
            <td>{{d.priced?money(d.cost):'未计价'}} <small>（{{d.priced}} 次）</small></td>
          </tr></tbody>
        </table>
      </div>
      <button class="link" v-if="more<days.length" @click="more+=10">查看更多日期（余 {{days.length-more}} 天）</button>
    </template>
    <small>任务量包含超时和调用前降级。成功率和 P95 只统计成功或失败的任务，缺少耗时的记录不参与 P95。费用按任务发起时的单价估算，未计价部分不计入合计。</small>
  </section>
  <section class="card stack">
    <div class="line"><h3 id="analysis-failures" tabindex="-1">失败与人工兜底</h3><small>共 {{failures.length}} 条</small></div>
    <p v-if="!failures.length" class="sub">暂无失败记录</p>
    <div v-for="(c,i) in failures.slice(0,failuresShown)" :key="i" class="line failure">
      <div><b>{{c.provider==='deepseek'?c.model:c.provider==='local'?'内置规则':'未配置模型'}}<template v-if="c.prompt_version"> · V{{c.prompt_version}}</template></b>
        <small>{{fmt(c.started_at)}}</small>
      </div>
      <span class="badge warn">{{kinds[c.failure_kind]||c.failure_kind||'需人工核验'}}</span>
    </div>
    <button v-if="failuresShown<failures.length" class="link" @click="failuresShown+=10">查看更多失败记录</button>
  </section>
</div>
</template>
<style scoped>
.controls select{width:auto;max-width:min(265px,100%);font-size:13px}
.controls .actions{justify-content:start;max-width:100%}
.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));padding-inline:0;row-gap:18px}
.metrics>div{padding-inline:18px}

.metrics strong{display:block;margin-block:5px;font-size:clamp(18px,1.6vw,25px);letter-spacing:-.03em;font-weight:580;overflow-wrap:anywhere}
.readout{display:flex;align-items:center;flex-wrap:wrap;gap:6px 24px;font-size:13px;color:var(--sub)}
.readout b,.failure b{color:var(--ink);font-weight:540;overflow-wrap:anywhere}
.failure small{display:block;margin-top:4px}
.failure+.failure{padding-top:11px;border-top:1px solid var(--rule)}
.chart{display:flex;align-items:stretch;height:146px;position:relative;margin:8px 0 4px calc(var(--axis-space) + 12px);font-size:12px}
.tick{position:absolute;left:0;right:0;height:1px;background:var(--rule);pointer-events:none}
.tick:first-child{background:var(--border)}
.tick span{position:absolute;right:calc(100% + 10px);transform:translateY(-50%);color:var(--sub)}
.chart button{position:relative;min-width:0;flex:1;display:flex;align-items:flex-end;padding:0 1px;border:0;background:none}
.chart i{display:block;width:82%;max-width:40px;min-height:4px}

.axis{margin-top:-12px}

.axis:not(:has(small+small)){justify-content:center}
@media(max-width:1050px){.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.metrics>div:nth-child(3){border:0}}
@media(max-width:639px){
  .metrics>div{padding-inline:12px}
  .metrics strong{font-size:17px}
  .controls select{width:100%}
  .controls .actions{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));width:100%}
  .chart{height:110px}
  td:nth-child(n+3){overflow-wrap:anywhere;font-size:13px;color:var(--sub)}
  tr{padding:12px 8px;gap:4px 10px;grid-template-columns:repeat(2,minmax(0,1fr))}
  td:nth-child(2n){text-align:right}
  td small{display:block}
  .metrics>div small{display:block;line-height:1.45}
  .chart i{width:96%}
}
.controls select{border-radius:999px}
.usage .metrics{gap:var(--gap);padding:0;background:none}
.metrics>div,.metrics>div+div{background:white;border:none;border-radius:var(--r);padding:19px var(--card-pad);min-width:0}
.usage .metrics>div:first-child{background:var(--ink);color:white}
.usage .metrics>div:first-child small{color:#cfdef8}
.usage .metrics>div:first-child strong{color:#aecbff}
.metrics strong{font-size:clamp(21px,2.1vw,33px);font-weight:655;line-height:1.35}
.readout{align-self:flex-start;background:var(--ink);border-radius:15px;padding:13px 20px;color:#eef4ff}
.readout b{color:#aecbff;font-weight:595}
.usage .chart{height:170px}
.chart button{border-radius:6px;min-height:0}
.chart button:enabled:hover{background:var(--raised)}
.chart button i{background:#c4d4eb;border-radius:8px 8px 3px 3px}
.chart [aria-pressed=true] i,.chart button:hover i{background:var(--signal)}
.usage tr.active td{background:var(--soft)}
.usage tr.active td:first-child{font-weight:615}
.usage tr.active small{color:var(--ink)}
.usage .empty svg{color:var(--ink)}
@media(max-width:639px){
  .usage .metrics{gap:10px}
  .usage .metrics>div{padding:14px}
  .usage .metrics strong{font-size:19px}
  .usage .chart{height:120px}
  .usage .readout{gap:6px 12px;padding:11px 14px}
  .usage tr.active{background:var(--soft)}
}
@media(prefers-reduced-motion:no-preference){
  .chart button i{transition:background-color .2s ease,height .35s var(--ease);transform-origin:bottom;animation:bars-in .35s var(--ease)}
  @keyframes bars-in{from{transform:scaleY(.08)}}
}
</style>
