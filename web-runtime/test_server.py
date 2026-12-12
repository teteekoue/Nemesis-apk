"""Offline tests: fake provider only, never submits credentials or consumes credits."""
import base64, importlib.util, json, os, tempfile, threading, unittest
from unittest.mock import patch
from http.client import HTTPConnection
from pathlib import Path

TEMP = tempfile.TemporaryDirectory()
os.environ['HOME'] = TEMP.name
spec = importlib.util.spec_from_file_location('web_runtime',Path(__file__).with_name('server.py'))
server = importlib.util.module_from_spec(spec); spec.loader.exec_module(server)

class BridgeTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
  cls.port=cls.http.server_port
  cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start()
 @classmethod
 def tearDownClass(cls):
  cls.http.shutdown();cls.http.server_close();cls.thread.join();TEMP.cleanup()
 def request(self,method,path,body=None,origin=None):
  c=HTTPConnection('127.0.0.1',self.port,timeout=10);host='127.0.0.1:'+str(self.port)
  headers={'Host':host}
  if body is not None:headers.update({'Content-Type':'application/json','Origin':origin or 'http://'+host});body=json.dumps(body)
  c.request(method,path,body,headers);r=c.getresponse();result=(r.status,json.loads(r.read()));c.close();return result
 def test_real_pipeline_with_offline_provider(self):
  model={'id':'fixture/model','context':0,'modalities':['text'],'efforts':None,'can_disable':None}
  with patch.object(server.th,'catalog',return_value=[model]):
   status,result=self.request('POST','/api/catalog',{'key':'test-fixture-key'})
  self.assertEqual(status,200);self.assertEqual(result['models'],[model])
  status,result=self.request('POST','/api/create',{'mode':'code'});self.assertTrue(result['ok']);sid=result['id']
  with patch.object(server.th,'complete',return_value='Réponse de test.'):
   status,result=self.request('POST','/api/send',{'id':sid,'text':'Bonjour','model':model['id']})
  self.assertEqual(status,200);self.assertTrue(result['ok'],result)
  _,session=self.request('GET','/api/session?id='+sid)
  self.assertEqual([m['text'] for m in session['messages'] if m['role'] in ('user','assistant')],['Bonjour','Réponse de test.'])
  self.assertTrue(server.dispatch('code',sid,'bash',{'command':'printf shell-test'}, {'bash':server.BASH})['success'])
  self.request('POST','/api/forget',{})
 def test_projects_share_files_and_instructions_in_both_modes(self):
  status,project=self.request('POST','/api/project/create',{'name':'Projet de test','instructions':'Répondre de manière concise.'})
  self.assertEqual(status,200);self.assertTrue(project['ok'],project);pid=project['id']
  _,agent=self.request('POST','/api/create',{'mode':'agent','project_id':pid})
  _,code=self.request('POST','/api/create',{'mode':'code','project_id':pid})
  self.assertTrue(agent['ok']);self.assertTrue(code['ok'])
  content=base64.b64encode(b'project fixture').decode()
  status,result=self.request('POST','/api/project/upload',{'project':pid,'name':'notes.txt','data':content})
  self.assertEqual(status,200);self.assertTrue(result['ok'])
  status,_=self.request('POST','/api/project/upload',{'project':pid,'name':'notes.txt','data':content});self.assertEqual(status,409)
  status,_=self.request('POST','/api/project/upload',{'project':pid,'name':'../bad.txt','data':content});self.assertEqual(status,400)
  for session in (agent['id'],code['id']):
   _,listing=self.request('GET','/api/files?session='+session);self.assertEqual(listing['files'][0]['path'],'notes.txt')
   _,f=self.request('GET','/api/file?session='+session+'&path=notes.txt');self.assertEqual(base64.b64decode(f['data']),b'project fixture')
  self.assertEqual(server.workspace_for(agent['id']),server.workspace_for(code['id']))
  prompt=server.host_prompt('work',agent['id']);self.assertIn('Répondre de manière concise',prompt);self.assertIn('notes.txt',prompt);self.assertIn('agent IA personnel',prompt)
  self.assertIn('NEMESIS Code',server.host_prompt('code',code['id']))
  model={'id':'fixture/project','context':0,'modalities':['text'],'efforts':None,'can_disable':None}
  with patch.object(server.th,'catalog',return_value=[model]):self.request('POST','/api/catalog',{'key':'test-fixture-key'})
  with patch.object(server.th,'complete',return_value='Projet prêt.'):
   _,r=self.request('POST','/api/send',{'id':agent['id'],'text':'Bonjour','model':model['id']})
  self.assertTrue(r['ok'],r)
  self.request('POST','/api/forget',{})
 def test_separate_session_workspace_and_path_traversal(self):
  _,a=self.request('POST','/api/create',{'mode':'agent'});_,b=self.request('POST','/api/create',{'mode':'code'})
  self.assertNotEqual(server.workspace_for(a['id']),server.workspace_for(b['id']))
  status,_=self.request('GET','/api/file?session='+a['id']+'&path=../notes.txt');self.assertEqual(status,400)
 def test_publish_artifact_roundtrip_and_missing_rejection(self):
  _,session=self.request('POST','/api/create',{'mode':'code'});sid=session['id']
  root=server.workspace_for(sid);(root/'demo.md').write_text('# Bonjour\n\nUn document de test.',encoding='utf-8')
  model={'id':'fixture/artifact','context':0,'modalities':['text'],'efforts':None,'can_disable':None}
  with patch.object(server.th,'catalog',return_value=[model]):self.request('POST','/api/catalog',{'key':'test-fixture-key'})
  call={'tool_calls':[{'id':'test-call-1','type':'function','function':{'name':'publish_artifact','arguments':json.dumps({'path':'demo.md','title':'Mon document'})}}]}
  with patch.object(server.th,'complete',side_effect=[call,'Voici le document demandé.']):
   _,result=self.request('POST','/api/send',{'id':sid,'text':'Montre le document','model':model['id']})
  self.assertTrue(result['ok'],result)
  _,artifacts=self.request('GET','/api/artifacts');a=next(x for x in artifacts if x['session_id']==sid)
  self.assertTrue(a['available']);self.assertEqual((a['title'],a['path']),('Mon document','demo.md'))
  _,detail=self.request('GET','/api/file?session='+sid+'&path=demo.md');self.assertIn(b'Bonjour',base64.b64decode(detail['data']))
  bad=server.dispatch('code',sid,'publish_artifact',{'path':'../outside','title':'Mauvais'}, {'publish_artifact':server.PUBLISH})
  self.assertFalse(bad['success'])
  self.request('POST','/api/forget',{})
 def test_personal_profile_and_memory_agent_tool(self):
  status,r=self.request('POST','/api/preferences',{'memory_enabled':True,'display_name':'Awa','occupation':'Développeuse','about':'Aime Python','custom_instructions':'Réponds brièvement.'})
  self.assertEqual(status,200);self.assertTrue(r['preferences']['memory_enabled'])
  _,sess=self.request('POST','/api/create',{'mode':'agent'});sid=sess['id']
  prompt=server.host_prompt('work',sid)
  self.assertIn('Awa',prompt);self.assertIn('Développeuse',prompt);self.assertIn('memory_add automatiquement',prompt)
  self.assertIn('memory_add',server.host_inventory('work',sid))
  model={'id':'fixture/memory','context':0,'modalities':['text'],'efforts':None,'can_disable':None}
  with patch.object(server.th,'catalog',return_value=[model]):self.request('POST','/api/catalog',{'key':'test-fixture-key'})
  call={'tool_calls':[{'id':'memory-fixture','type':'function','function':{'name':'memory_add','arguments':json.dumps({'content':'Préfère les réponses concises.'})}}]}
  with patch.object(server.th,'complete',side_effect=[call,'Je le retiens.']):
   _,r=self.request('POST','/api/send',{'id':sid,'text':'Je préfère les réponses concises.','model':model['id']})
  self.assertTrue(r['ok'],r)
  _,memories=self.request('GET','/api/memory');item=next(m for m in memories if m['content']=='Préfère les réponses concises.')
  self.assertIn('Préfère les réponses concises.',server.host_prompt('work',sid))
  _,r=self.request('POST','/api/memory/update',{'id':item['id'],'content':'Préfère des explications pratiques.'});self.assertTrue(r['ok'])
  _,r=self.request('POST','/api/preferences',{'memory_enabled':False});self.assertFalse(r['preferences']['memory_enabled'])
  self.assertNotIn('memory_add',server.host_inventory('work',sid));self.assertNotIn('Préfère des explications pratiques.',server.host_prompt('work',sid))
  old={'memory_add':{'type':'function','function':dict(name='memory_add',**server.agent_capabilities.SPECS['memory_add'])}}
  self.assertFalse(server.dispatch('work',sid,'memory_add',{'content':'Ajout refusé'},old)['success'])
  _,r=self.request('POST','/api/memory/delete',{'id':item['id']});self.assertTrue(r['ok'])
  self.request('POST','/api/preferences',{'memory_enabled':True,'display_name':'','occupation':'','about':'','custom_instructions':''})
  self.request('POST','/api/forget',{})
 def test_unsupported_environment_does_not_change_host(self):
  _,d=self.request('GET','/api/environments');self.assertEqual(d['active'],'host')
  status,_=self.request('POST','/api/environment/select',{'id':'alpine'});self.assertEqual(status,400)
  _,d=self.request('GET','/api/environments');self.assertEqual(d['active'],'host')
 def test_foreign_origin_rejected(self):
  status,_=self.request('POST','/api/create',{'mode':'agent'},'https://other.example')
  self.assertEqual(status,403)

if __name__=='__main__':unittest.main()
