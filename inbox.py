from datetime import date,datetime
from typing import Literal
from zoneinfo import ZoneInfo
from pydantic import Field,field_validator,model_validator
from records import Strict,Chat,ids

class Message(Strict):
    sender:Literal['customer','agent']=Field(alias='from')
    text:str=Field(min_length=1,max_length=2000)

class Conversation(Strict):
    chat_id:str
    received_at:datetime
    channel:Literal['email','whatsapp']
    customer_name:str=Field(min_length=1,max_length=120)
    from_contact:str=Field(max_length=200)
    messages:list[Message]=Field(min_length=1,max_length=30)

    @model_validator(mode='after')
    def validate_contact(self):
        import re
        pattern=r'[^\s@]+@[^\s@]+\.[^\s@]+' if self.channel=='email' else r'(?:\+91 *)?(?:[0-9] *){10}'
        if not re.fullmatch(pattern,self.from_contact) or not any(m.sender=='customer' for m in self.messages):
            raise ValueError('Invalid contact or missing customer message')
        return self

    @field_validator('received_at',mode='before')
    @classmethod
    def timestamp(cls,value):
        if not isinstance(value,str) or 'T' not in value or not value.endswith('+05:30'):
            raise ValueError('Expected timestamp with India offset')
        return datetime.fromisoformat(value)

class Inbox(Strict):
    company:Literal['Nookwell Home']
    today:date
    timezone:Literal['Asia/Kolkata']
    chats:list[Conversation]=Field(min_length=1,max_length=len(ids))

    @field_validator('today',mode='before')
    @classmethod
    def calendar_day(cls,value):
        if not isinstance(value,str) or len(value)!=10:raise ValueError('Expected YYYY-MM-DD')
        return date.fromisoformat(value)

    @model_validator(mode='after')
    def check(self):
        keys=[c.chat_id for c in self.chats]
        if len(set(keys))!=len(keys) or not set(keys)<=set(ids):raise ValueError('Invalid or duplicate ID')
        if any(c.received_at.date()>self.today for c in self.chats):raise ValueError('Future chat')
        return self

    def normalize(self):
        return [Chat(chat_id=c.chat_id,email=c.from_contact if c.channel=='email' else '',
                     phone=c.from_contact if c.channel=='whatsapp' else '',
                     photo_attached=any('[photo:' in m.text.lower() for m in c.messages if m.sender=='customer'),
                     reported_date=c.received_at.astimezone(ZoneInfo(self.timezone)).date(),
                     messages=[m.text for m in c.messages if m.sender=="customer"]) for c in self.chats]
