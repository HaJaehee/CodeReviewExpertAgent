// 시각 t 만으로 화면이 결정되는 작은 타임라인. 상태를 쌓지 않으므로
// 아무 프레임이나 따로 뽑을 수 있고, 여러 프로세스로 나눠 렌더할 수 있다.
const stage=document.getElementById('stage');
const clamp=(v,a=0,b=1)=>Math.min(b,Math.max(a,v));
const E={lin:x=>x,out:x=>1-Math.pow(1-x,3),expo:x=>x>=1?1:1-Math.pow(2,-10*x),in:x=>x*x*x,
 io:x=>x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2,ioq:x=>x<.5?16*x**5:1-Math.pow(-2*x+2,5)/2,
 back:x=>1+2.2*Math.pow(x-1,3)+1.2*Math.pow(x-1,2)};
const p=(t,a,d,e=E.expo)=>e(clamp((t-a)/d));            // a 초에 시작해 d 초 동안 0→1
const mix=(a,b,k)=>a+(b-a)*k;
function el(par,cls,html='',st={}){const e=document.createElement('div');e.className=cls;e.innerHTML=html;Object.assign(e.style,st);par.appendChild(e);return e}
const box=(par,cls,x,y,w,h,html='',st={})=>el(par,'a '+cls,html,{left:x+'px',top:y+'px',...(w?{width:w+'px'}:{}),...(h?{height:h+'px'}:{}),...st});
function tf(e,{x=0,y=0,s=1,r=0,o=1}={}){const v=o>.002;e.style.visibility=v?'':'hidden';if(!v)return;
 e.style.opacity=o;e.style.transform=`translate(${x.toFixed(2)}px,${y.toFixed(2)}px) scale(${s}) rotate(${r}deg)`}
// 낱말 단위로 마스크 아래에서 올라오는 글자
function words(par,cls,x,y,html,st={}){
 const e=box(par,cls,x,y,0,0,'',st);const tmp=document.createElement('div');tmp.innerHTML=html;const ws=[];
 const add=(txt,c)=>txt.split(/( |\n)/).forEach(k=>{if(k==='\n'){e.appendChild(document.createElement('br'));return}
  if(k===' '){e.appendChild(document.createTextNode(' '));return} if(!k)return;
  const w=document.createElement('span');w.className='w '+c;const i=document.createElement('i');i.textContent=k;w.appendChild(i);e.appendChild(w);ws.push(i)});
 tmp.childNodes.forEach(n=>n.nodeType===3?add(n.data,''):n.tagName==='BR'?e.appendChild(document.createElement('br')):add(n.textContent,n.className));
 // 태그 뒤에 조사가 바로 붙는 경우("142<..>번") 줄바꿈이 끼지 않게 nowrap 을 전제로 한다
 return {e,draw(t,a,b=1e9){const out=p(t,b,.35,E.in);
  e.style.visibility=(t<a||out>=1)?'hidden':'';ws.forEach((w,i)=>{const k=p(t,a+i*.055,.7);w.style.transform=`translateY(${(1-k)*115-out*0}%)`});
  e.style.opacity=1-out;e.style.transform=`translateY(${-out*24}px)`}}}
const KW=/^(return|if|const|bool|int|long|void|static|auto|class|struct|namespace|public|private|nullptr|false|true)$/;
function hl(s){return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/(\/\/.*$)|(".*?")|\b([A-Za-z_]\w*)\b(?=(\()?)|\b(\d+)\b/g,(m,c,q,id,pa,n)=>
 c?`<span class=cm>${c}</span>`:q?`<span class=st>${q}</span>`:n?`<span class=nu>${n}</span>`:id==='lt'||id==='amp'?m:KW.test(id)?`<span class=kw>${id}</span>`:pa?`<span class=fn>${id}</span>`:/^(std|Record|OrderService|lock_guard|mutex|string)$/.test(id)?`<span class=ty>${id}</span>`:m)}
const type=(e,s,t,a,cps,cur='')=>{const n=Math.floor(clamp((t-a)*cps,0,s.length));e.textContent=s.slice(0,n)+(cur&&t>=a-.2&&(n<s.length||Math.floor(t*2)%2===0)?cur:'')};
const rnd=i=>{const x=Math.sin(i*127.1+311.7)*43758.5453;return x-Math.floor(x)};
const SC=[],CUES=[];
function scene(dur,name,build){const root=el(stage,'sc');const start=SC.reduce((a,s)=>a+s.dur,0);
 const cue=(at,kind,what)=>CUES.push({t:+(start+at).toFixed(2),scene:name,kind,what});
 CUES.push({t:start,scene:name,kind:'장면',what:dur+'초'});
 const draw=build(root,cue,dur);SC.push({start,dur,name,root,draw})}
let DUR=0;
function renderAt(t){SC.forEach(s=>{const lt=t-s.start;const on=lt>=0&&lt<s.dur;s.root.style.display=on?'':'none';if(on)s.draw(lt)})}
