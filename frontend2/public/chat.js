'use strict';
const prompts = [
  ['calendar','blue','Leave balance','How many leave days do I have left?'],
  ['book','violet','HR policies','What is our work-from-home policy? Please include the source.'],
  ['support','orange','IT support','How do I reset my work password?'],
  ['ticket','green','My tickets','What is the status of my open support tickets?'],
  ['calendar','blue','Holidays','When is the next company holiday?'],
  ['support','orange','Equipment','Which devices are assigned to me?']
];
let chats = [], current = null, busy = false, pending = null, voiceApproval = false;
const promptBox = $('prompt');
function sizePrompt() {
  promptBox.style.height = 'auto';
  promptBox.style.height = promptBox.scrollHeight+'px';
}
function fillPrompt(index) {
  if (pending || busy || recording) return toast('Finish your current request first.');
  modal.close();
  go('chat');
  promptBox.value = prompts[index][3];
  requestAnimationFrame(()=>{sizePrompt();promptBox.focus();});
}
function library() {
  dialog('Prompt library','<div class="list">'+prompts.map(([name,color,title,text],i)=>
    `<button data-prompt="${i}"><span class="${color}">${icon(name)}</span><span>${title}<small>${text}</small></span>${icon('right',16)}</button>`).join('')+'</div>');
}
$('suggestions').innerHTML = prompts.slice(0,4).map(([name,color,title],i)=>
  `<button data-prompt="${i}"><span class="${color}">${icon(name,17)}</span>${title}</button>`).join('');
document.addEventListener('click',e=>{
  const choice = e.target.closest('[data-prompt]');
  if (choice) fillPrompt(choice.dataset.prompt);
  const item = e.target.closest('[data-chat]');
  if (item) selectChat(chats[Number(item.dataset.chat)]);
});
$('library').onclick = library;
function historyList(search='') {
  return chats.map((chat,i) => {
    if (!chat.some(m => m.text.toLowerCase().includes(search.toLowerCase()))) return '';
    return `<button class="${current===chat && state.page==='chat'?'active':''}" data-chat="${i}">${icon('chat',16)}<span class="ellipsis">${esc(chat[0].text)}</span></button>`;
  }).join('') || '<p>'+(search?'No matches found.':'No chats yet')+'</p>';
}
function renderHistory(){ $('recent').innerHTML = historyList(); }
$('search').onclick = () => {
  dialog('Search chats',`<label class="searchField">${icon('search',18)}<input id="find" type="search" aria-label="Search this session" placeholder="Search this session" autofocus></label><div class="list" id="results">${historyList()}</div>`);
  $('find').oninput = e => $('results').innerHTML = historyList(e.target.value.trim());
};
function selectChat(chat) {
  modal.close();
  closeMobile();
  go('chat');
  if (busy || pending || recording) return toast('Finish your current request first.');
  $('toast').hidden = true;
  if (!chat && current) toast('New chat view. DeskPilot still remembers earlier messages.');
  current = chat;
  promptBox.value = '';
  paint();
  requestAnimationFrame(()=>{sizePrompt();promptBox.focus();scrollEnd();});
}
$('new').onclick = () => selectChat(null);
function clearChats() {
  stopRecording(false);
  chats = []; current = pending = null; busy = voiceApproval = false;
  promptBox.value = '';
  $('audioFile').value = '';
  sizePrompt();
  paint();
}
function renderMessage(message) {
  const el = document.createElement('div');
  el.className = 'message '+message.from;
  const text = esc(message.text).replace(/\*\*([^*\n]+)\*\*/g,'<strong>$1</strong>');
  if (message.from==='user') el.textContent = message.text;
  else {
    el.innerHTML = '<div class="row"><img alt="" src="orb.svg" width="27"><strong>DeskPilot</strong></div>'+text;
    const cites = message.citations;
    const sources = [
      ...(cites?.sources||[]).map(s=>icon('file',16)+esc(s.source)+(s.page!=null?' · Page '+esc(s.page):'')),
      ...(cites?.tools||[]).map(t=>icon('database',16)+esc(label(t)))
    ];
    if (sources.length) el.insertAdjacentHTML('beforeend','<details class="sources"><summary>Sources ('+sources.length+')</summary>'+sources.map(s=>'<div>'+s+'</div>').join('')+'</details>');
    if (message.audio) {
      const player = document.createElement('audio');
      player.controls = true;
      player.src = 'data:audio/mpeg;base64,'+message.audio;
      el.append(player);
    }
    if (message.speech_failed) el.insertAdjacentHTML('beforeend','<small>Audio unavailable. The answer is shown above.</small>');
    const copy = document.createElement('button');
    copy.className='icon'; copy.title='Copy answer'; copy.setAttribute('aria-label',copy.title);
    copy.innerHTML=icon('copy',16);
    copy.onclick=async()=>{
      try { await navigator.clipboard.writeText(message.text);copy.innerHTML=icon('check',16); }
      catch { toast('Copy unavailable. Select the text to copy it.'); }
    };
    el.append(copy);
  }
  return el;
}
function scrollEnd() { $('thread').scrollTop = $('thread').scrollHeight; }
function paint() {
  const start = !current?.length && !pending;
  $('chat').classList.toggle('start',start);
  $('thread').hidden = start;
  $('messages').replaceChildren(...(current||[]).map(renderMessage));
  if (busy && !start) $('messages').insertAdjacentHTML('beforeend','<div class="thinking">'+loading('Working on it…')+'</div>');
  $('review').replaceChildren();
  if (pending) showReview();
  for (const el of [promptBox,$('mic'),$('attach'),$('send')]) el.disabled=busy || !!pending;
  $('send').innerHTML=busy ? loading(''):icon('send',21);
  promptBox.placeholder=pending?'Review the request above to continue.':'Ask DeskPilot anything about HR or IT…';
  renderHistory();
  scrollEnd();
}

function showReview() {
  $('review').innerHTML = `<h2>Review request</h2>${pending.actions.map((action,i)=>
    `<div class="row"><h3>${esc(label(action.tool))}</h3><button data-edit="${i}" class="secondary small">Edit</button></div>`+
    details({...action.arguments,days:action.duration_days})).join('')}
    <small>Your decision applies to all actions listed here.</small>
    <div class="actions"><button id="reject" class="secondary">Reject</button><button id="approve" class="primary">Approve</button></div>`;
  $('review').querySelectorAll('button').forEach(b=>b.disabled=busy);
  $('approve').onclick=()=>resume('approve');
  $('reject').onclick=()=>resume('reject');
  $('review').querySelectorAll('[data-edit]').forEach(b=>b.onclick=()=>editAction(pending.actions[b.dataset.edit]));
}
function editAction(action) {
  const choices = {priority:['low','medium','high','critical'],category:['HR','IT'],
    status:action.tool==='update_leave_status'?['approved','rejected']:['open','in_progress','resolved','closed']};
  const fields = Object.entries(action.arguments).map(([key,value])=>{
    const name = esc(key);
    const input = choices[key] ? '<select name="'+name+'">'+choices[key].map(v=>'<option '+(v===value?'selected':'')+'>'+v+'</option>').join('')+'</select>'
      : `<input name="${name}" type="${key.endsWith('_date')?'date':'text'}" value="${esc(value)}" ${['reason','employee_id'].includes(key)?'':'required'}>`;
    return '<label>'+esc(label(key))+input+'</label>';
  });
  dialog('Edit request','<form id="changes">'+fields.join('')+'<button class="primary">Review changes</button></form>');
  $('changes').onsubmit=e=>{
    e.preventDefault();
    // Never overwrite unchanged checkpoint values with their masked previews.
    const changes = Object.fromEntries([...new FormData(e.target)]
      .filter(([key,value])=>value !== (action.arguments[key] ?? ''))
      .map(([key,value])=>[key,value.trim()||null]));
    modal.close();
    if (Object.keys(changes).length) resume('edit',{action_id:action.action_id,changes});
  };
}
function resume(decision, extra={}) {
  send({approval_id:pending.approval_id,decision,...extra},voiceApproval,true);
}

async function checkPending() {
  const session = state.session;
  busy=true;paint();
  try { pending=await request('/agent/pending'); }
  catch(error) { if (session===state.session) toast(error.message); }
  finally {
    if (session===state.session) {
      busy=false;paint();
      if (pending && state.page!=='chat') toast('A request is waiting for your review in chat.');
    }
  }
}
async function send(body,voice=false,resuming=false) {
  if (busy || recording || (!resuming && pending)) return;
  if (!state.role) return signIn('Sign in to send your question. Your draft will stay here.');
  const session = state.session;
  if (!current) {current=[];chats.unshift(current);}
  if (!resuming) {
    current.push({from:'user',text:voice?'Voice message':body.message});
    if (!voice) {promptBox.value='';sizePrompt();}
  }
  busy=true;paint();
  let play=false;
  try {
    const reply=await request((voice?'/voice':'/agent')+(resuming?'/resume':'/chat'),body);
    if (reply.type==='approval_required') {
      pending=reply; voiceApproval=voice;
    } else {
      pending=null;
      if (resuming) current.push({from:'user',text:body.decision==='approve'?'Approved':'Rejected'});
      current.push({...reply,from:'assistant',text:reply.answer});
      play=!!reply.audio && state.autoPlay;
    }
  } catch(error) {
    if (session!==state.session) return;
    if (!resuming) {
      current.pop();
      if (!current.length) {chats.shift();current=null;}
      if (!voice) {promptBox.value=body.message;sizePrompt();}
    }
    if (resuming && error.status===409) await checkPending();
    toast(error.message);
  } finally {
    if (session===state.session) {
      busy=false;paint();
      if (play && state.page==='chat') {
        const audio=$('messages').querySelector('.message:last-child audio');
        audio?.play().catch(()=>toast('Press play to hear the answer.'));
      }
      if (!pending && !voice && state.page==='chat' && !mobile.matches) promptBox.focus();
    }
  }
}
promptBox.oninput=sizePrompt;
promptBox.onkeydown=e=>{
  if (e.key==='Enter' && !e.shiftKey && !e.isComposing && !mobile.matches) {
    e.preventDefault();$('composer').requestSubmit();
  }
};
$('composer').onsubmit=e=>{
  e.preventDefault();
  if (recording) return stopRecording(true);
  const message = promptBox.value.trim();
  if (!message) {promptBox.focus();return toast('Type a question or use the microphone.');}
  send({message});
};

let recording=null, clock;
function previewAudio(file) {
  if (!file.size || file.size>10*1024*1024) return toast('Choose a non-empty audio file up to 10 MB.');
  if (!state.role) return signIn();
  const url = URL.createObjectURL(file);
  dialog('Voice message',`<p>${esc(file.name)}</p><audio controls src="${url}"></audio>
    <div class="actions"><button id="discard" class="secondary">Discard</button><button id="submitAudio" class="primary">Send ${icon('send',16)}</button></div>`);
  modal.addEventListener('close',()=>URL.revokeObjectURL(url),{once:true});
  $('discard').onclick=()=>modal.close();
  $('submitAudio').onclick=()=>{
    const body=new FormData();body.append('audio',file);
    modal.close();send(body,true);
  };
}
$('attach').onclick=()=>{
  if (recording) return stopRecording(false);
  dialog('More options',`<div class="list"><button id="audioUpload">${icon('audio')}Attach audio file · up to 10 MB</button><button id="usePrompt">${icon('library')}Prompt library</button></div>`);
  $('usePrompt').onclick=library;
  $('audioUpload').onclick=()=>{
    if (!state.role) return signIn('Sign in to send a voice message.');
    modal.close();$('audioFile').click();
  };
};
$('audioFile').onchange=e=>{
  const file=e.target.files[0];
  if (file) previewAudio(file);
  e.target.value='';
};
function stopRecording(review) {
  if (!recording) return;
  const recorder=recording;
  recording=null;
  clearInterval(clock);
  if (!review) recorder.onstop=null;
  if (recorder.state!=='inactive') recorder.stop();
  recorder.stream.getTracks().forEach(t=>t.stop());
  $('recordStatus').textContent='';
  promptBox.readOnly=false;
  $('attach').innerHTML=icon('plus',22);
  $('mic').innerHTML=icon('mic',22);
  for(const [el,name] of [[$('attach'),'More options'],[$('mic'),'Record voice message'],[$('send'),'Send message']]) {
    el.title=name;el.setAttribute('aria-label',name);
  }
}
$('mic').onclick=async()=>{
  if (recording) return stopRecording(true);
  if (!state.role) return signIn('Sign in to record a voice message.');
  if (!navigator.mediaDevices || !window.MediaRecorder) return toast('Microphone unavailable. Use + to upload an audio file.');
  let stream;
  const session=state.session;
  $('mic').disabled=true;
  try {
    stream=await navigator.mediaDevices.getUserMedia({audio:true});
    if (session!==state.session || state.page!=='chat' || busy || pending || modal.open) return stream.getTracks().forEach(t=>t.stop());
    const recorder=new MediaRecorder(stream);
    const chunks=[];
    recorder.ondataavailable=e=>chunks.push(e.data);
    recorder.onstop=()=>{
      if (recording===recorder) stopRecording(false);
      if (session!==state.session || state.page!=='chat') return;
      const ext=recorder.mimeType.includes('mp4')?'m4a':recorder.mimeType.includes('ogg')?'ogg':'webm';
      previewAudio(new File(chunks,['question',ext].join('.'),{type:recorder.mimeType}));
    };
    recorder.onerror=()=>{stopRecording(false);toast('Recording failed. Try attaching a file.');};
    recorder.start(1000);
    recording=recorder;
    promptBox.readOnly=true;
    $('attach').innerHTML=icon('close');
    $('mic').innerHTML=icon('stop');
    for (const [el,name] of [[$('attach'),'Cancel recording'],[$('mic'),'Stop and review'],[$('send'),'Review recording']]) {
      el.title=name;el.setAttribute('aria-label',name);
    }
    let sec=0;
    $('recordStatus').textContent='Recording…';
    clock=setInterval(()=>{
      $('recordStatus').textContent='Recording · '+(++sec)+'s';
      if (sec>=300) stopRecording(true);
    },1000);
  } catch {
    stream?.getTracks().forEach(t=>t.stop());
    toast('Microphone unavailable. Allow microphone access or attach an audio file.');
  } finally {$('mic').disabled=busy || !!pending;}
};
window.addEventListener('pagehide',()=>stopRecording(false));
