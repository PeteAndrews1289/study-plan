// Project approved choices without changing the course JSON or lesson numbers.
// The same checks run in scheduling.py for portable copies and local reviews.
function scopeSaving(unit){
  return unit.flex.steps.reduce((sum,n)=>sum+unit.steps[n-1].minutes,0);
}
function validScope(raw,state){
  if(!state||!Array.isArray(state.log))return false;
  const scope=state.scope;
  if(Object.hasOwn(state,'scope')&&(!memoryFields(scope,['version','deferred'])||scope.version!==1||
     !Array.isArray(scope.deferred)||!scope.deferred.every((n,i,a)=>
       Number.isInteger(n)&&n>(a[i-1]||0)&&!!raw.lessons[n-1]?.flex)))return false;
  const chosen=new Set(scope?.deferred);
  return state.log.every((r,i)=>r===null||(r&&
    (Object.hasOwn(r,'shortened')?r.shortened:false)===chosen.has(i+1)));
}
function effectivePath(raw,deferred=[]){
  if(!deferred.length)return raw;
  const working={...raw,lessons:raw.lessons.slice(),groups:raw.groups.map(g=>({...g,sessions:g.sessions.map(row=>row.slice())}))};
  const rows=sessions(working);
  for(const n of deferred){
    const i=n-1,{flex,...unit}=raw.lessons[i],omit=new Set(flex.steps);
    rows[i][2]-=scopeSaving(raw.lessons[i]);
    rows[i][4]=flex.activity;
    working.lessons[i]={...unit,steps:unit.steps.filter((_,j)=>!omit.has(j+1))};
  }
  return working;
}
function applyScope(deferred){
  const state=sessionState();
  if(deferred.length)state.scope={version:1,deferred};
  else delete state.scope;
  path=course.paths[snapshot.active]=effectivePath(sourcePaths[snapshot.active],deferred);
}
function scopeSummary(parent){
  const deferred=new Set(sessionState().scope?.deferred);
  sourcePaths[snapshot.active].lessons.forEach((unit,i)=>{
    const item=deferred.has(i+1)?{tradeoff:unit.flex.tradeoff,minutesSaved:scopeSaving(unit)}:unit.deferredActivity;
    if(item)add(parent,'p','scope-saved','Lesson '+(i+1)+' · '+item.minutesSaved+' min deferred · '+item.tradeoff);
  });
}
// Prioritize practice tied to a gap or a due check. A missing result is never
// proof of mastery. Without comparable evidence, preserve the earlier lesson.
function scopePriorities(){
  const map=knowledgeMap(),priority=new Map(),due=new Set(),rebuild=new Set();
  for(const item of spacedReview().items)if(item.due&&!item.pausedUntil)due.add(item.objectiveId);
  for(const item of retentionReport().items)if(item.action==='rebuild')rebuild.add(item.objectiveId);
  for(const {objectiveId:id,status} of map.nodes){
    const label=mapGoals.get(id).label;
    const result=map.recommendation?.objectiveId===id?[6,'Prerequisite to revisit']:
      rebuild.has(id)||status==='retry'?[5,'Needs more practice']:
      ['supported','uncertain'].includes(status)?[4,'Last check needed help or verification']:
      due.has(id)?[3,'Review due']:
      status==='independent'?[1,'Last check passed independently']:[2,'No independent result yet'];
    priority.set(id,{rank:result[0],reason:result[1]+' · '+label});
  }
  return priority;
}
function scopeControls(form,first,update){
  const raw=sourcePaths[snapshot.active],candidates=[];
  const available=raw.lessons.flatMap((unit,i)=>i>=first&&unit.flex?[i]:[]);
  if(!available.length)return candidates;
  const priority=scopePriorities();
  const section=add(form,'section','scope-options');
  add(section,'h3','','Which practice should stay?');
  add(section,'p','sub','Auto tries full lessons first. When time is short it keeps practice for gaps and due reviews first, then earlier lessons in a tie. Choose what to keep or defer before applying.');
  for(const i of available){
    const unit=raw.lessons[i],saving=scopeSaving(unit);
    const optional=unit.flex.steps.map(n=>unit.steps[n-1]);
    const focus=optional.some(s=>s.objectiveId)?optional:unit.steps;
    const linked=focus.map(s=>priority.get(s.objectiveId)).filter(Boolean);
    const need=linked.sort((a,b)=>b.rank-a.rank)[0]||{rank:2,reason:'No linked skill result · use your judgment'};
    const row=add(section,'div','scope-choice');
    add(row,'strong','',pad(i+1)+' · '+titleAt(i));
    const select=add(row,'select');
    select.setAttribute('aria-label','Practice for lesson '+(i+1));
    for(const [value,label] of [['auto','Auto'],['keep','Keep full'],['defer','Defer '+saving+' min']]){
      add(select,'option','',label).value=value;
    }
    add(row,'p','sub',need.reason);
    add(row,'p','sub','If shorter · '+unit.flex.tradeoff);
    select.onchange=update;
    candidates.push({i,saving,select,...need});
  }
  return candidates;
}
function proposeScope(windows,candidates,first){
  const rows=sessions(sourcePaths[snapshot.active]).map(r=>r.slice());
  const fixed=(sessionState().scope?.deferred||[]).filter(n=>n<=first);
  for(const n of fixed)rows[n-1][2]-=scopeSaving(sourcePaths[snapshot.active].lessons[n-1]);
  const chosen=new Set();
  function defer(c){
    rows[c.i][2]-=c.saving;
    chosen.add(c.i);
  }
  for(const c of candidates)if(c.select.value==='defer')defer(c);
  let plan=previewSchedule(windows,rows),impossible=false;
  if(!plan.feasible){
    const automatic=candidates.filter(c=>c.select.value==='auto').sort((a,b)=>b.rank-a.rank||a.i-b.i);
    for(const c of automatic)defer(c);
    plan=previewSchedule(windows,rows);
    impossible=!plan.feasible;
    // With whole lessons a spare minute in the wrong window may not help.
    // Restore each higher-priority option only if the entire suffix still fits.
    if(!impossible)for(const c of automatic){
      rows[c.i][2]+=c.saving;
      const trial=previewSchedule(windows,rows);
      if(trial.feasible){chosen.delete(c.i);plan=trial}
      else rows[c.i][2]-=c.saving;
    }
  }
  const shorter=candidates.filter(c=>chosen.has(c.i));
  return {rows,plan,shorter,impossible,deferred:fixed.concat(shorter.map(c=>c.i+1))};
}
function showScopePreview(parent,proposal,candidates,first){
  const {shorter,impossible,deferred}=proposal;
  if(shorter.length){
    const saved=shorter.reduce((total,c)=>total+c.saving,0);
    add(parent,'p','scope-total',impossible?'Even the shorter plan needs more time':'Defer '+saved+' min of practice');
    for(const {i,saving} of shorter){
      const unit=sourcePaths[snapshot.active].lessons[i];
      add(parent,'p','','Lesson '+(i+1)+' · '+saving+' min less. '+unit.flex.tradeoff);
      add(parent,'p','sub','Keep · '+unit.flex.activity);
    }
    for(const c of candidates)if(!deferred.includes(c.i+1)){
      add(parent,'p','sub','Keep lesson '+(c.i+1)+' in full · '+(c.select.value==='keep'?'Your choice':c.reason));
    }
  }
  for(const n of sessionState().scope?.deferred||[]){
    if(n>first&&!deferred.includes(n))add(parent,'p','','Restore full practice in lesson '+n+'.');
  }
  if(impossible)add(parent,'p','sub','The final check stays intact. Adjust your windows or ask the tutor to narrow the goal.');
}
function validStudyDate(day){
  if(typeof day!=='string'||!/^[1-9]\d{3}-\d\d-\d\d$/.test(day))return false;
  const date=new Date(day);
  return Number.isFinite(date.getTime())&&date.toISOString().slice(0,10)===day;
}
