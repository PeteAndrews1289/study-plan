// Presentation is separate from attempts. These tools never run course code or mark an answer.
function lessonStyle(subject){
  return ['code','language','art','math','interview','story'].includes(subject)?subject:'reading';
}

function lessonCode(parent,source,active=false){
  if(course.subject!=='code')return add(parent,'pre','',source);
  const lines=source.split('\n');
  // A revealed statement can span multiple lines. Earlier callers mark only the last one.
  const count=active===true?1:Math.min(lines.length,Math.max(0,Number(active)));
  const start=lines.length-count;
  const sheet=add(parent,'figure','listing');
  const title=add(sheet,'figcaption');
  add(title,'span','','Source code');
  const range=count>1?'Follow lines '+(start+1)+'–'+lines.length:'Follow line '+lines.length;
  add(title,'span','',count?range:lines.length+(lines.length===1?' line':' lines'));
  const pre=add(sheet,'pre','program');
  pre.style.setProperty('--digits',Math.max(2,String(lines.length).length));
  lines.forEach((text,i)=>{
    const line=add(pre,'span',i>=start?'active-line':'');
    line.dataset.line=i+1;
    if(i===start)line.setAttribute('aria-current','step');
    // Keep every character, including whitespace. Colour only unambiguous literals.
    for(const part of text.split(/("[^"\n]*"|'[^'\n]*'|\b\d+(?:\.\d+)?\b)/g)){
      if(/^["']/.test(part))add(line,'span','string',part);
      else if(/^\d/.test(part))add(line,'span','number',part);
      else line.append(part);
    }
    if(i+1<lines.length)pre.append('\n');
  });
  return pre;
}

function typeExperiment(parent){
  const lab=add(parent,'section','type-lab');
  add(lab,'h3','','What the quotes change');
  add(lab,'p','','Move either slider to compare repeating text and multiplying a number.');
  const controls=add(lab,'div','lab-controls');
  function control(name,initial,max){
    const label=add(controls,'label','',name);
    const slider=add(label,'input');
    slider.type='range';slider.min='1';slider.max=max;slider.value=initial;
    slider.setAttribute('aria-label',name);
    const value=add(label,'span');
    slider.oninput=()=>{value.textContent=slider.value;update()};
    value.textContent=initial;
    return slider;
  }
  const amount=control('Value',30,99),count=control('Copies',2,5);
  const output=add(lab,'output');
  output.setAttribute('aria-label','Repeating text and multiplying a number');
  output.setAttribute('aria-atomic','true');
  function update(){
    output.replaceChildren();
    const a=amount.value,n=count.valueAsNumber;
    for(const [name,input,result] of [['Text','"'+a+'"','"'+a.repeat(n)+'"'],['Number',a,amount.valueAsNumber*n]]){
      const row=add(output,'span');
      add(row,'span','',name);
      add(row,'code','',input+' * '+n);
      add(row,'code','expansion','= '+Array(n).fill(input).join(' + '));
      add(row,'code','answer','= '+result);
    }
  }
  update();
}

function phraseBook(parent,task,shown){
  const book=add(parent,'div','phrasebook');
  const [phrase,explain,cue]=shown.at(-1);
  const coffee=task.figure==='coffee';
  const tab=add(book,'div','phrase-tab');
  add(tab,'span','',coffee?'At the counter':'Phrasebook');
  add(tab,'span','','Phrase '+shown.length+' of '+task.lines.length);
  const entry=add(book,'div','phrase-entry');
  if(coffee){
    const cloth=add(entry,'div','countertop');
    cloth.append(byId('cafe-engraving').content.cloneNode(true));
  }
  const words=add(entry,'div','phrase-words');
  const line=add(words,'p','utterance',phrase);
  line.dir='auto';
  const blank=add(words,'p','prompt-cue','Say it from memory');
  blank.hidden=true;
  const translation=add(words,'p','translation',cue);
  translation.dir='auto';
  const flip=button(words,'Hide phrase',()=>{
    const hidden=!line.hidden;
    line.hidden=explanation.hidden=hidden;
    if(review)review.hidden=hidden;
    blank.hidden=!hidden;
    flip.textContent=hidden?'Show phrase':'Hide phrase';
    flip.setAttribute('aria-expanded',String(!hidden));
  },'plain');
  flip.setAttribute('aria-expanded','true');
  const explanation=add(book,'p','phrase-note',explain);
  let review;
  if(shown.length>1){
    review=details(book,'Earlier phrases');
    for(const [text,,meaning] of shown.slice(0,-1)){
      const row=add(review,'p');
      add(row,'strong','',text).dir='auto';
      add(row,'span','',meaning).dir='auto';
    }
  }
}

function showDocument(parent,task,shown){
  const doc=task.documents[shown.length-1];
  const [observation,explanation,takeaway]=shown.at(-1);
  const panel=parent.closest('article');
  const desk=panel.closest('.lesson');
  desk.classList.add('with-document');
  desk.querySelector('figure.source-print')?.remove();
  const figure=make('figure','source-print');
  const art=byId('document-'+doc.art);
  if(art)figure.append(art.content.cloneNode(true));
  const caption=add(figure,'figcaption');
  caption.id='record-caption';
  add(caption,'span','','Fig. '+shown.length);
  add(caption,'em','',doc.caption).dir='auto';
  panel.before(figure);
  figure.dataset.paper=doc.art;
  const mark=figure.querySelector('[data-mark]');
  if(mark&&doc.mark){
    mark.textContent=doc.mark;
    // When the active typeface is wide, omit the duplicate instead of clipping it.
    const max={envelope:76,notebook:172,ledger:244,ticket:286,specimen:262};
    if(mark.getComputedTextLength()>max[doc.art])mark.textContent='';
  }
  panel.querySelector('h1').textContent=doc.title;
  panel.querySelector('h1').setAttribute('aria-describedby',caption.id);
  const label=panel.querySelector('.label');
  label.textContent='Record '+shown.length+' of '+task.documents.length+'   /   '+duration(task.minutes)+' total';
  const record=add(parent,'div','reading-desk');
  record.setAttribute('aria-live','polite');
  add(record,'blockquote','',observation).dir='auto';
  add(record,'p','',doc.question).dir='auto';
  const note=details(record,'Read the note');
  note.className='reveal-note';
  add(note,'strong','',takeaway).dir='auto';
  add(note,'p','',explanation).dir='auto';
  if(shown.length>1){
    const older=details(parent,'Earlier records');
    older.className='prior-records';
    for(const [line,reason,result] of shown.slice(0,-1)){
      add(older,'p','',line).dir='auto';
      const note=details(older,'Read the note');
      add(note,'strong','',result).dir='auto';
      add(note,'p','',reason).dir='auto';
    }
  }
}

function showTrace(parent,task,count){
  const shown=task.lines.slice(0,count);
  const [,explain,value]=shown.at(-1);
  if(task.documents)return showDocument(parent,task,shown);
  if(task.visual){
    const guide=add(parent,'div','trace instrument-step');
    guide.setAttribute('aria-live','polite');
    add(guide,'strong','',shown.at(-1)[0]);
    if(typeof renderVisual==='function')renderVisual(parent,task.visual,count,task.lines.length);
    const note=details(parent,'See the explanation');
    note.className='instrument-note';
    add(note,'p','',explain+' '+value);
    return;
  }
  const style=lessonStyle(course.subject);
  if(task.figure==='coffee'||(style==='language'&&!task.figure&&!task.reveal))return phraseBook(parent,task,shown);
  if(task.figure==='mug-rim')drawEllipseStudy(parent,count);
  if(style==='code')lessonCode(parent,shown.map(row=>row[0]).join('\n'),shown.at(-1)[0].split('\n').length);
  else if(['art','interview','math','story'].includes(style)){
    const steps=add(parent,'ol','work-lines');
    for(const [item] of shown)add(steps,'li','',item);
  }else{
    const list=add(parent,'ol');
    for(const [item] of shown)add(list,'li','',item);
  }
  if(task.reveal==='on-request'){
    parent=details(parent,style==='code'?'Trace this line':'See the explanation');
    parent.className='reveal-note';
    if(task.revealParts&&course.illustration?.version===1)showBookplate(parent,task.revealParts[count-1]);
  }
  const trace=add(parent,'div','trace');
  trace.setAttribute('aria-live','polite');
  add(trace,'strong','',value);
  add(trace,'p','',explain);
  if(task.figure==='text-times-number'&&shown.length===task.lines.length)typeExperiment(parent);
}

function drawEllipseStudy(parent,shown){
  const study=add(parent,'div','rim-study');
  function mark(tag,attrs={},host=svg){
    const node=document.createElementNS('http://www.w3.org/2000/svg',tag);
    for(const [key,value] of Object.entries(attrs))node.setAttribute(key,value);
    host.append(node);
    return node;
  }
  const svg=mark('svg',{viewBox:'0 0 300 168',role:'img',fill:'none',stroke:'currentColor',
    'stroke-linejoin':'round','stroke-linecap':'round'},study);
  const label=add(study,'label','','Eye height');
  const input=add(label,'input');
  input.type='range';input.min=6;input.max=65;
  input.value=parent.dataset.eyeHeight||15;
  input.setAttribute('aria-label','Eye height');
  const value=add(label,'span');
  function draw(){
    parent.dataset.eyeHeight=input.value;
    const a=input.valueAsNumber*Math.PI/180,s=Math.sin(a),c=Math.cos(a);
    const radius=58,rise=radius*s,h=92*c,ratio=Math.round(100*s);
    const height=ratio+'% as high as it is wide';
    value.textContent=input.value+'°';
    input.setAttribute('aria-valuetext',input.value+' degrees above the rim. The oval is '+height+'.');
    svg.setAttribute('aria-label','Mug seen from above. The rim is '+height+'. '+
      ['Two dots set its width.','Four dots set its width and height.','An oval passes through all four dots.'][shown-1]);
    svg.replaceChildren();
    const g=mark('g',{transform:`translate(134 ${82-h/2})`});
    const line=(d,attrs={})=>mark('path',{d,...attrs},g);
    const oval=(rx,ry,attrs={})=>mark('ellipse',{rx,ry,...attrs},g);
    const clay='#af492b',glaze='#fffaf0';
    // Orthographic projection keeps the circular width constant as the eye rises.
    oval(67,46*s+3,{cx:14,cy:h+5*c,fill:'#534838',stroke:'none',opacity:.11});
    line(`M-87 ${h+4*c}l174 -1m-20 3l34 -1`,{opacity:.24});
    line('M55 19C104 -4 112 27 100 47Q91 62 67 72Q60 75 53 82L53 66C83 56 111 11 56 31Z',
      {transform:`scale(1 ${c})`,fill:glaze,'stroke-width':1.5});
    line('M67 67Q96 50 100 36M62 21Q84 12 94 18',{transform:`scale(1 ${c})`,opacity:.4});
    line(`M-49 ${h-2*c}v${6*c}a49 ${49*s} 0 0 0 98 0v${-6*c}`,{fill:'#d0c6b4'});
    line(`M-58 0L-53 ${h}a53 ${53*s} 0 0 0 106 0L58 0`,
      {fill:glaze,'stroke-width':1.5});
    for(let x=26;x<53;x+=3){
      const y=Math.sqrt(radius**2-x*x)*s;
      const bottom=h+Math.sqrt(53**2-(x-4)**2)*s-3;
      line(`M${x} ${y+(bottom-y)*(53-x)/31}L${x-4} ${bottom}`,{opacity:.29,'stroke-width':.8});
    }
    line(`M-55 2l4 ${h-5*c}M-43 ${h+20*s-2*c}q22 ${29*s} 48 ${28*s}`,{opacity:.36});
    oval(radius,rise,{fill:glaze,'stroke-width':1.5});
    oval(54,54*s,{fill:'#ebe3d4',opacity:.8});
    line(`M-51 ${-12*s}A54 ${53*s} 0 0 1 52 ${-16*s}`,{opacity:.42,'stroke-width':2});
    line('M-90 0H90',{stroke:clay,'stroke-dasharray':'5 4',opacity:.62});
    const dots=[[-radius,0],[radius,0]];
    if(shown>=2){
      line(`M0 ${-rise-9}V${rise+9}`,{stroke:clay,'stroke-dasharray':'5 4',opacity:.62});
      dots.push([0,-rise],[0,rise]);
    }
    if(shown>=3)oval(radius,rise,{stroke:clay,'stroke-width':2});
    for(const [cx,cy] of dots)mark('circle',{cx,cy,r:3.8,fill:clay,stroke:glaze},g);
  }
  input.oninput=draw;
  draw();
}
