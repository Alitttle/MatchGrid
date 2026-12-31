<script setup lang="ts">
import {computed,nextTick,reactive,ref} from 'vue'
import {ArrowRight, GitCompare, Plus} from 'lucide-vue-next'
import {api,type Row} from '../api'
import {fmt} from '../store'
const emit=defineEmits<{updated:[value:Row[]]}>()
const props=defineProps<{prompts:Row[]}>()
const list=ref(props.prompts.map(p=>({...p})))
const active=computed<Row>(()=>list.value.find(p=>p.active)!)
const selected=ref<Row>(active.value)
const review=ref(''),pending=ref(false),notice=ref(''),err=ref('')
const draft=reactive({body:selected.value.body as string,note:'',model:selected.value.model||''})
const changed=computed(()=>!!(draft.body!==selected.value.body||draft.note||draft.model!==(selected.value.model||'')))
const modified=computed(()=>!!(changed.value||review.value))
const form=ref<HTMLElement>(), info=ref<HTMLElement>()
const emphasize=ref(true)
const diff=computed(()=>{
  // 按 Unicode 字符处理共用首尾，不在成对的代理字符中间拆开文本。
  const a=[...String(active.value.body)],b=[...String(selected.value.body)]
  let head=0,tail=0
  while(head<Math.min(a.length,b.length)&&a[head]===b[head])head++
  while(tail<Math.min(a.length,b.length)-head&&a[a.length-tail-1]===b[b.length-tail-1])tail++
  return {same:a.length===b.length&&head===a.length,head:a.slice(0,head).join(''),
    from:a.slice(head,a.length-tail).join(''),to:b.slice(head,b.length-tail).join(''),
    tail:a.slice(a.length-tail).join('')}
})
defineExpose({modified,pending})
function setVersion(p:Row){
  selected.value=p
  draft.body=p.body
  draft.note=''
  draft.model=p.model||''
  review.value=''
  err.value=notice.value=''
}
function choose(p:Row){
  if (pending.value||p.version===selected.value.version)return
  if (modified.value&&!confirm('切换版本会清空当前未保存的编辑和回归依据。确定继续吗？'))return
  setVersion(p)
}
function edit(){
  form.value?.scrollIntoView({block:'start'})
  form.value?.querySelector('input')?.focus({preventScroll:true})
}
async function save(){
  if(pending.value||review.value&&!confirm('新建版本后将清空当前未提交的回归依据，确定继续吗？'))return
  pending.value=true
  err.value=notice.value=''
  try{
    const {prompt}=await api('/platform/prompts',draft)
    list.value.unshift(prompt)
    emit('updated',list.value)
    setVersion(prompt)
    notice.value='已保存新版本 V'+prompt.version+'。当前仍使用 V'+active.value.version+'。'
    await nextTick()
    info.value?.scrollIntoView({block:'start'})
  }catch(e:any){err.value=e.message}
  finally{pending.value=false}
}
async function activate(){
  const p=selected.value
  if(pending.value||!review.value.trim()||p.active||changed.value)return
  if(!confirm('已核对 OpenJudge 回归报告并确认通过？将从 V'+active.value.version+' 切换到 V'+p.version+'，仅影响新任务。'))return
  pending.value=true
  err.value=notice.value=''
  try{
    const {prompt}=await api('/platform/prompts/'+p.version+'/activate',
       {confirmed:true,current:active.value.version,review:review.value})
    active.value.active=0
    Object.assign(p,prompt)
    emit('updated',list.value)
    setVersion(p)
    notice.value='当前启用 V'+p.version
    await nextTick()
    info.value?.scrollIntoView({block:'start'})
  }catch(e:any){err.value=e.message}
  finally{pending.value=false}
}
</script>
<template>
<div class="stack prompts">
  <section ref="info" class="card stack">
    <div class="line">
      <h3><GitCompare :size="17"/>当前启用 V{{active.version}}</h3>
      <button class="primary" :disabled="pending" @click="edit"><Plus :size="14"/>基于所选版本新建</button>
    </div>
    <p v-if="notice" role="status" class="notice good">{{notice}}</p>
    <div class="versions">
      <button v-for="p in list" :key="p.version" :title="p.note" :disabled="pending" :aria-pressed="selected.version===p.version" @click="choose(p)">
        V{{p.version}}<i v-if="p.active"/> <span class="ellipsis">{{p.note}}</span>
      </button>
    </div>
    <div v-if="!selected.active" class="line diff-options">
      <small v-if="diff.same">两个版本的正文相同。</small>
      <label v-else class="check"><input type="checkbox" v-model="emphasize">突出首处到末处改动之间的正文</label>
      <small v-if="selected.model!==active.model">模型从 {{active.model||'系统模型'}} 变为 {{selected.model||'系统模型'}}</small>
    </div>
    <div class="compare" :class="{single:selected.active}">
      <div v-for="p in selected.active?[active]:[active,selected]" :key="p.version">
        <b>{{p.active?'正在使用':'所选版本'}} V{{p.version}} · {{p.model||'系统模型'}}</b>
        <pre tabindex="0" :aria-label="'V'+p.version+' 正文'"><template v-if="emphasize&&!selected.active&&!diff.same">{{diff.head}}<mark>{{p.active?diff.from:diff.to}}</mark>{{diff.tail}}</template><template v-else>{{p.body}}</template></pre>
        <p class="sub">{{p.note}}</p>
        <small>{{p.author}} · {{fmt(p.created_at)}}</small>
      </div>
    </div>
    <small v-if="selected.review">最近回归依据　{{selected.review}}</small>
    <template v-if="!selected.active">
      <p class="sub">启用与回滚前都要确认 OpenJudge 回归通过。进行中的分析继续使用原版本。</p>
      <form @submit.prevent="activate" class="activate">
        <label>已通过的 OpenJudge 回归报告编号或路径<input v-model="review" maxlength="300" required :disabled="pending"></label>
        <button class="primary" :disabled="pending||!review.trim()||changed">{{selected.version<active.version?'回滚':'启用'}} V{{selected.version}}<ArrowRight :size="14"/></button>
      </form>
      <small v-if="changed" class="late">下方新版本正在编辑。请先保存或撤销修改，再切换启用版本。</small>
      <p v-if="err&&review&&!changed" role="alert" class="error">{{err}}</p>
    </template>
  </section>
  <form ref="form" class="card stack" :inert="pending" @submit.prevent="save">
    <div class="line"><h3>基于 V{{selected.version}} 新建</h3><small>保存后需要单独启用</small></div>
    <div class="grid">
      <label>模型名称 *<input v-model.trim="draft.model" maxlength="100" required placeholder="填写已获准接入的模型名称"></label>
      <label>变更说明 *<input v-model.trim="draft.note" maxlength="300" required placeholder="概括本次调整"></label>
    </div>
    <label>系统提示词 *<textarea v-model="draft.body" rows="7" required maxlength="6000"/></label>
    <p v-if="err&&(!review||changed)" role="alert" class="error">{{err}}</p>
    <div class="line">
      <div class="actions">
        <button class="primary" :disabled="pending">保存新版本</button>
        <button v-if="changed" type="button" @click="draft.body=selected.body;draft.model=selected.model||'';draft.note='';err=''">撤销修改</button>
      </div>
      <small>{{draft.body.length}} / 6000</small>
    </div>
  </form>
</div>
</template>
<style scoped>
form,section{scroll-margin-top:10px}
h3{display:flex;align-items:center;gap:8px}
.versions{display:flex;flex-wrap:wrap;gap:8px}
.versions button{max-width:min(280px,100%);gap:7px}
.versions button[aria-pressed=true]{color:var(--link);border-color:var(--link);background:var(--soft)}
.versions i{background:var(--good);height:6px;width:6px;border-radius:50%}
.compare,.activate{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:var(--gap)}
.compare.single{grid-template-columns:minmax(0,1fr)}
pre{margin:10px 0;padding:14px 16px;max-height:260px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;border-radius:var(--r);background:var(--raised);font:inherit;line-height:1.8;font-size:13px}
.sub{font-size:13px}
.activate{grid-template-columns:minmax(0,1fr) auto;align-items:end}
.activate button{height:40px}
@media(max-width:720px){.compare,.activate{grid-template-columns:minmax(0,1fr)}}
.compare>div{background:var(--raised);border-radius:16px;padding:18px 19px}
.compare>div:first-child{background:var(--navy);color:white}
.compare>div:first-child :is(small,.sub){color:#d1def3}
.compare pre{background:transparent;padding:0 5px 0 0;border-radius:0;scrollbar-width:thin}
.compare mark{color:#111;background:#bad5ff}
.compare mark:empty{display:inline-block;border-left:3px solid var(--signal);height:1em;vertical-align:-.1em}
.versions button{border-radius:999px;font-size:13px}
.versions button[aria-pressed=true]{border-color:transparent;background:var(--signal);color:white}
.versions [aria-pressed=true] i{background:var(--ink)}
.diff-options{font-size:13px}
.prompts .notice.good{background:#e8f5ec;color:var(--good)}
@media(prefers-reduced-motion:no-preference){
  .compare>div{animation:show-panel .28s var(--ease)}
}
</style>
