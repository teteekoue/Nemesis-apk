"""Allowlisted, provider-independent React UI operations for the Android host.

No HTTP listener, shell, OAuth or inference credentials live here. The Android
host must authenticate/isolate the UI origin and run blocking calls off the UI
thread. Provider selection and sends remain native JobRunner responsibilities.
"""
import json
import base64, binascii, mimetypes, tempfile
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import mobile_agent as store

_PROFILE_LIMITS={'display_name':120,'occupation':200,'about':1200,'custom_instructions':4000}

def _preferences(body):
    if not isinstance(body,dict) or set(body)-set(_PROFILE_LIMITS)-{'memory_enabled'}:
        raise ValueError('Paramètre invalide.')
    updates=[]
    for key,value in body.items():
        if key=='memory_enabled':
            if type(value) is not bool: raise ValueError('État de mémoire invalide.')
            updates.append((key,'1' if value else '0'))
        else:
            if not isinstance(value,str) or len(value.strip())>_PROFILE_LIMITS[key]:raise ValueError('Champ invalide ou trop long.')
            updates.append((key if key=='custom_instructions' else 'web_'+key,value.strip()))
    with store._db() as db:db.executemany('INSERT OR REPLACE INTO preferences(key,value) VALUES(?,?)',updates)
    return {'ok':True,'preferences':json.loads(store.get_preferences())}

def handle(path, body_json=''):
    """Return JSON for explicit operations only. Never dispatch arbitrary names."""
    try:
        if not isinstance(path,str) or len(path)>2048:raise ValueError('Requête invalide.')
        parsed=urlsplit(path)
        if parsed.scheme or parsed.netloc or parsed.fragment:raise ValueError('Requête invalide.')
        query=parse_qs(parsed.query); key=parsed.path.strip('/')
        body=json.loads(body_json) if body_json else None
        if body is not None and not isinstance(body,dict):raise ValueError('Requête invalide.')
        get=body is None
        if get and key=='artifacts':
            with store._db() as db:
                rows=db.execute("SELECT a.id,a.session_id,a.tool_id,a.path,a.title,a.created,s.title AS conversation_title,s.project_id,m.text AS tool_text FROM published_artifacts a JOIN sessions s ON s.id=a.session_id JOIN messages m ON m.id=a.tool_id AND m.session_id=a.session_id ORDER BY a.created DESC").fetchall()
            items=[]
            for row in rows:
                item=dict(row)
                try:
                    tool=json.loads(item.pop('tool_text'))
                    if tool.get('name')!='publish_artifact' or tool.get('result',{}).get('success') is not True or tool['result'].get('artifact_id')!=item['id']:continue
                    item['available']=True;items.append(item)
                except (ValueError,TypeError,KeyError):continue
            return json.dumps(items,ensure_ascii=False)
        if get and key=='preferences':return store.get_preferences()
        if not get and key=='preferences':return json.dumps(_preferences(body),ensure_ascii=False)
        if get and key=='memory':return store.list_memory()
        if not get and key=='memory/add':
            if not json.loads(store.get_preferences())['memory_enabled']:raise ValueError('La mémoire est désactivée.')
            return store.add_memory(body.get('content',''))
        if not get and key=='memory/update':return store.update_memory(body.get('id',''),body.get('content',''))
        if not get and key=='memory/delete':return store.delete_memory(body.get('id',''))
        if get and key=='connector':
            sid=query.get('session',[''])[0]
            return json.dumps({'configured':json.loads(store.connector_status('google_workspace')).get('configured',False),'active':store.connector_active(sid,'google_workspace') if sid else False})
        if not get and key=='connector/active':
            if type(body.get('enabled')) is not bool:raise ValueError('État invalide.')
            return store.connector_set_active(body.get('session',''),'google_workspace',body['enabled'])
        if get and key=='sessions':return store.list_sessions()
        if get and key=='session':
            data=json.loads(store.get_session(query.get('id',[''])[0]));data.pop('conversation_url',None)
            return json.dumps(data,ensure_ascii=False)
        if get and key=='projects':return store.project_list()
        if get and key in ('files','file'):
            pid=query.get('project',[''])[0];sid=query.get('session',[''])[0]
            kind,ident=('project',pid) if pid else ('session',sid)
            if not ident: raise ValueError('Espace requis.')
            if key=='files':
                rows=json.loads(store.library_files(kind,ident,store.volume_identity()))
                return json.dumps({'files':[{'path':x['name'],'size':x['size']} for x in rows]},ensure_ascii=False)
            name=query.get('path',[''])[0]
            with tempfile.NamedTemporaryFile(prefix='ui-',dir=store._buffer_dir()) as target:
                store._snapshot(kind,ident,name,target.name,store._active_environment(),4*1024*1024)
                data=Path(target.name).read_bytes()
            return json.dumps({'name':Path(name).name,'mime':mimetypes.guess_type(name)[0] or 'application/octet-stream','data':base64.b64encode(data).decode('ascii')},ensure_ascii=False)
        if not get and key=='project/upload':
            pid=body.get('project','');name=body.get('name','');encoded=body.get('data','')
            if not isinstance(encoded,str) or len(encoded)>5600000:raise ValueError('Fichier trop volumineux.')
            data=base64.b64decode(encoded,validate=True)
            if not data or len(data)>4*1024*1024:raise ValueError('Fichier invalide.')
            with tempfile.NamedTemporaryFile(prefix='ui-',dir=store._buffer_dir()) as target:
                target.write(data);target.flush()
                saved=store.library_import('project',pid,name,target.name,store.volume_identity())
            return json.dumps({'ok':True,'name':saved},ensure_ascii=False)

        if not get and key=='create':return store.create_session(body.get('mode','agent'),body.get('project_id'))
        if not get and key=='delete':return store.delete_session(body.get('id',''))
        if not get and key=='project/create':return store.project_create(body.get('name',''),'code',body.get('instructions',''))
        if not get and key=='project/update':return store.project_update(body.get('id',''),body.get('name'),body.get('instructions'))
        if get and key=='progress':return store.live_progress(query.get('id',[''])[0])
        if not get and key=='cancel':return store.cancel()
        if get and key=='skills':return store.list_skills()
        if get and key=='skill':return json.dumps({'content':store.skill_text(query.get('name',[''])[0])},ensure_ascii=False)
        if get and key=='mcp':return store.mcp_servers()
        if not get and key=='mcp/save':return store.mcp_save(body.get('name',''),body.get('transport',''),body.get('target',''))
        if not get and key=='mcp/delete':return store.mcp_delete(body.get('id',''))
        if not get and key=='mcp/test':return store.mcp_test(body.get('id',''))
        if get and key=='environment/log':return store.environment_install_log(query.get('id',[''])[0])
        if get and key=='environments':return store.environment_status()
        if not get and key=='environment/select':return store.environment_set(body.get('id',''))
        if not get and key=='environment/install':return store.environment_install(body.get('id',''))
        if get and key=='environment/progress':return store.environment_install_progress(query.get('id',[''])[0])
        raise ValueError('Fonction non disponible.')
    except (ValueError,TypeError,json.JSONDecodeError,binascii.Error,OSError):
        return json.dumps({'ok':False,'error':'Requête invalide ou fonction non disponible.'},ensure_ascii=False)
