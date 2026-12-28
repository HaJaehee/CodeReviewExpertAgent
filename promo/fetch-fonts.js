// 폰트(둘 다 SIL OFL 1.1)를 npm 레지스트리에서 받아 assets/fonts 에 둔다.
const {execFileSync}=require('child_process'),fs=require('fs'),os=require('os'),path=require('path');
const out=path.join(__dirname,'assets','fonts');fs.mkdirSync(out,{recursive:true});
const W=[400,500,700,800].map(w=>`files/jetbrains-mono-latin-${w}-normal.woff2`);
for(const [pkg,files] of [['pretendard@1.3.9',['dist/web/variable/woff2/PretendardVariable.woff2']],['@fontsource/jetbrains-mono@6.0.1',W]]){
 const d=fs.mkdtempSync(path.join(os.tmpdir(),'crex-font-'));
 const tgz=execFileSync('npm',['pack',pkg,'--silent'],{cwd:d,encoding:'utf8',shell:process.platform==='win32'}).trim().split('\n').pop();
 execFileSync('tar',['xzf',tgz],{cwd:d});for(const f of files)fs.copyFileSync(path.join(d,'package',f),path.join(out,path.basename(f)));
 fs.rmSync(d,{recursive:true})}
console.log(out);
