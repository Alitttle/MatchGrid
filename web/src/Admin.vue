<script setup lang="ts">
import StageDays from './components/StageDays.vue'
import {computed,onBeforeUnmount,onMounted,reactive,ref,watchEffect,nextTick} from 'vue'
import {api,type Row} from './api'
import {fmt,dirty,busy} from './store'
import {appendCriteria,equalWeights,groupError,splitCriteria,weightTotal} from './criteria'
import {ArrowUpRight,SlidersHorizontal,Plus,ClipboardList,Copy,Pencil,Archive,RotateCcw,Save,KeyRound,Bot,ShieldCheck,AlertCircle,Check,RefreshCw,X} from 'lucide-vue-next'

const props=defineProps<{embedded?:boolean}>()
const loading=ref(true),loadError=ref(''),notice=ref(''),tab=ref<'templates'|'config'|'days'>('templates')
const data=ref<Row>({templates:[],score_rule:'off',available_rules:{},ai:{},providers:{}})
const editing=ref<Row|null>(null),savingTpl=ref(false),tplError=ref(''),tplFields=ref<Row>({})
const working=ref(false)
const config=reactive<Row>({score_rule:'off',provider:'none',model:'',base_url:'',api_key:'',total_timeout_seconds:60})
const savingCfg=ref(false),cfgError=ref(''),cfgFields=ref<Row>({})
const testing=ref(false),testResult=ref<Row|null>(null)
let timer=0
const stage=ref<InstanceType<typeof StageDays>>()
const daysVisited=ref(false)
const baseline=ref(''), original=ref(''), query=ref(''), filter=ref('')
const editor=ref<HTMLFormElement>()
const pasting=ref(false),bulk=ref('')
const lines=computed(()=>splitCriteria(bulk.value))
const tplDirty=computed(()=>!!editing.value && (JSON.stringify(editing.value)!==original.value||!!lines.value.length))
const cfgDirty=computed(()=>!!baseline.value&&JSON.stringify(config)!==baseline.value)
const modified=computed(()=>!!(tplDirty.value||cfgDirty.value||stage.value?.modified))
const pending=computed(()=>!!(working.value||savingCfg.value||savingTpl.value||testing.value||stage.value?.saving))
defineExpose({modified,pending})
if(!props.embedded) watchEffect(()=>{dirty.value=modified.value;busy.value=pending.value})
const groupIssue=computed(()=>groupError(editing.value?.criteria||[]))
function resetConfig(){
  const d=data.value, a=d.ai||{}
  Object.assign(config,{score_rule:d.score_rule||'off',provider:a.provider||'none',model:a.model||'',
    base_url:a.base_url||'',api_key:'',total_timeout_seconds:a.total_timeout_seconds||60})
  baseline.value=JSON.stringify(config)
  cfgFields.value={}
  cfgError.value=''
  testResult.value=null
}
function setTab(value:typeof tab.value) {
  if (pending.value) return
  if(tab.value!==value) notice.value=''
  if (value==='days') daysVisited.value=true
  tab.value=value
  if(!props.embedded) window.scrollTo(0,0)
}
function refresh() {
  if (pending.value||modified.value&&!confirm('刷新会清除评分规则页未保存的修改，确定继续吗？')) return
  load()
}
async function openEditor(value:Row,copy=false) {
  if (pending.value||(tplDirty.value&&!confirm('当前模板尚未保存，确定放弃修改吗？'))) return
  tab.value='templates'
  tplError.value=''
  tplFields.value={}
  editing.value=value
  cancelPaste()
  original.value=copy?'':JSON.stringify(value)
  await nextTick()
  editor.value?.scrollIntoView({block:'start'})
  editor.value?.querySelector('input')?.focus({preventScroll:true})
}
function closeEditor() {
  if (!pending.value&&(!tplDirty.value||confirm('确定取消本次模板编辑吗？'))) editing.value=null
}

const templates=computed<Row[]>(()=>data.value.templates||[])
const filtered=computed(()=>templates.value.filter(t=>
  (!filter.value||t.status===filter.value)&&[t.name,t.description,...t.criteria.map((x:Row)=>x.label)]
    .join(' ').toLowerCase().includes(query.value.trim().toLowerCase())))
function applyTemplate(t:Row){
  data.value.templates=[t,...templates.value.filter(x=>x.id!==t.id)]
    .sort((a,b)=>Number(b.status==='active')-Number(a.status==='active'))
  query.value=filter.value=''
}
const activeCount=computed(()=>templates.value.filter(t=>t.status==='active').length)
const archivedCount=computed(()=>templates.value.length-activeCount.value)
const ai=computed<Row>(()=>(data.value.ai||{}) as Row)
const ruleLabel=computed(()=>data.value.score_rule==='off'?'参考分已关闭':(data.value.available_rules?.[data.value.score_rule]||data.value.score_rule))
const aiSummary=computed(()=>{
 const v=ai.value
 if(v.provider==='deepseek')return `${v.model||'未选模型'}${v.has_key?' · 密钥已配置':' · 缺少密钥'}`
 if(v.provider==='local')return '内置规则分析（演示）'
 return '未配置（转人工）'
})
const tplFieldText=computed(()=>Object.values(tplFields.value||{}).filter(Boolean).join('；'))
const cfgFieldText=computed(()=>Object.values(cfgFields.value||{}).filter(Boolean).join('；'))

function flash(text:string){notice.value=text;document.querySelector('.admin-head')?.scrollIntoView({block:'start'});clearTimeout(timer);timer=window.setTimeout(()=>notice.value='',4000)}
async function load(){
  loading.value=true;loadError.value=''
  try{
    const d=await api('/admin/overview')
    data.value=d
    resetConfig()
    editing.value=null
  }catch(e:any){loadError.value=e.message}finally{loading.value=false}
}
onMounted(load)
onBeforeUnmount(()=>clearTimeout(timer))

function showTemplates(status:string){
  if(editing.value){
    closeEditor()
    if(editing.value)return
  }
  query.value=''
  filter.value=filter.value===status&&tab.value==='templates'?'':status
  setTab('templates')
}
function startNew(){
  openEditor({id:'',name:'',description:'',criteria:[{label:'',kind:'required',group_no:1,logic:'and',weight:null}]})
}
function startEdit(t:Row,copy=false){
  const criteria=t.criteria.map((x:Row)=>({label:x.label,kind:x.kind,group_no:x.group_no,logic:x.logic,weight:x.weight}))
  openEditor({id:copy?'':t.id,name:copy?t.name+' 副本':t.name,description:t.description||'',criteria},copy)
}
function cancelPaste(){
  bulk.value=''
  pasting.value=false
}
async function showPaste(){
  pasting.value=true
  await nextTick()
  editor.value?.querySelector<HTMLTextAreaElement>('#template-paste')?.focus()
}
async function addCriterion(items=['']){
  if(!editing.value)return
  const rows=editing.value.criteria
  const x=rows[0]
  if(items[0]&&rows.length===1&&!x.label&&x.kind==='required'&&x.logic==='and'&&x.group_no===1&&x.weight==null)rows.pop()
  const first=appendCriteria(rows,items)
  if(items[0])cancelPaste()
  tplError.value=''
  await nextTick()
  editor.value?.querySelectorAll<HTMLInputElement>('.crit-row input:first-of-type[name=criterion]')[first]?.focus()
}
function removeCriterion(i:number|string){editing.value?.criteria.splice(Number(i),1)}
async function saveTemplate(){
  if(lines.value.length){
    tplError.value='还有未添加的条件，请先添加到列表或清空粘贴内容。'
    tplFields.value={}
    await showPaste()
    return
  }
  if(groupIssue.value){tplError.value=groupIssue.value;return}
  if(!editing.value||pending.value)return
  savingTpl.value=true;tplError.value='';tplFields.value={}
  const payload={
    name:editing.value.name,
    description:editing.value.description||'',
    criteria:editing.value.criteria.map((x:Row)=>({...x,weight:x.weight===''||x.weight==null?null:Number(x.weight)}))
  }
  try{
    const saved=await api('/admin/score-templates'+(editing.value.id?'/'+editing.value.id:''),payload)
    editing.value=null
    applyTemplate(saved)
    flash('模板已保存。已生效的岗位继续使用原标准。')
  }catch(e:any){tplError.value=e.message;tplFields.value=e.fields||{}}
  finally{savingTpl.value=false}
}
async function toggleTemplate(t:Row){
  if(pending.value)return
  if(t.status==='active'&&!confirm('停用“'+t.name+'”？已使用该模板的岗位不受影响。'))return
  working.value=true
  try{
    const status=t.status==='active'?'archived':'active'
    applyTemplate(await api('/admin/score-templates/'+t.id+'/status',{status}))
    flash(status==='active'?'模板已启用':'模板已停用（不影响已应用该模板的岗位标准）')
  }catch(e:any){flash(e.message)}
  finally{working.value=false}
}
async function saveConfig(){
 if(!confirm('确认切换评分或模型接入配置？'))return
  if(savingCfg.value)return
  savingCfg.value=true;cfgError.value='';cfgFields.value={};testResult.value=null
  try{
    const out=await api('/admin/config',{
      score_rule:config.score_rule,provider:config.provider,model:config.model,
      base_url:config.base_url,api_key:config.provider==='deepseek'?config.api_key:'',total_timeout_seconds:Number(config.total_timeout_seconds)
    })
    data.value.ai=out.ai
    data.value.score_rule=out.score_rule
    resetConfig()
    flash('系统配置已保存并立即生效，变更已记入操作历史。')
  }catch(e:any){cfgError.value=e.message;cfgFields.value=e.fields||{}}
  finally{savingCfg.value=false}
}
async function testConnection(){
  if(pending.value||cfgDirty.value)return
  testing.value=true;testResult.value=null
  try{testResult.value=await api('/admin/ai/test',{})}
  catch(e:any){testResult.value={ok:false,message:e.message,models:[]}}
  finally{testing.value=false}
}
</script>

<template>
<div class="admin-page">
  <div class="line admin-head">
    <div>
      <h1 tabindex="-1">评分规则管理</h1>
      <p class="sub">管理岗位筛选模板、模型接入与应聘提醒。新规则只影响后续使用。</p>
    </div>
    <button v-if="!loading&&!loadError" :disabled="pending" @click="refresh"><RefreshCw :size="14"/>刷新</button>
  </div>

  <div v-if="notice" class="notice ok-notice" role="status"><Check :size="15"/>{{notice}}</div>
  <div v-if="loadError" class="error line" role="alert">{{loadError}}<button @click="load"><RefreshCw :size="14"/>重新加载</button></div>
  <div v-if="loading" class="skeleton">正在加载评分规则配置…</div>

  <template v-else-if="!loadError">
    <div class="admin-metrics" aria-label="当前已保存的设置">
      <button class="am-card" :class="{active:tab==='templates'&&filter==='active'}" title="查看启用中的模板" :disabled="pending" @click="showTemplates('active')">
        <strong>启用模板</strong><ArrowUpRight class="go-icon" :size="18"/>
        <b>{{activeCount}}<small> 个</small></b><small>可被岗位标准表单套用</small>
      </button>
      <button class="am-card" :class="{active:tab==='templates'&&filter==='archived'}" title="查看已停用的模板" :disabled="pending" @click="showTemplates('archived')">
        <strong>已停用模板</strong><ArrowUpRight class="go-icon" :size="18"/>
        <b>{{archivedCount}}<small> 个</small></b><small>保留历史，停止套用</small>
      </button>
      <button class="am-card" :class="{active:tab==='config'}" :disabled="pending" @click="setTab('config')">
        <strong>参考分算法</strong><ArrowUpRight class="go-icon" :size="18"/>
        <b class="text">{{data.score_rule==='off'?'已关闭':'weighted-v1'}}</b><small>{{ruleLabel}}</small>
      </button>
      <button class="am-card tune" :disabled="pending" @click="setTab('config')">
        <strong>AI 接入</strong><ArrowUpRight class="go-icon" :size="18"/>
        <b class="text">{{ai.provider==='deepseek'?'DeepSeek':ai.provider==='local'?'本地规则':'未配置'}}</b><small>{{aiSummary}}</small>
      </button>
    </div>

    <Teleport to="#rule-menu" :disabled="!!embedded" defer>
    <nav :class="{'tabs':embedded}" aria-label="评分规则管理分区" :style="{'--steps':3,'--position':['templates','config','days'].indexOf(tab)}">
      <button :class="{on:tab==='templates'}" :aria-pressed="tab==='templates'" @click="setTab('templates')">权重模板<i v-if="tplDirty"/></button>
      <button :class="{on:tab==='config'}" :aria-pressed="tab==='config'" @click="setTab('config')">AI 与评分配置<i v-if="cfgDirty"/></button>
      <button :class="{on:tab==='days'}" :aria-pressed="tab==='days'" @click="setTab('days')">超时提醒<i v-if="stage?.modified"/></button>
    </nav>
    </Teleport>

    <div v-show="tab==='templates'" class="stack">
      <section class="card stack">
        <div class="line">
          <div><h3><SlidersHorizontal :size="17"/>权重模板 <small>{{filtered.length}} 份</small></h3></div>
          <button v-if="!editing" class="primary" :disabled="pending" @click="startNew"><Plus :size="15"/>新建模板</button>
        </div>

        <form v-if="editing" ref="editor" :inert="savingTpl" class="stack editor" @submit.prevent="saveTemplate">
          <div class="line"><h3>{{editing.id?'编辑模板':'新建模板'}}</h3><button type="button" class="bare" aria-label="关闭编辑" @click="closeEditor"><X :size="17"/></button></div>
          <div class="grid">
            <label>模板名称 *<input required v-model="editing.name" placeholder="例如：生产工艺工程师 · V2"></label>
            <label>模板说明<input v-model="editing.description" placeholder="适用岗位或使用提示"></label>
          </div>
          <div class="stack">
            <div class="line"><b class="editor-sub">共 {{editing.criteria.length}} 条 · 总权重 {{weightTotal(editing.criteria)}}</b>
              <div class="actions">
                <button v-if="editing.criteria.length" type="button" class="link" @click="equalWeights(editing.criteria)">均分 100 权重</button>
                <button type="button" class="link" :aria-expanded="pasting" @click="pasting?pasting=false:showPaste()"><ClipboardList :size="15"/>批量粘贴</button>
                <button type="button" @click="addCriterion()"><Plus :size="14"/>添加条件</button>
              </div>
            </div>
            <div v-if="pasting" class="stack inset">
              <label>每行一条条件<textarea v-model="bulk" id="template-paste" rows="4" placeholder="熟悉工艺文件编制&#10;有新品导入经历"/></label>
              <div class="actions">
                <button type="button" @click="cancelPaste">取消粘贴</button>
                <button type="button" :disabled="!lines.length" @click="addCriterion(lines)">添加 {{lines.length}} 条</button>
              </div>
            </div>
            <div v-for="(x,i) in editing.criteria" :key="i" class="crit-row">
              <label>条件内容 *<input name="criterion" required v-model="x.label" placeholder="例如：3 年及以上制造业工艺经验"></label>
              <label>类别<select v-model="x.kind"><option value="required">必备</option><option value="bonus">加分</option></select></label>
              <label>组号 *<input type="number" min="1" step="1" required v-model.number="x.group_no"></label>
              <label>组合关系<select v-model="x.logic"><option value="and">全部满足</option><option value="or">任一满足</option></select></label>
              <label>权重 *<input type="number" step="any" min="0" required v-model.number="x.weight"></label>
              <button type="button" class="bare danger" :aria-label="`删除第 ${Number(i)+1} 条条件`" title="删除条件" @click="removeCriterion(i)"><X :size="16"/></button>
            </div>
            <small>权重都应为非负数，总和须大于 0。相同组号的条件需要使用相同类别和组合关系。</small>
            <p v-if="!editing.criteria.length" class="late">先添加至少一条筛选条件，再保存模板。</p>
            <p v-if="lines.length&&!pasting" class="late">还有 {{lines.length}} 条粘贴的条件未添加。<button type="button" class="link" @click="showPaste">继续添加</button></p>
            <p v-if="groupIssue" class="late">{{groupIssue}}</p>
            <p v-if="tplError&&tplError!==groupIssue" class="error" role="alert">{{tplError}}<span v-if="tplFieldText">：{{tplFieldText}}</span></p>
          </div>
          <div class="actions"><button type="button" @click="closeEditor">取消</button><button class="primary" :disabled="savingTpl||!editing.criteria.length||!!groupIssue||!!lines.length"><Save :size="14"/>{{savingTpl?'保存中…':'保存模板'}}</button></div>
        </form>

        <div v-if="!editing&&(templates.length>1||filter||query)" class="templates-search">
          <input type="search" v-model="query" placeholder="搜索模板名称或条件" aria-label="搜索模板">
          <select aria-label="模板状态" v-model="filter"><option value="">全部状态</option><option value="active">启用中</option><option value="archived">已停用</option></select>
        </div>
        <div v-if="!editing&&filtered.length" class="template-grid">
          <article v-for="t in filtered" :key="t.id" class="tpl-card stack">
            <div class="line">
              <div class="tpl-title"><h3>{{t.name}} <span class="badge" :class="t.status==='active'?'good':'gray'">{{t.status==='active'?'启用中':'已停用'}}</span></h3><p class="sub">{{t.description||'暂无说明'}}</p></div>
              <div class="actions">
                <button :disabled="pending" @click="startEdit(t)"><Pencil :size="14"/>编辑</button>
                <button :disabled="pending" @click="startEdit(t,true)"><Copy :size="14"/>复制模板</button>
                <button :disabled="pending" @click="toggleTemplate(t)"><component :is="t.status==='active'?Archive:RotateCcw" :size="14"/>{{t.status==='active'?'停用':'启用'}}</button>
              </div>
            </div>
            <div class="tpl-meta">总权重 {{t.total_weight}} · {{t.criteria.length}} 条条件 · 更新于 {{fmt(t.updated_at)}}</div>
            <div class="chips">
              <span v-for="c in t.criteria" :key="c.id" class="chip"><b :class="{bonus:c.kind==='bonus'}">{{c.kind==='required'?'必备':'加分'}}</b>{{c.label}}<small>第 {{c.group_no}} 组 · {{c.logic==='or'?'任一满足':'全部满足'}} · 权重 {{c.weight}}</small>
                <span class="meter" aria-hidden="true" :class="{bonus:c.kind==='bonus'}"><i :style="{width:100*c.weight/(t.total_weight||1)+'%'}"/></span>
              </span>
            </div>
          </article>
        </div>
        <div v-else-if="!editing" class="empty"><SlidersHorizontal :size="26"/>{{templates.length?'没有符合条件的模板':'还没有权重模板'}}<button v-if="templates.length" class="link" @click="query=filter=''">清空筛选</button></div>
      </section>
      <p class="foot-note"><ShieldCheck :size="14"/>更新或停用模板会保留岗位原有标准。要使用新权重，请重新发起岗位变更并由经理审核。</p>
    </div>

    <StageDays v-if="daysVisited" v-show="tab==='days'" ref="stage"/>
    <form v-show="tab==='config'" :inert="savingCfg" class="config-grid" @submit.prevent="saveConfig">
      <section class="card stack">
        <h3><ShieldCheck :size="17"/>评分算法与参考分</h3>
        <label>参考分算法版本<select v-model="config.score_rule" aria-label="评分算法版本"><option value="weighted-v1">{{data.available_rules?.['weighted-v1']||'内置权重计分（weighted-v1）'}}</option><option value="off">关闭参考分（仅展示逐项证据与缺口）</option></select></label>
        <p class="sub"><b>weighted-v1</b> 按岗位标准的权重汇总。必备组全部明确符合后才给分。信息不足时保留证据缺口，关闭参考分后仍可人工核验。</p>
        <div class="inset stack"><small>生效范围</small><p>新发起的分析使用最新配置。历史评审、采用分和人工决定保持原样。</p></div>
      </section>

      <section class="card stack">
        <h3><Bot :size="17"/>AI 模型接入</h3>
        <div class="grid">
          <label>AI 接入方式 *<select v-model="config.provider" aria-label="AI接入方式"><option v-for="(label,key) in data.providers" :key="key" :value="key">{{label}}</option></select></label>
          <label>整次分析超时（秒）*<input type="number" min="5" max="300" step="1" required v-model.number="config.total_timeout_seconds"><em>{{cfgFields.total_timeout_seconds}}</em></label>
        </div>
        <template v-if="config.provider==='deepseek'">
          <div class="grid">
            <label>模型名称 *<input required v-model.trim="config.model" list="ai-models" placeholder="deepseek-flash"><datalist id="ai-models"><option value="deepseek-flash"></option><option value="deepseek-v4-pro"></option></datalist><em>{{cfgFields.model}}</em></label>
            <label>接口地址（OpenAI 兼容）*<input required v-model.trim="config.base_url" placeholder="https://api.deepseek.com"><em>{{cfgFields.base_url}}</em></label>
          </div>
          <label>API Key<span class="key-state"><KeyRound :size="13"/>{{ai.has_key?'已配置 '+ai.key_hint+'，留空保持不变':'尚未配置，首次接入请填写'}}</span><input type="password" v-model.trim="config.api_key" autocomplete="new-password" :placeholder="ai.has_key?'留空保持不变':'输入 API Key'"><em>{{cfgFields.api_key}}</em></label>
          <small>密钥只保存在服务端，保存后不会回显。配置变更会记入操作历史，密钥内容不写入历史。</small>
        </template>
        <div v-else-if="config.provider==='local'" class="inset stack"><small>内置规则分析</small><p>使用本机关键词规则核对简历，适合联调与演示。简历内容留在本机。</p></div>
        <div v-else class="inset stack"><small>未配置模型</small><p>所有分析会直接失败并提示转人工核验；失败原因不暴露内部配置，人工流程仍可完整办理。</p></div>
        <p v-if="cfgError" class="error" role="alert">{{cfgError}}<span v-if="cfgFieldText">：{{cfgFieldText}}</span></p>
        <div class="actions">
          <button v-if="cfgDirty" type="button" :disabled="pending" @click="resetConfig">撤销修改</button>
          <button type="button" :disabled="pending||cfgDirty" @click="testConnection"><RefreshCw :size="14" :class="{spin:testing}"/>{{testing?'测试中…':'测试连接'}}</button>
          <button class="primary" :disabled="pending"><Save :size="14"/>{{savingCfg?'保存中…':'保存配置'}}</button>
        </div>
        <small class="sub">{{cfgDirty?'保存配置后即可测试连接。':'测试连接使用已保存的配置，不发送简历。'}}</small>
        <div v-if="testResult" class="test-result" :class="testResult.ok?'ok':'bad'" role="status">
          <component :is="testResult.ok?Check:AlertCircle" :size="16"/><div><b>{{testResult.ok?'连接通过':'连接失败'}}</b><p>{{testResult.message}}</p><div v-if="testResult.models?.length" class="model-tags"><span v-for="m in testResult.models" :key="m">{{m}}</span></div></div>
        </div>
      </section>
    </form>
  </template>
</div>
</template>

<style scoped>
.admin-page{display:flex;flex-direction:column;gap:var(--gap);min-width:0}
.admin-head,.editor{scroll-margin-top:12px}
.admin-head p,.card .sub{margin-top:5px;font-size:13px}
.ok-notice{display:flex;align-items:center;gap:8px;color:var(--good);background:#e8f8f0}
.admin-metrics{display:grid;grid-template-columns:.9fr .9fr 1.3fr 1.1fr;border:1px solid var(--line);border-radius:var(--r);background:white;padding:14px 0}
.am-card{display:flex;flex-direction:column;gap:6px;padding:0 18px;min-width:0}
.am-card+.am-card{border-left:1px solid var(--line)}
.am-card>span{font-size:13px;color:var(--sub)}
.am-card b{font-size:22px;line-height:28px}
.am-card b small{font-weight:450}
.am-card b.text{font-size:17px}
.tabs i{width:6px;height:6px;background:#c1771b;border-radius:50%}
.card h3,.key-state{display:flex;align-items:center;gap:8px}
.card h3 small{font-weight:400}
.card h3 svg,.key-state svg,.foot-note svg{color:var(--link)}
.templates-search{display:grid;grid-template-columns:minmax(0,1fr) minmax(112px,168px);gap:12px}
.editor,.tpl-card{border-top:1px solid var(--line);padding-top:var(--gap)}
.crit-row{display:grid;grid-template-columns:minmax(0,1fr) 86px 70px 120px 88px 34px;gap:8px;align-items:end}
.crit-row label{font-size:13px;gap:5px}
.crit-row input,.crit-row select{min-height:38px;font-size:13px;padding:6px 8px}
.crit-row .bare{width:34px;height:38px}
.template-grid{display:grid;gap:22px}
.tpl-card{gap:9px}
.tpl-title h3{font-size:15px;flex-wrap:wrap}
.tpl-meta,.tpl-title p{color:var(--sub);font-size:13px}
.chips{display:grid;background:var(--raised);padding:4px 14px;border-radius:var(--r)}
.chip{display:grid;grid-template-columns:34px minmax(0,1fr) auto;gap:10px;align-items:center;padding-block:9px;font-size:13px}
.chip+.chip{border-top:1px solid var(--line)}
.chip b{font-weight:540;color:var(--link)}
.chip b.bonus{color:var(--good)}
.foot-note{display:flex;align-items:flex-start;gap:7px;font-size:13px;line-height:1.65;color:var(--sub)}
.foot-note svg{margin-top:3px}
.config-grid{display:grid;grid-template-columns:minmax(0,.85fr) minmax(0,1.15fr);gap:var(--gap);align-items:start}
.config-grid label{font-size:13px;gap:6px}
.key-state{font-size:12px;font-weight:400;color:var(--sub)}
.config-grid .inset p{font-size:13px;line-height:1.65;color:var(--sub)}
.test-result{display:flex;gap:8px;padding:12px 14px;border-radius:var(--r);font-size:13px;line-height:1.6}
.test-result>div{min-width:0}
.test-result p{margin:2px 0 0}
.test-result.ok{background:#eefaf3;color:#147147}
.test-result.bad{background:#ffefee;color:#a43229}
.test-result svg{margin-top:2px}
.model-tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:7px}
.model-tags span{font-size:12px;background:white;border:1px solid var(--line);border-radius:4px;padding:2px 7px}
@media(max-width:1160px){
  .config-grid{grid-template-columns:minmax(0,1fr)}
  .am-card{padding:0 14px}
  .am-card>small{display:none}
}
@media(max-width:999px){
  .crit-row{grid-template-columns:repeat(4,minmax(0,1fr)) 36px;padding-top:14px;border-top:1px solid var(--rule)}
  .crit-row label:first-child{grid-column:1/-1}
}
@media(max-width:700px){
  .admin-metrics{grid-template-columns:repeat(2,minmax(0,1fr));row-gap:14px}
  .am-card:nth-child(3){border-left:0}
  .am-card{gap:3px}
  .am-card b,.am-card b.text{font-size:16px;line-height:1.25}
  .am-card>span{font-size:12px}
  .chip{grid-template-columns:30px minmax(0,1fr);gap:2px 8px}
  .chip small{grid-column:2}
  .crit-row{grid-template-columns:repeat(2,minmax(0,1fr))}
  .crit-row .bare{width:100%;justify-self:end;grid-area:1/2}
  .crit-row label:first-child{grid-row:2}
  .crit-row::before{content:"筛选条件";font-size:13px;align-self:center;color:var(--sub)}
  .crit-row .bare::after{content:"删除条件";font-size:12px}
  .crit-row select,.crit-row input{font-size:16px;min-height:42px}
  .admin-head .sub{display:none}
  .tabs{gap:15px}
  .tabs button{font-size:13px}
}

.admin-page .admin-metrics{grid-template-columns:1fr 1fr 1.3fr 1.3fr;gap:var(--gap);padding:0;border:0;background:none}
.admin-page .am-card{position:relative;justify-content:center;gap:6px;padding:18px 21px;border:0;background:white;border-radius:var(--r);text-align:left;align-items:flex-start;white-space:normal;overflow-wrap:anywhere}
.admin-page .am-card strong{font-size:14px;font-weight:555}
.admin-page .am-card b{font-size:29px;font-weight:665;letter-spacing:-.03em;overflow-wrap:anywhere;max-width:100%}
.admin-page .am-card b.text{font-size:20px}
.am-card .go-icon{position:absolute;right:19px;top:19px}
.admin-page .am-card.tune{background:var(--navy);color:white}
.am-card.tune small{color:#c7d9f7}
.am-card.tune svg{color:#9fc3ff}
.admin-page .am-card.tune:hover{background:#254475;color:white}
.admin-page button.am-card:not(.tune):enabled:hover{background:var(--raised)}
.admin-page .am-card.active{background:var(--accent-soft);color:var(--link)}
.admin-page .am-card.active:enabled:hover{background:var(--accent-soft)}
.admin-page .am-card.active small{color:var(--navy)}
.admin-page .tabs{gap:7px;border:0;overflow:visible;flex-wrap:wrap}
.admin-page .tabs button{padding:8px 16px;border-radius:999px;border:1px solid var(--line);background:white;color:var(--ink)}
.admin-page .tabs button.on{background:var(--ink);color:white;border-color:var(--ink)}
.admin-page .tabs i{background:var(--signal)}
.tpl-card .actions button,.admin-page .templates-search :is(input,select){border-radius:999px}
.admin-page .chip{grid-template-columns:42px minmax(0,1fr) auto 85px;padding-block:13px;font-size:14px}
.chip .meter{display:block;min-width:0;height:7px;background:var(--line);border-radius:10px;overflow:hidden}
.chip .meter i{display:block;height:100%;border-radius:10px;background:var(--signal)}
.chip .meter.bonus i{background:#2f7965}
.admin-page .tpl-title h3{font-size:17px;font-weight:635}
.admin-page .chips{margin-top:5px;border-radius:14px}
@media(max-width:1160px){
  .admin-page .am-card{padding:16px}
  .admin-page .am-card b.text{font-size:18px}
  .admin-page .am-card b{font-size:25px}
  .am-card .go-icon{right:13px;top:15px}
}
@media(max-width:839px){
  .admin-page .admin-metrics{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
  .admin-page .am-card{padding:13px 16px;gap:3px}
}
@media(max-width:700px){
  .admin-page .chip{grid-template-columns:34px minmax(0,1fr);gap:7px}
  .chip .meter{grid-column:2;width:100%}
  .admin-page .am-card strong{font-size:13px}
  .admin-page .am-card b.text{font-size:16px}
  .admin-page .am-card .go-icon{width:15px;top:13px}
  .admin-page .tabs{gap:5px;display:grid;grid-template-columns:.9fr 1.21fr .9fr}
  .admin-page .tabs button{padding:7px 3px;font-size:12px;gap:3px}
  .admin-page .chip small{grid-column:2}
}
@media(max-width:370px){
  .admin-page .am-card{padding:12px}
  .tpl-card .actions{gap:5px}
  .tpl-card .actions button{padding:7px 9px}
  .tpl-card .actions button svg{display:none}
}
@media(prefers-reduced-motion:no-preference){
  .admin-page .am-card:enabled:hover{transform:translateY(-2px)}
  .admin-page .chip .meter i{transform-origin:left;animation:weights-in .4s var(--ease)}
  .admin-page .tpl-card{animation:show-panel .23s var(--ease)}
  @keyframes weights-in{from{transform:scaleX(.12)}}
}
</style>
