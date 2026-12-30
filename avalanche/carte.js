/* Radar neige - carte 3D du risque d'avalanche (indice experimental calcule par avalanche.py).
   Relief et couleurs en pyramide de carres (51,2 km -> 1,6 km) ; fonds de carte et pentes servis par swisstopo (WMTS, MN95). */
(function(){
'use strict';
var E0=2480000,N1=1302400,CX=2660000,CZ=1186000,GW=364800,GH=230400,RS=51200,LM=5,TS=512,GR=65,T;
var D='av/',NAM=['Très bas','Bas','Modéré','Marqué','Fort','Très fort','Non évalué'],COL=['','#ffe878','#ffaa32','#ee5a28','#be1423','#5f051e','#8d97a1'],RNG=['moins de 0,06','0,06 à 0,18','0,18 à 0,5','0,5 à 1,2','1,2 à 3','3 et plus'];
var ASP=['nord','nord-est','est','sud-est','sud','sud-ouest','ouest','nord-ouest'],SCN={c:'Central',l:'Neige et vent faibles',h:'Neige et vent forts'};
var WM={hiver:['ch.swisstopo.pixelkarte-farbe-winter','jpeg','current'],topo:['ch.swisstopo.pixelkarte-farbe','jpeg','current'],photo:['ch.swisstopo.swissimage','jpeg','current'],pente:['ch.swisstopo.hangneigung-ueber_30','png','current'],ski:['ch.swisstopo-karto.skitouren','png','current'],raq:['ch.swisstopo-karto.schneeschuhrouten','png','current'],zt:['ch.bafu.wrz-wildruhezonen_portal','png','current'],zf:['ch.bafu.wrz-jagdbanngebiete_select','png','current']};
var RES=[[17,100],[18,50],[19,20],[20,10],[21,5],[22,2.5]];
var I=null,opt={},el=null,st={d:0,s:'c',m:'r',b:'hiver',o:{ski:1,raq:0,zon:0}},Q={};
var esc=function(s){return String(s).replace(/[&<>"']/g,function(c){return '&#'+c.charCodeAt(0)+';'})};
var clamp=function(v,a,b){return v<a?a:v>b?b:v};
var calm=function(){return matchMedia('(prefers-reduced-motion:reduce)').matches};
var deg=function(v){var b=Math.round(v),r=v-b;return b+(r>.16?'+':r<-.16?'−':'')};

/* ---------- images ---------- */
var IM=new Map();
function img(u,keep){var p=IM.get(u);if(p){IM.delete(u);IM.set(u,p);return p}
  p=new Promise(function(ok,ko){var i=new Image();i.crossOrigin='anonymous';i.onload=function(){ok(i)};i.onerror=function(){IM.delete(u);ko(new Error(u))};i.src=u});
  IM.set(u,p);if(IM.size>(opt.small?90:220)){var k=IM.keys().next().value;IM.delete(k)}return p}
function px(i,w,h){var c=document.createElement('canvas');c.width=w;c.height=h;var x=c.getContext('2d',{willReadFrequently:true});x.drawImage(i,0,0);var d=x.getImageData(0,0,w,h).data;c.width=c.height=0;return d}
function bytes(u){return fetch(u).then(function(r){if(!r.ok)throw new Error(u);return r.blob()}).then(function(b){return createImageBitmap(b,{colorSpaceConversion:'none',premultiplyAlpha:'none'}).catch(function(){return createImageBitmap(b)})})}
/* relief : differences doubles sur 16 bits, metres */
var RL={};
function relief(k){if(!RL[k]){RL[k]={h:null,p:bytes(D+'rel/'+k+'.webp').then(function(b){var w=b.width,h=b.height,d=px(b,w,h),v=new Int16Array(w*h);
    for(var y=0;y<h;y++)for(var x=0,r=0;x<w;x++){var q=y*w+x,e=d[4*q]*256+d[4*q+1];if(e>32767)e-=65536;r+=e;v[q]=(y?v[q-w]:0)+r}
    RL[k].h=v;RL[k].w=w;RL[k].n=h;return RL[k]}).catch(function(e){delete RL[k];throw e})}}return RL[k].p}
function samp(R,x,y){x=clamp(x-.5,0,R.w-1.001);y=clamp(y-.5,0,R.n-1.001);var a=x|0,b=y|0,u=x-a,v=y-b,q=b*R.w+a,h=R.h;return (h[q]*(1-u)+h[q+1]*u)*(1-v)+(h[q+R.w]*(1-u)+h[q+R.w+1]*u)*v}
function hAt(e,n){var x=e-E0,y=N1-n,k='1/'+Math.floor(x/25600)+'_'+Math.floor(y/25600),r=RL[k];
  if(r&&r.h)return samp(r,(x%25600)/40,(y%25600)/40);return RL['0']&&RL['0'].h?samp(RL['0'],x/160,y/160):0}

/* ---------- noeuds du relief ---------- */
var ND=new Map(),roots=[],busy=0,wait=[],ix=null,seq=0,mats=[];
function node(l,i,j){var k=l+'/'+i+'/'+j,n=ND.get(k);if(n){n.t=seq;return n}
  var s=RS/Math.pow(2,l),x=i*s,y=j*s;if(x>=GW||y>=GH)return null;
  n={k:k,l:l,i:i,j:j,s:s,x:x,y:y,ok:false,go:false,tk:'',t:seq,mn:0,mx:3000};ND.set(k,n);return n}
function key(){return st.m+(st.m==='r'?st.d+st.s:'')+st.b+(st.o.ski?'S':'')+(st.o.raq?'R':'')+(st.o.zon?'Z':'')}
function geom(n){
  var rk=n.l===0?['0']:['1/'+Math.floor(n.x/25600)+'_'+Math.floor(n.y/25600)];
  return Promise.all([relief('0')].concat(rk.map(function(k){return relief(k).catch(function(){return null})}))).then(function(){
    var g=GR+2,ps=new Float32Array(g*g*3),uv=new Float32Array(g*g*2),mn=1e9,mx=-1e9,sk=n.s*.02+20;
    for(var j=0;j<g;j++)for(var i=0;i<g;i++){var a=clamp(i-1,0,GR-1)/(GR-1),b=clamp(j-1,0,GR-1)/(GR-1),e=E0+n.x+a*n.s,no=N1-n.y-b*n.s,h=hAt(Math.min(e,E0+GW-1),Math.max(no,N1-GH+1)),q=j*g+i,ed=i===0||j===0||i===g-1||j===g-1;
      if(h<mn)mn=h;if(h>mx)mx=h;ps[3*q]=e-CX;ps[3*q+1]=h-(ed?sk:0);ps[3*q+2]=CZ-no;uv[2*q]=a;uv[2*q+1]=1-b}
    n.mn=mn;n.mx=mx;var ge=new T.BufferGeometry();ge.setAttribute('position',new T.BufferAttribute(ps,3));ge.setAttribute('uv',new T.BufferAttribute(uv,2));ge.setIndex(ix);
    n.m=new T.Mesh(ge,new T.MeshBasicMaterial({color:0xffffff}));n.m.frustumCulled=false;n.m.visible=false;Q.scene.add(n.m)})}
function wmts(x,n,name,alpha,op){var r=n.s/TS,z=RES[0];RES.forEach(function(q){if(q[1]>=r*.7&&q[1]<=r*1.45)z=q});if(z[1]>r*1.45)RES.forEach(function(q){if(q[1]<=r*1.45&&(z[1]>r*1.45||q[1]>z[1]))z=q});
  var w=256*z[1],W=WM[name],L=[],x0=E0+n.x,y0=N1-n.y,a0=Math.floor((x0-2420000)/w),a1=Math.floor((x0+n.s-1-2420000)/w),b0=Math.floor((1350000-y0)/w),b1=Math.floor((1350000-y0+n.s-1)/w);
  for(var b=b0;b<=b1;b++)for(var a=a0;a<=a1;a++)(function(a,b){L.push(img('https://wmts.geo.admin.ch/1.0.0/'+W[0]+'/default/'+W[2]+'/2056/'+z[0]+'/'+a+'/'+b+'.'+W[1]).then(function(i){return [i,(2420000+a*w-x0)/n.s*TS,(y0-1350000+b*w)/n.s*TS,w/n.s*TS]},function(){return null}))})(a,b);
  return Promise.all(L).then(function(L){return function(){x.save();x.globalAlpha=alpha;x.globalCompositeOperation=op;L.forEach(function(q){if(q)x.drawImage(q[0],q[1],q[2],q[3]+.4,q[3]+.4)});x.restore()}})}
function risk(x,n){
  var d=st.d,s=d?st.s:'c',f=function(u,sx,sy,sw){return img(D+u+'?'+I.v).then(function(i){return function(){x.save();x.globalAlpha=.62;x.imageSmoothingEnabled=sw>TS;x.drawImage(i,sx,sy,sw,sw,0,0,TS,TS);x.restore()}})};
  var grey=function(){return function(){x.save();x.fillStyle='rgba(110,122,134,.4)';x.fillRect(0,0,TS,TS);x.restore()}};
  if(n.l===0)return f('0/'+d+s+'.webp',n.x/160,n.y/160,n.s/160).then(function(g){return function(){g();var a=(GW-n.x)/n.s*TS,b=(GH-n.y)/n.s*TS;x.save();x.fillStyle='rgba(110,122,134,.4)';if(b<TS)x.fillRect(0,b,TS,TS-b);if(a<TS)x.fillRect(a,0,TS-a,Math.min(b,TS));x.restore()}}).catch(grey);
  var one=function(){var a=Math.floor(n.x/25600),b=Math.floor(n.y/25600);if(I.s1.indexOf(a+'_'+b)<0)return Promise.resolve(grey());return f('1/'+d+s+'/'+a+'_'+b+'.webp',(n.x-a*25600)/40,(n.y-b*25600)/40,n.s/40).catch(grey)};
  if(n.l<3||s!=='c')return one();
  var i=Math.floor(n.x/6400),j=Math.floor(n.y/6400),c=I.t2.charAt(j*I.tx+i);if(c!=='1')return c==='0'?one():Promise.resolve(grey());
  return f('2/'+d+'/'+i+'_'+j+'.webp',(n.x-i*6400)/10,(n.y-j*6400)/10,n.s/10).catch(one)}
function skin(n){var k=key(),c=document.createElement('canvas');c.width=c.height=TS;var x=c.getContext('2d');n.wk=k;x.fillStyle='#e9eef1';x.fillRect(0,0,TS,TS);
  var L=[wmts(x,n,st.b,1,'source-over')],so='source-over';if(st.m==='r')L.push(risk(x,n));else if(st.m==='p')L.push(wmts(x,n,'pente',.6,so));if(st.o.zon)L.push(wmts(x,n,'zt',.6,so),wmts(x,n,'zf',.6,so));if(st.o.raq)L.push(wmts(x,n,'raq',1,so));if(st.o.ski)L.push(wmts(x,n,'ski',1,so));
  return Promise.all(L).then(function(F){
    if(k!==key()){n.wk='';return}F.forEach(function(f){f()});var t=new T.CanvasTexture(c);t.anisotropy=opt.small?4:8;t.onUpdate=function(){t.onUpdate=null;c.width=c.height=1};
    if(n.m.material.map)n.m.material.map.dispose();n.m.material.map=t;n.m.material.needsUpdate=true;n.tk=k;n.wk='';n.ok=true})}
function pump(){while(busy<4&&wait.length){wait.sort(function(a,b){return b.pr-a.pr});var n=wait.pop();n.q=false;if(n.t<seq-30&&n.l){continue}
    busy++;(function(n){(n.m?Promise.resolve():geom(n)).then(function(){return skin(n)}).catch(function(e){n.er=(n.er||0)+1}).then(function(){busy--;n.go=false;draw();pump()})})(n)}
  if(Q.ld)Q.ld.hidden=!(busy||wait.length)}
function want(n,pr){n.pr=pr;if(n.go||(n.ok&&n.tk===key())||n.er>3)return;n.go=true;n.q=true;wait.push(n)}
function select(){seq++;var c=Q.cam.position,show=[],fr=new T.Frustum().setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(Q.cam.projectionMatrix,Q.cam.matrixWorldInverse)),bx=new T.Box3(),mp=2*Math.tan(Q.cam.fov*Math.PI/360)/Q.h;
  var dist=function(n){var x0=E0+n.x-CX,z0=CZ-(N1-n.y),dx=Math.max(x0-c.x,0,c.x-x0-n.s),dz=Math.max(z0-c.z,0,c.z-z0-n.s),dy=Math.max(c.y-n.mx,0);n.vis=fr.intersectsBox(bx.set(new T.Vector3(x0,Math.min(n.mn,n.m?1e9:0)-300,z0),new T.Vector3(x0+n.s,n.m?n.mx+50:4700,z0+n.s)));return Math.sqrt(dx*dx+dy*dy+dz*dz)};
  (function go(L){L.forEach(function(n){if(!n)return;n.t=seq;var d=dist(n);if(!n.vis&&n.l){return}want(n,d*(1-n.l*.05));
    if(n.vis&&n.l<LM&&n.ok&&n.s/TS>Math.max(d,300)*mp*(opt.small?1.15:.9)){var s=n.l+1,K=[node(s,2*n.i,2*n.j),node(s,2*n.i+1,2*n.j),node(s,2*n.i,2*n.j+1),node(s,2*n.i+1,2*n.j+1)].filter(Boolean);
      K.forEach(function(q){q.t=seq;q.d=dist(q);if(q.vis)want(q,q.d*(1-q.l*.05))});if(K.every(function(q){return q.ok||!q.vis})){go(K);return}}
    if(n.ok&&n.vis)show.push(n)})})(roots);
  ND.forEach(function(n){if(n.m)n.m.visible=false});show.forEach(function(n){n.m.visible=true});
  var mx=opt.small?70:150;if(ND.size>mx){Array.from(ND.values()).filter(function(n){return n.l&&!n.go&&n.t<seq-5}).sort(function(a,b){return a.t-b.t}).slice(0,ND.size-mx).forEach(function(n){if(n.m){Q.scene.remove(n.m);n.m.geometry.setIndex(null);n.m.geometry.dispose();if(n.m.material.map)n.m.material.map.dispose();n.m.material.dispose()}ND.delete(n.k)})}
  pump()}

/* ---------- camera ---------- */
var C={x:0,z:0,y:1500,d:9e4,az:0,ti:.95},raf=0,anim=0,flat=false,FOV=40;
function camSet(){var s=Math.sin(C.ti),c=Math.cos(C.ti),a=Math.sin(C.az),b=Math.cos(C.az),p=Q.cam.position;p.set(C.x+C.d*s*a,C.y+C.d*c,C.z+C.d*s*b);
  var g=hAt(p.x+CX,CZ-p.z)+60;if(p.y<g)p.y=g;Q.cam.up.set(-a*c,s,-b*c);Q.cam.near=Math.max(10,C.d*.03);Q.cam.far=C.d*5+15e4;Q.cam.updateProjectionMatrix();Q.cam.lookAt(C.x,C.y,C.z);Q.cam.updateMatrixWorld();Q.cam.matrixWorldInverse.copy(Q.cam.matrixWorld).invert();
  Q.scene.fog.near=C.d*1.6+8e3;Q.scene.fog.far=C.d*5+1.4e5}
function lim(){C.d=clamp(C.d,700,8e5);C.x=clamp(C.x,-175e3,175e3);C.z=clamp(C.z,-112e3,112e3);C.ti=clamp(C.ti,0,1.38)}
function draw(){if(raf||!Q.on)return;raf=requestAnimationFrame(function(){raf=0;if(!Q.on||!Q.h)return;camSet();select();Q.ren.render(Q.scene,Q.cam);labels();Q.nd.style.transform='rotate('+C.az+'rad)'})}
var rc=null;
function rayOf(p){camSet();rc.setFromCamera({x:p[0]/Q.w*2-1,y:1-p[1]/Q.h*2},Q.cam);return rc.ray}
function plane(p,y){var r=rayOf(p),t=r.direction.y<-.03?(y-r.origin.y)/r.direction.y:C.d*3;t=Math.min(t,C.d*3);return [r.origin.x+r.direction.x*t,r.origin.z+r.direction.z*t]}
function hit(p){var r=rayOf(p),o=r.origin,d=r.direction,t=d.y<0?Math.max(0,(4700-o.y)/d.y):0,q=t,G=function(t){return o.y+d.y*t-hAt(o.x+d.x*t+CX,CZ-o.z-d.z*t)};
  for(var i=0;i<700&&t<C.d*6;i++){var h=G(t);if(h<0){for(var k=0;k<16;k++){var m=(q+t)/2;if(G(m)<0)t=m;else q=m}return [o.x+d.x*t,o.z+d.z*t,t]}q=t;t+=Math.max(6,h*.5)}return null}
function seat(){var h=hit([Q.w/2,Q.h/2]);if(h){C.x=h[0];C.z=h[1];C.y=hAt(h[0]+CX,CZ-h[1]);C.d=Math.max(400,h[2])}}
function fly(o,ms){cancelAnimationFrame(anim);var a=Object.assign({},C),b=Object.assign({},C,o),da=b.az-a.az;da-=2*Math.PI*Math.round(da/2/Math.PI);var t0=performance.now();if(calm())ms=1;
  (function s(t){var u=clamp((t-t0)/ms,0,1),v=u*u*(3-2*u);C={x:a.x+(b.x-a.x)*v,y:a.y+(b.y-a.y)*v,z:a.z+(b.z-a.z)*v,d:a.d*Math.pow(b.d/a.d,v),az:a.az+da*v,ti:a.ti+(b.ti-a.ti)*v};draw();if(u<1)anim=requestAnimationFrame(s)})(t0)}
function goTo(e,n,d){relief('1/'+Math.floor((e-E0)/25600)+'_'+Math.floor((N1-n)/25600)).catch(function(){}).then(function(){fly({x:e-CX,z:CZ-n,y:hAt(e,n),d:d||9000,ti:flat?0:.98},calm()?1:1100)})}
function zoom(f){seat();var d=clamp(C.d*f,700,8e5);fly({d:d},260)}
function controls(c){var pt=new Map(),mv=0,gy=0,la=null,rel=function(e){var b=c.getBoundingClientRect();return [e.clientX-b.left,e.clientY-b.top]};
  c.addEventListener('contextmenu',function(e){e.preventDefault()});
  c.addEventListener('pointerdown',function(e){cancelAnimationFrame(anim);try{c.setPointerCapture(e.pointerId)}catch(x){}var p=rel(e);if(!pt.size){mv=0;seat();var h=hit(p);gy=h?hAt(h[0]+CX,CZ-h[1]):C.y}else mv=99;pt.set(e.pointerId,p);la=null});
  c.addEventListener('pointermove',function(e){var o=pt.get(e.pointerId);if(!o)return;var p=rel(e),a,b,m;
    if(pt.size===1){if(mv<7){mv+=Math.hypot(p[0]-o[0],p[1]-o[1]);if(mv<7){pt.set(e.pointerId,p);return}}
      if(e.pointerType==='mouse'&&(e.buttons&2||e.ctrlKey||e.shiftKey)){C.az-=(p[0]-o[0])*.006;C.ti-=(p[1]-o[1])*.005}
      else{a=plane(o,gy);b=plane(p,gy);m=C.d*.4;C.x+=clamp(a[0]-b[0],-m,m);C.z+=clamp(a[1]-b[1],-m,m)}
      pt.set(e.pointerId,p);lim();draw();return}
    pt.set(e.pointerId,p);var v=Array.from(pt.values());a=v[0];b=v[1];var n=[(a[0]+b[0])/2,(a[1]+b[1])/2,Math.max(20,Math.hypot(a[0]-b[0],a[1]-b[1])),Math.atan2(b[1]-a[1],b[0]-a[0])];
    if(la){var q=plane([la[0],la[1]],gy),da=n[3]-la[3];da-=2*Math.PI*Math.round(da/2/Math.PI);C.d*=la[2]/n[2];if(!flat){C.az+=da;C.ti-=(n[1]-la[1])*.006}lim();var w=plane([n[0],flat?n[1]:la[1]],gy);C.x+=q[0]-w[0];C.z+=q[1]-w[1];lim();draw()}la=n});
  var up=function(e){if(!pt.delete(e.pointerId))return;la=null;if(pt.size)return;if(mv>=7){seat();draw()}else if(e.type==='pointerup'&&!e.button)tap(rel(e))};
  c.addEventListener('pointerup',up);c.addEventListener('pointercancel',up);
  c.addEventListener('wheel',function(e){e.preventDefault();cancelAnimationFrame(anim);seat();var p=rel(e),a=plane(p,C.y);C.d*=Math.exp(clamp(e.deltaY*(e.deltaMode?20:1),-60,60)*(e.ctrlKey?.01:.0028));lim();var b=plane(p,C.y);C.x+=a[0]-b[0];C.z+=a[1]-b[1];lim();draw()},{passive:false});
  c.addEventListener('keydown',function(e){var s=C.d*.12,k={ArrowLeft:[-s,0],ArrowRight:[s,0],ArrowUp:[0,-s],ArrowDown:[0,s]}[e.key];if(k){e.preventDefault();var a=Math.cos(C.az),b=Math.sin(C.az);C.x+=k[0]*a+k[1]*b;C.z+=k[1]*a-k[0]*b;lim();draw()}else if(e.key==='+'||e.key==='-')zoom(e.key==='+'?.6:1.6)})}

/* ---------- noms des stations, point touche ---------- */
function labels(){var L=opt.places||[],h='',n=0,v=new T.Vector3(),B=[];
  L.map(function(p){var x=p.e-CX,z=CZ-p.n;return {p:p,x:x,z:z,d:Math.hypot(x-Q.cam.position.x,z-Q.cam.position.z)}}).filter(function(q){return q.d<Math.max(4e4,C.d*(q.p.f?3:1.6))&&(q.p.f||C.d<8e4)}).sort(function(a,b){return (b.p.f?1:0)-(a.p.f?1:0)||a.d-b.d}).some(function(q){
    v.set(q.x,hAt(q.p.e,q.p.n)+30,q.z).project(Q.cam);if(v.z>1||Math.abs(v.x)>.96||Math.abs(v.y)>.92)return false;var X=(v.x+1)/2*Q.w,Y=(1-v.y)/2*Q.h,w=q.p.t.length*3.6+8;
    if(B.some(function(b){return Math.abs(b[0]-X)<b[2]+w&&Math.abs(b[1]-Y)<20}))return false;B.push([X,Y,w]);h+='<span class="'+(q.p.f?'f':'')+'" style="left:'+X.toFixed(1)+'px;top:'+Y.toFixed(1)+'px">'+esc(q.p.t)+'</span>';return ++n>=(opt.small?10:20)});
  if(Q.pk){v.set(Q.pk.e-CX,hAt(Q.pk.e,Q.pk.n)+5,CZ-Q.pk.n).project(Q.cam);if(v.z<1)h+='<i style="left:'+((v.x+1)/2*Q.w).toFixed(1)+'px;top:'+((1-v.y)/2*Q.h).toFixed(1)+'px"></i>'}
  Q.lb.innerHTML=h}
var RG=null,NG=null,TIF=null;
function regAt(e,n){RG=RG||bytes(D+'regions.webp?'+I.v).then(function(b){var w=b.width,h=b.height,d=px(b,w,h),r=new Uint8Array(w*h);for(var i=0;i<r.length;i++)r[i]=d[4*i];return {w:w,h:h,d:r}});
  return RG.then(function(r){var x=Math.floor((e-E0)/100),y=Math.floor((N1-n)/100);return x<0||y<0||x>=r.w||y>=r.h?null:I.reg[r.d[y*r.w+x]-1]||null})}
function snow(e,n){NG=NG||bytes(D+'neige.webp?'+I.v).then(function(b){return {w:b.width,h:b.height,d:px(b,b.width,b.height)}});
  return NG.then(function(r){var x=Math.floor((e-E0)/200),y=Math.floor((N1-n)/200)+st.d*r.h/4;return 2*r.d[4*(y*r.w+x)]})}
function classAt(e,n){var x=e-E0,y=N1-n,s=st.d?st.s:'c',i=Math.floor(x/6400),j=Math.floor(y/6400),u,a,b;
  if(s==='c'&&I.t2.charAt(j*I.tx+i)==='1'){u='2/'+st.d+'/'+i+'_'+j;a=(x%6400)/10;b=(y%6400)/10}else{u='1/'+st.d+s+'/'+Math.floor(x/25600)+'_'+Math.floor(y/25600);a=(x%25600)/40;b=(y%25600)/40}
  return img(D+u+'.webp?'+I.v).then(function(m){var c=document.createElement('canvas');c.width=c.height=1;var g=c.getContext('2d');g.drawImage(m,-Math.floor(a),-Math.floor(b));var p=g.getImageData(0,0,1,1).data;if(p[3]<60)return 0;if(p[3]<200)return 6;
    var bk=1,bd=1e9;for(var k=1;k<6;k++){var h=parseInt(COL[k].slice(1),16),d=Math.abs((h>>16)-p[0])+Math.abs((h>>8&255)-p[1])+Math.abs((h&255)-p[2]);if(d<bd){bd=d;bk=k}}return bk})}
/* pente et orientation a 10 m, lues dans le relief officiel (swissALTIRegio) */
function script(u){return new Promise(function(ok,ko){var s=document.createElement('script');s.src=u;s.onload=ok;s.onerror=ko;document.head.appendChild(s)})}
function slope(e,n){TIF=TIF||(window.GeoTIFF?Promise.resolve():script('geotiff.js')).then(function(){return GeoTIFF.fromUrl('https://data.geo.admin.ch/ch.swisstopo.swissaltiregio/swissaltiregio/swissaltiregio_2056_5728.tif')}).then(function(t){return t.getImage()});TIF.catch(function(){TIF=null});
  return TIF.then(function(m){var x=Math.floor((e-2385000)/10),y=Math.floor((1404000-n)/10);return m.readRasters({window:[x-2,y-2,x+3,y+3]})}).then(function(r){var a=r[0],k=[.09,.25,.32,.25,.09],g=function(cx,cy){var s=0,w=0;for(var j=-1;j<2;j++)for(var i=-1;i<2;i++){var q=(i?.36:1)*(j?.36:1);s+=q*a[(cy+j)*5+cx+i];w+=q}return s/w};
    var gx=(g(3,2)-g(1,2))/20,gy=(g(2,3)-g(2,1))/20;return {z:a[12],p:Math.atan(Math.hypot(gx,gy))*180/Math.PI,a:(Math.atan2(-gx,gy)*180/Math.PI+360)%360}})}
var ps=0;
function tap(p){var h=hit(p);if(!h)return;pick(h[0]+CX,CZ-h[1])}
function pick(e,n,name){var id=++ps;Q.pk={e:e,n:n,t:name};draw();info(id)}
function info(id){var k=Q.pk;if(!k)return;id=id||++ps;Q.inf.hidden=false;var no=function(){return null};
  Promise.all([regAt(k.e,k.n).catch(no),st.m==='r'?classAt(k.e,k.n).catch(no):null,snow(k.e,k.n).catch(no),slope(k.e,k.n).catch(no)]).then(function(r){if(id!==ps)return;var g=r[0],c=g?r[1]:6,h='<div class="avh1"><b>'+esc(k.t||(g?g.n:'Hors des régions du bulletin'))+'</b><button type="button" data-a="x" aria-label="Fermer">×</button></div>';
    if(st.m==='r')h+=c===6||c==null?'<p>Pas de bulletin SLF ici : le risque n’est pas évalué.</p>':'<p><i class="sw" style="background:'+(COL[c]||'#fff')+'"></i>Indice <b>'+NAM[c].toLowerCase()+'</b> ('+RNG[c]+')'+(c===0?', pas sans danger':'')+'</p>';
    if(r[3])h+='<p>'+Math.round(r[3].z)+' m · pente '+Math.round(r[3].p)+'°'+(r[3].p>5?' vers le '+ASP[Math.round(r[3].a/45)%8]:'')+(r[2]!=null&&g?' · neige au sol environ '+r[2]+' cm':'')+'</p>';
    if(g)h+='<p>'+(k.t?esc(g.n)+' : d':'D')+'anger SLF '+(st.d===0?deg(g.d0):st.d===1?deg(g.d1):'≈ '+Math.min(5,Math.round(g.dg[st.d?st.s:'c'][st.d]))+' (estimation du modèle)')+'</p>';
    Q.inf.innerHTML=h})}

/* ---------- interface ---------- */
var CSS='.avc{position:relative;display:flex;flex-direction:column;gap:10px;min-width:0}.avc .avr1{display:flex;gap:8px;flex-wrap:wrap}.avc .seg{max-width:none;flex:1 1 150px}.avc .avd{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}.avc .avd button{border:0;border-radius:12px;background:var(--chip);color:var(--ink);font:600 14px/1.25 var(--body);padding:7px 2px;min-height:48px;cursor:pointer}.avc .avd button[aria-pressed="true"]{background:var(--snow);color:var(--on-snow)}.avc .avd small{display:block;font:500 12px var(--body);opacity:.85}'
 +'.avm3{position:relative;height:min(62vh,620px);border-radius:14px;overflow:hidden;background:#cfdde6;touch-action:none}.avm3 canvas{display:block;width:100%;height:100%;touch-action:none;outline-offset:-3px}.avc.full{position:fixed;inset:0;z-index:40;background:var(--panel);padding:calc(env(safe-area-inset-top,0px) + 8px) 10px calc(env(safe-area-inset-bottom,0px) + 8px);border-radius:0;gap:8px}.avc.full .avm3{flex:1;height:auto}.avc.full .avw{font-size:12px}.avc.full h3,.avc.full .sub{display:none}'
 +'.avlb{position:absolute;inset:0;pointer-events:none;overflow:hidden}.avlb span{position:absolute;transform:translate(-50%,-130%);font:600 12px/1.2 var(--body);color:#14202b;background:rgba(255,255,255,.86);padding:2px 6px;border-radius:7px;white-space:nowrap}.avlb span.f{background:#14273b;color:#fff}.avlb i{position:absolute;width:14px;height:14px;margin:-7px;border-radius:50%;border:3px solid #14273b;background:#fff;box-sizing:border-box}'
 +'.avz{position:absolute;right:8px;top:8px;display:flex;flex-direction:column;gap:6px}.avz button{width:42px;height:42px;border:0;border-radius:12px;background:var(--panel);color:var(--ink);font:700 14px var(--body);box-shadow:0 1px 4px rgba(0,0,0,.25);cursor:pointer;display:grid;place-items:center;padding:0}.avz svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}'
 +'.avld{position:absolute;left:8px;bottom:8px;font:600 12px var(--body);background:var(--panel);color:var(--muted);border-radius:8px;padding:4px 9px}.avinf{position:absolute;left:8px;right:58px;top:8px;background:var(--panel);color:var(--ink);border-radius:12px;padding:10px 12px;font-size:14px;line-height:1.4;box-shadow:0 2px 10px rgba(0,0,0,.2)}.avinf p{margin:3px 0 0}.avh1{display:flex;justify-content:space-between;gap:8px}.avh1 button{border:0;background:none;color:var(--muted);font-size:22px;line-height:1;width:32px;height:28px;margin:-4px -8px 0 0;cursor:pointer}.sw{display:inline-block;width:13px;height:13px;border-radius:4px;margin-right:6px;vertical-align:-2px;box-shadow:inset 0 0 0 1px rgba(0,0,0,.25)}'
 +'.avst{position:absolute;right:8px;bottom:8px;font:600 12px var(--body);background:var(--warn);color:var(--panel);border-radius:8px;padding:4px 9px}.avly{position:absolute;left:8px;right:8px;bottom:8px;max-height:calc(100% - 16px);overflow:auto;box-sizing:border-box;background:var(--panel);color:var(--ink);border-radius:14px;padding:12px;box-shadow:0 4px 24px rgba(0,0,0,.35);touch-action:pan-y;display:flex;flex-direction:column;gap:6px}.avly[hidden],.avc [hidden]{display:none!important}.avly span{font:500 13px var(--body);color:var(--muted);margin-top:4px}.avly .seg{flex:none}.avly .seg button{font-size:14px;padding:0 4px}.avsc{display:flex;flex-direction:column;gap:6px}.avov{display:flex;flex-wrap:wrap;gap:6px}.avov button{border:0;border-radius:999px;background:var(--chip);color:var(--ink);font:600 14px var(--body);min-height:40px;padding:0 14px;cursor:pointer}.avov button[aria-pressed="true"]{background:var(--snow);color:var(--on-snow)}.avlg{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;border-radius:8px;overflow:hidden;font:600 11.5px/1.15 var(--body);text-align:center}.avlg span{padding:6px 2px}.avw{margin:0;font-size:13.5px;line-height:1.4;color:var(--ink)}.avw b{color:var(--warn)}.avc .avs{position:relative}.avc .avs input{width:100%;box-sizing:border-box;font:16px var(--body);min-height:44px;border-radius:12px;border:1px solid var(--line2);background:var(--panel);color:var(--ink);padding:0 12px}.avs ul{position:absolute;left:0;right:0;top:48px;z-index:5;margin:0;padding:4px;list-style:none;background:var(--panel);border-radius:12px;box-shadow:0 6px 24px rgba(0,0,0,.25)}.avs li button{width:100%;text-align:left;border:0;background:none;color:var(--ink);font:15px var(--body);padding:10px;cursor:pointer;border-radius:8px}.avs li button:active{background:var(--raise)}.avold{margin:0;padding:9px 12px;border-radius:12px;background:var(--d4);color:#fff;font-weight:600;font-size:14.5px}';
function dayT(k,o){return new Date(Date.parse(I.day+'T12:00:00Z')+k*864e5).toLocaleDateString('fr-CH',Object.assign({timeZone:'Europe/Zurich'},o))}
function ui(){var q=function(s){return el.querySelector(s)},mx=function(d){return I.reg.reduce(function(m,r){return Math.max(m,d===0?r.d0:d===1?r.d1:r.dg[st.s][d])},0)};
  q('.avd').innerHTML=[0,1,2,3].map(function(d){return '<button type="button" data-d="'+d+'" aria-pressed="'+(st.d===d)+'">'+dayT(d,{weekday:'short'}).replace('.','')+' '+dayT(d,{day:'2-digit'})+'<small>max '+(d<2?deg(mx(d)):'≈ '+Math.min(5,Math.round(mx(d))))+'</small></button>'}).join('');
  q('.avd').hidden=st.m!=='r';q('.avsc').hidden=st.m!=='r'||!st.d;
  [].forEach.call(el.querySelectorAll('[data-s],[data-m],[data-b]'),function(b){b.setAttribute('aria-pressed',String(st.s===b.getAttribute('data-s')||st.m===b.getAttribute('data-m')||st.b===b.getAttribute('data-b')))});
  [].forEach.call(el.querySelectorAll('[data-o]'),function(b){b.setAttribute('aria-pressed',String(!!st.o[b.getAttribute('data-o')]))});
  q('.avst').hidden=st.m!=='r'||!st.d||st.s==='c';q('.avst').textContent='Scénario '+(st.s==='h'?'haut':'bas');
  try{localStorage.setItem('rn-carte',JSON.stringify({b:st.b,m:st.m,o:st.o}))}catch(e){}
  q('.avlg').hidden=st.m==='n';q('.avlg').innerHTML=st.m==='r'?NAM.map(function(n,i){return '<span style="background:'+(COL[i]||'#fff')+';color:'+(i>2&&i<6?'#fff':'#14202b')+'">'+n+'</span>'}).join(''):[['30°','#ffe14d'],['35°','#ff9a2e'],['40°','#e0322b'],['45°','#a99fb3']].map(function(p){return '<span style="background:'+p[1]+';color:#14202b">dès '+p[0]+'</span>'}).join('');
  var old=Date.now()>Date.parse(I.be)+90*6e4,o=q('.avold');o.hidden=!old;if(old)o.textContent='Bulletin périmé depuis le '+new Date(I.be).toLocaleString('fr-CH',{timeZone:'Europe/Zurich',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'})+'. Ne te fie pas à cette carte, consulte slf.ch.'}
function recolor(){wait=wait.filter(function(n){if(n.tk===''){return true}n.go=false;return false});ND.forEach(function(n){n.er=0});ui();draw();if(Q.pk)info()}
var ICO={ly:'<svg viewBox="0 0 24 24"><path d="M12 3.5l9 4.8-9 4.8-9-4.8zM3.5 12.5l8.5 4.5 8.5-4.5M3.5 16.5L12 21l8.5-4.5"/></svg>',full:'<svg viewBox="0 0 24 24"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>',plus:'<svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg>',moins:'<svg viewBox="0 0 24 24"><path d="M5 12h14"/></svg>',nord:'<svg viewBox="0 0 24 24"><path d="M12 3l5 17-5-4-5 4z"/></svg>',ch:'<svg viewBox="0 0 24 24"><path d="M3 15l4-8 5 2 5-3 4 7-3 5-6-2-5 2z"/></svg>'};
function build(){el=document.createElement('section');el.className='card avc';el.setAttribute('aria-label','Carte 3D de ski de randonnée');
  el.innerHTML='<p class="avw"><b>Risque : indice expérimental</b>, jamais vérifié par un nivologue. Il ne remplace ni le <a href="https://www.slf.ch/fr/bulletin-davalanches-et-situation-nivologique/" target="_blank" rel="noopener">bulletin du SLF</a>, ni l’évaluation sur place.</p><p class="avold" hidden></p><div class="avd" role="group" aria-label="Jour"></div>'
    +'<div class="avs"><input type="search" placeholder="Aller à un sommet, un col, un village" aria-label="Chercher un lieu" autocomplete="off"><ul hidden></ul></div>'
    +'<div class="avm3"><div class="avlb"></div><div class="avinf" aria-live="polite" hidden></div><div class="avz"><button type="button" data-a="ly" aria-label="Cartes et filtres" aria-expanded="false">'+ICO.ly+'</button><button type="button" data-a="full" aria-label="Plein écran">'+ICO.full+'</button><button type="button" data-a="in" aria-label="Zoomer">'+ICO.plus+'</button><button type="button" data-a="out" aria-label="Dézoomer">'+ICO.moins+'</button><button type="button" data-a="3d" aria-label="Passer en vue de dessus">2D</button><button type="button" data-a="n" aria-label="Remettre le nord en haut">'+ICO.nord+'</button><button type="button" data-a="ch" aria-label="Toute la Suisse">'+ICO.ch+'</button></div><div class="avst" hidden></div><div class="avld">Chargement…</div><div class="avly" hidden><div class="avh1"><b>Cartes et filtres</b><button type="button" data-a="ly" aria-label="Fermer">×</button></div>'
    +'<span>Fond</span><div class="seg" role="group" aria-label="Fond de carte"><button type="button" data-b="hiver">Hiver</button><button type="button" data-b="topo">Été</button><button type="button" data-b="photo">Photo</button></div>'
    +'<span>Couleurs</span><div class="seg" role="group" aria-label="Couleurs"><button type="button" data-m="r">Avalanche</button><button type="button" data-m="p">Pentes</button><button type="button" data-m="n">Aucune</button></div>'
    +'<div class="avsc"><span>Scénario de neige et de vent</span><div class="seg" role="group" aria-label="Scénario de neige et de vent"><button type="button" data-s="l">Bas</button><button type="button" data-s="c">Central</button><button type="button" data-s="h">Haut</button></div></div>'
    +'<span>Afficher aussi</span><div class="avov"><button type="button" data-o="ski">Itinéraires à ski</button><button type="button" data-o="raq">Raquettes</button><button type="button" data-o="zon">Zones de protection de la faune</button></div></div></div>'
    +'<div class="avlg" aria-label="Légende"></div>'
    +'<p class="sub">Une zone sans couleur a un indice très bas, elle n’est pas sans danger. En zone de protection de la faune, l’accès peut être interdit ou limité aux itinéraires : voir <a href="https://www.wildruhezonen.ch" target="_blank" rel="noopener">wildruhezonen.ch</a>. Bulletin et neige : SLF. Prévisions : MétéoSuisse. Cartes, relief et itinéraires : © swisstopo. Zones de faune : OFEV.</p>';
  if(!document.getElementById('avcss')){var s=document.createElement('style');s.id='avcss';s.textContent=CSS;document.head.appendChild(s)}
  el.addEventListener('click',function(e){var b=e.target.closest('button');if(!b)return;var a=b.getAttribute('data-a');
    if(b.hasAttribute('data-d')){st.d=+b.getAttribute('data-d');recolor()}else if(b.hasAttribute('data-s')){st.s=b.getAttribute('data-s');recolor()}else if(b.hasAttribute('data-m')){st.m=b.getAttribute('data-m');recolor()}else if(b.hasAttribute('data-b')){st.b=b.getAttribute('data-b');recolor()}
    else if(b.hasAttribute('data-o')){var k=b.getAttribute('data-o');st.o[k]=st.o[k]?0:1;recolor()}
    else if(a==='ly'){var y=el.querySelector('.avly');y.hidden=!y.hidden;el.querySelector('.avz [data-a="ly"]').setAttribute('aria-expanded',String(!y.hidden))}
    else if(b.hasAttribute('data-e')){var E=+b.getAttribute('data-e'),N=+b.getAttribute('data-n'),t=b.getAttribute('data-t');q.value=t;ul.hidden=true;q.blur();goTo(E,N);pick(E,N,t)}
    else if(a==='x'){Q.pk=null;ps++;Q.inf.hidden=true;draw()}else if(a==='in')zoom(.5);else if(a==='out')zoom(2);else if(a==='n')fly({az:0},400);
    else if(a==='3d'){flat=!flat;b.textContent=flat?'3D':'2D';b.setAttribute('aria-label',flat?'Passer en vue 3D':'Passer en vue de dessus');seat();fly({ti:flat?0:.98,az:flat?0:C.az},500)}
    else if(a==='ch')fly({x:0,z:-4e3,y:1000,d:Math.max(33e4,49e4*Q.h/Q.w),az:0,ti:flat?0:.6},900);
    else if(a==='full'){el.classList.toggle('full');document.documentElement.style.overflow=el.classList.contains('full')?'hidden':'';setTimeout(size,30)}});
  var q=el.querySelector('.avs input'),ul=el.querySelector('.avs ul'),tm=0,sq=0;
  q.addEventListener('input',function(){clearTimeout(tm);var v=q.value.trim();if(v.length<2){ul.hidden=true;return}tm=setTimeout(function(){var id=++sq;fetch('https://api3.geo.admin.ch/rest/services/ech/SearchServer?type=locations&origins=gazetteer,zipcode&sr=2056&limit=8&searchText='+encodeURIComponent(v)).then(function(r){return r.json()}).then(function(j){if(id!==sq)return;
    var L=(j.results||[]).map(function(r){var a=r.attrs,x=document.createElement('div');x.innerHTML=a.label.replace(/<i>[^<]*<\/i>/,'').replace(/<(?!\/?b>)[^>]*>/g,'');var b=x.querySelector('b');return {e:a.y,n:a.x,t:(b?b.textContent:x.textContent).trim(),l:x.textContent.trim()}}).filter(function(r){return r.e>E0&&r.e<E0+GW&&r.n<N1&&r.n>N1-GH});
    ul.innerHTML=L.length?L.map(function(r){return '<li><button type="button" data-e="'+r.e+'" data-n="'+r.n+'" data-t="'+esc(r.t)+'">'+esc(r.l)+'</button></li>'}).join(''):'<li><button type="button" disabled>Aucun lieu trouvé</button></li>';ul.hidden=false}).catch(function(){ul.hidden=true})},220)})}
function size(){if(!Q.ren)return;var b=Q.box.getBoundingClientRect();if(!b.width||!b.height)return;Q.w=b.width;Q.h=b.height;Q.ren.setPixelRatio(Math.min(devicePixelRatio||1,2));Q.ren.setSize(Q.w,Q.h,false);Q.cam.aspect=Q.w/Q.h;draw()}
function start(){
  Q.box=el.querySelector('.avm3');Q.lb=el.querySelector('.avlb');Q.inf=el.querySelector('.avinf');Q.ld=el.querySelector('.avld');Q.nd=el.querySelector('[data-a="n"] svg');
  Q.ren=new T.WebGLRenderer({antialias:true,powerPreference:'high-performance'});Q.scene=new T.Scene();Q.scene.background=new T.Color(0xcfdde6);Q.scene.fog=new T.Fog(0xcfdde6,1e4,2e5);Q.cam=new T.PerspectiveCamera(FOV,1,50,4e5);rc=new T.Raycaster();
  var g=GR+2,a=new Uint16Array((g-1)*(g-1)*6),o=0;for(var j=0;j<g-1;j++)for(var i=0;i<g-1;i++){var p=j*g+i;a.set([p,p+g,p+1,p+1,p+g,p+g+1],o);o+=6}ix=new T.BufferAttribute(a,1);
  var c=Q.ren.domElement;c.tabIndex=0;c.setAttribute('aria-label','Carte en relief. Flèches pour se déplacer, + et − pour zoomer.');Q.box.insertBefore(c,Q.box.firstChild);controls(c);
  for(j=0;j<5;j++)for(i=0;i<8;i++){var n=node(0,i,j);if(n)roots.push(n)}
  new ResizeObserver(size).observe(Q.box);new IntersectionObserver(function(e){Q.on=e[e.length-1].isIntersecting;if(Q.on)draw()}).observe(Q.box);Q.on=true;
  relief('0').then(function(){size();var f=(opt.places||[]).filter(function(p){return p.f})[0];if(f){C={x:f.e-CX,z:CZ-f.n+1500,y:hAt(f.e,f.n),d:15000,az:0,ti:1};goTo(f.e,f.n,13000)}else{C={x:-15e3,z:42e3,y:1800,d:62e3,az:0,ti:1.05}}draw()})}
window.AvCarte={mount:function(host,o){opt=o||{};opt.small=matchMedia('(max-width:700px)').matches||(navigator.deviceMemory||8)<4;
    if(el){host.appendChild(el);Q.on=true;setTimeout(size,0);return}
    build();host.appendChild(el);
    fetch(D+'index.json',{cache:'no-cache'}).then(function(r){if(!r.ok)throw new Error('index');return r.json()}).then(function(j){try{var z=JSON.parse(localStorage.getItem('rn-carte')||'{}');if(WM[z.b]&&/hiver|topo|photo/.test(z.b))st.b=z.b;if(/^[rpn]$/.test(z.m))st.m=z.m;if(z.o)st.o=z.o}catch(e){}I=j;I.v=j.gen.replace(/\D/g,'').slice(0,12);I.s1=j.t1;ui();return window.THREE||script('three.min.js')}).then(function(){T=window.THREE;start()})
    .catch(function(e){el.querySelector('.avld').textContent='Carte indisponible pour le moment.'})},
  state:function(){return {nodes:ND.size,busy:busy,wait:wait.length,C:C,st:st,vis:Array.from(ND.values()).filter(function(n){return n.m&&n.m.visible}).map(function(n){return n.k})}},pick:pick,go:goTo}
})();
