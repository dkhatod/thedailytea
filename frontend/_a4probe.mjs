import { spawn } from 'node:child_process';
import { createServer as createPortServer } from 'node:net';
import { chromium } from 'playwright';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const repo = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const frontend = path.join(repo, 'frontend');
function freePort(){return new Promise((res,rej)=>{const s=createPortServer();s.once('error',rej);s.listen(0,'127.0.0.1',()=>{const p=s.address().port;s.close(()=>res(p));});});}
async function untilReady(url){const e=Date.now()+60000;while(Date.now()<e){try{const r=await fetch(url);if(r.ok)return;}catch{}await new Promise(r=>setTimeout(r,100));}throw new Error('not ready');}
const port=await freePort();
const vite=spawn(process.execPath,['node_modules/vite/bin/vite.js','--host','127.0.0.1','--port',String(port),'--strictPort'],{cwd:frontend,stdio:'ignore',env:{...process.env,NODE_ENV:'development'}});
const BASE=`http://127.0.0.1:${port}/workbench/plan?snapshot=long-read&shape=a4&chrome=0`;
const browser=await chromium.launch({headless:true});
const page=await browser.newPage({viewport:{width:1440,height:1600}});
const errs=[];page.on('pageerror',e=>errs.push(String(e)));page.on('console',m=>{if(m.type()==='error')errs.push('console:'+m.text());});
try{
 await untilReady(BASE);
 await page.goto(BASE,{waitUntil:'networkidle',timeout:30000});
 await page.evaluate(()=>document.fonts.ready);
 await page.waitForSelector('article[data-page="A1"]',{timeout:20000});
 const dom=await page.evaluate(()=>{
   const sheet=document.querySelector('article[data-page="A1"]');
   const items=[...sheet.querySelectorAll('[data-item]')].map(el=>({id:el.getAttribute('data-item'),hasHead:!!el.querySelector('.story-headline'),hasBody:!!el.querySelector('.story-body'),role:el.getAttribute('data-role')||el.className}));
   const classes=[...document.querySelectorAll('*')].map(e=>e.className).filter(c=>typeof c==='string'&&c&&/story|sheet|grid|content|head|body|stack/.test(c));
   return {itemIds:items.map(i=>i.id),sampleClasses:[...new Set(classes)].slice(0,25),nItems:items.length};
 });
 console.log('ERRS',JSON.stringify(errs));
 console.log('ITEMS',JSON.stringify(dom,null,2));
}catch(e){console.log('PROBE_ERR',String(e));}
finally{await browser.close();if(vite.exitCode===null)vite.kill('SIGTERM');}
