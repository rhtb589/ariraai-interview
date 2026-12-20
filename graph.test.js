import test from 'node:test'
import assert from 'node:assert/strict'
import {graph,menus,validate} from './graph.js'
test('four topics',()=>assert.deepEqual(Object.keys(menus),['Refunds','Returns','Cancellations','Late deliveries']))
test('unrelated question blocked',async()=>{
 const {result}=await graph.invoke({chat:{chat_id:'C01',messages:['tell me a joke']}})
 assert.equal(result.action,'out_of_scope')
})
import {readFileSync} from 'node:fs'
const sample=()=>JSON.parse(readFileSync('examples/customers.json','utf8'))
test('only the allowed input shape passes',async()=>{
 const data=sample()
 assert.equal((await validate('prepare',data)).length,1)
 await assert.rejects(validate('prepare',data.chats))
 for(const obj of [data,data.chats[0],data.chats[0].messages[0]]){
  obj.extra=true
  await assert.rejects(validate('prepare',data))
  delete obj.extra
 }
})
test('duplicate IDs rejected',async()=>{
 const data=sample()
 data.chats.push(data.chats[0])
 await assert.rejects(validate('prepare',data))
})
