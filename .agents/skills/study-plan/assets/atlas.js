// Geography comes exclusively from the compiler. Interaction stays local.
function renderAtlas(parent,spec,plan,positions){
  const places=plan.frames;
  const start=()=>({selected:0,origin:0,zoom:1,cx:400,cy:240});
  const state=positions.get(spec)??start();
  positions.set(spec,state);
  const coord=(v,axis,precision=2)=>{
    const n=Number(Math.abs(v).toFixed(precision));
    const suffix=n===0||n===180?'':(axis==='lon'?(v<0?'W':'E'):(v<0?'S':'N'));
    return n.toFixed(precision)+'°'+suffix;
  };
  const distance=(n,same)=>same?'Origin':(n===0?'<1':n.toLocaleString('en-US'))+' km';
  const title=p=>{
    if(!places.some(q=>q!==p&&q.name===p.name))return p.name;
    if(!places.some(q=>q!==p&&q.name===p.name&&q.country===p.country))return p.name+', '+p.country;
    return p.name+', '+(p.region&&!places.some(q=>q!==p&&q.name===p.name&&q.region===p.region)?p.region:p.id);
  };
  const figure=add(parent,'figure','explorer atlas');
  const caption=add(figure,'figcaption','visual-heading');
  add(caption,'strong','',spec.title);
  const toolbar=add(caption,'div','atlas-zoom');
  const reset=button(caption,'Reset',()=>{Object.assign(state,start());paint()},'visual-reset');
  reset.setAttribute('aria-label','Reset map');
  const surface=add(figure,'div','atlas-surface');
  surface.tabIndex=0;
  surface.setAttribute('role','group');
  surface.setAttribute('aria-label',spec.description+' Select a place here or in the list. When zoomed, use arrow keys to pan. Home fits all places.');
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.setAttribute('aria-hidden','true');
  surface.append(svg);
  // The path contains only atlas vertices in tenths of a viewBox unit.
  const land=document.createElementNS(svg.namespaceURI,'path');
  land.setAttribute('transform','scale(.1)');
  land.setAttribute('fill-rule','evenodd');
  land.setAttribute('d',plan.land);
  svg.append(land);
  const grid=add(surface,'div','atlas-grid');
  const poleMasks=[add(surface,'span','atlas-mask'),add(surface,'span','atlas-mask')];
  grid.setAttribute('aria-hidden','true');
  const north=add(surface,'div','atlas-north','N');
  north.setAttribute('aria-hidden','true');
  const pins=places.map((p,i)=>{
    const b=button(surface,'',()=>choose(i),'atlas-pin');
    b.setAttribute('aria-label','Locate '+title(p));
    add(b,'span','',i+1);
    const label=add(surface,'span','atlas-name',title(p));
    label.setAttribute('aria-hidden','true');
    return {b,label};
  });
  add(surface,'span','atlas-credit','Natural Earth');
  const minus=button(toolbar,'−',()=>zoom(.5),'atlas-tool');
  const plus=button(toolbar,'+',()=>zoom(2),'atlas-tool');
  minus.setAttribute('aria-label','Zoom out');
  plus.setAttribute('aria-label','Zoom in');
  const fit=button(toolbar,'Fit',()=>{Object.assign(state,{zoom:1,cx:400,cy:240});draw()},'atlas-tool');
  fit.setAttribute('aria-label','Fit all places');
  const info=add(figure,'div','atlas-info');
  info.setAttribute('role','status');
  info.setAttribute('aria-atomic','true');
  const summary=add(info,'div','atlas-summary');
  const location=add(summary,'strong');
  const readout=add(summary,'span');
  const detail=add(info,'p');
  const compare=add(figure,'label','atlas-compare');
  add(compare,'span','','Distance from');
  const picker=add(compare,'select');
  places.forEach((p,i)=>{add(picker,'option','',title(p)).value=i});
  picker.onchange=()=>{state.origin=Number(picker.value);paint()};
  add(compare,'span','','Approx. great-circle km');
  const list=add(figure,'div','atlas-list');
  list.setAttribute('role','group');
  list.setAttribute('aria-label','Places, latitude, longitude and distance. Select a place to inspect it.');
  const rows=places.map((p,i)=>{
    const b=button(list,'',()=>choose(i),'atlas-row');
    add(b,'b','',i+1);
    add(b,'span','atlas-place',title(p));
    add(b,'span','atlas-coords',coord(p.lat,'lat')+'  '+coord(p.lon,'lon'));
    const km=add(b,'span','atlas-km');
    return {b,km};
  });
  const key=add(figure,'details','atlas-source');
  add(key,'summary','','Map source & text description');
  add(key,'p','',spec.description);
  add(key,'p','',plan.source+'. WGS84, north up. Generalized land outlines can omit small islands. Labels follow the source snapshot. Lesson notes are supplied separately.');
  add(key,'p','','Distances use place points on a sphere of radius 6,371 km. The flat map distorts scale. Use the figures to compare places, never to plan a route.');
  const records=add(key,'ol');
  places.forEach((p,i)=>{
    const li=add(records,'li');
    add(li,'strong','',title(p)+' · '+p.country);
    add(li,'span','',coord(p.lat,'lat',4)+' '+coord(p.lon,'lon',4)+' · NE '+p.id);
    add(li,'p','',spec.places[i].detail);
  });

  function choose(i){
    state.selected=i;
    if(state.zoom>1)center(places[i].x,places[i].y);
    paint();
  }
  function center(x,y){
    const w=400/state.zoom,h=240/state.zoom;
    state.cx=Math.min(800-w,Math.max(w,x));
    state.cy=Math.min(480-h,Math.max(h,y));
  }
  function zoom(factor){
    state.zoom=Math.min(4,Math.max(1,state.zoom*factor));
    const p=places[state.selected];
    center(p.x,p.y);
    draw();
  }
  surface.addEventListener('keydown',e=>{
    if(e.key==='Home'){fit.click();e.preventDefault();return}
    const shift={ArrowRight:[1,0],ArrowLeft:[-1,0],ArrowDown:[0,1],ArrowUp:[0,-1]}[e.key];
    if(!shift||state.zoom===1)return;
    e.preventDefault();
    center(state.cx+shift[0]*120/state.zoom,state.cy+shift[1]*120/state.zoom);
    draw();
  });
  let drag=null;
  surface.onpointerdown=e=>{
    if(e.button||state.zoom===1||e.target.closest('button'))return;
    drag=[e.clientX,e.clientY,state.cx,state.cy];
    surface.setPointerCapture(e.pointerId);
  };
  surface.onpointermove=e=>{
    if(!drag)return;
    center(drag[2]+(drag[0]-e.clientX)*800/surface.clientWidth/state.zoom,
      drag[3]+(drag[1]-e.clientY)*480/surface.clientHeight/state.zoom);
    draw();
  };
  surface.onlostpointercapture=()=>{drag=null};

  function graticule(axis,start,end,px){
    const horizontal=axis==='lat';
    const gap=(end-start)*(horizontal?54:90)/px;
    const step=[.25,.5,1,2,5,10,15,20,30,45,60,90,180].find(n=>n>=gap)??180;
    const digits=step<1?(step===.25?2:1):0;
    for(let t=Math.ceil(start/step)*step;t<end;t+=step){
      if(horizontal&&Math.abs(t)>90)continue;
      const n=horizontal?t:((t+540)%360)-180;
      const major=n===0||Math.abs(n)===180;
      const pos=horizontal?(end-t)/(end-start):(t-start)/(end-start);
      const line=add(grid,'div',(horizontal?'atlas-lat':'atlas-lon')+(major?' major':''));
      line.style[horizontal?'top':'left']=pos*100+'%';
      if(pos*px>35&&(1-pos)*px>(horizontal?26:50))add(line,'span','',coord(n,axis,digits));
    }
  }
  function draw(){
    const {cx,cy,zoom:z,selected}=state;
    const w=surface.clientWidth,h=surface.clientHeight;
    if(!w||!h)return;
    const left=cx-400/z,top=cy-240/z;
    svg.setAttribute('viewBox',[left,top,800/z,480/z].join(' '));
    surface.classList.toggle('atlas-magnified',z>1);
    const keyTool=[minus,plus,fit].find(el=>el.matches(':focus-visible'));
    minus.disabled=z===1;
    plus.disabled=z===4;
    fit.disabled=z===1;
    if(keyTool?.disabled)surface.focus();
    const {lon,lat,sx,sy}=plan.view;
    grid.replaceChildren();
    graticule('lon',lon+(left-400)/sx,lon+(left+800/z-400)/sx,w);
    graticule('lat',lat+(240-top-480/z)/sy,lat+(240-top)/sy,h);
    const clipTop=Math.max(0,(240+(lat-90)*sy-top)*z/480);
    const clipBottom=Math.max(0,1-(240+(lat+90)*sy-top)*z/480);
    poleMasks[0].style.height=clipTop*100+'%';
    poleMasks[1].style.height=clipBottom*100+'%';
    // Place names around fixed points without covering another point. The
    // complete numbered list remains usable even when labels cannot fit.
    const taken=[[w-46,0,w,66],[w-93,h-22,w,h],[0,0,w,17]];
    const labels=[];
    pins.forEach(({b,label},i)=>{
      const p=places[i],x=(p.x-left)*z*w/800,y=(p.y-top)*z*h/480;
      b.hidden=x<0||x>w||y<0||y>h;
      b.style.left=x+'px';b.style.top=y+'px';
      b.setAttribute('aria-pressed',String(i===selected));
      b.classList.toggle('atlas-origin',i===state.origin);
      label.hidden=true;
      if(b.hidden)return;
      taken.push([x-15,y-15,x+15,y+15]);
      labels.push({label,x,y,i});
    });
    labels.sort((a,b)=>Number(b.i===selected)-Number(a.i===selected));
    for(const {label,x,y,i} of labels){
      label.hidden=false;
      label.classList.toggle('atlas-current',i===selected);
      const a=label.offsetWidth,b=label.offsetHeight;
      const choices=[[x+17,y-b/2],[x-17-a,y-b/2],[x-a/2,y-16-b],[x-a/2,y+16]];
      const fit=choices.find(([u,v])=>u>4&&v>4&&u+a<w-4&&v+b<h-4&&
        taken.every(([l,t,r,d])=>u>r||u+a<l||v>d||v+b<t));
      if(!fit){label.hidden=true;continue}
      label.style.left=fit[0]+'px';label.style.top=fit[1]+'px';
      taken.push([fit[0]-3,fit[1]-2,fit[0]+a+3,fit[1]+b+2]);
    }
  }
  function paint(){
    const {selected,origin}=state,p=places[selected],from=places[origin];
    location.textContent=title(p)+' · '+p.country;
    readout.textContent=origin===selected?'Distance origin':distance(from.km[selected],false)+' from '+title(from);
    detail.textContent=spec.places[selected].detail;
    picker.value=origin;
    rows.forEach(({b,km},i)=>{
      b.setAttribute('aria-pressed',String(selected===i));
      km.textContent=distance(from.km[i],origin===i);
    });
    draw();
  }
  paint();
  if(typeof ResizeObserver==='function'){
    const observer=new ResizeObserver(()=>{if(surface.isConnected)draw();else observer.disconnect()});
    observer.observe(surface);
  }
}
