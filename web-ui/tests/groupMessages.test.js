import {test} from 'node:test';
import assert from 'node:assert/strict';
import {groupMessages, attachArtifacts} from '../src/groupMessages.js';
const m=(id,role,phase='')=>({id,role,phase,text:role==='tool'?'{"name":"bash","result":{"success":true}}':'texte'});
test('un tour regroupe les outils et textes de progression, mais laisse la réponse finale visible',()=>{
 const input=[m(1,'user'),m(2,'assistant','progress'),m(3,'tool'),m(4,'assistant','progress'),m(5,'tool'),m(6,'assistant','final')];
 const result=groupMessages(input);
 assert.deepEqual(result.map(x=>x.type),['message','activity','message']);
 assert.deepEqual(result[1].items.map(x=>x.id),[2,3,4,5]);
 assert.equal(result[2].message.id,6);
});
test('séparation stricte entre tours, et ancien format sans phase',()=>{
 const result=groupMessages([m(1,'user'),m(2,'assistant'),m(3,'tool'),m(4,'assistant'),m(5,'user'),m(6,'tool'),m(7,'assistant')]);
 assert.deepEqual(result.map(x=>x.type),['message','activity','message','message','activity','message']);
 assert.deepEqual(result[1].items.map(x=>x.id),[2,3]);assert.equal(result[2].message.id,4);
});
test('un texte de progression sans outil reste visible',()=>{
 const result=groupMessages([m(1,'user'),m(2,'assistant','progress')]);assert.deepEqual(result.map(x=>x.type),['message','message']);
});
test('ne pas masquer une réponse finale ni mélanger deux groupes interrompus',()=>{
 const result=groupMessages([m(1,'user'),m(2,'tool'),m(3,'assistant','partial'),m(4,'tool'),m(5,'assistant','final')]);
 assert.deepEqual(result.map(x=>x.type),['message','activity','message','activity','message']);
});
test('les étapes en attente restent dans le groupe',()=>{
 const x={id:3,role:'tool',text:'{"name":"bash","result":{"pending":true}}'};
 const result=groupMessages([m(1,'user'),m(2,'assistant','progress'),x]);assert.equal(result[1].items[1],x);
});

test('associe un artefact confirmé à la réponse finale du bon tour',()=>{
 const parts=groupMessages([m(1,'user'),m(2,'assistant','progress'),m(3,'tool'),m(4,'assistant','final'),m(5,'user'),m(6,'assistant','final')]);
 const result=attachArtifacts(parts,[{id:'a',tool_id:3,title:'Document'}]);
 assert.equal(result[2].artifacts[0].id,'a');assert.equal(result[4].artifacts,undefined);
});
test('ne montre rien pour un outil qui n’a pas de publication confirmée',()=>{
 const parts=groupMessages([m(1,'user'),m(2,'tool'),m(3,'assistant','final')]);
 assert.equal(attachArtifacts(parts,[])[2].artifacts,undefined);
});
