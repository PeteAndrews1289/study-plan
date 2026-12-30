// Match scheduling.py. Reserve unfinished work once, then place the remaining
// whole lessons in order. A missed window never consumes time or earns credit.
function lessonCost(row,entry){
  if(entry?.finished)return entry.actual??row[2];
  return Math.max(entry?.actual??0,row[2]);
}
function scheduleBudget(rows,records,limit){
  let used=0,reserved=0,needed=0;
  if(sessionState().followUp?.submittedAt)used+=followUpMinutes();
  else reserved+=followUpMinutes();
  records.forEach((entry,i)=>{
    const minutes=lessonCost(rows[i],entry);
    if(entry?.finished)used+=minutes;
    else if(entry)reserved+=minutes;
    else needed+=minutes;
  });
  return {used,reserved,remaining:Math.max(0,limit-used-reserved),needed,
    shortfall:Math.max(0,used+reserved+needed-limit)};
}
function previewSchedule(windows,rows=sessions(path)){
  const records=log(),budget=scheduleBudget(rows,records,course.limit);
  const slots=[];
  let w=0,filled=0,unplaced=null;
  for(let i=0;i<rows.length;i++){
    if(records[i])continue;
    const minutes=rows[i][2];
    while(w<windows.length&&windows[w].minutes-filled<minutes){w++;filled=0}
    if(w===windows.length){unplaced=i+1;break}
    slots.push(w);
    filled+=minutes;
  }
  return {...budget,slots,unplaced,feasible:!!slots.length&&!budget.shortfall&&!unplaced};
}
// Find the smallest increase to one available window. Pack the suffix
// backwards and the prefix forwards, then price only the lessons in between.
function suggestExtension(windows,durations,cap=1440){
  const totals=[0],end=[];
  for(const n of durations)totals.push(totals[totals.length-1]+n);
  let last=durations.length;
  for(let i=windows.length-1;i>=0;i--){
    end[i]=last;
    let room=windows[i].minutes;
    while(last>0&&durations[last-1]<=room)room-=durations[--last];
  }
  let first=0,best=null;
  windows.forEach((w,i)=>{
    if(!w.minutes)return; // Never revive a missed window.
    const minutes=totals[end[i]]-totals[first],extra=minutes-w.minutes;
    if(extra>0&&minutes<=cap&&(!best||extra<best.extra))best={i,minutes,extra};
    let room=w.minutes;
    while(first<durations.length&&durations[first]<=room)room-=durations[first++];
  });
  return best;
}
function windowIssue(windows,total,cap=1440,deadline){
  if(deadline!==undefined&&!validStudyDate(deadline))return 'Enter a valid deadline with a four-digit year.';
  let previous='';
  if(!Array.isArray(windows)||!windows.length||windows.length>Math.max(100,total))
    return 'Use 1 to '+Math.max(100,total)+' study windows.';
  const seen=new Set();
  for(const w of windows){
    const dated=!!w&&Object.hasOwn(w,'date');
    if(!memoryFields(w,dated?['label','minutes','date']:['label','minutes'])||!memoryText(w.label,80))
      return 'Give each window a short name on one line.';
    if(seen.has(w.label))return 'Choose distinct names, such as Monday morning and Monday evening.';
    if(!Number.isInteger(w.minutes)||w.minutes<0||w.minutes>cap)
      return 'Enter whole minutes from 0 to '+cap+'. Use 0 for a missed window.';
    if(dated){
      if(!deadline||!validStudyDate(w.date))return 'Enter a valid study date for '+w.label+'.';
      if(w.date>deadline)return w.label+' falls after the deadline. Change the date or mark it missed.';
      if(previous>w.date)return 'Enter the study windows in date order.';
      previous=w.date;
    }else if(deadline&&w.minutes)return 'Choose a date for each available window, including '+w.label+'.';
    seen.add(w.label);
  }
  return '';
}
function validSchedule(state,active){
  const s=state.schedule,rows=sessions(active);
  const keys=['version','fromLesson','windows','slots'];
  if(s&&Object.hasOwn(s,'deadline'))keys.push('deadline');
  if(!memoryFields(s,keys)||s.version!==1||
     !Number.isInteger(s.fromLesson)||s.fromLesson<1||s.fromLesson>rows.length||
     windowIssue(s.windows,rows.length,active.maxWindowMinutes,s.deadline)||!Array.isArray(s.slots)||
     s.slots.length!==rows.length-s.fromLesson+1||!state.log.slice(0,s.fromLesson-1).every(Boolean))return false;
  if(state.log.some(r=>r?.actual!=null&&(!Number.isInteger(r.actual)||r.actual<0||r.actual>1440)))return false;
  const loads=s.windows.map(()=>0);
  return s.slots.every((w,i)=>{
    if(!Number.isInteger(w)||!s.windows[w]||w<0||(i&&w<s.slots[i-1]))return false;
    loads[w]+=rows[s.fromLesson-1+i][2];
    return loads[w]<=s.windows[w].minutes;
  });
}
function scheduledLabel(i){
  const s=sessionState().schedule;
  return log()[i]?.scheduledFor||s?.windows[s.slots[i-s.fromLesson+1]]?.label;
}
function scheduledDate(i){
  const s=sessionState().schedule;
  return log()[i]?.scheduledDate||s?.windows[s.slots[i-s.fromLesson+1]]?.date;
}
function bookedWindows(){
  const s=sessionState().schedule,rows=sessions(path);
  const windows=s.windows.map(w=>({...w,lessons:[],used:0,reserved:0,needed:0}));
  s.slots.forEach((slot,n)=>{
    const i=n+s.fromLesson-1,entry=log()[i],w=windows[slot];
    w.lessons.push(i);
    const kind=entry?.finished?'used':entry?'reserved':'needed';
    w[kind]+=lessonCost(rows[i],entry);
  });
  return windows;
}
function originalWindowLabel(i){
  const date=sessions(path)[i][0];
  return (path.groups.length>1?path.groups[groupAt(i)].label+' · '+date:date).trim();
}
function suggestedWindows(){
  const first=log().findIndex(entry=>!entry);
  if(first<0)return [];
  const s=sessionState().schedule;
  if(s){
    const index=first-s.fromLesson+1,previous=s.slots[index-1];
    const past=index===0?0:previous+(s.slots[index]===previous?0:1);
    return bookedWindows().slice(past).map(w=>({
      label:w.label,date:w.date,minutes:Math.max(0,w.minutes-w.used-w.reserved)
    }));
  }
  const labels=new Set();
  return sessions(path).slice(first).map(([,minutes],pos)=>{
    let label=originalWindowLabel(first+pos),suffix=first+pos+1;
    while(!memoryText(label,80)||labels.has(label))label='Window '+suffix++;
    labels.add(label);
    return {label,minutes:Math.min(minutes,1440)};
  });
}
function scheduleNote(parent){
  if(!sessionState().schedule)return;
  for(const w of bookedWindows()){
    const extra=w.used+w.reserved+w.needed-w.minutes;
    if(extra>0&&w.needed)add(parent,'div','feedback warm',w.label+' is now '+extra+
      ' min short. Replan the remaining lessons in Plan before starting the next one.');
  }
}
function scheduleSummary(parent){
  const state=sessionState(),summary=add(parent,'section','schedule-summary');
  summary.id='scheduleSummary';
  scopeSummary(summary);
  if(state.schedule){
    add(summary,'div','label','Your revised schedule');
    if(state.schedule.deadline)add(summary,'p','','Finish by '+state.schedule.deadline);
    for(const w of bookedWindows()){
      const row=add(summary,'div','schedule-row');
      add(row,'strong','',w.label+(w.date?' · '+w.date:''));
      add(row,'span','',w.lessons.length?w.lessons.map(i=>pad(i+1)+' · '+titleAt(i)).join('  /  '):
        w.minutes?'Free':'Missed');
      add(row,'span','',w.minutes?(w.used+w.reserved+w.needed)+' of '+w.minutes+' min':'0 min');
    }
    add(summary,'p','sub','Finished lessons count for the minutes you logged. If you left the time blank, we use the planned duration. Course sections keep their original order.');
  }
  if(!log().includes(null))return;
  const actions=add(summary,'div','actions');
  button(actions,'Replan remaining lessons',()=>editSchedule(parent),'btn alt');
  if(state.schedule)button(actions,'Restore original dates',()=>{
    if(!window.confirm('Restore original study windows and clear the deadline? Started lessons keep their dates. Your shorter lessons stay selected.'))return;
    delete state.schedule;
    plan();
  },'plain');
}
function editSchedule(parent){
  const first=log().findIndex(entry=>!entry);
  if(first<0)return;
  const originalRows=sessions(path),fields=[];
  parent.replaceChildren();
  const editor=add(parent,'section','schedule-editor');
  editor.id='scheduleEditor';
  const heading=add(editor,'h2','','Replan remaining lessons');
  add(editor,'p','sub','Enter the windows you still have in time order. Enter only the time left after any lesson you’ve started. A missed window has zero minutes. Lessons stay in order and can share a window.');
  if(path.maxWindowMinutes)add(editor,'p','sub','Limit · '+path.maxWindowMinutes+' min per window. Add a replacement window if you miss one.');
  const deadline=add(add(editor,'label','schedule-deadline','Finish by (optional)'),'input');
  deadline.type='date';deadline.id='scheduleDeadline';deadline.min='1000-01-01';deadline.max='9999-12-31';
  deadline.value=sessionState().schedule?.deadline||'';
  deadline.oninput=update;
  add(editor,'p','sub','With a deadline, date each available window. A window on the final day counts. Clear the deadline to use labels alone.');
  const split=add(editor,'div','schedule-split');
  const form=add(split,'div');
  const labels=add(form,'div','schedule-columns');
  add(labels,'span','','Study window');
  add(labels,'span','','Minutes');
  const inputs=add(form,'div');
  const actions=add(form,'div','actions');
  const more=button(actions,'Add window',()=>{
    let count=fields.length+1;
    while(fields.some(r=>r.label.value.trim()==='Window '+count))count++;
    const row=appendWindow({label:'Window '+count,minutes:0});
    row.label.select();
    update();
  },'btn alt');
  const candidates=scopeControls(form,first,update);
  const side=add(split,'aside','schedule-result');
  const preview=add(side,'div');
  preview.id='schedulePreview';preview.setAttribute('aria-live','polite');
  const choices=add(side,'div','actions');
  const apply=button(choices,'Apply schedule',()=>{
    const proposal=update();
    if(!proposal)return;
    applyScope(proposal.deferred);
    sessionState().schedule=proposal.schedule;
    plan();
    byId('scheduleSummary').scrollIntoView({block:'nearest'});
  });
  button(choices,'Cancel',()=>{parent.replaceChildren();scheduleSummary(parent)},'plain');
  function appendWindow(w){
    const row=add(inputs,'div','schedule-input');
    const label=add(row,'input');
    label.type='text';label.value=w.label;label.maxLength=80;
    const minutes=add(row,'input');
    minutes.type='number';minutes.min='0';minutes.max=path.maxWindowMinutes||1440;minutes.step='1';minutes.value=w.minutes;
    button(row,'Missed',()=>{minutes.value=0;update()},'plain');
    const remove=button(row,'Remove',()=>{
      fields.splice(fields.indexOf(field),1);row.remove();update();
    },'plain');
    const date=add(row,'input','window-date');
    date.type='date';date.min='1000-01-01';date.value=w.date||'';date.oninput=update;
    const field={label,minutes,remove,date};
    fields.push(field);
    label.oninput=minutes.oninput=update;
    return field;
  }
  function update(){
    const end=deadline.value||undefined;
    const windows=fields.map(({label,minutes,remove,date},i)=>{
      date.hidden=!end;
      date.disabled=!minutes.valueAsNumber;
      date.max=end||'9999-12-31';
      date.setAttribute('aria-label','Date for study window '+(i+1));
      label.setAttribute('aria-label','Study window '+(i+1));
      minutes.setAttribute('aria-label','Minutes for window '+(i+1));
      remove.disabled=fields.length===1;
      const item={label:label.value.trim(),minutes:minutes.valueAsNumber};
      if(end&&item.minutes&&date.value)item.date=date.value;
      return item;
    });
    more.disabled=fields.length>=Math.max(100,originalRows.length);
    preview.replaceChildren();
    apply.disabled=true;
    const problem=deadline.validity.badInput?'Complete the deadline or clear it.':
      windowIssue(windows,originalRows.length,path.maxWindowMinutes,end);
    if(problem){
      add(preview,'div','feedback warm',problem);
      if(end&&windows.some(w=>w.date>end))button(preview,'Exclude later windows',()=>{
        for(const field of fields)if(field.date.value>end)field.minutes.value=0;
        update();
      },'plain');
      return null;
    }
    const proposal=proposeScope(windows,candidates,first);
    const {rows,plan:p,deferred}=proposal;
    add(preview,'div','label','Before you apply');
    const missing=p.needed-windows.reduce((sum,w)=>sum+w.minutes,0);
    const fit=proposal.shorter.length?'Shorter plan fits':'All lessons fit';
    add(preview,'h3','',p.feasible?fit:missing>0?'Study windows are '+missing+' min short':'More time needed');
    showScopePreview(preview,proposal,candidates,first);
    add(preview,'p','sub',course.limit+' min total · '+p.used+' used · '+(p.reserved-followUpMinutes())+' reserved for work underway');
    if(followUpMinutes()){
      add(preview,'p','sub',followUpPlan(end||null)+' Keep this time separate from your lesson windows.');
      const deadline=[end,path.followUp.deadline].filter(Boolean).sort()[0];
      const final=windows[p.slots[p.slots.length-1]]?.date;
      if(p.feasible&&deadline&&Date.parse(final||utcDay())+path.followUp.afterDays*recallDay>Date.parse(deadline))
        add(preview,'p','feedback warm','The delayed check won’t fit before this deadline. No extra time will be added.');
    }
    add(preview,'p','',p.remaining+' min left in your budget. New lessons need '+p.needed+' min.');
    const estimated=log().filter(r=>r?.finished&&r.actual==null).length;
    if(estimated)add(preview,'p','sub','Using planned time for '+estimated+' completed '+(estimated===1?'lesson':'lessons')+' with no time logged.');
    if(p.shortfall)add(preview,'p','feedback warm','The course would exceed your limit by '+p.shortfall+' min. Ask the tutor for a shorter plan that keeps the final check. Adding windows alone won’t fix this.');
    if(p.unplaced){
      const i=p.unplaced-1;
      add(preview,'p','feedback warm','Lesson '+p.unplaced+' needs '+rows[i][2]+' minutes in one sitting. It won’t fit after the earlier lessons.');
      if(!p.shortfall){
        const option=suggestExtension(windows,rows.slice(first).map(row=>row[2]),path.maxWindowMinutes);
        if(option){
          const {i,minutes,extra}=option;
          add(preview,'p','sub','If you have '+extra+' more min on '+windows[i].label+', everything fits.');
          button(preview,'Preview '+minutes+' min on '+windows[i].label,()=>{
            fields[i].minutes.value=minutes;
            update();
            apply.focus();
          },'plain');
        }else add(preview,'p','sub','Add a new study window or adjust your available time.');
      }
    }
    const fills=windows.map(()=>[]);
    p.slots.forEach((slot,n)=>fills[slot].push(first+n));
    const list=add(preview,'div','schedule-changes');
    windows.forEach((w,index)=>{
      const row=add(list,'div','schedule-window');
      const lessons=fills[index];
      const load=lessons.reduce((total,i)=>total+rows[i][2],0);
      add(row,'strong','',w.label+(w.date?' · '+w.date:'')+' · '+(w.minutes?load+' of '+w.minutes+' min':'Missed · 0 min'));
      if(!lessons.length&&w.minutes)add(row,'p','sub','Free');
      for(const i of lessons){
        const before=scheduledLabel(i)||originalWindowLabel(i);
        add(row,'p','sub','Lesson '+(i+1)+' · '+rows[i][3]+' · '+rows[i][2]+' min'+
          (before===w.label?'':' · from '+before));
      }
    });
    if(p.feasible){
      add(preview,'p','sub','No lessons dropped. Final check · '+rows[rows.length-1][5]);
      apply.disabled=false;
      const schedule={version:1,fromLesson:first+1,windows,slots:p.slots};
      if(end)schedule.deadline=end;
      return {schedule,deferred};
    }
    add(preview,'p','sub','Your saved plan is unchanged. No skipped work receives credit.');
    return null;
  }
  suggestedWindows().forEach(appendWindow);
  update();
  heading.tabIndex=-1;heading.focus({preventScroll:true});heading.scrollIntoView({block:'start'});
}
