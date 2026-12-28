// 타임라인을 프레임으로 뽑아 mp4 로 묶는다.
//   node promo/render.js                       → dist/crex-promo.mp4 (1080p60, 무음)
//   node promo/render.js --stills 1.2,7,30.5   → 해당 시각의 정지 화면만
//   node promo/render.js --cues                → 큐시트 CSV 만
const {chromium}=require('playwright');const {spawn,execFileSync}=require('child_process');
const http=require('http'),fs=require('fs'),path=require('path'),os=require('os');
const arg=(k,d)=>{const i=process.argv.indexOf('--'+k);return i<0?d:process.argv[i+1]};
const FPS=+arg('fps',60),JOBS=+arg('jobs',os.cpus().length),ROOT=__dirname,OUT=path.resolve(arg('out',path.join(ROOT,'..','dist','crex-promo.mp4')));
const MIME={'.html':'text/html','.js':'text/javascript','.css':'text/css','.png':'image/png','.woff2':'font/woff2','.txt':'text/plain; charset=utf-8'};
const srv=http.createServer((q,s)=>{const f=path.join(ROOT,path.normalize(decodeURIComponent(q.url.split('?')[0])));fs.readFile(f,(e,b)=>{s.writeHead(e?404:200,{'Content-Type':MIME[path.extname(f)]||'application/octet-stream'});s.end(e?'':b)})});
(async()=>{
 await new Promise(r=>srv.listen(0,'127.0.0.1',r));const url=`http://127.0.0.1:${srv.address().port}/index.html`;
 fs.mkdirSync(path.dirname(OUT),{recursive:true});
 const open=async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1920,height:1080}});p.on('pageerror',e=>{console.error(e);process.exit(1)});await p.goto(url);await p.waitForFunction('window.READY');return [b,p]};
 const [b0,p0]=await open();const {dur,cues}=await p0.evaluate(()=>({dur:DUR,cues:CUES}));
 const st=arg('stills');
 if(st){const dir=path.resolve(arg('dir','stills'));fs.mkdirSync(dir,{recursive:true});for(const t of st.split(',')){await p0.evaluate(t=>renderAt(t),+t);await p0.screenshot({path:path.join(dir,`t${(+t).toFixed(2).padStart(6,'0')}.png`)})}await b0.close();srv.close();return}
 await b0.close();
 const mmss=t=>`${String(Math.floor(t/60)).padStart(2,'0')}:${(t%60).toFixed(2).padStart(5,'0')}`;
 fs.writeFileSync(OUT.replace(/\.mp4$/,'-cues.csv'),'\ufeff시각(초),시각,장면,종류,내용\n'+cues.sort((a,b)=>a.t-b.t).map(c=>[c.t,mmss(c.t),c.scene,c.kind,`"${c.what.replace(/"/g,'""')}"`].join(',')).join('\n')+'\n');
 if(process.argv.includes('--cues')){srv.close();return}
 const total=Math.round(dur*FPS),tmp=fs.mkdtempSync(path.join(os.tmpdir(),'crex-promo-')),n=JOBS,parts=[];let done=0;
 // 구간을 나눠 각각 인코딩하고 이어 붙인다. 렌더가 t 의 순수 함수라 순서가 상관없다.
 await Promise.all([...Array(n)].map(async(_,j)=>{const a=Math.floor(total*j/n),z=Math.floor(total*(j+1)/n),f=path.join(tmp,`p${j}.mp4`);parts[j]=f;
  const ff=spawn('ffmpeg',['-y','-loglevel','error','-f','image2pipe','-framerate',FPS,'-c:v','mjpeg','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','medium','-crf','17','-threads','1','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv',f],{stdio:['pipe','inherit','inherit']});
  const [b,p]=await open();
  for(let i=a;i<z;i++){await p.evaluate(t=>renderAt(t),i/FPS);const s=await p.screenshot({type:'jpeg',quality:96});if(!ff.stdin.write(s))await new Promise(r=>ff.stdin.once('drain',r));if(++done%600===0)console.log(`${done}/${total}`)}
  ff.stdin.end();await new Promise((r,x)=>ff.on('close',c=>c?x(new Error('ffmpeg '+c)):r()));await b.close()}));
 fs.writeFileSync(path.join(tmp,'l.txt'),parts.map(f=>`file '${f}'`).join('\n'));
 execFileSync('ffmpeg',['-y','-loglevel','error','-f','concat','-safe','0','-i',path.join(tmp,'l.txt'),'-c','copy','-movflags','+faststart',OUT]);
 fs.rmSync(tmp,{recursive:true});srv.close();console.log(OUT)})();
