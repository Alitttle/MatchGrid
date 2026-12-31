<script setup lang="ts">
// 同源页面共享登录 Cookie。这里只广播“会话有变化”，实际身份始终向服务器读取。
import {nextTick, onMounted, onUnmounted, ref} from 'vue'
import {api, roles, type Account} from '../api'
import {canLeave, dirty, endSession, error, me, message, startSession} from '../store'

const modal=ref<HTMLDialogElement>(), other=ref<Account>(), checking=ref(false), problem=ref('')
const channel='matchgrid-session'
let updates:BroadcastChannel|undefined, revision=0

function clear() {
  modal.value?.close()
  problem.value=''
  other.value=undefined
}
function signedOut() {
  revision++
  clear()
  endSession()
  error.value='其他标签页已退出登录，请重新登录。'
}
async function sync(useNew=false) {
  const previous=me.value
  if (!previous) {clear();return}
  const ticket=++revision
  checking.value=true
  problem.value=''
  try {
    const current:Account=await api('/session')
    if(ticket!==revision||previous!==me.value) return
    const samePerson=current.id===previous.id
    if(samePerson&&current.role===previous.role&&current.is_super_admin===previous.is_super_admin){
      clear()
      me.value=current
      return
    }
    if(samePerson&&dirty.value&&!useNew&&current.grants.includes(previous.role)&&current.role!==previous.role){
      other.value=current
      if(!modal.value?.open) modal.value?.showModal()
      return
    }
    clear()
    endSession()
    await nextTick()
    if (current.is_super_admin) history.replaceState(history.state,'','/admin')
    await startSession(current,!current.is_super_admin)
    message('已同步其他标签页的登录身份')
  }catch(e:any){
    if(ticket!==revision) return
    if(e.status===401){signedOut();return}
    problem.value='未能核对登录状态，请检查网络后重试。'
    if(!modal.value?.open) modal.value?.showModal()
  }finally{if(ticket===revision) checking.value=false}
}
function applyNew(){if(canLeave())sync(true)}
function changed(){updates?.postMessage('changed')}
function restored(e:PageTransitionEvent){if(e.persisted)sync()}
onMounted(()=>{
  try {
    updates=new BroadcastChannel(channel)
    updates.onmessage=()=>sync()
  } catch {/* 不支持跨标签页广播的浏览器仍由服务端逐次检查权限。 */}
  window.addEventListener('matchgrid:session',changed)
  window.addEventListener('pageshow',restored)
})
onUnmounted(()=>{
  updates?.close()
  window.removeEventListener('matchgrid:session',changed)
  window.removeEventListener('pageshow',restored)
})
</script>
<template>
<dialog ref="modal" aria-labelledby="switch-heading" @cancel.prevent>
  <div class="stack">
    <h2 id="switch-heading">其他标签页的登录状态有变化</h2>
    <p v-if="other&&me" role="status">当前角色已切换为{{roles[other.role]||'管理员'}}。本页暂时保留了未提交的内容。在另一页切回{{roles[me.role]||'原角色'}}即可继续填写。</p>
    <p v-if="problem" role="alert" class="error">{{problem}}</p>
    <div class="actions">
      <button v-if="other" :disabled="checking" @click="applyNew">放弃本页填写并切换</button>
      <button class="primary" :disabled="checking" @click="sync()">重新检查</button>
    </div>
  </div>
</dialog>
</template>
