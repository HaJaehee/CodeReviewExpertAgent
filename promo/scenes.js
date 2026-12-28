// 장면 길이는 전부 2초의 배수다. 나중에 120BPM 음악을 깔면 컷이 마디에 맞는다.
let SRC=[],STO=[];
const L4=['입력','생성','규칙 검사','교차 판정'];
function steps(par,on){ // 오른쪽 위의 네 겹 표시
 const g=box(par,'',1300,96,500,60);const it=L4.map((n,i)=>box(g,'',i*128,0,116,60,`<div style="height:6px;border-radius:3px;background:var(--line)"><div class=f style="height:6px;border-radius:3px;background:var(--gen)"></div></div><div style="font-size:24px;margin-top:12px;color:${on.includes(i+1)?'var(--fg)':'var(--faint)'}">${n}</div>`));
 return t=>it.forEach((e,i)=>{const f=e.querySelector('.f');const k=on.indexOf(i+1);f.style.width=(i+1<on[0]?100:k<0?0:100*p(t,.3+k*4.2,.8))+'%';})}
// 장면의 드나듦과 느린 카메라 전진. 글자가 멈춘 동안에도 화면이 죽어 보이지 않게 한다.
const fade=(root,t,dur,d=.3)=>{root.style.opacity=Math.min(p(t,0,d,E.lin),1-p(t,dur-d,d,E.lin));
 root.style.willChange='transform';root.style.transform=`scale(${1+.028*t/dur+.05*p(t,dur-d,d,E.in)})`};

function build(){
/* A ─ 없는 줄 번호 ─────────────────────────────── */
scene(8,'없는 387번째 줄',(r,cue)=>{
 const LH=46,wrap=box(r,'',130,0,1100,1080),col=box(wrap,'',0,0,1100,10);
 const ls=SRC.map((s,i)=>{const e=el(col,'ln',`<span class=faint style="display:inline-block;width:76px;text-align:right;margin-right:44px">${i+1}</span>${hl(s)}`,{top:i*LH+'px',fontSize:'29px'});return e});
 const card=box(r,'pan',1080,250,700,0,`<div style="display:flex;align-items:center;gap:16px;font-size:28px;color:var(--dim)"><span style="width:14px;height:14px;border-radius:7px;background:var(--drop)"></span>AI 리뷰</div><div class=tx style="font-size:46px;font-weight:650;line-height:1.4;margin-top:22px;height:130px;letter-spacing:-.02em;white-space:pre"></div>`,{padding:'34px 40px',boxShadow:'0 30px 80px rgba(0,0,0,.55)'});
 const tx=card.querySelector('.tx');
 const h1=words(r,'h1',250,560,'이 파일은 <b class=gen>214줄</b>입니다.',{fontSize:'96px'}),h2=words(r,'h1',250,700,'<b class=drop>387번째 줄</b>은 없습니다.',{fontSize:'96px'});
 cue(.6,'효과음','리뷰 카드 등장');cue(1,'효과음','타이핑 1.4초');cue(3,'효과음','빠른 스크롤 1.8초');cue(4.8,'효과음','스크롤이 214줄에서 멈춤');cue(6,'강조','"387번째 줄은 없습니다"');
 const pos=t=>mix(-60,213*LH-430,p(t,3,1.8,E.ioq));
 return t=>{const y=pos(t),v=Math.abs(pos(t+1/120)-pos(t-1/120));
  ls.forEach((e,i)=>{const yy=i*LH-y;e.style.display=yy>-60&&yy<1100?'':'none'});
  col.style.transform=`translateY(${-y}px)`;document.getElementById('mbg').setAttribute('stdDeviation','0 '+(Math.min(26,v*.16)).toFixed(1));wrap.style.filter=v>8?'url(#mb)':'';
  wrap.style.opacity=p(t,0,.5,E.lin)*mix(1,.5,p(t,5,.6));
  const k=p(t,.5,.7,E.back);const out=p(t,6.05,.9,E.in);tf(card,{y:(1-k)*60+out*900,s:mix(.92,1,k),r:out*9,o:p(t,.5,.25,E.lin)});
  type(tx,'387번째 줄에서\n널 역참조가 발생합니다.',t,1,17);
  h1.draw(t,4.9);h2.draw(t,6);r.style.opacity=1-p(t,7.75,.25,E.lin)}});

/* B ─ 오탐 더미 ────────────────────────────────── */
scene(4,'가짜 지적이 쌓인다',(r,cue)=>{
 const T=['1024번째 줄 메모리 누수','존재하지 않는 함수 호출','이미 검사한 값 재검사 요구','512번째 줄 경쟁 상태','쓰지 않는 변수 사용','없는 헤더 누락 지적','락을 잡았는데 락 없음','387번째 줄 널 역참조'];
 const g=box(r,'',0,0,1920,1080,'',{transformOrigin:'50% 50%'});const cs=[];
 for(let i=0;i<70;i++){const c=i%7,q=Math.floor(i/7),real=i===11;
  cs.push([box(g,'pan',-130+c*312+(q%2)*70,-70+q*124,296,106,`<div style="font-size:24px;color:${real?'var(--keep)':'var(--faint)'};margin-bottom:8px">${real?'진짜 결함':'오탐'}</div><div style="font-size:24px;font-weight:550;white-space:nowrap">${real?'142번째 줄 널 역참조':T[(i*5)%8]}</div>`,{padding:'16px 20px',...(real?{borderColor:'var(--keep)'}:{})}),real?.1:.12+rnd(i)*1.5,real])}
 const veil=box(r,'',0,330,1920,420,'',{background:'linear-gradient(transparent,rgba(11,14,20,.94) 22%,rgba(11,14,20,.94) 78%,transparent)'});
 const a=words(r,'h1',0,430,'가짜 지적이 쌓이면',{width:'1920px',textAlign:'center',fontSize:'88px'}),b=words(r,'h1',0,548,'<b class=keep>진짜 지적</b>도 읽히지 않습니다.',{width:'1920px',textAlign:'center',fontSize:'88px'});
 cue(.1,'효과음','카드가 쏟아짐 1.6초');cue(3.6,'효과음','카드가 한 점으로 빨려듦');
 return t=>{const im=p(t,3.45,.55,E.in);cs.forEach(([e,a,real],i)=>{const k=p(t,a,.35,E.out);const x=parseFloat(e.style.left)+148,y=parseFloat(e.style.top)+53;
   tf(e,{x:(960-x)*im,y:(540-y)*im-(1-k)*50,s:mix(1.35,1,k)*(1-im*.96),o:k*(real?mix(1,.3,p(t,1.9,.6)):.8)})});
  g.style.transform=`scale(${1.12-.06*t/4})`;veil.style.opacity=p(t,.5,.5)*(1-im);a.draw(t,.6,3.3);b.draw(t,1.7,3.3)}});

/* C ─ 이름 ─────────────────────────────────────── */
scene(6,'CREX',(r,cue)=>{
 const cur=box(r,'',0,300,26,250,'',{background:'var(--gen)'});
 const ch=[...'CREX'].map((c,i)=>box(r,'m',530+i*215,270,215,310,c,{fontSize:'330px',fontWeight:800,lineHeight:'310px',textAlign:'center',color:'var(--gen)'}));
 const full=words(r,'h2',0,606,'<b class=fgx>C</b>ode <b class=fgx>R</b>eview <b class=fgx>EX</b>pert',{width:'1920px',textAlign:'center',fontSize:'46px'});
 const s=words(r,'h1',0,716,'폐쇄망 안에서 도는 AI 코드 리뷰',{width:'1920px',textAlign:'center',fontSize:'66px'}),l=words(r,'h2',0,836,'C++ · C# · Python',{width:'1920px',textAlign:'center'});
 cue(0,'강조','로고 등장 — 음악 본편 시작 지점');[.35,.5,.65,.8].forEach(x=>cue(x,'효과음','글자 하나씩'));
 return t=>{const n=t<.35?0:Math.min(4,1+Math.floor((t-.35)/.15));
  ch.forEach((e,i)=>tf(e,{o:i<n?1:0,y:(1-p(t,.35+i*.15,.5))*-26}));
  tf(cur,{x:mix(947,n>0?530+n*215+4:947,1),s:1,o:(t<1.6||Math.floor(t*2)%2===0?1:0)*p(t,0,.12)*(1-p(t,2.4,.2))});
  full.draw(t,1.3);s.draw(t,2);l.draw(t,2.9);r.style.opacity=1-p(t,5.7,.3,E.lin);r.style.transform=`scale(${1+.02*t/6})`}});

/* D ─ 파이프라인 ───────────────────────────────── */
scene(6,'다섯 단계',(r,cue,dur)=>{
 const h=words(r,'h1',120,130,'리뷰 한 번에 다섯 단계를 거칩니다.'),s=words(r,'h2',124,246,'결함을 찾는 모델과 그 말을 의심하는 모델이 따로 있습니다.');
 const N=[['청킹','바뀐 함수 단위로\n자릅니다','--fg'],['그라운딩','정적분석으로\n사실부터 모읍니다','--fg'],['생성','Qwen3.6-27B가\n결함을 짚습니다','--gen'],['검증','Gemma 4 26B가\n다시 판정합니다','--ver'],['리포트','확인된 지적만\n남습니다','--keep']];
 const W=304,G=40,X=120,Y=500;const rail=box(r,'',X,Y+118,1680,4,'',{background:'var(--line)'}),pr=box(r,'',X,Y+118,1680,4,'',{background:'linear-gradient(90deg,var(--fg),var(--gen) 45%,var(--ver) 70%,var(--keep))',transformOrigin:'0 50%'});
 const bs=N.map((n,i)=>{const e=box(r,'pan',X+i*(W+G),Y,W,240,`<div class=t style="font-size:44px;font-weight:700">${n[0]}</div><div style="font-size:28px;line-height:1.45;color:var(--dim);margin-top:18px;white-space:pre">${n[1]}</div>`,{padding:'34px 32px'});return [e,n[2]]});
 const dots=[0,1,2].map(i=>box(r,'',0,0,26,26,'',{borderRadius:'13px',background:'var(--gen)'}));
 const c1=box(r,'h2',X+2*(W+G),Y+300,W,0,'지적 3건',{color:'var(--gen)',textAlign:'center'}),c2=box(r,'h2',X+4*(W+G),Y+300,W,0,'지적 1건',{color:'var(--keep)',textAlign:'center'});
 [0,1,2,3,4].forEach(i=>cue(1+i*.65,'효과음','단계 '+(i+1)+' 켜짐'));
 return t=>{fade(r,t,dur);h.draw(t,.2);s.draw(t,.5);
  const k=p(t,1,3,E.lin);pr.style.transform=`scaleX(${k})`;tf(rail,{o:p(t,.6,.4)});
  bs.forEach(([e,c],i)=>{const a=p(t,.5+i*.08,.7),on=p(t,1+i*.65,.45);tf(e,{y:(1-a)*50-on*8,o:a});e.style.borderColor=on>.3?`var(${c==='--fg'?'--dim':c})`:'var(--line)';e.querySelector('.t').style.color=on>.3?`var(${c})`:'var(--faint)'});
  dots.forEach((d,i)=>{const m=p(t,2.75+i*.08,.75,E.io),x0=X+2*(W+G)+W/2-50+i*37,x1=X+3*(W+G)+W/2-50+i*37,q=p(t,3.6+i*.05,.7,i===0?E.io:E.in);
   const live=i===0;const x=mix(mix(x0,x1,m),live?X+4*(W+G)+W/2-13:x1,q);d.style.background=q>.05?(live?'var(--keep)':'var(--drop)'):'var(--gen)';
   tf(d,{x,y:Y+272+(live?0:q*330),o:p(t,2.4+i*.08,.3)*(live?1:1-q)})});
  tf(c1,{y:20*(1-p(t,2.5,.5)),o:p(t,2.5,.5)*(1-.5*p(t,3.4,.4))});tf(c2,{y:20*(1-p(t,4.2,.5)),o:p(t,4.2,.5)})}});

/* E ─ 1. 번호표 ────────────────────────────────── */
scene(6,'방어선 1 · 번호표',(r,cue,dur)=>{
 const h=words(r,'h1',120,130,'줄마다 번호표를 붙입니다.'),s=words(r,'h2',124,246,'모델이 줄을 직접 세거나 짐작하지 않아도 됩니다.'),st=steps(r,[1]);
 const P=box(r,'pan',120,390,1680,590);const rows=[];
 for(let n=138;n<=146;n++){const add=n>=141&&n<=143,y=30+(n-138)*59;
  const bg=box(P,'',0,y-3,1677,59,'',{background:'rgba(74,222,128,.09)'});if(!add)bg.style.display='none';
  const tag=box(P,'m',40,y,0,0,`[${add?'added':'unchanged'} @${n}]`,{fontSize:'33px',lineHeight:'53px',color:add?'var(--keep)':'var(--faint)',fontWeight:add?700:400});
  const code=box(P,'m',40,y,0,0,hl(SRC[n-1]),{fontSize:'33px',lineHeight:'53px'});rows.push([bg,tag,code,add,n-138])}
 rows.forEach(x=>cue(1.3+x[4]*.13,'효과음','번호표 '+(138+x[4])));
 return t=>{fade(r,t,dur);h.draw(t,.2);s.draw(t,.55);st(t);const a=p(t,.2,.8);tf(P,{y:(1-a)*60,o:a});
  rows.forEach(([bg,tag,code,add,i])=>{const k=p(t,1.3+i*.13,.6);tf(tag,{x:(1-k)*-60,o:k});tf(code,{x:mix(0,400,p(t,1.15+i*.13,.6)),o:mix(1,add?1:.5,k)});bg.style.opacity=k});}});

/* F ─ 2. 고를 수 없는 번호 (핵심 장면) ─────────── */
scene(10,'방어선 2 · 번호 제한',(r,cue,dur)=>{
 const h=words(r,'h1',120,130,'그냥 두면 아무 번호나 나옵니다.'),h2=words(r,'h1',120,130,'CREX는 <b class=keep>바뀐 줄</b>만 남깁니다.'),s2=words(r,'h2',124,246,'모델이 답을 쓰는 순간에 선택지를 제한합니다.'),h3=words(r,'h1',120,130,'<b class=drop>387</b>은 생성될 수 없습니다.'),s3=words(r,'h2',124,246,'나온 뒤에 거르는 방식이 아닙니다. 룰 이름도 똑같이 제한합니다.'),st=steps(r,[2]);
 const C=25,cw=67.2,ch=42,X=120,Y=350,ns=[];
 for(let n=1;n<=400;n++){const c=(n-1)%C,q=Math.floor((n-1)/C);const ok=n>=141&&n<=143;
  const e=box(r,'m',X+c*cw,Y+q*ch,cw,ch,n,{fontSize:'25px',lineHeight:ch+'px',textAlign:'center',color:'var(--dim)'});
  ns.push({e,n,ok,x:X+c*cw+cw/2,y:Y+q*ch+ch/2,d:Math.hypot(c-15.5,(q-5)*.7)})}
 const x0=box(r,'',0,0,96,52,'',{border:'3px solid var(--drop)',borderRadius:'10px'});
 const F=72,adv=F*.6,str='"line": { "enum": [141, 142, 143] }',W=str.length*adv,x1=(1920-W)/2;
 const pre=box(r,'m',x1,560,0,0,str.replace(/14\d/g,'   '),{fontSize:F+'px',lineHeight:'110px',color:'var(--dim)'});
 const tgt=i=>x1+(str.indexOf('14'+(1+i))+1.5)*adv;
 const out=box(r,'pan m',560,760,800,120,'',{fontSize:'46px',lineHeight:'117px',textAlign:'center'});
 cue(.2,'효과음','숫자판이 퍼짐');cue(1.9,'효과음','387 경고');cue(3.8,'강조','셔터 — 400개 중 3개만 남음');cue(5.8,'효과음','세 숫자가 모여 enum 이 됨');cue(7.6,'효과음','142 선택');
 return t=>{fade(r,t,dur);h.draw(t,.2,3.4);h2.draw(t,3.9,6.9);s2.draw(t,4.3,6.9);h3.draw(t,7.4);s3.draw(t,7.8);st(t);
  const n387=ns[386],fl=Math.sin(t*9)*.5+.5;
  ns.forEach((o,i)=>{const inn=p(t,.15+o.d*.045,.45);
   if(o.ok){const j=o.n-141,g=p(t,5.7+j*.08,1.1,E.ioq);o.e.style.color=t>3.8?'var(--keep)':'var(--dim)';o.e.style.fontWeight=t>3.8?700:400;
    const pick=j===1?p(t,7.6,.6):0;
    tf(o.e,{x:(tgt(j)-o.x)*g,y:(615-o.y)*g,s:mix(mix(1,1.35,p(t,3.8,.5,E.back)),F/25,g),o:inn*(j!==1?mix(1,.45,p(t,7.6,.5)):1)});return}
   const shut=p(t,3.8+(o===n387?.95:o.d*.035),.4,E.in);const jit=t<3.8?.72+.28*Math.sin(t*3+i*1.7):1;
   o.e.style.color=o===n387&&t>1.9?'var(--drop)':'var(--dim)';o.e.style.fontWeight=o===n387&&t>1.9?700:400;
   tf(o.e,{y:shut*16,s:mix(o===n387&&t>1.9?1.3:1,.5,shut),o:inn*jit*(1-shut)})});
  tf(x0,{x:n387.x-48,y:n387.y-26,s:mix(1.8,1,p(t,1.9,.4)),o:p(t,1.9,.25)*(1-p(t,4.6,.3))*mix(.6,1,fl)});
  tf(pre,{o:p(t,6.4,.6)});
  const k=p(t,8,.6);out.innerHTML=`<span class=dim>모델의 답 </span> "line": <b class=keep>142</b>`;tf(out,{y:(1-k)*40,o:k})}});

/* G ─ 3·4. 버리고, 되묻기 ──────────────────────── */
scene(10,'방어선 3·4 · 검증',(r,cue,dur)=>{
 const h=words(r,'h1',120,130,'확실히 틀린 지적은 바로 버립니다.'),s=words(r,'h2',124,246,'중복이나 범위를 벗어난 지적은 규칙으로 거릅니다. 모델은 부르지 않습니다.');
 const h2=words(r,'h1',120,130,'나머지는 <b class=ver>다른 모델</b>이 의심합니다.'),s2=words(r,'h2',124,246,'자기가 쓴 문장은 스스로 의심하기 어렵습니다.'),st=steps(r,[3,4]);
 box(r,'h2',120,370,800,0,'<span class=gen>생성</span>  Qwen3.6-27B',{whiteSpace:'pre'});const vl=box(r,'h2',1060,370,740,0,'<span class=ver>검증</span>  Gemma 4 26B',{whiteSpace:'pre'});
 const D=[['142','any.null-dereference','널 검사 없이 역참조합니다.'],['143','cpp.data-race','락 없이 값을 갱신합니다.'],['142','any.null-dereference','record를 검사하지 않습니다.']];
 const cs=D.map((d,i)=>box(r,'pan',120,440+i*178,800,154,`<div class=m style="font-size:28px"><b class=gen>${d[0]}번 줄</b>  <span class=dim>${d[1]}</span></div><div style="font-size:36px;font-weight:600;margin-top:16px">${d[2]}</div>`,{padding:'28px 34px',borderLeft:'6px solid var(--gen)'}));
 const mk=(y,ok,why)=>box(r,'pan',1060,y,740,154,`<div style="display:flex;gap:28px;align-items:center;height:100%"><div class="v ${ok?'keep':'drop'}" style="font-size:60px;font-weight:800;width:130px">${ok?'Yes':'No'}</div><div class=y style="font-size:30px;line-height:1.42;white-space:nowrap">${why}</div></div>`,{padding:'0 34px',borderLeft:`6px solid var(${ok?'--keep':'--drop'})`});
 const v0=mk(440,true,'<code>load_record()</code>가 <code>nullptr</code>를<br>반환하는 경로가 있습니다.'),v1=mk(618,false,'139번 줄에서 이미<br>락을 잡고 있습니다.');
 const dup=box(r,'',700,830,0,0,'중복',{fontSize:'34px',fontWeight:700,color:'var(--drop)',border:'3px solid var(--drop)',borderRadius:'10px',padding:'8px 22px'});
 const bm=[0,1].map(i=>box(r,'',920,515+i*178,140,4,'',{background:'linear-gradient(90deg,var(--gen),var(--ver))',transformOrigin:'0 50%'}));
 const end=box(r,'h2',120,846,1680,0,'지적 3건 가운데 <b class=keep>1건</b>만 리포트에 남습니다.',{fontSize:'46px',color:'var(--fg)',fontWeight:600});
 cue(2,'효과음','중복 도장');cue(2.8,'효과음','카드 낙하');cue(5.1,'효과음','판정 No');cue(6.5,'효과음','판정 Yes');
 return t=>{fade(r,t,dur);h.draw(t,.2,3.8);s.draw(t,.55,3.8);h2.draw(t,4.2);s2.draw(t,4.6);st(t);
  const f=p(t,2.75,.8,E.in),no=p(t,5.9,.6),yes=p(t,6.6,.6);
  cs.forEach((e,i)=>{const a=p(t,.5+i*.12,.7);tf(e,{x:(1-a)*-80,y:i===2?f*520:0,r:i===2?f*-7:0,o:a*(i===2?1-f*.6:i===1?mix(1,.38,no):1)});});
  cs[0].style.borderLeftColor=yes>.2?'var(--keep)':'var(--gen)';cs[1].style.borderLeftColor=no>.2?'var(--drop)':'var(--gen)';
  tf(dup,{y:f*520,r:-7,s:mix(2,1,p(t,2,.25,E.out)),o:p(t,2,.15)*(1-f)});tf(vl,{o:p(t,4.2,.5)});
  [[1,4.8],[0,6.2]].forEach(([i,a])=>{bm[i].style.transform=`scaleX(${p(t,a,.35)})`;bm[i].style.opacity=t>=a?1:0;const v=i?v1:v0,k=p(t,a+.25,.5);tf(v,{x:(1-k)*50,o:k*(i?mix(1,.55,p(t,7.4,.5)):1)});v.querySelector('.y').style.opacity=p(t,a+.75,.4)});
  const k=p(t,7.6,.7);tf(end,{y:(1-k)*30,o:k})}});

/* H ─ ADR: 파일 너머 ───────────────────────────── */
scene(8,'ADR · 호출 흐름 추적',(r,cue,dur)=>{
 const h=words(r,'h1',120,130,'고치지 않은 파일까지 따라갑니다.'),s=words(r,'h2',124,246,'호출 관계를 두 단계까지 추적합니다. 모델 호출은 늘지 않습니다.');
 const pane=(x,w,name,note,from,src,first,col)=>{const e=box(r,'pan',x,400,w,474,`<div style="font-size:28px;display:flex;justify-content:space-between;padding:22px 30px;border-bottom:1.5px solid var(--line)"><span class=m>${name}</span><span style="color:${col}">${note}</span></div>`);
  const ls=src.map((c,i)=>el(e,'ln',`<span class=faint style="display:inline-block;width:52px;text-align:right;margin-right:24px">${first+i}</span>${hl(c)}`,{left:'14px',top:100+i*44+'px',fontSize:'25px',lineHeight:'42px',paddingRight:'14px'}));return [e,ls]};
 const [A,al]=pane(120,930,'src/service.cpp','이번에 고친 파일',0,SRC.slice(137,145),138,'var(--keep)'),[B,bl]=pane(1150,650,'src/storage.cpp','고치지 않은 파일',0,STO.slice(6,13),7,'var(--warn)');
 const svg=box(r,'',0,0,1920,1080,`<svg width=1920 height=1080 fill=none stroke-width=5 stroke-linecap=round><path id=q1 stroke=#38bdf8 d="M872 653 C 1040 653 1010 521 1156 521"/><path id=q2 stroke=#f87171 d="M1156 653 C 1040 653 1060 697 684 697"/></svg>`);
 const P1=svg.querySelector('#q1'),P2=svg.querySelector('#q2');const n1=P1.getTotalLength(),n2=P2.getTotalLength();
 const hz=box(r,'pan',120,900,1680,112,`<span style="color:var(--warn);font-weight:700">널/오류 반환 미검사 위험</span>   <span class=m style="font-size:31px">142번 줄  load_record() → nullptr</span>`,{fontSize:'36px',lineHeight:'108px',padding:'0 36px',whiteSpace:'pre',borderColor:'var(--warn)'});
 cue(1.8,'효과음','선이 옆 파일로 뻗음');cue(3.4,'효과음','nullptr 강조');cue(4,'효과음','붉은 선이 142번 줄로 돌아옴');cue(5,'강조','위험 신호');
 return t=>{fade(r,t,dur);h.draw(t,.2);s.draw(t,.55);let k=p(t,.4,.7);tf(A,{y:(1-k)*50,o:k});k=p(t,1.7,.7);tf(B,{x:(1-k)*70,o:k});
  const a=p(t,1.6,.8,E.io),b=p(t,4,.9,E.io);P1.style.strokeDasharray=n1;P1.style.strokeDashoffset=n1*(1-a);P1.style.opacity=a>0?mix(1,.35,p(t,4,.5)):0;P2.style.strokeDasharray=n2;P2.style.strokeDashoffset=n2*(1-b);P2.style.opacity=b>0?1:0;
  const lit=(e,on,c)=>{e.style.background=on?c:'';e.style.borderRadius='6px'};
  lit(al[3],t>1.4,'rgba(56,189,248,.16)');lit(bl[0],t>2.4,'rgba(56,189,248,.16)');lit(bl[3],t>3.4,'rgba(248,113,113,.22)');lit(al[4],t>4.8,'rgba(248,113,113,.22)');
  k=p(t,5,.6);tf(hz,{y:(1-k)*40,o:k})}});

/* I ─ ADR: 8K ──────────────────────────────────── */
scene(8,'ADR · 8K 컨텍스트',(r,cue,dur)=>{
 const h=words(r,'h1',120,130,'모델은 256K 토큰까지 읽습니다.'),h2=words(r,'h1',120,130,'CREX는 <b class=gen>8K</b>만 씁니다.'),s2=words(r,'h2',124,246,'길게 넣을수록 집중이 흐려집니다. 판단에 필요한 것만 고릅니다.');
 const seg=[...Array(32)].map((_,i)=>box(r,'',120+i*52.5,480,49,240,'',{background:i?'#26303f':'var(--gen)',borderRadius:'5px'}));
 const cap=box(r,'h2',120,748,1680,0,'한 칸이 8,192토큰입니다. 모두 32칸.');
 const parts=[['바뀐 코드',4500,'#38bdf8'],['룰',1500,'#2b9fd6'],['지시문',600,'#2583b3'],['호출 흐름',400,'#a78bfa'],['정적분석',400,'#fbbf24']],tot=8192;let ac=0;
 const ps=parts.map(([n,v,c],i)=>{const x=120+1680*ac/tot,w=1680*v/tot;ac+=v;return [box(r,'',x,480,w-5,240,'',{background:c,borderRadius:'5px',transformOrigin:'0 50%'}),box(r,'',[120,1043,1350,1480,1622][i],744,0,0,`${n}<br><span class=dim style="font-size:26px">약 ${v.toLocaleString()}</span>`,{fontSize:'32px',fontWeight:600,lineHeight:1.4,whiteSpace:'nowrap',color:i<3?'var(--fg)':c}),x]});
 const rest=box(r,'',120+1680*ac/tot,480,1680*(tot-ac)/tot,240,'',{border:'2px dashed var(--line)',borderRadius:'5px'});
 cue(.3,'효과음','32칸이 차오름');cue(2,'강조','31칸이 떨어짐');cue(3.2,'효과음','남은 한 칸이 펼쳐짐');
 return t=>{fade(r,t,dur);h.draw(t,.2,1.9);h2.draw(t,2.25);s2.draw(t,2.7);const z=p(t,3.1,.9,E.ioq);
  seg.forEach((e,i)=>{const a=p(t,.3+i*.02,.4),f=i?p(t,2+(31-i)*.018,.6,E.in):0;e.style.transformOrigin='0 50%';if(i)tf(e,{y:(1-a)*60+f*560,r:f*(rnd(i)*40-20),o:a*(1-f)});
   else{e.style.visibility=z>=1?'hidden':'';e.style.opacity=a*(1-p(t,3.5,.5,E.lin));e.style.transform=`scaleX(${mix(1,1680/49,z)})`}});
  tf(cap,{o:p(t,.9,.4)*(1-p(t,1.9,.3))});tf(rest,{o:p(t,3.9,.4)});
  ps.forEach(([b,l],i)=>{b.style.opacity=p(t,3.5,.4,E.lin);const k=p(t,3.9+i*.1,.5);tf(l,{y:(1-k)*24,o:k})})}});

/* J ─ 폐쇄망 ───────────────────────────────────── */
scene(6,'폐쇄망 · 의존성 0',(r,cue,dur)=>{
 const h=words(r,'h1',120,130,'코드는 사내망을 벗어나지 않습니다.'),s=words(r,'h2',124,246,'요청은 설정한 사내 모델 서버로만 갑니다.');
 const net=box(r,'',120,400,1180,560,'<div style="font-size:32px;color:var(--keep);padding:26px 34px;font-weight:600">사내망</div>',{border:'3px solid var(--keep)',borderRadius:'22px',background:'rgba(74,222,128,.035)'});
 const nd=(x,y,a,b,c)=>box(r,'pan',x,y,290,150,`<div style="font-size:38px;font-weight:700;color:var(${c})">${a}</div><div style="font-size:26px;color:var(--dim);margin-top:8px">${b}</div>`,{textAlign:'center',paddingTop:'28px'});
 const L=[[450,680,565,680],[855,680,970,590],[855,680,970,800]].map(([a,b,c,d])=>{const w=Math.hypot(c-a,d-b);const e=box(r,'',a,b-2,w,4,'',{background:'var(--faint)',transformOrigin:'0 50%'});e.dataset.r=Math.atan2(d-b,c-a)*180/Math.PI;return e});
 const ns=[nd(160,605,'저장소','git diff','--fg'),nd(565,605,'CREX','','--gen'),nd(970,510,'생성 모델','vLLM','--gen'),nd(970,725,'검증 모델','vLLM','--ver')];ns[1].firstChild.style.cssText+='font-family:J;font-size:52px;margin-top:6px';
 const pk=[0,1,2,3].map(()=>box(r,'',-9,-9,18,18,'',{borderRadius:'9px',background:'var(--gen)'}));
 const z=box(r,'m',1350,420,450,300,'0',{fontFamily:'P',fontSize:'340px',fontWeight:800,lineHeight:'300px',color:'var(--gen)',textAlign:'center'}),zt=box(r,'h1',1350,752,450,0,'외부 패키지',{fontSize:'52px',textAlign:'center'}),zs=box(r,'h2',1350,832,450,0,'코어는 Python<br>표준 라이브러리만 씁니다.',{fontSize:'32px',textAlign:'center'});
 cue(.6,'효과음','사내망 경계가 닫힘');cue(2,'강조','외부 패키지 0');
 return t=>{fade(r,t,dur);h.draw(t,.2);s.draw(t,.55);let k=p(t,.4,.8);tf(net,{s:mix(1.06,1,k),o:k});
  ns.forEach((e,i)=>{const k=p(t,.7+i*.12,.6);tf(e,{y:(1-k)*30,o:k})});L.forEach((e,i)=>{const k=p(t,1.2+i*.15,.5);e.style.transform=`rotate(${e.dataset.r}deg) scaleX(${k})`});
  pk.forEach((e,i)=>{const u=((t-1.8)/1.5+i*.5)%1,up=i%2;if(t<1.8+(i>1?.75:0)){e.style.opacity=0;return}
   const q=u<.4?[mix(450,565,u/.4),680]:[mix(855,970,(u-.4)/.6),mix(680,up?800:590,(u-.4)/.6)];e.style.background=up?'var(--ver)':'var(--gen)';tf(e,{x:q[0],y:q[1],o:1})});
  k=p(t,2,.5,E.back);tf(z,{s:mix(1.7,1,k),o:p(t,2,.2)});[zt,zs].forEach((e,i)=>{const k=p(t,2.3+i*.2,.6);tf(e,{y:(1-k)*26,o:k})})}});

/* K ─ 한마디 ───────────────────────────────────── */
scene(6,'말 한마디로 호출',(r,cue,dur)=>{
 const h=words(r,'h1',120,380,'말 한마디면\n됩니다.',{fontSize:'92px'}),s=words(r,'h2',124,640,'에디터의 에이전트 패널에서\nMCP로 바로 부릅니다.');
 const P=box(r,'pan',820,150,980,780,'<div style="font-size:28px;color:var(--dim);padding:26px 36px;border-bottom:1.5px solid var(--line)">에이전트 패널</div>');
 const u=box(P,'',0,120,0,0,'',{left:'auto',right:'36px',background:'#1d3a52',borderRadius:'18px',padding:'20px 32px',fontSize:'40px',fontWeight:600,whiteSpace:'pre',minHeight:'92px'});
 const c=box(P,'m',36,256,0,0,'',{fontSize:'32px',border:'1.5px solid var(--line)',borderRadius:'12px',padding:'16px 26px',background:'var(--sunk)'});
 const a=box(P,'',36,366,908,0,`<div style="font-size:42px;font-weight:700">지적 1건 <span class=drop>높음 1건</span></div><div class=m style="font-size:30px;margin-top:26px"><span class=gen>src/service.cpp:142</span></div><div style="font-size:36px;line-height:1.5;margin-top:14px"><code>load_record()</code>는 주문이 없으면 <code>nullptr</code>를 반환합니다. 검사 없이 역참조하면 프로세스가 죽습니다.</div>`);
 const fx=box(P,'m',36,652,908,84,'+ if (record == nullptr) return false;',{fontSize:'32px',lineHeight:'82px',padding:'0 26px',borderRadius:'12px',background:'rgba(74,222,128,.1)',color:'var(--keep)'});
 cue(.7,'효과음','타이핑 0.7초');cue(1.8,'효과음','도구 호출');cue(3,'효과음','결과 도착');
 return t=>{fade(r,t,dur);h.draw(t,.2);s.draw(t,.7);let k=p(t,.2,.7);tf(P,{x:(1-k)*70,o:k});
  type(u,'변경사항 리뷰해줘',t,.7,13);tf(u,{o:t>.7?1:0});
  const done=t>2.9;c.innerHTML=`<span class="${done?'keep':'gen'}">${done?'✓':'●'}</span> review_staged`;c.firstChild.style.opacity=done?1:.4+.6*Math.abs(Math.sin(t*6));k=p(t,1.8,.5);tf(c,{y:(1-k)*20,o:k});
  k=p(t,3,.6);tf(a,{y:(1-k)*30,o:k});k=p(t,3.6,.6);tf(fx,{y:(1-k)*30,o:k})}});

/* L ─ 관제 화면 (실제 화면 캡처) ───────────────── */
scene(8,'관제 화면',(r,cue,dur)=>{
 const h=words(r,'h1',120,70,'왜 남았고 왜 버렸는지 전부 보입니다.'),h2=words(r,'h1',120,70,'반복되는 오탐은 그 자리에서 제외합니다.');
 const F=box(r,'pan',120,210,1680,820,'',{overflow:'hidden',boxShadow:'0 40px 120px rgba(0,0,0,.6)'}),I=box(F,'',0,0,1600,860,'<img src="assets/dash.png" width=1600 height=860 style="position:absolute;left:0;top:0"><img class=b src="assets/dash-ignore.png" width=1600 height=860 style="position:absolute;left:0;top:0">',{transformOrigin:'0 0'});
 const b=I.querySelector('.b');box(r,'h2',1500,128,300,0,'예시 실행 화면',{fontSize:'28px',textAlign:'right'});
 // [중심 x, 중심 y, 배율] — 캡처 화면 좌표
 const K=[[0,800,390,1.05],[2,800,390,1.05],[3.1,1210,430,2.05],[4.8,1210,430,2.05],[5.8,800,430,1.58],[8,800,430,1.64]];
 cue(.3,'효과음','화면 등장');cue(2,'효과음','검증 모델로 확대');cue(5,'효과음','제외 창 열림');
 return t=>{fade(r,t,dur);h.draw(t,.2,4.6);h2.draw(t,4.95);let k=p(t,.1,.9);tf(F,{y:(1-k)*120,o:k});
  let i=0;while(i<K.length-2&&t>=K[i+1][0])i++;const q=E.io(clamp((t-K[i][0])/(K[i+1][0]-K[i][0]))),m=j=>mix(K[i][j],K[i+1][j],q),z=m(3);
  const x=clamp(840-m(1)*z,1680-1600*z,0),y=clamp(410-m(2)*z,820-860*z,0);I.style.transform=`translate(${x}px,${y}px) scale(${z})`;b.style.opacity=p(t,5,.35,E.lin)}});

/* M ─ 맺음 ─────────────────────────────────────── */
scene(6,'맺음',(r,cue)=>{
 const C={width:'1920px',textAlign:'center'};const a=words(r,'h1',0,470,'확신이 없으면, 침묵합니다.',{...C,fontSize:'104px'});
 const g=box(r,'m',0,230,1920,260,'CREX',{fontSize:'250px',fontWeight:800,lineHeight:'260px',textAlign:'center',color:'var(--gen)'}),v=words(r,'h1',0,516,'폐쇄망을 위한 AI 코드 리뷰',{...C,fontSize:'60px'});
 const ve=box(r,'h2',0,622,1920,0,'버전 1.0',{textAlign:'center'}),c=box(r,'pan m',560,740,800,100,'',{fontSize:'36px',lineHeight:'97px',padding:'0 36px'}),d=box(r,'h2',0,960,1920,0,'영상 속 코드와 모델의 답변은 예시입니다.',{textAlign:'center',fontSize:'26px',color:'var(--faint)'});
 cue(.3,'강조','"확신이 없으면, 침묵합니다" — 음악을 비울 지점');cue(2.6,'강조','로고 재등장');cue(3.4,'효과음','명령어 타이핑 1.2초');
 return t=>{a.draw(t,.3,2.3);let k=p(t,2.6,.8);tf(g,{y:(1-k)*30,s:mix(.94,1,k),o:k});v.draw(t,2.9);tf(ve,{o:p(t,3.1,.6)});k=p(t,3.2,.5);tf(c,{y:(1-k)*24,o:k});type(c,'python -m crex review --staged',t,3.4,26,'▍');tf(d,{o:p(t,3.6,.6)});r.style.opacity=1-p(t,5.6,.4,E.lin)}});
DUR=SC.reduce((a,s)=>a+s.dur,0);
}
(async()=>{const g=u=>fetch(u).then(x=>x.text()).then(s=>s.replace(/\n$/,'').split('\n'));
 [SRC,STO]=await Promise.all([g('assets/service.cpp.txt'),g('assets/storage.cpp.txt')]);
 await Promise.all(['400 20px J','500 20px J','700 20px J','800 20px J','700 20px P'].map(f=>document.fonts.load(f,'가A1')));
 build();document.querySelectorAll('.fgx').forEach(e=>e.style.color='var(--gen)');
 await Promise.all([...document.images].map(i=>i.decode()));renderAt(0);window.READY=true;
 // 브라우저로 열면 재생. ?t=12.5 로 특정 시각을 본다. 스페이스=정지, ←→=1초 이동
 if(!navigator.webdriver){const q=new URLSearchParams(location.search).get('t');let t=+q||0,play=q===null,last=performance.now();
  stage.style.transformOrigin='0 0';const fit=()=>stage.style.transform=`scale(${Math.min(innerWidth/1920,innerHeight/1080)})`;fit();onresize=fit;
  onkeydown=e=>{if(e.key===' ')play=!play;if(e.key==='ArrowRight')t+=1;if(e.key==='ArrowLeft')t=Math.max(0,t-1)};
  (function f(n){if(play)t=(t+(n-last)/1000)%DUR;last=n;renderAt(t);requestAnimationFrame(f)})(last)}
})();
