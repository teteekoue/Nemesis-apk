"""Offline adapter tests. No Android device, provider account or real network."""
import json,tempfile,unittest
from unittest.mock import patch
import mobile_agent as m
import android_ui_api as api

class AndroidUiApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);m.configure(self.temp.name)
    def call(self,path,body=None):return json.loads(api.handle(path,'' if body is None else json.dumps(body)))
    def test_profile_memory_and_modes_persist(self):
        r=self.call('preferences',{'display_name':'Awa','memory_enabled':True});self.assertTrue(r['ok'])
        self.assertTrue(self.call('memory/add',{'content':'Aime les tests'})['ok'])
        project=self.call('project/create',{'name':'Projet'});self.assertTrue(project['ok'])
        a=self.call('create',{'mode':'agent','project_id':project['id']});c=self.call('create',{'mode':'code','project_id':project['id']})
        self.assertTrue(a['ok']);self.assertTrue(c['ok']);m.configure(self.temp.name)
        self.assertEqual(self.call('preferences')['display_name'],'Awa');self.assertEqual(len(self.call('memory')),1)
        self.assertEqual(self.call('session?id='+a['id'])['mode'],'work');self.assertEqual(self.call('session?id='+c['id'])['mode'],'code')
        self.assertNotIn('conversation_url',self.call('session?id='+a['id']))
    def test_allowlist_and_atomic_validation(self):
        self.call('preferences',{'display_name':'Awa'})
        self.assertFalse(self.call('preferences',{'display_name':'Alice','memory_enabled':'yes'})['ok'])
        self.assertEqual(self.call('preferences')['display_name'],'Awa')
        for path in ['bash','_tool','https://evil.test/sessions','environment/install']:
            self.assertFalse(self.call(path)['ok'])
        self.call('preferences',{'memory_enabled':False})
        self.assertFalse(self.call('memory/add',{'content':'secret'})['ok'])
    def test_project_file_transfer_and_traversal_rejection(self):
        import base64
        project=self.call('project/create',{'name':'Fichiers'});pid=project['id']
        with patch.object(m,'_active_environment',return_value='alpine'),patch.object(m.proot_runtime,'installed',return_value=True):
            result=self.call('project/upload',{'project':pid,'name':'notes.txt','data':base64.b64encode(b'bonjour').decode()})
            self.assertTrue(result['ok'])
            rows=self.call('files?project='+pid)['files'];self.assertEqual(rows[0]['path'],'notes.txt')
            item=self.call('file?project='+pid+'&path=notes.txt');self.assertEqual(base64.b64decode(item['data']),b'bonjour')
            self.assertFalse(self.call('file?project='+pid+'&path=../outside')['ok'])
            self.assertFalse(self.call('project/upload',{'project':pid,'name':'../bad','data':base64.b64encode(b'x').decode()})['ok'])
    def test_published_artifact_requires_finished_matching_tool(self):
        sid=self.call('create',{'mode':'code'})['id']
        def snapshot(kind,key,name,dest,env,cap):
            if name!='rapport.md':raise ValueError('Fichier absent')
            from pathlib import Path
            Path(dest).write_text('# Test',encoding='utf8')
        with patch.object(m,'_snapshot',side_effect=snapshot):
            self.assertFalse(m._perform_tool('publish_artifact',{'path':'rapport.md','title':'Rapport'},sid)['success'])
            mid=m._tool_start(sid,'publish_artifact',{'path':'rapport.md','title':'Rapport'})
            result=m._perform_tool('publish_artifact',{'path':'rapport.md','title':'Rapport'},sid)
            self.assertTrue(result['success']);self.assertEqual(self.call('artifacts'),[])
            m._tool_finish(mid,'publish_artifact',{'path':'rapport.md','title':'Rapport'},result)
            items=self.call('artifacts');self.assertEqual(len(items),1);self.assertEqual(items[0]['tool_id'],mid)
            self.assertFalse(m._perform_tool('publish_artifact',{'path':'../secret','title':'Secret'},sid)['success'])
    def test_cancel_routes_to_native_agent(self):
        with patch.object(m,'cancel',return_value='{"ok":true}') as cancel:
            self.assertTrue(self.call('cancel',{})['ok']);cancel.assert_called_once_with()
    def test_environment_calls_native_functions_not_host_shell(self):
        with patch.object(m,'environment_install',return_value='{"success":true}') as install:
            self.assertTrue(self.call('environment/install',{'id':'alpine'})['success']);install.assert_called_once_with('alpine')
    def test_skills_and_mcp_are_allowlisted_and_do_not_execute_on_save(self):
        from pathlib import Path
        root=Path(m.skills_root());(root/'demo').mkdir();(root/'demo'/'SKILL.md').write_text('description: exemple\nInstructions',encoding='utf8')
        self.assertEqual(self.call('skills')[0]['name'],'demo')
        self.assertIn('Instructions',self.call('skill?name=demo')['content'])
        self.assertFalse(self.call('skill?name=..%2F..')['ok'])
        with patch.object(m,'_mcp_get') as get:
            result=self.call('mcp/save',{'name':'Serveur','transport':'http','target':'https://example.invalid/mcp'})
            self.assertTrue(result['ok']);get.assert_not_called()
            self.assertEqual(len(self.call('mcp')),1)
            self.assertTrue(self.call('mcp/delete',{'id':result['id']})['ok'])
        self.assertFalse(self.call('mcp/save',{'name':'X','transport':'http','target':'https://user:password@example.com'})['ok'])
