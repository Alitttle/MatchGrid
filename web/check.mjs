// 仅测试使用。代理只监听环回，测试证书和账号在临时目录中生成。
import {chromium} from 'playwright-core'
import {readFileSync, mkdirSync} from 'node:fs'
import {join} from 'node:path'
import http from 'node:http'
import https from 'node:https'
import assert from 'node:assert/strict'
import {once} from 'node:events'
const root=process.env.TEST_ROOT
if(!root)throw Error('请运行 python -m api.tests.browser')
const proxy=https.createServer({key:readFileSync(join(root,'key.pem')),cert:readFileSync(join(root,'cert.pem'))},(req,res)=>{
 const upstream=http.request({host:'127.0.0.1',port:Number(process.env.TEST_PORT),path:req.url,method:req.method,
   headers:{...req.headers,'x-forwarded-proto':'https','x-forwarded-for':'127.0.0.1'}},x=>{res.writeHead(x.statusCode,x.headers);x.pipe(res)})
 upstream.on('error',()=>{res.writeHead(502);res.end()})
 req.pipe(upstream)
})
proxy.listen(0,'127.0.0.1')
await once(proxy,'listening')
const origin='https://127.0.0.1:'+proxy.address().port
const chrome=await chromium.launch({channel:'chrome',headless:true})
const pages={},failures=[]
let p
const btn=s=>p.getByRole('button',{name:s,exact:true}).first()
const click=async s=>await btn(s).click()
const see=async s=>await p.getByText(s,{exact:false}).filter({visible:true}).first().waitFor({state:'visible'})
const input=async(s,v)=>p.getByLabel(s,{exact:false}).first().fill(v)
const press=async s=>{
 // 材料保存后还要重读当前版本。禁用按钮不能接收焦点，须等到可以办理再按 Enter。
 const target=btn(s).and(p.locator('button:enabled'))
 await target.waitFor({state:'visible'})
 await target.focus()
 assert.ok(await target.evaluate(el=>el===document.activeElement),s+' 未能获得键盘焦点')
 await p.keyboard.press('Enter')
}
const goto=async(who,path='/workbench')=>{
 p=pages[who]
 await p.goto(origin+path,{waitUntil:'domcontentloaded'})
 await p.locator('main h1').waitFor()
}
async function save(s){
 const [result]=await Promise.all([
   p.waitForResponse(r=>r.request().method()==='POST'&&r.url().includes('/api/v1/')),press(s)
 ])
 assert(result.ok(),s+' '+result.status()+' '+(result.ok()?'':await result.text()))
 await p.locator('.skeleton').waitFor({state:'hidden'})
 await p.locator('main h1').waitFor()
}
const path=()=>new URL(p.url()).pathname
const siteShots=process.env.XH_SITE_SHOTS==='1'
async function captureSite(name,selector){
 if(!siteShots)return
 const folder='verification/internal-ui'
 mkdirSync(folder,{recursive:true})
 await p.locator('.toast').waitFor({state:'hidden'})
 await p.locator(selector).first().screenshot({path:join(folder,name+'.png'),animations:'disabled'})
}
async function screenshot(name){
 if(siteShots || process.env.XH_NO_SHOTS==='1')return
 mkdirSync('verification',{recursive:true})
 await p.screenshot({path:'verification/'+name+'.png',animations:'disabled'})
}
async function layout(){
 for(const width of [1440,1050,1049,880,879,640,639,390]){
   await p.setViewportSize({width,height:920})
   const [total,client]=await p.evaluate(()=>[document.documentElement.scrollWidth,document.documentElement.clientWidth])
   assert(total<=client+1,'页面溢出 '+path()+' '+width+' '+total)
 }
 await p.setViewportSize({width:1440,height:920})
}
async function upload(job,name,file,phone){
 await goto('chen',job)
 await press('上传简历')
 await p.locator('input[type=file]').setInputFiles(join(root,file))
 await input('姓名',name);await input('来源','现场招聘');await input('手机号',siteShots?'':phone)
 await press('检查文件与重复记录')
 await see('未发现相同联系方式')
 await save('确认保存')
 await see('开始分析')
 return path()
}
async function recommend(){
 await input('核验意见','已复核原件')
 await p.getByLabel('推荐理由').last().fill('工艺经验')
 await p.getByLabel('差距').last().fill('项目角色需核实')
 await save('选送招聘经理')
 await see('下一步由招聘经理处理')
}
async function forward(x){
 await goto('liu',x)
 await input('核验意见','同意送部门')
 await save('选送用人部门')
 await see('下一步由部门选人者处理')
}
async function hire(x){
 await goto('li',x)
 await save('选择面试')
 await see('待面试')
 await p.locator('.tabs').getByText('面试与结果').click()
 await p.getByLabel('登记类型').selectOption('passed')
 await input('发生时间','2025-10-02T10:00:00')
 await save('登记结果')
 await goto('chen',x)
 await p.locator('.tabs').getByText('面试与结果').click()
 let i=2
 for(const k of ['offered','declined','accepted','expected','onboarded']){
  await p.getByLabel('登记类型').selectOption(k)
  await input(k==='onboarded'?'实际入职时间':'发生时间','2025-10-0'+(++i)+'T10:00:00')
  if(k==='expected')await input('预计入职日期','2025-10-07')
  if(k==='onboarded')await input('核实依据','入职名单已核实')
  await save('登记结果')
 }
 await see('已核实')
}
try{
 for(const who of ['wang','liu','chen','li','wu']){
   const ctx=await chrome.newContext({ignoreHTTPSErrors:true,viewport:{width:1440,height:920}})
   p=pages[who]=await ctx.newPage()
   p.setDefaultTimeout(6000)
   p.on('pageerror',e=>failures.push(e.message))
   p.on('dialog',d=>d.accept())
   await p.goto(origin+'/workbench')
   await input('账号',who);await input('密码',process.env.TEST_PWD);await press('登录')
   await see('当前有')
   assert.equal(await p.locator('main h1').innerText(),({wang:'我的用人需求',liu:'招聘审核',li:'选人与面试',chen:'简历与跟进',wu:'简历与跟进'})[who])
   assert.match(await p.locator('#task-summary').innerText(),/^当前有 \d+ 项待办/)
   assert((await ctx.cookies()).some(x=>x.secure&&x.httpOnly&&x.name==='xh_session'))
 }
 console.log('HTTPS 代理登录及会话属性通过')
 await p.goto(origin+'/admin')
 await see('仅平台超管可访问')
 const adminContext=await chrome.newContext({ignoreHTTPSErrors:true,viewport:{width:1440,height:920}})
 p=await adminContext.newPage()
 p.setDefaultTimeout(8000)
 p.on('pageerror',e=>failures.push(e.message))
 p.on('dialog',d=>d.accept())
 await p.goto(origin)
 await input('企业名称','隔离测试企业'); await input('联系人','模拟联系人')
 await input('工作邮箱或电话','demo@example.com'); await input('招聘规模','按需')
 await input('想解决的问题','确认筛选标准')
 await p.locator('#demo input[type=checkbox]').check()
 await click('提交预约');await see('需求已收到')
 await p.goto(origin+'/admin')
 await input('账号','admin');await input('密码',process.env.TEST_PWD);await press('登录')
 await see('企业工作台')
 await input('企业显示名','制造企业示例')
 await click('保存企业配置');await see('企业配置已保存')
 if(process.env.MATCHGRID_PREVIEW)await p.screenshot({path:'.taste-skill/admin.png'})
 await click('配置评分权重、模型与超时提醒');await click('超时提醒')
 await input('待专员核验（天）','3');await click('保存提醒设置');await see('超时设置已生效')
 await click('AI 与评分配置');await click('超时提醒')
 assert.equal(await p.getByLabel('待专员核验（天）').inputValue(),'3')
 await click('提示词版本');await input('模型名称','test-model');await input('变更说明','隔离测试')
 await click('保存新版本');await see('已保存新版本')
 await input('回归报告编号','测试回归（模拟）')
 await click('启用 V2');await see('当前启用 V2')
 await click('AI 用量与成本');await see('暂无 DeepSeek')
 await click('评测与线索');await p.locator('details').filter({hasText:'隔离测试企业'}).locator('summary').click()
 await p.getByRole('combobox',{name:'跟进状态',exact:true}).selectOption({label:'跟进中'})
 await input('跟进备注','核对岗位');await click('保存跟进');await see('跟进记录已更新')
 console.log('匿名留资、超管隔离、品牌、版本、监控及线索跟进通过')
 p=pages.wang
 await goto('wang')
 await click('新建招聘需求')
 await input('岗位名称','生产工艺工程师');await input('招聘人数','0');await input('JD 与职责','工艺技术改进')
 await press('提交需求')
 await see('招聘人数须为正整数')
 await input('招聘人数','2')
 await click('添加条件')
 await input('条件内容',siteShots?'具备生产工艺（process）改进经验':'process');await input('权重','10')
 await p.getByLabel('组合关系').first().selectOption('or')
 await click('添加条件')
 await p.getByLabel('条件内容').last().fill(siteShots?'主导新品导入和试产转量产':'lead')
 await p.getByLabel('组号').last().fill('1')
 await p.getByLabel('组合关系').last().selectOption('or')
 await p.getByLabel('权重').last().fill('90')
 await p.getByLabel('岗位类型').selectOption({label:'重点岗位'})
 await save('保存草稿')
 await click('编辑草稿')
 await save('提交需求')
 await see('下一步由招聘经理处理')
 const job=path()
 await goto('liu',job)
 await p.getByLabel('小陈').check();await p.getByLabel('小张').check();await save('审核通过并分配')
 await goto('chen',job)
 await see('上传简历')
 await captureSite('standard','.split section')
 console.log('草稿、校验、经理审核并分配通过')
 const a=await upload(job,'张伟','a.pdf','13000000001')
 await goto('chen',job)
 await press('上传简历')
 await p.locator('input[type=file]').setInputFiles(join(root,'a.pdf'))
 await input('姓名','同一份');await input('来源','现场招聘')
 await press('检查文件与重复记录');await see('同一份文件')
 await save('取消上传')
 if(!siteShots){
   await press('上传简历')
   await p.locator('input[type=file]').setInputFiles(join(root,'b.pdf'))
   await input('姓名','其他姓名');await input('来源','现场招聘');await input('手机号','+86 130-0000-0001')
   await press('检查文件与重复记录');await see('疑似同一人')
   assert(await btn('确认保存').isDisabled())
   await p.getByLabel('追加新版本').check();assert(await btn('确认保存').isEnabled())
   await save('取消上传')
 }
 await goto('chen',a)
 console.log('查重、人工选择、取消上传与超时配置通过')
 await save('开始分析');await see('提出分数修正')
 await layout()
 await screenshot('review')
 if(!siteShots){
   await click('查看联系方式');await see('13000000001');await click('隐藏联系方式')
   await goto('chen','/applications')
   await p.getByRole('button',{name:/评分依据/}).first().click()
   await see('当前采用分')
   if(process.env.MATCHGRID_PREVIEW)await p.screenshot({path:'.taste-skill/review.png'})
   await p.keyboard.press('Escape')
   await goto('chen',a)
 }
 await click('提出分数修正');await input('建议分','55');await input('修正理由','补充经历');await save('提交修正申请')
 await recommend()
 await goto('liu',a);await input('修正复核理由','核对原件');await save('采纳修正')
 await input('核验意见','请核实职责');await click('退回补充')
 await click('确认退回补充');await see('请至少选择一项原因')
 await p.locator('dialog[open] input[type=checkbox]').first().check()
 await save('确认退回补充')
 await goto('liu',job);await click('退回原因汇总');await click('查看记录');await see('请核实职责')
 await goto('wang',job);await click('退回原因汇总');await see('匿名统计');assert.equal(await btn('查看记录').count(),0)
 await goto('chen',a);await input('补充说明','已核实职责');await save('补充并重新提交经理')
 await forward(a)
 console.log('分析参考、改分、退回重审通过')
 const b=await upload(job,'李明','b.pdf','13000000002')
 await save('开始分析');await see('转人工核验')
 await press('转人工核验')
 for(const [s,v] of [['原件位置与事实','第一页，有经验'],['核验判断','符合'],['差距','主导经历'],['待核实项','项目角色'],['推荐理由','工艺相关']])await input(s,v)
 await save('保存人工核验')
 await recommend()
 await forward(b)
 await goto('li',b);await input('选择意见','请核实项目角色');await save('要求补充')
 await goto('chen',b);await input('补充说明','已核实项目角色');await save('补充并重新提交经理')
 await goto('li',b);assert(!(await p.locator('body').innerText()).includes('已核实项目角色'))
 await forward(b)
 await captureSite('decisions','section:has(>h3:text-is("核验与选送意见"))')
 await goto('li');await click('招聘卡点 · 0 项超时');await see('当前负责人');await see('0 天');await layout()
 await click('返回选人与面试');await see('待选择的推荐');await layout();await screenshot('dashboard')
 await captureSite('tasks','.selection')
 await p.locator('.person-row .basis').filter({hasText:'人工核验材料'}).first().click()
 await see('第一页，有经验');await see('项目角色')
 assert.equal(await btn('采纳改分').count(),0)
 await click('关闭评分依据')
 const pdf=(await pages.chen.request.get(origin+'/api/v1'+a))
 const fid=(await pdf.json()).rounds[0].file.id
 const file=origin+'/api/v1/resume-versions/'+fid+'/content'
 assert((await pages.wu.request.get(file)).status()===404)
 assert((await pages.li.request.get(file)).status()===200)
 console.log('超时、人工无分、二次送达、原件权限与响应式检查通过')
 await hire(a);await hire(b)
 await captureSite('outcome','.split:visible section')
 await goto('wang',job)
 await see('到岗 2 / 2')
 await save('结束招聘')
 await see('招聘已结束')
 const consolePage=adminContext.pages()[0]
 await consolePage.reload()
 await consolePage.getByText('企业工作台',{exact:true}).waitFor()
 await consolePage.getByRole('button',{name:'评测与线索'}).click()
 for(const ext of ['JSONL','CSV']){
   const fileReady=consolePage.waitForEvent('download')
   await consolePage.getByRole('button',{name:'导出 '+ext}).click()
   const exported=await fileReady
   const body=readFileSync(await exported.path(),'utf8')
   assert(body.includes('adopted')&&!body.includes('13000000001')&&!body.includes('张伟'))
 }
 console.log('脱敏改分样本下载通过')
 await goto('chen',b)
 await p.locator('.tabs').getByText('操作历史').click()
 await see('实际入职')
 await see('人工核验')
 await screenshot('history')
 await goto('wang');await click('新建招聘需求')
 await input('岗位名称','设备工程师');await input('招聘人数','1');await input('JD 与职责','设备管理')
 await click('添加条件');await input('条件内容','process');await input('权重','100')
 await save('提交需求');await see('下一步由招聘经理处理')
 const ordinary=path()
 await goto('liu',ordinary);await input('退回原因','请明确经验');await save('退回用人部门修改')
 await goto('wang',ordinary);await click('修改后重提');await input('JD 与职责','设备管理和工艺改进');await save('重新提交审核')
 await goto('liu',ordinary);await p.getByLabel('小陈').check();await save('审核通过并分配')
 async function reason(title){
   await p.locator('dialog[open] input[type=checkbox]').first().check()
   await click('确认'+title);await see('请填写原因说明')
   await input('原因说明','需补足实操经验')
   await save('确认'+title)
 }
 for(const action of ['不选送','不选择','面试未通过']){
   await goto('chen',ordinary);await press('上传简历')
   await p.locator('input[type=file]').setInputFiles(join(root,'a.pdf'))
   await input('姓名','示例人员');await input('来源','现场招聘')
   await press('检查文件与重复记录');await see('同一份文件')
   // 同一 PDF 跨岗位复用，需要专员核实。不可直接保存，也不能追加到别的岗位。
   assert(await btn('确认保存').isDisabled())
   assert.equal(await p.getByRole('radio',{name:/追加新版本/}).count(),0)
   await p.getByLabel('已核对相同文件，仍要另存独立应聘').check()
   assert(await btn('确认保存').isEnabled())
   await save('确认保存');await see('开始分析')
   const candidate=path()
   if(action==='不选送'){
     await click(action);await click('取消');await click(action);await reason(action);await see('未推进')
     continue
   }
   await save('开始分析');await see('提出分数修正')
   await input('核验意见','已核对');await p.getByLabel('推荐理由').last().fill('工艺经验')
   await p.getByLabel('差距').last().fill('职责待确认')
   await save('直推用人部门');await goto('li',candidate)
   if(action==='不选择'){
     await click(action);await reason(action);await see('未推进')
     continue
   }
   await input('可面试时段','周三上午');await save('选择面试')
   await click('前往面试与结果');await save('请专员协助约面')
   await goto('chen',candidate);await click('前往面试与结果');await see('周三上午')
   await input('面试时间','2025-10-01T10:00:00');await save('保存面试安排')
   await goto('li',candidate);await click('前往面试与结果')
   await p.getByLabel('登记类型').selectOption('failed')
   await input('发生时间','2025-10-02T10:00:00')
   await click('登记结果');await reason(action);await see('面试未通过')
 }
 await goto('chen',ordinary);await click('退回原因汇总');await click('查看记录');await see('需补足实操经验')
 console.log('经理打回重提、普通岗直推、三处原因弹窗、协助约面与汇总通过')
 await goto('wu');await click('招聘卡点 · 1 项超时')
 const list=p.locator('.tablecard tbody tr')
 await see('已超时 · 4 天')
 assert.equal(await list.count(),3)
 assert.match(await list.first().innerText(),/等待四天/)
 assert.match(await list.last().innerText(),/计时未知[\s\S]*未知/)
 await p.getByLabel('只看我待处理').check()
 assert.equal(await list.count(),3)
 await goto('wu','/jobs/'+process.env.TEST_WU_JOB)
 await press('上传简历');await p.locator('input[type=file]').setInputFiles(join(root,'a.pdf'))
 await input('姓名','新记录');await input('来源','测试')
 const intakeResponse=p.waitForResponse(r=>r.url().endsWith('/resume-intakes'))
 await press('检查文件与重复记录');await see('存在历史记录')
 const restricted=await (await intakeResponse).json()
 assert.equal(restricted.restricted,true);assert.deepEqual(restricted.history,[])
 assert.deepEqual(restricted.matches,[])
 assert.doesNotMatch(await p.locator('dialog[open]').innerText(),/同一份文件|疑似同一人|生产工艺工程师|设备工程师|张伟/)
 await save('确认保存');await see('开始分析')
 await goto('wang')
 await p.getByLabel('办理角色').selectOption('selector')
 await see('招聘卡点')
 await p.getByLabel('办理角色').selectOption('dept')
 await p.locator('.tabs').getByText('招聘卡点').waitFor({state:'hidden'})
 console.log('看板超时置顶、未知时间、切换身份和受限查重独立保存通过')
 await goto('chen',b)
 const cookie=(await p.context().cookies()).find(x=>x.name==='xh_session')
 await click('退出登录');await see('登录招聘工作台')
 assert((await p.request.get(file,{headers:{cookie:'xh_session='+cookie.value}})).status()===401)
 assert.deepEqual(failures,[])
 console.log('两人到岗、关岗、历史、会话撤销通过，无页面运行异常')
} catch(e){
 console.error(p?.url(),(await p?.locator('body').innerText())?.slice(-800),failures)
 await screenshot('failure')
 throw e
}finally{await chrome.close();proxy.closeAllConnections();proxy.close()}
