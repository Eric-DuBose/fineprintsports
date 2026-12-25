// A 5-on-5 shift in the offensive zone, built in 3D: real rink dimensions in feet, jointed players, jerseys drawn from each club's own stripes.
import * as THREE from 'three';
const V=(x,y,z)=>new THREE.Vector3(x,y,z);
const W='#F7F7F5',K='#111214';
// body, yoke (shoulders), hem / sleeve / sock bands as [from, to, color] with 0 at the bottom (hem, cuff, ankle); pants, helmet, gloves, number color
export const KITS={
 TBL:{body:'#0B2F7D',hem:[[.07,.17,W]],sleeve:[[.3,.52,W]],sock:[[.4,.62,W]],pants:'#0B2F7D',helmet:'#0B2F7D',gloves:'#0B2F7D',num:W},
 DET:{body:W,arm:'#C8102E',hem:[[0,.13,'#C8102E']],sleeve:[[.22,.42,W]],sock:[[0,1,'#C8102E'],[.42,.62,W]],pants:'#C8102E',helmet:W,gloves:'#C8102E',num:'#C8102E'},
 NYR:{body:'#0038A8',hem:[[.03,.08,W],[.08,.17,'#CE1126'],[.17,.22,W]],sleeve:[[.2,.28,W],[.28,.46,'#CE1126'],[.46,.54,W]],sock:[[.36,.42,W],[.42,.6,'#CE1126'],[.6,.66,W]],pants:'#CE1126',helmet:'#0038A8',gloves:'#0038A8',num:W,word:'RANGERS'},
 PIT:{body:W,hem:[[0,.08,K],[.08,.17,'#FCB514']],sleeve:[[0,.24,K],[.24,.44,'#FCB514'],[.44,.52,K]],sock:[[.3,.4,K],[.4,.58,'#FCB514'],[.58,.68,K]],pants:K,helmet:W,gloves:K,num:K},
 CHI:{body:'#CE1126',hem:[[.02,.08,K],[.08,.14,W],[.14,.2,K]],sleeve:[[.18,.3,K],[.3,.42,W],[.42,.54,K]],sock:[[.34,.44,K],[.44,.56,W],[.56,.66,K]],pants:K,helmet:K,gloves:K,num:W},
 STL:{body:W,yoke:'#1A57B0',hem:[[.02,.09,'#1A57B0'],[.09,.14,'#FCB514'],[.14,.2,'#1A57B0']],sleeve:[[.18,.32,'#1A57B0'],[.32,.42,'#FCB514'],[.42,.56,'#1A57B0']],sock:[[.34,.44,'#1A57B0'],[.44,.54,'#FCB514'],[.54,.66,'#1A57B0']],pants:'#1A57B0',helmet:W,gloves:'#1A57B0',num:'#1A57B0'},
 EDM:{body:'#0D3FA6',yoke:'#FC4C02',trim:W,hem:[[.03,.1,'#FC4C02'],[.1,.13,W],[.13,.2,'#FC4C02']],sleeve:[[.16,.24,W],[.24,.46,'#FC4C02'],[.46,.54,W]],sock:[[.34,.4,W],[.4,.6,'#FC4C02'],[.6,.66,W]],pants:'#0D3FA6',helmet:'#0D3FA6',gloves:'#0D3FA6',num:W},
 CGY:{body:W,yoke:'#C8102E',hem:[[.02,.09,'#C8102E'],[.09,.14,'#F1BE48'],[.14,.21,'#C8102E']],sleeve:[[.16,.3,'#C8102E'],[.3,.4,'#F1BE48'],[.4,.54,'#C8102E']],sock:[[.32,.43,'#C8102E'],[.43,.53,'#F1BE48'],[.53,.64,'#C8102E']],pants:'#C8102E',helmet:W,gloves:'#C8102E',num:'#C8102E'}};
const tex=c=>{const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=8;return t};
const cv=(w,h)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return [c,c.getContext('2d')]};
const std=(color,r=.75,o={})=>new THREE.MeshStandardMaterial({color,roughness:r,...o});
function folds(g,w,h,seed){let s=seed;const r=()=>(s=(s*16807)%2147483647)/2147483647;for(let i=0;i<26;i++){const x=r()*w,y=r()*h,l=h*(.12+r()*.3);const gr=g.createLinearGradient(x-9,0,x+9,0);const a=.05+r()*.09;gr.addColorStop(0,'rgba(0,0,0,0)');gr.addColorStop(.45,`rgba(0,0,0,${a})`);gr.addColorStop(.6,`rgba(255,255,255,${a*.7})`);gr.addColorStop(1,'rgba(0,0,0,0)');g.save();g.translate(x,y);g.rotate((r()-.5)*.9);g.translate(-x,-y);g.fillStyle=gr;g.fillRect(x-9,y-l/2,18,l);g.restore()}}
function bands(base,bs,seed){const [c,g]=cv(128,256);g.fillStyle=base;g.fillRect(0,0,128,256);for(const [a,b,col] of bs){g.fillStyle=col;g.fillRect(0,256*(1-b),128,256*(b-a))}folds(g,128,256,seed);return tex(c)}
// torso texture: u .5 = front, u 0/1 = back; v 0 = hem
function torso(k,logo,num,seed){const [c,g]=cv(1024,512);g.fillStyle=k.body;g.fillRect(0,0,1024,512);
 if(k.yoke){g.fillStyle=k.yoke;g.fillRect(0,0,1024,120);if(k.trim){g.fillStyle=k.trim;g.fillRect(0,120,1024,12)}}
 for(const [a,b,col] of k.hem){g.fillStyle=col;g.fillRect(0,512*(1-b),1024,512*(b-a))}
 if(k.word){g.save();g.translate(512,255);g.rotate(.52);g.font='800 66px Inter';g.textAlign='center';g.lineWidth=12;g.strokeStyle='#CE1126';g.strokeText(k.word,4,24);g.fillStyle=W;g.fillText(k.word,0,20);g.restore()}
 else{const s=Math.min(190/logo.width,190/logo.height);g.drawImage(logo,512-logo.width*s/2,260-logo.height*s/2,logo.width*s,logo.height*s)}
 g.font='800 210px Inter';g.textAlign='center';g.fillStyle=k.num;for(const x of [0,1024])g.fillText(num,x,345);
 folds(g,1024,512,seed);return tex(c)}
function limb(a,b,r1,r2,mat,cap=true){const G=new THREE.Group(),d=b.clone().sub(a),L=d.length();const m=new THREE.Mesh(new THREE.CylinderGeometry(r2,r1,L,18,1,true),mat);m.position.copy(a).addScaledVector(d,.5);m.quaternion.setFromUnitVectors(V(0,1,0),d.clone().normalize());G.add(m);
 if(cap){for(const [p,r] of [[a,r1],[b,r2]]){const s=new THREE.Mesh(new THREE.SphereGeometry(r,16,12),cap===true?mat:cap);s.position.copy(p);G.add(s)}}return G}
function ik(a,b,l1,l2,pole){const d=b.clone().sub(a);let L=Math.min(d.length(),(l1+l2)*.995);const n=d.clone().normalize();const x=(l1*l1-l2*l2+L*L)/(2*L),h=Math.sqrt(Math.max(0,l1*l1-x*x));const p=pole.clone().addScaledVector(n,-pole.dot(n)).normalize();return a.clone().addScaledVector(n,x).addScaledVector(p,h)}
function loft(path,mat){ // path: [center, halfWidth, halfDepth, forwardDir]
 const N=36,pos=[],uv=[],idx=[];path.forEach(([c,w,d,f],i)=>{for(let j=0;j<=N;j++){const t=j/N*Math.PI*2,sx=-Math.sin(t),cz=-Math.cos(t);const e=.86;const X=Math.sign(sx)*Math.abs(sx)**e*w,Z=Math.sign(cz)*Math.abs(cz)**e*d;pos.push(c.x+f.x*Z,c.y+f.y*Z,c.z+X);uv.push(1-j/N,i/(path.length-1))}});
 for(let i=0;i<path.length-1;i++)for(let j=0;j<N;j++){const a=i*(N+1)+j,b=a+N+1;idx.push(a,b,a+1,b,b+1,a+1)}const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));g.setIndex(idx);g.computeVertexNormals();const m=new THREE.Mesh(g,mat);m.material.side=THREE.DoubleSide;return m}
const SKIN=['#E3B08C','#D9A07A','#8D5A3C','#EBC0A0','#C98F68'];
// local frame: +x forward, +y up, +z the player's right
export function player(k,logo,o){const G=new THREE.Group(),s=o.seed||1,k2=o.hip??2.75,lean=o.lean??.62,R=o.right?1:-1;
 const hip=V(0,k2,0),up=V(Math.sin(lean),Math.cos(lean),0),fw=V(Math.cos(lean),-Math.sin(lean),0),tw=o.twist||0;
 const at=(t,f=0,z=0)=>hip.clone().addScaledVector(up,t).addScaledVector(fw,f).add(V(0,0,z));
 const jt=std('#fff',.82,{map:torso(k,logo,o.num,s*77+3)});
 const T=loft([[at(-.42,.02),.80,.60,fw],[at(-.1,.02),.82,.62,fw],[at(.45,.02),.80,.58,fw],[at(1.0,.03),.90,.60,fw],[at(1.42,.03),1.02,.60,fw],[at(1.72,.02),.98,.52,fw],[at(1.93,.02),.66,.42,fw],[at(2.02,.04),.30,.30,fw]],jt);G.add(T);
 // shoulders and arms on the stick
 const armBase=k.arm||k.yoke||k.body,sl=std('#fff',.82,{map:bands(k.arm||k.body,k.sleeve,s*13+1)}),upA=std(armBase===k.yoke?k.body:armBase,.82),shM=std(armBase,.82);
 const blade=V(...o.blade),topH=o.top?V(...o.top):at(.7,1.0,-.75*R),dir=blade.clone().sub(topH).normalize(),len=blade.distanceTo(topH);
 const h1=topH.clone().addScaledVector(dir,.25),h2=topH.clone().addScaledVector(dir,Math.min(len*.44,2.0));
 for(const [z,h] of [[-1*R,h1],[R,h2]]){const sh=at(1.55,.02,.98*z);const el=ik(sh,h,1.25,1.3,V(-.55,-.35,z*1.1));
  const c=new THREE.Mesh(new THREE.SphereGeometry(.45,20,16),shM);c.position.copy(at(1.5,.02,.84*z));c.scale.set(1.12,.92,1.05);G.add(c);G.add(limb(sh,el,.41,.35,upA));
  const fore=limb(h.clone().lerp(el,.12),el,.27,.36,sl,upA);G.add(fore);
  const gl=new THREE.Mesh(new THREE.SphereGeometry(.31,14,12),std(k.gloves,.6));gl.position.copy(h);gl.scale.set(1.2,.95,1);gl.quaternion.setFromUnitVectors(V(1,0,0),dir);G.add(gl);G.add(limb(h.clone().lerp(el,.1),h.clone().lerp(el,.24),.32,.35,std(k.gloves,.6)))}
 const wood=std('#15161A',.5);G.add(limb(topH,blade,.055,.055,wood));const tip=blade.clone().add(V(.75*Math.cos(o.ba??.6),0,-.75*R*Math.sin(o.ba??.6)));tip.y=.13;const bl=blade.clone();bl.y=.13;
 const b=new THREE.Mesh(new THREE.BoxGeometry(bl.distanceTo(tip),.24,.06),std('#0C0C0E',.8));b.position.copy(bl).lerp(tip,.5);b.quaternion.setFromUnitVectors(V(1,0,0),tip.clone().sub(bl).normalize());G.add(b);
 // legs
 const pm=std(k.pants,.7),so=std('#fff',.85,{map:bands(k.body,k.sock,s*31+7)}),boot=std('#141416',.45),steel=std('#C9D2DA',.25,{metalness:.8});
 o.feet.forEach(([x,z,y=0,yaw=0],i)=>{const side=i?1:-1,hj=hip.clone().add(V(-.05,-.15,side*.36)),an=V(x,.62+y,z),kn=ik(hj,an,1.5,1.55,V(1,.15,side*.25));
  G.add(limb(kn.clone().lerp(hj,.18),hj,.43,.52,pm));G.add(limb(an,kn,.23,.34,so));
  const F=new THREE.Group();const f1=new THREE.Mesh(new THREE.SphereGeometry(.25,14,10),boot);f1.scale.set(1.9,.75,.85);f1.position.set(.16,-.28,0);const f2=new THREE.Mesh(new THREE.CylinderGeometry(.26,.24,.5,14),boot);f2.position.set(-.1,-.08,0);const f3=new THREE.Mesh(new THREE.BoxGeometry(.95,.13,.07),steel);f3.position.set(.12,-.54,0);const f4=new THREE.Mesh(new THREE.BoxGeometry(.75,.12,.13),std('#EDEFF2',.5));f4.position.set(.12,-.45,0);F.add(f1,f2,f3,f4);F.position.copy(an);F.rotation.set(0,-yaw,y>0?-.5:0);G.add(F)});
 // head
 const H=new THREE.Group(),hc=at(2.42,.2);const face=new THREE.Mesh(new THREE.SphereGeometry(.4,22,18),std(SKIN[s%5],.7));face.scale.set(.95,1.12,.85);H.add(face);
 const hm=std(k.helmet,.28);const sh=new THREE.Mesh(new THREE.SphereGeometry(.5,24,18,0,Math.PI*2,0,Math.PI*.52),hm);sh.scale.set(1.12,1,.94);sh.position.y=.09;H.add(sh);const back=new THREE.Mesh(new THREE.SphereGeometry(.49,24,18,Math.PI*1.5,Math.PI,.8,1.25),hm);back.scale.set(1.08,1,.94);back.position.y=.05;H.add(back);
 const vz=new THREE.Mesh(new THREE.SphereGeometry(.52,20,10,Math.PI*.62,Math.PI*.76,1.35,.5),new THREE.MeshStandardMaterial({color:'#DCEBFF',transparent:true,opacity:.35,roughness:.05,side:2}));vz.position.set(.03,.02,0);H.add(vz);
 H.position.copy(hc);H.rotation.set(0,-(o.look||0),-.12);G.add(H);G.add(limb(at(1.9,.05),hc,.24,.24,std(SKIN[s%5],.7)));
 G.position.set(o.x,0,o.z);G.rotation.y=-o.face;return G}
export function goalie(k,logo,o){const G=player({...k,hem:k.hem},logo,{...o,hip:2.35,lean:.55,feet:[[-.05,-.95,0,-.5],[-.05,.95,0,.5]],blade:[1.75,.15,.15],top:[1.0,2.1,1.35],right:true,ba:1.2});
 const wp=std('#F4F4F2',.7),tr=std(k.pants===K?'#C9A227':k.pants,.7);
 for(const s of [-1,1]){const P=new THREE.Group();const p=new THREE.Mesh(new THREE.BoxGeometry(.42,2.35,1.0),wp);const q=new THREE.Mesh(new THREE.BoxGeometry(.44,.3,1.02),tr);q.position.y=.45;const q2=q.clone();q2.position.y=-.55;P.add(p,q,q2);P.position.set(.55,1.35,s*.82);P.rotation.set(s*.2,0,-.28);G.add(P)}
 const tr2=new THREE.Mesh(new THREE.SphereGeometry(.52,16,12),tr);tr2.scale.set(.5,1,.95);tr2.position.set(1.15,2.55,-1.55);G.add(tr2);const bk=new THREE.Mesh(new THREE.BoxGeometry(.2,1.15,.72),wp);bk.position.set(1.25,2.2,1.45);bk.rotation.z=-.35;G.add(bk);
 const mk=new THREE.Mesh(new THREE.SphereGeometry(.56,22,18),std(W,.35));mk.position.set(Math.sin(.55)*2.4+Math.cos(.55)*.2,2.35+Math.cos(.55)*2.4-Math.sin(.55)*.2,0);mk.scale.set(1,1.1,.9);G.add(mk);const cg=new THREE.Mesh(new THREE.BoxGeometry(.2,.34,.5),std('#2B2D31',.5));cg.position.copy(mk.position).add(V(.47,-.02,0));G.add(cg);return G}
function ice(home){const S=14,[c,g]=cv(200*S,85*S);const X=x=>(x+100)*S,Z=z=>(z+42.5)*S;const gr=g.createLinearGradient(0,0,0,c.height);gr.addColorStop(0,'#DCE9F3');gr.addColorStop(1,'#F1F7FB');g.fillStyle=gr;g.fillRect(0,0,c.width,c.height);
 let s=5;const r=()=>(s=(s*16807)%2147483647)/2147483647;for(let i=0;i<1500;i++){const x=r()*c.width,y=r()*c.height,R=60+r()*420,a=r()*6.3;g.strokeStyle=`rgba(${r()<.6?'255,255,255':'120,150,180'},${.1+r()*.25})`;g.lineWidth=.8+r()*1.6;g.beginPath();g.arc(x,y,R,a,a+.15+r()*.5);g.stroke()}
 g.fillStyle='#C8202F';g.fillRect(X(-.5),0,S,c.height);g.fillStyle='#1F57B8';g.fillRect(X(25),0,S,c.height);g.fillRect(X(-26),0,S,c.height);g.fillStyle='#C8202F';g.fillRect(X(89)-1,0,3,c.height);
 g.beginPath();g.moveTo(X(89),Z(-4));g.lineTo(X(84.5),Z(-4));g.quadraticCurveTo(X(81.4),Z(0),X(84.5),Z(4));g.lineTo(X(89),Z(4));g.fillStyle='#A9CDEB';g.fill();g.lineWidth=3;g.strokeStyle='#C8202F';g.stroke();
 for(const z of [-22,22]){g.lineWidth=2.6;g.strokeStyle='#C8202F';g.beginPath();g.arc(X(69),Z(z),15*S,0,7);g.stroke();g.fillStyle='#C8202F';g.beginPath();g.arc(X(69),Z(z),S,0,7);g.fill();for(const a of [-1,1])for(const b of [-1,1]){g.fillRect(X(69+a*2)-(a<0?4*S:0),Z(z+b*.9),4*S,2.6);g.fillRect(X(69+a*2),Z(z+b*.9)-(b<0?3*S:0),2.6,3*S);g.fillRect(X(69+a*2.9),Z(z+b*15)-(b<0?2*S:0)+(b<0?0:0),2.6,2*S)}g.beginPath();g.arc(X(20),Z(z),S,0,7);g.fill()}
 g.beginPath();g.arc(X(0),Z(0),15*S,0,7);g.strokeStyle='#1F57B8';g.stroke();return tex(c)}
function outline(e=0){const p=[],L=100+e,Wd=42.5+e,R=28+e;for(const [cx,cz,a0] of [[L-R,Wd-R,0],[-L+R,Wd-R,1],[-L+R,-Wd+R,2],[L-R,-Wd+R,3]])for(let i=0;i<=24;i++){const a=(a0+i/24)*Math.PI/2;p.push([cx+R*Math.cos(a),cz+R*Math.sin(a)])}p.push(p[0]);return p}
function wall(pts,y0,y1,mat){const pos=[],idx=[];pts.forEach(([x,z],i)=>{pos.push(x,y0,z,x,y1,z);if(i)idx.push(2*i-2,2*i-1,2*i,2*i-1,2*i+1,2*i)});const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setIndex(idx);g.computeVertexNormals();return new THREE.Mesh(g,mat)}
function net(){const G=new THREE.Group(),red=std('#D01F2E',.4),a=[V(89,0,-3),V(89,4,-3),V(89,4,3),V(89,0,3)];for(let i=0;i<3;i++)G.add(limb(a[i],a[i+1],.1,.1,red));const b=[V(92.4,0,-3.4),V(90.8,4,-2.7),V(90.8,4,2.7),V(92.4,0,3.4)];const lm=new THREE.LineBasicMaterial({color:'#93A5B6',transparent:true,opacity:.95});const pts=[];const quad=(p,q,r,s,n,m)=>{for(let i=0;i<=n;i++){pts.push(p.clone().lerp(q,i/n),s.clone().lerp(r,i/n))}for(let j=0;j<=m;j++){pts.push(p.clone().lerp(s,j/m),q.clone().lerp(r,j/m))}};
 quad(b[0],b[3],b[2],b[1],22,14);quad(a[1],a[2],b[2],b[1],22,6);quad(a[0],b[0],b[1],a[1],9,14);quad(a[3],b[3],b[2],a[2],9,14);G.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pts),lm));G.add(limb(b[0],b[3],.09,.09,std('#F4F6F8',.5)));return G}
const img=u=>new Promise((r,j)=>{const i=new Image();i.onload=()=>r(i);i.onerror=j;i.src=u});
async function crest(u){const i=await img(u);const [c,g]=cv(400,400);const s=Math.min(400/i.width,400/i.height);g.drawImage(i,200-i.width*s/2,200-i.height*s/2,i.width*s,i.height*s);return c}
export async function run(o){await document.fonts.load('800 60px Inter');const {home,away,w,h,cam}=o,kh=KITS[home],ka=KITS[away],lh=await crest(`/logo/${home}.svg`),la=await crest(`/logo/${away}.svg`);
 const r=new THREE.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true});r.setSize(w,h);r.shadowMap.enabled=true;r.shadowMap.type=THREE.PCFShadowMap;r.toneMapping=THREE.ACESFilmicToneMapping;r.toneMappingExposure=1.18;document.body.appendChild(r.domElement);
 const S=new THREE.Scene(),C=new THREE.PerspectiveCamera(cam.fov,w/h,1,800);C.position.set(...cam.pos);C.lookAt(...cam.at);
 S.add(new THREE.HemisphereLight('#F2F7FF','#9FB4C8',1.7));const sun=new THREE.DirectionalLight('#FFF4E2',2.6);sun.position.set(30,95,45);sun.target.position.set(62,0,0);sun.castShadow=true;sun.shadow.mapSize.set(4096,4096);Object.assign(sun.shadow.camera,{left:-60,right:60,top:60,bottom:-60,near:10,far:260});sun.shadow.radius=5;sun.shadow.bias=-.0006;S.add(sun,sun.target);const fill=new THREE.DirectionalLight('#BFD8FF',.7);fill.position.set(110,50,60);S.add(fill);
 const P=new THREE.Group(),pose={
  glideL:[[.45,-.55],[-.35,.6]],strideR:[[.5,-.45],[-1.55,1.05,.18,.7]],strideL:[[-1.5,-1.05,.2,-.7],[.55,.45]],wide:[[.1,-1.0,0,-.35],[.1,1.0,0,.35]],stop:[[.75,-.7,0,.9],[-.5,.75,0,.9]]};
 const f=o.flip?-1:1,F=(x,z,tx,tz)=>Math.atan2(tz-z,tx-x),puck=[o.puck[0],o.puck[1]*f];
 // flip plays the same shift down the other wing: every z changes sign, and so does each man's shooting side
 const n=[0,0],zf=a=>a&&a.map((v,i)=>i==2?v*f:v);const add=(k,l,p)=>{const h=k===kh?0:1;P.add(player(k,l,{...p,num:o.nums[h][n[h]++],z:p.z*f,right:f>0?p.right:!p.right,blade:zf(p.blade),top:zf(p.top),look:(p.look||0)*f,feet:f>0?pose[p.pose]:pose[p.pose].map(([x,z,y=0,w=0])=>[x,-z,y,-w]).reverse(),face:F(p.x,p.z*f,p.to[0],p.to[1]*f)}))};
 // home attacks: carrier on the half wall, a man at the net front, one in the slot loading up a shot, two at the points
 add(kh,lh,{x:62.2,z:15.6,to:[84,2],pose:'strideR',blade:[2.75,.13,.95],seed:2,right:true,lean:.72,hip:2.6,look:-.1});
 add(kh,lh,{x:83.2,z:-1.6,to:[60,13],pose:'wide',blade:[2.3,.13,1.0],seed:3,right:true,lean:.55,hip:2.55});
 add(kh,lh,{x:71.5,z:-15,to:[62,14],pose:'stop',blade:[.3,.95,2.9],top:[1.2,2.9,-.1],seed:4,right:true,lean:.6,hip:2.5});
 add(kh,lh,{x:36,z:10,to:[64,14],pose:'glideL',blade:[2.7,.13,-.9],seed:5,right:false,lean:.55});
 add(kh,lh,{x:40,z:-17,to:[64,12],pose:'strideL',blade:[2.7,.13,.9],seed:6,right:true,lean:.65});
 // away defends: pressure on the puck, a man on each point lane, two in front of the net
 add(ka,la,{x:69.6,z:11.4,to:[64,16.4],pose:'stop',blade:[3.1,.13,.3],seed:7,right:true,lean:.7,hip:2.5});
 add(ka,la,{x:80.2,z:2.6,to:[64,15],pose:'wide',blade:[2.6,.13,-.8],seed:8,right:false,lean:.6,hip:2.5});
 add(ka,la,{x:75.2,z:-10.6,to:[64,8],pose:'glideL',blade:[2.8,.13,.7],seed:9,right:true,lean:.62,hip:2.6});
 add(ka,la,{x:46.5,z:6.5,to:[37,11],pose:'strideR',blade:[2.9,.13,-.6],seed:10,right:false,lean:.7});
 add(ka,la,{x:53.5,z:-9.5,to:[46,-2],pose:'strideL',blade:[2.8,.13,.8],seed:11,right:true,lean:.68});
 P.add(goalie(ka,la,{x:86.4,z:1.3*f,face:F(86.4,1.3*f,...puck),num:'35',seed:12}));
 const pk=new THREE.Mesh(new THREE.CylinderGeometry(.25,.25,.16,24),std('#0B0B0D',.5));pk.position.set(puck[0],.09,puck[1]);P.add(pk);P.add(net());
 P.add(wall(outline(),.0,.75,std('#F2C230',.5,{side:2})),wall(outline(),.75,3.4,std('#F6F8FA',.4,{side:2})),wall(outline(.05),3.4,3.62,std(o.rail,.5,{side:2})));
 P.traverse(m=>{if(m.isMesh){m.castShadow=true;m.receiveShadow=true}});
 const back=P.clone();back.scale.y=-1;back.traverse(m=>{m.castShadow=false;m.receiveShadow=false});S.add(P,back);
 const sh=new THREE.Shape(outline().map(p=>new THREE.Vector2(p[0],p[1])));const ig=new THREE.ShapeGeometry(sh);const u=ig.attributes.position,uv=[];for(let i=0;i<u.count;i++)uv.push((u.getX(i)+100)/200,1-(u.getY(i)+42.5)/85);ig.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));ig.rotateX(Math.PI/2);const im=new THREE.Mesh(ig,new THREE.MeshStandardMaterial({map:ice(),roughness:.35,transparent:true,opacity:.86,side:2}));im.receiveShadow=true;S.add(im);const un=new THREE.Mesh(ig,new THREE.MeshBasicMaterial({color:'#F4F9FD',depthWrite:false,side:2,toneMapped:false}));un.renderOrder=-5;un.position.y=-.02;S.add(un);
 const gl=wall(outline(.1).filter(p=>p[1]<20),3.6,8.6,new THREE.MeshStandardMaterial({color:'#D9ECFA',transparent:true,opacity:.16,roughness:.05,side:2,depthWrite:false}));S.add(gl);
 const pp=[];outline(.1).forEach((p,i)=>{if(i%2==0&&p[1]<20)pp.push(V(p[0],3.6,p[1]),V(p[0],8.6,p[1]))});for(let x=-68;x<=68;x+=8)pp.push(V(x,3.6,-42.6),V(x,8.6,-42.6));S.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pp),new THREE.LineBasicMaterial({color:'#E6F0F8',transparent:true,opacity:.6})));
 r.render(S,C);window.done=true}

// wrapped presents on snow, soft shadows, transparent background. boxes: [x, z, width, height, depth, yaw, paper, ribbon, lean]
export async function presents(o){const r=new THREE.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true});r.setSize(o.w,o.h);r.shadowMap.enabled=true;r.shadowMap.type=THREE.PCFShadowMap;r.toneMapping=THREE.ACESFilmicToneMapping;r.toneMappingExposure=1.25;document.body.appendChild(r.domElement);
 const S=new THREE.Scene(),C=new THREE.PerspectiveCamera(o.fov||20,o.w/o.h,.1,200);C.position.set(...o.pos);C.lookAt(...o.at);S.add(new THREE.HemisphereLight('#EAF2FF','#C9B79A',1.6));const sun=new THREE.DirectionalLight('#FFEBC8',2.9);sun.position.set(-6,11,9);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);Object.assign(sun.shadow.camera,{left:-9,right:9,top:9,bottom:-9});sun.shadow.radius=6;sun.shadow.bias=-.0008;S.add(sun);
 const fl=new THREE.Mesh(new THREE.PlaneGeometry(60,60),new THREE.ShadowMaterial({color:'#24405F',opacity:.38}));fl.rotation.x=-Math.PI/2;fl.receiveShadow=true;S.add(fl);
 for(const [x,z,w,h,d,yaw,paper,rib,lean=0] of o.boxes){const G=new THREE.Group(),pm=std(paper,.42),rm=std(rib,.28);const bx=(W,H,D,X,Y,Z,m)=>{const b=new THREE.Mesh(new THREE.BoxGeometry(W,H,D),m);b.position.set(X,Y,Z);G.add(b)};
  bx(w,h*.8,d,0,h*.4,0,pm);bx(w*1.06,h*.2,d*1.06,0,h*.9,0,pm);const t=Math.min(w,d)*.15;bx(t,h*.8,d+.015,0,h*.4,0,rm);bx(w+.015,h*.8,t,0,h*.4,0,rm);bx(t,h*.2+.015,d*1.06+.02,0,h*.9,0,rm);bx(w*1.06+.02,h*.2+.015,t,0,h*.9,0,rm);
  const R=Math.min(w,d)*.2;for(const [a,tl] of [[.35,.75],[.35+Math.PI,.75],[1.9,.95],[1.9+Math.PI,.95]]){const L=new THREE.Mesh(new THREE.TorusGeometry(R,R*.3,8,22),rm);L.scale.set(1.15,.72,1.6);const p=new THREE.Group();L.position.set(R*1.05,R*.45,0);p.add(L);p.rotation.set(0,a,0);L.rotation.z=.35*tl;p.position.y=h+.02;G.add(p)}const kn=new THREE.Mesh(new THREE.SphereGeometry(R*.42,14,10),rm);kn.position.y=h+R*.35;G.add(kn);
  G.position.set(x,lean?Math.sin(Math.abs(lean))*w*.5:0,z);G.rotation.set(0,yaw,lean);G.traverse(m=>{if(m.isMesh){m.castShadow=true;m.receiveShadow=true}});S.add(G)}
 r.render(S,C)}
