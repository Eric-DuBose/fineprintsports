// node render.js jobs.json   [{out, kind: 'game'|'presents', ...}]   needs: npm i three (path in THREE_DIR), playwright
const {chromium}=require('playwright'),http=require('http'),fs=require('fs'),path=require('path');const ROOT=path.resolve(__dirname,'../../..'),T=process.env.THREE_DIR||'/tmp/three/node_modules/three';
const jobs=JSON.parse(fs.readFileSync(process.argv[2]));
const sv=http.createServer((q,s)=>{const u=q.url.split('?')[0];const f=u.startsWith('/three/')?T+'/build/'+u.slice(7):u.startsWith('/logo/')?ROOT+'/assets/logos_tight/nba/'+u.slice(6):u=='/scene.js'?__dirname+'/scene.js':null;
 if(!f){s.setHeader('content-type','text/html');return s.end('<body style="margin:0;background:transparent"><script type="importmap">{"imports":{"three":"/three/three.module.js"}}</script></body>')}
 s.setHeader('content-type',f.endsWith('.js')?'text/javascript':'image/svg+xml');s.end(fs.readFileSync(f))}).listen(0,async()=>{
 const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});for(const j of jobs){const p=await b.newPage({viewport:{width:j.w,height:j.h}});p.on('pageerror',e=>console.log('ERR',e.message));await p.goto(`http://localhost:${sv.address().port}/`);
 const err=await p.evaluate(async j=>{try{const m=await import('/scene.js');await (j.kind=='game'?m.run(j):m.presents(j))}catch(e){return e.stack}},j);if(err){console.log(err);process.exitCode=1}
 const d=await p.evaluate(()=>document.querySelector('canvas').toDataURL('image/png'));fs.writeFileSync(j.out,Buffer.from(d.split(',')[1],'base64'));await p.close()}
 await b.close();sv.close()});
