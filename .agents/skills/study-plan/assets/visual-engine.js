// Only prepared numbers and literal labels reach the page. No expression parser here.
const renderVisual=(()=>{
  const palette={ink:'#223735',muted:'#627770',paper:'#fffdf6',blue:'#315cb3',
    teal:'#087566',amber:'#cf7218',rose:'#ae3650',violet:'#7249a2',none:'none'};
  const attributes={line:['x1','y1','x2','y2'],rect:['x','y','width','height'],
    circle:['cx','cy','r'],ellipse:['cx','cy','rx','ry'],text:['x','y'],polygon:[],polyline:[]};
  const ns='http://www.w3.org/2000/svg';
  const tables=new Map();
  const positions=new WeakMap();
  const source=document.getElementById('visuals');
  if(source){
    for(const [stages,spec,plan] of JSON.parse(source.textContent)){
      tables.set(JSON.stringify([stages,spec]),plan);
    }
  }
  function draw(layer,coords){
    const shape=layer.shape;
    if(!Object.hasOwn(attributes,shape))return;
    const node=document.createElementNS(ns,shape);
    const names=attributes[shape];
    if(names.length)names.forEach((name,i)=>node.setAttribute(name,coords[i]));
    else node.setAttribute('points',coords.join(' '));
    const ink=palette[layer.color??'ink'];
    if(shape==='text'){
      node.setAttribute('fill',ink);
      node.setAttribute('text-anchor','middle');
      node.textContent=layer.text;
    }else{
      node.setAttribute('stroke',ink);
      node.setAttribute('fill',palette[layer.fill??'none']);
      node.setAttribute('stroke-width',layer.width??2);
    }
    return node;
  }
  function measure(n,unit){
    return n+(unit?(/^[°%]/.test(unit)?'':' ')+unit:'');
  }
  return function(parent,spec,stage,stages){
    const plan=tables.get(JSON.stringify([stages,spec]));
    if(!plan){
      add(parent,'p','sub',spec.description);
      return;
    }
    if(spec.type==='map')return renderAtlas(parent,spec,plan,positions);
    if(spec.version===2)return renderExplorer(parent,spec,plan.frames,positions,measure);
    // Keep settings across trace rows. Never write them into progress or review evidence.
    const current=positions.get(spec)??spec.controls.map(control=>control.value);
    positions.set(spec,current);
    const figure=add(parent,'figure','visual-study');
    const heading=add(figure,'figcaption','visual-heading');
    add(heading,'strong','',spec.title);
    button(heading,'Reset inputs',()=>{
      spec.controls.forEach((control,i)=>{current[i]=control.value;inputs[i].value=current[i]});
      update();
    },'visual-reset');
    const plot=add(figure,'div','visual-plot');
    const svg=document.createElementNS(ns,'svg');
    svg.setAttribute('viewBox','0 0 320 180');
    svg.setAttribute('role','img');
    svg.setAttribute('aria-label',spec.description);
    plot.append(svg);
    const panel=add(figure,'div','visual-panel');
    const values=[];
    const inputs=spec.controls.map((control,i)=>{
      const row=add(panel,'label','visual-control');
      add(row,'span','',control.label);
      values.push(add(row,'b'));
      const input=add(row,'input');
      input.type='range';
      input.min=control.min;
      input.max=control.max;
      input.step=control.step??1;
      input.value=current[i];
      input.setAttribute('aria-label',control.label);
      input.oninput=()=>{
        current[i]=input.valueAsNumber;
        update();
      };
      return input;
    });
    const results=add(panel,'div','visual-readouts');
    results.setAttribute('role','status');
    results.setAttribute('aria-atomic','true');
    const outputs=spec.readouts.map(item=>{
      const line=add(results,'div');
      add(line,'span','',item.label);
      return add(line,'strong');
    });
    function update(){
      let index=plan.staged?stage-1:0;
      spec.controls.forEach(({min,max,step=1,unit},i)=>{
        index=index*((max-min)/step+1)+(current[i]-min)/step;
        const label=measure(current[i],unit);
        values[i].textContent=label;
        inputs[i].setAttribute('aria-valuetext',label);
      });
      const [marks,readings]=plan.frames[index];
      svg.replaceChildren(...marks.map(([layer,points])=>draw(spec.layers[layer],points)));
      outputs.forEach((node,i)=>{node.textContent=measure(readings[i],spec.readouts[i].unit)});
    }
    update();
  };
})();
