import {computed} from 'vue'
import {board, filters as f, role, section, timestamp} from './store'
import type {Row} from './api'

export const jobs=computed(()=>board.value.jobs)
export const apps=computed(()=>board.value.applications)
export const inProgress=computed(()=>apps.value.filter(x=>x.in_progress))
export const recruiting=computed(()=>jobs.value.filter(x=>x.status==='recruiting'))
export const jobsOpen=computed(()=>jobs.value.filter(x=>!['draft','closed'].includes(x.status)))
export const tasks=computed(()=>[...jobs.value,...apps.value].filter(x=>x.todo).sort(waitOrder))
export const lateTasks=computed(()=>tasks.value.filter(overdue))
export const home=computed(()=>section.value==='workbench')
export const isTask=computed(()=>home.value||section.value==='tasks')
export const isApp=computed(()=>['applications','results'].includes(section.value))
export const versions=computed(()=>[...new Set(apps.value.filter(x=>x.job_id===f.job).map(x=>String(x.version)))])
export const comparable=computed(()=>Boolean(f.job&&f.version&&apps.value.some(
  x=>x.job_id===f.job && String(x.version)===f.version && x.score!=null
)))
export const title=(x:Row)=>x.name||x.title||'未命名草稿'

export function waiting(x:Row) {
  const diff=timestamp(board.value.server_time)-timestamp(x.entered)
  return Number.isFinite(diff) && diff>=0 ? Math.floor(diff/3600000) : null
}
// 应聘沿用服务端计算的等待天数。岗位按进入环节的时间算满 24 小时。
export const waitGroups = [
  {id:'', label:'全部'}, {id:'0', label:'0天'}, {id:'1', label:'1天'},
  {id:'2', label:'2天'}, {id:'3', label:'3天以上'}, {id:'unknown', label:'未知'}
]
export function waitGroup(x:Row) {
  const hours = waiting(x)
  const n = x.round_id ? x.wait_days : hours==null ? null : Math.floor(hours/24)
  return n == null ? 'unknown' : String(Math.min(n,3))
}
export function overdue(x:Row) {
  return x.round_id ? !!x.overdue : (waiting(x)??0)>=24
}
export function delay(x:Row) {
  if (x.round_id) return x.wait_days==null?'未知':x.wait_days+' 天'
  const hours=waiting(x)
  return hours===null?'未知':hours>=24?Math.floor(hours/24)+' 天':hours?hours+' 小时':'不足 1 小时'
}
export function waitOrder(a:Row,b:Row) {
  return Number(overdue(b))-Number(overdue(a)) ||
    (a.entered||'Z').localeCompare(b.entered||'Z') || title(a).localeCompare(title(b),'zh')
}
export function taskName(row:Row) {
  if (!row.todo || section.value==='history') return section.value==='history'?'查看历史':'查看详情'
  if (!row.round_id) return ({pending_assign:'审核分配',pending_dept:row.label==='待修改标准'?'修改标准':'确认标准',
    clarifying:'澄清需求',pending_spec:'确认生效'} as Record<string,string>)[row.status]||'去处理'
  if (row.assist) return '协助约面'
  if (row.needs_score_review) return '复核改分'
  if (row.status==='pending_arrange'&&role.value==='selector') return row.assistance_requested?'查看约面':'约面与反馈'
  if (row.status==='tracking'&&row.kind==='arranged'&&row.interview_at&&timestamp(row.interview_at)>timestamp(board.value.server_time)) return '查看安排'
  if (row.status==='tracking'&&role.value==='specialist') {
    return ({passed:'跟进录用',offered:'记录答复',accepted:'跟进入职',expected:'核实到岗',declined:'跟进意向'} as Record<string,string>)[row.kind]||'登记结果'
  }
  return ({pending_specialist:row.analysis_status==='未分析'?'开始核验':'核验简历',pending_manager:'复核推荐',
    pending_dept:'选择人选',need_supplement:'补充材料',pending_arrange:'面试反馈',
    tracking:row.kind==='arranged'?'面试反馈':'登记结果'} as Record<string,string>)[row.status]||'去处理'
}
export function canRemind(x:Row) {
  if (role.value!=='manager'||!overdue(x)||x.paused) return false
  return x.round_id ? ['pending_dept','need_supplement','pending_arrange','tracking'].includes(x.status)
    : ['clarifying','pending_dept','pending_spec'].includes(x.status)
}
export const stages=['待专员核验','待经理核验','待部门选择','待补充','待面试','结果跟进中','已完成','未推进']
export const stageCounts=computed(()=>stages.map(s=>apps.value.filter(a=>a.label===s).length))
// 首页分组、待办筛选和下一项办理都从同一组授权记录派生。
export const taskGroups: Record<string, {label:string, role:string, match:(row:Row)=>boolean}> = {
  resume:{label:'简历处理',role:'specialist',match:x=>['pending_specialist','need_supplement'].includes(x.status)},
  verify:{label:'简历核验',role:'specialist',match:x=>x.status==='pending_specialist'},
  supplement:{label:'补充材料',role:'specialist',match:x=>x.status==='need_supplement'},
  assist:{label:'协助约面',role:'specialist',match:x=>!!x.assist},
  offer:{label:'录用跟进',role:'specialist',match:x=>x.status==='tracking'},
  standards:{label:'岗位确认',role:'specialist',match:x=>!x.round_id},
  jobReview:{label:'岗位审核',role:'manager',match:x=>!x.round_id},
  review:{label:'推荐复核',role:'manager',match:x=>x.status==='pending_manager'},
  correction:{label:'改分复核',role:'manager',match:x=>!!x.needs_score_review},
  choose:{label:'待选人',role:'selector',match:x=>x.status==='pending_dept'&&!!x.round_id},
  interview:{label:'约面与反馈',role:'selector',match:x=>['pending_arrange','tracking'].includes(x.status)}
}
export const roleGroups=computed(()=>Object.keys(taskGroups).filter(k=>taskGroups[k].role===role.value))
export const grouped=computed(()=>Object.fromEntries(roleGroups.value.map(key=>[
  key, tasks.value.filter(taskGroups[key].match)
])) as Record<string,Row[]>)
export const stats=computed(()=>{
  if (role.value!=='specialist') return []
  return [
    {label:'我的待办',count:tasks.value.length,unit:'项',path:'/tasks',filter:{}},
    {label:'超时待办',count:lateTasks.value.length,unit:'项',path:'/tasks',filter:{over:true}},
    ...['resume','assist','offer'].map(key=>({label:taskGroups[key].label,count:grouped.value[key].length,
      unit:'项',path:'/tasks',filter:{taskGroup:key}}))
  ]
})

export const pendingJob=(x:Row)=>!x.todo&&!['draft','recruiting','closed'].includes(x.status)
export const vacancy=(x:Row)=>Math.max((x.headcount??0)-x.hired,0)

export function comparisonGroups(rows:Row[]) {
  // 标准 ID 由服务端按岗位版本唯一生成。同名、同版本号的不同岗位仍须分开。
  const index=new Map<string,Row[]>()
  for(const app of rows) {
    if(!app.current||!app.standard_id)continue
    if(!index.has(app.standard_id))index.set(app.standard_id,[])
    index.get(app.standard_id)!.push(app)
  }
  return [...index.values()].filter(list=>list.length>=2)
}

export function filterRows(source:Row[]) {
  const q=f.search.trim().toLowerCase()
  const rows=source.filter(x=>
    (!q||[x.job,x.name,x.title,x.org,x.owner,...x.assigned,...(x.handlers||[])].join(' ').toLowerCase().includes(q))&&
    (!f.age||waitGroup(x)===f.age)&&(!f.job||f.job===(x.job_id||x.id))&&
    (!f.status||[x.label,x.result].includes(f.status)||(f.status==='实际入职'&&x.hired>0))&&
    (!comparable.value||f.minScore===''||x.score!=null&&x.score>=Number(f.minScore))&&
    (!f.ai||f.ai===x.analysis_status)&&(!f.gap||x.gaps)&&(!f.over||overdue(x))&&
    (!f.person||x.assigned.includes(f.person))&&(!f.org||x.org===f.org)&&(!f.version||String(x.version)===f.version)&&
    (!f.taskGroup||x.todo&&taskGroups[f.taskGroup]?.match(x))&&
    (!f.owned||x.mine)&&(!f.pending||pendingJob(x))&&
    (!f.mine||x.todo)&&(!f.inProgress||x.in_progress))
  if(comparable.value&&f.sort==='score') rows.sort((a,b)=>(b.score??-1)-(a.score??-1))
  else if(f.sort==='wait'||isTask.value&&f.sort!=='new') rows.sort(waitOrder)
  else rows.sort((a,b)=>(b.updated||b.entered||'').localeCompare(a.updated||a.entered||''))
  return rows
}
