// Radar neige - risque à 10 m et itinéraire, exécutés dans le téléphone (worker). Reprise de model.js du prototype du Valais :
// formules, seuils et coûts inchangés, seule la grille est étendue à la Suisse. Même calcul que avalanche.py.
let NX=39,NY=25,HX=1825,HY=1153,RW=3648,RH=2304;
const CX=[0,10,20,30,45,60,80,100,130,170],CY=[1,1.7,2.3,2.7,3.1,3.5,3.9,4.1,4.4,4.7];
const interp=(x,X,Y)=>{if(x<=X[0])return Y[0];const n=X.length;for(let i=1;i<n;i++)if(x<=X[i])return Y[i-1]+(Y[i]-Y[i-1])*(x-X[i-1])/(X[i]-X[i-1]);return Y[n-1]};
const clamp=(v,a,b)=>v<a?a:v>b?b:v;
// noeuds météo tous les 9,6 km (NX x NY) : poids bilinéaires au point (x,y) en mailles de 10 m
function wts(x,y,o){const fx=clamp(x/960,0,NX-1.001),fy=clamp(y/960,0,NY-1.001),a=fx|0,b=fy|0,u=fx-a,v=fy-b;o[0]=b*NX+a;o[1]=(1-u)*(1-v);o[2]=(1-u)*v;o[3]=u*(1-v);o[4]=u*v}
const flat=(M,s,k,d)=>{const T=new Float32Array(NX*NY*7);M.nodes.forEach((n,i)=>T.set(n[s][k][d],i*7));return T};
// champ météo (cm) en fonction de l'altitude ; pas = mailles de 10 m par cellule
function field(M,z,w,h,x0,y0,step,s,k,d){const T=flat(M,s,k,d),r=new Float32Array(w*h),o=[0,0,0,0,0];
 for(let j=0;j<h;j++)for(let i=0;i<w;i++){const q=j*w+i;wts(x0+(i+.5)*step,y0+(j+.5)*step,o);const f=clamp((z[q]-500)/500,0,5.999),a=f|0,t=f-a,n=o[0]*7+a,g=p=>T[p]*(1-t)+T[p+1]*t;r[q]=g(n)*o[1]+g(n+7)*o[3]+g(n+7*NX)*o[2]+g(n+7*NX+7)*o[4]}return r}
function snow0(HS,w,h,x0,y0,step){const r=new Float32Array(w*h);for(let j=0;j<h;j++)for(let i=0;i<w;i++){const x=clamp((x0+(i+.5)*step)/20,0,HX-1.01),y=clamp((y0+(j+.5)*step)/20,0,HY-1.01),a=x|0,b=y|0,u=x-a,v=y-b,o=b*HX+a;r[j*w+i]=2*((HS[o]*(1-u)+HS[o+1]*u)*(1-v)+(HS[o+HX]*(1-u)+HS[o+HX+1]*u)*v)}return r}
function gauss(a,w,h,s){const R=Math.floor(3*s+.5),k=[];let t=0;for(let i=-R;i<=R;i++){k.push(Math.exp(-i*i/(2*s*s)));t+=k[i+R]}for(let i=0;i<k.length;i++)k[i]/=t;const b=new Float32Array(w*h),c=new Float32Array(w*h);
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){let v=0;if(x>=R&&x<w-R)for(let i=-R,q=y*w+x;i<=R;i++)v+=k[i+R]*a[q+i];else for(let i=-R;i<=R;i++)v+=k[i+R]*a[y*w+clamp(x+i,0,w-1)];b[y*w+x]=v}
 for(let y=0;y<h;y++)for(let i=-R;i<=R;i++){const q=clamp(y+i,0,h-1)*w,p=y*w,kk=k[i+R];for(let x=0;x<w;x++)c[p+x]+=kk*b[q+x]}return c}
// pente (degrés) et exposition (0 = nord, sens horaire)
function relief(z,w,h){const D=180/Math.PI,n=w*h,zs=gauss(z,w,h,.7),sl=new Float32Array(n),as=new Float32Array(n);
  for(let j=0;j<h;j++)for(let i=0;i<w;i++){const q=j*w+i,a=Math.max(i-1,0),b=Math.min(i+1,w-1),c=Math.max(j-1,0),d=Math.min(j+1,h-1),gx=(zs[j*w+b]-zs[j*w+a])/(10*(b-a)),gy=(zs[d*w+i]-zs[c*w+i])/(10*(d-c));sl[q]=Math.atan(Math.hypot(gx,gy))*D;as[q]=(Math.atan2(-gx,gy)*D+360)%360}return[sl,as]}
const regs=(reg,z,w,h,x0,y0)=>{const r=new Uint8Array(w*h);for(let j=0;j<h;j++)for(let i=0;i<w;i++)r[j*w+i]=z[j*w+i]<0?0:reg[clamp((y0+j)/10|0,0,RH-1)*RW+clamp((x0+i)/10|0,0,RW-1)];return r};
class Win{constructor(M,HS,reg,z,lc,w,h,x0,y0){Object.assign(this,{M,z,lc,w,h,x0,y0});const n=w*h,D=180/Math.PI;
  this.r=regs(reg,z,w,h,x0,y0);const[sl,as]=relief(z,w,h),g3=gauss(z,w,h,3),g9=gauss(z,w,h,9);this.sl=sl;let S=new Float32Array(n);
  for(let q=0;q<n;q++)S[q]=lc[q]==2?0:interp(sl[q],[25,30,35,38,42,50,60],[0,.35,.9,1,.95,.5,.1])*clamp(1-(g3[q]-g9[q])/12,.8,1.2)*(lc[q]==1?.25:1);
  this.asp=as;S=gauss(S,w,h,1.5);for(let q=0;q<n;q++)S[q]=clamp(S[q],0,1);this.S=S;this.hs=snow0(HS,w,h,x0,y0,1);
  // abri au vent (Sx), 8 directions
  this.SX=[];for(let t=0;t<8;t++){const dx=Math.sin(t*Math.PI/4),dy=-Math.cos(t*Math.PI/4),m=new Float32Array(n).fill(-9);for(const k of[3,6,10,15,22,30]){const ox=Math.floor(dx*k+.5),oy=Math.floor(dy*k+.5);for(let j=0;j<h;j++){const yy=clamp(j+oy,0,h-1)*w;for(let i=0;i<w;i++){const v=(z[yy+clamp(i+ox,0,w-1)]-z[j*w+i])/(k*10);if(v>m[j*w+i])m[j*w+i]=v}}}for(let q=0;q<n;q++)m[q]=clamp(Math.atan(m[q])*D/25,-1,1);this.SX.push(m)}
  // zone et altitude visées par le bulletin
  const G=M.reg,core=this.core=new Float32Array(n);this.D0=new Float32Array(n);this.F1=new Float32Array(n);
  for(let q=0;q<n;q++){const g=G[this.r[q]-1];if(!g)continue;const s=as[q]/45,k=(s|0)%8,f=s-Math.floor(s);let c=0;for(const p of g.p)c=Math.max(c,(p[1][k]*(1-f)+p[1][(k+1)%8]*f)*clamp((z[q]-p[0]+100)/200,0,1));core[q]=c;const b0=Math.max(1,g.d0-1),b1=Math.max(1,g.d1-1);this.D0[q]=b0+c*(g.d0-b0);this.F1[q]=Math.max(this.D0[q],b1+c*(g.d1-b1))}
  // ordre de propagation : du plus haut au plus bas
  const cnt=new Uint32Array(25002),key=q=>24999-clamp(z[q]*5|0,0,24999);for(let q=0;q<n;q++)cnt[key(q)+1]++;for(let i=1;i<cnt.length;i++)cnt[i]+=cnt[i-1];this.order=new Uint32Array(n);for(let q=0;q<n;q++)this.order[cnt[key(q)]++]=q}
 shelter(get){const{w,h,x0,y0,SX}=this,W=new Float32Array(NX*NY*8);this.M.nodes.forEach((n,i)=>W.set(get(n),i*8));const r=new Float32Array(w*h),o=[0,0,0,0,0];for(let j=0;j<h;j++)for(let i=0;i<w;i++){const q=j*w+i;wts(x0+i+.5,y0+j+.5,o);const p=o[0]*8;let v=0;for(let t=0;t<8;t++)v+=SX[t][q]*(W[p+t]*o[1]+W[p+8+t]*o[3]+W[p+8*NX+t]*o[2]+W[p+8*NX+8+t]*o[4]);r[q]=v}return r}
 fld(s,k,d){return field(this.M,this.z,this.w,this.h,this.x0,this.y0,1,s,k,d)}
 depth(s,d){const a=this.fld(s,'h',d),f=.99**(d+this.M.hd);for(let q=0;q<a.length;q++)a[q]=Math.max(0,this.hs[q]*f+a[q]);return a}
 risk(s,d){const{w,h,z,S,M,r,core}=this,n=w*h,dep=this.depth(s,d),R=new Float32Array(n),G=M.reg,ta=[0,...G.map(g=>Math.tan(interp(g.dg[s][d],[2,3,4],[28,26,23])*Math.PI/180))];
  const sx=d?this.shelter(x=>x[s].w[d]):this.shelter(x=>x.o),HN=d?this.fld(s,'q',d):null,o=[0,0,0,0,0];
  for(let q=0;q<n;q++){const g=G[r[q]-1];if(!g||S[q]<.001)continue;let D;if(!d)D=this.D0[q]+.3*core[q]*clamp(sx[q],0,1);else{wts(this.x0+q%w+.5,this.y0+(q/w|0)+.5,o);const T=i=>M.nodes[i][s].t[d],t=T(o[0])*o[1]+T(o[0]+1)*o[3]+T(o[0]+NX)*o[2]+T(o[0]+NX+1)*o[4];D=clamp(Math.max(interp(HN[q]*(1+.5*t*sx[q]),CX,CY)+g.off,this.F1[q]),1,4.7)}R[q]=S[q]*clamp((dep[q]-15)/25,0,1)*4**(D-3)}
  const H=new Float32Array(n).fill(-1),I=new Float32Array(n),g8=new Float64Array(8),off=[-w-1,-w,-w+1,-1,1,w-1,w,w+1],len=[14.142,10,14.142,10,10,14.142,10,14.142];
  for(let e=0;e<n;e++){const k=this.order[e],v0=R[k];if(v0>.02&&v0>=I[k]){I[k]=v0;if(H[k]<0)H[k]=0}if(H[k]<0||I[k]<.02)continue;const x=k%w,y=k/w|0;if(!x||!y||x==w-1||y==h-1)continue;let m=0;for(let j=0;j<8;j++){const g=(z[k]-z[k+off[j]])/len[j];g8[j]=g;if(g>m)m=g}if(m<=0)continue;for(let j=0;j<8;j++){const g=g8[j];if(g<=0)continue;const q=k+off[j],hh=Math.min(H[k]+z[k]-z[q]-len[j]*ta[r[k]],200);if(hh<0)continue;const v=I[k]*(g/m)**.35*.995;if(v>I[q])I[q]=v;if(hh>H[q])H[q]=hh}}
  for(let q=0;q<n;q++)R[q]=Math.max(R[q],.6*I[q]*clamp(H[q]/20,0,1));return R}
 // terrain seul : 1 = atteignable, 2 = départ possible, 3 = départ fréquent
 zones(){const{w,h,z,S,r}=this,n=w*h,H=new Float32Array(n).fill(-1),o=new Uint8Array(n),off=[-w-1,-w,-w+1,-1,1,w-1,w,w+1],len=[14.142,10,14.142,10,10,14.142,10,14.142],ta=Math.tan(25*Math.PI/180);for(let q=0;q<n;q++)if(r[q]&&S[q]>.3){H[q]=0;o[q]=S[q]>.72?3:2}
  for(let e=0;e<n;e++){const k=this.order[e];if(H[k]<0)continue;const x=k%w,y=k/w|0;if(!x||!y||x==w-1||y==h-1)continue;let m=0;for(let j=0;j<8;j++)m=Math.max(m,(z[k]-z[k+off[j]])/len[j]);if(m<=0)continue;for(let j=0;j<8;j++){const q=k+off[j],g=(z[k]-z[q])/len[j];if(g<m*.45)continue;const hh=Math.min(H[k]+z[k]-z[q]-len[j]*ta,200);if(hh>H[q])H[q]=hh}}
  for(let q=0;q<n;q++)if(!o[q]&&H[q]>0)o[q]=1;return o}}
const enc=v=>Math.round(clamp((Math.log2(Math.max(v,2**-6))+6)*8,0,80)),LUT=Array.from({length:81},(_,i)=>2**(i/8-6));
// plus court chemin (A*) ; k = cellule, nb = voisins, ok(k), cost(k,q,longueur), step = maille en m
function astar(w,h,step,a,b,ok,cost){const NB=[[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1],[2,1],[2,-1],[-2,1],[-2,-1],[1,2],[1,-2],[-1,2],[-1,-2]].map(([x,y])=>({x,y,o:y*w+x,l:step*Math.hypot(x,y),m:Math.abs(x)+Math.abs(y)==3?[Math.trunc(x/2)+Math.trunc(y/2)*w,x-Math.trunc(x/2)+(y-Math.trunc(y/2))*w]:null}));
 const g=new Float32Array(w*h).fill(1e9),from=new Uint8Array(w*h).fill(255),done=new Uint8Array(w*h),hk=[],hv=[],u0=b%w,v0=b/w|0,he=k=>step*Math.hypot(k%w-u0,(k/w|0)-v0);
 const push=(k,v)=>{let i=hk.length;hk.push(k);hv.push(v);while(i){const p=(i-1)>>1;if(hv[p]<=v)break;hk[i]=hk[p];hv[i]=hv[p];i=p}hk[i]=k;hv[i]=v};
 const pop=()=>{const r=hk[0],k=hk.pop(),v=hv.pop(),n=hk.length;if(n){let i=0;for(;;){let c=2*i+1;if(c>=n)break;if(c+1<n&&hv[c+1]<hv[c])c++;if(hv[c]>=v)break;hk[i]=hk[c];hv[i]=hv[c];i=c}hk[i]=k;hv[i]=v}return r};
 g[a]=0;push(a,he(a));while(hk.length){const k=pop();if(done[k])continue;done[k]=1;if(k==b){const p=[b];for(let q=b;q!=a;){q-=NB[from[q]].o;p.push(q)}return p.reverse()}
  const x=k%w,y=k/w|0;for(let i=0;i<16;i++){const n=NB[i],u=x+n.x,v=y+n.y;if(u<1||v<1||u>w-2||v>h-2)continue;const q=k+n.o;if(done[q]||!ok(q)||n.m&&!(ok(k+n.m[0])&&ok(k+n.m[1])))continue;const c=g[k]+cost(k,q,n.l);if(c<g[q]){g[q]=c;from[q]=i;push(q,c+he(q))}}}return null}
const climb=(dz,l)=>(dz>0?9*dz:-2*dz)+Math.max(0,Math.abs(dz)-.25*l)*(dz>0?22:6);
function snap(k,w,h,ok){if(ok(k))return k;let b=-1,bd=1e9;const x=k%w,y=k/w|0;for(let j=-15;j<=15;j++)for(let i=-15;i<=15;i++){const u=x+i,v=y+j,q=v*w+u,d=i*i+j*j;if(u>0&&v>0&&u<w-1&&v<h-1&&d<bd&&d<=225&&ok(q)){b=q;bd=d}}return b}
// surcoût par mètre selon le parcours suivi : hors parcours, ski, raquettes, chemin d'hiver, sentier d'été.
// Il s'ajoute au terme de risque sans le remplacer, et la limite d'indice et de pente (ok) passe toujours avant.
const SUP=[4,0,0,.3,1];
// itinéraire à 10 m. Z en 0,2 m, SL en demi-degrés, R indice codé, F : 1 = terrain évalué hors lac
// un tronçon par paire de points successifs ; chacun respecte les mêmes limites
function route(m){const L=[];for(let i=1;i<m.pts.length;i++)L.push({...leg({...m,a:m.pts[i-1],b:m.pts[i]}),i});const bad=L.filter(l=>!l.p);if(bad.length)return{bad};const p=[],c=[],e=[];for(const l of L){const o=p.length?1:0;for(let i=o;i<l.p.length;i++){p.push(l.p[i]);c.push(l.c[i])}e.push(p.length-1)}return{p,c,e}}
function leg({w,h,Z,SL,R,F,K,a,b,ms,lim}){let pr=1;const cost=(k,q,l)=>l*(1+(K&&pr?SUP[K[q]]:0)+14*LUT[R[q]]+(w3(q)?0:Math.max(0,SL[q]/2-25)*.08))+climb((Z[q]-Z[k])/5,l),w3=k=>K&&K[k]==3,ok=k=>F[k]&&(SL[k]<2*ms||w3(k))&&LUT[R[k]]<lim,a1=snap(a,w,h,ok),b1=snap(b,w,h,ok);
 const p=a1>=0&&b1>=0?astar(w,h,10,a1,b1,ok,cost):null;if(p)return{p,c:p.map(k=>K?K[k]:0)};if(a1<0||b1<0)return{end:a1<0?1:2};
 pr=0;const q=astar(w,h,10,a1,b1,k=>F[k]&&(SL[k]<100||w3(k)),cost);if(!q)return{};const bad=q.filter(k=>!ok(k)),ov=bad.some(k=>LUT[R[k]]>=lim),m=bad.reduce((s,k)=>(ov?R[k]>R[s]:SL[k]>SL[s])?k:s,bad[0]??q[0]);return{sl:ov?0:SL[m]/2,bad:bad.length*11,r:LUT[R[m]],z:Z[m]/5}}
// tracé affiné sur le relief à 2 m, dans un ruban autour du tracé à 10 m : mêmes coûts et mêmes limites, l'indice reste celui de la maille
// de 10 m, seule la pente (lissée, mesurée sur 6 m environ) et le dénivelé viennent du relief à 2 m
function slope2(Z,w,h){const z=new Float32Array(w*h);for(let i=0;i<z.length;i++)z[i]=Z[i]/5;const g=gauss(z,w,h,1),o=new Uint8Array(w*h);for(let j=0;j<h;j++)for(let i=0;i<w;i++){const a=Math.max(i-1,0),b=Math.min(i+1,w-1),c=Math.max(j-1,0),d=Math.min(j+1,h-1);o[j*w+i]=Math.round(2*180/Math.PI*Math.atan(Math.hypot((g[j*w+b]-g[j*w+a])/(2*(b-a)),(g[d*w+i]-g[c*w+i])/(2*(d-c)))))}return o}
function fine({w,h,Z,R,F,K,a,b,ms,lim}){const SL=slope2(Z,w,h),w3=k=>K[k]==3,ok=k=>F[k]&&(SL[k]<2*ms||w3(k))&&LUT[R[k]]<lim,cost=(k,q,l)=>l*(1+SUP[K[q]]+14*LUT[R[q]]+(w3(q)?0:Math.max(0,SL[q]/2-25)*.08))+climb((Z[q]-Z[k])/5,l);
 const b1=snap(b,w,h,ok),p=b1<0?null:astar(w,h,2,a,b1,ok,cost);return{p,SL}}
if(typeof document=='undefined'&&typeof self!='undefined'){let M,HS,reg;const P=150,crop=(a,w)=>{const W=w-2*P,r=new a.constructor(W*W);for(let j=0;j<W;j++)r.set(a.subarray((j+P)*w+P,(j+P)*w+P+W),j*W);return r};
 const val=(z,w,h,x0,y0,step,f)=>{const a=field(M,z,w,h,x0,y0,step,f.s,f.k,f.d);if(f.k=='h'){const b=snow0(HS,w,h,x0,y0,step),p=.99**(f.d+M.hd);for(let q=0;q<a.length;q++)a[q]=Math.max(0,b[q]*p+a[q])}return Uint16Array.from(a,v=>Math.round(v*10))};
 self.onmessage=({data:m})=>{try{
 if(m.t=='init')({M,HS,reg}=m);
 else if(m.t=='coarse'){const{w,h,Z,SL,R,F,K}=m;const p=[];let bl=0;for(let i=1;i<m.pts.length&&!bl;i++){const q=m.pts[i-1]==m.pts[i]?[m.pts[i]]:astar(w,h,100,m.pts[i-1],m.pts[i],k=>F[k],(k,q,l)=>l*(1+SUP[K[q]]+14*LUT[R[q]]+Math.max(0,SL[q]/2-22)*.3)+climb((Z[q]-Z[k])/5,l));if(q)for(const k of q)p.push(k);else bl=i}self.postMessage({t:'coarse',id:m.id,p:bl?null:p,bl})}
 else if(m.t=='fin')self.postMessage({t:'fin',id:m.id,...fine(m)});
 else if(m.t=='route')self.postMessage({t:'route',id:m.id,...route(m)});
 else if(m.t=='tile'){const{z,w,x0,y0}=m,o={t:'tile',key:m.key,R:{}};let W=null;if(m.ds.length||m.zn)W=new Win(M,HS,reg,z,m.lc,w,w,x0,y0);
  if(m.st){const[sl,as]=W?[W.sl,W.asp]:relief(z,w,w);o.sl=Uint8Array.from(crop(sl,w),v=>Math.round(v*2));o.as=Uint8Array.from(crop(as,w),v=>Math.round(v/45)%8);o.r=crop(W?W.r:regs(reg,z,w,w,x0,y0),w)}
  for(const[s,d]of m.ds)o.R[d+s]=Uint8Array.from(crop(W.risk(s,d),w),enc);
  if(m.zn)o.zn=crop(W.zones(),w);if(m.f){const c=crop(z,w);o.v=val(c,w-2*P,w-2*P,x0+P,y0+P,1,m.f);o.vk=m.vk}self.postMessage(o)}
 }catch(e){self.postMessage({t:'err',of:m.t,key:m.key,id:m.id,e:String(e)})}}}
if(typeof module!='undefined')module.exports={grille:(a,b,c,d,e,f)=>{NX=a;NY=b;HX=c;HY=d;RW=e;RH=f},Win,field,snow0,enc,route,astar,fine};
