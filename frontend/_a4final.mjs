import { spawn } from 'node:child_process';
import { createServer as createPortServer } from 'node:net';
import { chromium } from 'playwright';
import path from 'node:path'; import { fileURLToPath } from 'node:url';
const repo=path.dirname(path.dirname(fileURLToPath(import.meta.url)));const frontend=path.join(repo,'frontend');
function freePort(){return new Promise((res,rej)=>{const s=createPortServer();s.once('error',rej);s.listen(0,'127.0.0.1',()=>{const p=s.address().port;s.close(()=>res(p));});});}
async function untilReady(u){const e=Date.now()+60000;while(Date.now()<e){try{const r=await fetch(u);if(r.ok)return;}catch{}await new Promise(r=>setTimeout(r,100));}throw new Error('not ready');}
const port=await freePort();
const vite=spawn(process.execPath,['node_modules/vite/bin/vite.js','--host','127.0.0.1','--port',String(port),'--strictPort'],{cwd:frontend,stdio:'ignore',env:{...process.env,NODE_ENV:'development'}});
const BASE=`http://127.0.0.1:${port}/workbench/plan?snapshot=long-read&shape=a4&chrome=0`;
const b=await chromium.launch({headless:true});const pg=await b.newPage({viewport:{width:1440,height:1600}});
try{
 await untilReady(BASE);await pg.goto(BASE,{waitUntil:'networkidle',timeout:30000});await pg.evaluate(()=>document.fonts.ready);
 await pg.waitForSelector('article[data-page="A1"] .story-headline',{timeout:20000});
 const m=await pg.evaluate(()=>{
   const sheet=[...document.querySelectorAll('article[data-page="A1"]')].find(a=>!a.querySelector('.sheet.is-off'));
   const item=sheet.querySelector('[data-item="item-00:0"]');
   const img=item.querySelector('img, picture img, [src*="image"]');
   const storyEl=item.querySelector('.story')||item;
   const imgR=img?img.getBoundingClientRect():null;
   const sheetS=getComputedStyle(sheet);
   const transform=getComputedStyle(sheet).transform;
   const matrix=transform!=='none'?CSSMatrix?new DOMMatrix(transform):null:null;
   const sx=matrix?matrix.a:1;
   const grid=sheet.querySelector('.grid');const gR=grid.getBoundingClientRect();const sR=sheet.getBoundingClientRect();
   const body=item.querySelector('.story-body');const bR=body.getBoundingClientRect();
   const clip=getComputedStyle(body).overflow;
   return {
     imgDeclaredPx:484.5, imgMeasuredPx:imgR?imgR.height:null,
     scaleX:imgR?Math.round(imgR.height/484.5*1000)/1000:sx,
     transform, sheetH:sR.height, gridBottomFromSheet:gR.bottom-sR.top, bodyBottomFromSheet:bR.bottom-sR.top, bodyOverflow:bR.bottom-gR.bottom, bodyOverflowVisible:clip
   };
 });
 console.log('SCALE/EVIDENCE',JSON.stringify(m,null,2));
 // PROPER negative control: force headline DOWN 400px to guarantee it hits the body column.
 await pg.addStyleTag({content:'article[data-page="A1"] [data-item="item-00:0"] .story-headline{transform:translateY(420px)!important}'});
 await pg.evaluate(()=>document.fonts.ready);await new Promise(r=>setTimeout(r,400));
 const d=await pg.evaluate(()=>{
   const sheet=[...document.querySelectorAll('article[data-page="A1"]')].find(a=>!a.querySelector('.sheet.is-off'));
   const item=sheet.querySelector('[data-item="item-00:0"]');
   const head=item.querySelector('.story-headline');const body=item.querySelector('.story-body');
   const sR=sheet.getBoundingClientRect();
   return {headBottomDropped:head.getBoundingClientRect().bottom-sR.top, bodyTop:body.getBoundingClientRect().top-sR.top, overlaps:body.getBoundingClientRect().top<head.getBoundingClientRect().bottom};
 });
 console.log('NEGCTL(strong) OVERLAP_DETECTED=',d.overlaps,JSON.stringify(d));
 await pg.addStyleTag({content:'article[data-page="A1"] [data-item="item-00:0"] .story-headline{transform:none!important}'});
}catch(e){console.log('ERR',String(e));}
finally{await b.close();if(vite.exitCode===null)vite.kill('SIGTERM');}
