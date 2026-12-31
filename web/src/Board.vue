<script setup lang="ts">
import {computed, defineAsyncComponent, onMounted, onUnmounted, ref, watch} from 'vue'
import {ArrowRight, ArrowUpRight, ChevronLeft, ChevronRight, CloudUpload, Columns2, Inbox,
        Eye, LayoutGrid, List, Plus, RefreshCw, Star} from 'lucide-vue-next'
import {board, bottleneck, busy, concise, desk, detail, dirty, filters as f, fmt, go, homeTitle, load, menus, message, timestamp,
  mineOnly, page, refreshing, report, reset, role, section, statusClass} from './store'
import {api,type Row} from './api'
import {apps, canRemind, delay, filterRows, home, inProgress, isApp, isTask, jobs, lateTasks,
        overdue, stats, taskName, tasks, title, waitGroup, waitOrder} from './workflow'
import BoardProgress from './components/BoardProgress.vue'
import BoardFilters from './components/BoardFilters.vue'
import Positions from './components/Positions.vue'
import TaskFocus from './components/TaskFocus.vue'
import ManagerDesk from './components/desk/ManagerDesk.vue'
import RequestDesk from './components/desk/RequestDesk.vue'
import SelectionDesk from './components/desk/SelectionDesk.vue'
const CompareApplications=defineAsyncComponent(()=>import('./components/CompareApplications.vue'))
const JobForm=defineAsyncComponent(()=>import('./JobForm.vue'))
const ScoreDrawer=defineAsyncComponent(()=>import('./components/ScoreDrawer.vue'))
const ResumeIntake=defineAsyncComponent(()=>import('./components/ResumeIntake.vue'))

const scoreId=ref(''), compare=ref(false), create=ref(false), upload=ref(false), uploadJob=ref<Row>()
const inBoard=computed(()=>home.value && bottleneck.value && role.value!=='dept')
const personal=computed(()=>home.value&&!inBoard.value&&role.value!=='specialist')
const editing=ref(''), editJob=ref<Row>(), compareGroup=ref<Row[]>([])
let active=true
async function resumeDraft(row:Row) {
  if(editing.value||busy.value||!row.mine||role.value!=='dept')return
  editing.value=row.id
  try {
    const j=await api('/jobs/'+row.id)
    if(!active)return
    if(!j.mine||j.rev!==row.rev||!(j.status==='draft'||(j.todo&&j.standards[0]?.return_note))) {
      message('岗位已更新，请核对最新的处理进度。')
      return await load(location.pathname,true)
    }
    editJob.value=j
  }catch(e){if(active)report(e)}
  finally{editing.value=''}
}
function comparePeople(rows:Row[]=[]){
  compareGroup.value=rows
  compare.value=true
}
const canCreate=computed(()=>role.value==='dept'&&(home.value||section.value==='jobs'))
const canUpload=computed(()=>role.value==='specialist'&&(home.value||['applications','jobs'].includes(section.value)))
const source=computed(()=>{
  if (inBoard.value) return inProgress.value.filter(x=>!mineOnly.value||x.todo).sort(waitOrder)
  if (isTask.value) return tasks.value
  if (section.value==='history') return [...jobs.value,...apps.value]
  if (section.value==='results') return apps.value.filter(x=>['tracking','pending_arrange','finished'].includes(x.status))
  return isApp.value?apps.value:jobs.value
})
const short=computed(()=>home.value&&!inBoard.value)
const list=computed(()=>!home.value?filterRows(source.value):
  short.value&&f.age?source.value.filter(x=>waitGroup(x)===f.age):source.value)
const wide=matchMedia('(min-width:960px)')
const preview=ref(wide.matches)
const listing=computed(()=>short.value&&preview.value&&desk.rows)
const tiles=computed(()=>short.value&&preview.value&&!desk.rows)
function resized(){
  const index=Math.max(0,selectedIndex.value)
  preview.value=wide.matches
  if(short.value)page.value=Math.floor(index/limit.value)+1
}
const limit=computed(()=>short.value&&!listing.value?6:20)
const pages=computed(()=>Math.max(1,Math.ceil(list.value.length/limit.value)))
const shown=computed(()=>list.value.slice((page.value-1)*limit.value,page.value*limit.value))
const current=computed(()=>shown.value.find(x=>x.id===desk.picked)||shown.value[0])
const selectedIndex=computed(()=>list.value.indexOf(current.value))
function step(amount:number){
  const n=list.value.length
  if(n<2)return
  const i=(selectedIndex.value+n+amount)%n
  desk.picked=list.value[i].id
  page.value=Math.floor(i/limit.value)+1
}
function rowClick(x:Row){
  if(tiles.value)desk.picked=x.id
  else open(x)
}
function allTasks(){go('/tasks',{age:f.age})}
const canScore=computed(()=>isApp.value&&apps.value.some(x=>x.score!=null))
const queue=computed(()=>list.value.filter(x=>x.todo).map(x=>x.id))
const overdueCount=computed(()=>inProgress.value.filter(overdue).length)
const hints:Record<string,Record<string,string>>={
  specialist:{tasks:'先处理超时事项，可按核验、补充材料、协助约面和录用跟进筛选。',
    jobs:'查看分配给你的岗位，确认标准或上传简历。',applications:'对照岗位标准核验简历，补全材料后再提交推荐。',
    results:'协助约面，跟进录用答复并核实到岗。'},
  manager:{tasks:'审核岗位、分配专员，复核推荐和改分申请。',
    jobs:'审核用人部门提交的需求，跟进岗位分配和到岗人数。',applications:'查看专员已提交的推荐，复核重点岗位、争议和改分申请。',
    results:'跟进团队的面试与入职进度，超时事项可向当前处理人催办。'},
  dept:{tasks:'查看需要你修改或确认的岗位标准。',jobs:'查看本部门的岗位进度，选择「我发起的」可单独查看自己的需求。',
    history:'按岗位查看需求提交、标准修订和审核记录。'},
  selector:{tasks:'处理待选推荐，查看约面安排并提交面试反馈。',jobs:'查看你参与选人的岗位和对应标准。',
    applications:'仅展示已送达的推荐。同一岗位、同一版标准下的人选可以对照。',
    results:'需要约面协助时可联系招聘专员，面试后在这里提交反馈。'}
}
const hint=computed(()=>hints[role.value||'']?.[section.value]||'按岗位或候选人查阅各次处理记录。')
const emptyHint=computed(()=>{
  if (inBoard.value) return mineOnly.value?'当前没有需要你处理的进行中应聘。':'暂无进行中的应聘。'
  if (short.value&&f.age) return '这个时段没有待办'
  if (isTask.value) return '当前没有待办事项'
  if (section.value==='jobs') return role.value==='dept'?'还没有招聘需求，可以先建一份草稿。':'暂时没有可查看的岗位。'
  if (section.value==='results') return '用人部门选择面试后，就可以在这里跟进结果。'
  if (section.value==='applications') return role.value==='specialist'?'选择招聘中的岗位，上传第一份简历。':'收到推荐后，候选人会出现在这里。'
  return '暂无可查阅的记录。'
})
const reminding=ref(''),sent=ref<Record<string,number>>({})
const reminderKey=(x:Row)=>[x.id,x.round_id,x.status,x.entered].join('/')
const reminded=(x:Row)=>(sent.value[reminderKey(x)]||0)>Date.now() ||
  !!x.reminded && timestamp(x.reminded)+3600000>timestamp(board.value.server_time)
async function remind(x:Row) {
  if (reminding.value||reminded(x)) return
  reminding.value=x.id
  try {
    await api('/jobs/'+(x.job_id||x.id)+'/remind',{round_id:x.round_id})
    if(!active)return
    sent.value[reminderKey(x)]=Date.now()+3600000
    message('已向当前处理人发送站内催办')
  } catch(e:any) {
    if(!active)return
    if (e.status===401) report(e)
    else message(e.message)
  } finally {reminding.value=''}
}
function addResume(row?:Row) {
  uploadJob.value=row || jobs.value.find(j=>j.id===f.job&&j.status==='recruiting')
  upload.value=true
}
function open(x:Row){
  if(short.value&&x.todo)desk.picked=x.id
  return detail(x,section.value==='history',x.todo&&section.value!=='history'?queue.value:[])
}
function setListing(show:boolean) {
  if(desk.rows===show)return
  const i=Math.max(0,selectedIndex.value)
  desk.picked=current.value?.id||''
  desk.rows=show
  page.value=Math.floor(i/limit.value)+1
}
function turn(step:number) {
  page.value+=step
  document.querySelector('.tablecard')?.scrollIntoView({block:'start'})
}
function refresh() {
  if(!busy.value&&!refreshing.value&&!dirty.value&&!document.hidden&&!document.querySelector('dialog[open]')) load(location.pathname,true)
}
let timer=0
function autoRefresh(){if(isTask.value)refresh()}
onMounted(()=>{
  wide.addEventListener('change',resized)
  timer=window.setInterval(autoRefresh,60000)
  window.addEventListener('focus',autoRefresh)
})
onUnmounted(()=>{active=false;wide.removeEventListener('change',resized);clearInterval(timer);window.removeEventListener('focus',autoRefresh)})
watch([mineOnly,bottleneck,f],()=>{page.value=1},{flush:'sync'})
watch(pages,n=>{if(page.value>n)page.value=n},{immediate:true})
</script>
<template>
<p v-if="home" id="task-summary" class="sr-only" role="status">当前有 {{tasks.length}} 项待办{{lateTasks.length?'，其中 '+lateTasks.length+' 项已超时。':tasks.length?'，暂无超时。':'。'}}</p>
<RequestDesk v-if="personal&&role==='dept'" :editing="editing" @create="create=true" @edit="resumeDraft" @refresh="refresh"/>
<ManagerDesk v-else-if="personal&&role==='manager'" :sending="reminding" :reminded="reminded" @remind="remind" @score="scoreId=$event.id" @refresh="refresh"/>
<SelectionDesk v-else-if="personal&&role==='selector'" @compare="comparePeople" @score="scoreId=$event.id" @refresh="refresh"/>
<template v-else>
<div class="board-banner" :class="{overview:home,'large-count':home&&stats.some(m=>m.count>99)}">
<div class="board-headline line">
  <div>
    <h1 tabindex="-1" :aria-describedby="home?'task-summary':undefined">{{inBoard?'招聘卡点':home?homeTitle:menus[section]}}<small v-if="!home" class="total">{{list.length}} 条</small></h1>
    <p v-if="!home" class="sub">{{hint}}</p>
  </div>
  <div class="actions">
    <button class="bare refresh" aria-label="刷新数据" :title="'上次更新 '+fmt(board.server_time)" :disabled="refreshing||busy" @click="refresh">
      <RefreshCw :size="15" :class="{spin:refreshing}"/><span>{{refreshing?'更新中':fmt(board.server_time).slice(11,16)+' 更新'}}</span>
    </button>
    <button v-if="section==='applications'&&apps.length>1" class="compare" aria-label="候选人对照" title="同岗位、同标准候选人对照" @click="comparePeople()">
      <Columns2 :size="16"/><span><span>候选人</span>对照</span>
    </button>
    <button v-if="canCreate" class="primary major" @click="create=true"><Plus :size="16"/>新建招聘需求</button>
    <button v-if="canUpload" class="primary major" @click="addResume()"><CloudUpload :size="17"/>上传简历</button>
    <button v-else-if="inBoard" @click="bottleneck=false">返回{{homeTitle}}</button>
  </div>
</div>
<div v-if="home&&stats.length" class="summary-strip" :style="{'--count':stats.length}">
  <button v-for="(m,i) in stats" :key="m.label" @click="go(m.path,m.filter)">
    <span>{{m.label}}<ArrowUpRight :size="13" aria-hidden="true"/></span>
    <span class="number"><strong>{{m.count}}</strong><i v-if="i===1&&m.count"/><em class="sr-only">{{m.unit}}</em></span>
  </button>
</div>
</div>
<div :class="{'home-layout':home,'wide-list':inBoard}">

  <div class="stack">
  <Positions v-if="short" @open="open" @upload="addResume"/>
  <section class="tablecard" :class="{'task-card':isTask,compact:short,tiles,listing}">
    <div v-if="home" class="queue-top line">
      <div class="scope-count" v-if="inBoard&&role!=='specialist'">
        <button class="link" aria-label="查看进行中应聘" @click="go('/applications',{inProgress:true})">
          {{inProgress.length}} 份进行中<ArrowUpRight :size="14"/>
        </button>
        <small :class="{late:overdueCount}">{{overdueCount}} 份超时</small>
      </div>
      <nav v-else class="tabs" aria-label="工作台视图">
        <button :class="{on:!inBoard}" :aria-pressed="!inBoard" @click="bottleneck=false">我的待办</button>
        <button v-if="role!=='dept'" :class="{on:inBoard}" :aria-pressed="inBoard" title="所有可见应聘中的超时记录，包括由其他同事处理的事项" @click="bottleneck=true">招聘卡点 · {{overdueCount}} 项超时</button>
      </nav>
      <div class="actions" v-if="!inBoard">
        <div v-if="preview" class="mode" role="group" aria-label="排列方式">
          <button title="卡片视图" aria-label="卡片视图" :aria-pressed="!desk.rows" @click="setListing(false)"><LayoutGrid :size="15"/></button>
          <button title="列表视图" aria-label="列表视图" :aria-pressed="desk.rows" @click="setListing(true)"><List :size="16"/></button>
        </div>
        <button class="link all-tasks" @click="allTasks">查看全部<ChevronRight :size="14"/></button>
      </div>
      <label class="check" v-else><input type="checkbox" v-model="mineOnly">只看我待处理</label>
    </div>
    <BoardFilters v-else :rows="source"/>
    <div v-if="shown.length" class="scroll" :class="{many:!short,records:isApp||section==='jobs'}">
      <table :aria-label="inBoard?'招聘卡点':home?'我的待办':menus[section]">
        <thead><tr>
          <th>{{inBoard?'候选人 / 岗位':isTask?'处理事项':isApp?'姓名 / 岗位':section==='history'&&role!=='dept'?'岗位 / 候选人':'岗位名称'}}</th>
          <th>当前环节</th><th v-if="inBoard">当前负责人</th>
          <th v-if="canScore" class="num">采用分</th><th v-if="isApp">最新结果</th>
          <th v-if="section==='jobs'" class="num">实际到岗</th>
          <th class="num">{{isTask?'等待时间':'最近更新'}}</th><th>操作</th>
        </tr></thead>
        <tbody>
          <tr :class="{candidate:!!x.round_id,picked:(tiles||listing)&&current.id===x.id}" v-for="x in shown"
              :key="x.id" :data-row="x.id" @click="rowClick(x)">
            <td class="identity">
              <div>
                <span v-if="x.round_id" class="avatar person" :class="'hue-'+(x.name.charCodeAt(0)%5)" aria-hidden="true">{{x.name[0]}}</span>
                <div>
                  <button class="record" :title="title(x)" @click.stop="open(x)">{{title(x)}}<Star v-if="x.priority===1" :size="13" class="priority" aria-label="重点岗位"><title>重点岗位</title></Star></button>
                  <small>{{x.job||x.org}}<span v-if="!short" class="versions"> · 标准 V{{x.version}}<span v-if="x.file_version"> · 原件 V{{x.file_version}}</span></span></small>
                </div>
                <button class="peek" v-if="tiles" :aria-label="'预览待办 '+title(x)" :aria-pressed="current.id===x.id"
                  :title="current.id===x.id?'正在预览':'在右侧预览'" @click.stop="desk.picked=x.id">
                  <Eye :size="16"/>
                </button>
              </div>
            </td>
            <td class="state">
              <span class="status-mark" :class="statusClass(x.label)">{{x.label}}</span>
              <small v-if="x.paused">标准确认中</small>
              <small v-else-if="role==='manager'?reminded(x):x.reminded" class="late">已催办</small>
              <small v-else-if="x.assist&&!isTask">协助约面</small>
              <small v-else-if="!short&&(!canScore||!x.round_id)">{{x.round_id?x.analysis_status:x.assigned.join('、')||x.next||x.owner}}</small>
              <small class="handling" v-if="!short&&!inBoard&&x.round_id&&x.in_progress">{{x.next}} {{x.handlers.join('、')}}</small>
            </td>
            <td v-if="inBoard" class="owner"><small v-if="x.handlers.length>1">共同负责</small>{{x.handlers.join('、')||'待分配'}}</td>
            <td v-if="canScore" class="num result-score">
              <button class="score-btn" :aria-label="title(x)+' 评分依据 '+(x.score??'暂无')" @click.stop="scoreId=x.id">{{x.score??'—'}}<ArrowUpRight :size="13"/></button><small>{{x.analysis_status}}</small>
            </td>
            <td v-if="isApp" class="outcome" :class="{emptyResult:x.result==='—'}">{{x.result}}</td>
            <td v-if="section==='jobs'" class="num hired">{{x.hired}} / {{x.headcount||'—'}}</td>
            <td class="num time" :title="fmt(isTask?x.entered:x.updated||x.entered)">
              <span v-if="isTask" :class="{late:overdue(x)}">{{overdue(x)?'已超时 · ':''}}{{delay(x)}}</span>
              <small v-if="!short">{{concise(isTask?x.entered:x.updated||x.entered)}}</small>
            </td>
            <td class="mobile-details" v-if="!short">
              <small v-if="x.round_id">标准 V{{x.version}} · 原件 V{{x.file_version}}<span v-if="x.in_progress"> · {{x.handlers.join('、')||x.next}}</span></small>
              <small v-else>标准 V{{x.version}} · {{x.assigned.join('、')||x.next||x.owner}}</small>
              <small v-if="isApp||section==='jobs'" class="stamp">{{concise(x.updated||x.entered)}}</small>
            </td>
            <td class="row-actions">
              <button v-if="listing" class="peek" :aria-label="'预览待办 '+title(x)" :aria-pressed="current.id===x.id" :title="current.id===x.id?'正在预览':'在右侧预览'" @click.stop="desk.picked=x.id"><Eye :size="16"/></button>
              <button v-if="canRemind(x)" class="reminder" :disabled="!!reminding||reminded(x)" @click.stop="remind(x)">{{reminded(x)?'已催办':'催办'}}</button>
              <button v-if="section==='jobs'&&role==='specialist'&&x.status==='recruiting'" class="row-btn" @click.stop="addResume(x)">上传简历</button>
              <button class="row-btn" @click.stop="open(x)">{{taskName(x)}}<span v-if="tiles"><ArrowUpRight :size="20"/></span><ChevronRight v-else :size="14"/></button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-else class="empty">
      <Inbox :size="26"/>
      <p>{{!home&&source.length?'没有符合条件的记录':emptyHint}}</p>
      <button v-if="short&&f.age" class="link" @click="f.age=''">查看全部待办</button>
      <button v-else-if="!home&&source.length" class="link" @click="reset">重置筛选</button>
      <button v-else-if="inBoard&&mineOnly" class="link" @click="mineOnly=false">查看全部进行中应聘</button>
      <button v-else-if="section!=='jobs'&&jobs.length" class="link" @click="go('/jobs')">查看招聘需求<ChevronRight :size="14"/></button>
    </div>
    <div class="pager" v-if="!short&&pages>1"><small>{{(page-1)*limit+1}}–{{Math.min(page*limit,list.length)}} / {{list.length}}</small>
      <button @click="turn(-1)" :disabled="page===1"><ChevronLeft :size="15"/>上一页</button>
      <button @click="turn(1)" :disabled="page===pages">下一页<ChevronRight :size="15"/></button>
    </div>
    <div class="queue-bottom" v-else-if="short&&list.length>1">
      <small>超时优先 · {{(page-1)*limit+1}}–{{(page-1)*limit+shown.length}} / {{list.length}} 项</small>
      <div v-if="pages>1" class="actions">
        <button class="link" @click="turn(-1)" :disabled="page===1"><ChevronLeft :size="14"/>上一页</button>
        <button class="link" @click="turn(1)" :disabled="page===pages">下一页<ChevronRight :size="14"/></button>
      </div>
      <button v-else class="link" @click="open(shown[0])">从第一项开始<ArrowRight :size="14"/></button>
    </div>
  </section>
  </div>
  <div v-if="short&&preview" class="stack right-side">
    <TaskFocus :row="current" :count="list.length" :index="selectedIndex" :filtered="!!f.age"
    @open="open" @switch="step" @clear="f.age=''"/>
    <BoardProgress :full="false" compact/>
  </div>
  <BoardProgress v-else-if="home" :full="inBoard"/>
</div>
</template>
<JobForm v-if="create||editJob" :job="editJob" @close="create=false;editJob=undefined"/>
<ResumeIntake v-if="upload" :job="uploadJob" @close="upload=false"/>
<CompareApplications v-if="compare" :standard-id="compareGroup[0]?.standard_id"
  :preselect="compareGroup.filter(x=>x.todo&&x.status==='pending_dept').map(x=>x.id)" @close="compare=false;compareGroup=[]"/>
<ScoreDrawer v-if="scoreId" :id="scoreId" @close="scoreId=''"/>
</template>
<style src="./board.css" scoped></style>
<style src="./desk.css" scoped></style>
