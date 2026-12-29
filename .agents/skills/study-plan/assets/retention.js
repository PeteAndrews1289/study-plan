// Retention is derived entirely from completed work in this path. A planned
// interval never supplies an observed gap. Match scripts/retention.py.
function retentionInstant(value){
  if(typeof value!=='string'||!/(?:Z|[+-]\d\d:\d\d)$/.test(value))return null;
  const t=Date.parse(value);
  return Number.isFinite(t)?t:null;
}
function retentionOutcome(task,a,probe=false){
  if(!a||a.ungraded||sourceIssue(task))return null;
  if(a.skipped)return 'skipped';
  if(probe&&(!a.result||['new','skip'].includes(a.result)))return null;
  if(task.kind==='practice')return recallOutcome(task,a,probe);
  const outcome=probe?(a.hint?'supported':a.result==='correct'?'independent':'miss'):firstOutcome(task,a);
  return outcome==='independent'&&['guessing','unsure'].includes(a.confidence)?'uncertain':outcome;
}
function summarizeRetention(objectiveId,baseline,checks){
  const afterWeek={independent:0,attempted:0},afterMonth={independent:0,attempted:0};
  let longestDays=null,action='wait';
  for(const {outcome,gapDays} of checks){
    if(!(gapDays>=1)||outcome==='skipped')continue;
    const passed=outcome==='independent';
    if(passed||outcome==='miss'){
      for(const [days,bucket] of [[7,afterWeek],[30,afterMonth]]){
        if(gapDays<days)continue;
        bucket.attempted++;
        if(passed)bucket.independent++;
      }
    }
    if(passed)longestDays=Math.max(longestDays||0,gapDays);
    action=passed?(gapDays>=7?'transfer':'verify'):
      outcome==='reported'?'observe':outcome==='uncertain'?'verify':'rebuild';
  }
  return {objectiveId,baseline,checks,longestDays,afterWeek,afterMonth,action};
}
function retentionReport(){
  const baselines=new Map(),previous=new Map(),results=new Map();
  for(const [i,entry] of log().entries()){
    if(!entry?.finished)break;
    const lesson=i+1,unit=path.lessons[i],opened=entry.recallOpening;
    const started=retentionInstant(entry.started);
    let finished=retentionInstant(entry.finished);
    if(started!==null&&finished<started)finished=null;
    const touched=new Set();
    function practice(task,a,key=task.objectiveId,probe=false){
      if(!recallGoals.has(key))return;
      touched.add(key);
      if(baselines.has(key))return;
      const outcome=retentionOutcome(task,a,probe);
      if(!outcome||outcome==='skipped')return;
      if(finished!==null){
        baselines.set(key,{lesson,at:new Date(finished).toISOString(),kind:task.kind,outcome});
      }
    }
    entry.diagnostic?.attempts.forEach((a,j)=>{
      const task=unit.diagnostic.probes[j];
      practice(task,a,task.objectiveId,true);
    });
    const opening=entry.attempts[0],gap=entry.mapOpening;
    if(opening.warmup)touched.add(opening.warmup.objectiveId);
    if(gap?.quickCheck)practice(mapGoals.get(gap.objectiveId).quickCheck,opening,gap.objectiveId);
    if(opened){
      const key=opened.objectiveId,last=previous.get(key);
      const task=recallTask(opened),outcome=retentionOutcome(task,opening);
      if(baselines.has(key)&&last&&started!==null&&finished!==null&&outcome){
        const gapDays=last.at!==null&&started>=last.at?Math.floor((started-last.at)/recallDay):null;
        if(!results.has(key))results.set(key,[]);
        results.get(key).push({lesson,at:new Date(started).toISOString(),kind:task.kind,
          outcome,gapDays,fromLesson:last.lesson});
      }
      touched.add(key);
    }
    resolvedSteps(i).forEach((task,j)=>practice(task,entry.attempts[j+(i?1:0)]));
    for(const key of touched){
      const last=previous.get(key);
      previous.set(key,{lesson,at:last?.at>finished?null:finished});
    }
  }
  const items=[];
  for(const key of recallGoals.keys()){
    if(baselines.has(key))items.push(summarizeRetention(key,baselines.get(key),results.get(key)||[]));
  }
  return {items};
}
function retentionDays(days){
  return days===1?'1 day':days+' days';
}
function retentionLabel(event){
  return {independent:'Correct on your own',miss:'First answer missed',supported:'Help before answering',
    uncertain:'Correct but uncertain',reported:'Self-check met',revisit:'Self-check to revisit',
    skipped:'Skipped'}[event.outcome];
}
function retentionAdvice(item){
  return {
    rebuild:'Revisit the core decision before taking on a harder case.',
    verify:'Try another example without help to see whether the result holds.',
    transfer:'Apply the same skill in a different situation.',
    observe:'Demonstrate it again. A self-check records your own assessment.',
    wait:'A fresh question after a break can show what you remember.'
  }[item.action];
}
function retentionLine(parent,event){
  const row=add(parent,'li','retention-line');
  row.dataset.outcome=event.outcome;
  const original=event.gapDays===undefined;
  const when=original?'First attempt':event.gapDays===null?'Gap unknown':
    event.gapDays===0?'Under a day':'After '+retentionDays(event.gapDays);
  const stamp=new Date(event.at).toLocaleDateString(undefined,{month:'short',day:'numeric',year:'numeric'});
  const date=add(row,'div');
  add(date,'strong','',when);
  add(date,'div','sub',stamp);
  const detail=add(row,'div');
  add(detail,'strong','',retentionLabel(event));
  const format={choice:'Choice',answer:'Short answer',practice:'Performance'}[event.kind];
  add(detail,'p','sub',format+(original?'':' · Previous practice in lesson '+event.fromLesson));
  const inspect=button(row,'Lesson '+event.lesson,()=>finish(event.lesson-1),'plain');
  inspect.setAttribute('aria-label','View lesson '+event.lesson+' results');
}
function retentionPanel(parent){
  if(!recallGoals.size)return;
  const {items}=retentionReport();
  if(!items.length)return;
  const area=add(parent,'section','recall-panel retention');
  area.id='retention';
  add(area,'div','label','Retention');
  add(area,'h2','','What you remembered');
  add(area,'p','sub','Each gap starts at the last recorded practice of that skill and ends when you open a fresh check.');
  for(const item of items){
    const card=details(area,mapGoals.get(item.objectiveId).label);
    card.className='retention-skill';
    card.dataset.retentionId=item.objectiveId;
    card.open=items.length===1;
    const head=card.querySelector('summary');
    add(head,'span','retention-flag',item.longestDays?
      'Longest unaided gap · '+retentionDays(item.longestDays):
      item.checks.some(c=>c.outcome==='miss')?'Needs another try':'Awaiting an unaided check');
    if(item.checks.length){
      const stats=add(card,'div','retention-stats');
      for(const [name,count] of [['7+ days',item.afterWeek],['30+ days',item.afterMonth]]){
        const stat=add(stats,'div');
        add(stat,'span','label',name);
        add(stat,'strong','',count.attempted?count.independent+' of '+count.attempted+' correct':'No scored checks');
      }
    }
    const list=add(card,'ol','retention-list');
    retentionLine(list,item.baseline);
    for(const event of item.checks)retentionLine(list,event);
    const tip=add(card,'div','retention-tip');
    add(tip,'strong','','What to try next');
    add(tip,'p','',retentionAdvice(item));
  }
  const how=details(area,'How to read these results');
  add(how,'p','sub','Only first answers to new questions after a break count toward the scores. An initial miss still counts after a successful retry. Help before answering, correct guesses, correct answers marked unsure, self-checks and skips stay separate.');
  add(how,'p','sub','The 7-day count includes the 30-day checks. The longest gap shows one successful return. Practice outside this workbook is unknown. A planned date alone earns no credit.');
}
function retentionResult(parent,i,key){
  const item=retentionReport().items.find(x=>x.objectiveId===key);
  const event=item?.checks.find(x=>x.lesson===i+1);
  if(!event||!event.gapDays||event.outcome==='skipped')return;
  add(parent,'p','sub',retentionDays(event.gapDays)+' since lesson '+event.fromLesson+' · '+retentionLabel(event));
  button(parent,'View retention history',()=>{
    historyPage();
    const panel=byId('retention');
    const card=Array.from(panel.querySelectorAll('.retention-skill')).find(el=>el.dataset.retentionId===key);
    card.open=true;
    card.querySelector('summary').focus({preventScroll:true});
    panel.scrollIntoView({block:'start'});
  },'plain');
}
