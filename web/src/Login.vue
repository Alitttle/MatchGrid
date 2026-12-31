<script setup lang="ts">
import {computed, onMounted, reactive, ref} from 'vue'
import {AlertCircle, ArrowLeft, ArrowRight, Eye, EyeOff, LoaderCircle, LockKeyhole, UserRound} from 'lucide-vue-next'
import {api} from './api'
import {clear, error, startSession} from './store'
import mark from './site/mark.svg'
import Wordmark from './site/Wordmark.vue'

const account = ref(''), password = ref(''), busy = ref(false), show = ref(false), caps = ref(false)
const username = ref<HTMLInputElement>(), key = ref<HTMLInputElement>()
const touched = reactive({account:false, password:false})
const invalidAccount = computed(() => touched.account && !account.value.trim())
const invalidPassword = computed(() => touched.password && !password.value)
const admin = location.pathname === '/admin'
function checkCaps(e:KeyboardEvent | MouseEvent) {caps.value = e.getModifierState('CapsLock')}
onMounted(() => {
  document.title = (admin?'平台管理登录':'登录招聘工作台')+' · MatchGrid'
  if (matchMedia('(pointer:fine)').matches) username.value?.focus({preventScroll:true})
})
async function login() {
  if (busy.value) return
  clear()
  touched.account = touched.password = true
  if (invalidAccount.value) return username.value?.focus()
  if (invalidPassword.value) return key.value?.focus()
  busy.value = true
  try {
    const user = await api('/login', {username:account.value.trim(),password:password.value})
    password.value = ''
    await startSession(user)
  } catch(e:any) {error.value = e.message}
  finally {busy.value = false}
}
</script>
<template>
<section class="auth" aria-label="登录 MatchGrid">
  <main class="auth-panel">
    <a class="brand" href="/" aria-label="MatchGrid 官网"><img :src="mark" width="31" alt=""><Wordmark/></a>
    <form class="auth-form" novalidate @submit.prevent="login">
      <h1>{{admin?'登录平台管理':'登录招聘工作台'}}</h1>
      <p class="sub">{{admin?'使用平台管理员账号继续。':'使用企业分配的账号，继续处理招聘待办。'}}</p>
      <label for="login-account">账号</label>
      <div class="field" :class="{invalid:invalidAccount}">
        <UserRound :size="18"/>
        <input id="login-account" ref="username" v-model="account" name="username" type="text" autocomplete="username"
          autocapitalize="none" spellcheck="false" placeholder="请输入账号" required :disabled="busy"
          :aria-invalid="invalidAccount||!!error" :aria-describedby="invalidAccount?'login-account-msg':error?'login-error':undefined"
          @input="clear" @blur="touched.account=true">
      </div>
      <p id="login-account-msg" class="field-note danger" :class="{show:invalidAccount}" role="alert">{{invalidAccount?'请输入账号':''}}</p>
      <label for="login-password">密码</label>
      <div class="field" :class="{invalid:invalidPassword}">
        <LockKeyhole :size="18"/>
        <input id="login-password" ref="key" v-model="password" :type="show?'text':'password'" name="password"
          autocomplete="current-password" placeholder="请输入密码" required :disabled="busy"
          :aria-invalid="invalidPassword||!!error" :aria-describedby="error?'login-error':invalidPassword||caps?'login-password-note':undefined"
          @input="clear" @blur="touched.password=true;caps=false" @keydown="checkCaps" @keyup="checkCaps" @click="checkCaps">
        <button type="button" class="bare eye" :aria-label="show?'隐藏密码':'显示密码'" :title="show?'隐藏密码':'显示密码'"
          :disabled="busy" @click="show=!show"><component :is="show?EyeOff:Eye" :size="18"/></button>
      </div>
      <p v-if="error" id="login-error" class="field-note danger show" role="alert"><AlertCircle :size="15"/> {{error}}</p>
      <p v-else id="login-password-note" class="field-note" aria-live="polite" :class="{danger:invalidPassword,late:!invalidPassword,show:invalidPassword||caps}">{{invalidPassword?'请输入密码':caps?'大写锁定已开启，请留意密码大小写。':''}}</p>
      <button class="primary auth-submit" type="submit" :disabled="busy">
        {{busy?'登录中…':'登录'}}<LoaderCircle v-if="busy" class="spin" :size="17"/><ArrowRight v-else :size="17"/>
      </button>
      <small>{{admin?'忘记密码请联系平台负责人。':'忘记密码或没有账号？请联系企业管理员。'}}</small>
    </form>
    <footer class="line auth-foot"><a href="/"><ArrowLeft :size="15"/>返回官网</a><span>仅限授权人员访问</span></footer>
  </main>
</section>
</template>
<style scoped>
.auth{
  --brand:#285ee8;
  --ink:#162e53;
  --sub:#546983;
  --line:#e0e8f4;
  --border:#cbd8eb;
  --primary:var(--brand);
  --primary-hover:#194bc5;
  --word-ink:var(--ink);
  display:grid;
  place-items:center;
  min-height:100dvh;
  background:#f4f7fb;
  color:var(--ink);
  padding:32px 20px;
}
.auth-panel{width:min(100%,456px);min-width:0}
.auth .brand{width:fit-content;margin:0 auto 27px;color:inherit;font-size:21px}
.auth .brand img{width:34px;height:34px}
.auth a{text-decoration:none}
.auth-form{padding:36px 40px 30px;border:1px solid var(--line);border-radius:22px;background:white}
.auth-form h1{font-size:26px;letter-spacing:-.025em;line-height:1.35;font-weight:660}
.auth-form .sub{margin:9px 0 27px;line-height:1.55}
.auth-form label{margin:0 0 8px;font-weight:550}
.field{display:flex;gap:10px;align-items:center;padding:0 13px;border:1px solid var(--border);border-radius:11px;color:var(--sub);height:46px;background:white}
.field>svg{flex:none}
.field input{border:0;padding:0;outline:0;height:100%;color:var(--ink);box-shadow:none;background:none}
.field input:focus-visible{outline:0}
.field:focus-within{border-color:var(--brand);outline:3px solid var(--soft);color:var(--link)}
.field.invalid{border-color:var(--red)}
.field-note{font-size:13px;margin-top:4px;min-height:20px;line-height:20px}
.auth-form .field-note+label{margin-top:1px}
.eye{margin-right:-10px;flex:none;border-radius:10px}
.auth-submit{width:100%;min-height:46px;margin:5px 0 18px;font-size:15px;border-radius:999px;gap:9px}
.auth-form small{display:block;text-align:center;font-size:13px}
.auth-panel footer{padding:14px 10px 0}
.auth-panel footer,.auth-panel footer a{font-size:13px;color:var(--sub)}
.auth-panel footer a{display:flex;align-items:center;gap:6px;min-height:36px}
.auth-panel footer a:hover{color:var(--link)}
@media(max-width:500px){
  .auth{background:white;padding:24px;align-items:start}
  .auth .brand{margin:clamp(14px,7dvh,64px) 0 clamp(30px,7dvh,62px)}
  .auth-form{border:0;padding:0}
  .auth-form h1{font-size:25px}
  .auth-form small{font-size:12px}
  .auth-panel footer{padding:32px 0 0}
  .auth-panel footer a{min-height:44px}
  .auth-panel footer,.auth-panel footer a{font-size:12px}
}
@media(max-height:680px){
  .auth{padding-block:16px}
  .auth .brand{margin-block:4px 22px}
  .auth-panel footer{padding-top:10px}
}
@media(prefers-reduced-motion:no-preference){
  .field{transition:border-color .16s ease-out,outline-color .16s ease-out}
  .auth-submit svg:not(.spin){transition:transform .18s ease-out}
  .auth-submit:enabled:hover svg{transform:translateX(3px)}
  .auth-submit:enabled:active{transform:scale(.988)}
}
</style>
