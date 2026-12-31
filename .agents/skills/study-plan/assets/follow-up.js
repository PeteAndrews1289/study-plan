// A follow-up stays outside the lesson log. Mirror scripts/follow_up.py.
function followUpMinutes(){
  const record=sessionState().followUp;
  return record?.declinedAt||record?.missedAt?0:path.followUp?.task.minutes||0;
}
function followUpPlan(end=sessionState().schedule?.deadline){
  const spec=path.followUp,deadline=[spec.deadline,end].filter(Boolean).sort()[0];
  return 'Includes '+duration(spec.task.minutes)+' for an optional check '+retentionDays(spec.afterDays)+
    ' after the final lesson'+(deadline?', by '+deadline+' UTC':'')+'.';
}
function followUpWindow(active,state){
  const spec=active.followUp,entry=state.log[state.log.length-1];
  const start=retentionInstant(entry?.started),end=retentionInstant(entry?.finished);
  const deadline=[spec.deadline,state.schedule?.deadline].filter(Boolean).sort()[0]||null;
  const due=start!==null&&end!==null&&start<=end?end+spec.afterDays*86400000:null;
  return {deadline,due};
}
function validFollowUp(active,state){
  if(!Object.hasOwn(state,'followUp'))return true;
  const r=state.followUp;
  if(!active.followUp||r?.version!==1||!state.log.every(e=>e?.finished))return false;
  const {due,deadline}=followUpWindow(active,state);
  const stamp=value=>retentionInstant(value)!==null&&new Date(value).toISOString()===value;
  if(memoryFields(r,['version','declinedAt']))return stamp(r.declinedAt);
  if(memoryFields(r,['version','missedAt']))return due!==null&&stamp(r.missedAt)&&Date.parse(r.missedAt)>=due;
  const submitted=Object.hasOwn(r,'submittedAt'),fields=['version','openedAt','response','hint'];
  if(submitted)fields.push('submittedAt','assistance');
  const task=active.followUp.task;
  if(!memoryFields(r,fields)||due===null||!stamp(r.openedAt)||Date.parse(r.openedAt)<due||
     typeof r.response!=='string'||r.response.length>2048||typeof r.hint!=='boolean'||r.hint&&!task.hint||
     (task.kind==='choice'&&r.response&&!task.choices.some((_,i)=>r.response===String(i))))return false;
  if(submitted&&(!stamp(r.submittedAt)||r.submittedAt<r.openedAt||!r.response.trim()||
     !['alone','helped','unsure'].includes(r.assistance)||r.hint&&r.assistance!=='helped'))return false;
  return !deadline||(r.submittedAt||r.openedAt).slice(0,10)<=deadline;
}
function followUpReport(now=Date.now()){
  const spec=path.followUp,state=sessionState(),r=state.followUp||{},task=spec.task;
  const {due,deadline}=followUpWindow(path,state),i=log().length-1,entry=log()[i];
  const dueAt=due===null?null:new Date(due).toISOString();
  const summary={objectiveId:task.objectiveId,kind:task.kind,minutes:task.minutes,afterDays:spec.afterDays,
    deadline,dueAt,status:'planned',action:'wait'};
  const unavailable=reason=>({...summary,status:'unavailable',reason});
  if(!entry?.finished)return summary;
  if(r.declinedAt)return {...summary,status:'declined'};
  if(r.missedAt)return {...summary,status:'missed'};
  if(!dueAt)return unavailable('clock');
  if(deadline&&dueAt.slice(0,10)>deadline)return unavailable('deadline');
  if(deadline&&!r.submittedAt&&new Date(now).toISOString().slice(0,10)>deadline)return {...summary,status:'missed'};
  if(scheduleBudget(sessions(path),log(),course.limit).shortfall)return unavailable('time');
  if(sourceIssue(task))return unavailable('source');
  const steps=resolvedSteps(i);
  let j=steps.length-1;
  while(j>=0&&steps[j].objectiveId!==task.objectiveId)j--;
  const baseline=j>=0&&retentionOutcome(steps[j],entry.attempts[j+(i?1:0)]);
  if(!baseline||baseline==='skipped')return unavailable('baseline');
  summary.baseline=baseline;
  if(r.openedAt&&now<Date.parse(r.submittedAt||r.openedAt))return unavailable('clock');
  if(now<due)return {...summary,status:'waiting'};
  const opened=Date.parse(r.openedAt);
  summary.late=(r.openedAt?opened:now)-due>=recallDay;
  if(!r.openedAt)return {...summary,status:'ready'};
  summary.openedAt=r.openedAt;
  summary.gapDays=Math.floor((opened-Date.parse(entry.finished))/recallDay);
  if(!r.submittedAt)return {...summary,status:'open'};
  const outcome=r.assistance==='helped'?'supported':task.kind==='practice'?'reported':
    r.assistance==='unsure'?'uncertain':matchesAnswer(task,r.response)?'independent':'miss';
  const action={independent:summary.gapDays>=7?'transfer':'verify',miss:'rebuild',supported:'rebuild',
    reported:'observe',uncertain:'verify'}[outcome];
  return {...summary,status:'complete',outcome,action,submittedAt:r.submittedAt};
}
function returnDate(result){
  return new Date(result.dueAt).toLocaleString(undefined,
    {weekday:'short',month:'short',day:'numeric',year:'numeric',hour:'numeric',minute:'2-digit'})+' local time';
}
function returnReason(reason){
  return {
    clock:'Check your device clock. We need reliable dates to measure the gap.',
    deadline:'The full delay won’t fit before your deadline. No extra session was added.',
    time:'The remaining minutes won’t cover this check. Ask before adding study time.',
    source:'A linked source needs checking. Ask your tutor to verify it before using this result.',
    baseline:'There is no comparable attempt from the final lesson.'
  }[reason];
}
// Brief and Results point to the same check in Progress. Only opening the task
// there ends the gap, even if its availability changed since this page was drawn.
function returnPreview(parent){
  const result=followUpReport(),status=result.status;
  const pending=['waiting','ready','open'].includes(status);
  add(parent,'div','label','Optional return'+(pending?' · '+duration(result.minutes):''));
  const [heading,note,action]=status==='waiting'?
    ['One more check after the break','Available from '+returnDate(result)+'.','View check details']:{
    ready:['Your return check is ready',result.late?'You can still try it. The longer break will be recorded.':'Try one fresh task from memory. You choose when to begin.','View check details'],
    open:['Pick up where you left off','Your return check is open. You haven’t submitted an answer yet.','Continue check'],
    complete:['Return check complete','See how your response compares with your final lesson.','View comparison'],
    declined:['Return check declined','No score recorded. Your lessons stay complete.','View course progress'],
    missed:['Return check missed','No score recorded. Your lessons stay complete.','View course progress'],
    unavailable:['Return check unavailable',returnReason(result.reason),'View details']
  }[status];
  add(parent,'h2','',heading);
  add(parent,'p','sub',note);
  return action;
}
function viewReturn(){
  historyPage();
  const panel=byId('followUp'),title=panel.querySelector('h2');
  title.tabIndex=-1;
  title.focus({preventScroll:true});
  panel.scrollIntoView({block:'start'});
}
function followUpPanel(parent){
  const panel=add(parent,'section','recall-panel');
  panel.id='followUp';
  const task=path.followUp.task,state=sessionState();
  function show(focus=false){
    panel.replaceChildren();
    const result=followUpReport(),r=state.followUp,status=result.status;
    add(panel,'div','label','Optional return · '+duration(task.minutes));
    const title=add(panel,'h2','',mapGoals.get(task.objectiveId).label);
    if(focus){
      title.tabIndex=-1;
      title.focus({preventScroll:true});
      title.scrollIntoView({block:'nearest'});
    }
    if(status==='planned'){
      add(panel,'p','sub',followUpPlan());
      return;
    }
    if(status==='declined'||status==='missed'){
      add(panel,'p','',status==='declined'?'You declined this check.':'You missed this check.');
      add(panel,'p','sub','No score recorded. Your completed lessons are unchanged.');
      return;
    }
    if(status==='unavailable'){
      add(panel,'p','feedback warm',returnReason(result.reason));
      add(panel,'p','sub','Retention unknown. No credit or penalty.');
      return;
    }
    if(status==='complete'){
      const labels={reported:'Self-reported performance',uncertain:'Uncertain answer'};
      add(panel,'p','sub','Final lesson · '+(labels[result.baseline]||retentionLabel({outcome:result.baseline})));
      add(panel,'p','','After '+retentionDays(result.gapDays)+(result.late?' · Late':'')+' · '+
        (labels[result.outcome]||retentionLabel(result)));
      add(panel,'p','',retentionAdvice(result));
      const detail=details(panel,'Your response and feedback');
      add(detail,'p','',task.prompt);
      if(task.code)add(detail,'pre','',task.code);
      add(detail,'p','output',task.kind==='choice'?task.choices[Number(r.response)]:r.response);
      if(task.kind==='practice'){
        add(detail,'p','sub','Compare your performance with these criteria. Only you observed it.');
        for(const text of task.criteria)add(detail,'p','',text);
      }else if(task.kind==='choice')add(detail,'p','',task.feedback[Number(r.response)]);
      else add(detail,'p','',matchesAnswer(task,r.response)?task.success:task.retry);
      add(detail,'p','sub','This compares one response with your last lesson. Practice outside the workbook is unknown.');
      return;
    }
    add(panel,'p','sub','Available from '+returnDate(result)+(result.deadline?' · Deadline '+result.deadline+' UTC':''));
    if(status==='open'){
      question(r);
      return;
    }
    add(panel,'p','',status==='waiting'?'Come back after the full break. No new lesson will be added.':
      result.late?'You can still try the check. The longer gap will be recorded.':
      'Try one fresh task without looking back. If you use help, you can say so.');
    add(panel,'p','sub','Your one submitted answer is final. The gap ends when you open the task.');
    const actions=add(panel,'div','actions');
    if(status==='waiting')button(actions,'Check availability',()=>show(true),'btn alt');
    else button(actions,'Open return check',()=>{
      const opened=new Date();
      if(followUpReport(opened.getTime()).status!=='ready')return show(true);
      state.followUp={version:1,openedAt:opened.toISOString(),response:'',hint:false};
      save();show(true);
    });
    function close(key){
      if(!window.confirm('Close this optional check without a score? This decision is final for this copy.'))return;
      const latest=followUpReport().status;
      if(!['waiting','ready'].includes(latest)||key==='missedAt'&&latest!=='ready')return show(true);
      state.followUp={version:1,[key]:new Date().toISOString()};
      viewReturn();
    }
    if(result.late)button(actions,'I missed this check',()=>close('missedAt'),'plain');
    button(actions,'Decline check',()=>close('declinedAt'),'plain');
  }
  function question(r){
    add(panel,'h3','',task.title);
    add(panel,'p','',task.prompt);
    if(task.code)add(panel,'pre','',task.code);
    if(task.kind==='choice'){
      const choices=add(panel,'div');
      task.choices.forEach((text,i)=>{
        const b=button(choices,text,()=>{
          r.response=String(i);
          for(const option of choices.children){
            option.setAttribute('aria-pressed',String(option===b));
            option.classList.toggle('selected',option===b);
          }
          save();
        },'choice');
        b.setAttribute('aria-pressed',String(r.response===String(i)));
        b.classList.toggle('selected',r.response===String(i));
      });
    }else{
      const label=add(panel,'label','',task.kind==='practice'?'What did you do?':task.field||'Your answer');
      const field=add(label,task.kind==='practice'?'textarea':'input');
      field.maxLength=2048;
      field.value=r.response;
      field.oninput=()=>{r.response=field.value;save()};
    }
    if(r.hint)add(panel,'p','feedback',task.hint);
    else if(task.hint)button(add(panel,'div','actions'),'Show hint · counts as help',()=>{
      if(followUpReport().status!=='open')return show(true);
      r.hint=true;save();show(true);
    },'plain');
    const errors=add(panel,'p','sub');
    errors.setAttribute('role','alert');
    add(panel,'p','sub','Save one final response. You cannot change it after submitting.');
    const actions=add(panel,'div','actions');
    function submit(assistance){
      const end=new Date();
      if(followUpReport(end.getTime()).status!=='open')return show(true);
      if(!r.response.trim()){errors.textContent='Enter an answer first.';return}
      r.response=submittedAnswer(task,r.response);
      r.assistance=assistance;
      r.submittedAt=end.toISOString();
      viewReturn();
    }
    if(!r.hint)button(actions,'Submit without help',()=>submit('alone'));
    button(actions,'Submit with help',()=>submit('helped'),'btn alt');
    if(!r.hint)button(actions,'I guessed or I’m unsure',()=>submit('unsure'),'plain');
  }
  show();
}
