/** Display-only grouping. Never change persisted transcript or provider history. */
export function groupMessages(messages) {
  const out=[];
  let turn=[];
  function flushTurn() {
    if (!turn.length) return;
    const lastTool=turn.reduce((last,m,i)=>m.role==='tool'?i:last,-1);
    let activity=[];
    const flushActivity=()=>{
      if (!activity.length) return;
      if (activity.some(m=>m.role==='tool')) out.push({type:'activity',id:'activity-'+(activity[0].id ?? out.length),items:activity});
      else activity.forEach(message=>out.push({type:'message',message}));
      activity=[];
    };
    turn.forEach((m,i)=>{
      const isNote=m.role==='assistant' && (m.phase==='progress' || (!m.phase && i<lastTool));
      if(m.role==='tool'||isNote) activity.push(m);
      else {flushActivity();out.push({type:'message',message:m});}
    });
    flushActivity();turn=[];
  }
  for(const message of messages) {
    if(message.role==='user') {flushTurn();out.push({type:'message',message});}
    else turn.push(message);
  }
  flushTurn();return out;
}

/** Associate confirmed artifact tool records with the next final assistant message in the same turn. */
export function attachArtifacts(parts, artifacts) {
  const byTool=new Map(artifacts.map(a=>[String(a.tool_id),a]));
  let pending=[];
  return parts.map(part=>{
    if(part.type==='message' && part.message.role==='user'){pending=[];return part;}
    if(part.type==='activity'){
      for(const m of part.items) if(m.role==='tool' && byTool.has(String(m.id))) pending.push(byTool.get(String(m.id)));
      return part;
    }
    if(part.type==='message' && part.message.role==='assistant' && part.message.phase!=='progress' && pending.length){
      const result={...part,artifacts:pending};pending=[];return result;
    }
    return part;
  });
}
