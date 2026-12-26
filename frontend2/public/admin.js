'use strict';
let docs=[], generation=0, searchId=0;
const isAdmin = () => state.role==='hr_admin';
function clearAdmin() {
  docs=[];
  generation++;searchId++;
  $('employee').reset();
  $('queryForm').reset();
  $('filter').value=$('type').value='';
  for (const el of [$('hits'),$('total'),$('files'),$('queryForm').querySelector('[role=alert]')]) el.replaceChildren();
  tab(false);
}
function tab(test) {
  $('tabTest').setAttribute('aria-pressed',String(test));
  $('tabDocs').setAttribute('aria-pressed',String(!test));
  $('documents').hidden=test;
  $('retrieval').hidden=!test;
}
$('tabDocs').onclick=()=>tab(false);
$('tabTest').onclick=()=>{tab(true);$('query').focus();};
const empty = msg => '<div class="empty">'+esc(msg)+'</div>';
const fileDate = value => value ? new Date(value).toLocaleDateString(undefined,{year:'numeric',month:'short',day:'numeric'}):'';
function paintDocs() {
  const filter=$('filter').value.trim().toLowerCase();
  const type=$('type').value;
  $('total').textContent=docs.length;
  $('files').innerHTML=docs.map((doc,i)=>{
    const ext=doc.filename.split('.').pop().toUpperCase();
    if ((type && ext!==type) || !(doc.filename+' '+doc.title).toLowerCase().includes(filter)) return '';
    return `<div class="file">
      <button class="fileName" data-details="${i}" title="View details">
        <span class="format ${ext==='CSV'?'csv':''}">${esc(ext)}</span>
        <span><strong>${esc(doc.title)}</strong><small>${esc(doc.filename)}</small></span>
      </button>
      <time>${esc(fileDate(doc.created_at))}</time>
      <button class="icon" data-delete="${i}" title="Delete document" aria-label="Delete ${esc(doc.filename)}">${icon('trash',18)}</button>
    </div>`;
  }).join('') || empty(docs.length?'No documents match your filters.':'No documents yet. Add a policy to get started.');
}
$('files').onclick=e=>{
  const info=e.target.closest('[data-details]');
  const remove=e.target.closest('[data-delete]');
  if (!isAdmin()) return;
  if (info) {
    const doc=docs[info.dataset.details];
    dialog('Document details',details({title:doc.title,filename:doc.filename,document_ID:doc.id,
      uploaded_by:doc.uploaded_user||'Unknown',added:new Date(doc.created_at).toLocaleString()}));
  }
  if (remove) confirmDelete(docs[remove.dataset.delete]);
};
async function loadDocs(){
  if (!isAdmin()) return;
  const id=++generation;
  $('files').innerHTML='<div class="empty">'+loading(' Loading documents…')+'</div>';
  $('refresh').disabled=true;
  try {
    const result=await request('/file/show');
    if (id!==generation) return;
    docs=result.documents;
    paintDocs();
  } catch(error) {
    if (id!==generation) return;
    docs=[];
    $('total').textContent='';
    $('files').innerHTML=empty(error.message);
  } finally {if (id===generation) $('refresh').disabled=false;}
}
$('filter').oninput=$('type').onchange=paintDocs;
$('refresh').onclick=loadDocs;

async function documentAction(button, work, status, success) {
  if (!isAdmin()) return;
  const before=button.innerHTML;
  const alert=modal.querySelector('[role=alert]');
  alert.textContent='';
  lockDialog(true);
  button.innerHTML=loading(status);
  try {
    await work();
    modal.close();
    searchId++;
    $('hits').replaceChildren();
    $('filter').value=$('type').value='';
    tab(false);
    toast(success);
    loadDocs();
  } catch(error) {alert.textContent=error.message;}
  finally {
    if (button.isConnected) {lockDialog(false);button.innerHTML=before;}
  }
}
function confirmDelete(doc) {
  dialog('Delete document?',`<p>Deleting <strong>${esc(doc.filename)}</strong> removes its record and all indexed passages. This cannot be undone.</p>
    <div role="alert"></div><div class="actions"><button class="secondary" id="cancel">Cancel</button><button class="primary danger" id="remove">Delete document</button></div>`);
  $('cancel').onclick=()=>modal.close();
  $('remove').onclick=e=>documentAction(e.currentTarget,()=>request('/file/delete?'+new URLSearchParams({filename:doc.filename}),undefined,'DELETE'),'Deleting…','Document deleted.');
}

function dropTarget(el,handle) {
  el.ondragover=e=>{e.preventDefault();el.classList.add('over');};
  el.ondragleave=()=>el.classList.remove('over');
  el.ondrop=e=>{
    e.preventDefault();
    el.classList.remove('over');
    if (el.disabled) return;
    const files=e.dataTransfer.files;
    handle(files.length===1?files[0]:null);
  };
}
function upload(file) {
  if (!isAdmin()) return;
  dialog('Add document',`<form id="uploadForm">
    <input id="choose" type="file" hidden accept=".pdf,.csv">
    <button type="button" class="drop" id="pick">${icon('upload')}Choose a PDF or CSV</button>
    <p>Keep the original file. DeskPilot stores document details and indexed passages.</p>
    <label>Document title<input name="title" maxlength="255" placeholder="Use the filename"></label>
    <div role="alert"></div>
    <button class="primary" disabled>Upload and index</button>
  </form>`);
  const form=$('uploadForm');
  const submit=form.querySelector('.primary');
  const alert=form.querySelector('[role=alert]');
  const title=form.elements.namedItem('title');
  let selected;
  function choose(f) {
    selected=null;
    submit.disabled=true;
    $('pick').innerHTML=icon('upload')+'Choose a PDF or CSV';
    title.value='';
    if (!f || !/\.(pdf|csv)$/i.test(f.name) || !f.size) {
      alert.textContent='Choose one non-empty PDF or CSV file.';return;
    }
    if (docs.some(d=>d.filename===f.name)) {
      alert.textContent='That filename is already in the knowledge base. Choose another file.';return;
    }
    selected=f;
    $('pick').innerHTML=icon('file')+'<span>'+esc(f.name)+'<small>'+Math.ceil(f.size/1024)+' KB · Change file</small></span>';
    title.value=f.name.replace(/\.[^.]+$/,'').slice(0,255);
    alert.textContent='';
    submit.disabled=false;
  }
  $('pick').onclick=()=>$('choose').click();
  $('choose').onchange=e=>choose(e.target.files[0]);
  dropTarget($('pick'),choose);
  if (file!==undefined) choose(file);
  form.onsubmit=e=>{
    e.preventDefault();
    if (!selected) return;
    const data=new FormData();
    data.append('file',selected);
    data.append('title',title.value.trim());
    documentAction(submit,()=>request('/file/upload',data),'Uploading and indexing…','Document indexed.');
  };
}
dropTarget($('drop'),upload);
$('upload').onclick=()=>upload();
$('drop').onclick=()=>{upload();$('choose').click();};

function hitCard(hit,index) {
  const {page_content,...metadata}=hit.payload||{};
  const score=Number(hit.score).toFixed(3);
  const rerank=hit.rerank_score==null?'':' · Rerank '+Number(hit.rerank_score).toFixed(3);
  return `<article class="panel hit">
    <h3>${index+1}. ${esc(metadata.title || metadata.source || 'Document')}</h3>
    <small>${esc(metadata.source)} · Score ${score}${rerank}</small>
    <p>${esc(page_content||'No passage text available.')}</p>
    <details><summary>Passage metadata</summary><pre>${esc(JSON.stringify(metadata,null,2))}</pre></details>
  </article>`;
}
$('queryForm').onsubmit=async e=>{
  e.preventDefault();
  if (!isAdmin()) return;
  const form=e.target;
  const alert=form.querySelector('[role=alert]');
  const params={query:$('query').value.trim(),initial_top_k:$('candidates').value,final_top_k:$('limit').value};
  alert.textContent='';
  if (!params.query) { alert.textContent='Enter a question to search the index.';return; }
  if (+params.final_top_k>+params.initial_top_k) {
    alert.textContent='Final results must be no greater than initial candidates.';
    form.querySelector('details').open=true;return;
  }
  const id=++searchId;
  const button=form.querySelector('button');
  button.disabled=true;
  $('hits').innerHTML='<div class="empty">'+loading(' Searching…')+'</div>';
  try {
    const results=await request('/file/search?'+new URLSearchParams(params));
    if (id===searchId) $('hits').innerHTML=results.map(hitCard).join('') || empty('No matching passages. Try different wording.');
  } catch(error) {
    if (id===searchId) {alert.textContent=error.message;$('hits').replaceChildren();}
  } finally {button.disabled=false;}
};

const employee=$('employee');
employee.onreset=()=>{
  employee.querySelector('[role=alert]').textContent='';
  if (employee.elements.password.type==='text') employee.querySelector('.password button').click();
};
employee.onsubmit=async e=>{
  e.preventDefault();
  if (!isAdmin()) return;
  const data=Object.fromEntries(new FormData(employee));
  const alert=employee.querySelector('[role=alert]');
  const invalid=(key,text)=>{
    alert.textContent=text;
    employee.elements.namedItem(key).focus();
  };
  alert.textContent='';
  for (const key of Object.keys(data)) {
    if (key!=='password') data[key]=data[key].trim();
    if (key!=='manager_id' && !data[key]) return invalid(key,'Enter a valid '+label(key).toLowerCase()+'.');
  }
  for (const key of ['department_id','manager_id']) {
    if (data[key] && !/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(data[key]))
      return invalid(key,(key==='department_id'?'Department':'Manager')+' ID must be a UUID, such as 12345678-1234-1234-1234-123456789abc.');
  }
  if (!data.manager_id) delete data.manager_id;
  const submit=employee.querySelector('.primary');
  const original=submit.innerHTML;
  submit.innerHTML=loading('Registering…');
  for(const el of employee.elements) el.disabled=true;
  const session=state.session;
  try {
    const result=await request('/auth/register',data);
    employee.reset();
    dialog('Employee registered',`<p>${esc(data.full_name)} (${esc(result.employee_code)}) can now sign in with their work email.</p><button class="primary" id="done">Done</button>`);
    $('done').onclick=()=>modal.close();
  } catch(error) {
    if (session===state.session) alert.textContent=error.message;
  } finally {
    submit.innerHTML=original;
    for (const el of employee.elements) el.disabled=false;
    if (employee.elements.password.type==='text') employee.querySelector('.password button').click();
  }
};
