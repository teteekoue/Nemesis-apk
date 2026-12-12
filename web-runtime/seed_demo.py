"""Add an explicitly fictional transcript using real message/tool record shapes.
No provider calls, command execution, file access by the agent or modifications to existing chats.
"""
import json, sqlite3, sys, time, uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app/src/main/python'))
from thread_display import brief
DB=Path.home()/'.nemesis-web-test/nemesis.sqlite3'
TITLE='Démo fictive · conversation et outils'
if not DB.exists():raise SystemExit('Démarrez d’abord le moteur web.')
now=time.time();sid=str(uuid.uuid4())
rows=[
 ('user','Bonjour NEMESIS ! Peux-tu m’aider à préparer une petite application de suivi de tâches ? Montre-moi aussi comment tu utilises tes outils.', ''),
 ('assistant','Bien sûr. Je vais **examiner la structure du projet**, puis proposer un plan simple et vérifier les points importants.\n\n> Démonstration fictive : les actions et résultats ci-dessous sont des exemples. Aucun outil n’a été exécuté.', 'progress'),
 ('tool',{'name':'bash','parameters':{'command':'pwd && ls -la','timeout':15},'result':{'success':True,'exit_code':0,'output':'/home/user/projet-exemple\nREADME.md\npackage.json\nsrc/\ntests/'}},''),
 ('tool',{'name':'read_file','parameters':{'path':'README.md'},'result':{'success':True,'content':'# Projet exemple\nUne petite application de suivi de tâches.'}},''),
 ('assistant','La structure est claire. Voici une proposition de départ :\n\n1. **Définir les besoins** : ajouter, terminer et filtrer des tâches.\n2. Organiser les données et les composants.\n3. Prévoir des tests pour les cas importants.\n\nJe vais aussi vérifier les commandes prévues.', 'progress'),
 ('tool',{'name':'bash','parameters':{'command':'cat package.json','timeout':15},'result':{'success':True,'exit_code':0,'output':'{\n  "name": "taches-exemple",\n  "scripts": { "test": "vitest run" }\n}'}},''),
 ('tool',{'name':'bash','parameters':{'command':'npm test','timeout':45},'result':{'success':False,'exit_code':1,'error':'Exemple fictif : aucune suite de tests configurée.'}},''),
 ('assistant','## Première analyse\n\nLe projet a une base simple. La priorité est de rendre les actions du quotidien rapides et faciles à comprendre.\n\n### Fonctionnalités proposées\n\n- **Ajouter une tâche** avec un titre et une date facultative.\n- Marquer une tâche comme terminée.\n- Filtrer par état : `Toutes`, `À faire` ou `Terminées`.\n- Conserver les données localement.\n\n| Élément | Priorité | État |\n| --- | --- | --- |\n| Ajout de tâche | Haute | À construire |\n| Filtres | Moyenne | À construire |\n| Tests | Haute | À configurer |\n\n> Le résultat de test affiché plus haut est fictif : il ne décrit pas un vrai projet.\n\nVeux-tu que je commence par l’interface ou par la structure des données ?', 'final'),
 ('user','Commence par les données, puis montre-moi un exemple de code. Pense aussi aux cas limites.', ''),
 ('assistant','Je prépare une structure compacte et un exemple de validation. Je te montre les étapes une par une.', 'progress'),
 ('tool',{'name':'web_search','parameters':{'query':'validation des données JavaScript bonnes pratiques'},'result':{'success':True,'results':[{'title':'Ressource de démonstration','url':'https://example.com/'}],'note':'Exemple fictif : aucune recherche réseau effectuée.'}},''),
 ('tool',{'name':'write_file','parameters':{'path':'src/tasks.js','content':'export const tasks = [];'},'result':{'success':True,'path':'src/tasks.js','note':'Exemple fictif : aucun fichier créé.'}},''),
 ('assistant','## Modèle de données\n\nUne tâche peut rester facile à manipuler :\n\n```js\nconst task = {\n  id: crypto.randomUUID(),\n  title: "Préparer la présentation",\n  completed: false,\n  createdAt: new Date().toISOString(),\n};\n```\n\n### Validation\n\n```js\nfunction createTask(title) {\n  const cleanTitle = title.trim();\n  if (!cleanTitle) {\n    throw new Error("Le titre ne peut pas être vide.");\n  }\n  return {\n    id: crypto.randomUUID(),\n    title: cleanTitle,\n    completed: false,\n    createdAt: new Date().toISOString(),\n  };\n}\n```\n\n**Cas limites à couvrir :**\n\n- Une chaîne vide ou composée uniquement d’espaces.\n- Un titre très long et les caractères spéciaux.\n- Une liste vide et un stockage indisponible.\n\nPour aller plus loin, consulte la [documentation JavaScript](https://developer.mozilla.org/fr/docs/Web/JavaScript).\n\n---\n\nCette conversation sert uniquement à tester le **Markdown**, les blocs de code, les tableaux et les cartes d’outils. Les résultats affichés sont simulés.', 'final'),
]
with sqlite3.connect(DB,timeout=10) as db:
 if db.execute('SELECT 1 FROM sessions WHERE title=?',(TITLE,)).fetchone():
  print('Une démonstration existe déjà ; aucune discussion modifiée.');raise SystemExit(0)
 db.execute('INSERT INTO sessions(id,title,mode,created,updated) VALUES(?,?,?,?,?)',(sid,TITLE,'code',now,now))
 for index,(role,value,phase) in enumerate(rows):
  payload=json.dumps(value,ensure_ascii=False) if isinstance(value,dict) else value
  ui=json.dumps(brief(value['name'],value.get('parameters'),value.get('result')),ensure_ascii=False) if role=='tool' else ''
  db.execute('INSERT INTO messages(session_id,role,text,created,phase,ui_brief) VALUES(?,?,?,?,?,?)',(sid,role,payload,now+index/100,phase,ui))
print('Conversation fictive créée, sans exécuter les outils.')
