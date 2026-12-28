// 실제 관제 화면을 찍는다. 임시 경로와, 각본 서버라 의미가 없는 소요 시간은 가린다.
const {chromium}=require('playwright');const fs=require('fs');const path=require('path');
const url=process.argv[2]||'http://127.0.0.1:18765';const out=path.join(__dirname,'..','assets');
const font=n=>'data:font/woff2;base64,'+fs.readFileSync(path.join(out,'fonts',n)).toString('base64');
(async()=>{
const b=await chromium.launch();const p=await b.newPage({viewport:{width:1600,height:860},deviceScaleFactor:2});
await p.goto(url);await p.waitForTimeout(800);
await p.addStyleTag({content:`@font-face{font-family:PV;src:url(${font('PretendardVariable.woff2')});font-weight:45 920}
@font-face{font-family:JB;src:url(${font('jetbrains-mono-latin-500-normal.woff2')})}
:root{--sans:PV,sans-serif;--mono:JB,PV,monospace}.toast{display:none!important}`});
await p.click('#btn-run');await p.waitForTimeout(5500);
const clean=()=>p.evaluate(()=>{
 document.getElementById('where-workspace').textContent='D:\\work\\shop';
 document.getElementById('where-config').textContent='D:\\work\\shop\\crex.json';
 document.getElementById('where-reports').textContent='D:\\work\\shop\\reports';
 document.getElementById('chip-repo').textContent='저장소 shop';
 const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);const hit=[];
 while(w.nextNode())if(/^\s*\d+(\.\d+)?\s*m?s\s*$/.test(w.currentNode.data))hit.push(w.currentNode);
 hit.forEach(n=>n.data='\u00a0');
 return hit.length});
console.log('가린 시간 표기',await clean());
await p.screenshot({path:path.join(out,'dash.png')});
const rects=await p.evaluate(()=>{const o={};const lanes=[...document.querySelectorAll('section,.lane,.panel')];
 for(const e of lanes){const h=e.querySelector('h2,h3');if(h){const r=e.getBoundingClientRect();o[h.textContent.trim().slice(0,16)]=[r.x,r.y,r.width,r.height].map(Math.round)}}return o});
console.log(JSON.stringify(rects));
await p.locator('.btn-ignore-add').last().click();await p.waitForTimeout(500);await clean();
await p.screenshot({path:path.join(out,'dash-ignore.png')});
await b.close()})()
