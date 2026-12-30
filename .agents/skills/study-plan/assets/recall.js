// Match scripts/recall.py. Rebuild the queue from this path, never from a
// predicted confidence score, calendar label or imported course memory.
const recallGoals=new Map([...mapGoals].filter(([,g])=>g.recallChecks));
const recallDay=86400000;
function recallTask({objectiveId,check}){
  return {...recallGoals.get(objectiveId).recallChecks[check-1],objectiveId};
}
function pairedRecall(tasks){
  return ['recall','transfer'].every(role=>tasks.some(t=>t.reviewFocus===role));
}
function validRecallChoice(entry,unit,used){
  const choice=entry.recallOpening;
  if(!choice||typeof choice!=='object'||Object.keys(choice).length!==2||
     ['neutralOpening','profileOpening','mapOpening'].some(k=>Object.hasOwn(entry,k)))return false;
  const {objectiveId,check}=choice,ref=objectiveId+'/'+check;
  const task=course.objectives?.find(goal=>goal.id===objectiveId)?.recallChecks?.[check-1];
  if(!Number.isInteger(check)||!task||!(unit.openingMinutes>=task.minutes)||used.has(ref))return false;
  used.add(ref);
  return true;
}
function recallOutcome(task,a,probe){
  const result=mapAttempt(task,a,probe);
  if(!result||result.status==='ungraded')return null;
  if(result.status==='reported'&&(a.hint||['unsure','guessing'].includes(a.confidence)||
     (task.caseUpdate&&!caseAnswered(a))||
     !task.criteria.every((_,i)=>a.criteria?.[i])))return 'revisit';
  return result.status;
}
function recallObservation(previous,status,lesson,finished,delayed){
  let intervalDays=1,dueAt=finished+recallDay;
  if(status==='independent'){
    if(delayed){
      intervalDays=Math.min(30,previous.intervalDays*2);
      dueAt=finished+intervalDays*recallDay;
    }else if(previous){
      return {...previous,dueAt:Math.max(dueAt,previous.dueAt)};
    }else{
      intervalDays=2;dueAt=finished+2*recallDay;
    }
  }else if(status==='reported'){
    intervalDays=2;dueAt=finished+2*recallDay;
  }
  return {lesson,status,intervalDays,dueAt};
}
function recallTimeline(){
  const history=new Map(),used=new Set();
  for(const [i,entry] of log().entries()){
    if(!entry)break;
    const recall=entry.recallOpening;
    if(recall)used.add(recall.objectiveId+'/'+recall.check);
    const finished=Date.parse(entry.finished);
    if(!Number.isFinite(finished)||!/(?:Z|[+-]\d\d:\d\d)$/.test(entry.finished))continue;
    const observations=new Map();
    function record(task,a,key=task.objectiveId,probe=false){
      if(!recallGoals.has(key))return;
      const status=recallOutcome(task,a,probe);
      if(status)observations.set(key,status);
    }
    entry.diagnostic?.attempts.forEach((a,j)=>{
      const task=path.lessons[i].diagnostic.probes[j];
      record(task,a,task.objectiveId,true);
    });
    const gap=entry.mapOpening;
    if(gap?.quickCheck)record(mapGoals.get(gap.objectiveId).quickCheck,entry.attempts[0],gap.objectiveId);
    resolvedSteps(i).forEach((task,j)=>record(task,entry.attempts[j+(i?1:0)]));
    // Practice later in the lesson can change the map, never the cold result.
    if(recall){
      observations.delete(recall.objectiveId);
      if(entry.attempts[0].skipped){
        const item=history.get(recall.objectiveId);
        if(item)item.pausedUntil=finished+recallDay;
      }else record(recallTask(recall),entry.attempts[0]);
    }
    for(const [key,status] of observations){
      const previous=history.get(key),delayed=recall?.objectiveId===key;
      if(delayed&&(!previous||!(Date.parse(entry.started)>=(previous.pausedUntil||previous.dueAt))||
          !(finished>=Date.parse(entry.started))))continue;
      history.set(key,recallObservation(previous,status,i+1,finished,delayed));
    }
  }
  return {history,used};
}
function spacedReview(){
  const view={items:[],next:null,reason:'waiting'};
  if(!recallGoals.size)return view;
  const {history,used}=recallTimeline(),now=Date.now();
  for(const [objectiveId,goal] of recallGoals){
    if(!history.has(objectiveId))continue;
    const item={...history.get(objectiveId)};
    if(item.pausedUntil>now)item.pausedUntil=new Date(item.pausedUntil).toISOString();
    else delete item.pausedUntil;
    const remainingChecks=goal.recallChecks.filter((_,i)=>!used.has(objectiveId+'/'+(i+1))).length;
    view.items.push({...item,objectiveId,due:item.dueAt<=now,dueAt:new Date(item.dueAt).toISOString(),remainingChecks});
  }
  const i=nextIndex();
  if(i<0)return {...view,reason:'complete'};
  if(log()[i])return {...view,reason:'active'};
  const due=view.items.filter(item=>item.due&&!item.pausedUntil);
  if(!due.length)return view.items.some(item=>item.pausedUntil)?{...view,reason:'paused'}:view;
  const coach=path.lessons[i-1].tutor;
  if(pendingDecision(i)||knowledgeMap().recommendation||coach?.correction||coach?.prerequisite)
    return {...view,reason:'priority'};
  const budget=scheduleBudget(sessions(path),log(),course.limit);
  const s=sessionState().schedule;
  if(budget.shortfall)return {...view,reason:'budget'};
  if(s){
    const w=bookedWindows()[s.slots[i+1-s.fromLesson]];
    if(w.used+w.reserved+w.needed>w.minutes)return {...view,reason:'budget'};
  }
  const priority=['retry','revisit','supported','uncertain','reported','independent'];
  const results=new Map(retentionReport().items.map(item=>[item.objectiveId,item]));
  const rebuild=item=>Number(results.get(item.objectiveId)?.action==='rebuild');
  due.sort((a,b)=>rebuild(b)-rebuild(a)||Date.parse(a.dueAt)-Date.parse(b.dueAt)||
    priority.indexOf(a.status)-priority.indexOf(b.status));
  view.reason='exhausted';
  for(const {objectiveId,status} of due){
    const tasks=recallGoals.get(objectiveId).recallChecks;
    const result=results.get(objectiveId),action=result?.action;
    let focus={rebuild:'foundation',transfer:'transfer'}[action];
    let order=tasks.map((_,j)=>j).filter(j=>!used.has(objectiveId+'/'+(j+1)));
    if(pairedRecall(tasks)){
      const last=retentionInstant(result?.lastPracticeAt);
      const recover=action==='rebuild'||!['independent','reported'].includes(status);
      if(last===null||now-last<3*recallDay){
        const count=order.length;
        order=order.filter(j=>tasks[j].reviewFocus!=='transfer');
        if(count&&!order.length&&view.reason==='exhausted')view.reason='deferred';
        focus='recall';
      }else focus=action==='explain'?'recall':'transfer';
      if(recover){
        focus='foundation';
        order.sort((a,b)=>Number(tasks[a].reviewFocus==='transfer')-Number(tasks[b].reviewFocus==='transfer'));
      }
    }else if(action==='explain'){
      const last=[...result.checks].reverse().find(c=>c.gapDays&&c.outcome!=='skipped');
      if(last.gapDays>=7)focus='transfer';
    }
    if(focus)order.sort((a,b)=>Number(tasks[b].reviewFocus===focus)-Number(tasks[a].reviewFocus===focus));
    for(const j of order){
      if(tasks[j].minutes<=path.lessons[i].openingMinutes)
        return {...view,next:{objectiveId,check:j+1},reason:'ready'};
      view.reason='tooShort';
    }
  }
  return view;
}
function plannedRecall(i){
  if(i<=0||!recallGoals.size||!path.lessons[i])return null;
  if(log()[i])return log()[i].recallOpening||null;
  return i===nextIndex()?spacedReview().next:null;
}
function recallOpening(i,choice){
  const minutes=path.lessons[i].openingMinutes;
  const goal=recallGoals.get(choice.objectiveId);
  // The preview must leave the actual question unseen until lesson start.
  if(!log()[i])return {kind:'opening',title:'Recall from memory',minutes,
    reason:'A fresh check is due. It replaces the usual warm-up.',
    prompt:'Try “'+goal.label+'” from memory before today’s practice.'};
  return {...recallTask(choice),label:'Spaced review',minutes,
    reason:'Spaced review · Try this fresh task without notes. Help is available and counts as supported practice.'};
}
function recallReason(item){
  const reasons={
    retry:'The last answer needed another look.',
    supported:'You used help or tried again.',
    uncertain:'You marked a correct answer as uncertain.',
    independent:'You answered on the first try without help.',
    reported:'You reported meeting the criteria. This was a self-check.',
    revisit:'Your self-check left something to revisit.'
  };
  return reasons[item.status];
}
function recallTime(item){
  return new Date(item.dueAt).toLocaleString(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'});
}
function reviewPanel(parent){
  if(!recallGoals.size)return;
  const review=spacedReview();
  if(!review.items.length)return;
  const box=details(parent,'Spaced review schedule');
  box.id='spacedReview';
  box.className='recall-panel';
  const i=nextIndex(),chosen=review.next?.objectiveId;
  const messages={
    paused:'You skipped a check. We’ll wait at least a day before offering another one for that skill.',
    waiting:'The next check opens after a break. Keep studying on your schedule.',
    active:'Your current lesson is already set. We’ll check again before the next one.',
    complete:'This plan is complete. No extra sessions have been added.',
    priority:'A correction or prerequisite comes first. This review can wait.',
    budget:'The current schedule is short on time. Open Plan to adjust it before review.',
    exhausted:'You’ve seen all the due questions. Ask your tutor for a fresh example.',
    deferred:'The remaining check uses a changed case. It needs a break of at least three days from this skill.',
    tooShort:'The due questions need more time than the next warm-up allows.'
  };
  if(chosen){
    const label=scheduledLabel(i)||originalWindowLabel(i);
    add(box,'h3','',label+' · First '+path.lessons[i].openingMinutes+' of '+allMinutes(i)+' min');
    add(box,'p','sub','A fresh check replaces the warm-up in lesson '+(i+1)+'. The planned duration stays the same.');
  }else add(box,'p','sub',messages[review.reason]);
  for(const item of review.items){
    const row=add(box,'div','recall-item');
    const badge=add(row,'strong','recall-date',item.pausedUntil?'Paused':item.objectiveId===chosen?'Next up':item.due?'Due':'From '+recallTime(item));
    if(item.due&&!item.pausedUntil)badge.classList.add('due');
    const copy=add(row,'div');
    add(copy,'strong','',mapGoals.get(item.objectiveId).label);
    add(copy,'p','sub','Lesson '+item.lesson+' · '+recallReason(item));
    const days=item.intervalDays;
    const detail=days+(days===1?' day':' days')+' between checks';
    add(copy,'p','sub',detail+' · '+(item.remainingChecks?item.remainingChecks+' fresh '+(item.remainingChecks===1?'question':'questions')+' left':'No fresh questions left'));
  }
  const why=details(box,'How review timing works');
  add(why,'p','sub','The first check comes after one or two full days. An independent answer on a delayed check doubles the gap, up to 30 days. A hint, retry or uncertain answer brings the gap back to one day.');
  add(why,'p','sub','Each lesson can use one existing warm-up. Starting early keeps the ordinary opening. A self-check stays self-reported. Skipping retires that question without giving credit.');
  if([...recallGoals.values()].some(g=>pairedRecall(g.recallChecks)))
    add(why,'p','sub','For skills with both kinds of questions, try a changed case after three to seven days away from that skill. A later opening also works if the first one won’t fit.');
}
function recallResult(parent,i){
  const entry=log()[i],opened=entry.recallOpening;
  if(!opened)return;
  const row=add(parent,'div','recall-note');
  add(row,'div','label','Spaced review   /   '+mapGoals.get(opened.objectiveId).label);
  if(entry.attempts[0].skipped){
    add(row,'p','','Skipped · No credit added. Your earlier result stays on record.');
    return;
  }
  const result=recallOutcome(recallTask(opened),entry.attempts[0]);
  if(!result)return;
  add(row,'p','',recallReason({status:result}));
  const item=spacedReview().items.find(x=>x.objectiveId===opened.objectiveId);
  if(item?.lesson===i+1&&item.remainingChecks&&i+1<path.lessons.length)
    add(row,'p','sub','Try again in '+item.intervalDays+(item.intervalDays===1?' day':' days')+
      ' · From '+recallTime(item)+', if it fits a later lesson.');
  retentionResult(row,i,opened.objectiveId);
}
