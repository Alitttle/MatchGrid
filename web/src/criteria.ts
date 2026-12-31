import type {Row} from './api'

export function weightTotal(rows:Row[]) {
  return Number(rows.reduce((sum,row)=>sum+Number(row.weight||0),0).toFixed(3))
}
export function groupError(rows:Row[]) {
  const seen=new Map<number,string>()
  for (const [index,x] of rows.entries()) {
    if (!Number.isInteger(x.group_no)||x.group_no<1) return '第 '+(index+1)+' 条的组号应为正整数。'
    const pair=x.kind+x.logic
    if (seen.has(x.group_no)&&seen.get(x.group_no)!==pair) return '第 '+x.group_no+' 组的条件类别和组合关系需保持一致。'
    seen.set(x.group_no,pair)
  }
  return ''
}
export function equalWeights(rows:Row[]) {
  if (!rows.length) return false
  if (rows.some(x=>x.weight!=null&&x.weight!=='')&&!confirm('将总权重 100 平均分配给当前所有条件，确定覆盖已有权重吗？')) return false
  const n=rows.length
  rows.forEach((x,i)=>x.weight=(Math.floor(10000/n)+Number(i<10000%n))/100)
  return true
}

export function splitCriteria(text:string) {
  return text.split(/\r?\n/).map(label=>label.trim()).filter(Boolean)
}

// 每条新条件独立分组，保留已有组合关系及权重。
export function appendCriteria(rows:Row[], labels:string[]) {
  const last=rows.reduce((n,x)=>Math.max(n,Number(x.group_no)||0),0)
  const first=rows.length
  labels.forEach((label,i)=>rows.push({label,weight:null,kind:'required',logic:'and',group_no:last+i+1,redline:false}))
  return first
}
