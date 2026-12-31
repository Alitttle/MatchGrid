<script setup lang="ts">
import ConflictLink from './components/ConflictLink.vue'
import {computed, ref} from 'vue'
import {ArrowRight, Check, CloudUpload, FilePenLine, UsersRound} from 'lucide-vue-next'
import {tab,item,role,jobAction,go,fmt,dirty,busy,board,error,fields,statusClass,clear} from './store'
import type {Row} from './api'
import ReasonReport from './components/ReasonReport.vue'
import ReturnBar from './components/ReturnBar.vue'
import ResumeIntake from './components/ResumeIntake.vue'
import Standard from './Standard.vue'
import History from './History.vue'
import JobForm from './JobForm.vue'

const j=computed(()=>item.value!)
const form=ref(false),upload=ref(false),content=ref(''),ids=ref<string[]>([])
const returned=computed(()=>j.value.standards[0].return_note)
const assigned=computed(()=>j.value.assigned.join('、')||'待分配')
const assigning=computed(()=>j.value.todo&&j.value.status==='pending_assign')
const applicants=computed(()=>board.value.applications.filter(x=>x.job_id===j.value.id))
const canRevise=computed(()=>j.value.mine&&['clarifying','pending_dept','pending_spec','recruiting'].includes(j.value.status))
const units=computed(()=>j.value.headcount?Math.max(j.value.headcount-j.value.hired,0):null)
const tabs=computed(()=>['标准与条件','澄清记录','版本历史','操作历史',...(role.value!=='dept'||j.value.mine?['退回原因汇总']:[])])
const instruction=computed(()=>{
  if (returned.value) return '请根据经理意见修改岗位标准，再提交审核。'
  if (j.value.next) return '下一步由'+j.value.next+'处理'
  if (j.value.status==='closed') return '招聘已结束，仅可查阅历史。'
  if (j.value.status==='draft') return '草稿仅你可见，提交后由招聘经理审核。'
  return '岗位标准已生效，负责专员可上传简历。'
})
function closeJob() {
  if (confirm('确定结束“'+j.value.title+'”招聘？结束后仅可查看历史。')) jobAction('close',{confirmed:true})
}
function submit(action:string) {
  clear()
  if (action==='assign'&&!ids.value.length) {
    fields.value.ids='请至少选择一位招聘专员。'
    return
  }
  if (action==='send_back'&&!content.value.trim()) {
    fields.value.content='请写明需要用人部门修改的内容。'
    document.getElementById('return-note')?.focus()
    return
  }
  return jobAction(action,action==='assign'?{ids:ids.value}:{content:content.value})
}
</script>
<template>
<ReturnBar/>
<div class="line detail-heading">
  <div>
    <h1 tabindex="-1">{{j.title||'未命名草稿'}} <span class="badge" :class="statusClass(j.label)">{{j.label}}</span></h1>
    <p class="sub">{{j.org}} · {{j.owner}} 提出 · 负责专员 {{assigned}}</p>
  </div>
  <div class="actions">
    <button v-if="j.mine&&j.status==='draft'" class="primary" @click="form=true"><FilePenLine :size="16"/>编辑草稿</button>
    <button v-else-if="canRevise" :class="{primary:returned}" @click="form=true"><FilePenLine :size="16"/>{{returned?'修改后重提':'修订标准'}}</button>
    <button v-if="role==='specialist'&&j.status==='recruiting'" class="primary" @click="upload=true"><CloudUpload :size="16"/>上传简历</button>
  </div>
</div>
<div class="notice warn" v-if="returned">经理退回原因 · {{returned}}</div>
<div class="split job-layout">
  <section class="card stack job-info">
    <nav class="tabs" aria-label="岗位资料">
      <button v-for="(t,i) in tabs" :key="t" :class="{on:tab===i}" :aria-pressed="tab===i" @click="tab=i">{{t}}</button>
    </nav>
    <Standard v-if="tab===0" :s="j.standards[0]" :previous="j.standards[1]"/>
    <template v-else-if="tab===1">
      <p v-if="!j.exchanges.length" class="sub">暂无澄清记录。</p>
      <div class="timeline"><div v-for="e in j.exchanges" :key="e.id"><b>{{e.name}}</b>　<small>V{{e.version}} · {{fmt(e.created_at)}}</small><p>{{e.content}}</p></div></div>
    </template>
    <template v-else-if="tab===2"><Standard v-for="(s,i) in j.standards" :key="s.id" :s="s" :previous="j.standards[Number(i)+1]"/></template>
    <ReasonReport v-else-if="tab===4" :job="j"/>
    <History v-else :events="j.history"/>
  </section>
  <aside class="stack">
    <section class="card stack handling" v-if="j.todo&&!returned" @input="dirty=true">
      <h3>{{assigning?'审核与分配':'确认岗位标准'}}</h3>
      <p class="error" role="alert" v-if="error">{{error}}<ConflictLink/></p>
      <template v-if="assigning">
        <p class="sub">选择负责专员，可多选。通过后 V{{j.version}} 生效。</p>
        <div class="people">
          <label v-for="x in j.eligible" :key="x.id" class="check" :class="{picked:ids.includes(x.id)}">
            <input type="checkbox" :value="x.id" v-model="ids" @change="fields.ids=''">{{x.name}}
          </label>
        </div>
        <small v-if="!j.eligible.length" class="late">本部门暂无可用专员，请联系管理员分配权限。</small>
        <em v-if="fields.ids" role="alert">{{fields.ids}}</em>
        <button class="primary" :disabled="busy||!j.eligible.length" @click="submit('assign')"><Check :size="16"/>审核通过并分配</button>
        <div class="return-block stack">
          <label for="return-note">退回原因（退回时必填）</label>
          <textarea id="return-note" v-model="content" rows="2" placeholder="说明需要补充或调整的要求" @input="fields.content=''"/>
          <em v-if="fields.content" role="alert">{{fields.content}}</em>
          <button :disabled="busy" @click="submit('send_back')">退回用人部门修改</button>
        </div>
      </template>
      <template v-else>
        <p v-if="j.exchanges.length" class="inset">{{j.exchanges.at(-1).name}} · {{j.exchanges.at(-1).content}}</p>
        <label>澄清或退回说明<textarea v-model="content" placeholder="填写问题、回复或退回原因"/></label>
        <div class="actions" v-if="j.status==='clarifying'"><button @click="submit('ask')">追问</button><button class="primary" @click="submit('request_confirm')">请求确认</button></div>
        <div class="actions" v-else>
          <button v-if="j.mine" @click="submit('reply')">回复</button><button v-else @click="submit('return')">退回</button>
          <button class="primary" @click="jobAction('confirm')">{{j.mine?'确认标准':'确认生效'}} V{{j.version}}</button>
        </div>
      </template>
    </section>
    <section class="card stack">
      <div class="line"><h3>招聘进度</h3><small v-if="units!==null">{{units?'还需 '+units+' 人':'已招满'}}</small></div>
      <div><b>到岗 {{j.hired}} / {{j.headcount||'—'}} 人</b>
        <progress v-if="j.headcount" :value="j.hired" :max="j.headcount" aria-label="到岗进度"/>
      </div>
      <p class="sub">{{instruction}}</p>
      <template v-if="role!=='dept'&&j.active_standard_id">
        <div class="line"><small><UsersRound :size="14"/> 可见应聘 {{applicants.length}} 份</small>
          <button class="link" @click="go('/applications',{job:j.id})">查看岗位候选人<ArrowRight :size="14"/></button>
        </div>
        <button class="my-work" v-if="applicants.some(x=>x.todo)" @click="go('/tasks',{job:j.id})">
          处理本岗位待办（{{applicants.filter(x=>x.todo).length}}）
        </button>
      </template>
      <template v-if="j.mine&&j.status==='recruiting'">
        <div v-if="j.work.length" class="stack followup">
          <b>在途事项</b>
          <div class="line" v-for="w in j.work" :key="w.label"><span>{{w.label}}</span><span>{{w.n}} 人</span></div>
        </div>
        <small>{{j.work.length?'仍有在途事项，处理完成后才能结束招聘。':units?'尚未招满，请继续招聘。':'没有在途事项。结束招聘后，此岗位仅供查阅。'}}</small>
        <button class="danger" :disabled="busy||!!j.work.length||!!units" @click="closeJob">结束招聘</button>
      </template>
    </section>
  </aside>
</div>
<JobForm v-if="form" :job="j" @close="form=false"/>
<ResumeIntake v-if="upload" :job="j" @close="upload=false"/>
</template>
<style scoped>
.detail-heading p{font-size:13px;margin-top:6px}
.detail-heading h1{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.job-info{padding-top:6px}
.job-info .tabs{gap:20px}
.job-info .tabs button{font-size:14px;padding:12px 0}
.people{display:grid;grid-template-columns:repeat(auto-fit,minmax(108px,1fr));gap:8px}
.people label{padding:8px 10px;border:1px solid var(--line);border-radius:var(--button)}
.people label.picked{background:var(--soft);border-color:var(--brand)}
.handling .sub,.stack>p.sub{font-size:13px}
.return-block,.followup{gap:10px;border-top:1px solid var(--line);padding-top:16px}
.return-block textarea{min-height:70px}
@media(max-width:879px){.handling{gap:12px}.job-info .tabs{gap:16px}}
</style>
