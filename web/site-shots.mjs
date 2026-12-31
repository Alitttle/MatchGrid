// 只使用 api.tests.experience 在临时目录生成的合成数据。拒绝连接日常工作台。
import {chromium} from 'playwright-core'
import {mkdirSync,readFileSync} from 'node:fs'
import {join,basename} from 'node:path'
import assert from 'node:assert/strict'
const {TEST_ROOT:root,TEST_PWD:password,TEST_PORT:port}=process.env
if (!root||!password||!port||!basename(root).startsWith('matchgrid-experience-')||
    JSON.parse(readFileSync(join(root,'settings.json'))).data_dir!==root)throw Error('请使用 python -m api.tests.experience --site-shots')
const base='http://127.0.0.1:'+Number(port)
// 仅用于内部回归存档，不再向官网源码写入测试图片。
const out=join('verification','internal-ui')
mkdirSync(out,{recursive:true})
const browser=await chromium.launch({channel:process.env.MG_BROWSER==='msedge'?'msedge':'chrome',headless:true})
const ready=async p=>p.evaluate(async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))})
async function shot(p,selector,name){
  const area=p.locator(selector).first()
  await area.waitFor()
  await ready(p)
  const box=await area.boundingBox()
  assert.ok(box.width>250&&box.height>100)
  assert.doesNotMatch(await area.innerText(),/@|1[3-9]\d{9}|演示密码|[a-z]+-[a-f0-9]{24}/)
  console.log(name,Math.round(box.width),Math.round(box.height))
  await area.screenshot({path:join(out,name+'.png'),animations:'disabled'})
}
try{
  for(const user of ['chen','liu','li','wang']){
    const p=await browser.newPage({viewport:{width:390,height:1000},deviceScaleFactor:1.5,reducedMotion:'reduce'})
    p.setDefaultTimeout(7000)
    const result=await p.request.post(base+'/api/v1/login',{headers:{'X-XH-Request':'1'},data:{username:user,password}})
    assert.ok(result.ok())
    const b=await (await p.request.get(base+'/api/v1/workbench',{headers:{'X-XH-Request':'1'}})).json()
    await p.goto(base+'/workbench')
    const section=({chen:'.tablecard',liu:'.approvals',li:'.selection',wang:'.pending-column'})[user]
    const rows=p.locator(section+' [data-row]')
    await rows.first().waitFor()
    await ready(p)
    const end=await rows.nth(Math.min(2,await rows.count()-1)).boundingBox()
    const height=Math.ceil(end.y+end.height)
    assert.ok(height>320&&height<880)
    await p.screenshot({path:join(out,'role-'+user+'.png'),animations:'disabled',clip:{x:0,y:0,width:390,height:612}})
    console.log(user,'390',height)
    await p.setViewportSize({width:1360,height:1100})
    await shot(p,section,user==='chen'?'tasks':'tasks-'+user)
    if(user==='chen'){
      assert.equal(b.applications.length,16)
      const named=name=>b.applications.find(x=>x.name===name)
      await p.goto(base+'/jobs/'+named('陈静').job_id)
      await shot(p,'.job-info','standard')
      await p.goto(base+'/applications/'+named('李明').id)
      await shot(p,'.review-log','decisions')
      await p.setViewportSize({width:820,height:1250})
      await p.goto(base+'/applications/'+named('张伟').id)
      await p.locator('.tabs').getByRole('button',{name:'面试与结果',exact:true}).click()
      await shot(p,'.history','outcome')
      await p.goto(base+'/applications')
      await p.getByRole('button',{name:'候选人对照',exact:true}).click()
      await p.getByLabel('岗位与标准').selectOption({value:named('陈静').standard_id})
      for (const name of ['陈静','徐文博']) await p.locator('dialog .entry').filter({hasText:name}).getByRole('checkbox').check()
      await p.getByRole('button',{name:'开始对照'}).click()
      await shot(p,'.matrix','compare')
    }
    await p.close()
  }
}finally{await browser.close()}
