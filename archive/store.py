import json,os,sys,sqlite3,csv
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from inbox import Inbox
from records import Result
os.umask(0o077)
import fcntl,subprocess
from datetime import datetime
from zoneinfo import ZoneInfo
from records import orders,write_csv
lock=open(__file__,'rb')
fcntl.flock(lock,fcntl.LOCK_EX)
payload=json.load(sys.stdin)
batch=Inbox.model_validate(payload['batch']) if 'batch' in payload else None
if batch:
    results={r.chat_id:r for r in map(Result.model_validate,payload['results'])}
    if set(results)!={c.chat_id for c in batch.chats}:raise ValueError('Incomplete batch')
db=sqlite3.connect('data/support.sqlite3')
db.execute('PRAGMA foreign_keys=ON')
db.executescript("""
CREATE TABLE IF NOT EXISTS chats(id INTEGER PRIMARY KEY,company TEXT,report_date TEXT,timezone TEXT,chat_id TEXT,received_at TEXT,channel TEXT,customer_name TEXT,from_contact TEXT,UNIQUE(company,chat_id,received_at));
CREATE TABLE IF NOT EXISTS messages(chat INTEGER REFERENCES chats(id),seq INTEGER,sender TEXT,body TEXT,PRIMARY KEY(chat,seq));
CREATE TABLE IF NOT EXISTS decisions(chat INTEGER PRIMARY KEY REFERENCES chats(id),order_id TEXT,verified INTEGER,action TEXT,amount INTEGER,clauses TEXT,reply TEXT,note TEXT);
""")
with db:
    if not batch:
        r=Result.model_validate(payload['result']) if payload.get('result') else None
        session=payload['session']
        now=datetime.now(ZoneInfo('Asia/Kolkata'))
        name=orders[r.order_id][0]['customer_name'] if r and r.verified else ''
        seq=db.execute('SELECT count(*) FROM messages m JOIN chats c ON c.id=m.chat WHERE c.chat_id=?',(session,)).fetchone()[0]
        i=db.execute('INSERT INTO chats(company,chat_id,received_at,report_date,timezone,channel,customer_name,from_contact) VALUES(?,?,?,?,?,?,?,?)',
           ('Nookwell Home',session,now.isoformat(),str(now.date()),'Asia/Kolkata','website',name,payload['contact'])).lastrowid
        db.executemany('INSERT INTO messages VALUES(?,?,?,?)',[(i,seq+1,'customer',payload['message']),(i,seq+2,'assistant',payload['reply'])])
        if r:
            db.execute('INSERT INTO decisions VALUES(?,?,?,?,?,?,?,?)',(i,*list(r.model_dump().values())[1:]))
    for c in batch.chats if batch else []:
        key=(batch.company,c.chat_id,c.received_at.isoformat())
        db.execute('INSERT OR IGNORE INTO chats(company,chat_id,received_at,report_date,timezone,channel,customer_name,from_contact) VALUES(?,?,?,?,?,?,?,?)',(*key,str(batch.today),batch.timezone,c.channel,c.customer_name,c.from_contact))
        row=db.execute('SELECT id,channel,customer_name,from_contact FROM chats WHERE company=? AND chat_id=? AND received_at=?',key).fetchone()
        if row[1:]!=(c.channel,c.customer_name,c.from_contact):raise ValueError('Conversation identity changed')
        i=row[0]
        old=list(db.execute('SELECT sender,body FROM messages WHERE chat=? ORDER BY seq',(i,)))
        new=[(m.sender,m.text) for m in c.messages]
        if old!=new[:len(old)]:raise ValueError('Transcript conflict')
        db.executemany('INSERT INTO messages VALUES(?,?,?,?)',[(i,j,*new[j-1]) for j in range(len(old)+1,len(new)+1)])
        result=results[c.chat_id]
        db.execute('INSERT OR REPLACE INTO decisions VALUES(?,?,?,?,?,?,?,?)',(i,*list(result.model_dump().values())[1:]))
order=' ORDER BY c.id'
def exports():
    for row in db.execute('SELECT c.chat_id,d.order_id,d.verified,d.action,d.amount,d.clauses,d.reply,d.note FROM chats c JOIN decisions d ON d.chat=c.id'+order):
        yield Result(chat_id=row[0],order_id=row[1],verified=bool(row[2]),action=row[3],refund_amount_inr=row[4],policy_clauses=row[5],reply_to_customer=row[6],internal_note=row[7]).model_dump()
write_csv(Path('output/results.csv'),exports())
node=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node'

snapshot=json.dumps([list(db.execute('SELECT c.chat_id,c.received_at,c.customer_name,d.order_id,d.verified,d.action,d.amount,d.clauses,d.reply,d.note FROM chats c JOIN decisions d ON d.chat=c.id'+order)),list(db.execute('SELECT c.chat_id,c.received_at,m.seq,m.sender,m.body,c.customer_name,c.channel,c.from_contact FROM chats c JOIN messages m ON m.chat=c.id'+order+',m.seq'))])
subprocess.run([node,'archive/build.mjs'],input=snapshot,text=True,check=True,stdout=sys.stderr)
print('null')
