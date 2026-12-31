<script setup lang="ts">
import {computed, defineAsyncComponent, onMounted, ref} from 'vue'
import {AlertCircle, CheckCircle2, LogOut, RefreshCw, X} from 'lucide-vue-next'
import {api, roles} from './api'
import {board, busy, canLeave, clear, dirty, drawer, endSession, error, installNavigation,
        item, load, loadFailed, loading, me, report, role, section, startSession, toast} from './store'
import Login from './Login.vue'
import Navigation from './components/Navigation.vue'
import SessionGuard from './components/SessionGuard.vue'
import Board from './Board.vue'
import mark from './site/mark.svg'
import Wordmark from './site/Wordmark.vue'

const Job = defineAsyncComponent(() => import('./Job.vue'))
const Candidate = defineAsyncComponent(() => import('./Candidate.vue'))
const Platform = defineAsyncComponent(() => import('./Platform.vue'))
const Admin = defineAsyncComponent(() => import('./Admin.vue'))
const booting = ref(true), changing = ref(false), fold = ref(false)
const brand = computed(() => me.value?.brand)
installNavigation()

async function change(value?: string) {
  if (changing.value || busy.value || !canLeave()) return
  changing.value = true
  try {
    if (value) {
      await startSession(await api('/session/active-role',{role:value}), true)
    } else {
      await api('/session',undefined,'DELETE')
      endSession()
      history.replaceState(history.state, '', '/workbench')
      document.title = '登录 · MatchGrid'
    }
  } catch (e) { report(e) }
  finally { changing.value = false }
}
onMounted(async () => {
  try { await startSession(await api('/session')) }
  catch(e:any) {
    if (e.status !== 401) report(e)
  } finally { booting.value = false }
})
</script>

<template>
<SessionGuard/>
<div v-if="booting" class="booting" role="status"><img :src="mark" width="28" alt="">正在打开工作台…</div>
<Login v-else-if="!me" />
<div v-else-if="role==='admin'||section==='admin'" class="admin-shell">
  <div class="admin-ceiling">
    <header class="admin-bar">
      <div class="brand"><img :src="mark" width="28" height="28" alt=""><Wordmark/></div>
      <div v-if="section==='admin'&&me.is_super_admin" id="platform-menu" class="admin-menu"/>
      <div v-else-if="section!=='admin'" id="rule-menu" class="admin-menu"/>
      <div class="account">
        <span class="avatar" aria-hidden="true">{{me.name[0]}}</span>
        <div>
          <b class="ellipsis">{{me.name}}</b>
          <small>{{me.is_super_admin?'平台超管':roles[me.role]||'评分规则管理员'}}</small>
        </div>
        <span v-if="dirty" class="pending-dot" title="有未保存的修改"><span class="sr-only">有未保存的修改</span></span>
        <a v-if="me.is_super_admin&&section!=='admin'" href="/admin">平台管理</a>
        <button class="bare" @click="change()" title="退出登录" aria-label="退出登录" :disabled="changing||busy"><LogOut :size="17"/></button>
      </div>
    </header>
  </div>
  <p class="error" v-if="error" role="alert">{{error}}</p>
  <Platform v-if="section==='admin'&&me.is_super_admin"/>
  <div v-else-if="section==='admin'" class="admin-main"><h1>仅平台超管可访问</h1><a href="/workbench">返回工作台</a></div>
  <div v-else class="admin-main"><Admin/></div>
</div>
<div v-else class="shell" :class="{fold,drawer}" :style="{'--brand':brand?.color,'--word-blue':brand?.color}">
  <a class="skip" href="#workspace" @click.prevent="($refs.workspace as HTMLElement).focus()">跳至正文</a>
  <Navigation :fold="fold" :changing="changing" @fold="fold=!fold" @change="change"/>
  <div v-if="toast" class="toast" role="status"><CheckCircle2 :size="17"/>{{toast}}</div>
  <main ref="workspace" id="workspace" tabindex="-1" :inert="drawer || changing" :aria-busy="loading">
    <div class="content stack">
      <div v-if="error" class="error line" role="alert">
        <span><AlertCircle :size="16"/> {{error}} <small v-if="!loadFailed&&board.server_time&&!item">列表仍显示上次读取的数据。</small></span>
        <button v-if="loadFailed||!item" :disabled="busy" @click="canLeave()&&load()"><RefreshCw :size="14"/>重新加载</button>
        <button v-else class="bare" aria-label="关闭提示" @click="clear"><X :size="16"/></button>
      </div>
      <div v-if="loading" class="skeleton" role="status"><span class="sr-only">正在加载…</span><i/><i/><div v-for="n in 5" :key="n"><i/><i/><i/></div></div>
      <template v-else-if="!loadFailed">
        <Job v-if="item&&section==='jobs'" :key="item.id"/>
        <Board v-else-if="!item" :key="section"/>
        <Candidate v-else :key="item.id"/>
      </template>
    </div>
  </main>
</div>
</template>
