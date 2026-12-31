export type Account={id:string,name:string,org:string,role:string,grants:string[],is_super_admin:boolean,brand:{name:string,logo:string,color:string}}
export type Row=Record<string,any>
export const roles: Record<string,string>={manager:'招聘经理',dept:'需求提出人',specialist:'招聘专员',selector:'部门选人者'}
export const base='/api/v1'
let last='',key=''
export function clearRequestKey(){last=key=''}
function requestKey(): string {
  const c: any = globalThis.crypto
  if (typeof c?.randomUUID === 'function') return c.randomUUID()
  const b = new Uint8Array(16)
  if (typeof c?.getRandomValues === 'function') c.getRandomValues(b)
  else for (let i=0;i<16;i++) b[i] = Math.floor(Math.random()*256)
  b[6] = (b[6] & 0x0f) | 0x40
  b[8] = (b[8] & 0x3f) | 0x80
  const h = Array.from(b, x => x.toString(16).padStart(2,'0')).join('')
  return `${h.slice(0,8)}-${h.slice(8,12)}-${h.slice(12,16)}-${h.slice(16,20)}-${h.slice(20)}`
}
export async function api(path:string,data?:Row|FormData,method=data?'POST':'GET'){
  const file=data instanceof FormData
  const body=file?data:JSON.stringify(data)
  const headers:Record<string,string>={'X-XH-Request':'1'}
  if(data){
    if(path!=='/login'&&path!=='/admin/config'){
      // 连接中断后重试同一请求复用幂等键。登录凭据不参与比较。
      const token=path+(file?JSON.stringify(Array.from(data.entries()).map(([k,v])=>[k,v instanceof File?[v.name,v.size,v.lastModified]:v])):body)
      if(last!==token) {last=token;key=requestKey()}
      headers['Idempotency-Key']=key
    }
    if(!file) headers['Content-Type']='application/json'
  }
  let r:Response
  try {r=await fetch(base+path,{method,headers,body})}
  catch {
    throw new Error('无法连接服务，请检查网络后重试。')
  }
  const result=await r.json().catch(()=>null)
  if(!r.ok||result===null) {
    const fallback=r.status===413?'文件超过服务器允许的大小，请压缩后重试。':
      r.status===429?'操作频繁，请稍后重试。':r.status===401?'登录已过期，请重新登录。':
      r.ok?'未收到完整的处理结果，请重新读取后核对。':'服务暂时不可用，请稍后重试。'
    if (r.status===401 && path!=='/login' && path!=='/session') {
      window.dispatchEvent(new Event('matchgrid:expired'))
    }
    throw Object.assign(new Error(result?.error?.message||fallback),
      {status:r.status,fields:result?.error?.fields||{},trace:result?.error?.trace_id})
  }
  if(data&&key===headers['Idempotency-Key']) clearRequestKey()
  if(path==='/login'||path==='/session/active-role'||(path==='/session'&&method==='DELETE')){
    window.dispatchEvent(new Event('matchgrid:session'))
  }
  return result
}
