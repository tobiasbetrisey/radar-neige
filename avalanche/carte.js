/* Radar neige - carte 3D du risque d'avalanche (indice experimental calcule par avalanche.py).
   Relief et couleurs en pyramide de carres (51,2 km -> 1,6 km) ; fonds de carte et pentes servis par swisstopo (WMTS, MN95). */
(function(){
'use strict';
var E0=2480000,N1=1302400,CX=2660000,CZ=1186000,GW=364800,GH=230400,RS=51200,LM=8,TS=512,GR=65,T;
var D='av/',NAM=['Très bas','Bas','Modéré','Marqué','Fort','Très fort','Non évalué'],COL=['','#ffe878','#ffaa32','#ee5a28','#be1423','#5f051e','#8d97a1'],RNG=['moins de 0,06','0,06 à 0,18','0,18 à 0,5','0,5 à 1,2','1,2 à 3','3 et plus'];
var ASP=['nord','nord-est','est','sud-est','sud','sud-ouest','ouest','nord-ouest'],SCN={c:'Central',l:'Neige et vent faibles',h:'Neige et vent forts'};
var WM={hiver:['ch.swisstopo.pixelkarte-farbe-winter','jpeg','current'],topo:['ch.swisstopo.pixelkarte-farbe','jpeg','current'],photo:['ch.swisstopo.swissimage','jpeg','current'],pente:['ch.swisstopo.hangneigung-ueber_30','png','current'],ski:['ch.swisstopo-karto.skitouren','png','current'],raq:['ch.swisstopo-karto.schneeschuhrouten','png','current'],zt:['ch.bafu.wrz-wildruhezonen_portal','png','current'],zf:['ch.bafu.wrz-jagdbanngebiete_select','png','current']};
var RES=[[17,100],[18,50],[19,20],[20,10],[21,5],[22,2.5],[23,2],[24,1.5],[25,1],[26,.5]];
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
/* relief a 2 m (swissALTI3D), lu chez swisstopo par carres de 1 km : environ 1 Mo chacun, 40 gardes en memoire */
var FD=null,Z2=new Map(),tifs=null;
function fond(){FD=FD||fetch(D+'fond/index.json',{cache:'no-cache'}).then(function(r){if(!r.ok)throw new Error('fond');return r.json()}).then(function(j){FD.v=j;return j});FD.catch(function(){FD=null});return FD}
function z2(e,n){var k=e+'-'+n,o=Z2.get(k);if(o){Z2.delete(k);Z2.set(k,o);return o.p}o={h:null};
  o.p=fond().then(function(f){var c=e<2480||e>2844||n>1302||n<1072?'.':f.z2.charAt((1302-n)*365+e-2480);if(c==='.')return null;var y=2000+parseInt(c,36),m='swissalti3d_'+y+'_'+k;tifs=tifs||(window.GeoTIFF?Promise.resolve():script('geotiff.js'));
    return Promise.all([fetch('https://data.geo.admin.ch/ch.swisstopo.swissalti3d/'+m+'/'+m+'_2_2056_5728.tif').then(function(r){if(!r.ok)throw new Error(m);return r.arrayBuffer()}),tifs]).then(function(a){return GeoTIFF.fromArrayBuffer(a[0])}).then(function(t){return t.getImage()}).then(function(i){return i.readRasters()}).then(function(r){o.h=r[0];return o.h})});
  o.p.catch(function(){Z2.delete(k)});Z2.set(k,o);if(Z2.size>(opt.small?40:90))Z2.delete(Z2.keys().next().value);return o.p}
/* hauteur a 2 m si le carre est charge, sinon NaN ; (e,n) en metres */
function h2(e,n){var E=Math.floor(e/1000),n0=Math.floor(n/1000),o=Z2.get(E+'-'+n0);if(!o||!o.h)return NaN;var x=clamp((e-E*1000)/2-.5,0,498.999),y=clamp(((n0+1)*1000-n)/2-.5,0,498.999),a=x|0,b=y|0,u=x-a,v=y-b,q=b*500+a,h=o.h,z=(h[q]*(1-u)+h[q+1]*u)*(1-v)+(h[q+500]*(1-u)+h[q+501]*u)*v;return z>-100?z:NaN}
function z2box(x0,y0,x1,y1){var L=[];for(var e=Math.floor((E0+x0)/1000);e<=Math.floor((E0+x1-.1)/1000);e++)for(var n=Math.floor((N1-y1+.1)/1000);n<=Math.floor((N1-y0)/1000);n++)L.push(z2(e,n).catch(function(){return null}));return Promise.all(L)}
function hAt(e,n){var z=h2(e,n);return z===z?z:h40(e,n)}
function h40(e,n){var x=e-E0,y=N1-n,k='1/'+Math.floor(x/25600)+'_'+Math.floor(y/25600),r=RL[k];
  if(r&&r.h)return samp(r,(x%25600)/40,(y%25600)/40);return RL['0']&&RL['0'].h?samp(RL['0'],x/160,y/160):0}

/* ---------- noeuds du relief ---------- */
var ND=new Map(),roots=[],busy=0,wait=[],ix=null,seq=0,mats=[];
function node(l,i,j){var k=l+'/'+i+'/'+j,n=ND.get(k);if(n){n.t=seq;return n}
  var s=RS/Math.pow(2,l),x=i*s,y=j*s;if(x>=GW||y>=GH)return null;
  n={k:k,l:l,i:i,j:j,s:s,x:x,y:y,ok:false,go:false,tk:'',t:seq,mn:0,mx:3000};ND.set(k,n);return n}
function key(){return st.m+(st.m==='r'?st.d+st.s:'')+st.b+(st.o.ski?'S':'')+(st.o.raq?'R':'')+(st.o.zon?'Z':'')+'#'+RT.ver}
function geom(n){
  var rk=n.l===0?['0']:['1/'+Math.floor(n.x/25600)+'_'+Math.floor(n.y/25600)];
  return Promise.all([relief('0'),n.l>5?z2box(n.x,n.y,n.x+n.s,n.y+n.s):0].concat(rk.map(function(k){return relief(k).catch(function(){return null})}))).then(function(){
    var g=GR+2,ps=new Float32Array(g*g*3),uv=new Float32Array(g*g*2),mn=1e9,mx=-1e9,sk=n.s*.02+(n.l>4?45:20);
    for(var j=0;j<g;j++)for(var i=0;i<g;i++){var a=clamp(i-1,0,GR-1)/(GR-1),b=clamp(j-1,0,GR-1)/(GR-1),e=E0+n.x+a*n.s,no=N1-n.y-b*n.s,h=(n.l>5?hAt:h40)(Math.min(e,E0+GW-1),Math.max(no,N1-GH+1)),q=j*g+i,ed=i===0||j===0||i===g-1||j===g-1;
      if(h<mn)mn=h;if(h>mx)mx=h;ps[3*q]=e-CX;ps[3*q+1]=h-(ed?sk:0);ps[3*q+2]=CZ-no;uv[2*q]=a;uv[2*q+1]=1-b}
    n.mn=mn;n.mx=mx;var ge=new T.BufferGeometry();ge.setAttribute('position',new T.BufferAttribute(ps,3));ge.setAttribute('uv',new T.BufferAttribute(uv,2));ge.setIndex(ix);
    n.m=new T.Mesh(ge,new T.MeshBasicMaterial({color:0xffffff}));n.m.frustumCulled=false;n.m.visible=false;Q.scene.add(n.m)})}
function wmts(x,n,name,alpha,op){var r=n.s/TS,z=null,fin=name==='photo'?26:25;RES.forEach(function(q){if(q[0]<=fin&&(!z||z[1]>r*1.45))z=q});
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
var PC=[[30,255,225,77],[35,255,154,46],[40,224,50,43],[45,169,159,179]];
function pente2(x,n){return z2box(n.x-6,n.y-6,n.x+n.s+6,n.y+n.s+6).then(function(L){if(!L.some(Boolean))return wmts(x,n,'pente',.6,'source-over');
  var m=Math.round(n.s/2),c=document.createElement('canvas');c.width=c.height=m;var g=c.getContext('2d'),I=g.createImageData(m,m),w=m+4,z=new Float32Array(w*w),b=new Float32Array(w*w),i,j,q;
  for(j=0;j<w;j++)for(i=0;i<w;i++)z[j*w+i]=h2(E0+n.x+(i-2)*2+1,N1-n.y-(j-2)*2-1);
  for(j=1;j<w-1;j++)for(i=1;i<w-1;i++){q=j*w+i;b[q]=(4*z[q]+2*(z[q-1]+z[q+1]+z[q-w]+z[q+w])+z[q-w-1]+z[q-w+1]+z[q+w-1]+z[q+w+1])/16}
  for(j=0;j<m;j++)for(i=0;i<m;i++){q=(j+2)*w+i+2;var s=Math.atan(Math.hypot(b[q+1]-b[q-1],b[q+w]-b[q-w])/4)*180/Math.PI,p=null;for(var k=0;k<4;k++)if(s>=PC[k][0])p=PC[k];if(p)I.data.set([p[1],p[2],p[3],255],4*(j*m+i))}
  g.putImageData(I,0,0);return function(){x.save();x.globalAlpha=.6;x.imageSmoothingEnabled=false;x.drawImage(c,0,0,TS,TS);x.restore()}})}
function skin(n){var k=key(),c=document.createElement('canvas');c.width=c.height=TS;var x=c.getContext('2d');n.wk=k;x.fillStyle='#e9eef1';x.fillRect(0,0,TS,TS);
  var L=[wmts(x,n,st.b,1,'source-over')],so='source-over';if(st.m==='r')L.push(risk(x,n));else if(st.m==='p')L.push(n.l>5?pente2(x,n):wmts(x,n,'pente',.6,so));if(st.o.zon)L.push(wmts(x,n,'zt',.6,so),wmts(x,n,'zf',.6,so));if(st.o.raq)L.push(wmts(x,n,'raq',1,so));if(st.o.ski)L.push(wmts(x,n,'ski',1,so));L.push(Promise.resolve(function(){trace(x,n)}));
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
    if(n.vis&&n.l<LM&&n.ok&&n.s/TS>Math.max(d,120)*mp*(opt.small?1.15:.9)){var s=n.l+1,K=[node(s,2*n.i,2*n.j),node(s,2*n.i+1,2*n.j),node(s,2*n.i,2*n.j+1),node(s,2*n.i+1,2*n.j+1)].filter(Boolean);
      K.forEach(function(q){q.t=seq;q.d=dist(q);if(q.vis)want(q,q.d*(1-q.l*.05))});if(K.every(function(q){return q.ok||!q.vis})){go(K);return}}
    if(n.ok&&n.vis)show.push(n)})})(roots);
  ND.forEach(function(n){if(n.m)n.m.visible=false});show.forEach(function(n){n.m.visible=true});
  var mx=opt.small?70:150;if(ND.size>mx){Array.from(ND.values()).filter(function(n){return n.l&&!n.go&&n.t<seq-5}).sort(function(a,b){return a.t-b.t}).slice(0,ND.size-mx).forEach(function(n){if(n.m){Q.scene.remove(n.m);n.m.geometry.setIndex(null);n.m.geometry.dispose();if(n.m.material.map)n.m.material.map.dispose();n.m.material.dispose()}ND.delete(n.k)})}
  pump()}

/* ---------- camera ---------- */
var C={x:0,z:0,y:1500,d:9e4,az:0,ti:.95},raf=0,anim=0,flat=false,FOV=40;
function camSet(){var s=Math.sin(C.ti),c=Math.cos(C.ti),a=Math.sin(C.az),b=Math.cos(C.az),p=Q.cam.position;p.set(C.x+C.d*s*a,C.y+C.d*c,C.z+C.d*s*b);
  var g=hAt(p.x+CX,CZ-p.z)+Math.min(60,C.d*.08);if(p.y<g)p.y=g;Q.cam.up.set(-a*c,s,-b*c);Q.cam.near=Math.max(5,C.d*.03);Q.cam.far=C.d*5+15e4;Q.cam.updateProjectionMatrix();Q.cam.lookAt(C.x,C.y,C.z);Q.cam.updateMatrixWorld();Q.cam.matrixWorldInverse.copy(Q.cam.matrixWorld).invert();
  Q.scene.fog.near=C.d*1.6+8e3;Q.scene.fog.far=C.d*5+1.4e5}
function lim(){C.d=clamp(C.d,250,8e5);C.x=clamp(C.x,-175e3,175e3);C.z=clamp(C.z,-112e3,112e3);C.ti=clamp(C.ti,0,1.38)}
function draw(){if(raf||!Q.on)return;raf=requestAnimationFrame(function(){raf=0;if(!Q.on||!Q.h)return;camSet();select();Q.ren.render(Q.scene,Q.cam);labels();Q.nd.style.transform='rotate('+C.az+'rad)'})}
var rc=null;
function rayOf(p){camSet();rc.setFromCamera({x:p[0]/Q.w*2-1,y:1-p[1]/Q.h*2},Q.cam);return rc.ray}
function plane(p,y){var r=rayOf(p),t=r.direction.y<-.03?(y-r.origin.y)/r.direction.y:C.d*3;t=Math.min(t,C.d*3);return [r.origin.x+r.direction.x*t,r.origin.z+r.direction.z*t]}
function hit(p){var r=rayOf(p),o=r.origin,d=r.direction,t=d.y<0?Math.max(0,(4700-o.y)/d.y):0,q=t,G=function(t){return o.y+d.y*t-hAt(o.x+d.x*t+CX,CZ-o.z-d.z*t)};
  for(var i=0;i<700&&t<C.d*6;i++){var h=G(t);if(h<0){for(var k=0;k<16;k++){var m=(q+t)/2;if(G(m)<0)t=m;else q=m}return [o.x+d.x*t,o.z+d.z*t,t]}q=t;t+=Math.max(6,h*.5)}return null}
function seat(){var h=hit([Q.w/2,Q.h/2]);if(h){C.x=h[0];C.z=h[1];C.y=hAt(h[0]+CX,CZ-h[1]);C.d=Math.max(200,h[2])}}
function fly(o,ms){cancelAnimationFrame(anim);var a=Object.assign({},C),b=Object.assign({},C,o),da=b.az-a.az;da-=2*Math.PI*Math.round(da/2/Math.PI);var t0=performance.now();if(calm())ms=1;
  (function s(t){var u=clamp((t-t0)/ms,0,1),v=u*u*(3-2*u);C={x:a.x+(b.x-a.x)*v,y:a.y+(b.y-a.y)*v,z:a.z+(b.z-a.z)*v,d:a.d*Math.pow(b.d/a.d,v),az:a.az+da*v,ti:a.ti+(b.ti-a.ti)*v};draw();if(u<1)anim=requestAnimationFrame(s)})(t0)}
function goTo(e,n,d){relief('1/'+Math.floor((e-E0)/25600)+'_'+Math.floor((N1-n)/25600)).catch(function(){}).then(function(){fly({x:e-CX,z:CZ-n,y:hAt(e,n),d:d||9000,ti:flat?0:.98},calm()?1:1100)})}
function zoom(f){seat();var d=clamp(C.d*f,250,8e5);fly({d:d},260)}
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
  RT.pts.forEach(function(q,i){if(!q)return;v.set(q.e-CX,hAt(q.e,q.n)+5,CZ-q.n).project(Q.cam);if(v.z<1)h+='<em style="left:'+((v.x+1)/2*Q.w).toFixed(1)+'px;top:'+((1-v.y)/2*Q.h).toFixed(1)+'px">'+ptN(i)+'</em>'});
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
/* pente et orientation a 2 m, lissees sur 6 m environ */
function script(u){return new Promise(function(ok,ko){var s=document.createElement('script');s.src=u;s.onload=ok;s.onerror=ko;document.head.appendChild(s)})}
function slope(e,n){return z2box(e-E0-6,N1-n-6,e-E0+6,N1-n+6).then(function(){var g=function(i,j){var s=0,w=0;for(var b=-1;b<2;b++)for(var a=-1;a<2;a++){var q=(a?1:2)*(b?1:2);s+=q*h2(e+2*(i+a),n-2*(j+b));w+=q}return s/w};
  var gx=(g(1,0)-g(-1,0))/4,gy=(g(0,1)-g(0,-1))/4,z=h2(e,n);return gx===gx&&gy===gy?{z:z,p:Math.atan(Math.hypot(gx,gy))*180/Math.PI,a:(Math.atan2(-gx,gy)*180/Math.PI+360)%360}:null})}
var ps=0;
function tap(p){var h=hit(p);if(!h)return;if(RT.on){setPt(h[0]+CX,CZ-h[1],'Point sur la carte');return}pick(h[0]+CX,CZ-h[1])}
function pick(e,n,name){var id=++ps;Q.pk={e:e,n:n,t:name};draw();info(id)}
function info(id){var k=Q.pk;if(!k)return;id=id||++ps;Q.inf.hidden=false;var no=function(){return null};
  Promise.all([regAt(k.e,k.n).catch(no),st.m==='r'?classAt(k.e,k.n).catch(no):null,snow(k.e,k.n).catch(no),slope(k.e,k.n).catch(no)]).then(function(r){if(id!==ps)return;var g=r[0],c=g?r[1]:6,h='<div class="avh1"><b>'+esc(k.t||(g?g.n:'Hors des régions du bulletin'))+'</b><button type="button" data-a="x" aria-label="Fermer">×</button></div>';
    if(st.m==='r')h+=c===6||c==null?'<p>Pas de bulletin SLF ici : le risque n’est pas évalué.</p>':'<p><i class="sw" style="background:'+(COL[c]||'#fff')+'"></i>Indice <b>'+NAM[c].toLowerCase()+'</b> ('+RNG[c]+')'+(c===0?', pas sans danger':'')+'</p>';
    if(r[3])h+='<p>'+Math.round(r[3].z)+' m · pente '+Math.round(r[3].p)+'°'+(r[3].p>5?' vers le '+ASP[Math.round(r[3].a/45)%8]:'')+(r[2]!=null&&g?' · neige au sol environ '+r[2]+' cm':'')+'</p>';
    if(g)h+='<p>'+(k.t?esc(g.n)+' : d':'D')+'anger SLF '+(st.d===0?deg(g.d0):st.d===1?deg(g.d1):'≈ '+Math.min(5,Math.round(g.dg[st.d?st.s:'c'][st.d]))+' (estimation du modèle)')+'</p>';
    Q.inf.innerHTML=h})}

/* ---------- itineraire ---------- */
var RT={on:false,pts:[null,null],act:0,lim:.5,ver:0,path:null,run:0,M:{}},LUT=[];for(var qi=0;qi<81;qi++)LUT.push(Math.pow(2,qi/8-6));
var TH=[.06,.18,.5,1.2,3],RN=['hors parcours','itinéraire à ski','raquettes','chemin d’hiver','sentier d’été'],LN={'0.18':'bas','0.5':'modéré','1.2':'marqué'};
var cls=function(v){for(var i=0;i<5;i++)if(v<TH[i])return i;return 5};
var nf=function(v,d){return v.toLocaleString('fr-CH',{maximumFractionDigits:d||0,minimumFractionDigits:d||0})};
function ptN(i){return i===0?'A':i===RT.pts.length-1?'B':String(i)}
function trace(x,n){var P=RT.path;if(!P)return;var k=TS/n.s,m=n.s*.05,run=function(col,w,f){x.beginPath();var on=false;for(var i=1;i<P.length;i++){var a=P[i-1],b=P[i];if(f&&!f(b)||Math.max(a.X,b.X)<n.x-m||Math.min(a.X,b.X)>n.x+n.s+m||Math.max(a.Y,b.Y)<n.y-m||Math.min(a.Y,b.Y)>n.y+n.s+m){on=false;continue}if(!on)x.moveTo((a.X-n.x)*k,(a.Y-n.y)*k);x.lineTo((b.X-n.x)*k,(b.Y-n.y)*k);on=true}x.strokeStyle=col;x.lineWidth=w;x.stroke()};
  x.save();x.lineCap=x.lineJoin='round';run('#fff',9);run('#1746d1',5);run('#d6006e',5,function(p){return p.s>RT.ms});x.restore()}
function setPt(e,n,t){RT.pts[RT.act]={e:e,n:n,t:t};var i=RT.pts.indexOf(null);if(i>=0)RT.act=i;rtUi();draw();if(i<0)calc()}
function rtSay(h,p){el.querySelector('.itm').innerHTML=(h?'<b>'+h+'</b>':'')+(p?'<p>'+p+'</p>':'')}
function rtUi(){var q=el.querySelector('.itl');q.innerHTML=RT.pts.map(function(p,i){return '<div class="itr'+(i===RT.act?' on':'')+'"><button type="button" data-r="act" data-i="'+i+'" aria-pressed="'+(i===RT.act)+'"><b>'+ptN(i)+'</b><span>'+(p?esc(p.t)+(p.t==='Point sur la carte'?' · '+Math.round(hAt(p.e,p.n))+' m':''):i===RT.act?'Touche la carte ou cherche un lieu':'À choisir')+'</span></button>'+(i?'<button type="button" class="k" data-r="up" data-i="'+i+'" aria-label="Monter ce point">↑</button>':'')+(RT.pts.length>2?'<button type="button" class="k" data-r="rm" data-i="'+i+'" aria-label="Retirer ce point">×</button>':'')+'</div>'}).join('');
  [].forEach.call(el.querySelectorAll('[data-l]'),function(b){b.setAttribute('aria-pressed',String(+b.getAttribute('data-l')===RT.lim))})}
function wipe(){RT.run++;if(RT.path){RT.path=null;RT.ver++;draw()}(RT.W||[]).forEach(function(w){w.terminate()});RT.W=null}
/* un message a la fois par worker */
function ask(w,m){return new Promise(function(ok,ko){w.onmessage=function(e){e.data.t==='err'?ko(new Error(e.data.e)):ok(e.data)};w.onerror=function(e){ko(new Error(e.message||'worker'))};w.postMessage(m)})}
function dds(u,int){return bytes(u).then(function(b){var w=b.width,h=b.height,d=px(b,w,h),z=new Int16Array(w*h),c=new Uint8Array(w*h);for(var y=0;y<h;y++)for(var x=0,r=0;x<w;x++){var q=y*w+x,e=d[4*q]*256+d[4*q+1];if(e>32767)e-=65536;r+=e;z[q]=(y?z[q-w]:0)+r;c[q]=d[4*q+2]}return {z:z,c:c}})}
var T10=new Map(),KN={};
function t10(k){var o=T10.get(k);if(!o){o=dds(D+'fond/t/'+k+'.webp');o.catch(function(){T10.delete(k)});T10.set(k,o);if(T10.size>90)T10.delete(T10.keys().next().value)}return o}
/* parcours connus d'un carre de 25,6 km, en mailles de 10 m */
function known(k){return KN[k]=KN[k]||fetch(D+'fond/rt/'+k+'.bin').then(function(r){if(!r.ok)throw new Error(k);return r.arrayBuffer()}).then(function(b){var v=new DataView(b),L=[],o=0,X=k.split('_')[0]*2560,Y=k.split('_')[1]*2560;while(o<b.byteLength){var c=v.getUint8(o),n=v.getUint16(o+1,true),x=v.getInt16(o+3,true),y=v.getInt16(o+5,true),p=[X+x/2,Y+y/2],q=[1e9,1e9,-1e9,-1e9];o+=7;for(var i=0;i<n;i++){x+=v.getInt8(o++);y+=v.getInt8(o++);p.push(X+x/2,Y+y/2)}for(i=0;i<p.length;i+=2){q[0]=Math.min(q[0],p[i]);q[1]=Math.min(q[1],p[i+1]);q[2]=Math.max(q[2],p[i]);q[3]=Math.max(q[3],p[i+1])}L.push({c:c,p:p,b:q})}return L}).catch(function(e){delete KN[k];throw e})}
function rgrid(L,x0,y0,w,h,s){var K=new Uint8Array(w*h);L.forEach(function(l){var b=l.b,p=l.p;if(b[0]>(x0+w)*s||b[2]<x0*s||b[1]>(y0+h)*s||b[3]<y0*s)return;for(var i=2;i<p.length;i+=2){var a=p[i-2]/s-x0,c=p[i-1]/s-y0,u=p[i]/s-x0-a,v=p[i+1]/s-y0-c,n=Math.max(1,Math.ceil(Math.max(Math.abs(u),Math.abs(v))));for(var j=0;j<=n;j++){var x=Math.floor(a+u*j/n),y=Math.floor(c+v*j/n);if(x<0||y<0||x>=w||y>=h)continue;var k=y*w+x;if(!K[k]||K[k]>l.c)K[k]=l.c}}});return K}
function Stop(h,p){this.h=h;this.p=p}
async function calc(){
  wipe();if(RT.pts.indexOf(null)>=0)return;var x,y,i,j,id=RT.run,d=st.d,s=d?st.s:'c',live=function(){if(id!==RT.run)throw new Stop()};
  try{
    if(Date.now()>Date.parse(I.be)+90*6e4)throw new Stop('Pas d’itinéraire : le bulletin est périmé','Le calcul reprendra avec le prochain bulletin du SLF.');
    rtSay('','Recherche du passage…');var f=await fond().catch(function(){throw new Stop('Itinéraire indisponible','Le relief n’a pas pu être chargé. Vérifie ta connexion.')});live();
    await regAt(E0+1,N1-1);await snow(E0+1,N1-1);var reg=(await RG),PT=RT.pts.map(function(p){return [Math.floor((p.e-E0)/10),Math.floor((N1-p.n)/10)]}),rAt=function(x,y){return reg.d[Math.floor(y/10)*reg.w+Math.floor(x/10)]||0};
    var bad=PT.findIndex(function(p){return p[0]<0||p[1]<0||p[0]>=36480||p[1]>=23040||!rAt(p[0],p[1])});if(bad>=0)throw new Stop('Point '+ptN(bad)+' hors des régions du bulletin','Le risque n’y est pas évalué, donc aucun itinéraire n’est proposé.');
    var X=PT.map(function(p){return p[0]}),Y=PT.map(function(p){return p[1]}),mnx=Math.min.apply(0,X),mxx=Math.max.apply(0,X),mny=Math.min.apply(0,Y),mxy=Math.max.apply(0,Y);
    if(Math.hypot(mxx-mnx,mxy-mny)>3000)throw new Stop('Trop long','Les points doivent tenir dans 30 km. Trace la course en plusieurs étapes.');
    var over=function(gs){var g=gs.filter(function(r){return I.reg[r-1]&&I.reg[r-1].dg[s][d]>=3.5}).map(function(r){return I.reg[r-1].n}).filter(function(t,i,a){return a.indexOf(t)===i});if(g.length)throw new Stop('Pas d’itinéraire : danger de degré 4 ou plus','Région : '+esc(g.join(', '))+'. '+(d>1?'C’est une estimation du modèle. ':'')+'Dans ces conditions, renonce à la course.')};
    over(PT.map(function(p){return rAt(p[0],p[1])}));
    /* 1. couloir a 100 m, marge de 6 km */
    var x0=Math.max(0,Math.floor(mnx/10)-60),y0=Math.max(0,Math.floor(mny/10)-60),w=Math.min(3647,Math.floor(mxx/10)+60)-x0+1,h=Math.min(2303,Math.floor(mxy/10)+60)-y0+1,n=w*h,Z=new Int32Array(n),SL=new Uint8Array(n),R=new Uint8Array(n),F=new Uint8Array(n),L=[],js=[];
    for(var j=Math.floor(y0/256);j<=Math.floor((y0+h-1)/256);j++)for(var i=Math.floor(x0/256);i<=Math.floor((x0+w-1)/256);i++)(function(i,j){var k=i+'_'+j;if(f.g.indexOf(k)<0)return;
      if(f.rt.indexOf(k)>=0)js.push(known(k).then(function(q){L=L.concat(q)}));
      js.push(Promise.all([dds(D+'fond/g/'+k+'.webp'),bytes(D+'k/'+d+s+'/'+k+'.webp?'+I.v).then(function(b){return px(b,256,256)},function(){return null})]).then(function(q){for(var y=Math.max(y0,j*256);y<Math.min(y0+h,j*256+256);y++)for(var x=Math.max(x0,i*256);x<Math.min(x0+w,i*256+256);x++){var a=(y-j*256)*256+x-i*256,o=(y-y0)*w+x-x0;Z[o]=q[0].z[a]*5;SL[o]=q[0].c[a];R[o]=q[1]?q[1][4*a]:0;F[o]=reg.d[y*reg.w+x]&&f.t.charAt(Math.floor(y/64)*57+Math.floor(x/64))==='1'?1:0}}))})(i,j);
    await Promise.all(js);live();
    var M=RT.M[s]=RT.M[s]||await fetch(D+'m_'+s+'.json?'+I.v).then(function(r){if(!r.ok)throw new Error('modele');return r.json()}),HB=await bytes(D+'hs.webp?'+I.v),hp=px(HB,HB.width,HB.height),HS=new Uint8Array(hp.length/4);for(i=0;i<HS.length;i++)HS[i]=hp[4*i];live();
    var W=RT.W=[new Worker('itineraire.js?'+I.v),new Worker('itineraire.js?'+I.v)];W.forEach(function(q){q.postMessage({t:'init',M:M,HS:HS,reg:reg.d})});
    var res=null,G=null;
    for(var np=0;np<2&&!(res&&res.p);np++){
      var c=await ask(W[0],{t:'coarse',w:w,h:h,Z:Z,SL:SL,R:R,F:F,K:np?new Uint8Array(n).fill(1):rgrid(L,x0,y0,w,h,10),pts:PT.map(function(p){return (Math.floor(p[1]/10)-y0)*w+Math.floor(p[0]/10)-x0})});live();
      if(!c.p)throw new Stop('Aucun itinéraire','Le terrain ne laisse aucun passage entre '+ptN(c.bl-1)+' et '+ptN(c.bl)+'.');
      var S={},rg={},put=function(x,y){var a=Math.floor(x/64),b=Math.floor(y/64);if(a>=0&&b>=0&&a<57&&b<36&&f.t.charAt(b*57+a)==='1')S[a+'_'+b]=1};
      c.p.forEach(function(k){var x=x0+k%w,y=y0+Math.floor(k/w);rg[reg.d[y*reg.w+x]]=1;[-15,0,15].forEach(function(u){[-15,0,15].forEach(function(v){put(x+u,y+v)})})});over(Object.keys(rg).map(Number));
      var KS=Object.keys(S),dg=Math.max.apply(0,Object.keys(rg).map(function(r){return I.reg[r-1]?I.reg[r-1].dg[s][d]:0}));if(KS.length>(opt.small?30:44))throw new Stop('Itinéraire trop long pour ce téléphone','Rapproche les points, ou trace la course en deux étapes.');
      /* 2. indice a 10 m, meme modele que la carte */
      var tx=KS.map(function(k){return +k.split('_')[0]}),ty=KS.map(function(k){return +k.split('_')[1]}),i0=Math.min.apply(0,tx),j0=Math.min.apply(0,ty),gw=(Math.max.apply(0,tx)-i0+1)*640,gh=(Math.max.apply(0,ty)-j0+1)*640;if(gw*gh>15e6)throw new Stop('Itinéraire trop long pour ce téléphone','Rapproche les points, ou trace la course en deux étapes.');
      var old=G;G={x0:i0*640,y0:j0*640,w:gw,h:gh,Z:new Int16Array(gw*gh),SL:new Uint8Array(gw*gh),R:new Uint8Array(gw*gh),F:new Uint8Array(gw*gh),lc:new Uint8Array(gw*gh),rg:new Uint8Array(gw*gh)};RT.T=RT.T&&RT.T.k===I.v+d+s?RT.T:{k:I.v+d+s,m:new Map()};
      var todo=KS.slice(),dn=0,work=async function(wk){while(todo.length){var k=todo.shift(),a=+k.split('_')[0],b=+k.split('_')[1],o=RT.T.m.get(k);
          if(!o){var X0=a*640-150,Y0=b*640-150,z=new Float32Array(940*940).fill(-1),lc=new Uint8Array(940*940),nb=[];for(var v=-1;v<2;v++)for(var u=-1;u<2;u++){var A=a+u,B=b+v;if(A<0||B<0||A>56||B>35||f.t.charAt(B*57+A)!=='1')continue;nb.push([A,B,t10(A+'_'+B)])}
            for(var q=0;q<nb.length;q++){var t;try{t=await nb[q][2]}catch(e){if(nb[q][0]===a&&nb[q][1]===b)throw new Stop('Relief non chargé','Vérifie ta connexion, puis relance.');continue}var ox=nb[q][0]*640-X0,oy=nb[q][1]*640-Y0;for(var y=Math.max(0,oy);y<Math.min(940,oy+640);y++)for(var x=Math.max(0,ox);x<Math.min(940,ox+640);x++){var e=(y-oy)*640+x-ox;z[y*940+x]=t.z[e]/5;lc[y*940+x]=t.c[e]}}
            live();o=await ask(wk,{t:'tile',key:k,z:z,lc:lc,w:940,x0:X0,y0:Y0,ds:[[s,d]],st:1});live();RT.T.m.set(k,o);if(RT.T.m.size>40)RT.T.m.delete(RT.T.m.keys().next().value)}
          var t0=await t10(k);live();for(y=0;y<640;y++){var so=y*640,to=((b-j0)*640+y)*gw+(a-i0)*640;G.Z.set(t0.z.subarray(so,so+640),to);G.lc.set(t0.c.subarray(so,so+640),to);G.SL.set(o.sl.subarray(so,so+640),to);G.R.set(o.R[d+s].subarray(so,so+640),to);G.rg.set(o.r.subarray(so,so+640),to)}
          rtSay('','Risque à 10 m : '+(++dn)+' sur '+KS.length)}};
      await Promise.all(W.map(work));live();rtSay('','Tracé en cours…');G.K=rgrid(L,G.x0,G.y0,gw,gh,1);for(i=0;i<gw*gh;i++)G.F[i]=G.rg[i]&&(G.lc[i]!==2||G.K[i])?1:0;
      for(var again=0;again<2;again++){var ms=RT.ms=dg<2.5?40:dg<3.5?35:30;
        res=await ask(W[0],{t:'route',w:gw,h:gh,Z:G.Z,SL:G.SL,R:G.R,F:G.F,K:G.K,pts:PT.map(function(p){return (p[1]-G.y0)*gw+p[0]-G.x0}),ms:ms,lim:RT.lim});live();if(!res.p)break;
        var r2={};res.p.forEach(function(k){r2[G.rg[k]]=1});r2=Object.keys(r2).map(Number);over(r2);var dg2=Math.max.apply(0,r2.map(function(r){return I.reg[r-1].dg[s][d]}));if((dg2<2.5?40:35)>=ms)break;dg=dg2}
      if(!res.p&&(!L.length||res.bad.some(function(l){return l.end})))break}
    if(!res.p){var b0=res.bad[0];throw new Stop('Aucun itinéraire acceptable',(res.bad.length>1||PT.length>2?'Bloqué de '+ptN(b0.i-1)+' à '+ptN(b0.i)+'. ':'')+(b0.end?'Le point '+ptN(b0.i-2+b0.end)+' est lui-même au-dessus des limites.':b0.bad!=null?'Même le passage le moins exposé ferait environ '+nf(Math.max(10,Math.round(b0.bad/10)*10))+' m au-dessus des limites, '+(b0.sl?'avec une pente de '+nf(b0.sl)+'°':'avec un indice '+NAM[cls(b0.r)].toLowerCase())+', vers '+nf(b0.z)+' m.':'Aucun passage dans le couloir exploré, large d’au moins 3 km.')+' Limites : indice '+LN[RT.lim]+' au plus, pente sous '+RT.ms+'°.')}
    /* 3. trace affine sur le relief a 2 m, dans un ruban de 40 m, puis de 120 m. Si la pente a 2 m ne laisse aucun passage,
       les mailles trop raides sont interdites et le trace est recalcule, 5 fois au plus */
    var P,O,miss,done=false;
    for(var tour=0;tour<6&&!done;tour++){P=res.p;O=[];miss=0;done=true;var end=null,cut=Math.ceil(P.length/110);
    for(var q=0,rad=4;q<cut;q++,rad=4){for(;;){rtSay('','Relief à 2 m : '+(q+1)+' sur '+cut);var seg=P.slice(q?Math.floor(q*P.length/cut)-1:0,Math.floor((q+1)*P.length/cut)),xs=seg.map(function(k){return k%gw}),ys=seg.map(function(k){return Math.floor(k/gw)}),x1=Math.min(gw,Math.max.apply(0,xs)+rad+4),y1=Math.min(gh,Math.max.apply(0,ys)+rad+4),ax=Math.max(0,Math.min.apply(0,xs)-rad-3),ay=Math.max(0,Math.min.apply(0,ys)-rad-3),bw,bh;
      if(end){var ex=Math.floor(end.X/10)-G.x0,ey=Math.floor(end.Y/10)-G.y0;ax=Math.max(0,Math.min(ax,ex-2));ay=Math.max(0,Math.min(ay,ey-2));x1=Math.min(gw,Math.max(x1,ex+3));y1=Math.min(gh,Math.max(y1,ey+3))}bw=x1-ax;bh=y1-ay;
      var gx=(G.x0+ax)*10,gy=(G.y0+ay)*10;await z2box(gx,gy,gx+bw*10,gy+bh*10);live();
      var mk=new Uint8Array(bw*bh);seg.forEach(function(k){var a=k%gw-ax,b=Math.floor(k/gw)-ay;for(var v=-rad;v<=rad;v++)for(var u=-rad;u<=rad;u++)if(u*u+v*v<=rad*rad+1&&a+u>=0&&b+v>=0&&a+u<bw&&b+v<bh)mk[(b+v)*bw+a+u]=1});
      var fw=bw*5,fh=bh*5,fz=new Int16Array(fw*fh),fr=new Uint8Array(fw*fh),ff=new Uint8Array(fw*fh),fk=new Uint8Array(fw*fh),hole=false;
      for(y=0;y<fh;y++)for(x=0;x<fw;x++){var co=(Math.floor(y/5)+ay)*gw+Math.floor(x/5)+ax,o2=y*fw+x,zz=h2(E0+gx+x*2+1,N1-gy-y*2-1);if(zz!==zz){zz=G.Z[co]/5;if(mk[Math.floor(y/5)*bw+Math.floor(x/5)])hole=true}fz[o2]=Math.round(zz*5);fr[o2]=G.R[co];fk[o2]=G.K[co];ff[o2]=G.F[co]&&mk[Math.floor(y/5)*bw+Math.floor(x/5)]?1:0}
      var loc=function(X,Y){return Math.floor((Y-gy)/2)*fw+Math.floor((X-gx)/2)},l0=seg[0],l1=seg[seg.length-1],cX=function(k){return (G.x0+k%gw)*10+5},cY=function(k){return (G.y0+Math.floor(k/gw))*10+5},a0=end?loc(end.X,end.Y):loc(cX(l0),cY(l0)),z1=loc(cX(l1),cY(l1));
      var g=await ask(W[0],{t:'fin',w:fw,h:fh,Z:fz,R:fr,F:ff,K:fk,a:a0,b:z1,ms:RT.ms,lim:RT.lim});live();var cells=hole?null:g.p;
      if(!cells&&!hole){if(rad===4){rad=12;continue}
        var worst=-1,wk=-1,sh=function(a,b){var n=0;for(var v=0;v<5;v++)for(var u=0;u<5;u++)if(g.SL[(b*5+v)*fw+a*5+u]>=2*RT.ms)n++;return n};
        seg.forEach(function(k){var n=sh(k%gw-ax,Math.floor(k/gw)-ay);if(G.K[k]!==3&&G.F[k]&&n>worst){worst=n;wk=k}});if(wk>=0)G.F[wk]=0;
        for(y=0;y<bh;y++)for(x=0;x<bw;x++){var ck=(y+ay)*gw+x+ax;if(mk[y*bw+x]&&G.K[ck]!==3&&sh(x,y)>=10)G.F[ck]=0}
        done=false;break}
      if(!cells){miss++;cells=seg.map(function(k){return loc(cX(k),cY(k))});if(end)cells.unshift(a0)}
      cells.forEach(function(k,i){if(end&&!i)return;var x=k%fw,y=Math.floor(k/fw),co=(Math.floor(y/5)+ay)*gw+Math.floor(x/5)+ax;O.push({X:gx+x*2+1,Y:gy+y*2+1,z:fz[k]/5,s:g.SL[k]/2,c:cls(LUT[fr[k]]),k:fk[k],g:G.lc[co]===3})});end=O[O.length-1];break}if(!done)break}
      if(!done){rtSay('','Passage trop raide à 2 m, autre tracé…');res=tour<5?await ask(W[0],{t:'route',w:gw,h:gh,Z:G.Z,SL:G.SL,R:G.R,F:G.F,K:G.K,pts:PT.map(function(p){return (p[1]-G.y0)*gw+p[0]-G.x0}),ms:RT.ms,lim:RT.lim}):{};live();
        if(!res.p)throw new Stop('Aucun itinéraire acceptable','Le relief à 2 m montre des passages à plus de '+RT.ms+'°, sans contournement trouvé. Choisis un autre objectif, ou ajoute un point de passage.');
        var r3={};res.p.forEach(function(k){r3[G.rg[k]]=1});over(Object.keys(r3).map(Number))}}
    RT.W.forEach(function(q){q.terminate()});RT.W=null;finish(O,miss,d,s,PT,id)
  }catch(e){if(!(e instanceof Stop)){console.error(e);e=id===RT.run?new Stop('Le tracé a échoué','Réessaie, ou rapproche les points si la zone est grande.'):new Stop()}if(id===RT.run){(RT.W||[]).forEach(function(q){q.terminate()});RT.W=null;if(e.h)rtSay(e.h,e.p)}}}
function finish(O,miss,d,s,PT,id){
  var dist=0,up=0,dw=0,ref=O[0].z,sh=[0,0,0,0,0,0],kn=[0,0,0,0,0],mx=0,raide=0,hiv=0,pr=[[0,O[0].z,0]];
  for(var i=1;i<O.length;i++){var a=O[i-1],b=O[i],l=Math.hypot(b.X-a.X,b.Y-a.Y);dist+=l;sh[b.c]+=l;kn[b.k]+=l;mx=Math.max(mx,b.s);if(b.s>RT.ms){raide+=l;if(b.k===3)hiv+=l}var z=b.z-ref;if(Math.abs(z)>4){if(z>0)up+=z;else dw-=z;ref=b.z}pr.push([dist,b.z,b.c])}
  RT.path=O.map(function(p,i){var x=0,y=0,n=0;for(var j=Math.max(0,i-2);j<=Math.min(O.length-1,i+2);j++){x+=O[j].X;y+=O[j].Y;n++}return {X:x/n,Y:y/n,z:p.z,s:p.s}});RT.ver++;
  var h1=dist/4000,h2_=up/400+dw/1500,tm=Math.round((Math.max(h1,h2_)+Math.min(h1,h2_)/2)*12)*5,pk=Math.round(100-100*kn[0]/dist),pc=function(v){return nf(100*v/dist)+' %'};
  var W=320,lo=Math.min.apply(0,pr.map(function(p){return p[1]})),hi=Math.max.apply(0,pr.map(function(p){return p[1]}).concat(lo+100)),xx=function(v){return (v/dist*W).toFixed(1)},yy=function(z){return (76-(z-lo)/(hi-lo)*66).toFixed(1)},step=Math.max(1,Math.floor(pr.length/320)),sv='',ln='';
  for(i=step;i<pr.length;i+=step){var A=pr[i-step],B=pr[i],m=0;for(var q=i-step+1;q<=i;q++)m=Math.max(m,pr[q][2]);sv+='<path fill="'+(COL[m]||'#cfd8de')+'" d="M'+xx(A[0])+' 80V'+yy(A[1])+'L'+xx(B[0])+' '+yy(B[1])+'V80z"/>';ln+=xx(B[0])+','+yy(B[1])+' '}
  var warn=[];if(raide>1)warn.push(nf(Math.max(1,raide))+' m dépassent '+RT.ms+'° sur le relief à 2 m'+(hiv>1?', dont '+nf(hiv)+' m sur un chemin d’hiver balisé, exempté de la limite de pente':'')+' (en rose sur la carte).');
  if(O.filter(function(p){return p.g}).length>20)warn.push('Le tracé passe sur un glacier : les crevasses ne sont pas évaluées.');if(kn[4]/dist>.05)warn.push('Les sentiers d’été ne sont ni ouverts ni balisés l’hiver.');if(miss)warn.push('Une partie du tracé n’a pas pu être affinée à 2 m et reste à 10 m.');
  rtSay('Tracé le moins exposé sous tes limites','</p><div class="itf"><div><b>'+nf(dist/1000,1)+' km</b>distance</div><div><b>'+nf(up)+' m</b>montée</div><div><b>'+nf(dw)+' m</b>descente</div><div><b>'+Math.floor(tm/60)+' h '+String(tm%60).padStart(2,'0')+'</b>durée</div><div><b>'+nf(mx)+'°</b>pente max</div></div><svg class="itc" viewBox="0 0 '+W+' 80" preserveAspectRatio="none" role="img" aria-label="Profil de '+nf(lo)+' à '+nf(hi)+' m, coloré selon l’indice">'+sv+'<polyline points="'+ln+'" fill="none" stroke="#1746d1" stroke-width="1.6" vector-effect="non-scaling-stroke"/></svg><div class="itx"><span>'+nf(O[0].z)+' m</span><span>max '+nf(hi)+' m</span><span>'+nf(O[O.length-1].z)+' m</span></div><p>Indice '+sh.map(function(v,i){return v/dist>.004?NAM[i].toLowerCase()+' '+pc(v):''}).filter(Boolean).join(', ')+'. '+(pk?pk+' % sur un parcours connu : '+kn.map(function(v,i){return i&&v/dist>.005?RN[i]+' '+pc(v):''}).filter(Boolean).join(', ')+'.':'Hors parcours connus.')+'</p>'+warn.map(function(t){return '<p class="w">'+t+'</p>'}).join('')+'<p class="itz">Zones de protection de la faune : vérification…</p><p>Tracé théorique, non vérifié sur le terrain. Contrôle-le sur la carte et sur place, et renonce au moindre doute.</p><div class="itb"><button type="button" data-r="gpx">Exporter en GPX</button><button type="button" data-r="clr">Effacer</button></div><p>');
  RT.meta=RT.pts.map(function(p){return p.t}).filter(function(t,i,a){return !i||i===a.length-1}).join(' - ')+', '+dayT(d,{day:'2-digit',month:'2-digit'});faune(id);
  var x=RT.path.map(function(p){return p.X}),y=RT.path.map(function(p){return p.Y}),x0=Math.min.apply(0,x),x1=Math.max.apply(0,x),y0=Math.min.apply(0,y),y1=Math.max.apply(0,y),ta=Math.tan(FOV*Math.PI/360),e=E0+(x0+x1)/2,n=N1-(y0+y1)/2;fly({x:e-CX,z:CZ-n,y:hAt(e,n),az:0,ti:flat?0:.75,d:Math.max(1200,1.5*Math.max((y1-y0)/2/ta,(x1-x0)/2/(ta*Q.cam.aspect)))},900)}
/* zones de tranquillite et reserves de faune traversees : service officiel de l'OFEV sur geo.admin.ch */
function faune(id){var P=RT.path,k=Math.max(1,Math.ceil(P.length/70)),L=P.filter(function(p,i){return i%k===0||i===P.length-1}).map(function(p){return [Math.round(E0+p.X),Math.round(N1-p.Y)]});
  fetch('https://api3.geo.admin.ch/rest/services/ech/MapServer/identify?geometryType=esriGeometryPolyline&sr=2056&tolerance=0&returnGeometry=false&lang=fr&limit=50&layers=all:ch.bafu.wrz-wildruhezonen_portal,ch.bafu.wrz-jagdbanngebiete_select&geometry='+encodeURIComponent(JSON.stringify({paths:[L]}))).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(j){if(id!==RT.run)return;var q=el.querySelector('.itz'),z=(j.results||[]).map(function(r){var a=r.attributes||r.properties||{};return '<b>'+esc(a.wrz_name||a.jb_name||a.label||r.layerName||'Zone')+'</b>'+(a.schutzs_fr?', '+esc(a.schutzs_fr):'')+(a.best_fr?', '+esc(a.best_fr):'')+(a.schutzzeit?' ('+esc(a.schutzzeit)+')':'')});if(!q)return;q.className=z.length?'itz w':'itz';q.innerHTML=z.length?'Le tracé traverse une zone de protection de la faune : '+z.join(' ; ')+'. Vérifie les règles sur <a href="https://www.wildruhezonen.ch" target="_blank" rel="noopener">wildruhezonen.ch</a>.':'Aucune zone fédérale de protection de la faune trouvée sur le tracé. Vérifie les règles locales.'}).catch(function(){var q=el.querySelector('.itz');if(id===RT.run&&q)q.textContent='Zones de protection de la faune : non vérifiées, à contrôler sur wildruhezonen.ch.'})}
function wgs(E,N){var e=(E-26e5)/1e6,n=(N-12e5)/1e6;return [(16.9023892+3.238272*n-.270978*e*e-.002528*n*n-.0447*e*e*n-.014*n*n*n)*100/36,(2.6779094+4.728982*e+.791484*e*n+.1306*e*n*n-.0436*e*e*e)*100/36]}
function gpx(){var t='<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="Radar neige" xmlns="http://www.topografix.com/GPX/1/1">\n<trk><name>'+esc(RT.meta+', theorique a verifier')+'</name><trkseg>\n'+RT.path.filter(function(p,i,a){return i%3===0||i===a.length-1}).map(function(p){var g=wgs(E0+p.X,N1-p.Y);return '<trkpt lat="'+g[0].toFixed(6)+'" lon="'+g[1].toFixed(6)+'"><ele>'+p.z.toFixed(0)+'</ele></trkpt>'}).join('\n')+'\n</trkseg></trk></gpx>',nm='itineraire-'+I.day+'.gpx',f=new File([t],nm,{type:'application/gpx+xml'});
  var dl=function(){var a=document.createElement('a');a.href=URL.createObjectURL(f);a.download=nm;document.body.appendChild(a);a.click();a.remove();setTimeout(function(){URL.revokeObjectURL(a.href)},6e4)};
  if(opt.small&&navigator.canShare&&navigator.canShare({files:[f]}))navigator.share({files:[f],title:RT.meta}).catch(function(e){if(e.name!=='AbortError')dl()});else dl()}
function rtOpen(){var p=el.querySelector('.itp'),b=el.querySelector('.avz [data-a="rt"]');RT.on=p.hidden;p.hidden=!RT.on;b.setAttribute('aria-pressed',String(RT.on));var ok=false;try{ok=localStorage.getItem('rn-iti')==='1'}catch(e){}ok=ok||RT.ok;
  el.querySelector('.itk').hidden=ok;el.querySelector('.itg').hidden=!ok;if(RT.on&&!ok)RT.on=false;if(!p.hidden){Q.pk=null;Q.inf.hidden=true;fond().catch(function(){});rtUi();setTimeout(function(){p.scrollIntoView({block:'nearest',behavior:calm()?'auto':'smooth'})},30)}draw()}
function rtClick(a,b){var i=+b.getAttribute('data-i'),P=RT.pts;
  if(a==='ok'){RT.ok=1;try{localStorage.setItem('rn-iti','1')}catch(e){}RT.on=true;el.querySelector('.itk').hidden=true;el.querySelector('.itg').hidden=false;rtUi();return}
  if(a==='act'){RT.act=i;rtUi();return}if(a==='gpx'){gpx();return}
  if(a==='add'){if(P.length>=10||P[0]===null||P[P.length-1]===null)return;P.splice(P.length-1,0,null);RT.act=P.length-2;wipe();rtSay('','Touche la carte pour placer le point de passage.');rtUi();return}
  if(a==='pos'){if(!navigator.geolocation)return rtSay('Position indisponible','');rtSay('','Recherche de ta position…');navigator.geolocation.getCurrentPosition(function(g){var q=opt.lv95(g.coords.latitude,g.coords.longitude);rtSay('','');goTo(q[0],q[1],4000);setPt(q[0],q[1],'Ma position')},function(){rtSay('Position indisponible','Autorise la localisation, ou touche la carte.')},{enableHighAccuracy:true,timeout:15e3});return}
  if(a==='inv')P.reverse();else if(a==='up'){var t=P[i-1];P[i-1]=P[i];P[i]=t}else if(a==='rm')P.splice(i,1);else if(a==='clr'){RT.pts=[null,null];RT.act=0}
  if(b.hasAttribute('data-l'))RT.lim=+b.getAttribute('data-l');
  wipe();rtSay('','');RT.act=Math.min(RT.act,RT.pts.length-1);var z=RT.pts.indexOf(null);if(z>=0)RT.act=z;rtUi();draw();calc()}

/* ---------- interface ---------- */
var CSS='.avc{position:relative;display:flex;flex-direction:column;gap:10px;min-width:0}.avc .avr1{display:flex;gap:8px;flex-wrap:wrap}.avc .seg{max-width:none;flex:1 1 150px}.avc .avd{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}.avc .avd button{border:0;border-radius:12px;background:var(--chip);color:var(--ink);font:600 14px/1.25 var(--body);padding:7px 2px;min-height:48px;cursor:pointer}.avc .avd button[aria-pressed="true"]{background:var(--snow);color:var(--on-snow)}.avc .avd small{display:block;font:500 12px var(--body);opacity:.85}'
 +'.avm3{position:relative;height:min(62vh,620px);border-radius:14px;overflow:hidden;background:#cfdde6;touch-action:none}.avm3 canvas{display:block;width:100%;height:100%;touch-action:none;outline-offset:-3px}.avc.full{position:fixed;inset:0;z-index:40;background:var(--panel);padding:calc(env(safe-area-inset-top,0px) + 8px) 10px calc(env(safe-area-inset-bottom,0px) + 8px);border-radius:0;gap:8px}.avc.full .avm3{flex:1;height:auto}.avc.full .avw{font-size:12px}.avc.full h3,.avc.full .sub{display:none}'
 +'.avlb{position:absolute;inset:0;pointer-events:none;overflow:hidden}.avlb span{position:absolute;transform:translate(-50%,-130%);font:600 12px/1.2 var(--body);color:#14202b;background:rgba(255,255,255,.86);padding:2px 6px;border-radius:7px;white-space:nowrap}.avlb span.f{background:#14273b;color:#fff}.avlb i{position:absolute;width:14px;height:14px;margin:-7px;border-radius:50%;border:3px solid #14273b;background:#fff;box-sizing:border-box}'
 +'.avz{position:absolute;right:8px;top:8px;display:flex;flex-direction:column;gap:6px}.avz button{width:42px;height:42px;border:0;border-radius:12px;background:var(--panel);color:var(--ink);font:700 14px var(--body);box-shadow:0 1px 4px rgba(0,0,0,.25);cursor:pointer;display:grid;place-items:center;padding:0}.avz svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}'
 +'.avld{position:absolute;left:8px;bottom:8px;font:600 12px var(--body);background:var(--panel);color:var(--muted);border-radius:8px;padding:4px 9px}.avinf{position:absolute;left:8px;right:58px;top:8px;background:var(--panel);color:var(--ink);border-radius:12px;padding:10px 12px;font-size:14px;line-height:1.4;box-shadow:0 2px 10px rgba(0,0,0,.2)}.avinf p{margin:3px 0 0}.avh1{display:flex;justify-content:space-between;gap:8px}.avh1 button{border:0;background:none;color:var(--muted);font-size:22px;line-height:1;width:32px;height:28px;margin:-4px -8px 0 0;cursor:pointer}.sw{display:inline-block;width:13px;height:13px;border-radius:4px;margin-right:6px;vertical-align:-2px;box-shadow:inset 0 0 0 1px rgba(0,0,0,.25)}'
 +'.avlb em{position:absolute;transform:translate(-50%,-50%);font:700 13px/24px var(--body);width:24px;height:24px;border-radius:50%;background:#1746d1;color:#fff;text-align:center;box-shadow:0 0 0 2px #fff}.avz [aria-pressed="true"]{background:var(--snow);color:var(--on-snow)}.itp{display:flex;flex-direction:column;gap:8px;scroll-margin:90px}.avc.full .itp{max-height:38vh;overflow:auto}.itg,.itk,.itl{display:flex;flex-direction:column;gap:8px}.itk p,.itm p{margin:0;font-size:14.5px;line-height:1.45}.itr{display:flex;gap:6px}.itr button{border:0;border-radius:12px;background:var(--chip);color:var(--ink);font:500 15px var(--body);min-height:44px;cursor:pointer}.itr>button:first-child{flex:1;min-width:0;display:flex;align-items:center;gap:10px;padding:0 12px;text-align:left}.itr span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.itr b{flex:none;width:24px;height:24px;border-radius:50%;background:#1746d1;color:#fff;font-size:13px;line-height:24px;text-align:center}.itr.on>button:first-child{box-shadow:inset 0 0 0 2px var(--snow)}.itr .k{width:44px;color:var(--muted);font-size:18px}.itp .ith{font:500 13px var(--body);color:var(--muted)}.itp .seg{flex:none}.itm{display:flex;flex-direction:column;gap:6px}.itm p:empty{display:none}.itm .w{color:var(--warn)}.itf{display:grid;grid-template-columns:repeat(5,auto);justify-content:space-between;gap:4px 8px;font-size:12px;color:var(--muted)}.itf b{display:block;font-size:16px;color:var(--ink)}.itc{width:100%;height:80px;display:block}.itx{display:flex;justify-content:space-between;font-size:12px;color:var(--muted)}.avst{position:absolute;right:8px;bottom:8px;font:600 12px var(--body);background:var(--warn);color:var(--panel);border-radius:8px;padding:4px 9px}.avly{position:absolute;left:8px;right:8px;bottom:8px;max-height:calc(100% - 16px);overflow:auto;box-sizing:border-box;background:var(--panel);color:var(--ink);border-radius:14px;padding:12px;box-shadow:0 4px 24px rgba(0,0,0,.35);touch-action:pan-y;display:flex;flex-direction:column;gap:6px}.avly[hidden],.avc [hidden]{display:none!important}.avly span{font:500 13px var(--body);color:var(--muted);margin-top:4px}.avly .seg{flex:none}.avly .seg button{font-size:14px;padding:0 4px}.avsc{display:flex;flex-direction:column;gap:6px}.itb{display:flex;flex-wrap:wrap;gap:6px}.itb button{border:0;border-radius:999px;background:var(--chip);color:var(--ink);font:600 14px var(--body);min-height:40px;padding:0 14px;cursor:pointer}.itb button[aria-pressed="true"]{background:var(--snow);color:var(--on-snow)}.avlg{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;border-radius:8px;overflow:hidden;font:600 11.5px/1.15 var(--body);text-align:center}.avlg span{padding:6px 2px}.avw{margin:0;font-size:13.5px;line-height:1.4;color:var(--ink)}.avw b{color:var(--warn)}.avc .avs{position:relative}.avc .avs input{width:100%;box-sizing:border-box;font:16px var(--body);min-height:44px;border-radius:12px;border:1px solid var(--line2);background:var(--panel);color:var(--ink);padding:0 12px}.avs ul{position:absolute;left:0;right:0;top:48px;z-index:5;margin:0;padding:4px;list-style:none;background:var(--panel);border-radius:12px;box-shadow:0 6px 24px rgba(0,0,0,.25)}.avs li button{width:100%;text-align:left;border:0;background:none;color:var(--ink);font:15px var(--body);padding:10px;cursor:pointer;border-radius:8px}.avs li button:active{background:var(--raise)}.avold{margin:0;padding:9px 12px;border-radius:12px;background:var(--d4);color:#fff;font-weight:600;font-size:14.5px}';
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
function recalc(){if(RT.pts.indexOf(null)<0){wipe();calc()}}
function recolor(){ND.forEach(function(n){n.er=0});ui();draw();if(Q.pk)info()}
var ICO={rt:'<svg viewBox="0 0 24 24"><circle cx="5.5" cy="18.5" r="2.5"/><circle cx="18.5" cy="5.5" r="2.5"/><path d="M8 18.5h7.500a3.250 3.250 0 0 0 0-6.500h-7a3.250 3.250 0 0 1 0-6.500H16"/></svg>',ly:'<svg viewBox="0 0 24 24"><path d="M12 3.5l9 4.8-9 4.8-9-4.8zM3.5 12.5l8.5 4.5 8.5-4.5M3.5 16.5L12 21l8.5-4.5"/></svg>',full:'<svg viewBox="0 0 24 24"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>',plus:'<svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg>',moins:'<svg viewBox="0 0 24 24"><path d="M5 12h14"/></svg>',nord:'<svg viewBox="0 0 24 24"><path d="M12 3l5 17-5-4-5 4z"/></svg>',ch:'<svg viewBox="0 0 24 24"><path d="M3 15l4-8 5 2 5-3 4 7-3 5-6-2-5 2z"/></svg>'};
function build(){el=document.createElement('section');el.className='card avc';el.setAttribute('aria-label','Carte 3D de ski de randonnée');
  el.innerHTML='<p class="avw"><b>Risque : indice expérimental</b>, jamais vérifié par un nivologue. Il ne remplace ni le <a href="https://www.slf.ch/fr/bulletin-davalanches-et-situation-nivologique/" target="_blank" rel="noopener">bulletin du SLF</a>, ni l’évaluation sur place.</p><p class="avold" hidden></p><div class="avd" role="group" aria-label="Jour"></div>'
    +'<div class="avs"><input type="search" placeholder="Aller à un sommet, un col, un village" aria-label="Chercher un lieu" autocomplete="off"><ul hidden></ul></div>'
    +'<div class="avm3"><div class="avlb"></div><div class="avinf" aria-live="polite" hidden></div><div class="avz"><button type="button" data-a="ly" aria-label="Cartes et filtres" aria-expanded="false">'+ICO.ly+'</button><button type="button" data-a="rt" aria-label="Itinéraire" aria-pressed="false">'+ICO.rt+'</button><button type="button" data-a="full" aria-label="Plein écran">'+ICO.full+'</button><button type="button" data-a="in" aria-label="Zoomer">'+ICO.plus+'</button><button type="button" data-a="out" aria-label="Dézoomer">'+ICO.moins+'</button><button type="button" data-a="3d" aria-label="Passer en vue de dessus">2D</button><button type="button" data-a="n" aria-label="Remettre le nord en haut">'+ICO.nord+'</button><button type="button" data-a="ch" aria-label="Toute la Suisse">'+ICO.ch+'</button></div><div class="avst" hidden></div><div class="avld">Chargement…</div><div class="avly" hidden><div class="avh1"><b>Cartes et filtres</b><button type="button" data-a="ly" aria-label="Fermer">×</button></div>'
    +'<span>Fond</span><div class="seg" role="group" aria-label="Fond de carte"><button type="button" data-b="hiver">Hiver</button><button type="button" data-b="topo">Été</button><button type="button" data-b="photo">Photo</button></div>'
    +'<span>Couleurs</span><div class="seg" role="group" aria-label="Couleurs"><button type="button" data-m="r">Avalanche</button><button type="button" data-m="p">Pentes</button><button type="button" data-m="n">Aucune</button></div>'
    +'<div class="avsc"><span>Scénario de neige et de vent</span><div class="seg" role="group" aria-label="Scénario de neige et de vent"><button type="button" data-s="l">Bas</button><button type="button" data-s="c">Central</button><button type="button" data-s="h">Haut</button></div></div>'
    +'<span>Afficher aussi</span><div class="itb"><button type="button" data-o="ski">Itinéraires à ski</button><button type="button" data-o="raq">Raquettes</button><button type="button" data-o="zon">Zones de protection de la faune</button></div></div></div>'
    +'<div class="itp" hidden><div class="itk"><b>Avant ton premier itinéraire</b><p>Le tracé cherche le passage le moins exposé selon un <b>indice expérimental</b>. Aucun nivologue ne l’a vérifié et il n’a pas été comparé à de vraies avalanches.</p><p>Il ne voit pas les couches fragiles locales, les corniches, les crevasses, les petites barres rocheuses ni les fermetures. Une pente à 2 m près ne rend pas le risque plus sûr.</p><p>Il ne remplace ni le bulletin du SLF, ni ta formation, ni l’évaluation sur place. Tu restes seul responsable de ta décision.</p><div class="itb"><button type="button" data-r="ok" aria-pressed="true">J’ai compris</button></div></div>'
    +'<div class="itg" hidden><div class="itl"></div><div class="itb"><button type="button" data-r="pos">Ma position</button><button type="button" data-r="add">Point de passage</button><button type="button" data-r="inv">Inverser</button></div><span class="ith">Indice accepté au plus</span><div class="seg" role="group" aria-label="Indice accepté au plus"><button type="button" data-r="lim" data-l="0.18">Bas</button><button type="button" data-r="lim" data-l="0.5">Modéré</button><button type="button" data-r="lim" data-l="1.2">Marqué</button></div><div class="itm" aria-live="polite"></div></div></div><div class="avlg" aria-label="Légende"></div>'
    +'<p class="sub">Une zone sans couleur a un indice très bas, elle n’est pas sans danger. En zone de protection de la faune, l’accès peut être interdit ou limité aux itinéraires : voir <a href="https://www.wildruhezonen.ch" target="_blank" rel="noopener">wildruhezonen.ch</a>. Bulletin et neige : SLF. Prévisions : MétéoSuisse. Forêt : ESA WorldCover. Chemins d’hiver : SuisseMobile, OFROU. Relief à 2 m (indice de risque à 10 m). Cartes, relief et itinéraires : © swisstopo. Zones de faune : OFEV.</p>';
  if(!document.getElementById('avcss')){var s=document.createElement('style');s.id='avcss';s.textContent=CSS;document.head.appendChild(s)}
  el.addEventListener('click',function(e){var b=e.target.closest('button');if(!b)return;var a=b.getAttribute('data-a');
    if(b.hasAttribute('data-d')){st.d=+b.getAttribute('data-d');recolor();recalc()}else if(b.hasAttribute('data-s')){st.s=b.getAttribute('data-s');recolor();recalc()}else if(b.hasAttribute('data-m')){st.m=b.getAttribute('data-m');recolor()}else if(b.hasAttribute('data-b')){st.b=b.getAttribute('data-b');recolor()}
    else if(b.hasAttribute('data-o')){var k=b.getAttribute('data-o');st.o[k]=st.o[k]?0:1;recolor()}
    else if(b.hasAttribute('data-r'))rtClick(b.getAttribute('data-r'),b);else if(a==='rt')rtOpen();
    else if(a==='ly'){var y=el.querySelector('.avly');y.hidden=!y.hidden;el.querySelector('.avz [data-a="ly"]').setAttribute('aria-expanded',String(!y.hidden))}
    else if(b.hasAttribute('data-e')){var E=+b.getAttribute('data-e'),N=+b.getAttribute('data-n'),t=b.getAttribute('data-t');q.value=t;ul.hidden=true;q.blur();goTo(E,N);if(RT.on){q.value='';setPt(E,N,t)}else pick(E,N,t)}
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
  state:function(){return {rt:RT,z2:Z2.size,nodes:ND.size,busy:busy,wait:wait.length,C:C,st:st,vis:Array.from(ND.values()).filter(function(n){return n.m&&n.m.visible}).map(function(n){return n.k})}},pick:pick,go:goTo,redraw:draw,route:function(L){RT.pts=L.map(function(p){return {e:p[0],n:p[1],t:'Point sur la carte'}});rtUi();calc()}}
})();
