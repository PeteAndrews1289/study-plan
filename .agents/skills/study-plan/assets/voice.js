// A take belongs solely to the visible exercise. No references enter the
// attempt, the progress snapshot, the course, the backup or the tutor evidence.
const voicePractice=(()=>{
  let dispose=null;
  function leave(){
    dispose?.();
    dispose=null;
  }
  function offer(parent,spec,deadline=Infinity){
    leave();
    const box=add(parent,'section','voice');
    box.setAttribute('aria-label','Optional spoken rehearsal');
    const head=add(box,'div','voice-head');
    add(head,'strong','','Rehearse aloud');
    const time=add(head,'span','','Up to '+spec.seconds+' sec');
    time.setAttribute('role','timer');
    add(box,'p','','Speak on your own or record a private take. Only Record requests the microphone. Audio stays in this tab and is discarded when you leave, hide or reload this step.');
    const controls=add(box,'div','voice-controls');
    const record=button(controls,'Record',start,'voice-action');
    const stop=button(controls,'Stop recording',()=>finish(),'voice-action');
    const discard=button(controls,'Discard take',()=>{
      clear('Take discarded.');record.focus();
    },'voice-secondary');
    const player=add(box,'audio');
    player.controls=true;
    player.setAttribute('aria-label','Play back your private take');
    player.setAttribute('controlslist','nodownload');
    player.disableRemotePlayback=true;
    const status=add(box,'p','voice-status');
    status.setAttribute('role','status');
    add(box,'p','voice-text',spec.textPrompt);
    add(box,'p','voice-note',arguments.length<3?
      'Writing prepares you to speak. Check only what you actually tried. Your tutor cannot hear or grade your audio.':
      'Only written replies count for submission. Blank replies stay unanswered. Audio is never graded.'+
        (Number.isFinite(deadline)?' The timer still runs.':''));
    const supported=!!navigator.mediaDevices?.getUserMedia&&typeof MediaRecorder==='function';
    let seq=0,stream=null,recorder=null,url=null,clock=null,end=null;
    function update(mode,note){
      box.dataset.mode=mode;
      const idle=mode==='idle',waiting=mode==='requesting';
      record.hidden=!idle||!supported;
      stop.hidden=mode!=='recording';
      discard.hidden=idle;
      discard.textContent=waiting?'Cancel request':'Discard take';
      controls.hidden=!supported;
      player.hidden=mode!=='ready';
      status.textContent=note;
    }
    function release(){
      clearInterval(clock);
      if(stream){
        for(const track of stream.getTracks()){
          track.onended=null;
          track.stop();
        }
        stream=null;
      }
    }
    function clear(note){
      // A permission request may resolve after a retake, cancel or navigation.
      ++seq;
      if(recorder){
        recorder.ondataavailable=recorder.onerror=recorder.onstop=null;
        if(recorder.state!=='inactive')try{recorder.stop()}catch{}
        recorder=null;
      }
      release();
      if(url){
        player.pause();
        player.removeAttribute('src');
        player.load();
        URL.revokeObjectURL(url);
        url=null;
      }
      time.textContent='Up to '+spec.seconds+' sec';
      update('idle',note);
    }
    function finish(){
      if(!recorder||recorder.state!=='recording')return;
      update('ending','Microphone off. Preparing playback…');
      try{recorder.stop()}catch{clear('Could not finish this take. You can still write your answer.')}
      release();
    }
    async function start(){
      if(!supported||!box.isConnected||box.dataset.mode!=='idle'||deadline<=Date.now())return;
      const token=++seq;
      const current=()=>token===seq&&box.isConnected;
      update('requesting','Waiting for microphone permission…');
      discard.focus();
      try{
        const incoming=await navigator.mediaDevices.getUserMedia({audio:true,video:false});
        if(!current()||deadline<=Date.now()||document.hidden){
          incoming.getTracks().forEach(t=>t.stop());
          if(current())clear('Recording canceled.');
          return;
        }
        stream=incoming;
        const take=new MediaRecorder(stream);
        recorder=take;
        const chunks=[];
        take.ondataavailable=e=>{if(current()&&e.data.size)chunks.push(e.data)};
        take.onerror=()=>{if(current())clear('Recording interrupted. Try again or use the written option.')};
        stream.getTracks().forEach(track=>{
          track.onended=()=>{if(current())clear('Microphone disconnected. Try again or use the written option.')};
        });
        take.onstop=()=>{
          if(!current())return;
          release();
          recorder=null;
          if(!chunks.length||deadline<=Date.now()){
            clear('No audio to play. Try another take or use the written option.');
            return;
          }
          const blob=new Blob(chunks,{type:take.mimeType||chunks[0].type});
          url=URL.createObjectURL(blob);
          player.src=url;
          update('ready','Microphone off. Listen, then discard to try again.');
          if(document.activeElement===document.body)player.focus();
        };
        end=Math.min(Date.now()+spec.seconds*1000,deadline);
        take.start();
        update('recording','Recording now. Stop whenever you’re ready.');
        stop.focus();
        function tick(){
          if(!current())return;
          const left=Math.max(0,Math.ceil((end-Date.now())/1000));
          time.textContent=left+' sec left';
          if(!left)finish();
        }
        clock=setInterval(tick,200);
        tick();
      }catch{
        if(current())clear('Microphone unavailable. Try again, speak without recording or write your response.');
      }
    }
    player.onerror=()=>{if(url)clear('This browser could not play the take. Try again or use the written option.')};
    const hide=()=>{if(box.dataset.mode!=='idle')clear('Private take discarded when you left the step.')};
    const visibility=()=>{if(document.hidden)hide()};
    document.addEventListener('visibilitychange',visibility);
    window.addEventListener('pagehide',hide);
    dispose=()=>{
      document.removeEventListener('visibilitychange',visibility);
      window.removeEventListener('pagehide',hide);
      clear('');
    };
    update('idle',supported?'':'Recording is unavailable here. Speak without recording or use the written option.');
  }
  return {offer,leave};
})();
