// A mock reuses the ordinary attempts array. Drafts do not count as tries.
// The preparation screen, optional earlier warm-up and reflection are untimed.
function mockMinutes(unit){
  return unit.steps.slice(0,-1).reduce((n,task)=>n+task.minutes,0);
}
function mockEnd(unit,m){
  return m.timed?m.startedAt+mockMinutes(unit)*60000:Infinity;
}
function mockTime(seconds){
  return pad(Math.floor(seconds/60))+':'+pad(seconds%60);
}
function mockValue(task,a){
  if(task.kind==='choice')return a.selection<0?null:a.selection;
  const value=task.kind==='practice'?a.response:a.input;
  return value?.trim()?value:null;
}
function mockQuestions(unit,entry){
  const offset=unit.openingMinutes?1:0;
  return unit.steps.slice(0,-1).map((task,j)=>({task,a:entry.attempts[offset+j],index:offset+j}));
}
function validMock(unit,entry){
  const m=entry.mock,offset=unit.openingMinutes?1:0,last=entry.attempts.length-1;
  if(!unit.mock)return !Object.hasOwn(entry,'mock');
  if(!Object.hasOwn(entry,'mock')){
    if(entry.finished||entry.unlocked>offset)return false;
  }else{
    if(!memoryFields(m,['startedAt','submittedAt','timed','reviewed'])||
       typeof m.timed!=='boolean'||typeof m.reviewed!=='boolean'||
       !Number.isSafeInteger(m.startedAt)||m.startedAt<=0||
       (m.submittedAt!==null&&(!Number.isSafeInteger(m.submittedAt)||
        m.submittedAt<m.startedAt||m.submittedAt>mockEnd(unit,m)))||
       (m.reviewed?(m.submittedAt===null||entry.step!==last):
        (entry.finished||entry.step<offset||entry.unlocked>=last)))return false;
  }
  return mockQuestions(unit,entry).every(({task,a})=>{
    if(a.hint!==false||a.shown!==false||a.message||
       ['hintAfter','warmup','ungraded','discussion','skipped','beforeCriteria'].some(k=>Object.hasOwn(a,k))||
       typeof a.ok!=='boolean'||typeof a.input!=='string'||
       !Number.isInteger(a.selection)||a.selection< -1||
       (task.kind==='choice'?a.selection>=task.choices.length:a.selection!==-1)||
       (a.response!==undefined&&typeof a.response!=='string'))return false;
    const value=mockValue(task,a);
    if(!m||m.submittedAt===null||value===null)
      return (m||value===null)&&!a.tries.length&&!a.ok&&!a.criteria.length;
    if(task.kind==='practice')return a.ok===m.reviewed&&!a.tries.length&&
      a.criteria.length===task.criteria.length&&a.criteria.every(v=>typeof v==='boolean');
    return !a.criteria.length&&a.tries.length===1&&a.tries[0]===value&&
      a.ok===matchesAnswer(task,String(value));
  });
}
function submitMock(unit,entry,now){
  const m=entry.mock;
  if(m.submittedAt!==null)return;
  m.submittedAt=Math.max(m.startedAt,Math.min(now,mockEnd(unit,m)));
  for(const {task,a} of mockQuestions(unit,entry)){
    if(task.kind==='answer')a.input=submittedAnswer(task,a.input);
    const value=mockValue(task,a);
    if(value===null)continue;
    if(task.kind==='practice')a.criteria=task.criteria.map(()=>false);
    else{
      a.tries=[value];
      a.ok=matchesAnswer(task,String(value));
    }
  }
  // Persist a timeout on first render once initial writes are enabled.
  if(hydrating)queueMicrotask(save);
  else save();
}
let mockTimer;
function mockSession(unit,entry){
  const root=add(view,'article','mock-session');
  root.id='mockSession';
  const m=entry.mock,questions=mockQuestions(unit,entry);
  const heading=unit.mock.kind==='interview'?'Mock interview':'Mock exam';
  if(!m){
    const intro=add(root,'div','mock-intro');
    add(intro,'div','label',heading+'   /   '+questions.length+' questions');
    add(intro,'h1','',titleAt(current));
    add(intro,'p','lead',unit.mock.brief);
    const timing=add(intro,'div','mock-timing');
    for(const [value,label] of [[mockMinutes(unit),'Answer questions'],[unit.steps.at(-1).minutes,'Review and reflect']]){
      const stat=add(timing,'div');
      add(stat,'strong','',duration(value));
      add(stat,'span','',label);
    }
    add(intro,'p','','Submit once to see feedback. You can move between questions and change answers before submitting.');
    add(intro,'p','sub','The timer keeps running if you leave. If you return after time runs out, the workbook submits your saved answers. Blank questions earn no credit.');
    const actions=add(intro,'div','actions');
    function start(timed){
      entry.mock={timed,startedAt:Date.now(),submittedAt:null,reviewed:false};
      lesson();
    }
    button(actions,'Start timed practice',()=>start(true));
    button(actions,'Practice without timer',()=>start(false),'btn alt');
  }else if(m.submittedAt!==null||Date.now()>=mockEnd(unit,m)){
    if(m.submittedAt===null)submitMock(unit,entry,Date.now());
    mockReview(root,entry,unit,questions);
  }else mockQuestion(root,entry,unit,questions,heading);
  focusTitle();
}
function mockQuestion(root,entry,unit,questions,heading){
  const m=entry.mock,deadline=mockEnd(unit,m);
  const pos=entry.step-(unit.openingMinutes?1:0),{task,a}=questions[pos];
  const follow=unit.mock.followUps?.includes(pos+1);
  const head=add(root,'div','mock-head');
  add(head,'span','label',heading+'   /   '+(pos+1)+' of '+questions.length);
  const clock=add(head,'span','mock-clock',m.timed?'':'Untimed');
  clock.setAttribute('role','timer');
  clock.setAttribute('aria-label',m.timed?'Time remaining':'Untimed');
  function tick(){
    if(!root.isConnected||m.submittedAt!==null)return false;
    if(!m.timed)return true;
    const left=Math.ceil((deadline-Date.now())/1000);
    if(left<=0){
      submitMock(unit,entry,deadline);
      lesson();
      return false;
    }
    clock.textContent=mockTime(left);
    clock.classList.toggle('last-minute',left<=60);
    return true;
  }
  const bar=add(root,'div','mock-track');
  questions.forEach(({task,a},j)=>add(bar,'span',j===pos?'current':mockValue(task,a)!==null?'answered':''));
  const body=add(root,'div','mock-task');
  if(follow)add(body,'div','label','Follow-up');
  add(body,'h1','',task.title);
  add(body,'p','sub mock-scenario',unit.mock.brief);
  if(follow){
    const prev=questions[pos-1],value=mockValue(prev.task,prev.a);
    if(value!==null)add(details(body,'Your previous answer'),'p','output',
      prev.task.kind==='choice'?prev.task.choices[value]:value);
  }
  const prompt=add(body,'p','lead',task.prompt);
  prompt.id='mockPrompt';
  if(task.code)add(body,'pre','',task.code);
  const form=add(body,'div','mock-input');
  const actions=add(body,'div','mock-actions');
  function change(fn){
    if(!tick())return;
    fn();
    save();
    if(actions.dataset.confirm)controls();
  }
  if(task.kind==='choice'){
    form.setAttribute('role','radiogroup');
    form.setAttribute('aria-labelledby',prompt.id);
    task.choices.forEach((text,j)=>{
      const label=add(form,'label','mock-choice');
      const radio=add(label,'input');
      radio.type='radio';radio.name='mockChoice';radio.checked=a.selection===j;
      radio.onchange=()=>change(()=>{a.selection=j});
      add(label,'span','',text);
    });
    button(form,'Clear choice',()=>change(()=>{
      a.selection=-1;
      form.querySelectorAll('input').forEach(r=>r.checked=false);
    }),'plain');
  }else{
    const spoken=task.kind==='practice',key=spoken?'response':'input';
    if(task.rehearsal)voicePractice?.offer(form,task.rehearsal,deadline);
    const label=add(form,'label','',task.rehearsal?'Written reply · required to submit this answer':spoken?'Your reply':task.field||'Your answer');
    const input=add(label,spoken?'textarea':'input');
    input.id='mockResponse';
    input.setAttribute('aria-describedby',prompt.id);
    if(spoken)input.rows=4;
    input.value=a[key]||'';
    input.autocomplete='off';
    input.oninput=()=>change(()=>{a[key]=input.value});
  }
  function go(n){
    if(!tick())return;
    const step=questions[n].index;
    entry.unlocked=Math.max(entry.unlocked,step);
    lesson(step);
  }
  function controls(){
    actions.replaceChildren();
    delete actions.dataset.confirm;
    if(pos)button(actions,'Previous question',()=>go(pos-1),'btn alt');
    if(pos+1<questions.length)button(actions,'Next question',()=>go(pos+1));
    else button(actions,'Submit attempt',confirmSubmission);
  }
  function confirmSubmission(){
    if(!tick())return;
    const count=questions.filter(({task,a})=>mockValue(task,a)!==null).length;
    actions.dataset.confirm='true';
    actions.replaceChildren();
    const note=add(actions,'p','',count+' of '+questions.length+' answered. '+
      (count<questions.length?'Blank questions will stay unanswered. ':'')+'Your answers will lock.');
    note.setAttribute('role','status');
    const back=button(actions,'Keep working',()=>{controls();actions.lastChild.focus()},'btn alt');
    button(actions,'Confirm submission',()=>{
      if(!tick())return;
      submitMock(unit,entry,Date.now());
      lesson();
    });
    back.focus();
  }
  controls();
  if(tick()&&m.timed)mockTimer=setInterval(tick,250);
}
// Only called for completed, currently gradeable questions in the Results record.
function mockCorrection(parent,task,a){
  const review=details(parent,'Review · '+task.title);
  review.className='review-miss';
  const note=add(review,'div','annotated');
  add(note,'p','',task.prompt);
  if(task.code)add(note,'pre','',task.code);
  if(task.kind==='practice'){
    add(note,'p','reference','What to include');
    const list=add(note,'ul');
    for(const criterion of task.criteria)add(list,'li','',criterion);
    return;
  }
  const choice=task.kind==='choice',value=mockValue(task,a);
  const explanation=choice?task.feedback[task.correct]:task.success;
  if(value!==null){
    add(add(note,'p','','Your answer · '),'bdi','',choice?task.choices[value]:value);
    const correction=choice?task.feedback[value]:task.retry;
    if(correction!==explanation)add(note,'p','sub',correction);
  }
  add(add(note,'p','reference','Answer · '),'bdi','',choice?task.choices[task.correct]:task.answers[0]);
  add(note,'p','',explanation);
}
function mockReview(root,entry,unit,questions){
  const m=entry.mock,body=add(root,'div','mock-debrief');
  const expired=m.submittedAt===mockEnd(unit,m);
  const answered=questions.filter(({task,a})=>mockValue(task,a)!==null);
  const graded=answered.filter(q=>q.task.kind!=='practice');
  const self=answered.length-graded.length;
  add(body,'div','label',(expired?'Time’s up':'Attempt submitted')+'   /   '+
    mockTime(Math.floor((m.submittedAt-m.startedAt)/1000))+' elapsed');
  add(body,'h1','','Review your answers');
  const labels=[answered.length+' of '+questions.length+' answered'];
  if(graded.length)labels.push(graded.filter(q=>q.a.ok).length+' of '+graded.length+' checked answers correct');
  if(self)labels.push(self+' to self-assess');
  add(body,'p','mock-summary',labels.join('  ·  '));
  if(self)add(body,'p','sub','Mark only the practice criteria your reply met. These are your own ratings.');
  for(const [n,{task,a}] of questions.entries()){
    const item=add(body,'section','mock-item');
    const value=mockValue(task,a),practical=task.kind==='practice',choice=task.kind==='choice';
    const status=value===null?'Unanswered':practical?'Self-check':a.ok?'Correct':'Revisit';
    add(item,'div','label','Question '+pad(n+1)+'   /   '+status);
    add(item,'h3','',task.title);
    add(item,'p','sub',task.prompt);
    if(task.code)add(item,'pre','',task.code);
    if(value!==null)add(item,'p','output',(choice?'You chose · ':'You wrote · ')+(choice?task.choices[value]:value));
    if(!practical){
      add(item,'p','',choice?task.feedback[value??task.correct]:
          value!==null&&!a.ok?task.retry:task.success);
      if(!a.ok)add(item,'p','mock-key','Answer · '+(choice?task.choices[task.correct]:task.answers[0]));
    }else{
      const list=add(item,'div','checklist');
      task.criteria.forEach((criterion,k)=>{
        if(value===null){add(list,'p','sub',criterion);return}
        const label=add(list,'label');
        const input=add(label,'input');
        input.type='checkbox';input.checked=a.criteria[k];
        label.append(document.createTextNode(criterion));
        input.onchange=()=>{a.criteria[k]=input.checked;save()};
      });
    }
  }
  const actions=add(body,'div','actions');
  button(actions,'Continue to reflection',()=>{
    for(const {task,a} of questions)if(task.kind==='practice')a.ok=mockValue(task,a)!==null;
    m.reviewed=true;
    entry.unlocked=entry.attempts.length-1;
    lesson(entry.unlocked);
  });
  add(actions,'span','sub',duration(unit.steps.at(-1).minutes)+' planned'+(self?' · ratings lock here':''));
}
