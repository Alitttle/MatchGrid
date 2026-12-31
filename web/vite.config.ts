import {defineConfig} from 'vite'
import vue from '@vitejs/plugin-vue'
import {readFileSync} from 'node:fs'
export default defineConfig({plugins:[vue(),{
  name:'font-licenses',
  generateBundle() {
    const licenses=['inter','noto-sans-sc'].map(name=>
      name+'\n'+readFileSync(new URL('./node_modules/@fontsource-variable/'+name+'/LICENSE',import.meta.url),'utf8'))
    this.emitFile({type:'asset',fileName:'assets/font-licenses.txt',source:licenses.join('\n\n')})
  }
}]})
