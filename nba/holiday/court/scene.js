// A half-court possession in 3D: regulation court in feet, jointed players in each club's real colors. Three plays: layup, three, screen.
import * as THREE from 'three';
const V=(x,y,z)=>new THREE.Vector3(x,y,z),W='#F7F7F5',K='#141416';
// body, trim (neck, arm holes, hems), num (number and wordmark), edge (number outline), side (side panel), word
export const KITS={
 BOS:{body:W,trim:'#008348',num:'#008348',word:'BOSTON'},
 NYK:{body:'#1D58B0',trim:'#F58426',num:'#F58426',edge:W,side:'#F58426',word:'NEW YORK'},
 CLE:{body:W,trim:'#6F263D',num:'#6F263D',edge:'#FFB81C',word:'CAVS'},
 IND:{body:'#0B2A5B',trim:'#FDBB30',num:'#FDBB30',side:'#FDBB30',word:'PACERS'},
 MIA:{body:K,trim:'#C2173B',num:W,edge:'#C2173B',side:'#C2173B',word:'MIAMI'},
 ATL:{body:W,trim:'#E03A3E',num:'#E03A3E',edge:'#FDB927',side:'#E03A3E',word:'ATLANTA'},
 OKC:{body:'#0A7EC8',trim:'#F05133',num:W,side:'#F05133',word:'OKLAHOMA CITY'},
 POR:{body:W,trim:K,num:'#E03A3E',edge:K,sash:['#E03A3E',K],word:'PORTLAND'},
 LAL:{body:'#FDB927',trim:'#552583',num:'#552583',edge:W,side:'#552583',word:'LAKERS'},
 GSW:{body:'#1D4FA8',trim:'#FFC72C',num:W,edge:'#FFC72C',word:'WARRIORS'},
 SAS:{body:W,trim:K,num:K,edge:'#AEB4B9',word:'SPURS'},
 HOU:{body:'#CE1141',trim:K,num:W,edge:K,side:K,word:'ROCKETS'}};
const tex=c=>{const t=new THREE.CanvasTexture(c);t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=8;return t};
const cv=(w,h)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return [c,c.getContext('2d')]};
const std=(color,r=.75,o={})=>new THREE.MeshStandardMaterial({color,roughness:r,...o});
function folds(g,w,h,seed){let s=seed;const r=()=>(s=(s*16807)%2147483647)/2147483647;for(let i=0;i<24;i++){const x=r()*w,y=r()*h,l=h*(.12+r()*.3);const gr=g.createLinearGradient(x-9,0,x+9,0);const a=.05+r()*.09;gr.addColorStop(0,'rgba(0,0,0,0)');gr.addColorStop(.45,`rgba(0,0,0,${a})`);gr.addColorStop(.6,`rgba(255,255,255,${a*.7})`);gr.addColorStop(1,'rgba(0,0,0,0)');g.save();g.translate(x,y);g.rotate((r()-.5)*.9);g.translate(-x,-y);g.fillStyle=gr;g.fillRect(x-9,y-l/2,18,l);g.restore()}}
// u .5 = chest, u 0/1 = back; bottom of the canvas = waist
function jersey(k,num,seed){const [c,g]=cv(1024,512);g.fillStyle=k.body;g.fillRect(0,0,1024,512);
 if(k.side){g.fillStyle=k.side;for(const x of [256,768])g.fillRect(x-26,150,52,362)}
 if(k.sash)k.sash.forEach((col,i)=>{g.save();g.translate(512,300);g.rotate(-.75);g.fillStyle=col;g.fillRect(-330,-64+i*46,660,34);g.restore()});
 g.fillStyle=k.trim;g.fillRect(0,0,1024,26);
 const say=(s,x,y,px,w)=>{g.font=`800 ${px}px Inter`;const f=Math.min(1,w/g.measureText(s).width);g.save();g.translate(x,y);g.scale(f,1);if(k.edge){g.lineWidth=px*.13;g.strokeStyle=k.edge;g.lineJoin='round';g.strokeText(s,0,0)}g.fillStyle=k.num;g.fillText(s,0,0);g.restore()};
 g.textAlign='center';if(!k.sash)say(k.word,512,180,62,230);say(num,512,k.sash?250:362,k.sash?150:200,220);for(const x of [0,1024])say(num,x,360,250,250);folds(g,1024,512,seed);return tex(c)}
function shorts(k,seed){const [c,g]=cv(256,256);g.fillStyle=k.body;g.fillRect(0,0,256,256);if(k.side||k.trim){g.fillStyle=k.side||k.trim;g.fillRect(112,0,32,256)}g.fillStyle=k.trim;g.fillRect(0,236,256,20);folds(g,256,256,seed);return tex(c)}
function limb(a,b,r1,r2,mat,cap=true){const G=new THREE.Group(),d=b.clone().sub(a),L=d.length();const m=new THREE.Mesh(new THREE.CylinderGeometry(r2,r1,L,18,1,!cap),mat);m.position.copy(a).addScaledVector(d,.5);m.quaternion.setFromUnitVectors(V(0,1,0),d.clone().normalize());G.add(m);
 if(cap)for(const [p,r] of [[a,r1],[b,r2]]){const s=new THREE.Mesh(new THREE.SphereGeometry(r,16,12),mat);s.position.copy(p);G.add(s)}return G}
// a limb with a muscle: radius at the start, the bulge and the end
function flesh(a,b,r0,rm,r1,at,mat){const p=[];const L=a.distanceTo(b);for(let i=0;i<=14;i++){const t=i/14,e=t<at?Math.sin(t/at*Math.PI/2):Math.cos((t-at)/(1-at)*Math.PI/2),base=t<at?r0:r1;p.push(new THREE.Vector2(base+(rm-base)*e,t*L))}const m=new THREE.Mesh(new THREE.LatheGeometry(p,18),mat);m.position.copy(a);m.quaternion.setFromUnitVectors(V(0,1,0),b.clone().sub(a).normalize());const G=new THREE.Group();G.add(m);for(const [q,r] of [[a,r0],[b,r1]]){const s=new THREE.Mesh(new THREE.SphereGeometry(r*1.02,16,12),mat);s.position.copy(q);G.add(s)}return G}
function ik(a,b,l1,l2,pole){const d=b.clone().sub(a);let L=Math.min(d.length(),(l1+l2)*.995);const n=d.clone().normalize();const x=(l1*l1-l2*l2+L*L)/(2*L),h=Math.sqrt(Math.max(0,l1*l1-x*x));const p=pole.clone().addScaledVector(n,-pole.dot(n)).normalize();return [a.clone().addScaledVector(n,x).addScaledVector(p,h),a.clone().addScaledVector(n,L)]}
function loft(path,mat){const N=36,pos=[],uv=[],idx=[];path.forEach(([c,w,d,f],i)=>{for(let j=0;j<=N;j++){const t=j/N*Math.PI*2,sx=-Math.sin(t),cz=-Math.cos(t),e=.86;const X=Math.sign(sx)*Math.abs(sx)**e*w,Z=Math.sign(cz)*Math.abs(cz)**e*d;pos.push(c.x+f.x*Z,c.y+f.y*Z,c.z+X);uv.push(1-j/N,i/(path.length-1))}});
 for(let i=0;i<path.length-1;i++)for(let j=0;j<N;j++){const a=i*(N+1)+j,b=a+N+1;idx.push(a,b,a+1,b,b+1,a+1)}const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));g.setIndex(idx);g.computeVertexNormals();mat.side=THREE.DoubleSide;return new THREE.Mesh(g,mat)}
const SKIN=['#E2B394','#C99572','#8E5D40','#6B4430'];
// local frame: +x the way he faces, +y up, +z his right. feet and hands are [left, right]
export function player(k,o){const G=new THREE.Group(),s=o.seed,lean=o.lean??.25,sc=o.h/6.6,jump=o.jump||0;
 const hip=V(0,o.hip,0),up=V(Math.sin(lean),Math.cos(lean),0),fw=V(Math.cos(lean),-Math.sin(lean),0),at=(t,f=0,z=0)=>hip.clone().addScaledVector(up,t).addScaledVector(fw,f).add(V(0,0,z));
 const skin=std(SKIN[o.tone],.55),jt=std('#fff',.8,{map:jersey(k,o.num,s*77+3)});
 G.add(loft([[at(.02),.56,.42,fw],[at(.35),.55,.41,fw],[at(.8),.62,.43,fw],[at(1.25),.74,.46,fw],[at(1.6),.72,.42,fw],[at(1.88),.54,.32,fw],[at(1.98),.27,.24,fw]],jt));
 const st=()=>std('#fff',.8,{map:shorts(k,s*31+7)});G.add(loft([[at(-.5),.6,.46,fw],[at(-.2),.62,.47,fw],[at(.08),.56,.42,fw]],std(k.body,.8)));
 for(const z of [-1,1]){const sh=at(1.6,.0,.74*z),h0=V(...o.hands[z<0?0:1]);const [el,wr]=ik(sh,h0,1.15,1.1,V(...(o.elbow||[-.4,-.7,z*.75])));
  const ball=new THREE.Mesh(new THREE.SphereGeometry(.245,18,14),skin);ball.scale.set(1,1.1,.9);ball.position.copy(sh);G.add(ball);G.add(flesh(sh,el,.22,.225,.15,.35,skin));G.add(flesh(el,wr,.17,.19,.11,.3,skin));
  const d=wr.clone().sub(el).normalize(),hd=new THREE.Mesh(new THREE.SphereGeometry(.2,14,12),skin);hd.scale.set(1.5,.7,1);hd.position.copy(wr).addScaledVector(d,.22);hd.quaternion.setFromUnitVectors(V(1,0,0),d);G.add(hd)}
 const shoe=std(o.shoe||(s%3?W:k.trim),.5),sole=std('#EDEDED',.6),sock=std(W,.85);
 o.feet.forEach(([x,z,y=0,yaw=0,pitch=0],i)=>{const sd=i?1:-1,hj=hip.clone().add(V(0,-.12,sd*.3));const [kn,an]=ik(hj,V(x,.36+y,z),1.6,1.55,V(1,.1,sd*.18));
  const u=limb(kn.clone().lerp(hj,.1),hj,.4,.4,st(),false);G.add(u);G.add(limb(hj,hj.clone().add(V(0,.05,0)),.4,.38,std(k.body,.8)));
  G.add(flesh(hj,kn,.34,.36,.21,.3,skin));G.add(flesh(kn,an,.2,.24,.12,.3,skin));G.add(limb(an,an.clone().lerp(kn,.3),.14,.17,sock));
  const F=new THREE.Group();const a=new THREE.Mesh(new THREE.SphereGeometry(.22,14,10),shoe);a.scale.set(2.2,.8,.95);a.position.set(.27,-.13,0);const b=new THREE.Mesh(new THREE.CylinderGeometry(.2,.21,.3,14),shoe);b.position.set(-.02,.02,0);const c=new THREE.Mesh(new THREE.BoxGeometry(.98,.09,.36),sole);c.position.set(.24,-.3,0);F.add(a,b,c);F.position.copy(an);F.rotation.set(0,-yaw,pitch);G.add(F)});
 const H=new THREE.Group(),hc=at(2.5,.1);const face=new THREE.Mesh(new THREE.SphereGeometry(.36,24,20),skin);face.scale.set(.98,1.22,.84);H.add(face);const nose=new THREE.Mesh(new THREE.SphereGeometry(.07,10,8),skin);nose.position.set(.36,-.04,0);H.add(nose);for(const z of [-1,1]){const e=new THREE.Mesh(new THREE.SphereGeometry(.08,10,8),skin);e.scale.set(.7,1.2,.5);e.position.set(0,-.02,.31*z);H.add(e)}
 const hc2=std(o.hair||'#17110D',.95),hr=new THREE.Mesh(new THREE.SphereGeometry(.385,24,16,0,Math.PI*2,0,Math.PI*.42),hc2);hr.scale.set(1.0,1.16,.87);hr.position.set(-.055,.05,0);hr.rotation.z=.22;H.add(hr);if(o.beard){const b=new THREE.Mesh(new THREE.SphereGeometry(.3,18,14),hc2);b.scale.set(.85,.75,.9);b.position.set(.1,-.24,0);H.add(b)}
 H.position.copy(hc);H.rotation.set(0,-(o.look||0),o.nod||0);G.add(H);G.add(limb(at(1.85,.0),hc.clone().add(V(0,-.15,0)),.2,.19,skin));
 G.scale.setScalar(sc);G.position.set(o.x,jump,o.z);G.rotation.y=-o.face;return G}
function ball(p,r=.42){const [c,g]=cv(512,256);g.fillStyle='#D2691E';g.fillRect(0,0,512,256);g.strokeStyle='#1A1008';g.lineWidth=7;g.beginPath();g.moveTo(0,128);g.lineTo(512,128);for(const x of [128,384]){g.moveTo(x,0);g.lineTo(x,256)}g.stroke();for(const x of [0,256,512]){g.beginPath();g.ellipse(x,128,62,110,0,0,7);g.stroke()}const m=new THREE.Mesh(new THREE.SphereGeometry(r,28,20),std('#fff',.7,{map:tex(c)}));m.position.set(...p);m.rotation.set(.5,.7,.3);return m}
const AP=5;   // apron outside the lines
function floor(paint,line,logo){const S=20,[c,g]=cv((94+2*AP)*S,(50+2*AP)*S),X=x=>(x+47+AP)*S,Z=z=>(z+25+AP)*S;let s=9;const r=()=>(s=(s*16807)%2147483647)/2147483647;g.fillStyle='#D9A869';g.fillRect(0,0,c.width,c.height);
 const ph=9;for(let y=0;y<c.height;y+=ph){let x=-r()*200;while(x<c.width){const L=110+r()*170,t=r();g.fillStyle=t<.5?`rgba(120,70,20,${.05+t*.22})`:`rgba(255,226,170,${(t-.5)*.42})`;g.fillRect(x,y,L-1,ph-1);x+=L}g.fillStyle='rgba(90,50,15,.16)';g.fillRect(0,y+ph-1,c.width,1)}
 g.fillStyle=paint;g.globalAlpha=.94;g.fillRect(0,0,c.width,Z(-25));g.fillRect(0,Z(25),c.width,AP*S);g.fillRect(0,0,X(-47),c.height);g.fillRect(X(47),0,AP*S,c.height);for(const d of [1,-1])g.fillRect(Math.min(X(28*d),X(47*d)),Z(-8),19*S,16*S);g.globalAlpha=1;
 g.strokeStyle=line;g.lineWidth=.2*S;const L=(...p)=>{g.beginPath();p.forEach(([x,z],i)=>i?g.lineTo(X(x),Z(z)):g.moveTo(X(x),Z(z)));g.stroke()};g.strokeRect(X(-47),Z(-25),94*S,50*S);L([0,-25],[0,25]);g.beginPath();g.arc(X(0),Z(0),6*S,0,7);g.stroke();
 for(const d of [1,-1]){L([47*d,-8],[28*d,-8],[28*d,8],[47*d,8]);g.beginPath();g.arc(X(28*d),Z(0),6*S,0,7);g.stroke();const h=41.75*d,a=Math.asin(22/23.75);g.beginPath();if(d>0)g.arc(X(h),Z(0),23.75*S,Math.PI-a,Math.PI+a);else g.arc(X(h),Z(0),23.75*S,-a,a);g.stroke();const cx=h-d*Math.sqrt(23.75**2-22**2);for(const z of [-22,22])L([47*d,z],[cx,z]);g.beginPath();if(d>0)g.arc(X(h),Z(0),4*S,Math.PI/2,Math.PI*1.5);else g.arc(X(h),Z(0),4*S,-Math.PI/2,Math.PI/2);g.stroke();for(const z of [-1,1])for(const x of [40,36.4,33.2,30.2]){g.fillStyle=line;g.fillRect(X(x*d)-2,Z(z*8)+(z>0?0:-.6*S),4,.6*S)}}
 const m=10.5*S;const q=Math.min(m/logo.width,m/logo.height);g.drawImage(logo,X(0)-logo.width*q/2,Z(0)-logo.height*q/2,logo.width*q,logo.height*q);return tex(c)}
function hoop(pad){const G=new THREE.Group(),m=std('#E4572E',.4,{metalness:.3}),steel=std('#2C3138',.4,{metalness:.5});
 const gl=new THREE.Mesh(new THREE.BoxGeometry(.12,3.5,6),new THREE.MeshStandardMaterial({color:'#EAF5FF',transparent:true,opacity:.42,roughness:.05}));gl.position.set(43.06,11.15,0);G.add(gl);
 const fr=(a,b,mt,r)=>G.add(limb(V(...a),V(...b),r,r,mt));const wh=std('#FFFFFF',.4);for(const [a,b] of [[[43,9.4,-3],[43,9.4,3]],[[43,12.9,-3],[43,12.9,3]],[[43,9.4,-3],[43,12.9,-3]],[[43,9.4,3],[43,12.9,3]]])fr(a,b,wh,.09);for(const [a,b] of [[[42.95,10.1,-1],[42.95,10.1,1]],[[42.95,11.6,-1],[42.95,11.6,1]],[[42.95,10.1,-1],[42.95,11.6,-1]],[[42.95,10.1,1],[42.95,11.6,1]]])fr(a,b,wh,.055);
 const rim=new THREE.Mesh(new THREE.TorusGeometry(.75,.06,10,40),m);rim.rotation.x=Math.PI/2;rim.position.set(41.75,10,0);G.add(rim);fr([42.5,10,0],[43,10,0],m,.09);
 const lm=new THREE.LineBasicMaterial({color:'#FFFFFF'}),pts=[];const R=t=>.75-.33*Math.sin(Math.min(1,t*1.15)*Math.PI/2),p=(i,t)=>{const a=i/14*Math.PI*2;return V(41.75+R(t)*Math.cos(a),10-1.55*t,R(t)*Math.sin(a))};for(let i=0;i<14;i++)for(let j=0;j<5;j++){pts.push(p(i+j*.5,j/5),p(i+(j+1)*.5,(j+1)/5),p(i-j*.5,j/5),p(i-(j+1)*.5,(j+1)/5))}
 for(let i=0;i<pts.length;i+=2)G.add(limb(pts[i],pts[i+1],.022,.022,std('#FFFFFF',.8),false));
 const pd=std(pad,.6);fr([43.2,11,0],[50.5,9.2,0],steel,.22);fr([43.2,10,0],[50.5,7.6,0],steel,.16);const col=new THREE.Mesh(new THREE.BoxGeometry(1.7,8.6,1.8),pd);col.position.set(51.2,5,0);col.rotation.z=-.1;G.add(col);const base=new THREE.Mesh(new THREE.BoxGeometry(5.2,1.5,3.8),pd);base.position.set(53,.75,0);G.add(base);return G}
const img=u=>new Promise((r,j)=>{const i=new Image();i.onload=()=>r(i);i.onerror=j;i.src=u});
async function crest(u){const i=await img(u);const [c,g]=cv(500,500);const s=Math.min(500/i.width,500/i.height);g.drawImage(i,250-i.width*s/2,250-i.height*s/2,i.width*s,i.height*s);return c}
// stances, in the player's own frame
const P={
 stance:{hip:2.72,lean:.42,feet:[[.1,-1.15,0,-.3],[-.1,1.15,0,.3]],hands:[[1.0,3.7,-1.9],[1.1,3.5,1.9]]},
 deny:{hip:2.78,lean:.36,feet:[[.35,-1.0,0,-.3],[-.4,.95,0,.3]],hands:[[1.6,4.6,-1.5],[.7,3.4,1.7]]},
 ready:{hip:2.9,lean:.3,feet:[[.15,-.6,0,-.1],[-.3,.6,0,.2]],hands:[[1.35,4.6,-.45],[1.35,4.6,.45]]},
 stand:{hip:3.12,lean:.12,feet:[[.1,-.5,0,-.15],[-.2,.5,0,.25]],hands:[[.55,3.1,-.95],[.7,3.4,.9]]},
 run:{hip:3.0,lean:.34,feet:[[1.15,-.25,.12,0,.25],[-1.35,.28,.75,0,-1.0]],hands:[[-.65,3.6,-1.0],[1.1,4.1,.75]]},
 run2:{hip:3.0,lean:.34,feet:[[-1.35,-.28,.75,0,-1.0],[1.15,.25,.12,0,.25]],hands:[[1.1,4.1,-.75],[-.65,3.6,1.0]]},
 screen:{hip:2.9,lean:.12,feet:[[0,-1.0,0,-.25],[0,1.0,0,.25]],hands:[[.62,3.3,-.12],[.62,3.4,.12]]},
 post:{hip:2.75,lean:.3,feet:[[.1,-1.2,0,-.3],[-.1,1.2,0,.3]],hands:[[1.0,5.6,-1.7],[1.0,5.4,1.7]]},
 dribble:{hip:2.65,lean:.5,feet:[[.95,-.55,0,-.1],[-.95,.6,.12,.1,-.4]],hands:[[1.35,3.9,-1.35],[1.15,2.75,1.35]]},
 layup:{hip:3.1,lean:.12,feet:[[.1,-.3,.0,0,-.7],[.75,.35,1.35,0,-.5]],hands:[[1.1,5.0,-1.0],[.85,7.15,.55]],nod:.35},
 block:{hip:3.1,lean:.08,feet:[[-.35,-.4,.1,0,-.8],[-.2,.45,.25,0,-.8]],hands:[[.5,4.6,-1.5],[.9,7.2,.6]],nod:.35},
 shot:{hip:3.12,lean:-.04,feet:[[.05,-.32,0,0,-.75],[.12,.32,.05,0,-.75]],hands:[[.62,6.55,-.05],[.72,6.95,.42]],nod:.25,elbow:[1,.05,.3]},
 contest:{hip:3.05,lean:.18,feet:[[.3,-.45,.05,0,-.6],[-.55,.45,.3,0,-.8]],hands:[[.7,4.2,-1.5],[1.2,7.0,.5]],nod:.3}};
// each play: home five then away five, [pose, x, z, look-at x, z, jump, extra]; slots run ball handler, big, corner, wing, guard
const PLAYS={
 layup:{ball:[40.6,9.95,2.0],men:[['layup',39.0,1.9,43.5,.9,2.75],['post',34.6,-6.2,41,-1],['ready',42.6,22.6,38,4],['ready',19.5,17.5,37,3],['run2',18.5,-8,36,-1],
  ['run',33.2,7.6,38.6,2.6],['block',43.4,-2.0,40.9,1.8,1.7],['deny',37.6,13.6,38.6,3],['stance',26.6,10.4,37,3],['deny',24.4,-10.2,36,-2]]},
 three:{ball:[24.0,9.75,15.4],men:[['shot',22.8,16.6,41.75,0,1.35],['post',37.2,-3.4,28,10],['ready',38.8,-22.6,24,12],['run',29.5,-13.5,40,-4],['ready',12.5,-2.5,23,15],
  ['contest',27.0,13.6,22.6,17,.9],['post',34.0,-.6,27,12],['deny',35.2,-14.8,26,8],['run2',33.6,-9.4,40,-3],['stance',19.4,1.6,23,14]]},
 screen:{ball:[17.0,1.5,8.35],men:[['dribble',14.6,7.0,30,1.5],['screen',20.6,3.4,14,8],['ready',41.8,22.6,20,8],['ready',38.8,-22.6,20,2],['ready',14.6,-15.5,16,4],
  ['stance',19.0,8.9,14.6,7.2],['stance',26.8,1.0,16,6],['deny',36.2,13.8,20,8],['deny',35.2,-13.8,20,2],['stance',21.4,-9.6,15,3]]}};
export async function run(o){await document.fonts.load('800 60px Inter');const {home,away,w,h}=o,kh=KITS[home],ka=KITS[away],logo=await crest(`/logo/${home}.svg`),pl=PLAYS[o.play],f=o.flip?-1:1;
 const r=new THREE.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true});r.setSize(w,h);r.shadowMap.enabled=true;r.shadowMap.type=THREE.PCFShadowMap;r.toneMapping=THREE.ACESFilmicToneMapping;r.toneMappingExposure=1.22;document.body.appendChild(r.domElement);
 const S=new THREE.Scene(),C=new THREE.PerspectiveCamera(o.cam.fov,w/h,1,800);C.position.set(...o.cam.pos);C.lookAt(...o.cam.at);
 S.add(new THREE.HemisphereLight('#F4F7FF','#C9A77C',1.7));const sun=new THREE.DirectionalLight('#FFF4E2',2.6);sun.position.set(0,80,38);sun.target.position.set(26,0,0);sun.castShadow=true;sun.shadow.mapSize.set(4096,4096);Object.assign(sun.shadow.camera,{left:-50,right:50,top:50,bottom:-50,near:10,far:200});sun.shadow.radius=5;sun.shadow.bias=-.0006;S.add(sun,sun.target);const fill=new THREE.DirectionalLight('#BFD8FF',.8);fill.position.set(70,40,60);S.add(fill);
 const T=new THREE.Group();pl.men.forEach(([pose,x,z,tx,tz,jump=0],i)=>{const p=P[pose],side=i<5?0:1,[num,tone,ht,hair,beard]=o.men[side][i%5],m=a=>f>0?a:[a[1],a[0]].map(([u,v,q,yw=0,pt])=>[u,v,q,yw,pt]);
  // the mirrored play swaps left and right, so every man still faces the ball
  const feet=f>0?p.feet:[...p.feet].reverse().map(([a,b,c=0,d=0,e=0])=>[a,-b,c,-d,e]),hands=f>0?p.hands:[...p.hands].reverse().map(([a,b,c])=>[a,b,-c]),elbow=p.elbow&&(f>0?p.elbow:[p.elbow[0],p.elbow[1],-p.elbow[2]]);
  T.add(player(side?ka:kh,{...p,feet,hands,elbow,num,tone,h:ht,hair:hair||undefined,beard,jump,x,z:z*f,face:Math.atan2(tz*f-z*f,tx-x),seed:i+2+(o.seed||0)}))});
 T.add(ball([pl.ball[0],pl.ball[1],pl.ball[2]*f]));T.add(hoop(o.paint));T.traverse(m=>{if(m.isMesh){m.castShadow=true;m.receiveShadow=true}});
 const back=T.clone();back.scale.y=-1;back.traverse(m=>{m.castShadow=false;m.receiveShadow=false});S.add(T,back);
 const fw=94+2*AP,fd=50+2*AP;const un=new THREE.Mesh(new THREE.PlaneGeometry(fw,fd),new THREE.MeshBasicMaterial({color:'#FFF3DC',depthWrite:false}));un.rotation.x=-Math.PI/2;un.position.y=-.02;un.renderOrder=-5;S.add(un);
 const fl=new THREE.Mesh(new THREE.PlaneGeometry(fw,fd),std('#fff',.38,{map:floor(o.paint,o.line||W,logo),transparent:true,opacity:.93}));fl.rotation.x=-Math.PI/2;fl.receiveShadow=true;S.add(fl);
 const e=std('#B98A52',.7);const a=new THREE.Mesh(new THREE.BoxGeometry(fw,.9,.3),e);a.position.set(0,-.47,fd/2+.1);const b=new THREE.Mesh(new THREE.BoxGeometry(.3,.9,fd),e);b.position.set(fw/2+.1,-.47,0);S.add(a,b);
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
