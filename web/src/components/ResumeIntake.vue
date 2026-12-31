<script setup lang="ts">
import ConflictLink from './ConflictLink.vue'
import {computed, nextTick, onMounted, ref, shallowRef} from 'vue'
import {ArrowRight, Check, CloudUpload, FileText, LoaderCircle, PencilLine, TriangleAlert, X} from 'lucide-vue-next'
import {api, type Row} from '../api'
import {board, busy, canLeave, clear, dirty, error, go, load, me, message, send} from '../store'

const props = defineProps<{job?:Row}>()
const emit = defineEmits(['close'])
const dialog = ref<HTMLDialogElement>()
const input = ref<HTMLInputElement>()
const jobs = computed(() => board.value.jobs.filter(j=>j.status==='recruiting' && j.active_standard_id))
const jobId = ref(props.job?.id || (jobs.value.length===1 ? jobs.value[0].id : ''))
const job = computed(() => props.job || jobs.value.find(j=>j.id===jobId.value))
const file = shallowRef<File>(), hovering = ref(false), target = ref(''), pending = ref<Row>()
const name = ref(''), source = ref(''), phone = ref(''), email = ref(''), warning = ref('')
const suggestion = computed(() => {
  const stem=file.value?.name.replace(/\.pdf$/i,'').replace(/^(个人简历|简历|应聘)[\s_-]*/,'') || ''
  const head=stem.split(/[\s_\-（(]/)[0]
  return /^[\u4E00-\u9FFF]{2,4}$/.test(head) && !/简历|工程|技术|应聘/.test(head) ? head : ''
})
const identicalOnly=computed(()=>pending.value&&!pending.value.matches.length&&pending.value.history.some((r:Row)=>r.kind==='同一份文件'))
const limit = computed(() => Number((board.value.limit/1048576).toFixed(2))+' MB')
// 同岗位文件只保留在本页。每次仍向服务器提交一份，查重和版本选择不互相沿用。
type Completed = {name:string,status:string,id?:string,attention?:boolean}
const remaining = shallowRef<File[]>([])
const completed = ref<Completed[]>([])
const reuseSource=ref(false), total=ref(0)
const batch=computed(()=>total.value>1)
const finished=computed(()=>batch.value&&completed.value.length===total.value)
const saved=computed(()=>completed.value.filter(x=>x.id).length)
const originalDirty = dirty.value
onMounted(() => { clear();dialog.value?.showModal() })

function issue(f:File){
  return !/\.pdf$/i.test(f.name)?'仅支持 PDF 格式，请更换文件。'
    : !f.size?'文件为空，请重新选择。'
    : f.size>board.value.limit?'文件超过 '+limit.value+'，请压缩后再上传。':''
}
function resetPerson(){
  name.value=phone.value=email.value=target.value=''
  pending.value=undefined
}
function pick(files:FileList|null) {
  hovering.value=false
  if (!files?.length || pending.value || busy.value) return
  const list=Array.from(files)
  if (input.value) input.value.value=''
  if(batch.value&&list.length>1){
    warning.value='当前已有多份文件，请只选择一份来替换当前原件。'
    return
  }
  if(file.value&&(name.value||phone.value||email.value)){
    if(!confirm('更换原件会清空本份简历的姓名、手机和邮箱，继续吗？'))return
    resetPerson()
  }
  clear()
  if(!batch.value){
    total.value=list.length
    remaining.value=list.slice(1)
  }
  file.value=list[0]
  warning.value=issue(file.value)
  dirty.value=true
}
async function focusStep(id:string){
  await nextTick()
  dialog.value?.scrollTo(0,0)
  dialog.value?.querySelector<HTMLElement>(id)?.focus({preventScroll:true})
}
async function advance(entry:Completed){
  completed.value.push(entry)
  resetPerson()
  if(!reuseSource.value)source.value=''
  file.value=remaining.value[0]
  remaining.value=remaining.value.slice(1)
  warning.value=file.value?issue(file.value):''
  clear()
  dirty.value=finished.value?originalDirty:true
  if(finished.value&&saved.value)await load(location.pathname,true)
  await focusStep(finished.value?'#batch-summary':'#file-step')
}
async function skip(){
  if(busy.value||!batch.value||pending.value||!file.value)return
  if((name.value||phone.value||email.value)&&!confirm('跳过这份简历？填写的个人信息不会保存。'))return
  await advance({name:file.value.name,status:'已跳过'})
}
async function cancel(edit=false) {
  if (busy.value) return
  if(batch.value&&!edit&&!finished.value&&!confirm('结束上传？还有 '+(total.value-completed.value.length)+' 份未保存，已保存的记录不受影响。'))return
  if (pending.value) {
    if (!await send('/resume-intakes/'+pending.value.id+'/cancel',{},()=>{})) return
    pending.value=undefined
    target.value=''
    if (edit) {
      await nextTick()
      dialog.value?.querySelector<HTMLElement>('input[name=name]')?.focus()
      return
    }
  } else if (!batch.value&&!canLeave()) return
  dirty.value=originalDirty
  clear()
  emit('close')
  if(saved.value&&!finished.value){
    await load(location.pathname,true)
    message('已保存 '+saved.value+' 份，剩余文件未上传。')
  }
}
async function checkFile() {
  if(busy.value)return
  if(file.value&&issue(file.value)){warning.value=issue(file.value);return}
  if (!job.value || !file.value || !name.value.trim() || !source.value.trim()) {
    warning.value=!job.value?'请先选择招聘中的岗位。':!file.value?'请选择一份有效的 PDF 简历。':'请填写姓名和简历来源。'
    return
  }
  warning.value=''
  const body=new FormData()
  body.set('files',file.value)
  for (const [key,value] of Object.entries({name:name.value.trim(),source:source.value.trim(),
    phone:phone.value.trim(),email:email.value.trim(),rev:job.value.rev,standard_id:job.value.active_standard_id})) {
    body.set(key, String(value))
  }
  const checked=await send('/jobs/'+job.value.id+'/resume-intakes',body,async x=>{
    pending.value=x
    target.value=x.matches.length||identicalOnly.value?'':'new'
    await focusStep('#check-title')
  })
  if(!checked){
    await nextTick()
    dialog.value?.querySelector('.error')?.scrollIntoView({block:'nearest'})
  }
}
async function save(analyze=false) {
  if (!job.value || !pending.value || !target.value || busy.value) return
  await send('/resume-intakes/'+pending.value.id+'/confirm',{target:target.value,rev:job.value.rev},async x=>{
    let attention=false
    let status = target.value==='new'?'简历已保存':'已追加原件 V'+x.version
    if (analyze && target.value==='new') {
      try {
        await api('/applications/'+x.id+'/analyze',{rev:x.rev,round_id:x.round_id})
        status='简历已保存，已提交分析'
      } catch {
        attention=true
        status='简历已保存，未能启动分析。请在核验页重试。'
      }
    }
    if(!me.value)return
    if(batch.value){
      await advance({id:x.id,name:name.value.trim(),status,attention})
      return
    }
    dirty.value=false
    emit('close')
    await go('/applications/'+x.id,{},0,true)
    message(status)
  })
}
</script>
<template>
<dialog ref="dialog" aria-labelledby="upload-title" class="intake" @cancel.prevent="cancel()">
  <div class="stack">
    <div class="line dialog-bar">
      <h2 id="upload-title">{{finished?'本次上传记录':'上传简历'}}</h2>
      <button class="link" :disabled="busy" @click="cancel()"><X :size="15"/>{{finished?'关闭':batch?'结束上传':pending?'取消上传':'取消'}}</button>
    </div>
    <div v-if="batch&&!finished" class="batch-step">
      <div class="line">
        <b id="file-step" tabindex="-1">第 {{completed.length+1}} / {{total}} 份</b>
        <small>已保存 {{saved}} 份{{completed.length>saved?' · 已跳过 '+(completed.length-saved)+' 份':''}}</small>
        <button v-if="!pending" type="button" class="link" :disabled="busy" @click="skip">跳过这份</button>
      </div>
      <progress :value="completed.length+1" :max="total" aria-label="当前文件序号"/>
      <small v-if="completed.at(-1)?.id" role="status" :class="{late:completed.at(-1)?.attention}">上一份 · {{completed.at(-1)?.name}}　{{completed.at(-1)?.status}}</small>
      <small v-else-if="!completed.length">同一岗位逐份查重和确认。只有当前文件会发送至本系统。</small>
    </div>
    <template v-if="finished">
      <div><h3 id="batch-summary" tabindex="-1">保存 {{saved}} 份 · 跳过 {{total-saved}} 份</h3><p v-if="saved">{{job?.title}} · 标准 V{{job?.version}}</p></div>
      <ol class="summary">
        <li v-for="(x,i) in completed" :key="i" class="line">
          <div><b>{{x.name}}</b><small :class="{late:x.attention}">{{x.status}}</small></div>
          <button class="link" v-if="x.id" :disabled="busy" @click="go('/applications/'+x.id)" :aria-label="'查看'+x.name+'的核验记录'">查看<ArrowRight :size="14"/></button>
        </li>
      </ol>
      <div class="actions dialog-actions"><button class="primary" @click="cancel()">完成</button></div>
    </template>
    <template v-else-if="!jobs.length&&!job">
      <p>当前没有分配给你的招聘中岗位。招聘经理审核并分配岗位后，就可以上传简历。</p>
      <div class="actions"><button @click="emit('close');go('/jobs')">查看招聘需求</button></div>
    </template>
    <form v-else-if="!pending" class="stack" :inert="busy" :aria-busy="busy" @submit.prevent="checkFile" @input="dirty=true">
      <label v-if="!props.job&&!saved">应聘岗位 *
        <select v-model="jobId" required aria-label="应聘岗位">
          <option value="" disabled>选择招聘中的岗位</option>
          <option v-for="j in jobs" :key="j.id" :value="j.id">{{j.title}} · {{j.org}} · 标准 V{{j.version}}</option>
        </select>
      </label>
      <div v-else class="line"><b>{{job?.title}}</b><small>标准 V{{job?.version}}</small></div>
      <label class="drop" :class="{hovering,file:!!file}" @dragover.prevent="hovering=true" @dragleave.prevent="hovering=false" @drop.prevent="pick($event.dataTransfer?.files||null)">
        <input type="file" ref="input" name="files" accept=".pdf,application/pdf" :multiple="!batch" aria-label="简历原件" :disabled="busy" @change="pick(input?.files||null)">
        <FileText v-if="file" :size="26"/><CloudUpload v-else :size="26"/>
        <b>{{file?file.name:'选择或拖入简历原件'}}</b>
        <small>{{file?Math.ceil(file.size/1024)+' KB · 点击更换':'可多选同岗位 PDF，每份最大 '+limit}}</small>
      </label>
      <div class="grid basics">
        <div>
          <label>姓名 *<input v-model="name" name="name" required placeholder="候选人姓名" autocomplete="off"></label>
          <button type="button" class="link" v-if="!name&&suggestion" @click="name=suggestion" :aria-label="'填入文件名中的“'+suggestion+'”'">填入<span class="hint">文件名中的</span>“{{suggestion}}”</button>
        </div>
        <label>来源 *<input v-model="source" name="source" required list="channels" placeholder="选择或输入来源"></label>
        <datalist id="channels"><option v-for="s in ['内部推荐','招聘网站','校园招聘','现场招聘','猎头推荐']" :key="s">{{s}}</option></datalist>
      </div>
      <label v-if="batch&&remaining.length" class="check"><input type="checkbox" v-model="reuseSource">后续简历沿用这个来源</label>
      <div class="grid contacts">
        <label>手机号<input v-model="phone" type="tel" name="phone" autocomplete="off" placeholder="选填"></label>
        <label>邮箱<input v-model="email" type="email" name="email" autocomplete="off" placeholder="选填"></label>
      </div>
      <small>系统会尝试从简历识别联系方式，用于查重。手填内容优先。</small>
      <p v-if="warning||error" class="error" role="alert">{{warning||error}}<ConflictLink v-if="!warning" :job-id="job?.id"/></p>
      <div class="actions dialog-actions">
        <button class="primary" :disabled="busy"><LoaderCircle v-if="busy" class="spin" :size="16"/>{{busy?'正在检查…':'检查文件与重复记录'}}</button>
      </div>
    </form>
    <template v-else>
      <div class="line"><h3 id="check-title" tabindex="-1">重复记录核对</h3><button class="link" :disabled="busy" @click="cancel(true)"><PencilLine :size="14"/>修改并重新检查</button></div>
      <div class="inset"><b>{{name}} · {{job?.title}}</b><p>{{file?.name}}</p><small>标准 V{{job?.version}} · {{source}}</small></div>
      <p v-if="pending.contact_warning" class="notice warn">联系方式有歧义，请核对原件。优先使用手填值，无法确定的字段不参与比对。</p>
      <p v-if="pending.restricted" class="notice warn"><TriangleAlert :size="16"/> 存在历史记录，当前身份无权查看详情。</p>
      <div v-for="(h,i) in pending.history" :key="i" class="notice warn">
        <b>{{h.kind}}</b> · {{h.name}} · {{h.job}}<br>{{h.stage}} · {{h.result}}
      </div>
      <p v-if="!pending.history.length&&!pending.restricted" class="notice good"><Check :size="16"/> 未发现相同联系方式或文件，确认后将创建独立应聘。</p>
      <small v-else-if="pending.history.length">只有同一岗位且手机号或邮箱匹配，才能追加版本。可修改信息后重新检查，系统不会自动合并或淘汰。</small>
      <small v-else>当前仅可另存为独立应聘。系统不会自动合并或淘汰。</small>
      <label class="check" v-if="identicalOnly">
        <input type="checkbox" v-model="target" true-value="new" false-value="" :disabled="busy">已核对相同文件，仍要另存独立应聘
      </label>
      <p v-if="!pending.has_text" class="notice warn">原件没有可用文字，分析失败后可转人工核验。</p>
      <template v-if="pending.matches.length">
        <label v-for="x in pending.matches" :key="x.id" class="check"><input v-model="target" :disabled="busy" type="radio" :value="x.id">追加新版本 · {{x.name}} · {{x.id.slice(-6)}}</label>
        <label class="check"><input v-model="target" :disabled="busy" type="radio" value="new">另存独立应聘</label>
        <small v-if="target&&target!=='new'">将保留历史原件。仅待专员核验或未推进的记录会开启新一轮核验。</small>
        <small v-if="!target">请选择追加版本或另存，再确认保存。</small>
      </template>
      <p v-if="error" class="error" role="alert">{{error}}<ConflictLink :job-id="job?.id"/></p>
      <div class="actions dialog-actions">
        <button v-if="target==='new'&&pending.has_text" :disabled="busy" @click="save(true)">保存并开始分析</button>
        <button :disabled="busy||!target" class="primary" @click="save()">{{busy?'保存中…':'确认保存'}}</button>
      </div>
    </template>
  </div>
</dialog>
</template>
<style scoped>
.intake{width:min(560px,95vw)}
.drop{position:relative;justify-items:center;text-align:center;gap:6px;cursor:pointer;background:var(--raised);padding:22px 12px;border:1px dashed #acb6c4;border-radius:var(--r)}
.drop input{position:absolute;inset:0;opacity:0;cursor:pointer;height:100%}
.drop:is(:focus-within,:hover,.hovering){border-color:var(--brand);outline:2px solid var(--soft);background:var(--soft)}
.drop.file{border-style:solid}
.drop svg{color:var(--link)}
.intake .grid{align-items:start}
.basics .link{display:inline;min-height:31px}
.basics>div{min-width:0}
.intake :is(.drop,.summary,.inset,.batch-step){overflow-wrap:anywhere}
.batch-step{display:grid;gap:7px}
.batch-step progress{height:6px;width:100%}
.summary{list-style:none;padding:0;margin:0}
.summary li{padding:12px 0;border-top:1px solid var(--rule);flex-wrap:nowrap}
.summary li div{min-width:0}
.summary button{flex:none}
.summary small{display:block;margin-top:4px}
.drop b{max-width:100%}
@media(max-width:639px){
  .intake>.stack{gap:10px}
  .intake .dialog-bar{padding-block:9px}
  .intake .grid{grid-template-columns:1fr;gap:8px}
  .intake label:not(.check){gap:4px}
  .intake .batch-step{gap:4px}
  .intake progress{margin:4px 0}
  .intake .dialog-actions{position:static;padding:12px 0 6px}
  .intake .drop{padding:10px}
  .intake .actions{gap:6px;justify-content:stretch}
  .intake .actions button{flex:auto;padding:6px}
  .intake .hint{display:none}
  .intake form{gap:10px}
  .intake .basics .link{min-height:40px}
  .intake .basics .link::before{content:'建议';font-weight:400;color:var(--sub);margin-right:3px}
}
@media(min-width:360px) and (max-width:879px){
  .intake .basics{grid-template-columns:minmax(0,.9fr) minmax(0,1.1fr)}
}
@media(min-width:520px) and (max-width:879px){
  .intake .contacts{grid-template-columns:repeat(2,minmax(0,1fr))}
}
</style>
