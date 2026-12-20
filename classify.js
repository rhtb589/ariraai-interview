import {configureGemini,graph,validate} from './graph.js'
import {readFileSync} from 'node:fs'
configureGemini()
const raw=JSON.parse(readFileSync(process.argv[2]||'data/customers.json','utf8'))
const chats=await validate('prepare',raw)
const results=[]
for(const chat of chats){
 const {result}=await graph.invoke({chat})
 results.push(result)
}
await validate('archive',{batch:raw,results})
console.log(results.length+' conversations synchronized with the archive')
