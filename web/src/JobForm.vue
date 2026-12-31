<script setup lang="ts">
import ConflictLink from './components/ConflictLink.vue'
import {computed, nextTick, onMounted, ref} from 'vue'
import {ClipboardList, Plus, Trash2, X} from 'lucide-vue-next'
import {me,fields,send,go,busy,dirty,error,canLeave,message,clear} from './store'
import {api,type Row} from './api'
import {appendCriteria, equalWeights, groupError, splitCriteria, weightTotal} from './criteria'

const props=defineProps<{job?:Row}>()
const emit=defineEmits(['close'])
const j=props.job, change=!!(j&&j.status!=='draft')
const returned=change&&j?.standards[0].return_note
const fixed=change&&(!returned||!!j?.active_standard_id)
const initialDirty=dirty.value
const dialog=ref<HTMLDialogElement>()
const form=ref<Row>({
  priority:j?j.standards[0].priority!==0:false,
  title:j?.title||'',headcount:j?.headcount||'',jd:j?.standards[0].jd||'',
  criteria:j?j.standards[0].criteria.map((x:Row)=>({...x,redline:!!x.redline})):[]
})
const templates=ref<Row[]>([]),tpl=ref(''),templateFailed=ref(false)
const pasting=ref(false), bulk=ref('')
const rows=computed<Row[]>(()=>form.value.criteria)
const total=computed(()=>weightTotal(rows.value))
const missing=computed(()=>rows.value.filter(x=>x.weight==null||x.weight==='').length)
const groups=computed(()=>groupError(rows.value))
const lines=computed(()=>splitCriteria(bulk.value))
onMounted(async()=>{
  dialog.value?.showModal()
  clear()
  try {templates.value=await api('/score-templates')}
  catch {templateFailed.value=true}
})
function applyTemplate() {
  const t=templates.value.find((x:Row)=>x.id===tpl.value)
  if(!t) return
  if(rows.value.some(x=>String(x.label||'').trim())&&!confirm('套用模板将替换当前筛选条件及权重，确定继续吗？')) {
    tpl.value=''
    return
  }
  form.value.criteria=t.criteria.map((x:Row)=>({label:x.label,kind:x.kind,group_no:x.group_no,logic:x.logic,weight:x.weight,redline:!!x.redline}))
  dirty.value=true
  tpl.value=''
  clear()
}
async function add(labels=['']) {
  const first=appendCriteria(rows.value,labels)
  dirty.value=true
  if (labels[0]) {pasting.value=false;bulk.value=''}
  fields.value.criteria=''
  await nextTick()
  dialog.value?.querySelectorAll<HTMLInputElement>('.criterion-name')[first]?.focus()
}
function remove(index:number) {
  rows.value.splice(index,1)
  dirty.value=true
  fields.value.criteria=''
}
function distribute() {
  if (equalWeights(rows.value)) dirty.value=true
}
function close() {
  if (!busy.value&&canLeave()) {
    dirty.value=initialDirty
    clear()
    emit('close')
  }
}
async function save(submit:boolean) {
  if (busy.value) return
  if (lines.value.length) {
    pasting.value=true
    await nextTick()
    error.value='还有未添加的条件，请先添加到列表或清空粘贴内容。'
    dialog.value?.querySelector<HTMLTextAreaElement>('#paste-criteria')?.focus()
    return
  }
  if(change&&submit&&!confirm('提交修订后需要经理重新审核，确认提交吗？')) return
  const d={...form.value,criteria:rows.value.map(x=>({...x,weight:x.weight===''?null:x.weight})),rev:j?.rev||0,submit}
  const saved=await send(j?'/jobs/'+j.id+'/'+(change?'change':submit?'submit':'save'):'/jobs',d,async out=>{
    dirty.value=false
    emit('close')
    await go('/jobs/'+out.id,{},0,true)
    message(change?'新版标准已提交审核':submit?'招聘需求已提交':'草稿已保存')
  })
  if (!saved) {
    await nextTick()
    const bad=dialog.value?.querySelector<HTMLElement>('label:has(em:not(:empty)) input,label:has(em:not(:empty)) textarea,.criteria-error')
    bad?.focus()
    if (!bad) dialog.value?.querySelector('.error')?.scrollIntoView({block:'nearest'})
  }
}
</script>
<template>
<dialog class="sheet" ref="dialog" aria-labelledby="job-form-title" @cancel.prevent="close">
  <form class="stack job-form" @input="dirty=true" @submit.prevent="save(true)">
    <div class="line dialog-bar">
      <h2 id="job-form-title">{{change?'修订岗位标准':j?'编辑草稿':'新建招聘需求'}}</h2>
      <button type="button" class="link" :disabled="busy" @click="close"><X :size="16"/>取消</button>
    </div>
    <div class="line"><span>{{me?.org}} · {{me?.name}} 提出</span><small>带 * 的项目提交时必填</small></div>
    <p v-if="returned" class="notice warn">退回原因 · {{returned}}</p>
    <div class="basics">
      <label>岗位名称 *<input v-model="form.title" :readonly="fixed" placeholder="填写岗位全称" autofocus><em>{{fields.title}}</em></label>
      <label>招聘人数 *<input type="number" step="any" v-model.number="form.headcount" :readonly="fixed" placeholder="人数"><em>{{fields.headcount}}</em></label>
      <label>岗位类型<select v-model="form.priority"><option :value="false">普通岗位</option><option :value="true">重点岗位</option></select></label>
    </div>
    <small>{{form.priority?'重点岗位的每次推荐均由招聘经理复核。':'普通岗位可由专员直推，有争议或待改分时需经理复核。'}}</small>
    <label>JD 与职责 *<textarea rows="3" v-model="form.jd" placeholder="说明主要职责、工作场景和交付要求"/><em>{{fields.jd}}</em></label>
    <section class="stack criteria">
      <div class="line"><h3>筛选条件 *</h3>
        <div class="actions">
          <button type="button" class="link" :aria-expanded="pasting" @click="pasting=!pasting"><ClipboardList :size="15"/>批量粘贴</button>
          <button type="button" @click="add()"><Plus :size="15"/>添加条件</button>
        </div>
      </div>
      <label v-if="templates.length">套用评分模板
        <select v-model="tpl" aria-label="套用评分模板" @change="applyTemplate"><option value="">选择模板，填入条件与权重</option>
          <option v-for="t in templates" :key="t.id" :value="t.id">{{t.name}} · {{t.criteria.length}} 条 · 总权重 {{t.total_weight}}</option>
        </select>
      </label>
      <small v-else-if="templateFailed">评分模板暂时无法读取，仍可手动添加条件。</small>
      <div class="stack inset" v-if="pasting">
        <label>每行一条条件<textarea v-model="bulk" id="paste-criteria" rows="4" placeholder="熟悉工艺文件编制&#10;有新品导入经历"/></label>
        <div class="actions"><button type="button" @click="pasting=false;bulk=''">取消粘贴</button>
          <button type="button" :disabled="!lines.length" @click="add(lines)">添加 {{lines.length}} 条</button></div>
      </div>
      <div v-if="!rows.length&&!pasting" class="inset">
        <p>请至少添加一条必备条件。</p><small>也可以一次粘贴多条要求，再为它们分配权重。</small>
      </div>
      <div v-if="rows.length" class="line weights">
        <small>共 {{rows.length}} 条 · 总权重 {{total}}{{missing?' · '+missing+' 条未填':''}}</small>
        <button type="button" class="link" @click="distribute">均分 100 权重</button>
      </div>
      <div class="stack inset criterion" v-for="(x,i) in rows" :key="i">
        <div class="criterion-head">
          <label>条件内容<input class="criterion-name" v-model="x.label" placeholder="填写可从简历或面试核实的要求"></label>
          <button type="button" class="bare danger" :aria-label="'移除第 '+(i+1)+' 条条件'" title="移除此条件" @click="remove(i)"><Trash2 :size="16"/></button>
        </div>
        <div class="grid four">
          <label>类别<select v-model="x.kind" @change="x.redline=false"><option value="required">必备</option><option value="bonus">加分</option></select></label>
          <label>组号<input type="number" v-model.number="x.group_no"></label>
          <label>组合关系<select v-model="x.logic"><option value="and">全部满足</option><option value="or">任一满足</option></select></label>
          <label>权重<input type="number" step="any" v-model.number="x.weight" placeholder="非负数"></label>
        </div>
        <div class="slider"><input type="range" min="0" :max="Math.max(100,x.weight||0)" :value="x.weight||0" aria-label="滑动调整分值" @input="x.weight=Number(($event.target as HTMLInputElement).value)">
          <small>占比 {{total&&x.weight>0?Number((x.weight/total*100).toFixed(1)):0}}%</small>
        </div>
        <label v-if="x.kind==='required'" class="check"><input type="checkbox" v-model="x.redline">红线条件 · 未明确满足时暂停评分，由人工复核</label>
      </div>
      <div v-if="rows.length" class="line">
        <small>同一组使用相同类别和组合关系。权重总和大于 0 即可。</small>
        <button type="button" @click="add()"><Plus :size="14"/>再加一条</button>
      </div>
      <p v-if="groups||fields.criteria" class="criteria-error danger" tabindex="-1">{{groups||fields.criteria}}</p>
    </section>
    <div class="dialog-actions stack">
      <p v-if="error" class="error" role="alert">{{error}}<ConflictLink/></p>
      <div class="actions">
        <small v-if="rows.length">已填 {{rows.length-missing}} / {{rows.length}} 条权重</small>
        <button type="button" v-if="!change" @click="save(false)" :disabled="busy">保存草稿</button>
        <button class="primary" :disabled="busy">{{returned?'重新提交审核':change?'发起变更':'提交需求'}}</button>
      </div>
    </div>
  </form>
</dialog>
</template>
<style scoped>
.basics{display:grid;grid-template-columns:2fr 1fr 1fr;align-items:start;gap:14px}
.basics+small{margin-top:-6px}
.criteria{border-top:1px solid var(--line);padding-top:18px;gap:12px}
.criteria .actions{gap:14px}
.criterion-head,.slider{display:flex;align-items:end;gap:12px}
.criterion-head label{flex:1}
.criterion-head button{margin-bottom:4px}
.criterion{gap:12px}
.criterion .check{font-size:13px}
.slider{align-items:center}
.slider input{padding:0;flex:1}
.slider small{min-width:72px;text-align:right}
.dialog-actions{gap:10px}
.dialog-actions small{margin-right:auto}
@media(max-width:540px){
  .basics{grid-template-columns:1fr 1fr;gap:12px}
  .basics label:first-child{grid-column:span 2}
  .criterion{padding:12px}
  .criterion .grid{gap:12px}
  .dialog-actions small{display:none}
  .criteria .actions{gap:10px}
  .job-form .actions button{padding-inline:9px}
}
</style>
