import {createRequire} from 'module';import http from 'http';import fs from 'fs';import path from 'path';import {spawn} from 'child_process';
const {chromium}=createRequire(import.meta.url)('playwright');const [,,mode,...a]=process.argv,root=process.cwd();
const ty={'.js':'text/javascript','.html':'text/html','.woff2':'font/woff2'};
const s=http.createServer((q,r)=>{const f=path.join(root,decodeURIComponent(q.url.split('?')[0]));fs.readFile(f,(e,d)=>{if(e){r.writeHead(404);return r.end()}r.writeHead(200,{'content-type':ty[path.extname(f)]||'application/octet-stream'});r.end(d)})}).listen(0);
const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
const p=await b.newPage({viewport:{width:1920,height:1080}});p.on('pageerror',e=>console.log('ERR',e.message));p.on('console',m=>m.type()=='error'&&console.log(m.text()));
await p.goto(`http://localhost:${s.address().port}/index.html`);await p.waitForFunction('window.ready',null,{timeout:60000});
if(mode=='still'){for(const t of a){const z=Date.now();await p.evaluate(t=>seek(t),+t);await p.screenshot({path:`s_${t}.jpg`,type:'jpeg',quality:88});console.log(t,Date.now()-z,'ms')}}
else{const [from,to,fps,out,crf]=[+a[0],+a[1],+a[2],a[3],a[4]];const ff=spawn('ffmpeg',['-v','error','-y','-f','image2pipe','-c:v','mjpeg','-framerate',fps,'-i','-','-c:v','libx264','-preset','medium','-crf',crf,'-vf','scale=out_color_matrix=bt709:out_range=tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-pix_fmt','yuv420p','-threads','1',out],{stdio:['pipe','inherit','inherit']});
for(let i=from;i<to;i++){await p.evaluate(t=>seek(t),i/fps);const d=await p.screenshot({type:'jpeg',quality:95});if(!ff.stdin.write(d))await new Promise(r=>ff.stdin.once('drain',r));if(i%100==0)console.log(out,i)}
ff.stdin.end();await new Promise(r=>ff.on('close',r));console.log('done',out)}
await b.close();s.close();
