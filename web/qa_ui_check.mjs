// QA 验收 UI 检查：登录页状态 / 岗位表单模板与组号回归。
// 使用隔离测试账号运行。通过 QA_PWD 提供密码，可选 QA_BASE 与 QA_OUT。
import {chromium} from 'playwright-core'
import {mkdirSync,writeFileSync} from 'node:fs'
import {fileURLToPath} from 'node:url'
import {dirname,resolve} from 'node:path'

const BASE=process.env.QA_BASE||'http://127.0.0.1:8000'
const password=process.env.QA_PWD
if(!password)throw new Error('请先通过 QA_PWD 提供本机演示环境的临时密码')
if(!['localhost','127.0.0.1','[::1]'].includes(new URL(BASE).hostname))throw new Error('请使用本机隔离测试环境')
const OUT=process.env.QA_OUT?resolve(process.env.QA_OUT):resolve(dirname(fileURLToPath(import.meta.url)),'../qa/automation')
mkdirSync(resolve(OUT,'screenshots'),{recursive:true})
const results=[]
const browser=await chromium.launch({channel:'chrome',headless:true})

async function record(id,name,fn){
  const ctx=await browser.newContext({viewport:{width:1440,height:900}})
  const page=await ctx.newPage()
  const errors=[]; page.on('pageerror',e=>errors.push(e.message))
  try{
    const detail=await fn(page)
    results.push({id,name,status:'passed',detail:detail||'',errors})
    console.log('PASS',id,name,detail||'')
  }catch(e){
    const shot=resolve(OUT,'screenshots',id+'-fail.png')
    await page.screenshot({path:shot,fullPage:true}).catch(()=>{})
    results.push({id,name,status:'failed',detail:String(e.message||e).split('\n')[0],errors,screenshot:shot})
    console.log('FAIL',id,name,String(e.message||e).split('\n')[0])
  }finally{await ctx.close()}
}

async function login(page,who,pw){
  await page.goto(BASE+'/workbench',{waitUntil:'domcontentloaded'})
  await page.waitForTimeout(650)
  await page.getByLabel('账号',{exact:false}).first().fill(who)
  await page.getByLabel('密码',{exact:false}).first().fill(pw)
  await page.getByRole('button',{name:'登录',exact:true}).click()
  await page.getByText('当前有',{exact:false}).first().waitFor({state:'visible',timeout:8000})
}

await record('TC-L05','登录页状态与响应式检查',async page=>{
  await page.goto(BASE+'/workbench',{waitUntil:'domcontentloaded'})
  await page.waitForTimeout(900)
  const focus=await page.evaluate(()=>document.activeElement?.id)
  if(focus!=='login-account')throw new Error('账号框未自动聚焦，actual='+focus)
  const auto=await page.locator('#login-account').getAttribute('autocomplete')
  const autop=await page.locator('#login-password').getAttribute('autocomplete')
  if(auto!=='username'||autop!=='current-password')throw new Error('autocomplete 属性不正确')
  if(await page.getByText('仅限授权人员访问',{exact:false}).count()!==1)throw new Error('“仅限授权人员访问”不是唯一一处')
  const btn=page.locator('.auth-submit')
  const y0=(await btn.boundingBox()).y
  // caps lock synthetic（输入前先模拟 CapsLock 按下，此时不应被空值校验覆盖）
  await page.evaluate(()=>{const el=document.querySelector('#login-password');const ev=new KeyboardEvent('keydown',{key:'A',bubbles:true});ev.getModifierState=()=>true;el.dispatchEvent(ev)})
  await page.waitForTimeout(60)
  const caps=await page.locator('#login-password-note').innerText()
  if(!caps.includes('大写锁定'))throw new Error('大写锁定提示未出现')
  await page.evaluate(()=>{const el=document.querySelector('#login-password');const ev=new KeyboardEvent('keyup',{key:'A',bubbles:true});ev.getModifierState=()=>false;el.dispatchEvent(ev)})
  await btn.click()
  const notes=(await page.locator('.field-note.show').allTextContents()).filter(Boolean)
  if(!notes.includes('请输入账号')||!notes.includes('请输入密码'))throw new Error('空值行内提示缺失: '+JSON.stringify(notes))
  const yEmpty=(await btn.boundingBox()).y
  if(Math.abs(yEmpty-y0)>0.5)throw new Error('空值提示导致按钮位移')
  await page.locator('#login-password').fill('bad-pass')
  await page.locator('#login-account').fill('chen')
  await btn.click()
  await page.getByText('账号或密码错误',{exact:false}).first().waitFor({state:'visible',timeout:6000})
  const yErr=(await btn.boundingBox()).y
  if(Math.abs(yErr-y0)>0.5)throw new Error('失败提示导致按钮位移: '+y0+' -> '+yErr)
  // loading state (delay API)
  await page.route('**/api/v1/login',async route=>{await new Promise(r=>setTimeout(r,500));await route.continue()})
  await page.locator('#login-password').fill(password)
  await page.locator('#login-password').press('Enter')
  await page.waitForTimeout(120)
  const label=(await btn.innerText()).trim()
  if(!label.includes('登录中')||!(await btn.isDisabled()))throw new Error('loading 状态缺失: '+label)
  await page.getByText('当前有',{exact:false}).first().waitFor({state:'visible',timeout:8000})
  // logout + autofocus
  await page.getByRole('button',{name:'退出登录'}).click()
  await page.getByRole('heading',{name:'登录招聘工作台'}).waitFor({state:'visible',timeout:6000})
  await page.waitForTimeout(650)
  const focus2=await page.evaluate(()=>document.activeElement?.id)
  if(focus2!=='login-account')throw new Error('退出后账号框未自动聚焦: '+focus2)
  // 单栏登录需要把品牌、表单和提交入口放在首屏，账号与密码框保持对齐。
  for(const [w,h] of [[1440,900],[1366,768],[1024,768],[768,1024],[501,640],[390,844],[320,568]]){
    await page.setViewportSize({width:w,height:h})
    await page.evaluate(async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))})
    const m=await page.evaluate(()=>{
      const rect=sel=>document.querySelector(sel).getBoundingClientRect()
      const bad=[...document.querySelectorAll('.auth h1,.auth p,.auth span,.auth b,.auth small,.auth label,.auth button')].filter(el=>{
        const cs=getComputedStyle(el)
        return cs.display!=='none'&&cs.visibility!=='hidden'&&el.scrollWidth>el.clientWidth+1
      }).length
      const account=rect('#login-account'),secret=rect('#login-password')
      const submit=rect('.auth-submit'),form=rect('.auth-form'),brand=rect('.auth .brand')
      return {over:document.documentElement.scrollWidth-document.documentElement.clientWidth,bad,
        screen:submit.bottom<=innerHeight&&brand.top>=0&&brand.bottom<=form.top&&submit.top>secret.bottom,
        visible:document.elementFromPoint(submit.x+8,submit.y+submit.height/2).closest('button')?.classList.contains('auth-submit')||false,
        fields:Math.abs(account.left-secret.left)<=1&&account.bottom<secret.top&&account.height>=40&&secret.height>=40,
        aligned:Math.abs(submit.x+submit.width/2-innerWidth/2)<1.5&&submit.x>=18&&submit.width<=400&&submit.width>=Math.min(340,innerWidth-52)&&submit.height>=44,
        mark:document.querySelectorAll('.auth img').length===1&&document.querySelector('.auth .brand img')?.naturalWidth>0}
    })
    if(m.over!==0||m.bad!==0||!m.screen||!m.fields||!m.aligned||!m.visible||!m.mark)throw new Error('布局不合规 '+w+': '+JSON.stringify(m))
  }
  await page.goto(BASE+'/admin')
  await page.getByRole('heading',{name:'登录平台管理'}).waitFor()
  if(await page.locator('.auth aside,.auth img:not(.brand img)').count())throw new Error('管理登录页仍有额外宣传区')
  return 'focus/empty/error-fixed/loading/caps/enter/autofocus/320 至 1440 的 7 个尺寸、管理登录均通过'
})

await record('TC-X05','岗位表单删除条件后新增条件组号不重复',async page=>{
  await login(page,'wang',password)
  await page.getByRole('button',{name:'新建招聘需求'}).click()
  const dialog=page.locator('dialog.sheet')
  await dialog.waitFor({state:'visible',timeout:5000})
  for(let i=0;i<3;i++)await dialog.getByRole('button',{name:'添加条件'}).click()
  const read=async()=>dialog.locator('label:has-text("组号") input').evaluateAll(els=>els.map(e=>e.value))
  const before=await read()
  if(JSON.stringify(before)!==JSON.stringify(['1','2','3']))throw new Error('初始组号异常: '+JSON.stringify(before))
  await dialog.getByRole('button',{name:'移除第 1 条条件'}).first().click()
  await dialog.getByRole('button',{name:'添加条件'}).click()
  const after=await read()
  const unique=new Set(after).size===after.length
  if(!unique)throw new Error('删除后新增组号重复: '+JSON.stringify(after)+'（预期 2,3,4 唯一）')
  return '组号='+JSON.stringify(after)
})

await record('TC-AD02-UI','岗位表单可套用权重模板并填充条件',async page=>{
  await login(page,'wang',password)
  await page.getByRole('button',{name:'新建招聘需求'}).click()
  const dialog=page.locator('dialog.sheet')
  await dialog.waitFor({state:'visible',timeout:5000})
  const sel=dialog.getByLabel('套用评分模板')
  await sel.waitFor({state:'visible',timeout:5000})
  const opts=await sel.locator('option').allTextContents()
  if(!opts.some(x=>x.includes('参考模板')))throw new Error('模板下拉没有参考模板: '+JSON.stringify(opts))
  await sel.selectOption({index:1})
  await page.waitForTimeout(100)
  const labels=await dialog.getByLabel('条件内容').evaluateAll(els=>els.map(e=>e.value))
  const weights=await dialog.getByLabel('权重',{exact:true}).evaluateAll(els=>els.map(e=>e.value))
  if(labels.length!==2||!labels.some(x=>x.includes('3 年及以上'))||weights.join(',')!=='40,60')throw new Error('模板填充异常: '+JSON.stringify({labels,weights}))
  return '模板选项='+opts.length+'，填充='+JSON.stringify({labels,weights})
})

writeFileSync(resolve(OUT,'ui_results.json'),JSON.stringify(results,null,2))
await browser.close()
const failed=results.filter(x=>x.status==='failed')
console.log('SUMMARY',results.length,'passed',results.length-failed.length,'failed',failed.length)
process.exit(failed.length?1:0)
