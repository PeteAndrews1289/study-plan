// The local server and the portable workbook use the same tutor instructions.
// No hidden key, course profile, unsent draft feedback or future task enters the request.
const reasoningPacket=__SOCRATIC_PACKET__;
function dialogueContext(task,a,reasoning,previous,revised=false){
  const data={prompt:task.prompt,reasoning,previous};
  if(revised)data.revised=true;
  if(task.code!==undefined)data.code=task.code;
  if(task.kind==='choice')data.choices=task.choices;
  if(task.caseUpdate&&a.decisionLocked){
    data.caseUpdate=task.caseUpdate;
    if(a.initialDecision)data.initialDecision=a.initialDecision;
  }
  return data;
}
function groundedQuestion(data,value){
  if(!value||typeof value!=='object'||Array.isArray(value)||
     Object.keys(value).sort().join(',')!=='focus,question,quote')return false;
  const {focus,quote,question}=value;
  if(focus==='done')return quote===''&&question==='';
  const plain=(text,n)=>typeof text==='string'&&text&&text.length<=n&&text===text.trim()&&
    !/[\p{Cc}\p{Cf}\p{Cs}\u2028\u2029]/u.test(text)&&
    !/(?:[a-z][a-z0-9+.-]*:\/\/|www\.|mailto:|javascript:|data:text\/|<\/?[a-z!][^>]*>|\]\s*\()/i.test(text);
  const normalize=s=>s.toLowerCase().trim().replace(/\s+/g,' ');
  const seen=[data.prompt,data.caseUpdate?.prompt,...data.previous.map(t=>t.question)];
  return ['clarify','assumption','evidence','counterexample','transfer'].includes(focus)&&
    plain(quote,160)&&data.reasoning.includes(quote)&&plain(question,360)&&
    /^[^?？؟]+[?？؟]$/.test(question)&&/[\p{L}\p{N}]/u.test(question)&&
    !seen.some(text=>text&&normalize(text)===normalize(question));
}
// Called before the page has finished initializing when opening a saved file.
function validDialogue(unit,entry,k,offset,a){
  const route=entry.diagnostic?.route;
  if(unit.mock||k<offset||k>entry.unlocked||entry.diagnostic&&!route)return false;
  const steps=route==='practice'||route==='challenge'?unit.diagnostic[route].steps:unit.steps;
  const task=steps[k-offset],turns=a.dialogue;
  if(!task||task.rehearsal||task.caseUpdate&&!a.decisionLocked||task.teaching&&!a.teaching?.done||
     task.coach?.commitFirst&&!a.coach?.options||a.hint!==true||a.hintAfter!==0||
     !Array.isArray(turns)||!turns.length||turns.length>2)return false;
  const open=task.kind==='practice';
  if(task.learning?.purpose==='recall'||!open&&!['answer','choice'].includes(task.kind))return false;
  const field=(s,max)=>typeof s==='string'&&s.length<=max&&!/[\uD800-\uDFFF]/u.test(s);
  return turns.every((t,i)=>{
    const revised=i===1&&t?.revised===true;
    if(!t||Object.keys(t).length!==(revised?6:5)||t.focus==='done'||!field(t.reply,2000)||
       !field(t.reasoning,i&&!revised?2000:open?14000:1800)||!t.reasoning.trim()||
       i&&(revised?t.reasoning.trim()===turns[0].reasoning.trim():t.reasoning!==turns[0].reply))return false;
    return groundedQuestion(dialogueContext(task,a,t.reasoning,turns.slice(0,i)),
      {focus:t.focus,quote:t.quote,question:t.question});
  });
}
function dialogueHistory(parent,a){
  const history=details(parent,'Your reasoning with a tutor · ungraded');
  history.className='coach-private socratic-history';
  add(history,'strong','','Before the first question');
  add(history,'p','',a.dialogue[0].reasoning);
  for(const t of a.dialogue){
    if(t.revised){
      add(history,'strong','','Revised answer before the second question');
      add(history,'p','',t.reasoning);
    }
    add(history,'strong','',t.question);
    add(history,'p','',t.reply||'No written reply');
  }
}
function reasoningDialogue(field,task,a,index,lockPrediction,parent=field.parentElement.parentElement){
  const closed=()=>a.tries.length||a.shown||a.ok||a.compared||a.criteria.length||a.ungraded;
  const inline=!field;
  function history(){
    if(a.dialogue)dialogueHistory(parent,a);
    if(inline&&a.reasoning?.trim()){
      const saved=details(parent,'Explanation at check · ungraded');
      saved.className='coach-private';
      add(saved,'p','output',a.reasoning);
    }
  }
  if(closed()||index!==log()[current].unlocked){
    history();
    return;
  }
  const box=details(parent,'Test my reasoning');
  box.className='socratic coach-private';
  const body=add(box,'div','socratic-body');
  const status=add(box,'p','socratic-status');
  status.setAttribute('role','status');
  const available=()=>box.isConnected&&!closed()&&!sourceIssue(task);
  let local=null,busy=false,epoch=0,manual,ask,prepare,pick,target;
  const changed=()=>a.dialogue?.length===1&&field.value.trim()&&field.value.trim()!==a.dialogue[0].reasoning.trim();
  const revised=()=>!!changed()&&(!a.dialogue[0].reply.trim()||pick?.value==='revision');
  const latest=()=>!a.dialogue||revised()?field.value:a.dialogue.at(-1).reply;
  const context=()=>dialogueContext(task,a,latest(),a.dialogue||[],revised());
  function refresh(){
    if(!field)return;
    if(pick){
      const both=!!(changed()&&a.dialogue[0].reply.trim());
      pick.parentElement.hidden=!both;
      if(!both)pick.value='reply';
      target.hidden=both;
      target.textContent=revised()?'Next question about your revised answer.':
        a.dialogue[0].reply.trim()?'Next question about your reply.':'Write a reply or revise your answer to ask one more question.';
    }
    const disabled=busy||!latest().trim();
    if(prepare)prepare.disabled=disabled;
    if(ask)ask.disabled=disabled||!canStore||pending||writing||reviewSending||reviewStatus.state==='running';
  }
  box.refreshAvailability=refresh;
  function edited(){
    epoch++;
    if(manual?.childElementCount){
      manual.replaceChildren();
      status.textContent='Your draft changed. Prepare a fresh request to use another assistant.';
    }else if(!busy)status.textContent='';
    refresh();
  }
  field?.addEventListener('input',edited);
  function showQuestion(t,last){
    const section=add(body,'section');
    add(section,'p','sub',t.revised?'From your revised answer':'You wrote');
    add(section,'blockquote','',t.quote);
    const q=add(section,'p','socratic-question',t.question);
    if(last){
      const label=add(section,'label','','Your reply · optional');
      const reply=add(label,'textarea','socratic-reply personal');
      reply.rows=2;reply.maxLength=2000;reply.value=t.reply;
      reply.placeholder='Explain your reasoning or describe what you would check.';
      reply.oninput=()=>{t.reply=reply.value;edited();save()};
      if(a.dialogue.length===2)add(section,'p','sub','You can still revise your answer above before checking it.');
    }else add(section,'p','output',t.reply);
    return q;
  }
  function accept(value,data,stamp){
    if(!available())return;
    if(stamp!==epoch||data.reasoning!==latest()){
      status.textContent='The draft changed. Ask again using your latest reasoning.';
      return;
    }
    if(!groundedQuestion(data,value)){
      status.textContent='Use one short question with an exact quote from your latest explanation. Check the response format or keep working.';
      return;
    }
    if(value.focus==='done'){
      manual.replaceChildren();
      status.textContent='No further question suggested. Continue with your answer or use the lesson help.';
      return;
    }
    lockPrediction();
    a.hint=true;a.hintAfter=0;
    (a.dialogue??=[]).push({...value,reasoning:data.reasoning,reply:'',...(data.revised?{revised:true}:{})});
    epoch++;
    save();
    draw(true);
  }
  function handoff(){
    if(busy||!available()||!latest().trim())return;
    studyPace.excludeReview(a);
    const data=context(),stamp=epoch;
    manual.replaceChildren();
    status.textContent='';
    const request=add(add(manual,'label','','Review this request before sharing it with your assistant.'),'textarea','tutor-request');
    request.readOnly=true;
    request.value=JSON.stringify({...reasoningPacket,evidence:data},null,2);
    button(manual,'Copy request',async()=>{
      try{
        await navigator.clipboard.writeText(request.value);
        if(request.isConnected)status.textContent='Request copied. Paste it into your assistant.';
      }catch{
        request.select();
        status.textContent='The request is selected. Use your device’s copy command.';
      }
    },'plain');
    const response=add(add(manual,'label','','Paste the JSON response from your assistant'),'textarea','tutor-response');
    response.rows=3;response.maxLength=4096;
    button(manual,'Use this question',()=>{
      let value;
      try{
        // A chat assistant may wrap its one object in a Markdown code block.
        const text=response.value.trim();
        const raw=text.match(/^\x60{3}(?:json)?[ \t]*\n([\s\S]*)\n\x60{3}$/i)?.[1]??text;
        value=JSON.parse(raw);
        // JSON.parse keeps the last duplicate. A valid reply has exactly three
        // string keys and three string values, even with escaped quotes.
        if(raw.match(/"(?:[^"\\]|\\.)*"/g)?.length!==6)throw new Error();
      }catch{status.textContent='Paste one JSON object from your assistant with just focus, quote and question.';return}
      accept(value,data,stamp);
    },'btn alt');
    request.focus();
    request.select();
  }
  async function connected(){
    refresh();
    if(!available()||busy||!ask||ask.disabled)return;
    const data=context(),stamp=epoch,revision=snapshot.revision;
    busy=true;
    manual.replaceChildren();refresh();
    studyPace.excludeReview(a);
    status.textContent='Waiting for one question. You can continue without it.';
    const controller=new AbortController();
    const timer=setTimeout(()=>controller.abort(),250000);
    try{
      const r=await fetch('socratic',{method:'POST',cache:'no-store',signal:controller.signal,
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({version:edition,revision,path:snapshot.active,lesson:current,step:index,
          ...(data.revised?{revised:1}:{})})});
      if(!r.ok)throw new Error();
      const value=await r.json();
      if(!available())return;
      if(snapshot.revision!==revision||pending||writing||!canStore){
        status.textContent='The saved work changed. Ask again when saving finishes.';
        return;
      }
      accept(value,data,stamp);
    }catch{
      if(available())status.textContent='No question added. Check your connection and saved work, use another assistant or continue.';
    }finally{
      clearTimeout(timer);busy=false;refresh();
    }
  }
  function draw(focus=false){
    body.replaceChildren();status.textContent='';
    ask=prepare=manual=pick=target=null;
    const turns=a.dialogue||[];
    const note=turns.length?'Guided practice · You can check your answer at any time.':
      'Explain your answer above. A question can test a sound idea too. Receiving one counts as help.';
    add(body,'p','sub',note);
    let title;
    turns.forEach((t,i)=>{title=showQuestion(t,i===turns.length-1)});
    if(turns.length===1){
      target=add(body,'p','sub');
      pick=add(add(body,'label','','Base the next question on'),'select','socratic-source');
      add(pick,'option','','My reply').value='reply';
      add(pick,'option','','My revised answer').value='revision';
      pick.onchange=edited;
    }
    if(turns.length<2){
      const what='the task, visible records and your reasoning'+(turns.length?' including the first exchange':'');
      if(local){
        const name=local.provider==='Codex'?'Codex':local.provider?'the adapter “'+local.provider+'”':'your configured reviewer';
        add(body,'p','sub','Ask my tutor sends '+what+' to '+name+'. '+
          (local.provider==='Codex'?'Uses your Codex allowance.':'May use a model service and incur charges.'));
      }else add(body,'p','sub','Use your own assistant. Nothing is sent automatically.');
      const controls=add(body,'div','actions');
      if(local)ask=button(controls,'Ask my tutor',connected);
      prepare=button(controls,'Prepare a request',handoff,local?'plain':'btn alt');
      manual=add(body,'div','socratic-manual');
      refresh();
    }
    if(focus&&title){
      box.open=true;
      title.tabIndex=-1;title.focus({preventScroll:true});
      title.parentElement.scrollIntoView({block:'nearest'});
    }
  }
  box.ontoggle=async()=>{
    if(!box.open||body.childElementCount)return;
    if(!field){
      field=userField(box,a,'reasoning','What do you think, and why?',
        'Give your proposed answer and one detail that led you there.',3);
      box.insertBefore(field.parentElement,body);
      field.addEventListener('input',edited);
    }
    draw();
    if(!linked||!canStore)return;
    try{
      const response=await syncReceipt('review');
      if(!available()||!['ready','failed'].includes(response.data?.state))return;
      local=response.data;
      if(!manual?.childElementCount)draw();
    }catch{ /* The portable request remains available. */ }
  };
  if(a.dialogue||inline&&a.reasoning)box.open=true;
  return ()=>{
    field?.removeEventListener('input',edited);
    box.remove();
    history();
  };
}
