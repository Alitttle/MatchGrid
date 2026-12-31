import './tokens.css'
import {createApp} from 'vue'
import './shared.css'

// 公开首页不发起会话或业务请求。后台单独加载，保留所有原有深链接。
async function start() {
  if (location.pathname === '/') {
    const {default: Home} = await import('./site/Home.vue')
    createApp(Home).mount('#app')
    if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView()
  } else {
    document.title = 'MatchGrid · AI 招聘系统'
    const [{default: App}] = await Promise.all([
      import('./App.vue'), import('./style.css'), import('./layout.css'), import('./workspace.css')
    ])
    createApp(App).mount('#app')
  }
}
start()
