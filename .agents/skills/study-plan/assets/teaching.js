// The same policy runs in scripts/teaching.py. Derive the comparison from
// the learner's actions, never from the planned method or a tutor's opinion.
const methodNames={
  worked:'Worked example',visual:'Visual explanation',analogy:'Analogy',
  experiment:'Experiment',contrast:'Contrasting examples'
};
const trialLabels={
  independent:'Correct on the first try',miss:'First try missed',supported:'Help before an answer',
  uncertain:'Marked unsure or guessing',reported:'Self-reported practice',repeated:'Familiar question',
  skipped:'Skipped the explanation',mixed:'Used multiple explanations',ungraded:'Ungraded'
};
function teachingTasks(){
  const tasks=[];
  path.lessons.forEach((unit,i)=>{
    const d=unit.diagnostic;
    for(const group of [unit,d?.practice,d?.challenge]){
      for(const task of group?.steps||[])if(task.teaching)tasks.push(task);
    }
  });
  return tasks;
}
function trialSignature(task){
  const clean=value=>value.toLowerCase().trim().replace(/\s+/g,' ');
  return JSON.stringify([clean(task.prompt),clean(task.code||''),(task.kind==='choice'?task.choices:[]).map(clean).sort()]);
}
function trialOutcome(task,a,seen,repeated){
  if(a.ungraded||sourceIssue(task))return 'ungraded';
  if(!seen.length)return 'skipped';
  if(seen.length>1)return 'mixed';
  if(repeated)return 'repeated';
  const first=firstOutcome(task,a);
  if(!first||first==='supported'||first==='reported')return first||'supported';
  return ['guessing','unsure'].includes(a.confidence)?'uncertain':first;
}
function teachingContext(task){
  return {objectiveId:task.objectiveId,level:task.teaching.level,kind:task.kind,
    minutes:task.minutes,teachingMinutes:task.teaching.minutes};
}
function teachingHistory(){
  const events=[],questions=new Set();
  const reset=sessionState().personalization?.clearedThrough||0;
  log().forEach((entry,i)=>{
    if(!entry?.finished)return;
    entry.diagnostic?.attempts.forEach((a,j)=>{
      questions.add(trialSignature(path.lessons[i].diagnostic.probes[j]));
    });
    if(entry.mapOpening?.quickCheck)questions.add(trialSignature(mapGoals.get(entry.mapOpening.objectiveId).quickCheck));
    let check=0;
    resolvedSteps(i).forEach((task,j)=>{
      if(!['choice','answer','practice'].includes(task.kind))return;
      ++check;
      const signature=trialSignature(task);
      if(task.teaching&&i>=reset){
        const a=entry.attempts[j+(i?1:0)],seen=a.teaching?.seen||[];
        const outcome=trialOutcome(task,a,seen,questions.has(signature));
        const event={lesson:i+1,check,...teachingContext(task),method:seen[0]||null,outcome};
        if(a.teaching?.feedback&&outcome!=='ungraded')event.feedback=a.teaching.feedback;
        events.push(event);
      }
      questions.add(signature);
    });
  });
  return events;
}
function comparable(task,event){
  return Object.entries(teachingContext(task)).every(([key,value])=>event[key]===value);
}
function recommendTeaching(task,stepNumber,history=teachingHistory()){
  const {objectiveId,kind,teaching}=task;
  const counts=new Map(teaching.options.map(({method})=>[method,{method,independent:0,attempts:0}]));
  const exposures=new Map([...counts.keys()].map(method=>[method,0]));
  let last=null,scored=null;
  for(const event of history){
    if(event.outcome==='ungraded'||!counts.has(event.method)||!comparable(task,event))continue;
    if(event.outcome!=='mixed')exposures.set(event.method,exposures.get(event.method)+1);
    last=event;
    if(event.outcome==='independent'||event.outcome==='miss'){
      scored=event;
      const count=counts.get(event.method);
      count.attempts++;
      if(event.outcome==='independent')count.independent++;
    }
  }
  const stats=[...counts.values()];
  const plan=(method,reason)=>({objectiveId,level:teaching.level,kind,stepNumber,method,reason,stats});
  const pref=sessionState().teachingPreferences?.[objectiveId];
  if(counts.has(pref))return plan(pref,'preference');
  if(!last){
    const prior=memoryItems().find(item=>item.kind==='method'&&item.target===objectiveId);
    if(prior&&counts.has(prior.method))return plan(prior.method,'memory');
  }
  const fewest=rows=>rows.slice().sort((a,b)=>a.attempts-b.attempts||
    exposures.get(a.method)-exposures.get(b.method)||
    Number(a.method===last?.method)-Number(b.method===last?.method))[0].method;
  if(last?.feedback==='change')return plan(fewest(stats.filter(r=>r.method!==last.method)),'change');
  if(last?.feedback==='helpful'&&last.outcome==='reported')return plan(last.method,'helpful');
  if(stats.every(row=>row.attempts>=2)){
    const rate=row=>row.independent/row.attempts;
    const [first,second]=stats.slice().sort((a,b)=>rate(b)-rate(a));
    if(rate(first)-rate(second)>=.25){
      if(scored.method!==first.method||scored.outcome!=='miss')return plan(first.method,'promising');
      return plan(fewest(stats.filter(r=>r!==first)),'switch');
    }
  }
  return plan(fewest(stats),last?'explore':'start');
}
function nextTeaching(){
  const i=nextIndex(),unit=path.lessons[i];
  if(!unit||log()[i]||unit.diagnostic)return null;
  const j=unit.steps.findIndex(s=>s.teaching);
  return j<0?null:recommendTeaching(unit.steps[j],j+1);
}
function teachingReason(plan){
  const score=plan.stats.find(row=>row.method===plan.method);
  const why={
    preference:'You chose this approach in your learner profile.',
    memory:'You brought this preference from another course. Let’s try it here and see how it goes.',
    start:'This is a starting point. We’ll compare how you do on fresh tasks.',
    explore:'Let’s try a different explanation or gather more evidence before choosing a favorite.',
    promising:'You got '+score.independent+' of '+score.attempts+' comparable first attempts right after this approach. It has the strongest record so far.',
    switch:'Your last first attempt missed after the leading approach. Let’s test an alternative.',
    change:'You asked to try a different explanation on a similar task.',
    helpful:'You marked this approach helpful. Your performance is still self-assessed.'
  };
  return why[plan.reason];
}
function explainBeforeCheck(panel,task,a,index){
  const plan=recommendTeaching(task,index+1-(current?1:0));
  const {minutes,options}=task.teaching,seen=a.teaching?.seen||[];
  const chosen=options.find(o=>o.method===seen[seen.length-1]);
  const goal=mapGoals.get(task.objectiveId);
  add(panel,'h1','teach-title',chosen?chosen.title:goal.label);
  add(panel,'p','sub',minutes+' min for an explanation · '+(task.minutes-minutes)+' min to try a fresh task');
  const actions=add(panel,'div','actions teach-actions');
  function show(method){
    a.teaching={seen:[...seen,method],done:false};
    lesson(index);
  }
  function proceed(){
    a.teaching={seen,done:true};
    lesson(index);
  }
  if(chosen){
    add(panel,'div','teach-heading',methodNames[chosen.method]);
    add(panel,'p','lead',chosen.explanation);
    add(panel,chosen.method==='visual'?'pre':'div','teach-example',chosen.example);
    if(seen.length>1)add(panel,'p','sub','You used more than one explanation. Your answer will still count toward the skill, but this trial stays out of the comparison.');
    button(actions,'Try it on my own  →',proceed);
    const others=options.filter(o=>!seen.includes(o.method));
    if(others.length){
      const extra=details(panel,'Need another explanation?');
      add(extra,'p','sub','Use the same time allowance. Trying a second approach leaves this task out of the comparison.');
      const list=add(extra,'div','actions');
      for(const item of others)button(list,methodNames[item.method],()=>show(item.method),'btn alt');
    }
  }else{
    const box=add(panel,'div','teach-recommend');
    add(box,'div','label','Suggested approach');
    add(box,'h2','',methodNames[plan.method]);
    add(box,'p','sub',teachingReason(plan));
    button(add(box,'div','actions'),'Show me  →',()=>show(plan.method));
    add(panel,'p','sub','Or pick another way to practice this skill.');
    for(const {method} of options)if(method!==plan.method)
      button(actions,methodNames[method],()=>show(method),'btn alt');
    button(actions,'Skip the explanation',proceed,'plain');
  }
  panel.append(actions);
  if(index>0)button(add(panel,'div','actions'),'← Previous step',()=>lesson(index-1),'plain');
  focusTitle();
}
function preferenceFields(parent){
  const groups=new Map();
  for(const task of teachingTasks()){
    if(!groups.has(task.objectiveId))groups.set(task.objectiveId,new Set());
    for(const option of task.teaching.options)groups.get(task.objectiveId).add(option.method);
  }
  if(!groups.size)return;
  add(parent,'h3','','Teaching approaches');
  add(parent,'p','sub','Automatic uses your recent practice. A preference takes priority whenever available. You can still choose another example in a lesson.');
  for(const [id,methods] of groups){
    const label=add(parent,'label','',mapGoals.get(id).label);
    const select=add(label,'select','teach-pref');
    add(select,'option','','Automatic').value='';
    for(const method of methods)add(select,'option','',methodNames[method]).value=method;
    select.value=sessionState().teachingPreferences?.[id]||'';
    select.oninput=()=>{
      const state=sessionState();
      if(select.value)(state.teachingPreferences??={})[id]=select.value;
      else if(state.teachingPreferences){
        delete state.teachingPreferences[id];
        if(!Object.keys(state.teachingPreferences).length)delete state.teachingPreferences;
      }
      save();
    };
  }
}
function teachingPreview(parent){
  const plan=nextTeaching();
  if(!plan)return;
  const note=add(parent,'div','teach-preview');
  add(note,'strong','','Suggested approach · '+methodNames[plan.method]);
  add(note,'p','sub',teachingReason(plan));
}
function teachingResult(parent,i){
  if(!resolvedSteps(i).some(task=>task.teaching))return;
  const event=teachingHistory().find(row=>row.lesson===i+1);
  if(!event)return;
  const index=resolvedSteps(i).findIndex(s=>s.teaching)+(i?1:0);
  const record=log()[i].attempts[index].teaching;
  const box=add(parent,'section','teach-result');
  const title=event.outcome==='mixed'?'Multiple approaches':methodNames[event.method]||'No explanation';
  add(box,'strong','',title+' · '+trialLabels[event.outcome]);
  if(!['miss','independent'].includes(event.outcome))add(box,'p','sub','This result stays out of the first-try comparison.');
  if(record?.seen.length===1&&event.outcome!=='ungraded'){
    add(box,'p','sub','How did the explanation work for you? This is optional and leaves your score unchanged.');
    const buttons=add(box,'div','actions');
    const note=add(box,'p','sub');
    note.setAttribute('role','status');
    function refresh(){
      for(const b of buttons.children)b.setAttribute('aria-pressed',String(record.feedback===b.dataset.value));
      const pref=sessionState().teachingPreferences?.[event.objectiveId];
      note.textContent=!record.feedback?'':pref?'Saved. Your profile preference still takes priority.':
        record.feedback==='change'?'Saved. We’ll try a different approach on the next comparable task.':
        'Saved as your feedback, separate from the first attempt.';
      const preview=parent.querySelector('.teach-preview');
      if(preview){
        const target=preview.parentNode;
        preview.remove();
        teachingPreview(target);
      }
    }
    for(const [value,label] of [['helpful','Helpful'],['change','Try another approach']]){
      const b=button(buttons,label,()=>{
        if(record.feedback===value)delete record.feedback;else record.feedback=value;
        save();refresh();
      },'btn alt');
      b.dataset.value=value;
    }
    refresh();
  }
}
function teachingProgress(parent){
  const tasks=teachingTasks();
  if(!tasks.length)return;
  const events=teachingHistory(),next=nextTeaching();
  const scopes=new Map();
  for(const task of tasks){
    const key=JSON.stringify(teachingContext(task));
    if(!scopes.has(key))scopes.set(key,{task,methods:new Set()});
    for(const {method} of task.teaching.options)scopes.get(key).methods.add(method);
  }
  const section=add(parent,'section','teaching-progress');
  add(section,'h2','','Teaching approaches');
  add(section,'p','sub','Compare first attempts on fresh tasks with the same skill, level, format and time. These results can guide practice. They don’t prove what caused a change.');
  let pick;
  if(scopes.size>1){
    const label=add(section,'label','','Compare practice for');
    pick=add(label,'select','teach-pref');
    for(const [key,{task}] of scopes){
      const ctx=teachingContext(task);
      const format={answer:'Short answer',choice:'Choice',practice:'Performance'}[ctx.kind];
      add(pick,'option','',[mapGoals.get(ctx.objectiveId).label,ctx.level,format,
        ctx.teachingMinutes+' + '+(ctx.minutes-ctx.teachingMinutes)+' min'].join(' · ')).value=key;
    }
    if(next)pick.value=JSON.stringify(teachingContext(path.lessons[nextIndex()].steps[next.stepNumber-1]));
  }
  const body=add(section,'div');
  function draw(){
    body.replaceChildren();
    const {task,methods}=pick?scopes.get(pick.value):scopes.values().next().value;
    const trials=events.filter(e=>comparable(task,e));
    const planned=next&&comparable(task,teachingContext(path.lessons[nextIndex()].steps[next.stepNumber-1]));
    if(!pick)add(body,'h3','',mapGoals.get(task.objectiveId).label);
    if(planned)teachingPreview(body);
    if(task.kind==='practice')add(body,'p','sub','Use your feedback to choose the next rehearsal. Self-checks stay separate from independent results.');
    else{
      add(body,'div','label','Correct on the first try without help');
      for(const method of methods){
        const scored=trials.filter(e=>e.method===method&&['independent','miss'].includes(e.outcome));
        const success=scored.filter(e=>e.outcome==='independent').length;
        const line=add(body,'div','teach-stat');
        add(line,'strong','',methodNames[method]);
        const track=add(line,'div','teach-track');
        track.setAttribute('aria-hidden','true');
        if(scored.length)add(track,'span').style.width=(100*success/scored.length)+'%';
        add(line,'span','',scored.length?success+' of '+scored.length:'No trials yet');
      }
    }
    if(trials.length){
      const detailsBox=details(body,'Inspect '+trials.length+(trials.length===1?' attempt':' attempts'));
      for(const row of trials.slice().reverse()){
        const item=add(detailsBox,'div','record-item');
        const i=row.lesson-1,steps=resolvedSteps(i),j=steps.findIndex(s=>s.teaching);
        const task=steps[j],attempt=log()[i].attempts[j+(i?1:0)];
        const label=attempt.teaching?.seen.map(key=>methodNames[key]).join(' + ')||'No explanation';
        add(item,'strong','','Lesson '+row.lesson+' · '+label);
        if(row.outcome!=='ungraded'){
          add(item,'p','',task.title);
          if(attempt.tries.length){
            const first=attempt.tries[0],response=task.kind==='choice'?task.choices[first]:first;
            add(item,'p','sub','First answer · '+response);
          }
        }
        const reaction={helpful:'Marked helpful',change:'Requested a change'}[row.feedback];
        add(item,'p','sub',[trialLabels[row.outcome],reaction].filter(Boolean).join(' · '));
      }
    }else add(body,'p','sub','Finish a lesson to see which attempts count.');
  }
  if(pick)pick.onchange=draw;
  draw();
}
