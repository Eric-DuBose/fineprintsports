const {chromium}=require('playwright');const fs=require('fs');const path=require('path');
const ROOT='/home/claude/proto2';const routes=process.argv[2].split(',');const sizes=(process.argv[3]||'d').split(',');
(async()=>{const b=await chromium.launch();
for(const tag of sizes){const [w,h]=tag==='d'?[1280,900]:[390,844];
 const ctx=await b.newContext({viewport:{width:w,height:h}});
 await ctx.route('http://proto.local/**',async r=>{let u=decodeURIComponent(new URL(r.request().url()).pathname);if(u==='/')u='/index.html';const f=path.join(ROOT,u);
   if(!fs.existsSync(f))return r.fulfill({status:404,body:'nf'});
   const ct=u.endsWith('.html')?'text/html':u.endsWith('.json')?'application/json':'image/png';return r.fulfill({status:200,contentType:ct,body:fs.readFileSync(f)})});
 await ctx.route(/fonts\.(googleapis|gstatic)/,r=>r.abort());
 const p=await ctx.newPage();
 const errs=[];p.on('pageerror',e=>errs.push(e.message));p.on('console',m=>{if(m.type()==='error'&&!/fonts|ERR_FAILED/.test(m.text()))errs.push(m.text())});
 for(const k of routes){
  await p.goto('http://proto.local/#'+k);await p.waitForTimeout(1200);
  const ow=await p.evaluate(()=>document.documentElement.scrollWidth);const ht=await p.evaluate(()=>document.body.scrollHeight);
  await p.screenshot({path:`/tmp/look2/${tag}_${k.replace(/\//g,'_')}.png`,fullPage:true});
  console.log(tag,k,'w',ow,'h',ht,'errors',JSON.stringify(errs.splice(0)).slice(0,500));
 }
 await ctx.close()}
await b.close()})();
