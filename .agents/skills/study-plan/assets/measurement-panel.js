// The view reads the same first attempts as the portable tutor report.
function measurementLabel(parent,task){
  if(!task.measure)return;
  const note=add(parent,'p','measure-cue');
  add(note,'strong','',task.measure==='before'?'Before practice':'After practice');
  add(note,'span','','Try on your own first. You can still ask for help.');
}

function measurementPanel(parent){
  const report=learningMeasurement();
  if(!report)return;
  const {items,coverage,timing}=report;
  if(!items.length&&!timing.lessons)return;
  const panel=add(parent,'section');
  panel.id='learning-measurement';
  add(panel,'h2','','Learning checks');
  if(items.length){
    const totals=add(panel,'dl','measure-totals');
    for(const [label,count] of [['Before and after',coverage.paired],
      ['Review prepared',coverage.prepared],['Scored after a delay',coverage.measured]]){
      const slot=add(totals,'div');
      add(slot,'dt','',label);
      const value=add(slot,'dd');
      add(value,'strong','',count);
      add(value,'span','',' of '+coverage.objectives);
    }
  }
  const time=add(panel,'p','sub measure-time');
  if(timing.logged){
    add(time,'strong','',duration(timing.actual)+' logged · '+duration(timing.planned)+' planned');
    add(time,'span','','You logged time for '+timing.logged+' of '+timing.lessons+' completed '+
      (timing.lessons===1?'lesson.':'lessons.'));
  }else time.textContent='Enter your minutes at the end of a lesson to compare them with the plan.';
  if(!items.length)return;

  const outcomes={independent:'Correct on your own',miss:'First answer missed',supported:'Help used',
    uncertain:'Uncertain answer',reported:'Self-reported performance',revisit:'Self-check to revisit',
    skipped:'Skipped',withheld:'Score withheld',unanswered:'No answer',disputed:'Answer under review'};
  const methods={sound:'Sound reasoning',flawed:'Reasoning needs work',incomplete:'Reasoning incomplete',
    unseen:'Reasoning not shown'};
  const next={repair:'Try a case where your earlier rule breaks down. Explain which step needs to change.',
    explain:'Explain why your answer works and what could change it.',
    retry:'Revisit the difficult step. Then try a fresh example without help.',
    transfer:'Apply the same idea in a different situation.',
    observe:'Show your work or ask someone to observe you doing the task.',
    verify:'Try a fresh check on your own before looking at the explanation.',
    review:'Check the question and its evidence with your tutor before relying on this result.',
    wait:'Finish a lesson that uses this skill to see your first responses.'};
  function eventRow(box,title,event){
    const row=add(box,'div','measure-event');
    add(row,'span','sub',title);
    const body=add(row,'div');
    add(body,'strong','',outcomes[event.outcome]);
    if(event.reviewResult&&event.outcome!=='disputed'&&event.kind==='practice')
      add(body,'div','',event.reviewResult==='valid'?'Tutor accepted the written response':'Tutor flagged the written response for correction');
    if(event.method)add(body,'div','','Tutor · '+methods[event.method]);
    else if(event.outcome==='independent')add(body,'div','sub','Reasoning unverified');
    const format={choice:'Choice',answer:'Short answer',practice:'Performance'}[event.kind];
    const focus={transfer:'Changed case',recall:'Familiar task',foundation:'Foundation'}[event.reviewFocus];
    const where=event.finalReturn?'Final return':'Lesson '+event.lesson;
    const source=event.diagnostic?'Starting check':event.check===0?'Warm-up':'';
    const gap=event.gapDays===undefined?'':event.gapDays===null?'Gap unknown':
      event.gapDays?'After '+retentionDays(event.gapDays):'Under a day';
    add(body,'div','sub',[gap,where,source,format,focus].filter(Boolean).join(' · '));
  }
  function showPair(box,pair){
    eventRow(box,'Before',pair.before);
    eventRow(box,'After',pair.after);
    if(pair.basis==='reviewed-writing')
      add(box,'p','sub','Your tutor compared the two written responses using the same criteria. The performance itself still needs an observer.');
    if(!pair.comparable)add(box,'p','sub',pair.context==='warmup'?
      'You practiced this skill in the warm-up. The first check came after that practice.':
      pair.context==='withheld'?'Part of the lesson needs a source check. Compare again after verification.':
      pair.before.kind==='practice'?'To compare written work, record both attempts without help before opening the same criteria. Ask your tutor to review both.':
      'These two attempts cannot show a change in independent performance.');
  }
  const name=item=>mapGoals.get(item.objectiveId).label;
  const more=items.length>1;
  // Default to the most recent comparison. A long course still shows one skill at a time.
  const recent=item=>Math.max(item.pairs.at(-1)?.lesson||0,item.delayed?.lesson||0);
  const initial=items.reduce((best,item)=>{
    if(recent(item)!==recent(best))return recent(item)>recent(best)?item:best;
    return (item.latest?.lesson||0)>(best.latest?.lesson||0)?item:best;
  });
  if(more){
    const label=add(panel,'label','measure-choose','View a skill');
    const select=add(label,'select');
    select.id='measurement-skill';
    for(const item of items)add(select,'option','',name(item)).value=item.objectiveId;
    select.value=initial.objectiveId;
    select.onchange=()=>show(items[select.selectedIndex]);
  }
  const display=add(panel,'div','measure-detail');
  display.setAttribute('aria-live','polite');
  function show(item){
    display.replaceChildren();
    display.dataset.measureId=item.objectiveId;
    if(!more||name(item).length>32)add(display,'h3','',name(item));
    const pair=item.pairs.at(-1);
    if(pair)showPair(display,pair);
    else if(item.first){
      eventRow(display,'First record',item.first);
      add(display,'p','sub','No paired checks yet. The first record may come after teaching.');
    }else add(display,'p','sub','No completed checks for this skill yet.');
    const prior=pair?.after||item.first;
    const latest=item.latest&&(!prior||prior.lesson!==item.latest.lesson||prior.check!==item.latest.check||
        !!prior.diagnostic!==!!item.latest.diagnostic);
    // An opening happens before the practice in the same lesson. Keep that order visible.
    const openingFirst=item.delayed&&!item.delayed.finalReturn&&item.delayed.lesson<=item.latest?.lesson;
    if(openingFirst)eventRow(display,'Delayed check',item.delayed);
    if(latest)eventRow(display,'Latest practice',item.latest);
    if(item.delayed&&!openingFirst)eventRow(display,'Delayed check',item.delayed);
    if(!item.delayed)add(display,'p','sub',item.prepared?'Waiting for a later check.':'No delayed check prepared for this skill.');
    if(item.pairs.length>1){
      const older=details(display,'Earlier comparisons · '+(item.pairs.length-1));
      for(const previous of item.pairs.slice(0,-1))showPair(older,previous);
    }
    if(item.openRules)add(display,'p','sub',item.openRules===1?
      'One earlier reasoning error still needs a fresh check.':
      item.openRules+' earlier reasoning errors still need fresh checks.');
    const action=add(display,'p','measure-next');
    add(action,'strong','','Next step');
    const {delayed}=item;
    let guidance=next[item.action];
    if(delayed&&!delayed.finalReturn&&delayed.lesson===item.latest?.lesson&&item.latest.outcome==='independent'){
      if(item.action==='retry'&&delayed.outcome==='miss')
        guidance='You got the practice right after missing the first try. Try a new example from memory next time.';
      else if(item.action==='retry'&&delayed.outcome==='supported')
        guidance='You did the later practice on your own. Try a new example before using any help next time.';
      else if(item.action==='verify'&&delayed.outcome==='uncertain')
        guidance='Your answer was right and you felt unsure. Try a fresh check on your own to confirm it.';
      else if(item.action==='retry'&&delayed.outcome==='skipped')
        guidance='The skipped check leaves an earlier difficulty open. Try a fresh example from memory.';
    }
    add(action,'span','',guidance);
  }
  show(initial);
  const guide=details(panel,'How to read these checks');
  add(guide,'p','sub','Counts are skills in this path. A pair means you finished both checks. Prepared reviews still need time in your schedule. One scored attempt after a full day counts for that skill, even if you answered incorrectly or skipped a later check.');
  add(guide,'p','sub','Each check uses your first response. A correct answer alone cannot confirm the reasoning. Gaps use recorded practice in this workbook. Practice elsewhere can change what you remember.');
}
