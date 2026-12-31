// Personalization belongs to the selected path. Rebuild the evidence from real
// checks, never from claims a tutor or learner typed into a free-text field.
const profileFields=['goal','project','experience','preferences'];
const approaches={
  trace:['Walk through the steps','Work through the example one step at a time. Point out the first decision that could change the outcome.'],
  compare:['Compare two approaches','Change one detail in this example. Compare your original approach with the alternative and explain what changes.'],
  demonstrate:['Show it on a fresh example','Make a new example of the same task and try it without a cue. Capture one detail someone else could check.']
};
const decisions=()=>sessionState().personalization?.decisions||[];
function retiredReview(number){
  return number<=(sessionState().personalization?.clearedThrough||0)||
    decisions().some(d=>d.lesson===number&&d.status!=='confirmed');
}
function lessonChecks(i){
  const items=[],entry=log()[i];
  if(!entry?.finished)return items;
  resolvedSteps(i).forEach((task,j)=>{
    if(!['answer','choice','practice'].includes(task.kind))return;
    const a=entry.attempts[j+(i?1:0)];
    const eligible=!a.ungraded&&!sourceIssue(task)&&(task.kind==='practice'?a.ok:a.tries.length>0);
    items.push({lesson:i+1,check:items.length+1,task,a,eligible});
  });
  if(entry.mapOpening?.quickCheck||entry.recallOpening){
    const objectiveId=(entry.mapOpening||entry.recallOpening).objectiveId;
    const task=entry.recallOpening?recallTask(entry.recallOpening):{...mapGoals.get(objectiveId).quickCheck,objectiveId};
    const a=entry.attempts[0];
    const eligible=!a.skipped&&(task.kind==='practice'?a.ok:a.tries.length>0);
    items.push({lesson:i+1,check:items.length+1,task,a,eligible,opening:true});
  }
  return items;
}
function localSuggestion(task,a){
  if(task.kind==='practice')return 'A fresh demonstration could help check your self-assessment.';
  if(a.shown||a.hint)return 'It may help to try a similar task without the cue.';
  if(a.tries.length>1||!a.ok)return 'It may help to compare your first approach with another one.';
  if(['guessing','unsure'].includes(a.confidence))return 'A fresh example could help check your reasoning.';
  return 'You may be ready to try a variation.';
}
function profileRows(){
  const rows=[];
  const choices=new Map(decisions().map(d=>[d.lesson+'-'+d.check,d]));
  for(let i=sessionState().personalization?.clearedThrough||0;i<countDone();i++){
    const unit=path.lessons[i],checks=lessonChecks(i);
    const review=unit.tutor?.correction?currentCoach(i):unit.tutor;
    const last=new Map();
    for(const row of checks)if(!row.opening||!last.has(row.task.objectiveId))last.set(row.task.objectiveId,row.check);
    for(const item of checks){
      if(!item.eligible)continue;
      const {lesson,check,task,a}=item;
      const choice=choices.get(lesson+'-'+check),key=task.objectiveId;
      if(['removed','dismissed'].includes(choice?.status))continue;
      const obs={lesson,check,task:task.title,date:log()[i].finished,status:choice?.status||'tentative'};
      if(key)obs.objectiveId=key;
      if(item.opening)obs.kind='opening';
      const skill=key&&last.get(key)===check&&review?.skills?.find(s=>s.objectiveId===key);
      const authored=skill&&(obs.status!=='confirmed'||['tutor','evidence'].includes(choice.origin));
      let origin='offline';
      if(obs.status==='corrected'){
        obs.text=choice.text.trim();
        if(choice.approach)obs.approach=choice.approach;
      }else if(authored){
        const focus=(review.skills.length===1||review.adaptation?.objectiveId===key)&&review.focus;
        const specific=choice?.origin==='evidence'||retiredReview(lesson);
        obs.interpretation=specific?skill.evidence:focus||skill.evidence;
        if(choice?.origin==='tutor'&&focus&&focus!==obs.interpretation)obs.status='tentative';
        origin=specific?'evidence':'tutor';
      }else{
        obs.interpretation=localSuggestion(task,a);
        if(obs.status==='confirmed'&&choice.origin&&choice.origin!=='offline')obs.status='tentative';
      }
      rows.push({...item,obs,origin});
    }
  }
  return rows;
}
function profileData(){
  const stated={};
  for(const key of profileFields){
    const value=sessionState().profile?.[key]?.trim();
    if(value)stated[key]=value;
  }
  const data={version:1,stated,observations:profileRows().map(row=>row.obs)};
  if(sessionState().teachingPreferences)data.teachingPreferences=sessionState().teachingPreferences;
  return data;
}
function pendingDecision(i){
  if(log()[i])return null;
  return decisions().slice().reverse().find(d=>d.targetLesson===i+1&&
    lessonChecks(d.lesson-1)[d.check-1]?.eligible);
}
function practicePrompt(task,approach){
  return task.title+' · '+approaches[approach][1];
}
function adjustedOpening(i){
  const d=log()[i]?log()[i].profileOpening:pendingDecision(i);
  if(!d)return null;
  const item=lessonChecks(d.lesson-1)[d.check-1];
  if(!item?.eligible)return null;
  const task=item.task;
  const dismissed=d.status==='dismissed';
  const method=d.approach||'trace';
  const title=dismissed?'Try a fresh check':approaches[method][0];
  const prompt=dismissed?task.title+' · Try this task again without a cue. Explain your first decision and what you would check.':
    practicePrompt(task,method);
  return {kind:'opening',target:task.objectiveId,label:'Practice',title,minutes:path.lessons[i].openingMinutes,
    reason:dismissed?'You dismissed a suggestion. This check leaves the cause open.':
      'You corrected the suggestion for lesson '+d.lesson+'. This check uses the practice you chose.',
    prompt,example:task,personalized:true};
}
function correctionTarget(coach){
  const c=coach?.correction;
  return c?lessonChecks(c.lesson-1)[c.check-1]?.task.objectiveId:undefined;
}
function neutralOpening(i){
  if(!i)return false;
  if(log()[i])return !!log()[i].neutralOpening;
  const coach=path.lessons[i-1].tutor;
  return !!coach?.adapted&&(!currentCoach(i-1)||(!!coach.prerequisite&&!plannedGap(i)));
}

// Match tutor_review.latest_checks: later work on a skill supersedes the probe.
function reviewNeedsSourceCheck(i){
  const coach=path.lessons[i]?.tutor,entry=log()[i];
  if(!course.claims||!coach||!entry?.finished)return false;
  if(Array.isArray(coach.answerReviews)&&coach.answerReviews.length){
    const checks=lessonChecks(i);
    if(coach.answerReviews.some(row=>!checks[row?.check-1]?.eligible))return true;
  }
  if(!coach.skills)return false;
  const blocked=new Map();
  entry.diagnostic?.attempts.forEach((a,j)=>{
    const task=path.lessons[i].diagnostic.probes[j];
    blocked.set(task.objectiveId,sourceIssue(task));
  });
  if(entry.mapOpening?.quickCheck)blocked.set(entry.mapOpening.objectiveId,false);
  if(entry.recallOpening&&!entry.attempts[0].skipped)blocked.set(entry.recallOpening.objectiveId,false);
  resolvedSteps(i).forEach((task,j)=>{
    if(task.objectiveId)blocked.set(task.objectiveId,sourceIssue(task)||entry.attempts[j+(i?1:0)].ungraded);
  });
  return coach.skills.some(skill=>skill.status!=='unknown'&&blocked.get(skill.objectiveId));
}

// The review remains in the historical workbook. Do not use a superseded
// suggestion as current advice after a correction or a reset.
function currentCoach(i){
  const coach=path.lessons[i]?.tutor;
  if(!coach||reviewNeedsSourceCheck(i))return null;
  const c=coach.correction;
  if(c){
    return decisions().some(d=>d.lesson===c.lesson&&d.check===c.check&&
      d.reviewedIn===i+1&&['corrected','dismissed'].includes(d.status)&&
      lessonChecks(d.lesson-1)[d.check-1]?.eligible)?coach:null;
  }
  return retiredReview(i+1)?null:coach;
}
function applyDecision(item,status,extra={}){
  const state=sessionState();
  const changed=state.personalization??={version:1,clearedThrough:0,decisions:[]};
  const {lesson,check}=item;
  const target=log().findIndex(row=>!row);
  const previous=target>0&&(target===nextIndex()||pendingDecision(target))?stepsFor(target)[0].prompt:'';
  changed.decisions=changed.decisions.filter(d=>d.lesson!==lesson||d.check!==check);
  const decision={lesson,check,status,...extra};
  if(status==='corrected'||status==='dismissed'){
    if(target>=0)decision.targetLesson=target+1;
  }
  if(status!=='undo')changed.decisions.push(decision);
  const message={confirmed:'Confirmed for your tutor.',corrected:'Correction saved in this path.',
    removed:'Observation removed. Your attempt is still on record.',dismissed:'Suggestion dismissed.',
    undo:'Your decision has been undone.'}[status];
  profilePage(message,lesson+'-'+check,previous);
}
function openProfileButton(parent){
  button(parent,'Learner profile',()=>profilePage(),'btn alt');
}
function profileIntro(parent){
  const box=add(parent,'div','profile-brief');
  const text=add(box,'div');
  add(text,'strong','','Your learner profile');
  add(text,'p','sub','Check the evidence and tell the tutor what to change.');
  const controls=add(box,'div','profile-row');
  openProfileButton(controls);
  memoryButton(controls);
}
function evidenceCard(parent,item){
  const {lesson,check,a,task,obs}=item;
  const key=lesson+'-'+check;
  const card=add(parent,'article','profile-note');
  card.id='check-'+key;
  const header=add(card,'div','profile-row');
  const stamp=new Date(obs.date);
  const date=Number.isNaN(stamp.getTime())?'':stamp.toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric'});
  add(header,'div','label',['Lesson '+pad(lesson),item.opening?'Prerequisite check':'Check '+check,date].filter(Boolean).join(' · '));
  add(header,'span','profile-tag '+obs.status,{tentative:'Tentative',corrected:'Corrected',confirmed:'Confirmed'}[obs.status]);
  add(card,'h3','',task.title);
  const goal=course.objectives?.find(o=>o.id===task.objectiveId);
  if(goal)add(card,'p','sub',goal.area+' · '+goal.label);
  const observed=task.kind==='practice'?'Self-check':a.shown?'Solution viewed':
    a.hint?'Hint used':a.tries.length>1?'Retried':a.ok?'First try correct':'First try missed';
  const proof=details(card,observed+' · See your work');
  const route=log()[lesson-1].diagnostic?.route;
  if(route)add(proof,'p','sub','Starting route · '+({guided:'Guided example',practice:'Focused practice',challenge:'New challenge'}[route]||route));
  add(proof,'p','',task.prompt);
  if(task.code)add(proof,'pre','',task.code);
  if(a.confidence)add(proof,'p','sub','Before feedback · '+a.confidence);
  if(task.kind==='practice'){
    add(proof,'p','sub','Self-check · This records your report of the performance.');
    if(a.response)add(proof,'p','output',a.response);
    task.criteria.forEach((c,i)=>add(proof,'p','sub',(a.criteria[i]?'✓ ':'Revisit · ')+c));
  }else{
    add(proof,'p','output','Attempts · '+a.tries.map(x=>task.kind==='choice'?task.choices[x]:x).join(' → '));
    const outcome=firstOutcome(task,a);
    add(proof,'p','sub',{miss:'First try missed',supported:'With help',independent:'First try correct'}[outcome]);
  }
  if(a.hint)add(proof,'p','sub',Number.isInteger(a.hintAfter)?'Hint used after '+a.hintAfter+' attempts':'Hint used');
  if(a.shown)add(proof,'p','sub','Solution viewed');
  const note=add(card,'div','profile-idea '+obs.status);
  add(note,'strong','',obs.status==='corrected'?'Your correction':obs.status==='confirmed'?'You confirmed':item.origin!=='offline'?'Tutor’s interpretation':'Practice suggestion');
  add(note,'p','output',obs.text||obs.interpretation);
  if(obs.approach)add(note,'p','sub',approaches[obs.approach][0]);
  const buttons=add(card,'div','actions');
  if(obs.status==='tentative')button(buttons,'Confirm',()=>applyDecision(item,'confirmed',{origin:item.origin}),'btn alt');
  const toggle=button(buttons,obs.status==='corrected'?'Edit correction':'Correct',()=>showEdit(true));
  if(obs.status!=='corrected')button(buttons,'Dismiss',()=>applyDecision(item,'dismissed'),'plain');
  if(obs.status!=='tentative')button(buttons,'Undo',()=>applyDecision(item,'undo'),'plain');
  button(buttons,'Remove',()=>{
    if(window.confirm('Remove this observation from your profile? The original work and any earlier reviews will remain in the workbook.'))applyDecision(item,'removed');
  },'plain');
  const edit=add(card,'div','profile-edit');
  edit.id='edit-'+key;edit.hidden=true;
  toggle.setAttribute('aria-expanded','false');toggle.setAttribute('aria-controls',edit.id);
  function showEdit(open){
    toggle.setAttribute('aria-expanded',String(open));edit.hidden=!open;
    if(open)input.focus();else toggle.focus();
  }
  const prompt=add(edit,'label','','What should the tutor understand instead?');
  const input=add(prompt,'textarea','personal');
  input.value=obs.text||'';input.required=true;input.maxLength=1200;input.rows=3;
  input.placeholder='What happened, and what would you like to try?';
  input.oninput=()=>input.setCustomValidity('');
  const label=add(edit,'label','','How would you like to practice?');
  const method=add(label,'select');
  for(const [key,value] of Object.entries(approaches))add(method,'option','',value[0]).value=key;
  method.value=obs.approach||(task.kind==='practice'?'demonstrate':'trace');
  const target=log().findIndex(r=>!r);
  if(target<0){
    add(edit,'p','sub','All sessions have started. Only your profile will change.');
  }else{
    const preview=add(edit,'div','correction-preview');
    add(preview,'div','label','Preview   /   Lesson '+(target+1)+' · '+duration(path.lessons[target].openingMinutes));
    const prompt=add(preview,'p','prompt');
    prompt.setAttribute('role','status');
    const show=()=>{prompt.textContent=practicePrompt(task,method.value)};
    method.onchange=show;
    show();
    add(edit,'p','sub','Your choice changes the warm-up when you save. If you request a review, the tutor can use your note. Started lessons stay intact.');
  }
  const actions=add(edit,'div','actions');
  button(actions,'Save correction',()=>{
    if(!input.value.trim()){input.setCustomValidity('Tell the tutor what to change.');input.reportValidity();return}
    applyDecision(item,'corrected',{text:input.value.trim(),approach:method.value});
  });
  button(actions,'Cancel',()=>showEdit(false),'plain');
}
function profilePage(message='',key='',previous=''){
  screen('history');page='profile';save();
  const heading=add(view,'div','record-heading profile-heading');
  const name=add(heading,'div');
  add(name,'div','label','Progress   /   '+path.name);
  add(name,'h1','','Your learner profile');
  showBookplate(heading);
  const head=add(view,'div','profile-row profile-nav');
  add(head,'p','sub','Changes guide this path. Your past answers and scores stay the same.');
  const links=add(head,'div','profile-row');
  button(links,'Edit my details',()=>{
    const fields=side.querySelector('details.profile');
    fields.open=true;
    fields.querySelector('textarea').focus({preventScroll:true});
    fields.scrollIntoView({block:'start'});
  },'plain');
  button(links,'Back to progress',historyPage,'plain');
  if(message){
    const note=add(view,'p','feedback',message);
    note.setAttribute('role','status');
  }
  const grid=add(view,'div','profile-layout');
  const main=add(grid,'section');
  const side=add(grid,'aside');
  learnerProfile(side,true);
  const memory=add(side,'div','profile-controls');
  add(memory,'p','sub',memoryItems().length?'Imported items for this path · '+memoryItems().length:
    'Course memory is optional. Bring selected items here or take a few with you.');
  memoryButton(add(memory,'div','actions'));
  const controls=add(side,'details','profile-controls');
  add(controls,'summary','','Export or reset');
  add(controls,'p','sub','This profile can include your words and tutor comments. It excludes raw attempts and imported items. For another course, use Course memory.');
  const preview=add(controls,'pre');
  const update=()=>{preview.textContent=JSON.stringify(profileData(),null,2)};
  controls.ontoggle=update;
  side.addEventListener('input',()=>{if(controls.open)update()});
  const manage=add(controls,'div','actions');
  button(manage,'Export profile',()=>{
    update();download(course.id+'-profile.private.json',preview.textContent);
  },'btn alt');
  button(manage,'Reset profile',()=>{
    if(!window.confirm('Clear your stated details, imported memory, teaching preferences, comparison results, corrections and observations for this path? Step feedback will stay in the workbook with sharing off. Previous work, lesson text, historical feedback and earlier backups will remain.'))return;
    delete sessionState().memory;
    sessionState().profile={};
    delete sessionState().teachingPreferences;
    for(const row of log())for(const attempt of row?.attempts||[]){
      if(attempt.teaching)delete attempt.teaching.feedback;
      if(attempt.lessonFeedback)attempt.lessonFeedback.share=false;
    }
    sessionState().personalization={version:1,clearedThrough:countDone(),decisions:[]};
    profilePage('Profile reset. New observations will begin with your next completed lesson.');
  },'plain');
  const i=log().findIndex(r=>!r);
  if(i>0&&(i===nextIndex()||pendingDecision(i))){
    const task=stepsFor(i)[0];
    const upcoming=add(main,'div','profile-next');
    add(upcoming,'div','label','Lesson '+pad(i+1)+'   /   '+task.minutes+' min opening · '+allMinutes(i)+' min total');
    add(upcoming,'h3','',task.title);
    add(upcoming,'p','',task.prompt);
    if(task.reason)add(upcoming,'p','sub',task.planNote||task.reason);
    if(previous&&previous!==task.prompt)add(details(upcoming,'Compare with the previous opening'),'p','',previous);
    if(task.personalized&&decisions().filter(d=>d.targetLesson===i+1).length>1)
      add(upcoming,'p','sub','The most recent adjustment sets the opening. Other corrections remain available to your tutor.');
    if(i!==nextIndex())add(upcoming,'p','sub','Your current lesson is already underway and will stay as it is.');
    else button(add(upcoming,'div','actions'),nextLabel(),openNext);
  }else if(i>0){
    add(main,'p','sub','Your current lesson is underway. Finish it to see the next opening. Corrections can still guide lesson '+(i+1)+'.');
  }
  add(main,'h2','','Notes on your work');
  const rows=profileRows().reverse();
  if(!rows.length)add(main,'p','sub','No active observations. Finish a check to get a practice suggestion.');
  if(rows.length>1){
    const label=add(main,'label','profile-pick','Inspect a check');
    const pick=add(label,'select');
    rows.forEach(r=>add(pick,'option','','Lesson '+r.lesson+' · '+r.task.title+' · '+r.obs.status).value=r.lesson+'-'+r.check);
    if(rows.some(r=>r.lesson+'-'+r.check===key))pick.value=key;
    const slot=add(main,'div');
    pick.onchange=()=>{slot.replaceChildren();evidenceCard(slot,rows[pick.selectedIndex])};
    pick.onchange();
  }else if(rows.length)evidenceCard(main,rows[0]);
  const dismissed=decisions().filter(d=>d.status==='dismissed');
  if(dismissed.length){
    const list=details(main,'Dismissed suggestions · '+dismissed.length);
    for(const d of dismissed){
      const row=add(list,'div','profile-row');
      add(row,'p','sub','Lesson '+d.lesson+' · Check '+d.check);
      button(row,'Restore',()=>applyDecision(d,'undo'),'plain');
    }
  }
  focusTitle();
}
