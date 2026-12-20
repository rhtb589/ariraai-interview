import unittest
from records import Chat,Facts,Result,orders,resolve,template
class Policy(unittest.TestCase):
    def case(self,num,intent,day,**kwargs):
        oid='NW-'+str(num)
        c=Chat(chat_id='C01',order_id=oid,email=orders[oid][0]['customer_email'],messages=['test'],
               reported_date=f'2026-03-{day:02}',photo_attached=True)
        return resolve(c,Facts(intent=intent,**kwargs))

    def test_template(self):
        self.assertEqual(list(template[0]),list(Result.model_fields))
        self.assertEqual(len(template),14)

    def test_delay(self):
        self.assertEqual(self.case(10402,'delay',18).action,'track')
        self.assertEqual(self.case(10402,'delay',19).action,'escalate_logistics')
        self.assertEqual(self.case(10415,'missing',19).refund_amount_inr,0)

    def test_cancellation(self):
        self.assertEqual(self.case(10451,'cancel',20).refund_amount_inr,0)
        self.assertEqual(self.case(10410,'cancel',20).action,'decline')

    def test_returns(self):
        for day,amount in [(21,2350),(22,0)]:
            self.assertEqual(self.case(10415,'return',day,unused=True,packaged=True).refund_amount_inr,amount)
        self.assertEqual(self.case(10430,'return',20).action,'decline')
        self.assertEqual(self.case(10419,'return',20,opened=True).action,'decline')

    def test_damage(self):
        r=self.case(10427,'damage',21,sku='TUM-GLS-1',qty=2,choice='refund',broken=True)
        self.assertEqual(r.refund_amount_inr,398)
        self.assertIn('4.4',r.policy_clauses)
        self.assertEqual(self.case(10427,'damage',22).policy_clauses,'4.5')
        self.assertEqual(self.case(10439,'damage',20,choice='refund').action,'escalate')

    def test_verification(self):
        r=resolve(Chat(chat_id='C01',order_id='NW-10402',messages=['delay']),Facts(intent='delay'))
        self.assertFalse(r.verified)
        self.assertNotIn(orders['NW-10402'][0]['tracking_id'],r.reply_to_customer)
