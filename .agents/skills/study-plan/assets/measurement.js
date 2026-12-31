// Read-only projection of completed work. Keep in sync with scripts/measurement.py.
function measurementAction({latest,delayed,openRules}){
  if(['withheld','disputed'].includes(latest?.outcome))return 'review';
  if(openRules||latest?.method==='flawed')return 'repair';
  if(latest?.reviewResult==='invalid')return 'retry';
  const event=delayed&&(!latest||delayed.lesson>=latest.lesson)?delayed:latest;
  if(!event)return 'wait';
  if(['miss','supported','revisit'].includes(event.outcome))return 'retry';
  if(event.outcome==='reported')return 'observe';
  if(event.outcome!=='independent')return 'verify';
  if(['incomplete','unseen'].includes(event.method)||event.reviewFocus==='transfer')return 'explain';
  return event.gapDays||event.method==='sound'?'transfer':'explain';
}
function learningMeasurement(){
  const keys=new Set();
  for(const unit of path.lessons){
    for(const task of possibleTasks(unit)){
      if(['choice','answer','practice'].includes(task.kind))keys.add(task.objectiveId);
    }
  }
  const byGoal=new Map();
  for(const [objectiveId,goal] of mapGoals){
    if(!keys.has(objectiveId))continue;
    const prepared=!!goal.recallChecks||objectiveId===path.followUp?.task.objectiveId;
    byGoal.set(objectiveId,{objectiveId,prepared,first:null,latest:null,pairs:[],delayed:null});
  }
  const timing={lessons:0,logged:0,actual:0,planned:0},rows=sessions(path);
  const scored=e=>['independent','miss'].includes(e.outcome);
  const measured=new Set(),pending=new Map();
  function delayed(key,event){
    const item=byGoal.get(key);
    if(!item)return;
    item.delayed=event;
    if(event.gapDays&&scored(event))measured.add(key);
  }
  for(const [i,entry] of log().entries()){
    if(!entry?.finished)break;
    const lesson=i+1,unit=path.lessons[i];
    timing.lessons++;
    if(entry.actual!=null){
      timing.logged++;
      timing.actual+=entry.actual;
      timing.planned+=rows[i][2];
    }
    const before=new Map(),reviews=new Map();
    const opening=entry.recallOpening||entry.mapOpening||entry.attempts[0].warmup;
    const steps=resolvedSteps(i);
    if(!retiredReview(lesson)){
      for(const r of firstSubmissionReviews(i))reviews.set(r.row.check,r);
    }
    function observe(task,a,check,probe=false){
      const key=task.objectiveId,item=byGoal.get(key);
      if(!item)return;
      const event={lesson,check,kind:task.kind};
      if(probe)event.diagnostic=true;
      const review=probe?null:reviews.get(check);
      if(a.ungraded||sourceIssue(task))event.outcome='withheld';
      else if(entry.mock&&!a.tries.length&&!a.response?.trim())event.outcome='unanswered';
      else{
        event.outcome=retentionOutcome(task,a,probe)||'unanswered';
        if(review){
          const {result,method,repair}=review.row;
          event.reviewResult=result;
          if(review.disputed||review.row.result==='unclear')event.outcome='disputed';
          else event.method=review.row.method;
          // Only the reviewed, specific repair link can close an earlier faulty rule.
          if(!pending.has(key))pending.set(key,new Set());
          const open=pending.get(key);
          if(method==='flawed'&&['valid','invalid'].includes(result))open.add(lesson+'/'+check);
          if(repair&&method==='sound'&&result==='valid'&&!a.hint&&!a.shown&&!a.dialogue&&
              !a.coach?.probe&&a.tries.length<=1&&(a.beforeCriteria||a.reasoning)?.trim()&&
              (task.kind==='practice'||event.outcome==='independent')){
            open.delete(repair.lesson+'/'+repair.check);
          }
        }
      }
      if(!item.first)item.first=event;
      item.latest=event;
      if(task.measure==='before')before.set(key,{event,index:steps.indexOf(task)});
      if(task.measure==='after'&&before.has(key)){
        const {event:initial,index}=before.get(key);
        const pair={lesson,before:initial,after:event,comparable:scored(initial)&&scored(event)};
        if(opening?.objectiveId===key)Object.assign(pair,{comparable:false,context:'warmup'});
        if(course.claims&&steps.slice(index+1,steps.indexOf(task)).some((s,j)=>
          sourceIssue(s)||entry.attempts[index+1+j+(i?1:0)].ungraded))
          Object.assign(pair,{comparable:false,context:'withheld'});
        item.pairs.push(pair);
      }
    }
    entry.diagnostic?.attempts.forEach((a,j)=>{
      if(a.result&&!['new','skip'].includes(a.result))observe(unit.diagnostic.probes[j],a,j+1,true);
    });
    const checks=lessonChecks(i);
    if(entry.mapOpening?.quickCheck&&!entry.attempts[0].skipped){
      const quick=checks.find(x=>x.opening);
      if(quick)observe(quick.task,quick.a,0);
    }
    for(const row of checks)if(!row.opening)observe(row.task,row.a,row.check);
  }
  if(recallGoals.size){
    for(const skill of retentionReport().items){
      for(const {lesson,kind,outcome,gapDays,reviewFocus} of skill.checks){
        const event={lesson,kind,outcome,gapDays};
        if(reviewFocus)event.reviewFocus=reviewFocus;
        delayed(skill.objectiveId,event);
      }
    }
  }
  if(path.followUp){
    const final=followUpReport();
    if(final.status==='complete')delayed(final.objectiveId,{lesson:timing.lessons,kind:final.kind,
      finalReturn:true,gapDays:final.gapDays,outcome:final.outcome});
  }
  const items=[...byGoal.values()];
  for(const item of items){
    const count=pending.get(item.objectiveId)?.size;
    if(count)item.openRules=count;
    item.action=measurementAction(item);
  }
  const coverage={objectives:items.length,prepared:items.filter(x=>x.prepared).length,
    paired:items.filter(x=>x.pairs.length).length,measured:measured.size};
  return {coverage,timing,items};
}
