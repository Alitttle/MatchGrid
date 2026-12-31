<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {ArrowRight,Check,ImagePlus,LayoutDashboard,ListChecks,UsersRound} from 'lucide-vue-next'
import {api,type Row} from '../api'
import {me} from '../store'
import mark from '../site/mark.svg'
import Wordmark from '../site/Wordmark.vue'
const props=defineProps<{tenant:Row}>()
const emit=defineEmits<{rules:[]}>()
const saved=ref({...props.tenant}),brand=ref({...props.tenant})
const err=ref(''),savedOk=ref(false),pending=ref(false)
const logoInput=ref<HTMLInputElement>()
const modified=computed(()=>JSON.stringify(saved.value)!==JSON.stringify(brand.value))
const colors=['#2563EB','#E35B16','#087963','#7855BD','#BD3553','#191917']
const brandInput=ref<HTMLInputElement>(), restriction=ref<HTMLTextAreaElement>(), costInput=ref<HTMLInputElement>()
const terms=computed(()=>String(brand.value.blocked||'').split(/\r?\n/).filter(x=>x.trim()))
const rates=computed(()=>[brand.value.input_rate,brand.value.output_rate].filter(x=>x!=null&&x!==''))
const stats=computed(()=>[
  {label:'配置版本',value:'V'+saved.value.rev},
  {label:'限制词',value:terms.value.length},
  {label:'已填单价',value:rates.value.length+'/2'}
])
const changes=[
  {name:'工作台',keys:['name','color','logo']},
  {name:'限制词',keys:['blocked']},
  {name:'单价',keys:['input_rate','output_rate']}
] 
const isChanged=(keys:string[])=>keys.some(k=>brand.value[k]!==saved.value[k])
const changeNames=computed(()=>changes.filter(t=>isChanged(t.keys)).map(t=>t.name))
const summary=computed(()=>[brand.value.name||'未填写', terms.value.length+' 条',rates.value.length?'已填 '+rates.value.length+' / 2':'未填单价'])
function jump(index:number){
  const node=[brandInput.value,restriction.value,costInput.value][index]
  node?.focus({preventScroll:true})
  node?.scrollIntoView({block:'center',behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth'})
}
defineExpose({modified,pending,stats,jump})
watch(brand,()=>{savedOk.value=false},{deep:true,flush:'sync'})
function reset() {
  brand.value={...saved.value}
  err.value=''
  if (logoInput.value) logoInput.value.value=''
}
function chooseLogo(ev:Event){
  const f=(ev.target as HTMLInputElement).files?.[0]
  if(!f||pending.value)return
  if(logoInput.value) logoInput.value.value=''
  if(f.size>102400||!['image/png','image/jpeg','image/webp'].includes(f.type)){
    err.value='请选择不超过 100 KB 的 PNG、JPG 或 WebP 图片。'
    return
  }
  pending.value=true
  const reader=new FileReader()
  reader.onerror=()=>{pending.value=false;err.value='图片读取失败，请重新选择。'}
  reader.onload=async()=>{
    const img=new Image()
    img.src=String(reader.result)
    try {
      await img.decode()
      brand.value.logo=String(reader.result)
      err.value=''
    } catch {err.value='图片无法打开，请检查格式。'}
    finally{pending.value=false}
  }
  reader.readAsDataURL(f)
}
async function save(){
  if (pending.value||!modified.value) return
  if (!brand.value.name.trim()) {err.value='请填写企业显示名。';return}
  if(!confirm('保存企业品牌、限制词和后续分析单价？已生效岗位不受影响。')) return
  pending.value=true
  err.value=''
  try {
    const result=await api('/platform/tenant',brand.value)
    saved.value={...result.tenant}
    reset()
    const {name,color,logo}=saved.value
    if(me.value)me.value.brand={name,color,logo}
    savedOk.value=true
  } catch(e:any){err.value=e.message}
  finally{pending.value=false}
}
</script>
<template>
<form class="tenant" @submit.prevent="save">
  <section class="card stack workplace">
    <div class="line">
      <h3>企业工作台</h3>
      <span v-if="modified" class="edition"><i/>正在编辑</span>
      <span v-else class="edition saved"><Check :size="14"/>已生效</span>
    </div>
    <div class="fields">
      <div class="stack">
        <label>企业显示名<input ref="brandInput" required maxlength="40" v-model.trim="brand.name" :disabled="pending"></label>
        <div class="palette">
          <span>主题色</span>
          <div class="swatches">
            <button v-for="c in colors" :key="c" type="button" class="swatch" :style="{background:c}"
              :aria-pressed="brand.color.toUpperCase()===c" :aria-label="'使用主题色 '+c" :title="c" :disabled="pending"
              @click="brand.color=c"><Check :size="14" v-if="brand.color.toUpperCase()===c"/></button>
            <label class="color"><input type="color" aria-label="自定义主题色" v-model="brand.color" :disabled="pending"><b>{{brand.color.toUpperCase()}}</b></label>
          </div>
        </div>
      </div>
      <div class="logo">
        <span>企业标志</span>
        <div class="logo-choose">
          <img :src="brand.logo||mark" width="54" height="54" alt="">
          <div>
            <label class="upload"><ImagePlus :size="16"/>选择企业标志
              <input type="file" ref="logoInput" aria-label="选择企业标志" :disabled="pending" accept="image/png,image/jpeg,image/webp" @change="chooseLogo">
            </label>
            <button type="button" class="link" v-if="brand.logo" :disabled="pending" @click="brand.logo='';err=''">恢复默认标志</button>
            <small v-else>PNG、JPG 或 WebP，最大 100 KB</small>
          </div>
        </div>
      </div>
    </div>
  </section>
  <section class="card stack blocked">
    <div class="line">
      <h3>筛选条件限制词</h3>
      <small>{{(brand.blocked||'').length}} / 500</small>
    </div>
    <label>每行填写一个词<textarea aria-label="筛选条件限制词" ref="restriction" :disabled="pending" v-model="brand.blocked" maxlength="500" rows="4" placeholder="例如与岗位无关的个人特征"/></label>
    <small>新建、修订岗位和保存模板时检查，不用于自动淘汰候选人。</small>
  </section>
  <section class="card stack rates">
    <div class="line"><h3>分析用量单价</h3><small>元 / 百万 Token</small></div>
    <label>输入单价<input ref="costInput" aria-label="输入单价（元 / 百万 Token）" type="number" min="0" max="1000000" step="any" :disabled="pending" v-model.number="brand.input_rate" placeholder="留空不估价"></label>
    <label>输出单价<input aria-label="输出单价（元 / 百万 Token）" type="number" min="0" max="1000000" step="any" :disabled="pending" v-model.number="brand.output_rate" placeholder="留空不估价"></label>
    <small>仅估算后续分析费用，历史记录继续使用原单价。</small>
  </section>
  <aside class="monitor">
    <div class="live">
      <div class="line"><h3>工作台预览</h3><span class="live-color"><i :style="{background:brand.color}"/>{{brand.color.toUpperCase()}}</span></div>
      <div class="sample" :style="{'--word-blue':brand.color,'--tint':brand.color}" aria-label="企业工作台外观示例">
        <div class="brand">
          <img :key="brand.logo" :src="brand.logo||mark" width="28" height="28" alt="">
          <Wordmark v-if="brand.name==='MatchGrid'"/><span v-else>{{brand.name||'企业显示名'}}</span>
        </div>
        <div class="mock" aria-hidden="true">
          <span class="tools"><LayoutDashboard :size="16"/><ListChecks :size="16"/><UsersRound :size="16"/></span>
          <div class="demo-tile">
            <b>招聘工作台</b>
            <div><span><i/>当前环节</span><span>进度</span></div>
            <div class="sample-track"><i/></div>
          </div>
        </div>
      </div>
      <small>标志与名称用于导航，主题色用于进度和当前环节。</small>
    </div>
    <div class="card stack check-list">
      <h3>{{modified?'本次修改':'配置概览'}}</h3>
      <div class="changes">
        <button v-for="(t,i) in changes" :key="t.name" type="button" @click="jump(i)">
          <span>{{t.name}}<i v-if="isChanged(t.keys)">已修改</i></span>
          <b class="ellipsis">{{summary[i]}}</b>
        </button>
      </div>
      <button type="button" class="shortcut" @click="emit('rules')">配置评分权重、模型与超时提醒<ArrowRight :size="16"/></button>
    </div>
  </aside>
  <footer class="line" :class="{changed:modified||!!err}">
    <div class="actions">
      <button class="primary" :disabled="pending||!modified"><Check :size="15"/>{{pending?'请稍候…':'保存企业配置'}}</button>
      <button v-if="modified" type="button" :disabled="pending" @click="reset">撤销修改</button>
    </div>
    <p v-if="savedOk" role="status" class="good-text"><Check :size="15"/> 企业配置已保存</p>
    <small v-else-if="modified" role="status">{{changeNames.join('、')}}的修改尚未生效</small>
    <small v-else>保存后，成员下次登录即可看到新外观。</small>
    <p v-if="err" class="error" role="alert">{{err}}</p>
  </footer>
</form>
</template>
<style scoped>
.tenant{display:grid;grid-template-columns:repeat(2,minmax(0,1fr)) minmax(322px,29%);gap:var(--gap);align-items:stretch}
.workplace,footer{grid-column:1/3}
.tenant .card{--gap:15px;padding:clamp(19px,1.7vw,28px)}
.tenant h3{display:flex;align-items:center;gap:13px;line-height:1.3;font-size:18px}
.tenant .workplace h3{font-size:21px}
.tenant input,.tenant textarea{background:#f7f9fc;border:1px solid var(--line);min-height:42px;border-radius:11px}
.tenant input:focus-visible,.tenant textarea:focus-visible{background:white}
.edition,.live-color,.demo-tile span,.sample .brand,.palette .color,.upload,.logo-choose,.swatches,.good-text{display:flex;gap:8px;align-items:center;min-width:0}
.edition{font-size:12px;color:var(--link);background:var(--soft);border-radius:999px;padding:6px 12px}
.edition i,.live-color i,.demo-tile span i{width:7px;height:7px;border-radius:50%;background:var(--signal);flex:none}
.edition.saved{color:var(--good);background:#eaf5ec}
.fields{display:grid;grid-template-columns:minmax(0,1.18fr) minmax(0,1fr);gap:clamp(20px,2vw,44px)}
.logo,.palette{font-weight:510;display:flex;flex-direction:column;gap:7px;min-width:0}
.logo-choose{border:1px dashed #c6d2e1;border-radius:15px;flex:1;justify-content:center;gap:18px;padding:12px}
.logo-choose img{object-fit:contain}
.logo-choose small{display:block;margin-top:6px;font-weight:400}
.logo-choose .link{display:flex}
.upload{width:max-content;max-width:100%;justify-content:center;position:relative;cursor:pointer;min-height:38px;background:var(--ink);color:white;font-size:13px;padding:6px 14px;border-radius:999px}
.upload:hover{background:var(--primary-hover)}
.upload:focus-within{outline:2px solid var(--link);outline-offset:3px}
.upload input{position:absolute;inset:0;opacity:0;width:100%;height:100%;cursor:pointer}
.swatches{flex-wrap:wrap;gap:11px}
.swatches .swatch{border:0;height:28px;width:28px;min-height:28px;padding:0;border-radius:50%;color:white}
.swatches .swatch[aria-pressed=true]{box-shadow:0 0 0 3px white,0 0 0 4px var(--ink)}
.swatches .swatch:enabled:hover{transform:scale(1.07)}
.palette .color{font-size:12px;margin-left:auto;gap:6px;border-radius:999px;padding:0 9px 0 3px;min-height:33px;border:1px solid var(--line);cursor:pointer;position:relative}
.color input{cursor:pointer;padding:0;min-height:25px;height:25px;width:25px;border:0;border-radius:50%;background:none}
.color input::-webkit-color-swatch-wrapper{padding:0}
.color input::-webkit-color-swatch{border:0;border-radius:50%}
.blocked label{flex:1;grid-template-rows:auto minmax(104px,1fr)}
.blocked textarea{height:100%}
.blocked>small,.rates>small{font-size:13px}
.rates>small{margin-top:auto}
.monitor{grid-column:3;grid-row:1 / 4;align-self:start;position:sticky;top:calc(var(--bar) + 15px);display:grid;gap:13px;min-width:0}
.live{background:var(--navy);color:white;padding:clamp(18px,1.55vw,25px);border-radius:var(--r);display:grid;gap:15px}
.live h3{color:white}
.live-color{font-size:12px;color:#cfdef7;letter-spacing:.02em}
.live-color i{width:12px;height:12px;border:1px solid #ffffff70}
.live small{color:#cfdef7}
.sample{background:var(--page);color:var(--ink);border-radius:16px;padding:17px;display:grid;gap:18px}
.sample .brand{width:100%;font-size:17px}
.sample .brand img{object-fit:contain}
.sample .brand span{overflow-wrap:anywhere}
.mock{display:grid;grid-template-columns:30px 1fr;gap:14px}
.mock .tools{flex-direction:column;gap:13px;justify-content:center}
.mock .tools svg:first-child{width:30px;height:30px;padding:7px;border-radius:50%;background:var(--ink);color:white}
.demo-tile{display:grid;gap:12px;background:white;border-radius:12px;padding:13px}
.demo-tile>div{display:flex;gap:5px;align-items:center;justify-content:space-between;font-size:12px;color:var(--sub)}
.demo-tile span i,.sample-track i{background:var(--tint)}
.sample-track{height:6px;border-radius:4px;background:#e1e8f2}
.sample-track i{display:block;width:62%;border-radius:4px;height:100%}
.check-list .shortcut{background:var(--soft);color:var(--link);border:0;min-height:44px;border-radius:999px;padding:10px 15px;justify-content:space-between;font-size:13px;font-weight:605;white-space:normal;text-align:left}
.check-list .shortcut:enabled:hover{background:var(--active)}
.check-list .shortcut:focus-visible{outline:2px solid var(--link)}
.changes{display:grid}
.changes button{display:flex;justify-content:space-between;min-width:0;padding:8px 0;border:0;border-top:1px solid var(--rule);border-radius:0;font-size:13px;text-align:left}
.changes button>span{white-space:nowrap;color:var(--sub)}
.changes button:hover{color:var(--link)}
.changes button i{display:inline-block;font-size:11px;font-style:normal;color:var(--link);padding:3px 6px;margin-left:5px;border-radius:6px;background:var(--soft)}
@media(min-width:960px) and (max-height:865px){
  .tenant .card{--gap:11px;padding-block:16px}
  .live{padding:16px;gap:11px}
  .sample{padding:13px;gap:12px}
  .demo-tile{padding:11px}
  .changes button{min-height:34px;padding-block:6px}
  .monitor{gap:11px}
  .tenant footer{padding-block:10px}
}
@media(min-width:960px) and (max-height:745px),(min-width:960px) and (max-width:1150px) and (max-height:780px){
  .tenant .card.stack{--gap:10px;padding-block:13px}
  .tenant{gap:11px}
  .tenant footer{padding-block:8px}
}
@media(max-width:959px){.monitor .check-list{background:none;box-shadow:none;padding:0}.check-list h3,.changes{display:none}.check-list .shortcut{margin-top:10px}}
footer.changed{position:sticky;box-shadow:0 4px 20px #16366914}
footer{min-width:0;bottom:12px;padding:14px var(--card-pad);border-radius:var(--r);background:white;z-index:2}
footer .error{flex-basis:100%}
footer button{border-radius:999px}
.good-text{color:var(--good);font-size:13px}
@media(min-width:960px) and (max-width:1210px){
  .swatches{gap:9px}
  .palette .color{margin-left:0}
  .logo-choose{flex-direction:column;gap:8px}
  .logo-choose img{height:40px;width:40px}
  .logo-choose>div{display:grid;justify-items:center}
  .tenant h3{font-size:16px;gap:8px}
  .tenant .card{padding:16px}
  .card .line{gap:6px}
}
@media(max-width:959px){
  .tenant{grid-template-columns:repeat(2,minmax(0,1fr))}
  .monitor{grid-column:1/-1;grid-row:2;position:static;display:block}
  .live{grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);align-items:center}
  .sample{grid-area:1/1/3/2;padding:14px;gap:12px}
  .mock{grid-template-columns:25px 1fr}
  .mock .tools{gap:7px}
  .demo-tile{gap:7px}
  .check-list .shortcut{padding:10px 12px}
  .tenant .card{padding:17px}
  .tenant h3{font-size:16px;gap:10px}
  .card .line{gap:6px}
}
@media(max-width:719px){
  .fields{grid-template-columns:1fr}
  .logo-choose{justify-content:flex-start}
  .monitor{display:block}
  .live{display:flex;flex-direction:column;align-items:stretch;gap:10px}
  .sample{padding:14px;display:flex;align-items:center;flex-wrap:wrap}
  .mock{width:100%}
  .mock .tools svg:nth-child(n+2){display:none}
  .demo-tile{padding:10px}
  .demo-tile b{display:none}
  .blocked,.rates{grid-column:1/-1}
  footer{bottom:2px}
  .swatches{gap:10px}
  .swatches .swatch{width:31px;height:31px}
  .palette .color{margin-left:0}
  footer small{display:none}
}
@media(max-width:399px){
  .logo-choose{gap:12px}
  .logo-choose img{height:42px;width:42px}
  .swatches{gap:9px}
  .color input{font-size:14px}
  footer{padding:12px}
}
@media(prefers-reduced-motion:no-preference){
  .check-list .shortcut svg{transition:transform .25s var(--ease)}
  .check-list .shortcut:hover svg{transform:translateX(3px)}
  .sample .brand img,.swatch svg{animation:check-in .3s var(--spring)}
  .sample i{transition:background-color .2s}
}
</style>
