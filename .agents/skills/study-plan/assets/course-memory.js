// Cross-course memory is a small, explicitly selected copy. Never read another
// course's storage, transfer its target IDs, or export an earlier import.
const memoryOutcomes={
  independent:'First answer correct without help', miss:'First answer missed',
  supported:'Help before answering', uncertain:'Marked unsure or guessing',
  reported:'Self-reported performance'
};
const memoryItems=()=>sessionState().memory?.items||[];
const memoryLimit=20;
function memoryTargets(active){
  const targets=new Map();
  for(const unit of active.lessons){
    const d=unit.diagnostic;
    for(const group of [unit.steps,d?.probes,d?.practice?.steps,d?.challenge?.steps]){
      for(const task of group||[]){
        if(!task.objectiveId)continue;
        if(!targets.has(task.objectiveId))targets.set(task.objectiveId,new Set());
        for(const option of task.teaching?.options||[])targets.get(task.objectiveId).add(option.method);
      }
    }
  }
  return targets;
}
function memoryFields(value,keys){
  return value&&typeof value==='object'&&!Array.isArray(value)&&
    Object.keys(value).length===keys.length&&keys.every(k=>Object.hasOwn(value,k));
}
function memoryText(value,limit){
  return typeof value==='string'&&value.length>0&&value.length<=limit&&value.trim()===value&&
    !/[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069\ud800-\udfff]/u.test(value);
}
// Files have no destination assignments. A saved path requires explicit bindings.
function checkMemory(data,active=null){
  const file=!active;
  if(!memoryFields(data,file?['version','format','items']:['version','items'])||
     (file&&data.format!=='study-plan-memory')||data.version!==1||!Array.isArray(data.items))
    return 'Choose a Study Plan memory file. A full profile or workbook contains different data.';
  if(!data.items.length||data.items.length>memoryLimit)return 'Keep between 1 and 20 items per path or file.';
  const targets=active&&memoryTargets(active),pinned=new Set(),seen=new Set();
  for(const item of data.items){
    const extra=file?[]:['target'];
    if(item?.kind==='preference'&&memoryFields(item,['kind','text'])){
      if(!memoryText(item.text,500))return 'Use one line of up to 500 characters for a preference.';
    }else if(item?.kind==='method'&&memoryFields(item,['kind','method',...extra])){
      if(typeof item.method!=='string'||!Object.hasOwn(methodNames,item.method))return 'Unknown teaching approach.';
    }else if(item?.kind==='evidence'&&memoryFields(item,['kind','label','outcome',...extra])){
      if(!memoryText(item.label,120)||typeof item.outcome!=='string'||!Object.hasOwn(memoryOutcomes,item.outcome))
        return 'Use a short skill label (up to 120 characters) and a recognized result.';
    }else return 'This file has an unexpected item or extra fields. Choose a new memory export.';
    if(!file&&item.kind!=='preference'&&item.target!==''){
      if(!targets.has(item.target))return 'Choose a skill here or select tutor context only.';
      if(item.kind==='method'){
        if(!targets.get(item.target).has(item.method))return 'Choose an available approach for this skill.';
        if(pinned.has(item.target))return 'Keep only one imported approach per skill. Forget the old one first to replace it.';
        pinned.add(item.target);
      }
    }
    const key=JSON.stringify([item.kind,item.text,item.method,item.label,item.outcome,item.target]);
    if(seen.has(key))return 'That item is already included. Choose each item once.';
    seen.add(key);
  }
  return '';
}
function memoryExport(items){
  return {format:'study-plan-memory',version:1,items};
}
function memoryCandidates(){
  const rows=[];
  const text=(sessionState().profile?.preferences||'').trim().replace(/[\r\n\t]+/g,' ');
  rows.push({item:{kind:'preference',text},title:'A learning preference'});
  for(const [key,method] of Object.entries(sessionState().teachingPreferences||{})){
    if(!rows.some(row=>row.item.method===method))
      rows.push({item:{kind:'method',method},title:methodNames[method]});
  }
  for(const {task,a,lesson,check} of profileRows().reverse()){
    const label=mapGoals.get(task.objectiveId)?.label||task.skill;
    if(!label)continue;
    let outcome=firstOutcome(task,a);
    if(!outcome)continue;
    if(outcome!=='reported'&&['unsure','guessing'].includes(a.confidence))outcome='uncertain';
    rows.push({item:{kind:'evidence',label:label.trim().replace(/[\r\n\t]+/g,' '),outcome},
      title:memoryOutcomes[outcome],source:'Lesson '+lesson+' · Check '+check,lesson,check});
  }
  return rows;
}
function memorySummary(item){
  if(item.kind==='preference')return item.text;
  if(item.kind==='method')return methodNames[item.method];
  return item.label+' · '+memoryOutcomes[item.outcome];
}
function memoryTargetName(key){
  if(!key)return 'Tutor context only';
  const goal=mapGoals.get(key);
  return goal.area+' · '+goal.label+' ('+key+')';
}
function memoryTitle(item){
  return {preference:'Learning preference',method:'Teaching approach',evidence:'Previous practice'}[item.kind];
}
function memoryButton(parent){
  button(parent,'Course memory',()=>memoryPage(),'btn alt');
}
function saveMemory(items,message){
  if(items.length)sessionState().memory={version:1,items};
  else delete sessionState().memory;
  save();
  memoryPage(message);
}
function memoryKept(parent){
  const items=memoryItems();
  if(!items.length)return;
  const kept=add(parent,'section','memory-current');
  add(kept,'h2','','Kept on this path');
  add(kept,'p','sub','Future tutor reviews include these items. Forgetting stops their inclusion. Earlier reviews, lesson text, files and backups stay as they were.');
  items.forEach((item,i)=>{
    const row=add(kept,'div','memory-kept');
    const info=add(row,'div');
    add(info,'div','label',memoryTitle(item));
    add(info,'strong','',memorySummary(item));
    add(info,'p','sub',memoryTargetName(item.target));
    if(item.target&&item.kind==='method'){
      const local=sessionState().teachingPreferences?.[item.target];
      add(info,'p','sub',local?'Your preference here takes priority.':'Starting suggestion only. Local practice guides later choices.');
    }else if(item.target)add(info,'p','sub','Try a fresh check here before drawing conclusions.');
    button(row,'Forget',()=>saveMemory(items.filter((_,j)=>i!==j),'Item forgotten on this path.'),'plain');
  });
  button(add(kept,'div','actions'),'Forget all',()=>{
    if(window.confirm('Forget all imported items on this path? Your original work and preferences here stay intact.'))
      saveMemory([],'All imported items forgotten on this path.');
  },'btn alt');
}

function memorySelection(parent,imports=null){
  const rows=imports?imports.map(item=>({item,title:memorySummary(item)})):memoryCandidates();
  const targets=memoryTargets(path);
  const title=add(parent,'h2','',imports?'Choose what to keep':'Choose what to take');
  add(parent,'p','sub',imports?
    'Only checked items will be added to this path and included when you request a tutor review. Existing choices stay intact.':
    'Check individual items. Edit the text to remove names, dates and private details. Nothing here changes your current profile.');
  if(!imports){
    const more=add(parent,'div','actions');
    button(more,'Add another preference',()=>{
      addChoice({item:{kind:'preference',text:''},title:'Another learning preference'}).focus();
    },'plain');
    const options=details(more,'Add a teaching approach');
    const available=add(options,'div','actions');
    for(const [method,name] of Object.entries(methodNames)){
      if(rows.some(row=>row.item.method===method))continue;
      button(available,name,event=>{
        event.currentTarget.disabled=true;
        addChoice({item:{kind:'method',method},title:name}).focus();
      },'btn alt');
    }
    if(!available.children.length)options.remove();
  }
  const layout=add(parent,'div','memory-grid');
  const list=add(layout,'div');
  const choices=[];
  function addChoice(row){
    const {item}=row;
    const card=add(list,'div','memory-row');
    add(card,'div','label',[memoryTitle(item),row.source].filter(Boolean).join(' · '));
    const label=add(card,'label','memory-pick');
    const check=add(label,'input');
    check.type='checkbox';
    add(label,'span','',row.title);
    let edit,target;
    if(!imports&&item.kind!=='method'){
      const prefs=item.kind==='preference';
      const field=add(card,'label','',prefs?'What helps you learn?':'Skill label to share');
      edit=add(field,prefs?'textarea':'input');
      edit.value=prefs?item.text:item.label;
      edit.maxLength=prefs?500:120;
      if(prefs)edit.placeholder='For example, give me a quiet minute to try before offering a hint.';
    }
    if(imports&&item.kind!=='preference'){
      const field=add(card,'label','','How should this path use it?');
      target=add(field,'select');
      add(target,'option','','Choose where it belongs').value='';
      add(target,'option','','Tutor context only').value='*';
      for(const [id,methods] of targets){
        if(item.kind==='method'&&!methods.has(item.method))continue;
        add(target,'option','',memoryTargetName(id)).value=id;
      }
      if(target.options.length===2)
        add(card,'p','sub','This path has no matching activity. You can still share it with your tutor.');
      target.disabled=true;
      check.onchange=()=>{target.disabled=!check.checked;refresh()};
      target.onchange=refresh;
    }else check.onchange=refresh;
    if(edit)edit.oninput=refresh;
    choices.push({row,check,edit,target});
    return check;
  }
  rows.forEach(addChoice);
  const side=add(layout,'aside','memory-preview');
  add(side,'div','label',imports?'Adding to this path':'Private JSON file');
  const count=add(side,'h3');
  const summary=add(side,'div');
  const json=imports?details(side,'Inspect selected data'):side;
  const preview=add(json,'pre');
  preview.id='memoryPreview';
  add(side,'p','sub',imports?
    'This saves a copy here. Nothing goes to a model until you request a review. Imported practice never earns credit.':
    'The downloaded file is plain text. It leaves out answers, course files, schedules, tutor comments and prior imports.');
  const error=add(side,'p','memory-error');
  error.setAttribute('role','status');
  const apply=button(add(side,'div','actions'),imports?'Keep selected':'Download selected',()=>{
    const result=refresh();
    if(!result)return;
    if(imports){
      saveMemory(result.items,'Selected items kept for this path. No review was requested.');
      return;
    }
    // An eligible source can expire while the selection window is open.
    const now=memoryCandidates();
    if(choices.some(({row,check})=>check.checked&&row.lesson&&
       !now.some(r=>r.lesson===row.lesson&&r.check===row.check&&r.item.outcome===row.item.outcome))){
      error.textContent='One result is no longer available. Cancel and prepare a fresh export.';
      return;
    }
    download('study-plan-memory.private.json',preview.textContent);
  });
  button(add(side,'div','actions'),'Cancel',()=>memoryPage(),'plain');
  function refresh(){
    const selected=[];
    let missing=false;
    for(const {row,check,edit,target} of choices){
      if(!check.checked)continue;
      const item={...row.item};
      if(edit)item[item.kind==='preference'?'text':'label']=edit.value.trim();
      if(target){
        if(!target.value)missing=true;
        else item.target=target.value==='*'?'':target.value;
      }
      selected.push(item);
    }
    count.textContent=selected.length+(imports?' of '+rows.length:'')+' selected';
    const result=imports?{version:1,items:[...memoryItems(),...selected]}:memoryExport(selected);
    const problem=!selected.length?'':missing?'Choose a destination for each checked item.':checkMemory(result,imports?path:null);
    error.textContent=problem;
    apply.disabled=!selected.length||!!problem;
    summary.replaceChildren();
    if(imports)for(const item of selected){
      const line=add(summary,'div','memory-line');
      add(line,'strong','',memorySummary(item));
      add(line,'p','sub',item.kind!=='preference'&&item.target===undefined?'Choose a destination':memoryTargetName(item.target));
    }
    preview.textContent=selected.length?JSON.stringify(imports?{version:1,items:selected}:result,null,2):'Nothing selected yet.';
    return apply.disabled?null:result;
  }
  refresh();
  title.tabIndex=-1;
  title.focus({preventScroll:true});
  title.scrollIntoView({block:'start'});
}
function memoryPage(message=''){
  screen('history');page='profile';save();
  const root=add(view,'section','memory-page');
  const header=add(root,'div','profile-row');
  add(header,'div','label','Learner profile   /   '+path.name);
  button(header,'← Back to profile',()=>profilePage(),'plain');
  add(root,'h1','','Course memory');
  add(root,'p','lead','Bring a few useful details to a new course. You choose every item, in both directions.');
  const status=add(root,'p','memory-status',message);
  status.id='memoryStatus';status.setAttribute('role','status');
  const actions=add(root,'div','memory-actions');
  const receive=add(actions,'section');
  add(receive,'div','label','Into this path');
  add(receive,'h2','','Review a file');
  add(receive,'p','sub','Preview a private memory file on this device. Opening it saves nothing.');
  const fileLabel=add(receive,'label','','Choose a memory file');
  const input=add(fileLabel,'input');
  input.type='file';input.id='memoryFile';input.accept='.json,application/json';
  const send=add(actions,'section');
  add(send,'div','label','Out of this path');
  add(send,'h2','','Make a copy');
  add(send,'p','sub','Pick a preference, teaching approach or practice result to take with you.');
  const selection=add(root,'div','memory-selection');
  const current=add(root,'div');
  memoryKept(current);
  if(!memoryItems().length)add(current,'p','sub','No imported items. Courses never share data automatically.');
  add(current,'p','sub','A full workbook backup includes all paths and their imported items. Use a memory file for selective sharing.');
  let generation=0;
  function clear(){
    generation++;
    selection.replaceChildren();
    status.textContent='';
    current.hidden=false;
  }
  button(add(send,'div','actions'),'Prepare export',()=>{
    clear();input.value='';current.hidden=true;memorySelection(selection);
  });
  input.onchange=async()=>{
    clear();
    const file=input.files[0],ticket=generation;
    if(!file)return;
    if(file.size>65536){status.textContent='Choose a memory file of 64 KB or less.';return}
    let data;
    try{
      const bytes=await file.arrayBuffer();
      data=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
    }catch{
      if(ticket===generation)status.textContent='Unable to read this file. Choose a valid JSON memory export.';
      return;
    }
    if(ticket!==generation||!root.isConnected)return;
    const problem=checkMemory(data);
    if(problem){status.textContent=problem;return}
    current.hidden=true;
    memorySelection(selection,data.items);
  };
  focusTitle();
}
