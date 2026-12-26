'use strict';
const $ = id => document.getElementById(id);
const modal = $('modal');
const mobile = matchMedia('(max-width:820px)');
const state = {token:'', role:'', email:'', session:0, autoPlay:true, page:'chat'};
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({
  '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
})[c]);
const label = key => key.replaceAll('_',' ').replace(/^./, c => c.toUpperCase());
const loading = text => '<span class="spinner"></span>'+esc(text);
const details = obj => '<dl>'+Object.entries(obj).filter(([,v])=>v != null)
  .map(([key,v])=>'<dt>'+esc(label(key))+'</dt><dd>'+esc(v)+'</dd>').join('')+'</dl>';
let notice;
function toast(text) {
  clearTimeout(notice);
  $('toast').textContent = text;
  $('toast').hidden = false;
  notice = setTimeout(() => $('toast').hidden = true, 4200);
}

function dialog(title, content) {
  modal.innerHTML = `<div class="modalHeading"><h2 id="dialogTitle">${esc(title)}</h2>
    <button class="icon" aria-label="Close" id="close">${icon('close')}</button></div>${content}`;
  $('close').onclick = () => modal.close();
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
  modal.querySelector('[autofocus]')?.focus();
}
function lockDialog(locked) {
  modal.dataset.busy = locked ? 'yes' : '';
  for (const el of modal.querySelectorAll('button,input,select,textarea')) el.disabled = locked;
}
modal.oncancel = e => { if (modal.dataset.busy) e.preventDefault(); };
modal.onclick = e => {
  if (e.target !== modal || modal.dataset.busy) return;
  const b = modal.getBoundingClientRect();
  if (e.clientX<b.left || e.clientX>b.right || e.clientY<b.top || e.clientY>b.bottom) modal.close();
};
modal.onclose = () => { if (!modal.open) modal.replaceChildren(); };
document.addEventListener('click', e => {
  const button = e.target.closest('.password button');
  if (!button) return;
  const input = button.previousElementSibling;
  const reveal = input.type === 'password';
  input.type = reveal ? 'text' : 'password';
  button.innerHTML = icon(reveal ? 'hidden':'eye');
  button.setAttribute('aria-label',reveal ? 'Hide password':'Show password');
});

async function request(path, body, method, token=state.token) {
  if (location.protocol === 'file:') throw Error('Open http://127.0.0.1:8000/frontend in your browser to connect to DeskPilot.');
  const session = state.session;
  const headers = {};
  if (token) headers.Authorization = 'Bearer '+token;
  if (body && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(body);
  }
  let response, data;
  try {
    response = await fetch(path, {body, method:method || (body?'POST':'GET'),headers,cache:'no-store',mode:'same-origin'});
    data = await response.json().catch(()=>undefined);
  } catch {
    throw Error('Connection lost. Check your network and the DeskPilot API.');
  }
  if (session !== state.session) throw Error('Session changed.');
  if (response.status === 401 && token && token === state.token) {
    logout();
    signIn('Your session expired. Sign in again.');
    throw Error('Session expired.');
  }
  if (response.status === 403 && state.role === 'hr_admin' && /^(\/file\/|\/auth\/register)/.test(path)) {
    logout();
    signIn('HR admin access is required. Please sign in again.');
    throw Error('Access denied.');
  }
  if (!response.ok) {
    const reason = Array.isArray(data?.detail) ? data.detail.map(e =>
      label(String(e.loc?.at(-1) || 'field'))+' — '+e.msg).join(' · ') : data?.detail;
    throw Object.assign(Error(typeof reason === 'string' && reason || 'Request failed ('+response.status+'). Try again.'),{status:response.status});
  }
  if (data === undefined) throw Error('Unexpected response. Check the API connection.');
  return data;
}

function signIn(note='Use your work account to access DeskPilot.') {
  dialog('Sign in',`<p>${esc(note)}</p><form id="login">
    <label>Work email<input name="email" type="email" placeholder="you@company.com" required autofocus autocomplete="username"></label>
    <label>Password<span class="password"><input name="password" type="password" placeholder="Enter your password" required autocomplete="current-password"><button type="button" aria-label="Show password" class="icon">${icon('eye')}</button></span></label>
    <div role="alert"></div>
    <button class="primary">Sign in ${icon('arrow',18)}</button></form>`);
  $('login').onsubmit = async e => {
    e.preventDefault();
    const form = e.target;
    const credentials = Object.fromEntries(new FormData(form));
    const btn = form.querySelector('.primary');
    lockDialog(true);
    btn.innerHTML = loading('Signing in…');
    form.querySelector('[role=alert]').textContent = '';
    try {
      const result = await request('/auth/login',credentials);
      if (!result.access_token) throw Error('Sign-in failed. Please try again.');
      const me = await request('/auth/me',undefined,'GET',result.access_token);
      if (!me.role) throw Error('No active employee role.');
      Object.assign(state,{token:result.access_token,role:me.role,email:credentials.email});
      // Keep credentials and conversation data out of permanent storage.
      try { sessionStorage.setItem('deskpilot',JSON.stringify([state.token,state.email])); } catch {}
      lockDialog(false);
      modal.close();
      showAccount();
      route();
      await checkPending();
      if (state.page === 'chat') $('prompt').focus();
    } catch (error) {
      form.querySelector('[role=alert]').textContent = error.message;
    } finally {
      if (form.isConnected) {
        lockDialog(false);
        btn.innerHTML = 'Sign in '+icon('arrow',18);
      }
    }
  };
}

function logout() {
  state.session++;
  $('toast').hidden = true;
  Object.assign(state,{role:'',token:'',email:'',autoPlay:true});
  try {sessionStorage.removeItem('deskpilot');} catch {}
  lockDialog(false);
  modal.close();
  clearAdmin();
  clearChats();
  showAccount();
  location.hash = 'chat';
  route();
}

function showAccount() {
  const admin = state.role === 'hr_admin';
  $('adminNav').hidden = !admin;
  const initials = state.email.slice(0,2).toUpperCase();
  $('account').innerHTML = `<span id="avatar">${state.role ? esc(initials):icon('user',21)}</span>
    <span class="ellipsis"><strong>${esc(state.email || 'Guest')}</strong>
    <small>${admin ? 'HR admin':state.role ? esc(label(state.role)):'Sign in to your account'}</small></span>${icon('right',16)}`;
  $('session').innerHTML = state.role ? icon('user',16)+esc(admin?'HR admin':label(state.role)) : 'Sign in'+icon('arrow',16);
  renderHistory();
}
function account() {
  if (!state.role) return signIn();
  dialog('Your account',`<p>${esc(state.email)}</p><p>${esc(label(state.role))}</p>
    <button id="logout" class="secondary danger">${icon('logout',17)}Sign out</button>`);
  $('logout').onclick = logout;
}

function sidebar(open) {
  document.body.classList.toggle('collapsed',!open);
  $('scrim').hidden = !mobile.matches || !open;
  $('expand').innerHTML = icon(mobile.matches?'menu':'panel');
  document.querySelector('main').inert = mobile.matches && open;
  if (open && mobile.matches) $('collapse').focus();
}
function closeMobile() { if (mobile.matches) sidebar(false); }
function route() {
  const target = location.hash.slice(1);
  const adminPage = ['rag','register'].includes(target);
  const page = adminPage && state.role === 'hr_admin' ? target:'chat';
  if (state.page !== page) $('toast').hidden = true;
  state.page = page;
  renderHistory();
  for (const id of ['chat','rag','register']) $(id).hidden = id !== page;
  document.querySelectorAll('#adminNav a').forEach(a => a.classList.toggle('active',a.hash==='#'+page));
  const title = {chat:'HR & IT Assistant',rag:'Knowledge base',register:'Register user'}[page];
  document.title = 'DeskPilot · '+title;
  $('pageName').innerHTML = esc(title)+icon('down',16);
  closeMobile();
  if (page !== 'chat') {
    stopRecording(false);
    $('messages').querySelectorAll('audio').forEach(a=>a.pause());
    $(page).scrollTop = 0;
  }
  if (adminPage && !state.role && !modal.open) signIn('Sign in with an HR admin account to continue.');
  if (adminPage && state.role && page==='chat') {
    toast('Only HR admins can open this page.');
    location.hash = 'chat';
  }
  if (page === 'rag') loadDocs();
  if (page === 'chat') { sizePrompt(); scrollEnd(); }
}
function go(page) {
  if (location.hash === '#'+page) route();
  else location.hash = page;
}

$('pageName').onclick = () => {
  dialog('Workspace',`<div class="list">
    <button data-page="chat">${icon('chat')}HR &amp; IT Assistant</button>
    ${state.role==='hr_admin' ? '<button data-page="rag">'+icon('database')+'Knowledge base</button><button data-page="register">'+icon('adduser')+'Register user</button>':''}</div>
    <p>Ask about policies, check leave or get IT help. DeskPilot asks you to review changes before they’re submitted.</p>`);
  modal.querySelectorAll('[data-page]').forEach(b=>b.onclick=()=>{modal.close();go(b.dataset.page);});
};
$('settings').onclick = () => {
  dialog('Settings',`<label class="row">Play voice replies automatically<input id="play" type="checkbox" ${state.autoPlay?'checked':''}></label>
    <p>Applies to replies to voice messages in this session.</p>
    <h3>Chat history</h3><p>Chats stay in this tab until you reload or sign out. New chat clears the view. DeskPilot keeps one conversation memory per account on the server.</p>`);
  $('play').onchange = e => state.autoPlay=e.target.checked;
};
$('help').onclick = () => dialog('Help & shortcuts',`<p>Sign in with your employee account to send a message. Select a suggestion or open the prompt library for ideas.</p>
  <p>Use the microphone to record a question, then review it before sending. Use + to attach an audio file.</p>
  ${details({'Search chats':'Ctrl / ⌘ + K','Send message':'Enter','New line':'Shift + Enter','Close dialog':'Esc'})}`);
$('collapse').onclick = $('scrim').onclick = () => {sidebar(false);$('expand').focus();};
$('expand').onclick = () => {sidebar(true);$('collapse').focus();};
$('sidebar').addEventListener('click',e=>{ if(e.target.closest('a')) closeMobile(); });
$('account').onclick = $('session').onclick = account;
mobile.onchange = () => sidebar(!mobile.matches);
document.addEventListener('keydown',e=>{
  if (modal.open) return;
  if (e.key === 'Escape') closeMobile();
  if ((e.ctrlKey||e.metaKey) && e.key.toLowerCase()==='k') {e.preventDefault();$('search').click();}
});
window.addEventListener('DOMContentLoaded',async()=>{
  addIcons();
  sidebar(!mobile.matches);
  showAccount();
  let stored;
  try {stored=JSON.parse(sessionStorage.getItem('deskpilot'));} catch {}
  if (stored?.[0]) {
    document.body.inert = true;
    try {
      const me = await request('/auth/me',undefined,'GET',stored[0]);
      Object.assign(state,{token:stored[0],email:stored[1],role:me.role});
      showAccount();
    } catch(error) {
      sessionStorage.removeItem('deskpilot');
      toast(error.message);
    } finally { document.body.inert = false; }
  }
  window.addEventListener('hashchange',route);
  route();
  if (state.role) checkPending();
});
