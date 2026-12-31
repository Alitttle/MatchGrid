<script setup lang="ts">
import ConflictLink from './ConflictLink.vue'
import {computed, nextTick, reactive, ref, watch} from 'vue'
import {ChevronDown, ExternalLink, FileText, LoaderCircle, RotateCw} from 'lucide-vue-next'
import {base, type Row} from '../api'
import {busy, clear, error, fields, fmt, role} from '../store'
import Standard from '../Standard.vue'

const props=defineProps<{round:Row,allow:boolean,active:boolean}>()
const emit=defineEmits<{dirty:[value:boolean],refresh:[action:string,payload:Row]}>()
const r=computed(()=>props.round), ana=computed(()=>r.value.analysis)
const showManual=ref(false), adjusting=ref(false)
const m=reactive<Row>({}), score=ref<number|''>(''), why=ref('')
const preview=ref(false), page=ref(1)
const original=ref<HTMLElement>(), toggle=ref<HTMLButtonElement>(), citation=ref<HTMLButtonElement>()
const source=computed(()=>base+'/resume-versions/'+r.value.file.id+'/content#page='+page.value)
// 只在窄栏内收起缩略图，保留 PDF 阅读器的工具栏。
const embedded=computed(()=>source.value+'&navpanes=0&view=FitH')
const editable=computed(()=>props.allow&&role.value==='specialist'&&r.value.status==='pending_specialist'&&!r.value.manual)
const pending=computed(()=>r.value.corrections.find((c:Row)=>c.status==='pending'))
const criteria=computed<Record<string,Row>>(()=>Object.fromEntries(r.value.standard.criteria.map((x:Row)=>[x.id,x])))
const showStandard=computed(()=>!ana.value || !ana.value.evidence?.length)
const text=(s:string)=>s==='met'?'符合':s==='unmet'?'不符合':'信息不足'
const finding=computed(()=>ana.value?.evidence?.filter((x:Row)=>x.finding==='met').length || 0)
const hasDraft=computed(()=>Object.values(m).some(Boolean)||score.value!==''||!!why.value)
watch(hasDraft,v=>emit('dirty',v),{flush:'sync'})
function expandDraft() {
  if (!hasDraft.value) return
  if (ana.value?.status==='failed') showManual.value=true
  else adjusting.value=true
}
defineExpose({expandDraft})
function discard() {
  if (busy.value||!confirm('放弃本次未保存的核验材料？已填写的选送意见会保留。')) return
  Object.keys(m).forEach(k=>delete m[k])
  why.value=''
  score.value=''
  adjusting.value=showManual.value=false
  clear()
}
watch(()=>props.active&&!r.value.file.unavailable,visible=>{
  if(!visible){preview.value=false;citation.value=undefined;page.value=1}
})
watch(()=>props.round.manual,v=>{if(v){showManual.value=false;Object.keys(m).forEach(k=>delete m[k])}})
watch(pending,v=>{if(v){adjusting.value=false;score.value='';why.value=''}})
function confirmPdf(){return confirm('简历原件可能包含联系方式，查看将记入审计记录。确认打开？')}
async function locate(location='',from?:EventTarget|null) {
  if (!preview.value&&!confirmPdf()) return
  page.value=Number(location.match(/\d+/)?.[0])||1
  citation.value=from instanceof HTMLButtonElement?from:undefined
  preview.value=true
  await nextTick()
  if(citation.value)toggle.value?.focus({preventScroll:true})
  original.value?.scrollIntoView({block:'nearest'})
}
async function hidePreview() {
  const origin=citation.value
  preview.value=false
  citation.value=undefined
  page.value=1
  await nextTick()
  if(!origin?.isConnected||!props.active)return
  origin.focus({preventScroll:true})
  origin.scrollIntoView({block:'center'})
}
</script>
<template>
<div class="stack material">
  <section ref="original" class="card stack original">
    <div class="line">
      <div class="file-title">
        <FileText :size="18"/>
        <div><b>简历原件 · V{{r.file.version}}</b><small>{{r.file.file_name}} · {{r.file.author}} · {{fmt(r.file.uploaded_at)}}</small></div>
      </div>
      <div class="actions" v-if="!r.file.unavailable">
        <button ref="toggle" :aria-expanded="preview" @click="preview?hidePreview():locate()">
          {{preview?(citation?'收起并返回引用':'隐藏原件'):'预览简历原件'}}
        </button>
        <a @click="!confirmPdf()&&$event.preventDefault()" :href="source" target="_blank" rel="noopener" aria-label="新窗口打开原件">新窗口打开<ExternalLink :size="15"/></a>
      </div>
    </div>
    <small v-if="r.file.unavailable">原件已删除或到期，无法预览。</small>
    <iframe v-if="active&&preview&&!r.file.unavailable" :key="embedded" :src="embedded" title="简历原件预览"/>
  </section>
  <section class="card stack evidence">
    <div class="line">
      <h3>{{r.manual?'人工核验材料':'简历分析'}}</h3>
      <span v-if="ana&&!r.manual" class="badge" :class="{warn:ana.status==='failed'}">{{ana.status==='success'?'AI 参考':ana.status==='running'?'分析中':ana.status==='expired'?'分析已失效':'分析失败'}}</span>
    </div>
    <p v-if="!ana" class="sub">对照岗位标准整理简历依据和待确认事项。分析结果仅供参考。</p>
    <p v-else-if="ana.status==='running'" role="status" class="notice"><LoaderCircle class="spin" :size="16"/> 正在核对简历，完成后会自动更新。可先处理其他待办。</p>
    <template v-else>
      <p v-if="!r.manual&&ana.reason" :class="ana.status==='failed'?'notice warn':'sub'">{{ana.reason}}</p>
      <div v-if="ana.raw_score!=null" class="scores">
        <div><small>当前采用分</small><b>{{ana.adopted_score}}</b></div>
        <div><small>AI 原分</small><b>{{ana.raw_score}}</b></div>
        <div><small>建议分</small><b>{{r.corrections.at(-1)?.proposed??'—'}}</b></div>
      </div>
      <div class="stack manual-data" v-if="r.manual">
        <div v-for="(k,n) in {facts:'原文依据',items:'核验判断',gaps:'差距',unknowns:'待核实',opinion:'推荐理由'}" :key="n">
          <small>{{k}}</small><p class="wrap">{{r.manual[n]}}</p>
        </div>
        <small>{{r.manual.author}} · {{fmt(r.manual.created_at)}}</small>
      </div>
      <div class="findings" v-if="ana.evidence?.length">
        <div class="line"><h4>逐项核对</h4><small>符合 {{finding}} / {{ana.evidence.length}} 条</small></div>
        <div v-for="x in ana.evidence" :key="x.id" class="finding">
          <div class="condition-line">
            <b>{{criteria[x.criterion_id]?.label}}</b>
            <span class="badge" :class="x.finding==='met'?'good':'warn'">{{x.finding_label}}</span>
          </div>
          <small>{{criteria[x.criterion_id]?.kind==='required'?'必备':'加分'}} · 权重 {{criteria[x.criterion_id]?.weight??'未设定'}}</small>
          <p v-if="x.quote" class="quote wrap">“{{x.quote}}” <button v-if="x.location&&!r.file.unavailable" class="link" @click="locate(x.location,$event.currentTarget)">定位{{x.location}}</button></p>
          <p v-if="x.gap" class="late">{{x.gap}}</p>
          <p class="danger" v-if="x.finding!=='met'&&criteria[x.criterion_id]?.redline">红线条件待人工复核，暂停计算参考分。</p>
        </div>
        <details v-if="Object.keys(ana.groups||{}).length">
          <summary>分组判定<ChevronDown :size="14"/></summary>
          <p v-for="(v,k) in ana.groups" :key="k">第 {{k}} 组 · {{text(String(v))}}</p>
        </details>
      </div>
      <details v-if="r.attempts.length">
        <summary>分析记录（{{r.attempts.length}}）<ChevronDown :size="14"/></summary>
        <p v-for="x in r.attempts" :key="x.attempt">第 {{x.attempt}} 次 · {{fmt(x.started_at)}}　{{x.reason||'处理中'}}</p>
      </details>
      <div v-for="x in r.corrections" :key="x.id" class="inset">
        <b>{{x.author}} 建议 {{x.proposed}} 分</b> · {{x.reason}}<small>　{{fmt(x.created_at)}}</small>
        <p>{{x.status==='pending'?'待经理复核':x.status==='expired'?'修正已失效':x.status==='adopted'?'已采纳':'已拒绝'}}　{{x.reviewer}} {{x.review_opinion}} <small>{{fmt(x.reviewed_at)}}</small></p>
      </div>
    </template>
    <template v-if="editable&&!r.file.unavailable">
      <div tabindex="-1" id="draft-materials" class="stack draft-materials">
      <div v-if="!ana||ana.status==='failed'" class="actions evidence-actions">
        <button :class="{primary:!ana}" @click="emit('refresh','analyze',{})" :disabled="busy||showManual||hasDraft">
          <RotateCw v-if="ana" :size="15"/>{{ana?'重试分析':'开始分析'}}
        </button>
        <button v-if="ana" class="primary" @click="showManual=!showManual">{{showManual?'收起人工填写':'转人工核验'}}</button>
      </div>
      <small v-if="!showManual&&ana?.status==='failed'&&hasDraft">已保留人工填写的内容，请展开后继续核验。</small>
      <form class="stack" v-show="showManual" v-if="ana?.status==='failed'" :inert="busy" @submit.prevent="emit('refresh','manual',m)">
        <label>原件位置与事实 *<textarea required v-model="m.facts" placeholder="填写页码及原文依据"/></label>
        <label>核验判断 *<input required v-model="m.items"></label>
        <label>差距 *<input required v-model="m.gaps"></label>
        <label>待核实项 *<input required v-model="m.unknowns"></label>
        <label>推荐理由 *<textarea required v-model="m.reason"/></label>
        <p v-if="error" class="error">{{error}}<ConflictLink/></p>
        <button :disabled="busy" class="primary">保存人工核验</button>
      </form>
      <button v-if="ana?.raw_score!=null&&!pending" @click="adjusting=!adjusting" :aria-expanded="adjusting">
        {{adjusting?'收起分数修正':'提出分数修正'}}
      </button>
      <form v-if="adjusting" class="stack" :inert="busy" @submit.prevent="emit('refresh','correct',{score,reason:why})">
        <label>建议分 *<input type="number" step="any" min="0" max="100" v-model.number="score" required><em>{{fields.score}}</em></label>
        <label>修正理由 *<input required v-model="why" list="reasons">
          <datalist id="reasons"><option>年限计算有误</option><option>项目职责不符</option><option>补充经历</option></datalist>
        </label>
        <p v-if="error" class="error">{{error}}<ConflictLink/></p>
        <button class="primary" :disabled="busy">提交修正申请</button>
      </form>
      <small v-if="!adjusting&&ana?.raw_score!=null&&hasDraft">已保留分数修正内容，展开后可继续填写。</small>
      <button v-if="hasDraft" class="link" :disabled="busy" @click="discard">放弃本次填写</button>
      </div>
    </template>
  </section>
  <section class="card" v-if="showStandard"><Standard :s="round.standard"/></section>
</div>
</template>
<style scoped>
.draft-materials{scroll-margin-top:80px}
.draft-materials:empty{display:none}
.file-title,.file-title>div{display:flex;align-items:center;gap:12px;min-width:0}
.file-title>div{display:grid;gap:3px}
.file-title>svg{color:var(--sub)}
.file-title{flex:1 1 220px}
.original{padding-block:15px}
.original .actions{gap:12px}
.original .actions a{display:inline-flex;align-items:center;gap:5px;font-size:13px;text-decoration:none;padding:6px 0;min-height:36px}
.original .actions a:hover{text-decoration:underline}
iframe{width:100%;height:66dvh;border:1px solid var(--line)}
.evidence{gap:14px}
.evidence p,.evidence .sub{font-size:13px;line-height:1.68}
.scores{display:grid;grid-template-columns:repeat(3,1fr);background:var(--raised);padding:14px 0;border-radius:var(--r)}
.scores>div{display:grid;padding:0 18px;border-right:1px solid var(--line);gap:2px}
.scores>div:last-child{border:0}
.scores b{font-size:22px;font-weight:540;line-height:1.32}
.scores>div:first-child b{color:var(--link)}
.condition-line{display:flex;gap:12px;justify-content:space-between;align-items:flex-start}
.finding{padding:14px 0;border-bottom:1px solid var(--rule)}
.finding>p{margin-top:6px}
.findings details{padding-top:12px}
.quote{color:var(--text-secondary);background:var(--raised);padding:8px 12px;border-radius:6px}
.quote .link{min-height:24px}
summary{display:flex;gap:6px;align-items:center;font-size:13px;color:var(--sub);list-style:none}
details[open] svg{transform:rotate(180deg)}
details p{margin-top:6px}
.manual-data{gap:10px}
.evidence-actions{justify-content:flex-start}
@media(max-width:1049px){.original{scroll-margin-top:58px}}
@media(max-width:639px){.scores>div{padding:0 10px}.scores b{font-size:20px}.original .actions{width:100%;justify-content:space-between}.quote .link,.original .actions a{min-height:40px}iframe{height:50dvh}}
</style>
