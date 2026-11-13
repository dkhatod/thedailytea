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
const b=await chromium.launch({headless:true});const p=await b.newPage({viewport:{width:1440,height:1600}});
const errs=[];p.on('pageerror',e=>errs.push(String(e)));
const D=`declared: page_w=793.7 page_h=1122.52 content_h=880.96 content_w=657.64 margin_top=60.47 margin_x=68.03 line_px=22.5 | P1 head.h_px=367.5 head.lines=3 head.line_px=108.16 deck_h_px=25 attribution_px=18`;
const rows=Math.ceil(367.5/22.5);
try{
 await untilReady(BASE);await p.goto(BASE,{waitUntil:'networkidle',timeout:30000});await p.evaluate(()=>document.fonts.ready);
 await p.waitForSelector('article[data-page="A1"] .story-headline',{timeout:20000});
 const clean=await p.evaluate(()=>{
   const sheet=[...document.querySelectorAll('article[data-page="A1"]')].find(a=>!a.querySelector('.sheet.is-off'));
   const item=sheet.querySelector('[data-item="item-00:0"]');
   const head=item.querySelector('.story-headline');const deck=item.querySelector('.story-deck');const body=item.querySelector('.story-body');
   const grid=sheet.querySelector('.grid');const sheetR=sheet.getBoundingClientRect();
   const gR=grid.getBoundingClientRect();
   const hR=head.getBoundingClientRect();const bR=body.getBoundingClientRect();
   const hC=getComputedStyle(head);
   const regionR=item.getBoundingClientRect();
   return {sheetH:sheetR.height,gridTop:gR.top-sheetR.top,gridH:gR.height,headY:hR.top-sheetR.top,headH:hR.height,headFont:hC.fontSize,headLine:hC.lineHeight,headText:head.textContent.trim().slice(0,36),bodyY:bR.top-sheetR.top,bodyBottom:bR.bottom-sheetR.top,headBottom:hR.bottom-sheetR.top,bodyGap:bR.top-hR.bottom,regionBottom:regionR.bottom-sheetR.top,gridBottom:gR.bottom-sheetR.top};
 });
 console.log('ROWS_RESERVED(ceil(367.5/22.5))=',rows,'=>',rows*22.5,'px reserved for head above body');
 console.log('CLEAN_MEASURE',JSON.stringify(clean,null,2));
 // NEGATIVE CONTROL: force body up into headline. A correct measure must now show overlap.
 await p.addStyleTag({content:'article[data-page="A1"] [data-item="item-00:0"] .story-body{transform:translateY(-350px)!important}'});
 await p.evaluate(()=>document.fonts.ready);await new Promise(r=>setTimeout(r,400));
 const defect=await p.evaluate(()=>{
   const sheet=[...document.querySelectorAll('article[data-page="A1"]')].find(a=>!a.querySelector('.sheet.is-off'));
   const item=sheet.querySelector('[data-item="item-00:0"]');const head=item.querySelector('.story-headline');const body=item.querySelector('.story-body');
   const hR=head.getBoundingClientRect();const bR=body.getBoundingClientRect();
   return {defectHeadBottom:hR.bottom-sheet.getBoundingClientRect().top,defectBodyY:bR.top-sheet.getBoundingClientRect().top,defectOverlap:bR.top<hR.bottom};
 });
 console.log('DEFECT_MEASURE',JSON.stringify(defect,null,2));
 await p.addStyleTag({content:'article[data-page="A1"] [data-item="item-00:0"] .story-body{transform:none!important}'});
 await p.screenshot({path:'/tmp/a4_page1.png',fullPage:false});
 console.log('ERRS',JSON.stringify(errs));
 console.log('NEGCTL_PASS=', defect.defectOverlap===true ? 'measure detects injected overlap (check valid)' : 'MEASURE BROKEN: did not detect injected defect');
}catch(e){console.log('PROBE_ERR',String(e));}
finally{await b.close();if(vite.exitCode===null)vite.kill('SIGTERM');}
