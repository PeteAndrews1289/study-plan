// All explanations and comparisons are authored with the course. The page never grades prose.
// These records describe the order of events in this copy, never independent mastery.
function hasCaseWork(a){
  return ['initialDecision','passReason','decisionLocked'].some(k=>Object.hasOwn(a,k));
}
function validCaseWork(unit,entry,index,offset,a){
  const route=entry.diagnostic?.route;
  const steps=route==='practice'||route==='challenge'?unit.diagnostic[route].steps:unit.steps;
  const task=steps[index-offset];
  if(!task?.caseUpdate)return !hasCaseWork(a);
  if((index>entry.unlocked||entry.diagnostic&&!route)&&(hasCaseWork(a)||a.hint||a.confidence))return false;
  if(unit.mock||a.tries.length||a.shown!==false||typeof a.ok!=='boolean')return false;
  if((entry.finished||index<entry.unlocked)&&!a.ok&&a.ungraded!==true)return false;
  const field=(s,n)=>typeof s==='string'&&s.length<=n&&!/[\uD800-\uDFFF]/u.test(s);
  if(a.initialDecision!==undefined&&!field(a.initialDecision,2000))return false;
  if(a.passReason!==undefined&&(a.initialDecision||!field(a.passReason,400)||!a.passReason.trim()))return false;
  if(a.compared!==undefined&&a.compared!==true)return false;
  if(a.decisionLocked===undefined)return a.response===undefined&&a.beforeCriteria===undefined&&
    !a.compared&&!a.criteria.length&&!a.ok;
  if(a.decisionLocked!==true||a.initialDecision===undefined||(a.initialDecision&&!a.initialDecision.trim()))return false;
  if(a.response!==undefined&&!field(a.response,14000))return false;
  if(!a.compared)return a.beforeCriteria===undefined&&!a.criteria.length&&!a.ok;
  return field(a.beforeCriteria,14000)&&a.criteria.length<=task.criteria.length&&
    a.criteria.every(b=>b===null||typeof b==='boolean');
}
function caseAnswered(a){
  return !!(a.initialDecision?.trim()&&a.beforeCriteria?.trim());
}
function caseStart(body,actions,a,reveal){
  const area=add(body,'div','case-initial coach-private');
  add(area,'p','sub','A new record comes next. Revealing it saves this decision and locks it for comparison.');
  const first=userField(area,a,'initialDecision','Your first decision','What would you do with the evidence you have? Give a reason.',3);
  first.maxLength=2000;
  const commit=button(actions,'Reveal update',()=>{
    if(first.value.trim())reveal(first.value);
  });
  const pass=details(body,'Pass this decision');
  pass.className='case-pass coach-private';
  const why=add(add(pass,'label','','Why pass? · optional'),'textarea','personal');
  why.maxLength=400;
  why.rows=2;
  why.placeholder='For example, what would you need to know first?';
  why.value=a.passReason||'';
  pass.open=!!why.value;
  add(pass,'p','sub','Your pass and any reason go with the work you share for review. Clear the reason to write a decision instead.');
  button(pass,'Reveal without an answer',()=>{
    if(!first.value.trim())reveal('');
  },'plain');
  function sync(){
    commit.disabled=!first.value.trim();
    pass.hidden=!commit.disabled;
    first.disabled=!!a.passReason;
  }
  first.addEventListener('input',sync);
  why.oninput=()=>{
    if(why.value.trim()){
      a.initialDecision=first.value='';
      a.passReason=why.value;
    }else delete a.passReason;
    sync();
    save();
  };
  sync();
}
function caseRecord(parent,update,a,fresh=false){
  const original=add(parent,'div','case-original coach-private');
  add(original,'strong','',a.initialDecision?'Saved before the update':'You passed on the first decision');
  if(a.initialDecision||a.passReason)add(original,'p','',a.initialDecision||a.passReason);
  const note=add(parent,'div','case-update');
  add(note,'div','label',fresh?'New evidence':'Evidence · seen before');
  const heading=add(note,'h2','',update.title);
  heading.tabIndex=-1;
  add(note,'p','',update.evidence);
  add(note,'p','case-question',update.prompt);
}
function comparisonRecord(parent,a){
  const record=details(parent,'Saved before comparison');
  record.className='coach-private case-comparison';
  add(record,'p','',a.beforeCriteria||'No written response before comparison.');
  return record;
}
// A learner's comment describes a step, never the correctness of an attempt.
// This function is also used while restoring a saved workbook at startup.
function feedbackIssues(){
  return {
    unclear:'The wording was unclear',missing:'I needed more explanation',
    giveaway:'The answer was too obvious',disputed:'I question the answer or feedback',
    'pace-fast':'I needed more time','pace-slow':'I finished much sooner'
  };
}
function validLessonFeedback(value){
  return !!value&&typeof value==='object'&&!Array.isArray(value)&&Object.keys(value).length===3&&
    typeof value.issue==='string'&&Object.hasOwn(feedbackIssues(),value.issue)&&
    typeof value.note==='string'&&value.note.length<=400&&!/[\uD800-\uDFFF]/u.test(value.note)&&
    typeof value.share==='boolean';
}
function feedbackOnStep(parent,attempt,location=''){
  const issues=feedbackIssues();
  const box=details(parent,'');
  box.className='lesson-feedback coach-private';
  const summary=box.querySelector('summary');
  function title(){
    const saved=attempt.lessonFeedback;
    summary.textContent=location?'Feedback · '+location:'Feedback on this step';
    if(saved)add(summary,'span','',issues[saved.issue]+' · '+(saved.share?'Include in review':'Workbook only'));
  }
  title();
  // Build the editor only on request. It must never take focus from an answer.
  box.ontoggle=()=>{
    if(!box.open||box.querySelector('fieldset'))return;
    const fields=add(box,'fieldset');
    fields.disabled=reviewSending||reviewStatus.state==='running';
    const question=add(fields,'label','','What needs work?');
    const issue=add(question,'select');
    const placeholder=add(issue,'option','','Choose a reason');
    placeholder.value='';
    placeholder.disabled=true;
    for(const [key,text] of Object.entries(issues))add(issue,'option','',text).value=key;
    issue.value=attempt.lessonFeedback?.issue||'';
    const editor=add(fields,'div');
    editor.hidden=!issue.value;
    const note=add(add(editor,'label','','Note for this step'),'textarea');
    note.placeholder='Optional · Which detail would you change?';
    note.maxLength=400;
    note.rows=2;
    note.value=attempt.lessonFeedback?.note||'';
    const consent=add(editor,'label','feedback-consent');
    const share=add(consent,'input');
    share.type='checkbox';
    share.checked=attempt.lessonFeedback?.share||false;
    add(consent,'span','','Include in tutor review');
    add(editor,'p','sub','The workbook and its backups keep this note. Check the box to include it in future reviews until you turn sharing off. Leave out sensitive details.');
    const remove=button(editor,'Remove feedback',()=>{
      delete attempt.lessonFeedback;
      save();
      fields.remove();
      title();
      if(location){
        const group=box.parentElement;
        const next=box.nextElementSibling||box.previousElementSibling;
        box.remove();
        if(next)next.querySelector('summary').focus();
        else{
          group.textContent='Step feedback removed.';
          group.tabIndex=-1;
          group.focus();
        }
      }else{
        box.open=false;
        summary.focus();
      }
      paintReview();
    },'plain');
    remove.classList.add('remove-feedback');
    function record(){
      if(fields.disabled||!issue.value)return;
      editor.hidden=false;
      attempt.lessonFeedback={issue:issue.value,note:note.value,share:share.checked};
      title();
      save();
      if(location)paintReview();
    }
    issue.onchange=share.onchange=note.oninput=record;
  };
}
function feedbackForReview(panel,i){
  const state=log()[i];
  if(!state.attempts.some(a=>a.lessonFeedback))return;
  const list=add(panel,'div','feedback-list coach-private');
  const steps=stepsFor(i);
  state.attempts.forEach((a,j)=>{
    if(a.lessonFeedback)feedbackOnStep(list,a,'Step '+(j+1)+' · '+steps[j].title);
  });
}

function readingSections(parent,sections){
  for(const part of sections){
    add(parent,'h3','',part.title).dir='auto';
    for(const paragraph of part.text.split(/\n\s*\n/))add(parent,'p','',paragraph).dir='auto';
  }
}
function topicReading(panel,topic,a){
  const article=details(panel,topic.title);
  article.className='topic-article';
  article.open=a.lines===1;
  const body=add(article,'div','topic-body');
  readingSections(body,topic.sections);
  const example=add(body,'section','topic-example');
  add(example,'div','label','Worked example');
  readingSections(example,[topic.example]);
  add(panel,'div','label topic-task','Try it');
}
function usesTeaching(check,source){
  return !!check?.learning?.uses.some(id=>source?.teaches?.includes(id));
}
function revisitTeaching(steps,state,index){
  // All navigation paths, including Previous and the lesson rail, pass through lesson().
  const at=state.unlocked,check=steps[at],attempt=state.attempts[at],source=steps[index];
  if(index>=at||state.mock||!check||!source||attempt.ok||attempt.ungraded||state.attempts[index].ungraded||
     sourceIssue(source)||sourceIssue(check))return;
  // A measured pair can use a plain walkthrough without teaching IDs.
  const paired=check.measure==='after'&&steps.slice(0,index+1).some(
    s=>s.measure==='before'&&s.objectiveId===check.objectiveId);
  if(!usesTeaching(check,source)&&!paired)return;
  if(!attempt.hint)attempt.hintAfter=attempt.tries.length;
  attempt.hint=true;
  attempt.revisited=true;
}
function learningPrompt(panel,task,attempt,steps,index){
  if(task.measure){
    if(task.measure==='after'&&!attempt.ok)add(panel,'p','sub',attempt.revisited?
      'You revisited an earlier step. The first answer records when you used help.':
      'Going back to the example before answering counts as help.');
    if(task.kind!=='practice'&&task.learning?.purpose!=='recall')return reasonField(panel,attempt);
    return;
  }
  const apply=task.learning.purpose==='apply';
  const sources=steps.filter((s,i)=>i<index&&usesTeaching(task,s)&&!sourceIssue(s));
  const note=add(panel,'div','learning-note');
  const captions={practice:'Practice',apply:'Apply it in a new case',perform:'Try it yourself',recall:'From memory'};
  add(note,'strong','',captions[task.learning.purpose]);
  if(!attempt.ok&&sources.length)add(note,'span','sub',attempt.revisited?
    'You revisited the example. This attempt includes support.':
    'Returning to the example records help on this attempt.');
  if(!apply||task.kind==='practice')return;
  return reasonField(panel,attempt);
}
function reasonField(panel,attempt){
  const area=add(panel,'div','learning-reason');
  userField(area,attempt,'reasoning','What led you to your answer? · optional',
    'Name the detail that matters and why. Your first explanation is saved for review.');
  const field=area.querySelector('textarea');
  const lock=()=>{
    if(!attempt.tries.length&&!attempt.shown)return;
    field.readOnly=true;
    area.hidden=!field.value.trim();
    if(!area.hidden&&!area.querySelector('p'))add(area,'p','sub',
      'Your first explanation is saved. The answer checker only checks the answer.');
  };
  lock();
  return lock;
}
function readingIndex(aside,steps,state){
  // Group navigation only. The numbered order and saved attempt offsets never move.
  const topics=[];
  steps.forEach((step,i)=>{
    if(!(step.topic||step.kind==='trace'&&step.teaches)||i>state.unlocked||
       state.attempts[i].ungraded||sourceIssue(step))return;
    const checks=[],keys=step.topic?.objectives;
    let adjacent=!!step.topic;
    for(let j=i+1;j<steps.length;j++){
      const check=steps[j];
      if(check.teaching||!['choice','answer','practice'].includes(check.kind)){
        adjacent=false;
        continue;
      }
      if(check.learning?!usesTeaching(check,step):keys?!keys.includes(check.objectiveId):!adjacent)continue;
      if(j<=state.unlocked&&!state.attempts[j].ungraded&&!sourceIssue(check))checks.push(j);
    }
    topics.push({i,checks});
  });
  if(!topics.length)return;
  const label=topics.every(t=>steps[t.i].topic)?'Reading topics':'Topics & demonstrations';
  const menu=details(aside,label+' · '+topics.length);
  menu.className='topic-index';
  for(const {i,checks} of topics){
    const group=add(menu,'div','topic-links');
    const jump=(j,title)=>{
      const b=button(group,title,()=>{
        lesson(j);
        if(j===i){
          const article=view.querySelector('.topic-article');
          if(article){article.open=true;article.querySelector('summary').focus()}
        }
      },'topic-jump');
      if(j===state.step)b.setAttribute('aria-current','location');
    };
    jump(i,steps[i].topic?.title||steps[i].title);
    for(const j of checks)jump(j,(j+1)+' · '+steps[j].title);
  }
  if(state.step!==state.unlocked)
    button(menu,'Return to step '+(state.unlocked+1),()=>lesson(state.unlocked),'topic-jump');
}

function showReading(content,block){
  add(content,'p','',block.text).dir='auto';
  if(block.example){
    const example=add(content,'div','coach-example');
    add(example,'strong','','Worked example');
    add(example,'p','',block.example).dir='auto';
  }
}
function openingReading(panel,block,a){
  // The ungraded walkthrough teaches up front. Its case solution stays on request.
  const note=details(panel,block.title);
  note.className='coach-reading coach-intro';
  note.open=a.lines===1;
  showReading(note,block);
}
function validCoachState(a){
  const c=a.coach;
  if(!c||typeof c!=='object'||Array.isArray(c))return false;
  const flags=['read','skippedReading','borrowed','rephrased','options','comparedProbe','comparedTransfer'];
  return Object.entries(c).every(([key,value])=>{
    if(flags.includes(key))return value===true;
    if(key==='commitConfidence')return ['guessing','unsure','confident'].includes(value);
    return ['commit','probe','transfer'].includes(key)&&typeof value==='string'&&value.length<=2000;
  })&&(!(c.read||c.borrowed)||a.hint);
}
function coachSummary(parent,c){
  const used=[c.read?'Opened reading':'',c.borrowed?'Used prerequisite':'',c.rephrased?'Reworded question':''];
  if(used.some(Boolean))add(parent,'p','sub',used.filter(Boolean).join(' · '));
  for(const [key,locked,name] of [['commit',c.options,'Before choices'],['probe',c.comparedProbe,'Reasoning'],['transfer',c.comparedTransfer,'New case']]){
    if(!locked||!c[key]?.trim())continue;
    const note=details(parent,name+' · written response, ungraded');
    note.className='coach-private';
    add(note,'p','output',c[key]);
    if(key==='commit'&&c.commitConfidence)add(note,'p','sub','Initial confidence · '+c.commitConfidence);
  }
}
function lessonCoach(panel,task,a,lockPrediction){
  const spec=task.coach,c=a.coach||{};
  const update=values=>{Object.assign(c,values);a.coach=c;save()};
  const aid=add(panel,'div','coach-aid');
  let clarification;
  function jump(node){
    node.tabIndex=-1;node.focus({preventScroll:true});node.scrollIntoView({block:'nearest'});
  }
  function teach(key,flag,label){
    const block=spec[key];
    if(!block||a.ok&&!c[flag])return;
    const shelf=add(aid,'div','coach-shelf');
    const toggle=button(shelf,'',()=>{
      if(!c[flag]){
        if(a.ok)return;
        lockPrediction();
        if(!a.hint)a.hintAfter=a.tries.length;
        a.hint=true;
        update({[flag]:true});
        retireProbe();
      }
      display(content.hidden);
    },'coach-toggle');
    add(toggle,'span','',label);
    add(toggle,'strong','',block.title);
    const content=add(shelf,'section','coach-reading');
    content.id='coach-'+key;
    toggle.setAttribute('aria-controls',content.id);
    function display(open){
      toggle.setAttribute('aria-expanded',String(open));
      content.hidden=!open;
      // Keep closed help out of the reading order and print output.
      content.replaceChildren();
      if(!open)return;
      showReading(content,block);
      add(content,'p','sub','Help recorded for this attempt. You can try a fresh case later.');
      button(content,'Back to the question',()=>{
        display(false);jump(panel.querySelector('.lead'));
      },'plain');
    }
    display(false);
  }
  teach('reading','read','Read first');
  teach('prerequisite','borrowed','Need a refresher?');
  if(!aid.childElementCount)aid.remove();
  function clarify(){
    if(!spec.rephrase||a.ok&&!c.rephrased)return;
    const note=add(panel,'p','coach-rephrase');
    clarification=note;
    const show=()=>{note.replaceChildren();add(note,'strong','','In other words · ');note.append(spec.rephrase)};
    if(c.rephrased)show();
    else button(note,'Rephrase the question',()=>{update({rephrased:true});show();jump(note)},'plain');
  }
  function write(parent,key,caption){
    const label=add(parent,'label','',caption);
    const field=add(label,'textarea','personal');
    field.rows=2;field.maxLength=2000;field.value=c[key]||'';
    field.oninput=()=>update({[key]:field.value});
    return field;
  }
  function beforeChoices(body,reopen){
    if(!spec.commitFirst)return false;
    if(c.options||a.ok||a.tries.length||a.selection>=0){
      if(c.options&&c.commit?.trim()){
        const saved=details(panel,'Your first thought · ungraded');
        saved.className='coach-private';
        add(saved,'p','output',c.commit);
        if(c.commitConfidence)add(saved,'p','sub','Before choices · '+c.commitConfidence);
        panel.insertBefore(saved,body);
      }
      return false;
    }
    body.className='coach-commit';
    const field=write(body,'commit','What would you say before seeing the choices?');
    field.placeholder='A rough answer is enough. You can also pass.';
    const confidence=add(body,'fieldset','confidence');
    add(confidence,'legend','','How sure are you? · optional');
    for(const value of ['guessing','unsure','confident']){
      const control=button(confidence,value[0].toUpperCase()+value.slice(1),()=>{
        if(c.commitConfidence===value)delete c.commitConfidence;
        else c.commitConfidence=value;
        for(const b of confidence.querySelectorAll('button'))b.setAttribute('aria-pressed',String(b===control&&!!c.commitConfidence));
        update({});
      },'');
      control.setAttribute('aria-pressed',String(c.commitConfidence===value));
    }
    add(body,'p','sub','Seeing the choices locks this first thought for review. It earns no score.');
    const open=button(body,'Show choices',()=>{
      const flags={options:true};
      if(spec.reading&&!c.read)flags.skippedReading=true;
      update(flags);reopen();
      const first=panel.ownerDocument.querySelector('.lesson .panel .choice');
      if(first)first.focus();
    });
    open.classList.add('coach-options');
    return true;
  }
  function compare(parent,key,locked){
    const part=spec[key],probe=key==='probe';
    const section=add(parent,'section','coach-case');
    add(section,'h3','',probe?'Check your reasoning':'Try a different case');
    add(section,'p','',part.prompt);
    if(probe&&c.probe?.trim())add(section,'p','output',c.probe);
    const field=probe?null:write(section,key,'Your reasoning · optional');
    const reveal=()=>{
      if(field)field.readOnly=true;
      compareButton.hidden=true;
      const example=add(section,'div','coach-example');
      add(example,'strong','','One way to reason it through');
      add(example,'p','',part.comparison);
      add(example,'p','sub','Compare the deciding detail. Your response has not been graded.');
      return example;
    };
    const compareButton=button(section,'Compare reasoning',()=>{
      update({[locked]:true});
      jump(reveal());
    },'plain');
    if(c[locked])reveal();
  }
  let probeArea;
  function retireProbe(){
    if(probeArea)probeArea.remove();
  }
  function miss(parent){
    if(a.tries.length!==1||a.hint)retireProbe();
    if(!spec.probe||a.tries.length!==1||c.borrowed||c.read||a.hint||parent.childElementCount)return;
    const section=add(parent,'section','coach-case');
    probeArea=section;
    add(section,'h3','','Before you retry');
    add(section,'p','',spec.probe.prompt);
    write(section,'probe','Your reasoning · optional');
    add(section,'p','sub','You can also retry directly or ask for an explanation.');
  }
  function after(parent){
    parent.replaceChildren();
    if(!c.rephrased)clarification?.remove();
    // Looking at a card after solving must never change first-attempt evidence.
    for(const shelf of aid.children){
      const read=shelf.querySelector('section').id==='coach-reading'?c.read:c.borrowed;
      if(!read)shelf.hidden=true;
    }
    if(c.read||c.borrowed)add(parent,'p','sub','Completed with help · a fresh attempt will show what you remember.');
    if(spec.probe&&c.probe?.trim())compare(parent,'probe','comparedProbe');
    if(spec.transfer){
      const more=details(parent,'Optional challenge · a new case without choices');
      more.open=!!c.transfer||!!c.comparedTransfer;
      compare(more,'transfer','comparedTransfer');
    }
  }
  return {clarify,beforeChoices,miss,after,retireProbe};
}
