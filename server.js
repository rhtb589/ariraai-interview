import {randomUUID} from 'node:crypto'
import {createServer} from 'node:http'
import {readFileSync} from 'node:fs'
import {configureGemini,graph,menus,validate} from './graph.js'
configureGemini()
const files=new Map(['index.html','style.css','app.js'].map(f=>['/'+f,readFileSync('public/'+f)]))
for(const name of ['banknote-arrow-down','package-open','circle-x','truck','arrow-up','rotate-ccw','chevron-right']){
  files.set('/'+name+'.svg',readFileSync('node_modules/lucide-static/icons/'+name+'.svg'))
}
createServer(async(req,res)=>{
  const path=req.url==='/'?'/index.html':req.url
  if(req.method==='GET'&&files.has(path)){
    res.setHeader('Content-Type',({'html':'text/html',css:'text/css',js:'text/javascript',svg:'image/svg+xml'})[path.split('.').pop()])
    return res.end(files.get(path))
  }
  if(path!='/chat'||req.method!=='POST')return res.writeHead(404).end()
  try{
    let body=''
    req.setEncoding('utf8')
    for await(const part of req){body+=part;if(body.length>2048)return res.writeHead(413).end()}
    const {message,session,order_id,contact,context}=JSON.parse(body)
    if(typeof message!=='string'||!message.trim()||message.length>200)return res.writeHead(400).end()
    const id=typeof session==='string' && /^L-[a-f0-9-]{36}$/.test(session)?session:'L-'+randomUUID()
    let reply={session:id}, decision=null
    if(Object.hasOwn(menus,message)){
      reply.text='What would you like help with?'
      reply.options=menus[message]
    }else{
      const messages=typeof context==='string' && context.length<=200 && context!==message?[context,message]:[message]
      const chat={chat_id:id,messages,order_id:order_id||''}
      if(typeof contact==='string')chat[contact.includes('@')?'email':'phone']=contact
      const {result}=await graph.invoke({chat})
      decision=result
      reply.text=result.reply_to_customer
      reply.options=['Other topics']
      reply.followup=['verify_order','request_details','request_photo','offer_refund'].includes(result.action)
    }
    await validate('archive',{session:id,message,reply:reply.text,result:decision,contact:typeof contact==='string'?contact.slice(0,200):''})
    res.writeHead(200,{'Content-Type':'application/json'}).end(JSON.stringify(reply))
  }catch{res.writeHead(400).end()}
}).listen(Number(process.env.PORT||3000),'127.0.0.1',()=>console.log('Order support ready'))
