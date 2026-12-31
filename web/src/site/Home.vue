<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'
import { ArrowRight, ArrowUp, ArrowUpRight } from 'lucide-vue-next'
import SiteHeader from './SiteHeader.vue'
import Demo from './Demo.vue'
import Wordmark from './Wordmark.vue'
import { navigation } from './navigation'
import mark from './mark.svg'
import plant from './photos/plant.webp'
import plantSmall from './photos/plant-compact.webp'
import calibration from './photos/calibration.webp'
import calibrationSmall from './photos/calibration-compact.webp'
import interview from './photos/interview.webp'
import interviewSmall from './photos/interview-compact.webp'
import line from './photos/line.webp'
import lineSmall from './photos/line-compact.webp'
import handover from './photos/handover.webp'
import handoverSmall from './photos/handover-compact.webp'
import './home.css'

const company = import.meta.env.VITE_COMPANY_NAME?.trim()
const icp = import.meta.env.VITE_ICP?.trim()
const stages = [
  { title: '确认岗位标准', photo: calibration, small: calibrationSmall, alt: '技术人员检查精密齿轮',
    text: '用人部门写明招聘人数和必备技能。招聘经理审核标准，指派专员。' },
  { title: '核验并推荐人选', photo: interview, small: interviewSmall, alt: '招聘人员与候选人交流工作经历',
    text: 'AI 标出简历依据，专员核实后推荐人选。重点岗位由经理复核。' },
  { title: '跟进面试与到岗', photo: line, small: lineSmall, alt: '工程师沿车间通道走向生产线',
    text: '用人部门选人并反馈面试结果。专员跟进录用，确认实际到岗。' },
]
const questions = [
  ['AI 会自动淘汰候选人吗？', '不会。AI 提供参考分、简历原文和待核实项。招聘人员决定是否推荐，用人部门决定是否安排面试。'],
  ['谁能查看候选人的联系方式？', '联系方式默认隐藏。只有获得授权的招聘专员和招聘经理可以确认查看，系统会记录每次查看操作。'],
  ['简历是扫描件，能处理吗？', '可以上传 PDF 格式的简历。遇到扫描件或文字提取失败时，招聘专员可以对照原件手动补充核验材料。'],
  ['能沿用企业的招聘标准吗？', '企业可以为不同岗位设置必备条件、加分项和评分权重。同类岗位可以复用模板，招聘各阶段的提醒时间也能调整。'],
]

// 页面内容始终可见。只给新进入视口的段落加一次短动效，锚点跳转和打印不依赖动画。
let observer: IntersectionObserver | undefined
onMounted(() => {
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)')
  if (motion.matches || !('IntersectionObserver' in window)) return
  observer = new IntersectionObserver(entries => {
    for (const {target, isIntersecting} of entries) {
      if (!isIntersecting) continue
      observer?.unobserve(target)
      if (!motion.matches) target.classList.add('arrived')
    }
  }, {rootMargin: '0px 0px 24px'})
  document.querySelectorAll('[data-enter]').forEach(el => observer?.observe(el))
})
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <SiteHeader />
  <main>
    <section class="hero" id="home" aria-labelledby="headline">
      <img class="cover" :src="plant" :srcset="plantSmall + ' 1280w, ' + plant + ' 1942w'"
        sizes="(max-width: 650px) 145vw, (max-width: 1080px) 124vw, 100vw"
        width="1942" height="809" fetchpriority="high" alt="两位工程师在自动化车间讨论生产设备">
      <div class="wrap lead">
        <div class="pitch">
          <h1 id="headline"><span><span>面向制造业的</span></span><span><span>招聘协作平台</span></span></h1>
          <p><span>HR 和用人部门共用一套岗位标准，</span><span>借助 AI 核对简历，跟进面试与入职。</span></p>
          <a class="btn" href="#demo">预约产品演示<ArrowRight :size="20" aria-hidden="true" /></a>
        </div>
      </div>
    </section>

    <section id="process" class="wrap process block" aria-labelledby="process-title">
      <h2 id="process-title" data-enter>从岗位需求到员工入职</h2>
      <div class="sequence" data-enter>
        <div class="frame" v-for="stage in stages" :key="stage.title">
          <img :src="stage.photo" :srcset="stage.small + ' 600w, ' + stage.photo + ' 1000w'"
            sizes="(min-width: 1680px) 464px, (max-width: 700px) 32vw, 29vw"
            width="1000" height="667" loading="lazy" decoding="async" :alt="stage.alt">
        </div>
      </div>
      <ol>
        <li v-for="stage in stages" :key="stage.title" data-enter>
          <h3>{{ stage.title }}</h3>
          <p>{{ stage.text }}</p>
        </li>
      </ol>
    </section>

    <section id="features" class="analysis block" aria-labelledby="analysis-title">
      <div class="wrap chapter" id="evaluation">
        <div data-enter>
          <h2 id="analysis-title">AI 对照岗位要求，<br>标出简历依据</h2>
          <p>招聘专员可以按同一版岗位标准，并排比较两到三位候选人的经历。遇到疑问，可以对照 AI 引用的简历原文逐项核实。</p>
        </div>
        <figure class="evidence" data-enter>
          <figcaption>以设备工程师为例</figcaption>
          <dl>
            <div>
              <dt>岗位要求</dt>
              <dd>能<em>独立</em>调试生产线设备。</dd>
            </div>
            <div>
              <dt>简历原文</dt>
              <dd>“<em>参与</em>新产线设备的安装与调试。”</dd>
            </div>
            <div>
              <dt>待核实项</dt>
              <dd>简历只写了参与项目，能否独立调试仍需确认。</dd>
            </div>
            <div>
              <dt>面试可追问</dt>
              <dd>“能讲一次你独立调试设备的经历吗？当时遇到的故障是怎么排查的？”</dd>
            </div>
          </dl>
        </figure>
      </div>
    </section>

    <section id="roles" class="wrap progress block chapter" aria-labelledby="progress-title">
      <div class="arrival" data-enter>
        <img :src="handover" :srcset="handoverSmall + ' 600w, ' + handover + ' 1000w'"
          sizes="(max-width: 760px) 90vw, (min-width: 1600px) 560px, 36vw"
          width="1000" height="1250" loading="lazy" decoding="async" alt="新同事入职时接过安全帽">
      </div>
      <div class="handoff">
        <h2 id="progress-title" data-enter>面试与入职如何衔接</h2>
        <dl>
          <div data-enter>
            <dt>用人部门发起约面</dt>
            <dd>用人部门选好面试人选，填写可面试的时段，就能请招聘专员协助安排。约面请求会出现在专员的待办里。</dd>
          </div>
          <div data-enter>
            <dt>招聘专员跟进录用</dt>
            <dd>用人部门提交面试结果后，专员在同一份记录中跟进录用通知、候选人答复和预计入职日期。</dd>
          </div>
          <div data-enter>
            <dt>按实际到岗人数核算缺口</dt>
            <dd>专员核实入职并登记依据后，系统才更新到岗人数。用人部门可以据此确认还要招几人。</dd>
          </div>
        </dl>
      </div>
    </section>

    <section id="ai" class="questions block" aria-labelledby="questions-title">
      <div class="wrap chapter" id="faq">
        <h2 id="questions-title" data-enter>常见问题</h2>
        <dl>
          <div v-for="[question, answer] in questions" :key="question" data-enter>
            <dt>{{ question }}</dt>
            <dd>{{ answer }}</dd>
          </div>
        </dl>
      </div>
    </section>
    <Demo />
  </main>

  <footer class="site-footer">
    <div class="wrap">
      <div class="footer-main">
        <a class="brand" href="#home"><img :src="mark" alt="" width="44" height="44"><Wordmark /></a>
        <nav aria-label="产品导览">
          <a v-for="[key, label] in navigation" :key="key" :href="'#' + key">{{ label }}</a>
        </nav>
        <nav aria-label="使用产品">
          <a href="#demo">预约产品演示<ArrowRight :size="16" aria-hidden="true" /></a>
          <a href="/workbench">登录工作台<ArrowUpRight :size="16" aria-hidden="true" /></a>
        </nav>
      </div>
      <div class="footer-base">
        <small>© {{ new Date().getFullYear() }} {{ company || 'MatchGrid' }}</small>
        <a v-if="icp" href="https://beian.miit.gov.cn/">{{ icp }}</a>
        <a class="back" href="#home">返回顶部<ArrowUp :size="16" aria-hidden="true" /></a>
      </div>
    </div>
  </footer>
</template>
