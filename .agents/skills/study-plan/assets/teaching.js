// The same policy runs in scripts/teaching.py. Derive the comparison from
// the learner's actions, never from the planned method or a tutor's opinion.
const methodNames={
  worked:'Worked example',visual:'Visual explanation',analogy:'Analogy',
  experiment:'Experiment',contrast:'Contrasting examples'
};
const trialLabels={
  independent:'Correct on the first try',miss:'First try missed',supported:'Help before an answer',
  uncertain:'Marked unsure or guessing',reported:'Self-reported practice',repeated:'Familiar question',
  fallback:'Only the text was available',skipped:'Skipped the explanation',mixed:'Used multiple explanations',ungraded:'Ungraded'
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
  if(a.teaching?.textOnly)return 'fallback';
  if(repeated)return 'repeated';
  const first=firstOutcome(task,a);
  if(!first||first==='supported'||first==='reported')return first||'supported';
  return ['guessing','unsure'].includes(a.confidence)?'uncertain':first;
}
function teachingContext(task){
  return {objectiveId:task.objectiveId,level:task.teaching.level,kind:task.kind,
    minutes:task.minutes,teachingMinutes:task.teaching.minutes};
}
function visualOption(task){
  return task.teaching?.options.find(option=>option.method==='visual'&&option.visual);
}
function visualFormat(task){
  const option=visualOption(task);
  return option?(option.visual.type||'diagram'):null;
}
function matchesFormat(task,event){
  return event.outcome!=='fallback'&&(event.method!=='visual'||(event.visualFormat||null)===visualFormat(task));
}
function linkTeachingDelays(events){
  if(!recallGoals.size)return;
  const eligible=events.filter(e=>['independent','miss'].includes(e.outcome));
  for(const {objectiveId,checks} of retentionReport().items){
    for(const check of checks){
      const {fromLesson,lesson,gapDays,outcome}=check;
      if(!gapDays||!['independent','miss'].includes(outcome))continue;
      const event=eligible.find(e=>e.lesson===fromLesson&&e.objectiveId===objectiveId);
      if(!event||resolvedSteps(fromLesson-1).filter(s=>s.objectiveId===objectiveId).length!==1)continue;
      const opening=log()[lesson-1].attempts[0];
      if(!['guessing','unsure'].includes(opening.confidence))event.delayed={lesson,gapDays,outcome};
    }
  }
}
function visualTrial(format,events,stats){
  const other=stats.filter(s=>s.method!=='visual').sort((a,b)=>b.attempts-a.attempts)[0];
  function summary(row){
    const later=events.filter(e=>e.method===row.method&&e.delayed);
    return {...row,delayed:{independent:later.filter(e=>e.delayed.outcome==='independent').length,attempts:later.length}};
  }
  const visual=summary(stats.find(s=>s.method==='visual')),alternative=summary(other);
  const a=visual.attempts,b=alternative.attempts;
  let pattern='early';
  if(Math.min(a,b)>=2){
    const diff=4*(visual.independent*b-alternative.independent*a);
    pattern=diff>=a*b?'ahead':diff<=-a*b?'behind':'similar';
  }
  const trial={format,pattern,visual,alternative};
  let previous=null;
  for(const event of events){
    if(!['independent','miss'].includes(event.outcome)){previous=null;continue}
    if(event.method==='visual'&&previous?.method===other.method&&previous.lesson&&event.lesson){
      trial.lastPair={beforeLesson:previous.lesson,before:previous.outcome,afterLesson:event.lesson,after:event.outcome};
    }
    previous=event;
  }
  return trial;
}
function chooseVisual(trial,method,reason,recent,last,stats,exposures){
  if(['preference','memory','change','helpful'].includes(reason))return {method,reason};
  const difficulty=result=>['miss','supported','uncertain'].includes(result);
  if(last?.delayed?.outcome==='miss')recent='miss';
  if(last?.method==='visual'&&(difficulty(recent)||difficulty(last.outcome))){
    const other=stats.filter(r=>r.method!=='visual').sort((a,b)=>a.attempts-b.attempts||
      exposures.get(a.method)-exposures.get(b.method))[0];
    return {method:other.method,reason:'visual-rethink'};
  }
  if(method==='visual'&&trial.pattern==='behind')return {method:trial.alternative.method,reason:'visual-behind'};
  if(['promising','switch'].includes(reason))return {method,reason};
  if(difficulty(recent||last?.outcome)&&trial.pattern!=='behind')return {method:'visual',reason:'visual-gap'};
  if(reason==='start')return {method:trial.alternative.method,reason:'baseline'};
  return {method,reason:method==='visual'?'visual-test':reason};
}
function teachingEvidence(){
  const events=[],questions=new Set(),recent=new Map();
  const reset=sessionState().personalization?.clearedThrough||0;
  log().forEach((entry,i)=>{
    if(!entry?.finished)return;
    entry.diagnostic?.attempts.forEach((a,j)=>{
      questions.add(trialSignature(path.lessons[i].diagnostic.probes[j]));
    });
    if(entry.recallOpening)questions.add(trialSignature(recallTask(entry.recallOpening)));
    if(entry.mapOpening?.quickCheck)questions.add(trialSignature(mapGoals.get(entry.mapOpening.objectiveId).quickCheck));
    let check=0;
    resolvedSteps(i).forEach((task,j)=>{
      if(!['choice','answer','practice'].includes(task.kind))return;
      ++check;
      const signature=trialSignature(task);
      const a=entry.attempts[j+(i?1:0)];
      if(task.objectiveId&&i>=reset){
        recent.delete(task.objectiveId);
        if(!task.teaching&&!a.ungraded&&!sourceIssue(task)&&!path.lessons[i].mock&&
           !questions.has(signature)&&task.kind!=='practice')
          recent.set(task.objectiveId,trialOutcome(task,a,['plain'],false));
      }
      if(task.teaching&&i>=reset){
        const seen=a.teaching?.seen||[];
        const outcome=trialOutcome(task,a,seen,questions.has(signature));
        const event={lesson:i+1,check,...teachingContext(task),method:seen[0]||null,outcome};
        if(outcome!=='ungraded'&&!a.teaching?.textOnly&&seen.length===1&&seen[0]==='visual'&&visualFormat(task))
          event.visualFormat=visualFormat(task);
        if(a.teaching?.feedback&&outcome!=='ungraded')event.feedback=a.teaching.feedback;
        events.push(event);
      }
      questions.add(signature);
    });
  });
  if(teachingTasks().some(visualOption))linkTeachingDelays(events);
  return {events,recent};
}
function teachingHistory(){return teachingEvidence().events}
function comparable(task,event){
  return Object.entries(teachingContext(task)).every(([key,value])=>event[key]===value);
}
function recommendTeaching(task,stepNumber,history,recent=null){
  const {objectiveId,kind,teaching}=task;
  if(!history){
    const evidence=teachingEvidence();
    history=evidence.events;
    recent=evidence.recent.get(objectiveId);
  }
  const counts=new Map(teaching.options.map(({method})=>[method,{method,independent:0,attempts:0}]));
  const exposures=new Map([...counts.keys()].map(method=>[method,0]));
  const matching=[];
  let last=null,scored=null;
  for(const event of history){
    if(event.outcome==='ungraded'||!counts.has(event.method)||!comparable(task,event))continue;
    if(!matchesFormat(task,event))continue;
    matching.push(event);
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
  function plan(method,reason){
    const result={objectiveId,level:teaching.level,kind,stepNumber,method,reason,stats};
    if(visualOption(task)){
      result.visualTrial=visualTrial(visualFormat(task),matching,stats);
      Object.assign(result,chooseVisual(result.visualTrial,method,reason,recent,last,stats,exposures));
    }
    return result;
  }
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
    baseline:'Start with this explanation. Your answer to a new question gives us a starting point for comparison.',
    'visual-test':'Try the visual on a comparable task. A new question will help us see how well the idea carries over.',
    'visual-gap':'A recent check on this skill was difficult or uncertain. Try seeing the relationship before solving a new case.',
    'visual-behind':'You’ve solved more of the comparable tasks on your first try with this approach than with the visual. Let’s try a new example.',
    'visual-rethink':'A check after the visual was difficult or uncertain. Let’s try another explanation and check again.',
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
const visualNames={diagram:'Interactive diagram',graph:'Interactive graph',timeline:'Interactive timeline',scenario:'Cause & effect',map:'Interactive map'};
function teachingLabel(method,format){
  return method==='visual'&&format?visualNames[format]:methodNames[method];
}
function scopeKey(task){
  return JSON.stringify({...teachingContext(task),format:visualFormat(task)});
}
function trialSummary(parent,trial){
  const {pattern,visual,alternative,lastPair,format}=trial;
  const title=visualNames[format],other=methodNames[alternative.method];
  const note=add(parent,'div','visual-findings');
  const message={
    early:'We need at least two comparable first attempts with each approach to see a pattern.',
    ahead:'So far, more of your first attempts were correct after the visual.',
    behind:'So far, more of your first attempts were correct after the other explanation.',
    similar:'There is no clear difference between the two approaches so far.'
  };
  add(note,'strong','',message[pattern]);
  const count=stat=>stat.attempts?stat.independent+' of '+stat.attempts:'no checks yet';
  add(note,'p','sub','Correct on the first try · '+title+' '+count(visual)+'. '+other+' '+count(alternative)+'.');
  if(lastPair){
    const label=outcome=>outcome==='independent'?'correct':'missed';
    add(note,'p','sub','First attempts on different tasks · '+other+' in lesson '+lastPair.beforeLesson+
      ' ('+label(lastPair.before)+'), then '+title.toLowerCase()+' in lesson '+lastPair.afterLesson+' ('+label(lastPair.after)+').');
  }
  if(visual.delayed.attempts||alternative.delayed.attempts){
    add(note,'p','sub','Fresh recall after at least a day · '+title+' '+count(visual.delayed)+
      '. '+other+' '+count(alternative.delayed)+'. Timing and other practice can affect recall.');
  }else add(note,'p','sub','No eligible delayed checks yet. A correct answer today doesn’t tell us what will stick.');
}
function openingNeed(task){
  // Use an already answered warm-up to guide today's choice. It becomes
  // historical evidence only when the whole session is complete.
  const entry=log()[current],key=task.objectiveId;
  if(entry.recallOpening?.objectiveId===key){
    return retentionOutcome(recallTask(entry.recallOpening),entry.attempts[0]);
  }
  if(entry.mapOpening?.quickCheck&&entry.mapOpening.objectiveId===key){
    return retentionOutcome(mapGoals.get(key).quickCheck,entry.attempts[0]);
  }
  let status;
  entry.diagnostic?.attempts.forEach((a,j)=>{
    const probe=path.lessons[current].diagnostic.probes[j];
    if(probe.objectiveId===key)status=retentionOutcome(probe,a,true);
  });
  return status;
}
function explainBeforeCheck(panel,task,a,index){
  const step=index+1-(current?1:0);
  const need=visualOption(task)&&openingNeed(task);
  const plan=['miss','supported','uncertain'].includes(need)?
    recommendTeaching(task,step,teachingHistory(),need):recommendTeaching(task,step);
  const format=visualFormat(task);
  const {minutes,options}=task.teaching,seen=a.teaching?.seen||[];
  const chosen=options.find(o=>o.method===seen[seen.length-1]);
  const goal=mapGoals.get(task.objectiveId);
  add(panel,'h1','teach-title',chosen?chosen.title:goal.label);
  add(panel,'p','sub',minutes+' min for an explanation · '+(task.minutes-minutes)+' min to try a fresh task');
  const actions=add(panel,'div','actions teach-actions');
  function show(method){
    a.teaching={...a.teaching,seen:[...seen,method],done:false};
    lesson(index);
  }
  function proceed(){
    a.teaching={...a.teaching,seen,done:true};
    lesson(index);
  }
  if(chosen){
    add(panel,'div','teach-heading',teachingLabel(chosen.method,format));
    add(panel,'p','lead',chosen.explanation);
    if(chosen.sections)readingSections(add(panel,'div','topic-body'),chosen.sections);
    if(chosen.visual){
      const host=add(panel,'div','teach-visual');
      if(typeof renderVisual==='function')renderVisual(host,chosen.visual,1,1);
      const available=!!host.querySelector('.visual-study,.explorer');
      if(!available&&!a.teaching.textOnly){
        a.teaching.textOnly=true;
        save();
      }
      const text=details(host,'Read the example in words');
      add(text,'p','',chosen.example);
      if(!available)text.open=true;
    }else add(panel,chosen.method==='visual'?'pre':'div','teach-example',chosen.example);
    if(seen.length>1)add(panel,'p','sub','You used more than one explanation. Your answer will still count toward the skill, but this trial stays out of the comparison.');
    button(actions,'Try it on my own  →',proceed);
    const others=options.filter(o=>!seen.includes(o.method));
    if(others.length){
      const extra=details(panel,'Need another explanation?');
      add(extra,'p','sub','Use the same time allowance. Trying a second approach leaves this task out of the comparison.');
      const list=add(extra,'div','actions');
      for(const item of others)button(list,teachingLabel(item.method,format),()=>show(item.method),'btn alt');
    }
  }else{
    const box=add(panel,'div','teach-recommend');
    add(box,'div','label','Suggested approach');
    add(box,'h2','',teachingLabel(plan.method,format));
    add(box,'p','sub',teachingReason(plan));
    if(format&&plan.method==='visual')add(box,'p','',visualOption(task).purpose);
    button(add(box,'div','actions'),'Show me  →',()=>show(plan.method));
    add(panel,'p','sub','Or pick another way to practice this skill.');
    for(const {method} of options)if(method!==plan.method)
      button(actions,teachingLabel(method,format),()=>show(method),'btn alt');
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
  const note=make('div','teach-preview');
  parent.insertBefore(note,parent.querySelector('.teach-result'));
  add(note,'strong','','Suggested approach · '+teachingLabel(plan.method,plan.visualTrial?.format));
  const exploring=parent.closest('.report')&&plan.reason==='explore';
  add(note,'p','sub',exploring?'Try this explanation on the next task. You can switch before you answer.':teachingReason(plan));
}
function teachingResult(parent,i){
  if(!resolvedSteps(i).some(task=>task.teaching))return;
  const event=teachingHistory().find(row=>row.lesson===i+1);
  if(!event)return;
  const index=resolvedSteps(i).findIndex(s=>s.teaching)+(i?1:0);
  const record=log()[i].attempts[index].teaching;
  const box=add(parent,'section','teach-result');
  const title=event.outcome==='mixed'?'Multiple approaches':teachingLabel(event.method,event.visualFormat)||'No explanation';
  add(box,'strong','',title+' · '+trialLabels[event.outcome]);
  if(!['miss','independent'].includes(event.outcome))add(box,'p','sub','This result stays out of the first-try comparison.');
  if(event.visualFormat&&event.kind!=='practice'){
    const task=resolvedSteps(i).find(s=>s.teaching);
    const trial=recommendTeaching(task,1,teachingHistory()).visualTrial;
    const comparison=details(box,'Compare with other explanations');
    trialSummary(comparison,trial);
    add(comparison,'p','sub','This is an observation about your practice. It cannot establish what caused a change.');
  }
  if(record?.seen.length===1&&event.outcome!=='ungraded'){
    add(box,'p','sub','Did this explanation help? Optional. Your score stays the same.');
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
    const key=scopeKey(task);
    if(!scopes.has(key))scopes.set(key,{task,methods:new Set()});
    for(const {method} of task.teaching.options)scopes.get(key).methods.add(method);
  }
  const section=details(parent,'Teaching approaches');
  section.className='teaching-progress';
  add(section,'p','sub','Compare first attempts on fresh tasks with the same skill, level, format and time. These results can guide practice. They don’t prove what caused a change.');
  let pick;
  if(scopes.size>1){
    const label=add(section,'label','','Compare practice for');
    pick=add(label,'select','teach-pref');
    for(const [key,{task}] of scopes){
      const ctx=teachingContext(task);
      const format={answer:'Short answer',choice:'Choice',practice:'Performance'}[ctx.kind];
      add(pick,'option','',[mapGoals.get(ctx.objectiveId).label,ctx.level,format,visualNames[visualFormat(task)],
        ctx.teachingMinutes+' + '+(ctx.minutes-ctx.teachingMinutes)+' min'].filter(Boolean).join(' · ')).value=key;
    }
    if(next)pick.value=scopeKey(path.lessons[nextIndex()].steps[next.stepNumber-1]);
  }
  const body=add(section,'div');
  function draw(){
    body.replaceChildren();
    const {task,methods}=pick?scopes.get(pick.value):scopes.values().next().value;
    const format=visualFormat(task);
    const trials=events.filter(e=>comparable(task,e)&&(matchesFormat(task,e)||['mixed','fallback','ungraded'].includes(e.outcome)));
    const planned=next&&scopeKey(task)===scopeKey(path.lessons[nextIndex()].steps[next.stepNumber-1]);
    if(!pick)add(body,'h3','',mapGoals.get(task.objectiveId).label);
    if(planned)teachingPreview(body);
    if(task.kind==='practice')add(body,'p','sub','Use your feedback to choose the next rehearsal. Self-checks stay separate from independent results.');
    else if(!format){
      const scores=Array.from(methods,method=>({method,
        scored:trials.filter(e=>e.method===method&&['independent','miss'].includes(e.outcome))
      })).filter(item=>item.scored.length);
      if(scores.length)add(body,'div','label','Correct on the first try without help');
      for(const {method,scored} of scores){
        const success=scored.filter(e=>e.outcome==='independent').length;
        const line=add(body,'div','teach-stat');
        add(line,'strong','',teachingLabel(method,format));
        if(scores.length>1){
          const track=add(line,'div','teach-track');
          track.setAttribute('aria-hidden','true');
          add(track,'span').style.width=(100*success/scored.length)+'%';
        }
        add(line,'span','',success+' of '+scored.length);
      }
    }
    if(format&&task.kind!=='practice'&&trials.length){
      trialSummary(body,recommendTeaching(task,1,events).visualTrial);
    }
    if(trials.length){
      const detailsBox=details(body,'Inspect '+trials.length+(trials.length===1?' attempt':' attempts'));
      for(const row of trials.slice().reverse()){
        const item=add(detailsBox,'div','record-item');
        const i=row.lesson-1,steps=resolvedSteps(i),j=steps.findIndex(s=>s.teaching);
        const task=steps[j],attempt=log()[i].attempts[j+(i?1:0)];
        const label=attempt.teaching?.seen.map(key=>teachingLabel(key,visualFormat(task))).join(' + ')||'No explanation';
        add(item,'strong','','Lesson '+row.lesson+' · '+label);
        if(row.outcome!=='ungraded'){
          add(item,'p','',task.title);
          if(attempt.tries.length){
            const first=attempt.tries[0],response=task.kind==='choice'?task.choices[first]:first;
            add(item,'p','sub','First answer · '+response);
          }
        }
        if(row.delayed)add(item,'p','sub','Fresh recall in lesson '+row.delayed.lesson+' after '+
          retentionDays(row.delayed.gapDays)+' · '+trialLabels[row.delayed.outcome]);
        const reaction={helpful:'Marked helpful',change:'Requested a change'}[row.feedback];
        add(item,'p','sub',[trialLabels[row.outcome],reaction].filter(Boolean).join(' · '));
      }
    }else add(body,'p','sub','Finish a lesson to see which attempts count.');
  }
  if(pick)pick.onchange=draw;
  draw();
}
