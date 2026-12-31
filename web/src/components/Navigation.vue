<script setup lang="ts">
import {computed, nextTick, onMounted, onUnmounted, ref, watch} from 'vue'
import {BriefcaseBusiness, CalendarCheck, CheckCheck, ChevronRight, History, LayoutDashboard, ListChecks,
  LogOut, Menu, PanelLeftClose, PanelLeftOpen, Search, UsersRound, X} from 'lucide-vue-next'
import {roles} from '../api'
import {allowedMenu, item, board, busy, drawer, go, me, menus, role, section} from '../store'
import mark from '../site/mark.svg'
import Wordmark from '../site/Wordmark.vue'
import {home} from '../workflow'
import WaitTrack from './WaitTrack.vue'
import Finder from './Finder.vue'

defineProps<{fold:boolean, changing:boolean}>()
const emit = defineEmits<{fold:[], change:[value?:string]}>()
const icons:Record<string,any> = {workbench:LayoutDashboard, tasks:ListChecks, jobs:BriefcaseBusiness,
  applications:UsersRound, results:CalendarCheck, history:History}
const searchLabel = computed(()=>role.value==='dept'?'搜索岗位或页面':'搜索岗位、候选人或页面')
const waitingBar = computed(()=>home.value&&role.value==='specialist')
const sections = computed(() => {
  const pages = role.value==='selector' ? ['applications','results','jobs','history']
    : role.value==='specialist' ? ['applications','jobs','results','history']
    : ['jobs','applications','results','history']
  return [
    {label:'工作区',keys:['workbench','tasks']},
    {label:'招聘管理',keys:pages.filter(allowedMenu)}
  ]
})
const mobile = window.matchMedia('(max-width: 1049px)')
const wide = ref(!mobile.matches)
const menu = ref<HTMLButtonElement>(), nav = ref<HTMLElement>(), find = ref(false)
const shortcuts=computed(()=>board.value.jobs.filter(x=>x.status!=='closed'))
const mac = navigator.platform.toLowerCase().includes('mac')
function onMedia() {wide.value=!mobile.matches;drawer.value=false}
function switchRole(e:Event) {
  const input = e.target as HTMLSelectElement
  const next = input.value
  input.value = role.value || ''
  emit('change', next)
}
function openSearch() {
  drawer.value=false
  find.value=true
}
function shortcut(e:KeyboardEvent) {
  if (e.isComposing || document.querySelector('dialog[open]')) return
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase()==='k' && !busy.value) {
    e.preventDefault()
    openSearch()
  }
  if (drawer.value && e.key==='Escape') drawer.value=false
  if (drawer.value && e.key==='Tab') {
    const els = [...nav.value!.querySelectorAll<HTMLElement>('button:enabled,select:enabled,a[href]')].filter(n => n.offsetWidth)
    const edge = e.shiftKey ? els[0] : els.at(-1)
    if (document.activeElement === edge) {
      e.preventDefault()
      ;(e.shiftKey ? els.at(-1) : els[0])?.focus()
    }
  }
}
watch(drawer, async open => {
  await nextTick()
  if (open) nav.value?.querySelector<HTMLElement>('.close-nav')?.focus()
  else if (mobile.matches && !find.value) menu.value?.focus()
})
onMounted(() => {
  mobile.addEventListener('change',onMedia)
  window.addEventListener('keydown',shortcut)
})
onUnmounted(() => {
  mobile.removeEventListener('change',onMedia)
  window.removeEventListener('keydown',shortcut)
})
</script>
<template>
<header class="mobile-bar" :inert="drawer">
  <button ref="menu" class="bare" aria-label="展开导航" aria-controls="navigation" :aria-expanded="drawer" @click="drawer=true"><Menu :size="20"/></button>
  <div class="brand"><img :src="me?.brand.logo||mark" width="24" height="24" alt=""><Wordmark v-if="me?.brand.name==='MatchGrid'"/><span v-else class="ellipsis">{{me?.brand.name}}</span></div>
  <div id="role-space" v-show="!wide&&!drawer&&me&&me.grants.length>1"/>
  <button class="bare" aria-label="搜索" @click="openSearch"><Search :size="19"/></button>
</header>
<header class="workspace-bar" :class="{'with-wait':waitingBar}" :inert="drawer">
  <div class="tools">
    <WaitTrack v-if="waitingBar"/>
    <div class="trail work-brand" v-else-if="home">
      <span class="brand"><Wordmark v-if="me?.brand.name==='MatchGrid'"/><span v-else class="ellipsis">{{me?.brand.name}}</span></span>
      <ChevronRight :size="14"/><span class="ellipsis">{{me?.org}}</span>
    </div>
    <div class="trail" v-else>
      <button class="brand" :title="me?.brand.name" :aria-label="me?.brand.name" @click="go('/workbench')">
        <Wordmark v-if="me?.brand.name==='MatchGrid'"/><span v-else class="ellipsis">{{me?.brand.name}}</span>
      </button>
      <ChevronRight :size="14"/>
      <button class="link" @click="go('/'+section)">{{menus[section]}}</button>
      <template v-if="item"><ChevronRight :size="14"/>{{section==='jobs'?'岗位详情':'候选人详情'}}</template>
    </div>
    <div class="personal">
      <button class="find-control" :title="searchLabel+' · '+(mac?'⌘ K':'Ctrl K')" aria-label="打开全局搜索" @click="openSearch">
        <Search :size="19"/><span v-if="home&&!waitingBar">{{searchLabel}}</span><kbd>{{mac?'⌘ K':'Ctrl K'}}</kbd>
      </button>
      <div id="session-space"/>
    </div>
  </div>
</header>
<div v-if="drawer" class="shade" @click="drawer=false"/>
<aside ref="nav" id="navigation" class="sidebar" :role="drawer?'dialog':undefined" :aria-modal="drawer||undefined" aria-label="工作台导航">
  <div class="brand-row">
    <button class="brand" :title="me?.brand.name" :aria-label="me?.brand.name" @click="go('/workbench')">
      <img :src="me?.brand.logo||mark" width="32" height="32" alt="">
      <Wordmark v-if="me?.brand.name==='MatchGrid'"/><span v-else class="ellipsis">{{me?.brand.name}}</span>
    </button>
    <button class="bare close-nav" aria-label="关闭导航" @click="drawer=false"><X :size="20"/></button>
  </div>
  <button class="find-control" :title="searchLabel" aria-label="打开全局搜索" @click="openSearch"><Search :size="16"/><span>搜索</span><kbd>{{mac?'⌘ K':'Ctrl K'}}</kbd></button>
  <nav aria-label="招聘导航">
    <div v-for="g in sections" :key="g.label" class="nav-group">
      <small>{{g.label}}</small>
      <button v-for="key in g.keys" :key="key" :title="menus[key]" :aria-label="menus[key]"
        :aria-current="section===key?'page':undefined" @click="go('/'+key)">
        <span class="orb"><component :is="icons[key]" :size="17"/></span><span class="nav-title">{{menus[key]}}</span>
        <b v-if="key==='tasks'&&board.total" class="nav-count">{{board.total>99?'99+':board.total}}</b>
        <CheckCheck v-else-if="key==='tasks'&&board.server_time" class="nav-count" :size="15" aria-label="暂无待办"/>
      </button>
    </div>
  </nav>
  <div class="jump" v-if="shortcuts.length">
    <small>快速访问</small>
    <button v-for="j in shortcuts.slice(0,3)" :key="j.id"
        :title="j.title" @click="go('/jobs/'+j.id)">
      <i/><span class="ellipsis">{{j.title||'未命名草稿'}}</span><ChevronRight :size="14"/>
    </button>
    <button class="all-jobs" @click="openSearch" v-if="shortcuts.length>3">查找其他岗位</button>
  </div>
  <button class="bare fold-control" :aria-label="fold?'展开导航':'收起导航'" :title="fold?'展开导航':'收起导航'" @click="emit('fold')">
    <component :is="fold?PanelLeftOpen:PanelLeftClose" :size="19"/>
  </button>
  <Teleport defer to="#session-space" :disabled="!wide">
  <footer v-if="me" class="user">
    <span class="avatar" aria-hidden="true">{{me.name[0]}}</span>
    <div>
      <div class="who"><b class="ellipsis" :title="me.name">{{me.name}}</b><small class="ellipsis" :title="me.brand.name==='MatchGrid'?me.org:me.brand.name">{{me.brand.name==='MatchGrid'?me.org:me.brand.name}}</small></div>
      <Teleport v-if="me.grants.length>1" to="#role-space" :disabled="wide||drawer">
        <select aria-label="办理角色" :value="role" :disabled="changing||busy" @change="switchRole">
          <option v-for="r in me.grants" :key="r" :value="r">{{roles[r]}}</option>
        </select>
      </Teleport>
      <small v-else>{{roles[me.role]}}</small>
    </div>
    <button class="bare" @click="emit('change')" :disabled="changing||busy" title="退出登录" aria-label="退出登录"><LogOut :size="17"/></button>
  </footer>
  </Teleport>
</aside>
<Finder v-if="find" @close="find=false"/>
</template>
<style scoped>
.mobile-bar,.close-nav{display:none}
.sidebar{position:fixed;inset:0 auto 0 0;width:var(--rail);height:100dvh;overflow:auto;z-index:5;display:flex;flex-direction:column;background:var(--surface);border-right:1px solid var(--line);padding:0 14px;overscroll-behavior:contain}
.sidebar button:not(.avatar){background:transparent;border:none;min-width:0;justify-content:flex-start;gap:11px}
.sidebar button:enabled:hover{background:var(--page)}
.brand-row,.who,.user{display:flex;align-items:center;gap:8px;justify-content:space-between}
.brand-row{padding:24px 0 22px 9px}
.sidebar .brand{padding:0;color:var(--ink)}
.sidebar .brand:hover{background:transparent}
.brand img{object-fit:contain;flex:none}
.brand-row .bare,.user .bare{flex:none;color:var(--sub);justify-content:center!important}
.sidebar .find-control{color:var(--sub);border:1px solid var(--line)!important;background:var(--page)!important;padding:6px 10px;height:36px;font-size:13px}
.find-control kbd{margin-left:auto;font:inherit;font-size:11px}
.nav-group,.jump{display:grid;grid-template-columns:minmax(0,1fr);gap:3px;margin-top:28px}
.nav-group>small,.jump>small{font-weight:500;padding:0 12px 7px}
.nav-group button,.jump button{width:100%;padding:0 12px;height:36px;color:var(--text-secondary);font-weight:460}
.sidebar nav [aria-current=page]{background:var(--active);color:var(--ink);font-weight:610}
.nav-count,.jump svg{margin-left:auto;color:var(--sub);font-size:12px}
.jump button{font-size:13px;height:33px;color:var(--sub)}
.jump i{height:6px;width:6px;background:var(--border);border-radius:50%;flex:none}
.jump svg{opacity:0}
.jump button:is(:focus-visible,:hover) svg{opacity:1}
.jump{margin-bottom:32px}
.user{margin-top:auto;border-top:1px solid var(--line);padding:17px 3px 20px;gap:10px}
.user>div{flex:1;min-width:0}
.who{justify-content:flex-start;line-height:1.4}
.who b{max-width:60%}
.user select{height:26px;min-height:26px;width:auto;background:transparent;border:0;padding:0;font-size:12px;color:var(--sub)}
.user .avatar{opacity:1;color:var(--ink);cursor:default}
@media(max-width:1049px){
  .mobile-bar{display:flex;align-items:center;justify-content:space-between;position:sticky;top:0;z-index:3;height:54px;border-bottom:1px solid var(--line);padding:0 10px;background:var(--surface)}
  .mobile-bar .brand{font-size:16px;min-width:0;max-width:70%}
  .mobile-bar:has(#role-space select) .brand{margin-right:auto;padding-right:5px}
  #role-space{flex:none}
  #role-space select{min-height:44px;max-width:112px;width:auto;padding:0 2px;background:transparent;border:0;font-size:13px;color:var(--link)}
  .mobile-bar .bare{flex:none}
  .mobile-bar .bare,.close-nav{width:44px;height:44px}
  .sidebar,.fold-control{display:none}
  .close-nav{display:flex;justify-content:center!important}
  .drawer .sidebar{display:flex;width:min(330px,100vw)}
  .brand-row{padding:14px 0 14px 10px}
  .shade{position:fixed;inset:0;background:var(--overlay);z-index:4}
  .nav-group button,.jump button,.sidebar .find-control,.user select{height:44px}
  .user .avatar{pointer-events:none}
}
@media(max-width:499px){.drawer .sidebar{width:100vw}}
@media(max-width:379px){
  .mobile-bar:has(#role-space select){padding-inline:4px}
  .mobile-bar:has(#role-space select) .brand{font-size:14px;gap:5px}
  #role-space select{font-size:12px}
}

.workspace-bar{margin-left:var(--rail)}
.tools{display:flex;align-items:center;gap:clamp(16px,2.2vw,38px);max-width:1580px;margin:auto;padding:22px var(--pad) 0;min-height:80px}
.tools:has(.trail){min-height:68px}
.trail,.personal,.find-control{display:flex;gap:12px;align-items:center}
.personal{margin-left:auto;flex:none}
.trail{color:var(--sub);font-size:13px}
.trail .brand{font-size:17px;color:var(--ink);border:0;background:none;padding:0;max-width:230px}
.trail .link{color:inherit}
.trail svg{color:#888983}
.personal .find-control{height:44px;border-radius:999px;padding:0 15px;border:none}
.personal .find-control:hover,.personal .user .bare:hover{background:var(--active)}
.personal .find-control kbd{font-size:11px;color:var(--sub)}
.personal .user{margin:0;padding:0;border:0;gap:10px}
.personal .who{min-width:0}
.personal .who b{max-width:84px}
.personal .who small{max-width:90px}
.personal .avatar{background:var(--accent-soft);color:var(--link);width:42px;height:42px;font-size:16px}
.personal .user select{display:block;color:var(--text-secondary);height:22px;min-height:22px;max-width:110px}
.personal .user .bare{border-radius:50%}
.tools:has(.work-brand){padding-top:14px;min-height:62px}
.work-brand{min-width:0}
.work-brand .brand{min-width:0;max-width:280px}
.tools:has(.work-brand) .personal .find-control{width:clamp(280px,25vw,410px);justify-content:start;font-size:13px;color:var(--sub);gap:9px;padding-inline:15px;border:1px solid var(--line)}
.tools:has(.work-brand) .find-control kbd{display:block;margin-left:auto}
.tools:has(.work-brand) .who small{display:none}
@media(min-width:1050px){
  .sidebar{background:none;border:0;padding:0 6px 20px;align-items:center;gap:0;scrollbar-width:thin}
  .brand-row{flex-direction:column;gap:0;width:100%;padding:26px 0 0}
  .sidebar .brand-row .brand,.sidebar .brand-row .brand:enabled:hover{width:46px;height:46px;padding:0;min-height:46px;background:transparent;justify-content:center}
  .sidebar .brand span,.sidebar .find-control,.nav-group>small,.jump{display:none}
  nav{margin:auto 0;display:grid;gap:10px;padding:28px 0;width:100%}
  .nav-group{margin:0;gap:10px}
  .sidebar .nav-group button{position:relative;gap:4px;width:100%;height:auto;flex-direction:column;justify-content:center;padding:0;font-size:13px;border-radius:0;color:var(--sub)}
  .sidebar .nav-group button:enabled:hover,.sidebar nav button[aria-current]{background:transparent;color:var(--ink)}
  .nav-group .orb{display:grid;place-items:center;width:43px;height:43px;border-radius:50%;color:var(--ink)}
  .nav-group button:enabled:hover .orb{background:var(--active)}
  .nav-group button[aria-current] .orb,.nav-group button[aria-current]:hover .orb{background:var(--signal);color:white}
  .nav-group .orb svg{width:21px;height:21px}
  .nav-count{position:absolute;top:0;left:calc(50% + 15px);transform:translateX(-50%);display:grid;place-items:center;background:var(--navy);padding:0 4px;min-width:16px;height:16px;font-size:11px;border-radius:999px;color:white;font-weight:620}
  svg.nav-count{display:none}
  .fold :is(.nav-title,.nav-count){display:none}
  .sidebar .fold-control{min-height:44px;width:44px;justify-content:center;color:var(--ink);border-radius:50%}
  .sidebar .fold-control:hover{background:var(--active)}
}
@media(min-width:1050px) and (max-height:865px){
  .tools:has(.track){min-height:71px;padding-top:13px}
  .brand-row{padding-top:19px}
}
@media(min-width:1050px) and (max-height:650px){
  .nav-group .orb{width:35px;height:35px}
  .nav-group,nav{gap:6px}
  nav{padding:15px 0}
  .brand-row{padding-top:12px}
}
@media(min-width:1050px) and (max-width:1299px){
  .tools{gap:16px}
  .personal .who small,.personal .find-control kbd{display:none}
  .personal .find-control{width:44px;padding:0}
  .personal,.personal .user{gap:8px}
}
@media(max-width:1049px){
  /* 缩窗时先由媒体查询隐藏桌面工具栏，避免等到下一帧身份控件移动后再收窄。 */
  .workspace-bar:not(.with-wait),.workspace-bar .personal{display:none}
  .workspace-bar{margin-left:0}
  .tools{min-height:auto;padding:16px var(--pad) 0}
  .mobile-bar{border:0;background:var(--page)}
  .sidebar nav button[aria-current]{background:var(--ink);color:white}
  .sidebar nav button[aria-current] .nav-count{color:white}
  .sidebar nav button[aria-current]:hover{color:var(--ink)}
  .fold-control{display:none}
  .orb{display:inline-flex}
  .user .who{min-width:0}
}
@media(min-width:960px) and (max-width:1049px) and (max-height:865px){
  .tools:has(.track){padding-top:0}
}
@media(max-width:639px){
  .tools{padding-top:2px}
}
@media(prefers-reduced-motion:no-preference){
  .nav-group .orb{transition:background .22s,color .22s,transform .25s var(--spring)}
  .nav-group button:enabled:hover .orb{transform:scale(1.06)}
  .nav-group button:enabled:active .orb{transform:scale(.93)}
  .sidebar,.workspace-bar{transition:width .34s var(--ease),margin .34s var(--ease)}
  .drawer .sidebar{animation:open-nav .27s var(--ease)}
  @keyframes open-nav{from{transform:translateX(-100%)}}
}
</style>
