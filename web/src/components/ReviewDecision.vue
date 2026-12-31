<script setup lang="ts">
import ConflictLink from './ConflictLink.vue'
import {computed, nextTick, reactive, ref, watch} from 'vue'
import {ArrowRight, Check} from 'lucide-vue-next'
import {act,busy,clear,error,fields,me,role} from '../store'
import type {Row} from '../api'
import ReasonDialog from './ReasonDialog.vue'

const props=defineProps<{a:Row,round:Row,blocked:boolean}>()
const emit=defineEmits<{dirty:[value:boolean], materials:[], refresh:[action:string,payload:Row]}>()
const root=ref<HTMLElement>()
const f=reactive({opinion:'',reason:'',gaps:'',disputed:false,dispute:'',slot:''})
const decision=ref(''), reasonChoice=ref(''), reasonEdited=ref(false)
const correction=computed(()=>props.round.corrections.find((c:Row)=>c.status==='pending'))
const specialist=computed(()=>props.round.status==='pending_specialist')
const needsManager=computed(()=>props.round.standard.priority!==0||!!correction.value||f.disputed)
const gapRequired=computed(()=>!!(props.round.analysis?.gaps||props.round.manual?.gaps))
const ready=computed(()=>!!(props.round.manual||props.round.analysis?.status==='success'))
const ownHold=computed(()=>props.round.decisions.at(-1)?.action==='hold')
const heading=computed(()=>props.round.status==='need_supplement'?'补充材料':
  role.value==='selector'?'部门选择':role.value==='manager'?correction.value?'复核分数修正':'复核推荐':'专员核验')
const sendLabel=computed(()=>role.value==='specialist'?(needsManager.value?'选送招聘经理':'直推用人部门'):
  role.value==='manager'?'选送用人部门':'选择面试')
const rejection=computed(()=>role.value==='specialist'?'不选送':role.value==='manager'?'不同意':'不选择')
const lastReturn=computed(()=>props.round.status==='need_supplement'?props.round.decisions.at(-1):null)
const changed=computed(()=>Boolean(Object.values(f).some(Boolean)||decision.value||reasonEdited.value))
watch(changed,value=>emit('dirty',value),{flush:'sync'})
function reuse() {
  const m=props.round.manual
  if (!m) return
  if(!f.reason) f.reason=m.opinion||''
  if(!f.gaps) f.gaps=m.gaps||''
}
async function decide(choice:string) {
  clear()
  if ((choice==='reject'&&role.value!=='manager')||(choice==='return'&&role.value==='manager')) {
    reasonChoice.value=choice
    return
  }
  if (choice==='reject'&&!confirm('确认停止 '+props.a.name+' 的本轮推进？处理意见将保留。')) return
  const saved=await act('decide',{...f,choice})
  if(!saved){
    await nextTick()
    root.value?.querySelector<HTMLElement>('label:has(em:not(:empty)) input')?.focus()
  }
}
function resolve(choice:string) {
  if (!decision.value.trim()) {
    fields.value.opinion='请填写复核理由'
    root.value?.querySelector('input')?.focus()
    return
  }
  emit('refresh','resolve',{correction_id:correction.value.id,choice,opinion:decision.value})
}
</script>
<template>
<section id="decision" ref="root" tabindex="-1" class="card stack commands" :aria-busy="busy">
  <div class="line"><h3>{{heading}}</h3><small v-if="busy" role="status">正在更新记录…</small></div>
  <div v-if="blocked" class="notice warn" role="status">
    核验材料还未保存。可以继续填写意见，保存或放弃材料后再提交。
    <button class="link" @click="emit('materials')">继续填写材料</button>
  </div>
  <div v-if="error&&!reasonChoice&&!blocked" class="error" role="alert">{{error}}<ConflictLink/></div>
  <template v-if="round.status==='pending_manager'&&correction">
    <p class="inset"><b>{{correction.author}} 建议调整至 {{correction.proposed}} 分</b><br>{{correction.reason}}</p>
    <p v-if="correction.author_id===me?.id">请由另一名获授权的招聘经理复核这条修正。</p>
    <template v-else>
      <label>修正复核理由 *<input v-model="decision" placeholder="说明采纳或拒绝的依据"><em>{{fields.opinion}}</em></label>
      <div class="actions">
        <button :disabled="busy||blocked" @click="resolve('rejected')">拒绝修正</button>
        <button class="primary" :disabled="busy||blocked" @click="resolve('adopted')">采纳修正</button>
      </div>
      <small>复核完成后，再决定是否选送用人部门。</small>
    </template>
  </template>
  <template v-else>
    <div v-if="lastReturn" class="inset"><b>{{lastReturn.name}} · {{ownHold?'待补内容':'退回意见'}}</b><p>{{lastReturn.opinion}}</p></div>
    <p v-if="specialist&&!ready&&!blocked" class="notice">请先完成分析或人工核验，再决定是否推荐。资料不全时可先标记待补充。</p>
    <label>{{round.status==='need_supplement'?'补充说明 *':role==='selector'?'选择意见（要求补充时必填）':'核验意见 *'}}
      <input v-model="f.opinion" :placeholder="lastReturn?'说明已核实或补充的内容':'填写意见或待确认的问题'"><em>{{fields.opinion}}</em>
    </label>
    <template v-if="specialist">
      <template v-if="ready">
        <button v-if="round.manual&&(!f.reason||!f.gaps)" class="link" @click="reuse">沿用人工核验中的理由和差距</button>
        <label>推荐理由 *<input v-model="f.reason" placeholder="填写与岗位要求相关的事实"><em>{{fields.reason}}</em></label>
        <label>差距{{gapRequired?' *':'（选填）'}}<input v-model="f.gaps" placeholder="仍需核实的经历或能力"><em>{{fields.gaps}}</em></label>
        <label class="check"><input type="checkbox" v-model="f.disputed" @change="f.dispute=''">{{round.standard.priority===0&&!correction?'存在争议，送经理核验':'有争议需要说明'}}</label>
        <label v-if="f.disputed">争议说明 *<input v-model="f.dispute"><em>{{fields.dispute}}</em></label>
        <small>{{needsManager? (f.disputed?'存在争议':correction?'有待复核的改分申请':round.standard.priority?'重点岗位':'历史岗位')+'，本次需经理复核。':'普通岗位，本次可直接推荐给用人部门。'}}</small>
      </template>
      <button class="hold" :disabled="busy||blocked||round.analysis?.status==='running'" @click="act('hold',{opinion:f.opinion})">信息不足，待补充</button>
    </template>
    <label v-if="role==='selector'">可面试时段（选填）<input v-model="f.slot" placeholder="例如周三下午或周五上午"></label>
    <button v-if="round.status==='need_supplement'" class="primary" :disabled="busy||blocked" @click="act('supplement',{opinion:f.opinion})">{{ownHold?'补充后重新核验':'补充并重新提交经理'}}</button>
    <template v-else>
      <div class="actions decisions">
        <button class="danger" :disabled="busy||blocked||round.analysis?.status==='running'" @click="decide('reject')">{{rejection}}</button>
        <button v-if="role!=='specialist'" :disabled="busy||blocked" @click="decide('return')">{{role==='manager'?'退回补充':'要求补充'}}</button>
        <button class="primary" :disabled="busy||blocked||!ready||round.file.unavailable" @click="decide('approve')">{{sendLabel}}<component :is="role==='selector'?Check:ArrowRight" :size="14"/></button>
      </div>
      <small v-if="round.file.unavailable">原件已过期或被删除，请联系专员核对可用版本。</small>
    </template>
  </template>
  <ReasonDialog :candidate="a" v-if="reasonChoice" :standard="round.standard" :title="role==='manager'?'退回补充':rejection"
    :initial="f.opinion" @dirty="reasonEdited=$event" @close="reasonChoice='';clear()" @submit="v=>act('decide',{...f,...v,choice:reasonChoice,opinion:v.note})"/>
</section>
</template>
<style scoped>
.commands{gap:13px;position:sticky;top:18px;scroll-margin-top:80px}
.commands .notice .link{display:flex;color:inherit;text-decoration:underline}
@media(min-width:960px){.commands:has(.notice):has(.check){position:static}}
.commands .inset p{margin-top:5px}
.hold{color:var(--sub);border-color:var(--line)}
.actions button{padding-inline:10px}
.decisions{padding-top:12px;border-top:1px solid var(--rule)}
.decisions .primary{flex:1 1 auto}
.decisions button:not(.primary){border:0;padding-inline:4px;font-size:13px}
@media(max-width:1049px){.commands{top:68px}}
@media(max-width:959px),(max-height:745px){.commands{position:static}}
</style>
