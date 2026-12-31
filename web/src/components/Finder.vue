<script setup lang="ts">
import {computed, nextTick, onMounted, ref, watch} from 'vue'
import {CornerDownLeft, Search, X} from 'lucide-vue-next'
import {allowedMenu, board, detail, go, menus, role} from '../store'
import type {Row} from '../api'

const emit = defineEmits(['close'])
const dialog = ref<HTMLDialogElement>(), input = ref<HTMLInputElement>()
const query = ref(''), active = ref(0)
const results = computed(() => {
  const q = query.value.trim().toLowerCase()
  const match = (s:string) => s.toLowerCase().includes(q)
  const jobs = board.value.jobs.filter(j=>match([j.title,j.org,...j.assigned].join(' ')))
  const apps = role.value === 'dept' || !q ? [] : board.value.applications.filter(a=>match(a.name+' '+a.job))
  const pages = Object.keys(menus).filter(k=>allowedMenu(k) && match(menus[k]))
  return [
    ...jobs.map(j=>({kind:'岗位',name:j.title||'未命名草稿',sub:j.label+' · '+j.org, run:()=>detail(j)})),
    ...apps.map((a:Row)=>({kind:'候选人',name:a.name,sub:a.job+' · '+a.label,run:()=>detail(a)})),
    ...pages.map(k=>({kind:'页面',name:menus[k],sub:'',run:()=>go('/'+k)}))
  ]
})
onMounted(() => {dialog.value?.showModal();input.value?.focus()})
watch(query,()=>{active.value=0;dialog.value?.querySelector('ul')?.scrollTo(0,0)})
async function move(step:number) {
  const n=results.value.length
  if (!n) return
  active.value=(active.value+step+n)%n
  await nextTick()
  document.getElementById('result-'+active.value)?.scrollIntoView({block:'nearest'})
}
function escape(e:KeyboardEvent) {
  if(e.isComposing)return
  e.preventDefault()
  dialog.value?.close()
}
function choose(i:number) {
  const row=results.value[i]
  if (!row) return
  dialog.value?.close()
  row.run()
}
</script>
<template>
<dialog ref="dialog" class="finder" aria-label="全局搜索" @close="emit('close')" @click.self="dialog?.close()">
  <div>
    <div class="find-input">
      <Search :size="18"/>
      <input ref="input" v-model="query" type="search" role="combobox" :aria-label="role==='dept'?'搜索岗位或页面':'搜索岗位、候选人或页面'" aria-autocomplete="list"
        autocomplete="off" aria-expanded="true" aria-controls="found" :aria-activedescendant="results.length?'result-'+active:undefined"
        :placeholder="role==='dept'?'搜索岗位或页面':'搜索岗位、候选人或页面'"
        @keydown.esc="escape" @keydown.down.prevent="move(1)" @keydown.up.prevent="move(-1)" @keydown.enter="!$event.isComposing&&choose(active)">
      <button class="bare" aria-label="关闭搜索" @click="dialog?.close()"><X :size="17"/></button>
    </div>
    <ul id="found" role="listbox" aria-label="搜索结果">
      <li v-for="(r,i) in results" :id="'result-'+i" :key="i" role="option" :aria-selected="active===i"
        @mousemove="active=i" @click="choose(i)">
        <span class="kind">{{r.kind}}</span><span class="ellipsis">{{r.name}}</span><small class="ellipsis">{{r.sub}}</small>
        <CornerDownLeft v-if="i===active" :size="14"/>
      </li>
    </ul>
    <p class="empty" v-if="!results.length" role="status">没有找到相关记录，换个关键词试试。</p>
    <div class="find-footer line"><small role="status">{{query?results.length+' 个结果':'可直接输入关键词'}}</small><small>↑ ↓ 选择　Enter 打开　Esc 关闭</small></div>
  </div>
</dialog>
</template>
<style scoped>
.finder{margin:min(16vh,120px) auto auto;width:min(580px,94vw);padding:0}
.find-input,li{display:flex;align-items:center;gap:12px;padding:8px 16px;color:var(--sub)}
.find-input{border-bottom:1px solid var(--line)}
.find-input input{box-shadow:none;outline:0;border:0;padding:0;font-size:16px;color:var(--ink)}
ul{margin:0;padding:8px;max-height:52dvh;overflow:auto}
li{border-radius:6px;min-height:44px;cursor:pointer;padding:8px 12px}
li[aria-selected=true]{background:var(--active)}
li span{color:var(--ink);font-weight:520}
li .kind{flex:0 0 3.2em;color:var(--sub);font-size:12px}
li small{margin-left:auto;max-width:46%}
li span:not(.kind){min-width:4em}
li svg{flex:none}
.find-footer{padding:12px 18px;background:var(--page)}
@media(max-width:600px){.finder{margin-top:3dvh}.find-footer small+small{display:none}li{font-size:14px;gap:8px}}
</style>
