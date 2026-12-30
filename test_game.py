import unittest, threading, json, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
import server as g

class GameTests(unittest.TestCase):
    def setUp(self): g.ROOMS.clear()
    def test_deck(self):
        d=g.deck(); self.assertEqual(len(d),108); self.assertEqual(len({c['id'] for c in d}),108)
    def test_combos(self):
        p=g.player('test'); p['table']=[{'type':t} for t in ['tempura']*3+['sashimi']*3+['dumpling']*6+['egg','salmon']]+[{'type':'squid','boost':True}]
        self.assertEqual(g.base_score(p),{'Tempura':5,'Sashimi':10,'Dumplings':15,'Nigiri':12,'Maki':0,'Pudding':0})
    def test_chopsticks_and_wasabi(self):
        p=g.player('test'); p['table']=[{'id':1,'type':'chopsticks'}];p['hand']=[{'id':2,'type':'wasabi'},{'id':3,'type':'squid'},{'id':4,'type':'egg'}];p['pick']=[2,3];g.play_cards(p)
        self.assertEqual({c['id'] for c in p['hand']},{1,4});self.assertTrue(p['table'][1]['boost']);self.assertEqual(g.base_score(p)['Nigiri'],9)
    def test_maki_pudding_ties(self):
        r,p=g.new_room('A',3); r['round']=3
        for q,types,pud in zip(r['players'],[['maki3'],['maki3'],['maki2'],[]],[4,4,0,0]):q['table']=[{'type':t} for t in types];q['pudding']=pud
        g.round_score(r); self.assertEqual([x['detail']['Maki'] for x in r['results']],[3,3,0,0]);self.assertEqual([x['detail']['Pudding'] for x in r['results']],[3,3,-3,-3]);self.assertEqual(len(r['winners']),2)
    def test_full_games(self):
        for n in range(2,6):
            for _ in range(8):
                r,p=g.new_room('A',n-1);p['bot']=True;r['deck']=g.deck();g.start_round(r)
                for roundnum in range(1,4):
                    for turn in range(12-n):
                        g.advance(r);self.assertEqual(r['phase'],'reveal');r['deadline']=0;g.advance(r)
                        if turn<11-n:
                            self.assertEqual(r['phase'],'draft');self.assertEqual(len({len(q['hand']) for q in r['players']}),1)
                        self.assertEqual(sum(len(q['table'])+len(q['hand']) for q in r['players']),n*(12-n))
                        ids=[c['id'] for q in r['players'] for c in q['table']+q['hand']];self.assertEqual(len(ids),len(set(ids)))
                    self.assertEqual(r['phase'],'finished' if roundnum==3 else 'round_end')
                    if roundnum<3:g.start_round(r)
                self.assertTrue(r['winners']);self.assertEqual(len(r['history']),3)
    def test_http_privacy(self):
        http=ThreadingHTTPServer(('127.0.0.1',0),g.Handler);threading.Thread(target=http.serve_forever,daemon=True).start();url='http://127.0.0.1:'+str(http.server_port)
        def call(action,d):
            req=urllib.request.Request(url+'/api/'+action,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'});return json.load(urllib.request.urlopen(req))
        try:
            a=call('create',{'name':'A'});code=a['state']['code'];b=call('join',{'name':'B','code':code});sa={'code':code,'token':a['token']};sb={'code':code,'token':b['token']};a=call('start',sa)['state'];b=call('state',sb)['state'];self.assertEqual(len(a['hand']),10);self.assertFalse(set(c['id'] for c in a['hand'])&set(c['id'] for c in b['hand']));self.assertNotIn('hand',a['players'][1]);self.assertNotIn('token',a['players'][1]);a=call('pick',{**sa,'ids':[a['hand'][0]['id']],'round':1,'turn':1})['state'];self.assertEqual(a['phase'],'draft');b=call('state',sb)['state'];self.assertIsNone(b['pick']);self.assertTrue(b['players'][0]['ready']);b=call('pick',{**sb,'ids':[b['hand'][0]['id']],'round':1,'turn':1})['state'];self.assertEqual(b['phase'],'reveal');self.assertEqual(len(b['reveal']),2)
            with self.assertRaises(urllib.error.HTTPError):call('state',{'code':code,'token':'bad'})
        finally:http.shutdown();http.server_close()
if __name__=='__main__':unittest.main()
