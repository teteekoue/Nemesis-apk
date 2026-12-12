"""Create one explicitly fictional artifact showcase; no API calls or command execution."""
import json, sqlite3, time, uuid
from pathlib import Path
base=Path.home()/'.nemesis-web-test';dbfile=base/'nemesis.sqlite3';title='Démo fictive · documents et aperçus'
if not dbfile.exists():raise SystemExit('Démarrez d’abord le moteur.')
with sqlite3.connect(dbfile,timeout=10) as db:
 db.execute('''CREATE TABLE IF NOT EXISTS web_artifacts (id TEXT PRIMARY KEY, session_id TEXT NOT NULL, tool_id INTEGER NOT NULL, path TEXT NOT NULL, title TEXT NOT NULL, created REAL NOT NULL)''')
 if db.execute('SELECT 1 FROM sessions WHERE title=?',(title,)).fetchone():
  print('Démo déjà présente, aucune discussion modifiée.');raise SystemExit(0)
 sid=str(uuid.uuid4());workspace=base/'web-workspaces'/sid;workspace.mkdir(mode=0o700,parents=True)
 (workspace/'plan-projet.md').write_text('# Plan de projet\n\n> Ce document est une démonstration fictive.\n\n## Objectif\nConstruire une application simple pour organiser les tâches.\n\n## Étapes\n1. Définir les besoins.\n2. Concevoir l’interface.\n3. Tester les parcours essentiels.\n\n| Étape | Priorité |\n| --- | --- |\n| Interface | Haute |\n| Tests | Haute |\n',encoding='utf-8')
 (workspace/'aperçu-site.html').write_text('''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><style>body{font-family:system-ui;background:#f2f6fb;color:#26354b;padding:32px;line-height:1.6}main{max-width:540px;margin:auto}h1{font-family:Georgia;font-size:36px;line-height:1.1}span{color:#4478ba}.card{background:white;border:1px solid #dfe8f5;border-radius:16px;padding:22px;margin-top:24px}small{color:#70839a}</style><main><small>DÉMONSTRATION FICTIVE</small><h1>Une idée mérite<br><span>un bel espace.</span></h1><p>Voici un exemple de page web créée pour visualiser le rendu d’un artefact.</p><div class="card"><strong>Un projet plus clair</strong><p>Rassemblez vos idées, vos fichiers et vos prochaines étapes au même endroit.</p></div></main></html>''',encoding='utf-8')
 now=time.time();db.execute('INSERT INTO sessions(id,title,mode,created,updated) VALUES(?,?,?,?,?)',(sid,title,'code',now,now))
 def msg(role,text,phase=''):
  return db.execute('INSERT INTO messages(session_id,role,text,created,phase) VALUES(?,?,?,?,?)',(sid,role,text,time.time(),phase)).lastrowid
 def tool(name,args,result):
  return msg('tool',json.dumps({'name':name,'parameters':args,'result':result},ensure_ascii=False))
 def artifact(path,label):
  aid=str(uuid.uuid4());result={'success':True,'artifact_id':aid,'path':path,'title':label,'bytes':(workspace/path).stat().st_size}
  tid=tool('publish_artifact',{'path':path,'title':label},result)
  db.execute('INSERT INTO web_artifacts(id,session_id,tool_id,path,title,created) VALUES(?,?,?,?,?,?)',(aid,sid,tid,path,label,time.time()))
 msg('user','Prépare un petit plan pour mon application, puis montre-moi une page web de présentation.')
 msg('assistant','Je prépare les deux livrables et les rends disponibles dans la conversation. *Démonstration fictive : aucun outil ni modèle n’a été exécuté.*','progress')
 tool('bash',{'command':'Créer et vérifier plan-projet.md'}, {'success':True,'output':'Fichier de démonstration prêt.'})
 artifact('plan-projet.md','Plan du projet')
 artifact('aperçu-site.html','Page de présentation')
 msg('assistant','Voici les deux livrables de démonstration : un **plan de projet** et une **page web**. Touchez une carte pour l’ouvrir ou utilisez l’icône pour télécharger le fichier.\n\nLes fichiers sont fictifs et leur contenu sert uniquement à tester l’interface.','final')
print('Démo fictive avec deux fichiers de démonstration créée.')
