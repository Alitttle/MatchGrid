// 只读访问本机的实际构建。覆盖几个布局分界点以及常用屏幕尺寸。
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'

const port=Number(process.env.MATCHGRID_PORT||8000)
assert.ok(Number.isInteger(port)&&port>0&&port<65536)
const origin='http://127.0.0.1:'+port
const channel=process.env.MG_BROWSER==='msedge'?'msedge':'chrome'
const browser=await chromium.launch({channel,headless:true})
const sections=['#process','#features','#roles','#ai']
const sizes=[
  [1920,920],[1536,690],[1440,900],[1366,768],[1280,800],[1200,860],[1150,850],
  [1024,768],[961,760],[960,780],[880,740],[812,700],[768,1024],[760,900],[701,720],
  [700,900],[660,920],[601,900],[600,900],[480,840],[430,932],[390,844],[375,667],
  [374,700],[360,740],[320,568]
]

async function atAnchor(p,hash) {
  await p.waitForURL(origin+'/'+hash)
  const positioned=id=>{
    const top=document.querySelector(id).getBoundingClientRect().top
    const nav=document.querySelector('header').offsetHeight
    const start=scrollY
    const aligned=Math.abs(nav-top)<2||Math.abs(document.documentElement.scrollHeight-innerHeight-start)<2&&top>=nav
    return aligned&&(id!=='#home'||start===0)
  }
  await p.waitForFunction(positioned,hash)
  // 距终点 1px 时滚动可能还在继续，过两帧复核落点再操作下一条链接。
  await p.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))))
  assert.ok(await p.evaluate(positioned,hash),hash+' 锚点位置应保持稳定')
  const t=p.locator(hash+' :is(h1,h2)').first()
  const box=await t.boundingBox()
  assert.ok(box.y>=60&&box.y+box.height<p.viewportSize().height,hash+' 锚点标题位置 '+JSON.stringify(box))
}
async function checkPage(p,width,height){
  const requests=[],errors=[]
  p.setDefaultTimeout(7000)
  p.on('request',r=>requests.push(r.url()))
  p.on('pageerror',e=>errors.push(e.message))
  p.on('response',r=>{if(r.status()>=400&&!r.url().endsWith('/session'))errors.push(r.status()+' '+r.url())})
  await p.goto(origin)
  const cover=p.locator('.cover')
  await cover.evaluate(async el=>{await el.decode();await document.fonts.ready})
  const title=p.locator('h1')
  assert.equal(await title.count(),1)
  assert.equal(await title.textContent(),'面向制造业的招聘协作平台')
  assert.match(await p.title(),/MatchGrid.*制造业.*招聘/)
  assert.equal(await p.locator('.bar .brand').textContent(),'MatchGrid')
  assert.ok(await p.evaluate(()=>document.fonts.check('500 14px "Inter Variable"', 'MatchGrid')))
  assert.ok(await cover.isVisible())
  assert.equal(await p.locator('.login').getAttribute('href'),'/workbench')
  assert.deepEqual(await p.locator('#navigation a').evaluateAll(nodes=>nodes.map(a=>a.hash)),sections)
  const body=await p.locator('body').textContent()
  assert.doesNotMatch(body,/通过复核|退回补充|退回招聘专员|重新体验|模拟结果|示例数据|截图|下一步 ·|查看原始尺寸|查看权限示例|选择功能|教学简历|在线体验|招聘流程体验|FDE|\bDemo\b/i)
  assert.equal(await p.locator('dialog,summary,[aria-pressed],[role=tab],main section:not(#demo) button,main [role=button],main a img').count(),0)
  assert.equal(await p.locator('main a').count(),1)
  const booking=p.getByRole('main').getByRole('link',{name:'预约产品演示',exact:true})
  assert.equal(await booking.getAttribute('href'),'#demo')
  assert.equal(await p.locator('#process li:visible p:visible').count(),3)
  const content=await p.locator('#process li p').allInnerTexts()
  for(const [i,words] of [/用人部门.*招聘经理/,/AI.*专员.*经理复核/,/用人部门.*面试.*到岗/].entries()){
    assert.match(content[i],words)
  }
  assert.equal(await p.locator('#features dd:visible').count(),4)
  assert.deepEqual(await p.locator('#features em').allInnerTexts(),['独立','参与'])
  assert.equal(await p.locator('#roles dd:visible').count(),3)
  assert.equal(await p.locator('#faq dd:visible').count(),4)
  const geometry=await p.evaluate(()=>{
    const all=s=>[...document.querySelectorAll(s)]
    const r=s=>document.querySelector(s).getBoundingClientRect()
    const toLines=n=>{
      // 网格单元可被邻列撑高。直接数有文字的行，不把列的留白算成文字。
      const walker=document.createTreeWalker(n,NodeFilter.SHOW_TEXT)
      const lines=new Set()
      for(let t=walker.nextNode();t;t=walker.nextNode()){
        if(!t.nodeValue.trim())continue
        const range=document.createRange()
        range.selectNodeContents(t)
        for(const line of range.getClientRects())if(line.width>0)lines.add(Math.round(line.top))
      }
      return lines.size
    }
    return {
      width:document.documentElement.scrollWidth,
      clipped:all('.bar,.brand,.login,h1,h2,h3,.pitch p,.process li,.sequence,.evidence,dt,dd,.questions,.contact,form,.btn,.footer-main').filter(el=>{
        const b=el.getBoundingClientRect()
        return b.left<-.5||b.right>innerWidth+.5||el.scrollWidth>el.clientWidth+2
      }).map(el=>el.tagName+'.'+el.className+' '+el.textContent.slice(0,20)),
      lines:all('h1,h2,.pitch p').map(toLines),
      hero:r('h1').x,lead:r('.pitch p').x,button:r('.pitch .btn').x,
      bookingBottom:r('.pitch .btn').bottom,bookingHeight:r('.pitch .btn').height,
      fits:r('#process ol').bottom-r('#process').top+r('header').height,
      motion:matchMedia('(prefers-reduced-motion:reduce)').matches,
      playing:document.getAnimations().filter(a=>a.playState==='running').length,
      sources:all('main img').map(n=>n.alt&&n.srcset&&n.width>0&&n.height>0),
    }
  })
  assert.equal(geometry.width,width)
  assert.deepEqual(geometry.clipped,[])
  assert.ok(geometry.lines[0]===2&&geometry.lines.every(n=>n<=2),'标题或首屏文案断行 '+geometry.lines)
  assert.equal(geometry.hero,geometry.lead)
  assert.equal(geometry.hero,geometry.button)
  assert.ok(geometry.bookingHeight>=44&&geometry.bookingBottom<=height,'首屏需显示完整预约入口')
  assert.ok(geometry.sources.length===5&&geometry.sources.every(Boolean))
  if([1920,1536,1440,768,390,320].includes(width))assert.ok(geometry.fits<=height,'三段流程无法在一屏内读完')
  if(geometry.motion)assert.equal(geometry.playing,0)
  if([1440,961,768,390,320].includes(width)){
    const compact=p.locator('header.compact')
    const menu=p.locator('.menu')
    if(width<=960){
      await menu.click()
      await p.keyboard.press('Escape')
      assert.ok(await menu.evaluate(e=>document.activeElement===e))
      await menu.click()
      await p.mouse.click(4,410)
      assert.equal(await p.locator('#navigation').isVisible(),false)
    }
    for(const hash of sections){
      if(width<=960)await menu.click()
      await p.locator('#navigation a[href="'+hash+'"]').click()
      await atAnchor(p,hash)
      await compact.waitFor()
      await p.waitForFunction(hash=>document.querySelector('#navigation [aria-current]')?.hash===hash,hash)
      if(width<=960)assert.ok(!await p.locator('#navigation').isVisible())
    }
    await p.locator('header .brand').click()
    await atAnchor(p,'#home')
    await compact.waitFor({state:'detached'})
    await booking.click()
    await atAnchor(p,'#demo')
    const form=p.locator('#demo form')
    const value='了解设备工程师岗位的简历核验'
    await form.locator('textarea').fill(value)
    await form.getByRole('button').click()
    assert.equal(await p.locator('[aria-invalid=true]:focus').getAttribute('name'),'company')
    assert.ok(await form.getByRole('alert').isVisible())
    for(const a of await p.locator('footer a[href^="#"]').all()){
      const hash=await a.getAttribute('href')
      assert.equal(await p.locator(hash).count(),1)
      await a.click()
      await atAnchor(p,hash)
    }
    const footerDemo=p.locator('footer a[href="#demo"]')
    await footerDemo.press('Enter')
    await atAnchor(p,'#demo')
    if(width===390){
      await p.locator('footer a[href="#home"]').last().click()
      await atAnchor(p,'#home')
      await p.locator('footer a[href="#ai"]').focus()
      await p.keyboard.press('Tab')
      assert.ok(await footerDemo.evaluate(el=>el===document.activeElement))
      await p.keyboard.press('Enter')
      await atAnchor(p,'#demo')
    }
    assert.equal(await form.locator('textarea').inputValue(),value)
    assert.equal(await p.locator('dialog').count(),0)
    assert.deepEqual(requests.filter(url=>url.includes('/api/')||!url.startsWith(origin+'/')||url.endsWith('.png')),[])
    await p.locator(width===1440?'header .login':'footer a[href="/workbench"]').click()
    await p.locator('#login-account').waitFor()
    assert.match(await p.title(),/MatchGrid/)
    await p.locator('.auth-foot a').click()
    await title.waitFor()
  }
  assert.deepEqual(errors,[])
}

try{
  for(const [width,height] of sizes){
    const p=await browser.newPage({viewport:{width,height},reducedMotion:width===1440||width===390?'no-preference':'reduce'})
    try{
      await checkPage(p,width,height)
      console.log(channel,width+'×'+height,'通过')
    }catch(e){
      console.error('检查失败',width,height,p.url())
      throw e
    }finally{await p.close()}
  }
}finally{await browser.close()}
