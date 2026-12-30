// Keep the clock out of the grading path. Save only completed, whole-second
// measurements, never a stream of events, timestamps or a running timer.
const studyPace=(()=>{
  const clocks=new WeakMap();
  let active=null;
  // A partially completed step restored from disk has an unknown start time.
  for(const state of snapshot.paths){
    const entry=state.log.find(row=>row&&!row.finished);
    if(entry&&(!entry.diagnostic||entry.diagnostic.route))
      clocks.set(entry.attempts[entry.unlocked],null);
  }
  function tick(pause=false){
    if(!active)return;
    const now=performance.now();
    if(active.since!==null){
      const gap=now-active.since;
      // Silent reading, working off screen and an abandoned tab can look
      // identical. Omit uncertain samples instead of reporting a short time.
      if(gap<0||gap>90000)active.valid=false;
      else active.elapsed+=gap;
    }
    active.since=pause||document.hidden||!document.hasFocus()||
      document.activeElement?.closest('.lesson-feedback')?null:now;
  }
  for(const event of ['pointerdown','keydown','input','wheel','touchmove'])
    document.addEventListener(event,()=>tick(),{passive:true,capture:true});
  document.addEventListener('visibilitychange',()=>tick());
  // Writing a note about a confusing question is not time spent solving it.
  for(const event of ['focusin','focusout'])document.addEventListener(event,e=>{
    if(e.target.closest('.lesson-feedback'))tick();
  });
  for(const event of ['blur','pagehide'])window.addEventListener(event,()=>tick(true));
  for(const event of ['focus','pageshow'])window.addEventListener(event,()=>tick());
  function leave(){
    tick(true);
    active=null;
  }
  function complete(){
    const clock=active;
    leave();
    if(!clock?.valid)return;
    const {task,result}=clock,seconds=Math.round(clock.elapsed/1000);
    if(seconds>=3&&seconds<=3600&&result.ok&&!result.shown&&!result.skipped&&
        !result.ungraded&&!sourceIssue(task))result.activeSeconds=seconds;
  }
  function comparable(task,other,a,reading){
    if(task.kind!==other.kind||!Number.isInteger(a.activeSeconds)||a.activeSeconds<3||
       a.activeSeconds>3600||!a.ok||a.skipped||a.shown||a.ungraded||sourceIssue(other))return false;
    if((a.hint&&!a.coach?.read)||a.coach?.borrowed||a.coach?.probe||a.coach?.comparedProbe)return false;
    if(Math.max(task.minutes,other.minutes)>1.5*Math.min(task.minutes,other.minutes))return false;
    return !!task.rehearsal===!!other.rehearsal&&!!task.caseUpdate===!!other.caseUpdate&&
      (!other.caseUpdate||caseAnswered(a))&&
      !!task.coach?.commitFirst===!!other.coach?.commitFirst&&
      !!task.coach?.transfer===!!other.coach?.transfer&&
      reading===!!a.coach?.read&&
      !!task.teaching===!!a.teaching?.seen?.length;
  }
  function forecast(panel,task,index,reading=!!task.coach?.reading){
    const times=[],entries=log(),first=sessionState().personalization?.clearedThrough||0;
    for(let i=current;i>=first&&times.length<7;i--){
      const row=entries[i];
      if(!row||path.lessons[i].mock)continue;
      const steps=resolvedSteps(i),offset=i?1:0;
      for(let j=(i===current?index-offset:steps.length)-1;j>=0&&times.length<7;j--){
        const a=row.attempts[j+offset];
        if(comparable(task,steps[j],a,reading))times.push(a.activeSeconds);
      }
    }
    if(times.length<3){
      if(reading)forecast(panel,task,index,false);
      return;
    }
    // A rough typical range, robust to a single unusually fast or slow task.
    const median=values=>{
      values.sort((a,b)=>a-b);
      const mid=Math.floor(values.length/2);
      return values.length%2?values[mid]:(values[mid]+values[mid-1])/2;
    };
    const center=median(times);
    const spread=Math.max(2,center*.2,median(times.map(t=>Math.abs(t-center))));
    if(spread>center/2)return;
    const unit=center<90?1:60,step=center<15?1:center<90?5:30;
    const low=Math.max(1,Math.floor((center-spread)/step)*step)/unit;
    const high=Math.ceil((center+spread)/step)*step/unit;
    const learning=reading?' including reading':task.coach?.reading?' without reading':task.teaching?' including the example':'';
    add(panel,'p','sub study-pace','Estimate · '+low+'–'+high+(unit===1?' sec':' min')+
      learning+' from '+times.length+' similar steps.');
  }
  function begin(panel,task,result,index,state){
    if(state.mock||path.lessons[current].mock||state.finished)return;
    if(task.kind==='reflect'){
      const samples=state.attempts.filter(a=>Number.isInteger(a.activeSeconds));
      if(!samples.length)return;
      const seconds=samples.reduce((sum,a)=>sum+a.activeSeconds,0);
      const total=seconds<90?seconds+' sec':Math.round(seconds/60)+' min';
      add(panel,'p','sub study-pace','About '+total+' across '+samples.length+
        (samples.length===1?' timed check.':' timed checks.')+' Include other study time in your lesson total.');
      return;
    }
    if(index!==state.unlocked||current>0&&index===0||result.skipped||result.ungraded||
       !['choice','answer','practice'].includes(task.kind)||sourceIssue(task))return;
    forecast(panel,task,index);
    if(!clocks.has(result))clocks.set(result,{task,result,since:null,elapsed:0,valid:true});
    active=clocks.get(result);
    tick();
  }
  // The workbook cannot distinguish time spent waiting for a reviewer from practice.
  function excludeReview(result){
    if(active?.result===result)active.valid=false;
  }
  return {begin,complete,leave,excludeReview};
})();
