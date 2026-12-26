// Run with Playwright and Chrome. Every request is intercepted, including static assets.
const { chromium } = require(process.env.PW_MODULE || 'playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const origin = 'http://127.0.0.1:8502';
const errors = [];
const files = [
  {id:1,filename:'handbook.pdf',title:'Employee handbook',created_at:'2026-11-18T12:00:00Z'},
  {id:2,filename:'faq.csv',title:'IT support FAQs',created_at:'2026-12-04T12:00:00Z'}
];
let pending, registered, voice, deleted, expired=false;
const answer = {answer:'You have **12** days. <img src=x onerror=alert(1)>',
  citations:{sources:[{source:'handbook.pdf',page:3}],tools:['get_leave_balance']}};
async function handle(route) {
  const request = route.request();
  const url = new URL(request.url());
  assert.equal(url.origin,origin);
  if (!url.pathname.startsWith('/api/')) {
    const file = url.pathname.slice(1) || 'index.html';
    assert.match(file,/^[a-z]+\.(html|css|svg|js)$/);
    return route.fulfill({path:path.join(__dirname,file)});
  }
  const key = request.method()+' '+url.pathname.slice(4);
  const respond = (json,status=200) => route.fulfill({json,status});
  const body = () => request.postDataJSON();
  if (key==='POST /auth/login') {
    if (body().password==='wrong') return respond({detail:'Invalid credentials'},401);
    return respond({access_token:body().email.split('@')[0]});
  }
  const auth = request.headers().authorization;
  assert.ok(['Bearer employee','Bearer admin'].includes(auth));
  if (expired) return respond({detail:'Expired'},401);
  if (/\/file\/|\/auth\/register/.test(key)) assert.equal(auth,'Bearer admin');
  switch (key) {
    case 'GET /auth/me': return respond({role:auth==='Bearer admin'?'hr_admin':'employee'});
    case 'GET /agent/pending': return route.fulfill({body:JSON.stringify(pending||null),contentType:'application/json'});
    case 'POST /agent/chat':
      assert.ok(body().message);
      if (body().message==='ticket') {
        pending={approval_id:'a1',type:'approval_required',actions:[
          {action_id:'0',tool:'create_ticket',arguments:{title:'Monitor',description:'No power',category:'IT',priority:'low'}}
        ]};
        return respond(pending);
      }
      if (body().message==='timeout') return respond({detail:'Agent unavailable'},503);
      return respond(answer);
    case 'POST /voice/chat':
      assert.match(request.postDataBuffer().toString(),/name="audio"/);
      voice=true;
      return respond({...answer,speech_failed:true});
    case 'POST /agent/resume':
      assert.equal(body().approval_id,pending.approval_id);
      if (body().decision==='edit') {
        assert.equal(body().action_id,'0');
        pending.actions[0].arguments=body().changes;
        return respond(pending);
      }
      pending=null;
      return respond({answer:body().decision==='approve'?'Ticket created':'Cancelled'});
    case 'GET /file/show':return respond({documents:files,files:files.map(f=>f.filename),total_files:files.length});
    case 'POST /file/upload':
      assert.match(request.postDataBuffer().toString(),/name="file"; filename="HR & IT.csv"/);
      assert.match(request.postDataBuffer().toString(),/Holiday calendar/);
      files.push({id:3,filename:'HR & IT.csv',title:'Holiday calendar',created_at:'2026-12-05T12:00:00Z'});
      return respond(files.at(-1));
    case 'GET /file/search':
      assert.equal(url.searchParams.get('query'),'Leave & eligibility?');
      assert.equal(url.searchParams.get('final_top_k'),'5');
      return respond([{score:0.8,rerank_score:0.84,payload:{source:'handbook.pdf',page_content:'Example passage <script>bad()</script>',page:2}}]);
    case 'DELETE /file/delete':
      deleted=url.searchParams.get('filename');
      assert.equal(deleted,files.at(-1).filename);
      files.pop();
      return respond({msg:'Document deleted'});
    case 'POST /auth/register':
      registered=body();
      assert.ok(!('role' in registered || 'role_id' in registered || 'manager_id' in registered));
      return respond({employee_code:registered.employee_code,id:'test',role:'employee'},201);
    default:throw Error('Unexpected request '+key);
  }
}

(async()=>{
  const browser=await chromium.launch({channel:'chrome',args:['--disable-gpu','--disable-breakpad','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']});
  try {
    const page=await browser.newPage({viewport:{width:1440,height:900}});
    const by=s=>page.locator(s);
    const click=s=>by(s).click();
    const fill=(s,value)=>by(s).fill(value);
    const shown=s=>by(s).waitFor({state:'visible'});
    const contains=(s,value)=>by(s).filter({hasText:value}).first().waitFor({state:'visible'});
    const shot=async name=>{
      const overflow=await page.evaluate(()=>[...document.querySelectorAll('body,main,aside,.page,#chat,dialog,.panel,.file,.tabs')].filter(el=>el.clientWidth && el.scrollWidth>el.clientWidth+1).map(el=>el.id||el.className));
      assert.deepEqual(overflow,[],name);
      if(process.env.CAPTURE) await page.screenshot({animations:'disabled',path:path.join(__dirname,name+'.png')});
    };
    const login=async role=>{
      await fill('#login [name=email]',role+'@example.com');
      await fill('#login [name=password]','test-only');
      await click('#login .primary');
      await by('#login').waitFor({state:'detached'});
      await page.waitForFunction(()=>!document.querySelector('#send').disabled);
    };
    const ask=async text=>{await fill('#prompt',text);await click('#send');};
    const logout=async()=>{await click('#session');await click('#logout');await contains('#account','Guest');};
    page.setDefaultTimeout(4500);
    page.on('pageerror',error=>errors.push(error.message));
    page.on('dialog',d=>{errors.push(d.message());d.dismiss();});
    await page.route('**/*',r=>handle(r).catch(error=>{errors.push(error.message);return r.abort();}));
    await page.goto(origin);
    await shown('#suggestions button:first-child');
    await shot('desktop');
    await click('#suggestions button:first-child');
    await click('#send');
    await fill('#login [name=email]','employee@example.com');
    await fill('#login [name=password]','wrong');
    await click('#login .primary');
    await contains('#login [role=alert]','Invalid credentials');
    await login('employee');
    assert.equal(await by('#adminNav').isVisible(),false);
    await click('#send');
    await contains('#messages','12');
    await click('.sources summary');
    await contains('.sources','Page 3');
    assert.equal(await by('#messages img[src=x]').count(),0);
    await ask('timeout');
    await contains('#toast','Agent unavailable');
    assert.equal(await by('#prompt').inputValue(),'timeout');
    await click('#new');
    await page.keyboard.press('Control+k');
    await fill('#find','leave');
    await click('#results button');
    await contains('#messages','12');
    console.log('PASS sign-in, employee access, citations, escaping, error recovery, history');
    await ask('ticket');
    await click('[data-edit]');
    await fill('#changes [name=title]','Display');
    await click('#changes .primary');
    await contains('#review','Display');
    await shot('approval');
    await click('#approve');
    await contains('#messages','Ticket created');
    await ask('ticket');
    await shown('#reject');
    await page.reload();
    await click('#reject');
    await contains('#messages','Cancelled');
    await click('#mic');
    await contains('#recordStatus','1s');
    await click('#mic');
    await shown('#submitAudio');
    await click('#discard');
    assert.equal(voice,undefined);
    await by('#audioFile').setInputFiles({name:'audio.wav',mimeType:'audio/wav',buffer:Buffer.from('test')});
    await click('#submitAudio');
    await contains('#messages','Audio unavailable');
    assert.ok(voice);
    await page.goto(origin+'/#rag');
    await contains('#toast','Only HR admins');
    assert.equal(await by('#rag').isVisible(),false);
    await logout();
    assert.equal(await by('#messages').innerText(),'');
    console.log('PASS approval edit, approve, reload, reject, audio upload, access denial, sign-out');
    await click('#session');
    await login('admin');
    await click('a[href="#rag"]');
    await contains('#files','handbook.pdf');
    await shot('rag');
    await fill('#filter','faq');
    assert.equal(await by('.file').count(),1);
    await fill('#filter','');
    await click('#upload');
    const file=name=>({name,mimeType:'text/csv',buffer:Buffer.from('a,b')});
    await by('#choose').setInputFiles(file('bad.txt'));
    await contains('#uploadForm','one non-empty');
    await by('#choose').setInputFiles(file('faq.csv'));
    await contains('#uploadForm','already');
    await by('#choose').setInputFiles(file('HR & IT.csv'));
    await fill('#uploadForm [name=title]','Holiday calendar');
    await click('#uploadForm .primary');
    await contains('#files','Holiday calendar');
    await click('[data-details="2"]');
    await contains('#modal','HR & IT.csv');
    await page.keyboard.press('Escape');
    await click('[data-delete="2"]');
    await click('#cancel');
    assert.ok(!deleted);
    await click('[data-delete="2"]');
    await click('#remove');
    await contains('#total','2');
    assert.equal(deleted,'HR & IT.csv');
    await click('#tabTest');
    await fill('#query','Leave & eligibility?');
    await click('#queryForm summary');
    await fill('#limit','31');
    await click('#queryForm button');
    await contains('#queryForm [role=alert]','no greater');
    await fill('#limit','5');
    await click('#queryForm summary');
    await click('#queryForm button');
    await contains('#hits','Example passage');
    await click('.hit summary');
    await shot('retrieval');
    console.log('PASS document filters, upload validation, indexing, details, deletion, retrieval');
    await click('a[href="#register"]');
    await shown('#employee');
    await shot('register');
    for (const [name,value] of Object.entries({full_name:'Test User',email:'new@example.com',password:'test-only',designation:'Developer',employee_code:'E102',joining_date:'2026-01-01',department_id:'wrong'}))
      await fill('#employee [name='+name+']',value);
    await click('#employee .primary');
    await contains('#employee [role=alert]','UUID');
    await fill('#employee [name=department_id]','11111111-2222-3333-4444-555555555555');
    await click('#employee .primary');
    await contains('#modal','Employee registered');
    assert.equal(registered.employee_code,'E102');
    assert.equal(await by('#employee [name=password]').inputValue(),'');
    await click('#done');
    for (const width of [768,375,320]) {
      await page.setViewportSize({width,height:812});
      await shot('register'+width);
      await click('#expand');
      await click('a[href="#rag"]');
      await click('#tabDocs');
      await contains('#files','handbook.pdf');
      await shot('rag'+width);
      await click('#expand');
      await click('#new');
      await shown('#welcome');
      await shot('chat'+width);
      await click('#expand');
      await click('a[href="#register"]');
      await shown('#register');
    }
    expired=true;
    await click('#expand');
    await click('a[href="#rag"]');
    await contains('#modal','session expired');
    assert.equal(await by('#adminNav').isVisible(),false);
    assert.deepEqual(errors,[]);
    console.log('PASS registration, session expiry and 1440/768/375/320 layouts. No JavaScript errors.');
  } catch(error){console.error(errors);throw error;}
  finally {await browser.close();}
})();
