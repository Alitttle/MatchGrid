<script setup lang="ts">
import {onMounted, onUnmounted, ref} from 'vue'
import {Menu,X} from 'lucide-vue-next'
import Wordmark from './Wordmark.vue'
import mark from './mark.svg'
import { navigation as links } from './navigation'

const header = ref<HTMLElement>()
const toggle = ref<HTMLButtonElement>()
const menu = ref(false)
const compact = ref(false)
const current = ref(-1)
let frame = 0
let sections: (HTMLElement|null)[] = []
function updatePosition(){
  frame=0
  if (menu.value && window.matchMedia('(min-width:961px)').matches) menu.value=false
  // 两个阈值避免在收缩临界位置反复切换。
  compact.value = window.scrollY > (compact.value ? 12 : 48)
  const line = Math.max(90, Math.min(window.innerHeight * .28, 200))
  current.value = sections.findIndex(el=>{
    if(!el)return false
    const rect=el.getBoundingClientRect()
    return rect.top<=line && rect.bottom>line
  })
}
function schedule(){
  if(!frame)frame=requestAnimationFrame(updatePosition)
}
function outside(event:Event){
  if(!header.value?.contains(event.target as Node))menu.value=false
}
function escape(){
  if(menu.value){menu.value=false;toggle.value?.focus()}
}
onMounted(()=>{
  sections=links.map(([key])=>document.getElementById(key))
  updatePosition()
  window.addEventListener('scroll',schedule,{passive:true})
  window.addEventListener('resize',schedule)
  document.addEventListener('pointerdown',outside)
  document.addEventListener('focusin',outside)
})
onUnmounted(()=>{
  cancelAnimationFrame(frame)
  window.removeEventListener('scroll',schedule)
  window.removeEventListener('resize',schedule)
  document.removeEventListener('pointerdown',outside)
  document.removeEventListener('focusin',outside)
})
</script>
<template>
  <header ref="header" class="top" :class="{compact}" @keydown.esc="escape">
    <div class="wrap bar">
      <a class="brand" href="#home" @click="menu=false"><img :src="mark" width="36" height="36" alt=""><Wordmark/></a>
      <button ref="toggle" class="menu" type="button" aria-controls="navigation" :aria-expanded="menu" :aria-label="menu?'关闭菜单':'打开菜单'" @click="menu=!menu"><X aria-hidden="true" v-if="menu"/><Menu v-else aria-hidden="true"/></button>
      <nav id="navigation" aria-label="官网导航" :class="{open:menu}" @click="menu=false">
        <a v-for="([key,label],i) in links" :key="key" :href="'#'+key"
           :aria-current="current===i?'location':undefined">{{label}}</a>
      </nav>
      <a class="login" href="/workbench" @click="menu=false">登录工作台</a>
    </div>
  </header>
</template>
<style scoped>
/* 顶部固定占位，只收拢导航，不移动正文。 */
.top {position:sticky;top:0;z-index:5;height:var(--bar-height);pointer-events:none}
.top::before {content:"";position:absolute;inset:0;background:white}
.bar {position:relative;pointer-events:auto;height:100%;display:grid;align-items:center;grid-template-columns:1fr auto 1fr;font-weight:500}
.brand {justify-self:start;transform-origin:left center}
.compact::before {
  inset:8px max(18px,50% - 568px) 4px;border-radius:38px;
  box-shadow:0 0 0 1px #173e7810,0 6px 24px #173e781a; /* taste-skill-ignore 悬浮导航 */
}
.compact .bar {width:min(1092px,100% - 80px);height:64px;transform:translateY(8px)}
.compact .brand {transform:scale(.88)}
.menu {display:none}
#navigation {display:flex;gap:2px;background:var(--wash);padding:4px;border-radius:40px}
#navigation a {padding:8px clamp(16px,1.6vw,26px);border-radius:24px;white-space:nowrap;line-height:1.5}
#navigation a:is(:hover,:focus-visible,[aria-current]) {color:var(--brand-primary-hover);background:#e4edff}
.login {justify-self:end;display:inline-flex;align-items:center;justify-content:center;min-height:42px;padding:0 24px;background:var(--blue);color:white;border-radius:30px;white-space:nowrap}
.login:hover {background:var(--brand-primary-hover)}
@media(prefers-reduced-motion:no-preference){
  .top::before {transition:inset .36s var(--ease),border-radius .28s,box-shadow .25s}
  .bar {transition:width .36s var(--ease),height .3s,transform .3s}
  .brand {transition:transform .36s var(--spring)}
  #navigation {transition:background-color .2s}
}
@media(min-width:961px){.compact #navigation {background:transparent}}
@media(max-width:1120px){
  .bar {font-size:15px}
  #navigation a {padding-inline:12px}
}
@media(max-width:960px){
  .bar {display:flex;gap:10px}
  .compact::before {inset:7px 12px 4px}
  .compact .bar {width:calc(100% - 48px);height:54px;transform:translateY(7px)}
  .login {margin-left:auto;padding-inline:18px;min-height:38px}
  .menu {display:grid;place-items:center;width:44px;height:44px;order:3;border-radius:50%;-webkit-tap-highlight-color:transparent}
  .menu:active {background:var(--tint)}
  #navigation {display:none;position:absolute;top:calc(100% + 6px);right:0;width:min(320px,100%);background:white;border-radius:18px;
    padding:10px;max-height:calc(100dvh - 90px);overflow:auto;box-shadow:0 12px 36px #102f5826} /* taste-skill-ignore 展开的移动菜单 */
  #navigation.open {display:grid}
  #navigation a {padding:12px 14px;border-radius:10px}
}
@media(max-width:460px){
  .bar {gap:6px}
  .login {padding-inline:13px;font-size:14px}
}
@media(max-width:374px){
  .bar {gap:2px}
  .login {padding-inline:10px}
  .compact::before {inset-inline:6px}
  .compact .bar {width:calc(100% - 36px)}
}
@media(max-width:319px){
  .menu {width:40px}
  .compact .bar {width:calc(100% - 26px)}
}
</style>
