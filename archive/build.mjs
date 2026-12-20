import {Workbook,SpreadsheetFile} from '@oai/artifact-tool'
import fs from 'node:fs'
process.umask(0o077)
const [cases,messages]=JSON.parse(fs.readFileSync(0,'utf8'))
const wb=Workbook.create()
function sheet(name,heading,note,headers,widths,rows,tall){
 const s=wb.worksheets.add(name),end=String.fromCharCode(64+headers.length)
 s.showGridLines=false
 const range=(i,j=i)=>s.getRange('A'+i+':'+end+j)
 const n=rows.length+3
 for(const [i,v] of [[1,heading],[2,note]]){
  const r=range(i)
  r.merge()
  s.getRange('A'+i).values=[[v]]
  r.format.fill=i===1?'#12334A':'#DFF3EF'
  r.format.font={bold:true,size:i===1?16:10,color:i===1?'#FFFFFF':'#175C56'}
  r.format.rowHeight=i===1?34:24
 }
 range(3,n).values=[headers,...rows]
 const table=s.tables.add(range(3,n),true,name+'Records')
 table.style='TableStyleMedium2'
 range(3).format.rowHeight=27
 range(4,n).format.wrapText=true
 range(4,n).format.verticalAlignment='center'
 widths.forEach((w,j)=>s.getRangeByIndexes(2,j,1,1).format.columnWidth=w)
 rows.forEach((row,j)=>{
  const r=range(j+4)
  r.format.rowHeight=tall
  r.format.fill=j%2?'#EFF5F9':'#FFFFFF'
  r.format.font={size:10,color:'#15364A'}
  if(name==='Decisions'&&/escalate|verify/.test(row[5]))s.getRange('F'+(j+4)).format.fill='#FFE6B5'
 })
 s.freezePanes.freezeRows(3)
 if(name==='Decisions')s.getRange('G4:G'+n).setNumberFormat('#,##0')
}
for(const row of [...cases,...messages])row[1]=row[1].slice(0,19).replace('T',' ')
for(const r of cases)r[4]=r[4]?'Yes':'No'
sheet('Decisions','Nookwell Home   /   Support decisions','Internal drafts only. Amber actions need review or verification. Escalated amounts require approval.',['Chat ID','Received (IST)','Customer','Order ID','Verified','Action','Refund (INR)','Policy clauses','Proposed reply','Internal note'],[17,26,24,17,14,25,18,24,66,45],cases,138)
sheet('Messages','Nookwell Home   /   Original conversations','Internal use only. Each row preserves one message. Sequence follows the original chat. Photo descriptions are text only.',['Chat ID','Received (IST)','Sequence','Sender','Original message','Customer','Channel','Sender contact'],[17,26,14,15,82,24,17,38],messages,102)
const file=await SpreadsheetFile.exportXlsx(wb)
fs.writeFileSync('output/Nookwell.tmp.xlsx',file.data)
fs.renameSync('output/Nookwell.tmp.xlsx','output/Nookwell.xlsx')
console.log(cases.length,'cases,',messages.length,'messages')
