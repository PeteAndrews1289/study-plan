// Keep calendar choices out of saved progress. Each original session is a
// window until the learner groups lessons in a revised schedule.
function calendarWindows(){
  const rows=sessions(path),records=log(),schedule=sessionState().schedule;
  const windows=[];
  function include(label,indices,date=''){
    const pending=indices.filter(i=>!records[i]?.finished);
    if(!pending.length)return;
    const minutes=pending.reduce((total,i)=>total+rows[i][2],0);
    windows.push({label,date,minutes,started:pending.some(i=>records[i])});
  }
  // Replanning only moves untouched lessons. An earlier lesson may still
  // be underway on its original date, outside the new slots.
  const end=schedule?schedule.fromLesson-1:rows.length;
  for(let i=0;i<end;i++)if(!records[i]?.finished)include(scheduledLabel(i)||originalWindowLabel(i),[i],records[i]?.scheduledDate);
  if(schedule)for(const w of bookedWindows())include(w.label,w.lessons,w.date);
  return windows;
}

// RFC 5545 §§3.1, 3.3.11. The continuation space counts toward 75 bytes.
function calendarSummary(title){
  const encoder=new TextEncoder();
  let line='SUMMARY:',bytes=line.length;
  for(const c of title.replace(/[\\;,]/g,'\\$&')){
    const n=encoder.encode(c).length;
    if(bytes+n>75){line+='\r\n ';bytes=1}
    line+=c;
    bytes+=n;
  }
  return line;
}
function calendarFile(title,events){
  const lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Study Plan//Workbook//EN'];
  const stamp=new Date().toISOString().slice(0,19).replace(/[-:]/g,'')+'Z';
  const summary=calendarSummary(title);
  for(const {date,time,minutes} of events){
    const uid=Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
    // Floating local times, with no device-zone offset or UTC conversion.
    const start=date.replace(/-/g,'')+'T'+time.replace(':','')+'00';
    lines.push('BEGIN:VEVENT','UID:'+uid+'@study-plan.invalid','DTSTAMP:'+stamp,
      'DTSTART:'+start,'DURATION:PT'+minutes+'M','CLASS:PRIVATE',summary,'END:VEVENT');
  }
  lines.push('END:VCALENDAR','');
  return lines.join('\r\n');
}

function calendarPanel(parent){
  const windows=calendarWindows();
  if(!windows.length)return;
  const deadline=sessionState().schedule?.deadline;
  const panel=details(parent,'Export to calendar');
  panel.id='calendarPanel';
  panel.className='calendar-panel';
  add(panel,'p','sub','Choose dates and start times in your calendar’s local time. Leave a window blank to skip it. A prefilled date alone won’t create an event.');
  if(deadline)add(panel,'p','sub','Finish by the end of '+deadline+'.');
  if(windows.some(w=>w.started))add(panel,'p','sub','Lessons in progress count for their full planned time.');
  add(panel,'p','sub','Only the event title, times and durations go into the file. These edits won’t change your plan and clear when you leave this page.');
  const title=add(add(panel,'label','calendar-title','Event title'),'input');
  title.type='text';title.maxLength=100;title.autocomplete='off';
  title.value='Study session';
  const fields=windows.map((w,i)=>{
    const row=add(panel,'div','calendar-row');
    add(row,'strong','',w.label+' · '+w.minutes+' min'+(w.started?' · in progress':''));
    function field(type,name){
      const input=add(add(row,'label','',name),'input');
      input.type=type;
      input.setAttribute('aria-label',name+' for window '+(i+1)+' · '+w.label);
      return input;
    }
    const date=field('date','Date'),time=field('time','Start time');
    date.max=deadline||'9999-12-31';
    date.value=w.date;
    return {w,date,time};
  });
  const preview=add(panel,'div','calendar-preview');
  preview.id='calendarPreview';
  preview.setAttribute('aria-live','polite');
  const actions=add(panel,'div','actions');
  button(actions,'Review events',review,'btn alt');
  const saveFile=button(actions,'Download .ics',()=>{
    if(reviewed)download('study-sessions.private.ics',calendarFile(reviewed.title,reviewed.events),'text/calendar;charset=utf-8');
  });
  let reviewed=null;
  function reset(){
    reviewed=null;
    saveFile.disabled=true;
    preview.replaceChildren();
  }
  panel.oninput=reset;
  reset();
  function review(){
    reset();
    const issue=message=>add(preview,'p','feedback warm',message);
    const name=title.value.trim();
    if(!memoryText(name,100))return issue('Use a short event title on one line.');
    const events=[];
    let previousEnd=-Infinity;
    for(const {w,date,time} of fields){
      if(!time.value&&!time.validity.badInput&&!date.validity.badInput&&(!date.value||date.value===w.date))continue;
      if(!date.value||!time.value||!time.validity.valid||date.validity.badInput)
        return issue('Enter a date and time for '+w.label+' or clear both fields.');
      // Numeric HTML date and time inputs compare wall clocks even across
      // midnight, independent of the browser's offset and daylight saving.
      const start=date.valueAsNumber+time.valueAsNumber;
      if(start<previousEnd)return issue('Keep events in lesson order without overlap. Check '+w.label+'.');
      previousEnd=start+w.minutes*60000;
      if(deadline&&previousEnd>Date.parse(deadline)+86400000)
        return issue(w.label+' would finish after the deadline of '+deadline+'.');
      if(!date.validity.valid)return issue('Use a four-digit year for '+w.label+'.');
      events.push({date:date.value,time:time.value.slice(0,5),minutes:w.minutes});
    }
    if(!events.length)return issue('Choose a date and time for at least one study window.');
    add(preview,'h3','',name);
    for(const event of events)add(preview,'p','',event.date+' · '+event.time+' · '+event.minutes+' min');
    add(preview,'p','sub','Download the file, then import it yourself. Check the times before saving. Importing again can create duplicates.');
    reviewed={title:name,events};
    saveFile.disabled=false;
  }
}
