// The compiler supplies the numbers. Lesson text is always inserted as text.
function renderExplorer(parent,spec,frames,positions,measure){
  const figure=add(parent,'figure','explorer');
  const caption=add(figure,'figcaption','visual-heading');
  add(caption,'strong','',spec.title);
  const reset=button(caption,'Reset',()=>resetView(),'visual-reset');
  const state=positions.get(spec)??[0,0];
  positions.set(spec,state);
  const body=add(figure,'div','explorer-body');
  const summary=add(figure,'details','explorer-summary');
  add(summary,'summary','','Visual description');
  add(summary,'p','',spec.description);
  let resetView;
  if(spec.type==='graph')resetView=graph();
  if(spec.type==='timeline')resetView=timeline();
  if(spec.type==='scenario')resetView=scenario();
  reset.setAttribute('aria-label','Reset '+spec.type);
  function live(parent,cls){
    const region=add(parent,'div',cls);
    region.setAttribute('role','status');
    region.setAttribute('aria-atomic','true');
    return region;
  }
  function heading(axis){
    return axis.label+(axis.unit?' ('+axis.unit+')':'');
  }
  function graph(){
    const {x,y,series}=spec;
    const last=frames.length-1;
    const shown=n=>measure(n.toFixed(y.digits),y.unit);
    const tick=n=>String(Number(n.toFixed(6)));
    const readings=live(body,'graph-legend');
    const outputs=series.map((s,j)=>{
      const item=add(readings,'div','graph-s'+j);
      add(item,'span','',s.label);
      return add(item,'b');
    });
    const chart=add(body,'div','graph-chart');
    chart.setAttribute('role','img');
    chart.setAttribute('aria-label',heading(y)+' by '+heading(x)+'. '+spec.description);
    add(chart,'div','graph-y',heading(y));
    const plot=add(chart,'div','graph-plot');
    const xs=frames.map(row=>row[0]);
    const ys=frames.flatMap(row=>row[1]);
    let low=Math.min(...ys),high=Math.max(...ys);
    if(low===high){
      const padding=Math.max(Math.abs(low)*.1,1);
      low-=padding;high+=padding;
    }
    const px=value=>100*(value-xs[0])/(xs[last]-xs[0]);
    const py=value=>100*(high-value)/(high-low);
    const labels=Array.from({length:5},(_,i)=>tick(high-(high-low)*i/4));
    plot.style.marginLeft=(Math.max(...labels.map(t=>t.length))+1.5)+'ch';
    labels.forEach((text,i)=>{
      const grid=add(plot,'div','graph-grid');
      grid.style.top=i*25+'%';
      add(grid,'span','',text);
    });
    const axis=add(plot,'div','graph-x');
    // Leave room for both endpoints even with irregular, tightly spaced samples.
    const ticks=xs.map(tick);
    const widest=Math.max(...ticks.map(s=>s.length));
    let previous=0;
    ticks.forEach((text,i)=>{
      const xPercent=px(xs[i]);
      const gap=4*(widest+1);
      if(i!==0&&i!==last&&(xPercent-previous<gap||100-xPercent<gap))return;
      add(axis,'span','',text).style.left=xPercent+'%';
      previous=xPercent;
    });
    add(chart,'div','graph-axis-name',heading(x));
    if(low<0&&high>0)add(plot,'div','graph-zero').style.top=py(0)+'%';
    const ns='http://www.w3.org/2000/svg';
    const svg=document.createElementNS(ns,'svg');
    svg.setAttribute('viewBox','0 0 100 100');
    svg.setAttribute('preserveAspectRatio','none');
    plot.append(svg);
    const cursor=add(plot,'div','graph-cursor');
    const markers=series.map((s,j)=>{
      const line=document.createElementNS(ns,'polyline');
      line.setAttribute('points',frames.map(([v,row])=>px(v)+','+py(row[j])).join(' '));
      line.setAttribute('vector-effect','non-scaling-stroke');
      line.setAttribute('class','graph-s'+j);
      svg.append(line);
      return frames.map(([v,row])=>{
        const dot=add(plot,'span','graph-dot graph-s'+j);
        dot.style.left=px(v)+'%';
        dot.style.top=py(row[j])+'%';
        return dot;
      });
    });
    const control=add(body,'label','visual-control graph-control');
    add(control,'span','',x.label);
    const value=add(control,'b');
    const input=add(control,'input');
    input.type='range';input.min=0;input.max=last;input.step=1;
    input.setAttribute('aria-label',x.label);
    function select(index){
      state[0]=index;
      input.value=index;
      const [v,row]=frames[index];
      value.textContent=measure(v,x.unit);
      input.setAttribute('aria-valuetext',value.textContent);
      cursor.style.left=px(v)+'%';
      outputs.forEach((output,j)=>{
        output.textContent=shown(row[j]);
        markers[j].forEach((el,k)=>el.classList.toggle('is-current',k===index));
      });
    }
    input.oninput=()=>select(input.valueAsNumber);
    function point(event){
      const box=plot.getBoundingClientRect();
      const percent=100*(event.clientX-box.left)/box.width;
      const distance=i=>Math.abs(px(xs[i])-percent);
      select(xs.reduce((best,v,i)=>distance(i)<distance(best)?i:best,0));
    }
    plot.onpointerdown=e=>{
      if(e.button!==0)return;
      plot.setPointerCapture(e.pointerId);point(e);
    };
    plot.onpointermove=e=>{if(plot.hasPointerCapture(e.pointerId))point(e)};
    const details=add(body,'details','graph-data');
    add(details,'summary','','View data table');
    const wrapper=add(details,'div','graph-table');
    wrapper.tabIndex=0;
    const table=add(wrapper,'table');
    add(table,'caption','',heading(y));
    const titles=add(add(table,'thead'),'tr');
    [heading(x),...series.map(s=>s.label)].forEach(title=>add(titles,'th','',title).scope='col');
    const rows=add(table,'tbody');
    frames.forEach(([v,row])=>{
      const tr=add(rows,'tr');
      add(tr,'th','',String(v)).scope='row';
      row.forEach(n=>add(tr,'td','',n.toFixed(y.digits)));
    });
    // The native disclosure stays under the reader's control. A paper copy
    // always includes the measured values, even when that disclosure is shut.
    add(body,'div','explorer-paper graph-paper').append(table.cloneNode(true));
    select(state[0]);
    return ()=>select(0);
  }
  function timeline(){
    const {events,unit}=spec;
    // The event list stays readable even when many records fall on nearby dates.
    // Only a known time unit justifies a proportionally spaced ruler.
    let ticks=[];
    if(unit){
      const scale=add(body,'div','time-scale');
      const ends=add(scale,'div','time-ends');
      add(ends,'span','',events[0].label);
      add(ends,'span','',events.at(-1).label);
      const track=add(scale,'div','time-track');
      track.setAttribute('aria-hidden','true');
      const pct=frames.map(([,elapsed])=>100*elapsed/frames.at(-1)[1]);
      ticks=pct.map(x=>{
        const mark=add(track,'span');
        mark.style.left=x+'%';
        return mark;
      });
      scale.onclick=e=>{
        const box=track.getBoundingClientRect();
        const dist=i=>Math.abs(pct[i]-100*(e.clientX-box.left)/box.width);
        select(pct.reduce((best,v,i)=>dist(i)<dist(best)?i:best,0));
      };
    }
    const records=add(body,'ol','explorer-paper time-records');
    events.forEach((event,i)=>{
      const row=add(records,'li');
      const when=add(row,'div');
      add(when,'strong','',event.label);
      if(unit&&i>0)add(when,'small','','+'+measure(frames[i][0],unit));
      const entry=add(row,'div');
      add(entry,'strong','',event.title);
      add(entry,'p','',event.detail);
    });
    const layout=add(body,'div','time-layout');
    const list=add(layout,'div','time-list');
    list.setAttribute('role','group');
    list.setAttribute('aria-label','Events in order');
    const buttons=events.map((event,i)=>{
      const b=button(list,'',()=>select(i),'time-event');
      add(b,'span','',event.label);
      add(b,'strong','',event.title);
      b.onkeydown=e=>{
        const to={Home:0,End:events.length-1,ArrowUp:i-1,ArrowDown:i+1}[e.key];
        if(typeof to!=='number')return;
        e.preventDefault();
        if(buttons[to]){buttons[to].focus();select(to)}
      };
      return b;
    });
    const note=live(layout,'time-note');
    function select(i){
      state[0]=i;
      buttons.forEach((b,j)=>b.setAttribute('aria-pressed',String(i===j)));
      ticks.forEach((tick,j)=>tick.classList.toggle('is-current',i===j));
      const active=buttons[i];
      if(active.offsetTop<list.scrollTop||active.offsetTop+active.offsetHeight>list.scrollTop+list.clientHeight){
        list.scrollTop=active.offsetTop;
      }
      const event=events[i];
      note.replaceChildren();
      add(note,'div','explorer-key','Event '+(i+1)+' of '+events.length+' · '+event.label);
      add(note,'strong','',event.title);
      add(note,'p','',event.detail);
      if(unit&&i>0){
        const [gap,elapsed]=frames[i];
        const interval=add(note,'div','time-intervals');
        add(interval,'span','','Since previous event');
        add(interval,'b','',measure(gap,unit));
        add(interval,'span','','Since first event');
        add(interval,'b','',measure(elapsed,unit));
      }
    }
    select(state[0]);
    return ()=>select(0);
  }
  function scenario(){
    const {assumption,factors,outcomes,metrics}=spec;
    const initial=outcomes[frames[0][0]];
    add(body,'p','cause-assumption',assumption);
    const worksheet=add(body,'div','explorer-paper cause-paper');
    factors.forEach(factor=>{
      const row=add(worksheet,'div');
      add(row,'strong','',factor.label);
      factor.options.forEach(option=>add(row,'span','',option));
    });
    (metrics.length?metrics.map(heading):['Predicted effect']).forEach(label=>{
      add(worksheet,'p','',label);
    });
    const choices=add(body,'div','cause-choices');
    const groups=factors.map((factor,i)=>{
      const group=add(choices,'fieldset');
      add(group,'legend','',factor.label);
      const options=add(group,'div');
      return factor.options.map((option,j)=>button(options,option,()=>{
        state[i]=j;update();
      },'cause-option'));
    });
    const flow=live(body,'cause-flow');
    const compare=add(body,'details','cause-start');
    add(compare,'summary','','Compare with starting choices');
    add(compare,'strong','',factors.map(f=>f.label+' · '+f.options[0]).join(' / '));
    add(compare,'p','',initial.mechanism+' '+initial.effect);
    if(metrics.length)add(compare,'p','',metrics.map((item,j)=>
      item.label+' '+measure(frames[0][1][j],item.unit)).join(' · '));
    function update(){
      const key=factors.reduce((n,f,i)=>n*f.options.length+state[i],0);
      const [index,values,deltas]=frames[key];
      groups.forEach((group,i)=>group.forEach((option,j)=>{
        option.setAttribute('aria-pressed',String(state[i]===j));
      }));
      const outcome=outcomes[index];
      flow.replaceChildren();
      const cause=add(flow,'div','cause-explanation');
      add(cause,'div','explorer-key','What changes');
      add(cause,'p','',outcome.mechanism);
      const effect=add(flow,'div','cause-result');
      add(effect,'div','explorer-key','Consequence');
      add(effect,'p','',outcome.effect);
      if(metrics.length){
        const line=add(flow,'div','cause-metrics');
        metrics.forEach((item,j)=>{
          const cell=add(line,'div');
          add(cell,'span','',item.label);
          add(cell,'b','',measure(values[j],item.unit));
          const range=frames.map(frame=>frame[1][j]);
          const min=Math.min(0,...range),max=Math.max(0,...range);
          if(min!==max){
            const percent=n=>100*(n-min)/(max-min);
            const bar=add(cell,'div','cause-bar');
            bar.setAttribute('aria-hidden','true');
            const fill=add(bar,'div');
            fill.style.left=percent(Math.min(0,values[j]))+'%';
            fill.style.width=(100*Math.abs(values[j])/(max-min))+'%';
            add(bar,'i').style.left=percent(range[0])+'%';
          }
          const diff=deltas[j];
          const change=diff?(diff>0?'+':'')+measure(diff,item.unit)+' from start':'Same as start';
          add(cell,'span','',key?change:'Starting value');
        });
      }
      compare.hidden=!key;
      if(!key)compare.open=false;
    }
    update();
    return ()=>{state.fill(0);update()};
  }
}
