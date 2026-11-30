import {chromium} from '../verification/node_modules/playwright-core/index.mjs';
import {mkdir,readFile} from 'node:fs/promises';
import {createServer} from 'node:http';
import {existsSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const root=fileURLToPath(new URL('../',import.meta.url));
const out=process.env.RELAY_FRAMES || path.join(root,'motion-automation','.render');
const timeline=process.env.RELAY_STILLS ? process.env.RELAY_STILLS.split(',').map(t=>Math.round(Number(t)*30)) : Array.from({length:46*30},(_,f)=>f);
const total=timeline.length;
await mkdir(out,{recursive:true});
const server=createServer(async(req,res)=>{
 const pathname=new URL(req.url,'http://localhost').pathname;
 if(!/^\/(motion-automation\/(scene\.html|story-data\.js)|frontend\/public\/brand\/[a-z-]+\.svg)$/.test(pathname)){res.writeHead(404).end();return}
 try{const bytes=await readFile(path.join(root,pathname));res.writeHead(200,{'Content-Type':pathname.endsWith('js')?'application/javascript':pathname.endsWith('svg')?'image/svg+xml':'text/html;charset=utf-8'}).end(bytes)}
 catch{res.writeHead(404).end()}
});
await new Promise(ok=>server.listen(0,'127.0.0.1',ok));
const macChrome='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const b=await chromium.launch({executablePath:process.env.CHROME_BIN||(existsSync(macChrome)?macChrome:undefined)});
try{
 const workers=Math.min(total,4);
 await Promise.all(Array.from({length:workers},(_,i)=>i).map(async i=>{
  const p=await b.newPage({viewport:{width:1080,height:1920},reducedMotion:'no-preference'});
  const errors=[];p.on('pageerror',e=>errors.push(e.message));
  try{
   await p.goto('http://127.0.0.1:'+server.address().port+'/motion-automation/scene.html'+(process.env.RELAY_PAIRED ? '?paired' : ''));
   await p.waitForFunction(()=>typeof window.render==='function');
   await p.evaluate(()=>window.ready);
   for(let j=Math.floor(i*total/workers);j<Math.floor((i+1)*total/workers);j++){
    const f=timeline[j];
    const label = await p.evaluate(t => {
      window.render(t);
      return document.body.innerText.match(/\b(?:demo|fictional|synthetic|test(?:ing)?|sample data|prototype)\b|演示|测试/i)?.[0];
    }, f/30);
    if(label) throw Error('Unexpected on-screen label: '+label);
    if(errors.length)throw Error(errors.join('\n'));
    await p.screenshot({path:path.join(out,String(f).padStart(4,'0')+'.png'),animations:'disabled'});
   }
  }finally{await p.close()}
 }));
 console.log('Rendered',total,'frames');
}finally{await b.close();server.close()}
