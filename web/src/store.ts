import {computed, nextTick, reactive, ref} from 'vue'
import {api, clearRequestKey, type Account, type Row} from './api'

export const me = ref<Account>()
export const busy = ref(false), loading = ref(false), refreshing = ref(false)
export const error = ref(''), fields = ref<Row>({}), toast = ref(''), loadFailed = ref(false)
export const conflict = ref(false)
export const initial = () => ({
  jobs: [] as Row[], applications: [] as Row[], total: 0, limit: 0,
  timezone: 'Asia/Shanghai', server_time: ''
})
export const board = ref(initial()), item = ref<Row>(), section = ref('workbench')
export const tab = ref(0), drawer = ref(false), dirty = ref(false)
export const role = computed(() => me.value?.role)
const defaults = () => ({
  minScore: '' as number | '', search: '', job: '', status: '', ai: '', gap: false,
  sort: '', age: '', over: false, person: '', org: '', version: '', mine: false, inProgress: false,
  taskGroup: '', owned: false, pending: false
})
export const filters = reactive(defaults())
const deskDefaults = () => ({picked:'', rows:false, jobPage:0})
export const desk = reactive(deskDefaults())
export const page = ref(1), bottleneck = ref(false), mineOnly = ref(false)
export const menus: Record<string, string> = {
  workbench: '招聘工作台', tasks: '我的待办', jobs: '招聘需求',
  applications: '候选人管理', results: '面试与结果', history: '操作历史'
}
export const homeTitles: Record<string, string> = {
  specialist:'简历与跟进', manager:'招聘审核', dept:'我的用人需求', selector:'选人与面试'
}
export const homeTitle = computed(() => homeTitles[role.value || ''] || menus.workbench)
export const allowedMenu = (key: string) => Object.hasOwn(menus, key)
  && (role.value !== 'dept' || !['applications', 'results'].includes(key))
export const statusClass = (s: string) =>
  /失败|补充|退回|澄清|超时|待修改/.test(s) ? 'warn' :
  /已结束|未推进|未入职|未通过|放弃|草稿/.test(s) ? 'gray' :
  /招聘中|实际入职|通过|已完成/.test(s) ? 'good' : ''

const formatter = computed(() => new Intl.DateTimeFormat('sv-SE', {
  timeZone: board.value.timezone, year: 'numeric', month: '2-digit', day: '2-digit',
  hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23'
}))
export function timestamp(s?: string) {
  return s ? Date.parse(/[Zz]|[+-]\d\d:\d\d$/.test(s) ? s : s + 'Z') : NaN
}
export function fmt(s?: string) {
  const t = timestamp(s)
  return Number.isFinite(t) ? formatter.value.format(t) : '—'
}
export function concise(s?: string) {
  const full = fmt(s)
  if (full === '—') return full
  const today = fmt(board.value.server_time)
  return full.slice(0,10) === today.slice(0,10) ? '今天 ' + full.slice(11,16) :
    full.slice(0,4) === today.slice(0,4) ? full.slice(5,16) : full.slice(0,16)
}

let seq = 0, timer: number
export function reset() {
  Object.assign(filters, defaults())
  page.value = 1
}
export function message(text: string) {
  toast.value = text
  clearTimeout(timer)
  timer = window.setTimeout(() => toast.value = '', 3700)
}
export function clear() {
  error.value = ''
  conflict.value = false
  fields.value = {}
}
export function report(e: any) {
  conflict.value = e.status === 409
  const text = conflict.value && e.message==='内容或当前环节已变化，请刷新后核对'
    ? '这条记录已更新，本次修改未提交。' : e.message || '操作失败，请重试'
  error.value = text + (e.trace && e.status >= 500 ? ' · 参考编号 ' + e.trace : '')
  fields.value = e.fields || {}
  if (e.status === 401) {
    endSession()
    error.value = '登录已过期，请重新登录。'
  }
}
export function canLeave() {
  return !dirty.value || confirm('还有未保存的内容，确定放弃并离开吗？')
}

// 历史记录只写入位置编号。姓名、搜索词和筛选值留在当前页面内存，退出或换身份即清空。
type View = {
  filters: ReturnType<typeof defaults>, desk: ReturnType<typeof deskDefaults>, page: number, bottleneck: boolean, mineOnly: boolean,
  tab: number, scroll: number, source: string, focus: string, queue: string[]
}
const views = new Map<number, View>()
let position = 0
export const source = ref(''), queue = ref<string[]>([])
export const backLabel = computed(() => menus[source.value] || menus[section.value] || '招聘工作台')
function remember() {
  const control = document.activeElement?.closest('[data-row]') as HTMLElement | null
  views.set(position, { filters: {...filters}, desk: {...desk}, page: page.value, tab: tab.value,
    bottleneck: bottleneck.value, mineOnly: mineOnly.value, scroll: window.scrollY,
    source: source.value, focus: control?.dataset.row ||
      (section.value==='workbench'&&document.activeElement?.closest('.focus-panel')?desk.picked:''),
    queue: [...queue.value] })
  if (views.size > 60) views.delete(views.keys().next().value!)
}
function restore(v?: View) {
  reset()
  if (v) Object.assign(filters, v.filters)
  Object.assign(desk, v?.desk || deskDefaults())
  tab.value = v?.tab ?? 0
  bottleneck.value = !!v?.bottleneck
  mineOnly.value = !!v?.mineOnly
  page.value = v?.page || 1
  source.value = v?.source || ''
  queue.value = v?.queue || []
}
function clearViews() {
  seq++
  clearRequestKey()
  views.clear()
  dirty.value = false
  board.value = initial()
  item.value = undefined
  toast.value = ''
  drawer.value = loading.value = refreshing.value = loadFailed.value = busy.value = false
  position = Number(history.state?.mg) || 0
  history.replaceState({mg:position}, '')
  restore()
  clear()
}
export function endSession() {
  me.value = undefined
  document.title = '登录 · MatchGrid'
  clearViews()
}
export async function startSession(account: Account, home = false) {
  clearViews()
  me.value = account
  if (home) history.replaceState({mg:position}, '', '/workbench')
  await load()
}

export async function load(path = location.pathname, quiet = false, reuseBoard = false) {
  if (!me.value) return
  const ticket = ++seq
  const [,area,id] = path.split('/')
  const panel = area === 'admin' || role.value === 'admin'
  let target = area || 'workbench'
  if (!panel && !allowedMenu(target)) {
    target = 'workbench'
    path = '/workbench'
    history.replaceState({mg:position}, '', path)
  }
  if (!quiet) {
    loading.value = true
    section.value = target
    drawer.value = dirty.value = false
    item.value = undefined
    clear()
  }
  refreshing.value = quiet
  loadFailed.value = false
  if (panel) {
    document.title = (area === 'admin' ? '平台管理' : '评分规则') + ' · MatchGrid'
    loading.value = refreshing.value = false
    return
  }
  const openItem = id && ['jobs','applications'].includes(target)
  try {
    const [b, x] = await Promise.all([
      reuseBoard && openItem && board.value.server_time ? board.value : api('/workbench'),
      openItem ? api(path) : undefined
    ])
    if (ticket !== seq) return
    board.value = b
    item.value = x
    if (quiet && !dirty.value) clear()
    const title = target==='workbench' ? homeTitle.value : menus[target]
    document.title = (x?.name ? '候选人详情' : x?.title || title) + ' · MatchGrid'
  } catch (e:any) {
    if (ticket !== seq) return
    if (e.status === 403 || e.status === 404) {
      board.value = initial()
      item.value = undefined
      dirty.value = false
    }
    loadFailed.value = !quiet || !board.value.server_time
    report(e)
  } finally {
    if (ticket === seq) loading.value = refreshing.value = false
  }
}

export async function go(path: string, f: Row = {}, which = 0, force = false, ids: string[] = []) {
  if (!force && (busy.value || !canLeave())) return
  const origin = item.value ? source.value : section.value
  const wasDetail = Boolean(item.value)
  remember()
  restore()
  Object.assign(filters, f)
  tab.value = which
  const detailPath = /^\/(jobs|applications)\/[^/]+$/.test(path)
  if (detailPath) {
    source.value = origin
    queue.value = ids
  }
  position++
  history.pushState({mg:position}, '', path)
  window.scrollTo(0,0)
  await load(path, false, detailPath && !force)
  await nextTick()
  if (wasDetail || !force) document.querySelector<HTMLElement>('main h1')?.focus({preventScroll:true})
}
export function backToList() {
  if (busy.value || !canLeave()) return
  if (source.value) {
    for (let i = position - 1; views.has(i); i--) {
      if (!views.get(i)?.source) {
        dirty.value = false
        history.go(i-position)
        return
      }
    }
  }
  return go('/' + (source.value || section.value), {}, 0, true)
}

export function installNavigation() {
  window.addEventListener('matchgrid:expired', () => {
    if (me.value) report({status:401})
  })
  history.scrollRestoration = 'manual'
  window.onbeforeunload = e => {
    if (dirty.value || busy.value) {e.preventDefault(); e.returnValue = ''}
  }
  let undo = false
  window.onpopstate = async e => {
    if (undo) {undo = false; return}
    const dest = Number(e.state?.mg) || 0
    if (dest !== position && (busy.value || !canLeave())) {
      undo = true
      history.go(position-dest)
      return
    }
    remember()
    position = dest
    const view = views.get(dest)
    restore(view)
    await load()
    if (position !== dest) return
    await nextTick()
    if (view?.focus) {
      const row = document.querySelector<HTMLElement>('[data-row="'+CSS.escape(view.focus)+'"]')
      const target = row?.matches('button') ? row : row?.querySelector('button')
      target?.focus({preventScroll:true})
    }
    window.scrollTo(0, view?.scroll || 0)
  }
}
export async function send(path: string, data: Row | FormData, next?: (out: Row) => any, success = '已保存') {
  if (busy.value) return
  clear()
  busy.value = true
  try {
    const out = await api(path, data)
    if (next) await next(out)
    else {
      dirty.value = false
      await load()
      if (me.value) message(success)
    }
    return true
  } catch(e) {
    report(e)
    return false
  } finally {busy.value = false}
}
const jobMessages: Record<string,string> = {
  assign:'审核通过，已分配招聘专员', send_back:'已退回用人部门修改', close:'招聘已结束',
  ask:'已提交澄清问题', reply:'已提交回复', request_confirm:'已发起确认', return:'已退回补充'
}
export function jobAction(action: string, payload: Row = {}) {
  const j = item.value!
  const done = action==='confirm' ? (j.mine?'标准已确认，等待专员确认':'岗位标准已生效') : jobMessages[action]
  return send('/jobs/'+j.id+'/'+action, {rev:j.rev,standard_id:j.standard_id,...payload}, undefined, done)
}
export function act(action: string, payload: Row = {}) {
  const a = item.value!
  const messages: Record<string,string> = {
    reevaluate:'已按新标准开启评审', hold:'已标记为待补充', supplement:'已保存补充说明',
    assist:'已请求专员协助约面', arrange:'面试时间已登记',
    outcome:(a.options?.[payload.kind]||'跟进结果')+'已登记',
    decide:payload.choice==='return'?'已退回补充':payload.choice==='reject'?'已记录本轮不推进的原因':
      role.value==='selector'?'已选择面试，待安排时间':'推荐意见已提交'
  }
  return send('/applications/'+a.id+'/'+action, {rev:a.rev,round_id:a.round_id,...payload}, undefined, messages[action])
}
export function detail(row: Row, history = false, ids: string[] = []) {
  const app = !!row.round_id
  return go((app ? '/applications/' : '/jobs/')+row.id, {},
    history ? 3 : app && ['tracking','pending_arrange','finished'].includes(row.status) ? 2 : 0,
    false, ids)
}
