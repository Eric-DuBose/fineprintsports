const {chromium}=require('playwright');const fs=require('fs');const path=require('path');
const ROOT='/home/claude/proto';
(async()=>{const b=await chromium.launch();
for(const [w,h,tag] of [[1280,900,'d'],[390,844,'m']]){
 const ctx=await b.newContext({viewport:{width:w,height:h}});
 await ctx.route('http://proto.local/**',async r=>{let u=new URL(r.request().url()).pathname;if(u==='/')u='/index.html';const f=path.join(ROOT,u);
   if(!fs.existsSync(f))return r.fulfill({status:404,body:'nf'});
   const ct=u.endsWith('.html')?'text/html':u.endsWith('.json')?'application/json':'image/png';return r.fulfill({status:200,contentType:ct,body:fs.readFileSync(f)})});
 const p=await ctx.newPage();
 const errs=[];p.on('pageerror',e=>errs.push(e.message));p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
 for(const k of ['nhl-standings','nhl-preview','nhl-recap','nfl-standings','nfl-preview','nfl-recap']){
  await p.goto('http://proto.local/#'+k);await p.waitForTimeout(1500);
  const ow=await p.evaluate(()=>document.documentElement.scrollWidth);
  await p.screenshot({path:`/tmp/look/${tag}_${k}.png`,fullPage:true});
  console.log(tag,k,'scrollWidth',ow,'errors',JSON.stringify(errs.splice(0)).slice(0,400));
 }
 await ctx.close()}
await b.close()})();
