// Keep the evidence and ranking rules aligned with scripts/knowledge_map.py.
// Derive the map from this path's attempts every time. A tutor's prose or a
// learner's correction can guide teaching, but neither is performance evidence.
const mapGoals=new Map((course.objectives||[]).map(o=>[o.id,o]));
const mapLinks=new Map([...mapGoals.keys()].map(id=>[id,[]]));
const dependencyOrder=[];
{
  const pending=new Map();
  for(const [id,goal] of mapGoals){
    const before=goal.prerequisites||[];
    pending.set(id,before.length);
    if(!before.length)dependencyOrder.push(id);
    for(const key of before)mapLinks.get(key).push(id);
  }
  for(const key of dependencyOrder)for(const id of mapLinks.get(key)){
    pending.set(id,pending.get(id)-1);
    if(!pending.get(id))dependencyOrder.push(id);
  }
}
function mapAttempt(task,a,probe=false){
  if(!a||a.skipped)return null;
  if(probe&&(!a.result||['new','skip'].includes(a.result)))return null;
  const practical=task.kind==='practice',tries=a.tries||[];
  const help=a.shown?'solution':a.hint?'hint':tries.length>1?'retry':'none';
  if(a.ungraded||sourceIssue(task))return {status:'ungraded',help};
  if(!probe&&(practical?!a.ok:!tries.length&&!a.shown))return null;
  const correct=probe?a.result==='correct':!practical&&a.ok&&matchesAnswer(task,String(tries[tries.length-1]));
  const status=practical?'reported':a.shown||!correct?'retry':
    help!=='none'?'supported':['guessing','unsure'].includes(a.confidence)?'uncertain':'independent';
  return {status,help};
}
function possibleTasks(unit){
  const d=unit.diagnostic;
  return [...unit.steps,...(d?.probes||[]),...(d?.practice?.steps||[]),...(d?.challenge?.steps||[])];
}
// The map spans the course. Plan and Progress describe the selected path,
// including all diagnostic routes and prerequisites of its scheduled skills.
function objectiveScope(){
  const scheduled=new Set();
  for(const unit of path.lessons)for(const task of possibleTasks(unit)){
    if(task.objectiveId)scheduled.add(task.objectiveId);
  }
  if(path.followUp?.task.objectiveId)scheduled.add(path.followUp.task.objectiveId);
  const needed=new Set(scheduled);
  for(const id of needed)for(const key of mapGoals.get(id)?.prerequisites||[])needed.add(key);
  return {scheduled,needed};
}
function knowledgeMap(route=null){
  const byId=new Map([...mapGoals].map(([objectiveId,goal])=>[objectiveId,
    {objectiveId,prerequisites:goal.prerequisites||[],status:'untested'}]));
  const used=new Set(),blocked=new Set();
  path.lessons.forEach((unit,i)=>{
    const d=unit.diagnostic;
    for(const task of possibleTasks(unit)){
      if(task.objectiveId&&sourceIssue(task))blocked.add(task.objectiveId);
    }
    const entry=log()[i];
    if(!entry?.finished)return;
    function record(task,a,kind,check,id=task.objectiveId){
      const result=mapAttempt(task,a,kind==='probe');
      if(result)Object.assign(byId.get(id),result,{lesson:i+1,check,kind});
    }
    entry.diagnostic?.attempts.forEach((a,j)=>record(d.probes[j],a,'probe',j+1));
    if(entry.mapOpening?.quickCheck){
      const id=entry.mapOpening.objectiveId;
      used.add(id);
      record(mapGoals.get(id).quickCheck,entry.attempts[0],'opening',1,id);
    }
    if(entry.recallOpening)record(recallTask(entry.recallOpening),entry.attempts[0],'recall',1);
    let ordinal=0;
    resolvedSteps(i).forEach((task,j)=>{
      if(task.objectiveId)record(task,entry.attempts[j+(i?1:0)],'check',++ordinal);
    });
  });
  const map={nodes:[...byId.values()],recommendation:null};
  const i=nextIndex();
  if(i<=0||log()[i])return map;
  // Compute the deepest unproven dependency once per node, even on graphs
  // with many shared branches. Ties keep the authored order.
  const priority={retry:5,supported:4,uncertain:3,reported:2,untested:1};
  const better=(candidate,best)=>candidate&&(!best||candidate.depth>best.depth||
    (candidate.depth===best.depth&&priority[candidate.status]>priority[best.status]));
  const best=new Map();
  for(const id of dependencyOrder){
    const {status,prerequisites}=byId.get(id);
    if(blocked.has(id)||!priority[status])continue;
    let found={objectiveId:id,status,depth:0};
    for(const key of prerequisites){
      const child=best.get(key);
      if(!child)continue;
      const candidate={...child,depth:child.depth+1,via:key};
      if(better(candidate,found))found=candidate;
    }
    best.set(id,found);
  }
  const unit=path.lessons[i];
  let selected;
  for(const {objectiveId} of unit.steps){
    const candidate=best.get(objectiveId);
    if(candidate?.depth&&better(candidate,selected))selected={...candidate,forObjectiveId:objectiveId};
  }
  if(selected){
    const {objectiveId,forObjectiveId,status}=selected;
    const probe=mapGoals.get(objectiveId).quickCheck;
    const quickCheck=!!probe&&probe.minutes<=unit.openingMinutes&&!used.has(objectiveId);
    map.recommendation={objectiveId,forObjectiveId,status,quickCheck};
    if(route){
      for(let id=forObjectiveId;id;id=best.get(id)?.via)route.push(id);
      route.reverse();
    }
  }
  return map;
}
function plannedGap(i){
  if(!i||!mapGoals.size||!path.lessons[i])return null;
  if(log()[i])return log()[i].mapOpening||null;
  if(i!==nextIndex()||pendingDecision(i))return null;
  const coach=currentCoach(i-1);
  if(coach?.adapted&&!coach.prerequisite)return null;
  const gap=knowledgeMap().recommendation;
  // A review may have shortened the opening and requested a written probe.
  if(coach?.prerequisite&&gap?.objectiveId===coach.prerequisite.objectiveId&&
      gap.forObjectiveId===coach.prerequisite.forObjectiveId&&(!coach.prerequisite.quickCheck||gap.quickCheck))
    return coach.prerequisite;
  return gap;
}
function gapExplanation(gap){
  const why={
    retry:'The last check needs another try.',
    supported:'Last time you used a hint or needed another try. Try a new example on your own.',
    uncertain:'Your answer was right, but you marked it uncertain. Check it on a new case.',
    reported:'Your last check was self-rated. Try a new demonstration.',
    untested:'There is no check for this skill yet.'
  };
  return why[gap.status];
}
function gapReason(gap){
  return '“'+mapGoals.get(gap.forObjectiveId).label+'” builds on “'+mapGoals.get(gap.objectiveId).label+'”. '+gapExplanation(gap);
}
function gapOpening(i,gap){
  const unit=path.lessons[i],goal=mapGoals.get(gap.objectiveId);
  const minutes=unit.openingMinutes,reason=gapReason(gap);
  // Preview the skill, including when comparing two profile decisions. A
  // learner must start the lesson before seeing the fresh question or its title.
  if(gap.quickCheck){
    if(!log()[i])return {kind:'opening',label:'Prerequisite',title:goal.label,reason,minutes,
      prompt:'Try one fresh question about this skill when you start the lesson.'};
    return {...goal.quickCheck,objectiveId:goal.id,label:'Prerequisite',reason,minutes};
  }
  const coach=log()[i]?path.lessons[i-1].tutor:currentCoach(i-1);
  const fromReview=coach?.prerequisite;
  const authored=fromReview&&!fromReview.quickCheck&&fromReview.objectiveId===goal.id&&
    fromReview.forObjectiveId===gap.forObjectiveId;
  const prompt=authored?unit.review:goal.criterion+' Use a fresh example of your own. Show your first decision and how you would check it without help.';
  return {kind:'opening',target:goal.id,title:goal.label,label:'Prerequisite',minutes,
    reason:reason+' This short practice is ungraded.',prompt};
}
function mapStatus(node,last){
  if(!node.lesson||last?.number>node.lesson)return last?.status||'Still to check';
  if(node.status==='ungraded')return last?.status==='Source check due'?last.status:'Ungraded';
  if(node.help==='solution')return 'Solution viewed';
  return {independent:'On your own',reported:'Self-reported',supported:'With help',
    uncertain:'Check again',retry:'Check again'}[node.status];
}
function mapResponse(task,a){
  if(task.kind==='practice')return a.response||'';
  return a.tries.map(value=>task.kind==='choice'?task.choices[value]:value).join(' → ');
}
function mapOpeningEvidence(parent,i){
  const state=log()[i],gap=state?.mapOpening;
  const recall=state?.recallOpening;
  if(!gap?.quickCheck&&!recall)return;
  const a=state.attempts[0],task=recall?recallTask(recall):mapGoals.get(gap.objectiveId).quickCheck;
  const box=details(parent,(recall?'Spaced review · ':'Prerequisite check · ')+task.title);
  add(box,'p','',task.prompt);
  if(task.code)add(box,'pre','',task.code);
  if(task.choices){
    const options=add(box,'ol');
    task.choices.forEach(text=>add(options,'li','',text));
  }
  const result=mapAttempt(task,a);
  if(!result){add(box,'p','sub',a.skipped?'Skipped · earlier evidence kept':'No result yet');return}
  const label=mapStatus({...result,lesson:i+1});
  add(box,'p','sub',[label,predictionNote(task,a),a.hint?'Hint used':''].filter(Boolean).join(' · '));
  const work=mapResponse(task,a);
  if(work)add(box,'p','output',work);
  task.criteria?.forEach((c,j)=>add(box,'p','sub',(a.criteria[j]?'✓ ':'Revisit · ')+c));
}
function mapOverview(parent,gap,rows){
  if(!gap)return;
  const line=add(parent,'div','map-flow');
  function link(id,label){
    const group=add(line,'div');
    add(group,'p','sub',label);
    button(group,mapGoals.get(id).label,()=>showMapNode(rows.get(id)),'map-link');
  }
  const route=[];
  knowledgeMap(route);
  route.forEach((id,i)=>{
    if(i)add(line,'span','map-arrow','→').setAttribute('aria-hidden','true');
    link(id,i===0?'Check first':i===route.length-1?'Apply it to':'Build toward');
  });
}
function showMapNode(row){
  row.open=true;
  row.querySelector('summary').focus({preventScroll:true});
  row.scrollIntoView({block:'center'});
}
function mapConnections(row,key,rows){
  const pairs=[['Builds on',mapGoals.get(key).prerequisites||[]],['Used in',mapLinks.get(key)]];
  for(const [title,ids] of pairs){
    if(!ids.length)continue;
    const links=add(row,'div','map-links');
    add(links,'strong','sub',title);
    for(const id of ids)button(links,mapGoals.get(id).label,()=>showMapNode(rows.get(id)),'plain');
  }
}
function mapPlanNote(parent,i){
  const gap=plannedGap(i);
  if(!gap)return;
  const box=add(parent,'span','map-plan');
  add(box,'b','','First '+path.lessons[i].openingMinutes+' min');
  add(box,'span','',mapGoals.get(gap.objectiveId).label+' → '+mapGoals.get(gap.forObjectiveId).label);
}
