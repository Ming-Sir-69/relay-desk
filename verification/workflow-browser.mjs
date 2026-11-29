import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {mkdtemp,mkdir,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import path from 'node:path';
import {createInterface} from 'node:readline';
import {fileURLToPath} from 'node:url';
import {chromium} from 'playwright-core';

const root=fileURLToPath(new URL('../', import.meta.url));
const output=process.env.RELAY_WORKFLOW_MEDIA;
if(output)await mkdir(output,{recursive:true});
const temp=await mkdtemp(path.join(tmpdir(),'relay-workflow-ui-'));
const server=spawn('python3',['-m','backend.server','--port','0','--db',path.join(temp,'verify.sqlite3')],{cwd:root,stdio:['ignore','pipe','inherit']});
const lines=createInterface({input:server.stdout});
let browser;
try{
 const [line]=await once(lines,'line');const base=line.split(' ').at(-1);
 const target=base+'/api/tickets/TK-1042/workflow';
 const read=async()=> (await (await fetch(target)).json()).workflow;
 browser=await chromium.launch({executablePath:process.env.CHROME_BIN||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'});
 const errors=[];
 const page=await browser.newPage({viewport:{width:1440,height:960}});
 page.on('pageerror',e=>errors.push(e.message));
 async function inspect(p,id='TK-1042'){
  await p.goto(base);await p.getByTestId('ticket-'+id).click();
  const open=p.getByTestId('workflow-open');
  if(await open.getAttribute('aria-expanded')!=='true')await open.click();
  await p.getByTestId('workflow-simulate').waitFor();
 }
 await inspect(page);
 const wf=page.getByTestId('workflow');
 const initial=await read();
 assert.match(await wf.innerText(),/pending authorization/i);
 assert.match(await wf.innerText(),/INV-DEMO-1042/);
 if(output){
  await wf.scrollIntoViewIfNeeded();
  await page.screenshot({path:path.join(output,'desktop.png')});
 }
 await page.getByTestId('workflow-simulate').click();
 await page.getByTestId('workflow-simulation').waitFor();
 assert.match(await page.getByTestId('workflow-simulation').innerText(),/human review/i);
 assert.deepEqual(await read(),initial);
 await page.getByTestId('workflow-review-note').fill('Matched the ledger and the policy.');
 await page.getByTestId('workflow-review-approve').click();
 await page.getByTestId('workflow-tasks').waitFor();
 assert.match(await page.getByTestId('workflow-tasks').innerText(),/handoff/i);
 const approved=await read();
 assert.equal(approved.tasks.filter(t=>t.kind==='handoff'&&t.status==='open').length,1);
 await page.reload();await inspect(page);
 assert.match(await page.getByTestId('workflow-tasks').innerText(),/handoff/i);
 const mobile=await browser.newPage({viewport:{width:390,height:844}});
 mobile.on('pageerror',e=>errors.push(e.message));
 await inspect(mobile);
 assert.match(await mobile.getByTestId('workflow-tasks').innerText(),/handoff/i);
 for(const width of [320,390,768,1024,1440]){
  await mobile.setViewportSize({width,height:844});
  assert.equal(await mobile.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,'horizontal overflow '+width);
 }
 await mobile.setViewportSize({width:390,height:844});
 if(output){
  await mobile.getByTestId('workflow-tasks').scrollIntoViewIfNeeded();
  await mobile.screenshot({path:path.join(output,'mobile.png')});
 }
 await page.getByTestId('ticket-status').selectOption({label:'Resolved'});
 await page.waitForFunction(()=>document.querySelector('[data-testid="workflow-tasks"]')?.textContent.includes('Archived'));
 const closed=await read();assert.equal(closed.latest.event,'ticket_resolved');assert.equal(closed.tasks[0].status,'archived');
 await page.getByTestId('ticket-status').selectOption({label:'Open'});
 await page.waitForFunction(()=>document.querySelector('[data-testid="workflow-tasks"]')?.textContent.toLowerCase().includes('recheck'));
 const reopened=await read();assert.ok(reopened.tasks.some(k=>k.kind==='recheck'&&k.status==='open'));
 const t=await (await fetch(base+'/api/tickets',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:'Two card charges on my bill',customer:'Avery',message:'My statement shows two posted charges for invoice INV-DEMO-1043.'})})).json();
 await inspect(page,t.ticket.id);
 assert.match(await page.getByTestId('workflow').innerText(),/two captured|two completed|two settled/i);
 await page.getByTestId('workflow-review-reject').click();
 await page.getByTestId('workflow-tasks').waitFor();
 const rejected=(await (await fetch(base+'/api/tickets/'+t.ticket.id+'/workflow')).json()).workflow;
 assert.equal(rejected.latest.review.status,'rejected');assert.equal(rejected.tasks[0].kind,'evidence_review');
 assert.deepEqual(errors,[]);
 console.log('PASS desktop and phone workflow, evidence, read-only policy comparison, approval, rejection, real tasks, refreshed and reopened history, five viewport widths');
}finally{
 await browser?.close();
 if(server.exitCode===null&&server.signalCode===null){const exit=once(server,'exit');server.kill();await exit}
 await rm(temp,{recursive:true,force:true});
}
