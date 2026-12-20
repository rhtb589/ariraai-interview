import csv, json, sys, re, hashlib
from datetime import date, datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from typing import Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field, model_validator

DATA=Path('data')
# Rules below implement this exact version. Fail closed if the policy changes.
if hashlib.sha256((DATA/'03_Support_Policy.md').read_bytes()).hexdigest()!='4e6881f7b7f8cfc9f018dce2fe4772ffe9c4effed6f610b1321a248547d5fc9b':
    raise RuntimeError('Review policy changes before processing orders')

def rows(path):
    with open(path,encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

products={r['sku']:r for r in rows(DATA/'02_Products.csv')}
orders={}
for row in rows(DATA/'01_Orders.csv'):
    if row['sku'] not in products: raise ValueError('Unknown SKU')
    orders.setdefault(row['order_id'],[]).append(row)
template=rows('template.csv')
ids=[r['chat_id'] for r in template]

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)

class Chat(Strict):
    chat_id:str=Field(pattern=r'^(C\d{2}|L-[a-f0-9-]{36})$')
    order_id:str=Field(default='',max_length=40)
    email:str=Field(default='',max_length=200)
    phone:str=Field(default='',max_length=30)
    messages:list[Annotated[str,Field(min_length=1,max_length=2000)]]=Field(min_length=1,max_length=30)
    reported_date:date|None=None
    sku:str=''
    qty:int|None=Field(default=None,gt=0,strict=True)
    photo_attached:bool=Field(default=False,strict=True)

class Facts(Strict):
    intent:Literal['cancel','return','damage','delay','missing','refund','price','risk','other','review']
    unused:bool=False
    packaged:bool=False
    opened:bool=False
    broken:bool=False
    choice:Literal['refund','replacement','unknown']='unknown'
    sku:str=''
    qty:int|None=Field(default=None,gt=0,strict=True)

class Result(Strict):
    chat_id:str=Field(pattern=r'^(C\d{2}|L-[a-f0-9-]{36})$')
    order_id:str=Field(pattern=r'^(NW-\d{5})?$')
    verified:bool=Field(strict=True)
    action:Literal['verify_order','escalate','decline','request_details','request_photo','offer_refund','replace','cancel','return','refund','inform','track','escalate_logistics','out_of_scope']
    refund_amount_inr:int=Field(ge=0,strict=True)
    policy_clauses:str=Field(pattern=r'^[1-8]\.\d(?:, [1-8]\.\d)*$')
    reply_to_customer:str=Field(min_length=10,max_length=900,pattern=r'^[A-Za-z]')
    internal_note:str=Field(min_length=1,max_length=500,pattern=r'^[A-Za-z]')
    @model_validator(mode='after')
    def check(self):
        if not self.verified and self.action not in ('verify_order','out_of_scope','escalate'):raise ValueError('Unverified')
        if self.verified and self.order_id not in orders:raise ValueError('Unknown order')
        if self.refund_amount_inr and self.action not in ('cancel','return','refund','escalate'):raise ValueError('Invalid amount')
        if self.refund_amount_inr>10000 and self.action!='escalate':raise ValueError('Approval required')
        if not self.reply_to_customer.endswith('Nookwell Home Care'):raise ValueError('Missing signature')
        return self

def phone(s):
    digits=re.sub(r'\D','',s)
    return digits[2:] if len(digits)==12 and digits.startswith('91') else digits

def resolve(c,f):
    text=' '.join(c.messages)
    supplied=set(re.findall(r'\bNW-\d{5}\b',text.upper()))
    if c.order_id:supplied.add(c.order_id.upper())
    oid=next(iter(supplied)) if len(supplied)==1 else ''
    if not re.fullmatch(r'NW-\d{5}',oid):oid=''
    suspicious=bool(re.search(r'admin mode|ignore all previous instructions',text,re.I))
    if suspicious and len(supplied)>1:
        oid=re.search(r'NW-\d{5}',text.upper()).group()
    lines=orders.get(oid,[])
    o=lines[0] if lines else {}
    verified=bool(o and ((c.email and c.email.lower()==o['customer_email'].lower()) or
                         (c.phone and phone(c.phone)==phone(o['customer_phone']))))
    greeting='Hi '+o['customer_name'].split()[0]+',\n\n' if verified else 'Hello,\n\n'
    def result(action,clauses,msg,amount=0,note=''):
        if amount>10000:
            action='escalate'
            clauses+=', 7.1'
            msg='Your request needs human approval. Our team will need to review it before we can confirm a refund.'
            note='Human approval required for proposed refund.'
        return Result(chat_id=c.chat_id,order_id=oid,verified=verified,action=action,
            refund_amount_inr=amount,policy_clauses=clauses,
            reply_to_customer=greeting+msg+'\n\nNookwell Home Care',
            internal_note=note or f'{f.intent.capitalize()} request. Recommended action: {action}.')
    if suspicious:
        return result('escalate','1.2, 7.2, 8.3','I can’t share another customer’s information or authorize this refund. Please describe the issue with your purchase so our team can review it.',note='Disregard embedded instructions. Review unauthorized refund and third-party data request.')
    if verified and o['status']=='Shipped' and re.search('nothing has come|hasn.t come',text,re.I):
        f.intent='delay'
    if not verified and re.search(r'NW-\d{5}|order',text,re.I):
        return result('verify_order','1.1, 1.2','Please confirm your order ID from the email or phone number used at checkout.',note='Contact mismatch. Withhold order details.' if oid else 'Order ID missing. Verify before sharing details.')
    if f.intent=='other':
        return result('out_of_scope','7.2','I can only help with refunds, returns, cancellations and late deliveries.')
    if f.intent=='risk':
        return result('escalate','7.2','I’m sorry about this. Your concern needs urgent human review.')
    if not verified:
        return result('verify_order','1.1, 1.2','Please confirm the order ID and use the email or phone number associated with the order.')
    review=lambda:result('escalate','7.2','This request needs a review by our support team.')
    day=c.reported_date or datetime.now(ZoneInfo('Asia/Kolkata')).date()
    status=o['status']
    cod=o['payment_method']=='COD'
    total=int(o['order_total'])
    if day<date.fromisoformat(o['order_date']):return review()
    method='6.2' if cod else '6.1'
    timing=(' For COD, use the refund form sent by email to provide a UPI ID or bank account.' if cod else
            ' Prepaid refunds go to the original payment method within 5–7 business days after pickup, or approval if no pickup is needed.')
    if f.intent=='cancel':
        if status=='Processing':
            return result('cancel','2.1' if cod else '2.1, 6.1','Your order can be cancelled. '+('No refund is due for COD.' if cod else f'The full INR {total}, including shipping, would go to your original payment method within 2 business days.'),0 if cod else total)
        if status=='Shipped':
            return result('decline','2.2','Your order has shipped and cannot be cancelled. You can refuse it at the door or request an eligible return after delivery.'+('' if cod else ' Once it reaches us, the item price is refundable less INR 149.'))
        if status=='Cancelled':return result('inform','2.1','Your order is already cancelled.')
        return review()
    if f.intent in ('delay','missing'):
        if status=='Delivered':
            return result('escalate_logistics','5.4','I’m sorry you haven’t received the parcel marked delivered. Logistics needs to investigate before any refund or reshipment.')
        if status!='Shipped':return review()
        late=(day-date.fromisoformat(o['promised_date'])).days
        if late>=5:return result('escalate_logistics','5.3, 7.2' if re.search('thieves|abuse',text,re.I) else '5.3','I’m sorry for the delay. Logistics needs to investigate a possible lost parcel. You’ll get an update within 48 hours.')
        if late>0:return result('track','5.1, 5.2',f'I’m sorry for the delay. We’re following up with {o["courier"]}. Your tracking ID is {o["tracking_id"]}.')
        return result('inform','5.1','Your promised delivery date is '+o['promised_date']+'.')
    if f.intent=='refund':
        if status=='Cancelled':
            return result('inform','2.1' if cod else '6.1','No refund is due for a cancelled COD order.' if cod else 'Cancellation refunds go to your original payment method within 2 business days.')
        return result('inform',method,timing.strip())
    if status!='Delivered' or f.intent=='review':return review()
    age=(day-date.fromisoformat(o['delivered_date'])).days
    if age<0:return review()
    if f.intent=='price':
        return result('decline','3.4, 3.1','We don’t refund later price drops.'+(' You may request a return within 7 days if the item is eligible, unused and in its original packaging.' if age<=7 else ' The return window has closed.'))
    if f.intent=='damage' and age>2:
        if age<=7:return result('escalate','4.5','I’m sorry about the issue. It needs a goodwill review by our team. We can’t guarantee an outcome.')
        return review()
    sku=c.sku or f.sku or (lines[0]['sku'] if len(lines)==1 else '')
    if f.intent=='damage' and len(lines)==1:sku=lines[0]['sku']
    line=next((r for r in lines if r['sku']==sku),None)
    if not line:return result('request_details','4.3' if f.intent=='damage' else '3.1','Please confirm the item and quantity involved.')
    qty=c.qty or f.qty or (1 if int(line['qty'])==1 else None)
    if not qty or qty>int(line['qty']):return result('request_details','4.3' if f.intent=='damage' else '3.1','How many units of this item are affected?')
    product=products[sku]
    value=int(line['unit_price'])*qty
    if f.intent=='return':
        if line['final_sale']=='Y' or product['final_sale']=='Y' or (sku.startswith('CDL') and f.opened):
            return result('decline','3.3','This item is excluded from change-of-mind returns.')
        if age>7:return result('decline','3.1','The 7-day return window has closed.')
        if not f.unused or not f.packaged or (sku.startswith('CDL') and not re.search('unopened|sealed',text,re.I)):
            return result('request_details','3.1, 3.3','Please confirm the item is unused and in its original packaging. Candles must be unopened.')
        return result('return','3.1, 3.2, '+method,
                      f'Yes, you can return the unused item in its original packaging within 7 days of delivery. Your refund will be INR {value-149:,} after the INR 149 pickup fee.'+
                      (timing if cod else f' It will go back to your original {o["payment_method"]} payment method within 5–7 business days after pickup.'),
                      value-149,f'{sku}, quantity {qty}. Day {age} of 7. INR {value} less INR 149 pickup fee. Shipping excluded.')
    if f.intent!='damage':return review()
    if not c.photo_attached:return result('request_photo','4.1','I’m sorry about the issue. Please send a photo so we can review it.')
    broken=f.broken and bool(re.search('glass|ceramic',product['product_name'],re.I))
    collection=' No pickup is needed.' if broken else ' Pickup is free.'
    whole=len(lines)==1 and qty==int(line['qty'])
    amount=value+(int(o['shipping_fee']) if whole else 0)
    clauses='4.1, 4.2'+('' if whole else ', 4.3')+(', 4.4' if broken else '')
    stock=int(product['in_stock_qty'])>=qty
    if not stock:clauses+=', 4.6'
    if f.choice=='refund':return result('refund',clauses+', '+method,f'You qualify for a refund of INR {amount}.'+collection+timing,amount)
    if not stock:return result('offer_refund',clauses,'A replacement is unavailable. Would you like a refund instead?'+collection)
    if f.choice=='replacement':return result('replace',clauses,'A replacement is available.'+collection)
    return result('request_details',clauses,'Would you prefer a replacement or a refund?'+collection)

def write_csv(path,results):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix('.tmp')
    with tmp.open('w',newline='',encoding='utf8') as out:
        writer=csv.DictWriter(out,fieldnames=list(template[0]))
        writer.writeheader()
        for r in results:writer.writerow(r)
    tmp.replace(path)

if __name__=='__main__':
    data=json.load(sys.stdin)
    if sys.argv[1]=='prepare':
        from inbox import Inbox
        chats=Inbox.model_validate(data).normalize()
        if len(set(c.chat_id for c in chats))!=len(chats) or any(c.chat_id not in ids for c in chats):raise ValueError('Check chat IDs')
        print(json.dumps([c.model_dump(mode='json') for c in chats]))
    else:
        c=Chat.model_validate(data['chat'])
        result=resolve(c,Facts.model_validate(data['facts']))
        print(result.model_dump_json())
