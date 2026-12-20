const $=s=>document.querySelector(s)
const chat=$('#chat'), home=$('#home'), input=$('form input')
let context, pending, session
const cards=[
 ['Refunds','banknote-arrow-down','#e2f7ef','#128560'],
 ['Returns','package-open','#e9efff','#426de1'],
 ['Cancellations','circle-x','#ffebe5','#ec582c'],
 ['Late deliveries','truck','#f2eaff','#864bd9']
]
for(const [title,icon,bg,fg] of cards){
 const button=document.createElement('button')
 button.innerHTML='<span style="--bg:'+bg+';--fg:'+fg+'"><i style="--icon:url(/'+icon+'.svg)"></i></span>'+title+'<i></i>'
 button.onclick=()=>ask(title)
 $('#cards').append(button)
}
function reset(){
 pending?.abort()
 pending=null
 session=null
 context=null
 $('#order').value=$('#contact').value=''
 $('details').open=false
 chat.replaceChildren()
 chat.hidden=true
 home.hidden=false
 input.value=''
}
$('#reset').onclick=reset
function bubble(text,cls=''){
 const div=document.createElement('div')
 div.className='bubble '+cls
 div.textContent=text
 chat.append(div)
 chat.scrollTop=chat.scrollHeight
 return div
}
async function ask(message){
 if(!message||pending)return
 const request=pending=new AbortController()
 home.hidden=true
 chat.hidden=false
 input.value=''
 chat.querySelectorAll('button').forEach(b=>b.remove())
 bubble(message,'mine')
 const reply=bubble('…')
 try{
  const response=await fetch('/chat',{method:'POST',signal:request.signal,headers:{'Content-Type':'application/json'},body:JSON.stringify({message,context,session,order_id:$('#order').value,contact:$('#contact').value})})
  const data=await response.json()
  if(request!==pending)return
  session=data.session
  context=data.followup?(context||message):null
  if(data.text.includes('confirm the order ID'))$('details').open=true
  reply.textContent=data.text
  for(const label of data.options){
   const button=document.createElement('button')
   button.textContent=label
   button.onclick=label==='Other topics'?reset:()=>ask(label)
   chat.append(button)
  }
 }catch{reply.textContent='Couldn’t connect. Please try again.'}
 finally{if(request===pending)pending=null}
 chat.scrollTop=chat.scrollHeight
}
$('form').onsubmit=e=>{e.preventDefault();ask(input.value.trim())}
