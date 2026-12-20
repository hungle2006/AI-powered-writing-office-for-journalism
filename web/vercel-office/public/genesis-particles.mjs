import {lumenTexture,LUMEN_SAMPLES,lumenFrame,lumenScroll} from './start-lumen.mjs?v=lumen-5';
import {loadPortrait,portraitRig,PORTRAIT_NEUTRAL,PORTRAIT_ROWS,PORTRAIT_FRAMES} from './start-portrait.mjs';
// AI Genesis Unified Field — continuous hand/core influence and braided energy connections.
const MAX_PARTICLES=2359296, SOURCE_W=1672,SOURCE_H=941,SOURCE_ASPECT=SOURCE_W/SOURCE_H;
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const smooth=(a,b,x)=>{let t=clamp((x-a)/(b-a),0,1);return t*t*(3-2*t)};
function rand32(seed=0x4fc237a9){let s=seed>>>0;return()=>{s^=s<<13;s^=s>>>17;s^=s<<5;return(s>>>0)/4294967296}}
function createSampler(bytes){
 let count=Math.floor(bytes.length/12),s=0;
 const prob=new Float32Array(count),alias=new Uint32Array(count),scaled=new Float64Array(count),small=[],large=[];
 for(let i=0;i<count;i++)s+=bytes[i*12+9];
 for(let i=0;i<count;i++){scaled[i]=bytes[i*12+9]*count/s;(scaled[i]<1?small:large).push(i);}
 while(small.length&&large.length){let lo=small.pop(),hi=large.pop();prob[lo]=scaled[lo];alias[lo]=hi;scaled[hi]+=scaled[lo]-1;(scaled[hi]<1?small:large).push(hi);}
 while(small.length){let i=small.pop();prob[i]=1;alias[i]=i;}
 while(large.length){let i=large.pop();prob[i]=1;alias[i]=i;}
 return {bytes,count,prob,alias};
}
// Each curved link starts on a luminous hand filament, passes naturally through a fingertip,
// and terminates at the same AI nucleus. Stream coordinates in original concept pixels.
const paths=[
 {pts:[[477,620,.10],[608,581,.12],[756,542,.13],[805,485,.14],[837,410,.10],[834,331,.05]],width:7.6,pink:.88},
 {pts:[[416,473,.11],[499,374,.14],[540,324,.15],[599,301,.11],[708,322,.10],[834,331,.05]],width:5.5,pink:.67},
 {pts:[[1268,541,-.04],[1182,478,-.02],[1118,390,.06],[1068,369,.09],[970,385,.10],[834,331,.05]],width:6.7,pink:.82},
 {pts:[[1291,357,-.04],[1180,290,.015],[1107,264,.045],[1050,240,.055],[952,267,.10],[834,331,.05]],width:5.7,pink:.70}
];
function cat(a,b,c,d,t){let t2=t*t,t3=t2*t;return .5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t2+(-a+3*b-3*c+d)*t3)}
function pathPoint(path,t){let pts=path.pts,m=pts.length-1,v=t*m,i=Math.min(m-1,Math.floor(v)),q=v-i,a=pts[Math.max(0,i-1)],b=pts[i],c=pts[i+1],d=pts[Math.min(m,i+2)];return [cat(a[0],b[0],c[0],d[0],q),cat(a[1],b[1],c[1],d[1],q),cat(a[2],b[2],c[2],d[2],q)];}
function streamPoint(rng,phase){
 let idx=Math.floor(rng()*paths.length),path=paths[idx],t=rng();
 let p=pathPoint(path,t),p2=pathPoint(path,Math.min(t+.001,1)),p1=pathPoint(path,Math.max(0,t-.001));
 let dx=p2[0]-p1[0],dy=p2[1]-p1[1],l=Math.hypot(dx,dy)||1;
 let angle=rng()*Math.PI*2,braid=Math.sin(t*31+phase)*3.8,spread=path.width*1.45*Math.sin(Math.PI*t)+3.0;
 let off=(rng()-.5)*spread+braid,along=(rng()-.5)*spread*.45;
 let x=p[0]+(-dy/l)*off+dx/l*along,y=p[1]+(dx/l)*off+dy/l*along;
 let z=p[2]+Math.sin(angle)*.016*(.3+.7*Math.sin(Math.PI*t));
 // 128..255 stores stream progress; the shader bends the link without severing its endpoints.
 let mix=path.pink*(.45+.55*rng()),rgb=[255,Math.round(188-126*mix),Math.round(242-19*mix)];
 return [((x+.5)/SOURCE_W*2-1)*SOURCE_ASPECT,1-(y+.5)/SOURCE_H*2,z,...rgb,128+Math.round(t*127),idx>=2?255:0];
}
function cloud(sampler,n,seed=0x4fc237a9){
 const {bytes,count,prob,alias}=sampler,rng=rand32(seed),buffer=new ArrayBuffer(n*20),fv=new Float32Array(buffer),bv=new Uint8Array(buffer);
 for(let i=0;i<n;i++){
  let o=i*5,k=i*20;
  // 2.5% of particles create the unified filaments. Interleave so every quality tier retains them.
  if(i%40===0){let a=streamPoint(rng,(i%11)*.61);fv[o]=a[0];fv[o+1]=a[1];fv[o+2]=a[2];bv[k+12]=a[3];bv[k+13]=a[4];bv[k+14]=a[5];bv[k+15]=a[6];bv[k+16]=255;bv[k+17]=a[7];continue;}
  let r=rng()*count,idx=r|0;if(r-idx>prob[idx])idx=alias[idx];let b=idx*12;
  let sx=bytes[b]+bytes[b+1]*256,sy=bytes[b+2]+bytes[b+3]*256;
  let code=bytes[b+8],weight=code/127,lum=Math.max(bytes[b+4],bytes[b+5],bytes[b+6])/255;
  let spread=.92+(1-lum)*.45;
  let x=((sx+.5+(rng()-.5)*spread)/SOURCE_W*2-1)*SOURCE_ASPECT;
  let y=1-(sy+.5+(rng()-.5)*spread)/SOURCE_H*2;
  // The hand depth stays continuous. Core depth fades into the same surface, never jumps by role.
  let base=bytes[b+7]/255*.60-.25;
  let radius=Math.hypot(x+.02,y-.28),ball=Math.sqrt(Math.max(0,.57*.57-radius*radius));
  let z=base+(rng()-.5)*(.024+.075*(1-lum));
  let coreZ=ball*(.32+.11*Math.sin(x*11+y*7))+(rng()-.5)*.045;
  z=z*(1-weight)+coreZ*weight;
  fv[o]=x;fv[o+1]=y;fv[o+2]=z;
  let gain=Math.pow(Math.max(.004,lum),.25)/Math.max(.004,lum);
  bv[k+12]=clamp(Math.round(bytes[b+4]*gain),0,255);bv[k+13]=clamp(Math.round(bytes[b+5]*gain),0,255);bv[k+14]=clamp(Math.round(bytes[b+6]*gain),0,255);bv[k+15]=code;bv[k+16]=bytes[b+10];bv[k+17]=bytes[b+11];
 }
 // Only actual nucleus samples may become EVA. The hand, bridging filaments
 // and procedural silk/orbits never receive a portrait index. The 16-bit
 // index fits the two padding bytes already present in each 20-byte point.
 markEvaParticles(buffer);
 return buffer;
}

export function markEvaParticles(buffer){
 const bytes=new Uint8Array(buffer),view=new DataView(buffer);let ordinal=0;
 for(let i=0;i<bytes.length/20;i++){
  const k=i*20,decor=i%71===17||i%113===31||i%167===43;
  if(!decor&&bytes[k+15]<128&&bytes[k+16]>=224){
   view.setUint16(k+18,1+ordinal%65535,true);ordinal++;
  }else view.setUint16(k+18,0,true);
 }
 return ordinal;
}

// The opening forearms travel beyond the source artwork. Frame those
// trajectories, not the image rectangle, and give EVA its own square fit.
export function genesisFraming(aspect,intro){
 const assembled=smooth(7.8,9.4,intro);
 const handWidth=2.78-.84*assembled,handHeight=1.34-.22*assembled;
 const portraitWidth=.78,portraitHeight=.96;
 return {handFit:.96*Math.min(aspect/handWidth,1/handHeight),
         handCenterY:-.08*(1-assembled),
         portraitFit:.86*Math.min(aspect/portraitWidth,1/portraitHeight)};
}

export const GENESIS_EVA_EXIT_MS=2800;
export function exitPreludeMs(intro){return intro>=9.4?0:Math.round(350+550*(1-clamp(intro/9.4,0,1)));}

const VERT=`#version 300 es
precision highp float;
precision highp int;
layout(location=0) in vec3 aPos;
layout(location=1) in vec4 aData;
layout(location=2) in vec2 aIntro;
layout(location=3) in float aEva;
uniform vec2 uViewport,uRot;
uniform vec3 uFraming;
uniform vec4 uTrail[4],uStageBox,uBustBox;
uniform vec2 uGaze;
uniform sampler2D uLumenTexture;
uniform int uLumenCount;
uniform sampler2D uPortraitAtlas,uPortraitRows;
uniform float uPortraitTime,uPortraitReady;
uniform vec3 uFaceRig;
uniform float uTime,uDpr,uDensity,uIntensity,uPulse,uExposure,uIntro,uExit,uFocus,uCount,uDescent;
uniform sampler2D uNoaTexture;
uniform int uNoaCount;
out vec3 vColor;
out float vAlpha;
out float vGlow;
uint hash(uint x){x^=x>>16;x*=0x7feb352du;x^=x>>15;x*=0x846ca68bu;x^=x>>16;return x;}
float random(uint x){return float(hash(x)&0xffffffu)/16777215.;}
mat3 rx(float a){float c=cos(a),s=sin(a);return mat3(1.,0.,0.,0.,c,s,0.,-s,c);}
mat3 ry(float a){float c=cos(a),s=sin(a);return mat3(c,0.,-s,0.,1.,0.,s,0.,c);}
float ease5(float a,float b,float v){float t=clamp((v-a)/(b-a),0.,1.);return t*t*t*(t*(t*6.-15.)+10.);}
mat2 rot2(float a){float c=cos(a),s=sin(a);return mat2(c,s,-s,c);}
vec3 handPose(vec3 p,float side,float approach,float release){
 float dir=side*2.-1.;
 vec2 wrist=mix(vec2(-1.02,-.45),vec2(1.13,-.46),side);
 vec2 palm=mix(vec2(-.60,-.27),vec2(.87,.01),side);
 vec2 axis=normalize(palm-wrist);
 vec2 rel=p.xy-wrist;
 float along=dot(rel,axis),across=dot(rel,vec2(-axis.y,axis.x));
 // Two continuously weighted flex regions. The wrist leads the palm, then
 // fingers follow with an individually staggered curl, not a rigid body.
 float swing=sin(3.14159265*approach)*(1.-release);
 float open=sin(3.14159265*release);
 float bend=dir*(.29*swing-.13*open);
 vec2 pos=wrist+rot2(bend*smoothstep(-.08,.72,along))*rel;
 float fingerWeight=smoothstep(.38,.92,along);
 float fingerAngle=dir*(.12*swing*(.70+.30*sin(across*13.+approach*4.))-.12*open*(.8+.2*cos(across*11.)));
 pos=palm+rot2(fingerAngle*fingerWeight)*(pos-palm);
 pos+=axis*.034*(swing+.55*open)*fingerWeight*sin(across*12.+approach*3.5);
 vec2 start=vec2(dir*.77,-.19),touch=vec2(-dir*.278,-dir*.216);
 vec2 shift=mix(start,touch,approach)*(1.-release);
 shift.y+=.11*sin(approach*3.14159265)*(1.-release);
 float turn=dir*(.11*(1.-approach)*(1.-release)+.065*open);
 pos=wrist+rot2(turn)*(pos-wrist)+shift;
 return vec3(pos,p.z+.035*swing*fingerWeight-.025*open*fingerWeight);
}
vec3 handAssembly(vec3 target,float side,float seed,float r2,float r3,float along){
 float dir=side*2.-1.;
 float delay=.06+.73*along+.43*r2+.12*side;
 float form=ease5(delay,delay+1.65+.50*r3,uIntro);
 // Two broad, wispy streams enter from the outer edges and wind into the wrist,
 // then continue up the fingers. Every pixel of the silhouette is made of moving points.
 float swirl=6.2831853*r3;
 float width=.045+.095*sin(3.14159265*r2);
 vec2 source=vec2(dir*(1.02+.83*r2),-.47+.44*sin(r2*2.95)+.12*(r2-.5));
 source+=width*sqrt(seed)*vec2(cos(swirl+uIntro*.7),sin(swirl+uIntro*.7));
 source.y+=.035*sin(13.*r2+swirl*2.+uIntro*1.5);
 vec2 wave=vec2(-dir*.17*sin(swirl+form*3.3),.26*cos(swirl+form*2.9));
 vec2 xy=mix(source,target.xy,form)+wave*sin(3.14159265*form)*(1.-.4*form);
 return vec3(xy,mix((r3-.5)*.28,target.z,form));
}
// Thin, irregular filaments curl along the forearm and cradle the fingertips.
// Both strands follow the same hand deformation, with no detached geometry.
vec2 bezier(vec2 a,vec2 b,vec2 c,vec2 d,float t){
 float m=1.-t;return a*m*m*m+3.*b*m*m*t+3.*c*m*t*t+d*t*t*t;
}
vec3 silkPoint(float side,float path,float t,float a,float s){
 vec2 A,B,C,D;
 if(side<.5){
  if(path<.5){A=vec2(-1.83,-.82);B=vec2(-1.35,-.33);C=vec2(-.55,-.90);D=vec2(.09,-.23);}
  else{A=vec2(-1.70,-.54);B=vec2(-1.45,-.09);C=vec2(-.88,.52);D=vec2(-.45,.35);}
 }else{
  if(path<.5){A=vec2(1.83,-.82);B=vec2(1.35,-.18);C=vec2(.61,-.69);D=vec2(.61,.23);}
  else{A=vec2(1.75,-.55);B=vec2(1.52,-.28);C=vec2(1.25,.80);D=vec2(.61,.65);}
 }
 float envelope=sin(3.14159265*t);
 vec2 q=bezier(A,B,C,D,t);
 vec2 ahead=bezier(A,B,C,D,min(1.,t+.003));
 vec2 back=bezier(A,B,C,D,max(0.,t-.003));
 vec2 tangent=normalize(ahead-back+vec2(.000001,0.));
 vec2 normal=vec2(-tangent.y,tangent.x);
 float phase=t*17.-uTime*1.55+path*4.;
 q+=normal*envelope*(.062*sin(phase)+(.016+.036*envelope)*sin(a)*(s+.2));
 q+=tangent*.013*cos(a)*s;
 return vec3(q,.09*sin(phase+a*.17)*envelope);
}
vec3 haloOrbit(float lane,float k,float a,float s,vec2 nucleus){
 // The arc length, tilt and radius vary continuously. Overlapping partial
 // orbits look like a nebula rather than solid, perfectly circular rings.
 float angle=k*6.2831853+lane*2.08+uTime*(.39+.09*lane);
 float radius=.51+.10*sin(angle*2.0+lane*1.8)+.035*sin(angle*5.+lane*2.);
 radius+=.042*s*sin(a);
 vec2 q=vec2(radius*cos(angle),radius*sin(angle)*(.55+.07*lane));
 q=rot2(.62+lane*1.47+sin(uTime*.25+lane)*.11)*q;
 return vec3(nucleus+q,.20*sin(angle+lane)*sin(.9+lane*.5)+s*.04*cos(a));
}

// A 3D metallic point surface, sampled once and addressed by the original
// Genesis particle ID. Both the position and normal follow the head/neck rig.
struct Bust {vec2 clip;vec3 color;float alpha;float size;};
Bust sculptPoint(uint ident,float seed) {
 int index=int(ident%uint(max(1,uLumenCount)))*2;
 vec4 a=texelFetch(uLumenTexture,ivec2(index%256,index/256),0);
 vec4 b=texelFetch(uLumenTexture,ivec2((index+1)%256,(index+1)/256),0);
 vec3 n=normalize(b.xyz+vec3(.00001));
 vec3 p=a.xyz+n*(random(ident+8183u)-.5)*.005;
 // Neck and shoulders stay weighted close to their neutral position.
 float weight=mix(.035,1.,smoothstep(-.32,.16,p.y));
 mat3 gaze=rx(uGaze.y*weight)*ry(uGaze.x*weight);
 p=gaze*(p-vec3(0.,.15,0.))+vec3(0.,.15,0.);n=normalize(gaze*n);
 float d=1./(1.-.20*p.z);
 vec2 q=uBustBox.xy+p.xy*d*uBustBox.zw*.87;
 float face=smoothstep(-.15,.48,n.z);
 float rim=pow(1.-clamp(abs(n.z),0.,1.),2.4);
 vec3 refl=reflect(vec3(0.,0.,-1.),n);
 float blue=pow(max(0.,dot(refl,normalize(vec3(-.56,.29,.78)))),12.);
 float pink=pow(max(0.,dot(refl,normalize(vec3(.50,-.22,.84)))),20.);
 float shine=pow(max(0.,dot(refl,normalize(vec3(-.30,.73,.61)))),66.);
 float bounce=pow(max(0.,dot(refl,normalize(vec3(.88,.38,.28)))),18.);
 // Broad rectangular studio reflections over eye, bridge, cheek and lips.

 float irisGlow=exp(-pow((a.x+.13)/.14,2.)-pow((a.y-.59)/.09,2.));
 float bridgeGlow=exp(-pow((a.x+.016)/.075,2.)-pow((a.y-.43)/.19,2.));
 float lipGlow=exp(-pow(a.x/.095,2.)-pow((a.y-.252)/.022,2.));
 float eyeSlit=exp(-pow((abs(a.x)-.148)/.074,2.)-pow((a.y-.575-.018*(abs(a.x)-.15)/.10)/.012,2.))*face;
 float mouthSeam=exp(-pow(a.x/.108,2.)-pow((a.y-.268)/.008,2.))*face;
 float nostril=exp(-pow((abs(a.x)-.049)/.028,2.)-pow((a.y-.365)/.013,2.))*face;
 float cheekGlow=exp(-pow((a.x+.20)/.13,2.)-pow((a.y-.44)/.16,2.));
 float faceGlow=(irisGlow*.90+bridgeGlow*.63+lipGlow*.70+cheekGlow*.25)*face;
 float collar=exp(-pow((a.y+.35+.17*abs(a.x))/.055,2.))*exp(-pow((abs(a.x)-.34)/.40,2.))*face;
 float flow=.5+.5*sin(p.y*14.+p.x*8.-uTime*.50);
 vec3 base=vec3(.22,.30,.63)*(.55+.45*face);
 vec3 color=base+vec3(.10,.62,1.)*(blue*1.05+faceGlow*.85+collar*.29)
   +vec3(1.,.19,.59)*(pink*.94+irisGlow*face*.65+lipGlow*face*.65)
   +vec3(.67,.72,1.)*(rim*.22+bounce*.52)+vec3(1.,.95,1.)*(shine*1.3+bridgeGlow*face*.29);
 color=mix(color,vec3(.88,.96,1.),clamp(shine*.9,0.,1.));
 color*=1.-clamp(.83*eyeSlit+.83*mouthSeam+.79*nostril,0.,.86);
 float lit=(.24+.69*face+.11*rim+.54*blue+.35*pink+.66*shine+.40*faceGlow)*(n.z<-.12?.045:1.)*(.35+.65*abs(n.z));
 // Normalize coverage independently of the selected tier. Dense samples
 // preserve eyelid and lip contours without washing the bust into a blob.
 float px=max(0.65,uBustBox.w*uViewport.y/2./uDpr/210.);
 float size=(1.30+.70*seed)*uDpr*clamp(sqrt(px),.84,1.45);
 float alpha=clamp(lit*(.58+.06*flow)*196608./uCount,.003,.94);
 return Bust(q,clamp(color,0.,1.),alpha,size);
}
// The reference supplies the genuine silhouette and moving studio reflections.
// Use the same stable particle identifier in every frame and interpolate
// area-quantile coordinates rather than cross-fading two independent images.
vec3 portraitUV(int pose,vec2 rnd){
 float row=rnd.y*512.-.5;
 int a=clamp(int(floor(row)),0,511),b=min(a+1,511);
 vec4 bounds=mix(texelFetch(uPortraitRows,ivec2(a,pose),0),
                 texelFetch(uPortraitRows,ivec2(b,pose),0),clamp(row-float(a),0.,1.));
 return vec3(mix(bounds.x,bounds.y,rnd.x),bounds.z,0.);
}
vec4 portraitPixel(int pose,vec2 uv){
 vec2 tile=vec2(float(pose%4),float(pose/4));
 return texture(uPortraitAtlas,(tile+clamp(uv,vec2(.00131),vec2(.99869)))/4.);
}
Bust bustPoint(uint ident,float seed){
 if(uPortraitReady<.5)return sculptPoint(ident,seed);
 float frame=clamp(uPortraitTime,0.,1.)*15.;
 int a=int(floor(frame)),b=min(15,a+1);float t=fract(frame);
 vec2 rnd=vec2(random(ident+13337u),random(ident+65717u));
 vec2 uvA=portraitUV(a,rnd).xy,uvB=portraitUV(b,rnd).xy;
 vec4 ca=portraitPixel(a,uvA),cb=portraitPixel(b,uvB);
 vec4 tex=mix(ca,cb,t);
 vec2 uv=mix(uvA,uvB,t);
 float q=clamp((uv.x-uFaceRig.x)/uFaceRig.z,-1.,1.);
 float z=.135*sqrt(max(0.,1.-q*q)),v=uv.y-uFaceRig.y;
 float weight=1.-smoothstep(.40,.59,uv.y),sp=sin(uGaze.y);
 uv.x=uFaceRig.x+(uv.x-uFaceRig.x)*(1.+sp*v*.55*weight);
 uv.y+=weight*(v*(cos(uGaze.y)-1.)+z*sp);
 vec2 p=vec2(uv.x*2.-1.,1.-2.*uv.y);
 // A subtle subpixel drift gives the image air while preserving the source anatomy.
 p+=vec2(sin(seed*89.+uTime*.45),cos(seed*127.+uTime*.52))*.0018;
 vec2 pos=uBustBox.xy+p*uBustBox.zw;
 float hi=max(tex.r,max(tex.g,tex.b));
 vec3 color=clamp((tex.rgb+vec3(.025,.035,.10))*(.92+.55*(1.-hi)),0.,1.);
 float scale=uBustBox.w*uViewport.y/2.;
 float size=clamp((.92+.72*seed)*uDpr,1.,2.6);
 // Constant local coverage at every adaptive tier; fewer points remain distinct.
 float coverage=clamp(scale*scale*1.55/max(uCount,1.),.018,1.6);
 float alpha=clamp(coverage*(.86+.28*seed),.018,.95)*tex.a;
 return Bust(pos,color,alpha,size);
}
vec2 evaClip(float seed,out float light) {
 if(aEva<=0.||uNoaCount<=0){light=0.;return vec2(0.,.06);}
 int index=int(mod(aEva-1.,float(uNoaCount)));
 vec4 portrait=texelFetch(uNoaTexture,ivec2(index%256,index/256),0);
 float ar=uViewport.x/uViewport.y,fit=uFraming.z;
 light=portrait.a;
 vec2 p=(portrait.rg*255.-128.)/118.+.003*vec2(cos(seed*6.2831853),sin(seed*6.2831853));
 return p*vec2(fit/ar,fit)+vec2(0.,.06);
}
void main(){
 float code=floor(aData.w*255.+.5),seed=random(uint(gl_VertexID)+7u);
 if(uDescent>=.999&&uLumenCount>0){
  Bust b=bustPoint(uint(gl_VertexID),seed);
  float m=ease5(.20,.86,uExit),light=0.;
  vec2 e=evaClip(seed,light);
  bool corePoint=aEva>0.&&uNoaCount>0;
  float arc=sin(3.14159265*m);
  vec2 target=corePoint?e:vec2(b.clip.x*.60,.06);
  gl_Position=vec4(mix(b.clip,target,m)+vec2(.10*sin(seed*91.),.05)*arc,0.,1.);
  vColor=mix(b.color,vec3(1.,.77,.91),m);
  vAlpha=corePoint?mix(b.alpha,(.20+.38*light)*196608./uCount,m):b.alpha*(1.-ease5(.08,.72,uExit));
  vGlow=seed>.997?1.:.28;gl_PointSize=clamp(mix(b.size,1.55*uDpr,m),1.,5.);return;
 }
 float stream=step(127.5,code),progress=clamp((code-128.)/127.,0.,1.);
 float core=mix(clamp(code/127.,0.,1.),smoothstep(.36,1.,progress),stream);
 vec3 p=aPos;vec2 center=vec2(-.02,.28),d=p.xy-center;float r=length(d);
 float breathe=sin(uTime*.84)*.008;
 // The same deformation field is evaluated for every particle. The continuously
 // varying weight blends hand movement into the core; no discrete role branches.
 float grip=.012*sin(uTime*.85)+.014*uPulse;
 // Smooth signed grip: no sign(x) discontinuity at x=0. The denominator
 // bounds the derivative of horizontal displacement to prevent a central seam.
 float softSide=p.x*inversesqrt(p.x*p.x+.18*.18);
 float softDistance=sqrt(p.x*p.x+.045*.045);
 vec3 handShift=vec3(-softSide*grip*exp(-softDistance),.005*sin(uTime*.80+p.x*2.3),0.);
 float phase=sin(uTime*.51+r*7.+aPos.z*3.2);
 float angle=.025*sin(uTime*.34)+.024*phase+.014*uPulse;
 mat2 rot=mat2(cos(angle),sin(angle),-sin(angle),cos(angle));
 vec2 spun=center+rot*d*(1.+breathe+.022*uPulse*exp(-r*2.));
 vec3 coreShift=vec3(spun-p.xy,.018*sin(uTime*1.2+r*13.+seed*6.283));
 float live=ease5(8.35,9.4,uIntro);
 p+=mix(handShift,coreShift,core)*live;
 // The two hands, energy channels, and core share the pointer force and camera.
 // Flow along each filament has zero lateral displacement at the hand and core endpoints.
 float travel=sin(uTime*2.8-progress*21.+seed*1.1);
 float envelope=sin(3.14159265*progress);
 p.xy+=stream*envelope*vec2(.004*sin(progress*30.-uTime*2.),.003*travel);
 float flow=pow(.5+.5*sin(aPos.x*10.+aPos.y*9.-uTime*3.4),7.);
 p.z+=.0035*sin(seed*385.+uTime*1.7)*live;
 // Each particle begins in a flowing swarm, assembles the hand silhouette,
 // then follows a continuous wrist/finger deformation. The core is assembled
 // independently by particles released from BOTH touching fingertips.
 float coreGroup=aIntro.x,side=aIntro.y,opacity=1.;
 if(uIntro<9.4){
   float r2=random(uint(gl_VertexID)+4967u),r3=random(uint(gl_VertexID)+83219u);
   float approachL=ease5(.52,4.85,uIntro),approachR=ease5(.76,4.85,uIntro);
   float release=ease5(5.15,9.05,uIntro);
   vec3 hand=mix(handPose(p,0.,approachL,release),handPose(p,1.,approachR,release),side);
   vec2 wrist=mix(vec2(-1.02,-.45),vec2(1.13,-.46),side);
   float along=clamp(length(p.xy-wrist)/1.3,0.,1.);
   hand=handAssembly(hand,side,seed,r2,r3,along);
   float delay=.06+.73*along+.43*r2+.12*side;
   float form=ease5(delay,delay+1.65+.50*r3,uIntro);
   float handFade=ease5(0.,.70,uIntro)*mix(.17,1.,form);
   // The actual tips in the artwork are calibrated to meet at t=4.85.
   // Core particles depart from alternate fingertips in a staggered sequence.
   float emitter=mix(step(.5,r2),side,stream),dir=emitter*2.-1.;
   vec2 contact=vec2(.30,.015),nucleus=vec2(-.02,.28);
   vec2 tip=mix(vec2(.022,-.201),vec2(.578,.231),emitter);
   vec3 feed=handPose(vec3(tip,0.),emitter,mix(approachL,approachR,emitter),release);
   float radius=length(p.xy-nucleus);
   float ignite=1.-step(.075,seed);
   float onset=mix(4.85+.88*r3+.59*clamp(radius/.65,0.,1.),4.85+.14*r3,ignite);
   float travelTime=mix(1.6+.75*seed,1.37+.23*r3,ignite);
   float transit=ease5(onset,onset+travelTime,uIntro);
   float launch=ease5(onset-.12,onset+.28,uIntro);
   float settle=ease5(.10,1.,transit);
   float spin=dir*(1.-transit)*(1.2+1.95*seed);
   vec2 offset=rot2(spin)*(p.xy-nucleus)*settle;
   vec2 flowCenter=mix(feed.xy,nucleus,ease5(0.,.72,transit));
   // Helical trajectories travel away from fingers and populate the nucleus
   // and its shell in radial order: no independently scaled whole sphere.
   vec2 bow=vec2(dir*.14,.24)*sin(3.14159265*transit)*(r3-.27);
   vec3 orb=vec3(flowCenter+offset+bow,p.z*settle+.15*sin(3.14159265*transit)*sin(r2*6.2831853));
   float coreFade=launch*mix(.10,1.,ease5(.12,.90,transit));
   float uncertain=4.*coreGroup*(1.-coreGroup);
   if(stream>.5){
     float tether=ease5(.12,1.,progress);
     float startAt=4.78+progress*1.25;
     float sf=ease5(startAt,startAt+.65,uIntro);
     // Render each filament from the hand outward and join it to the assembling core.
     p=mix(hand,orb,tether);
     opacity=sf*mix(.45,1.,ease5(7.1,9.1,uIntro));
   }else{
     p=mix(hand,orb,coreGroup);
     opacity=mix(handFade,coreFade,coreGroup);
     opacity*=mix(1.-smoothstep(0.,.15,uncertain),1.,ease5(7.25,9.4,uIntro));
   }
 }
 // Reserve a small fraction of the existing particle budget for the airy
 // layer. Each is a real moving point, not a texture or extra solid shape.
 uint ident=uint(gl_VertexID);
 float magic=0.,auraAlpha=1.,glow=0.;
 vec3 spectral=vec3(.76,.45,1.);
 bool silk=(ident%71u==17u),orbit=(ident%113u==31u)&&!silk,charge=(ident%167u==43u)&&!silk&&!orbit;
 bool mist=(seed>.953&&stream<.5&&!silk&&!orbit&&!charge);
 if(silk){
  float rs=random(ident+1729u),rt=random(ident+7163u),ra=random(ident+31873u);
  float hside=step(.5,rs),path=step(.5,ra),phase=6.2831853*random(ident+921u);
  float k=fract(rt+.053*uTime);
  vec3 strand=silkPoint(hside,path,k,phase,seed);
  if(uIntro<9.4){
   float approach=mix(ease5(.52,4.85,uIntro),ease5(.76,4.85,uIntro),hside);
   strand=handPose(strand,hside,approach,ease5(5.15,9.05,uIntro));
   strand=handAssembly(strand,hside,seed,rt,ra,clamp(k,0.,1.));
  }
  float tail=pow(sin(3.14159265*k),1.7);
  float pulse=.30+.70*pow(.5+.5*sin(k*18.-uTime*3.2+path*3.),2.);
  p=strand;magic=1.;glow=.72;
  opacity=ease5(.3,2.4,uIntro)*tail*(.34+.66*pulse);
  auraAlpha=.64+.28*pulse;
  spectral=mix(vec3(.52,.35,1.),vec3(1.,.24,.72),.5+.5*sin(k*6.+path*3.-uTime*.9));
 }else if(orbit){
  float k=random(ident+5161u),a=6.2831853*random(ident+65111u);
  float lane=floor(random(ident+419u)*3.);
  vec2 n=vec2(-.02,.28);
  vec3 orb=haloOrbit(lane,k,a,seed,n);
  float onset=4.90+.7*k+.22*lane;
  float f=ease5(onset,onset+2.5,uIntro);
  float spin=(1.-f)*(2.2+lane*.9);
  vec2 feed=vec2(.30,.015);
  p=vec3(mix(feed,n,ease5(0.,.78,f))+rot2(spin)*(orb.xy-n)*ease5(.12,1.,f),orb.z*f);
  float segment=pow(.5+.5*sin(k*12.566+lane*2.3+uTime*.7),1.7);
  opacity=ease5(onset,onset+.6,uIntro)*(.35+.65*segment)*mix(.20,1.,f);
  magic=1.;glow=.90;auraAlpha=.62;
  spectral=mix(vec3(.53,.32,1.),vec3(1.,.55,.90),.5+.5*sin(k*6.283+uTime*1.1+lane));
 }else if(charge){
  // A few sparks feel the space between the fingertips before contact.
  // After the touch, these same points join the outer core atmosphere.
  float k=random(ident+1619u),phase=random(ident+433u)*6.2831853;
  float hside=step(.5,random(ident+771u)),dir=hside*2.-1.;
  float release=ease5(5.15,9.05,uIntro);
  vec3 L=handPose(vec3(.022,-.201,0.),0.,ease5(.52,4.85,uIntro),release);
  vec3 R=handPose(vec3(.578,.231,0.),1.,ease5(.76,4.85,uIntro),release);
  vec3 from=mix(L,R,hside),toward=mix(R,L,hside);
  float reach=.49*k;
  vec3 arc=mix(from,toward,reach);
  float gap=length(L.xy-R.xy),amp=.035+.07*min(gap,1.);
  arc.xy+=vec2(dir*.07*sin(phase+uTime*1.3),amp*cos(phase+k*10.-uTime*2.2))*sin(3.14159265*k);
  arc.z+=.075*sin(phase)*sin(3.14159265*k);
  vec3 cloud=haloOrbit(1.,k,phase,seed,vec2(-.02,.28));
  float form=ease5(4.85,7.60,uIntro);
  p=mix(arc,cloud,form);
  float beat=pow(.5+.5*sin(k*11.-uTime*4.+phase*.35),3.);
  opacity=ease5(2.75,4.05,uIntro)*mix(.24+.76*beat,.42+.58*beat,form)*sin(3.14159265*k);
  magic=1.;glow=.95;auraAlpha=.68;
  spectral=mix(vec3(.55,.46,1.),vec3(1.,.55,.91),beat);
 }else if(mist){
  // Sparse particles peel away from the silhouette in low-amplitude
  // vortices. The remaining 95% retain the original anatomical contours.
  float a=6.2831853*random(ident+2713u);
  float drift=.022+.145*pow(random(ident+641u),2.);
  float farSpark=step(.84,random(ident+7321u));
  drift+=farSpark*.14*random(ident+311u);
  float swirl=a+uTime*(.44+.24*seed)+p.x*2.2+p.y*1.5;
  p.xy+=drift*vec2(cos(swirl),sin(swirl))*(.44+.56*ease5(.7,3.,uIntro));
  p.z+=.08*sin(swirl*.9);
  magic=.72;glow=.70;auraAlpha=.28+.44*pow(.5+.5*sin(uTime*1.7+a*2.),2.);
  spectral=mix(vec3(.47,.36,.95),vec3(1.,.35,.78),.5+.5*sin(a+p.x*2.-uTime*.55));
 }
 // Phase 1: the hands ungrip, curl slightly and withdraw along their own
 // forearms. The ball stays in place until withdrawal is nearly complete.
 // Phase 2: nucleus particles alone move into the existing EVA portrait.
 float noaBlend=0.,portraitLight=0.;
 vec2 portraitPosition=vec2(0.);
 if(uExit>0.){
   float withdraw=ease5(0.,.38,uExit);
   float morph=ease5(.38,.84,uExit);
   float handSide=silk?step(.5,random(ident+1729u)):side;
   float dir=handSide*2.-1.;
   float belongsCore=(aEva>0.||orbit||charge)?1.:0.;
   if(stream>.5)belongsCore=smoothstep(.40,.90,progress);
   if(silk)belongsCore=0.;
   if(aEva>0.&&uNoaCount>0){
    int index=int(mod(aEva-1.,float(uNoaCount)));
    vec4 portrait=texelFetch(uNoaTexture,ivec2(index%256,index/256),0);
    vec2 target=(portrait.rg*255.-128.)/118.;
    // A slight, deterministic depth variation keeps repeated sample points airy.
    target+=.003*vec2(cos(seed*6.2831853),sin(seed*6.2831853));
    float curl=dir*(1.25+seed*1.25)*sin(3.14159265*morph);
    vec3 origin=p;
    origin.xy=center+rot2(curl)*(p.xy-center);
    vec3 arc=vec3(-dir*.13,.14,.10*sin(seed*6.2831853))*sin(3.14159265*morph);
    p=origin+arc;
    portraitPosition=target;
    opacity=mix(opacity,.96,morph);
    noaBlend=morph;portraitLight=portrait.a;
   }else{
    // Hand/arm geometry bends back through the wrist as it slides off screen.
    vec2 wrist=mix(vec2(-1.02,-.45),vec2(1.13,-.46),handSide);
    vec2 back=wrist+rot2(dir*.24*withdraw)*(p.xy-wrist)
      +vec2(dir*(1.05*withdraw+.25*withdraw*withdraw),-.38*withdraw);
    back.y+=.10*sin(3.14159265*withdraw);
    // Non-portrait core sparks spiral inward and dissolve during the same morph.
    vec2 inward=center+rot2(dir*1.8*morph)*(p.xy-center)*(1.-.82*morph);
    p.xy=mix(back,inward,belongsCore);
    p.z+=.06*withdraw*(1.-belongsCore);
    opacity*=mix(1.-ease5(.12,.38,uExit),1.-ease5(.42,.85,uExit),belongsCore);
    if(stream>.5)opacity*=1.-ease5(.04,.35,uExit);
   }
 }
 mat3 camera=ry(uRot.x*(1.-noaBlend))*rx(uRot.y*(1.-noaBlend));
 vec3 v=camera*p;
 float ar=(uStageBox.z/uStageBox.w)*uViewport.x/uViewport.y;
 float fit=uFraming.x;
 float persp=1.+min(1.,length(uRot)*3.)*v.z*.11;
 vec2 clip=(v.xy-vec2(0.,uFraming.y))*vec2(fit/ar,fit)*persp;
 vec2 screen=clip,displacement=vec2(0.);
 for(int i=0;i<4;i++){
  vec2 q=(screen-uTrail[i].xy)*vec2(ar,1.);
  float fall=exp(-dot(q,q)*28.);
  // Continuous spatial force; no random per-object jump.
  float raw=uTrail[i].z*fall*uIntensity*(.92+.08*seed);
  float force=1.25*(1.-exp(-raw*.85));
  vec2 direction=q/(length(q)+.16),tan=vec2(-direction.y,direction.x);
  displacement+=(direction*.045+tan*.050)*force/vec2(ar,1.);
 }
 float moveLength=length(displacement*vec2(ar,1.));
 clip+=displacement*min(1.,.060/(moveLength+.00001))*live*(1.-ease5(0.,.18,uExit));
 // Ease between screen-space fits: a wide hand scene cannot enlarge
 // or shift the portrait at the instant the nucleus changes shape.
 vec2 portraitClip=portraitPosition*vec2(uFraming.z/(uViewport.x/uViewport.y),uFraming.z)+vec2(0.,.06);
 vec2 globalClip=uStageBox.xy+clip*uStageBox.zw;
 float descent=0.,morphLight=0.;Bust bust;
 if(uDescent>0.&&uLumenCount>0){
  bust=bustPoint(uint(gl_VertexID),seed);
  float delay=.025+.245*random(ident+9281u),arrival=.65+.335*random(ident+2147u);
  descent=ease5(delay,arrival,uDescent);
  float arc=4.*descent*(1.-descent);
  // Braided downward streams keep each particle on a continuous trajectory.
  // Staggered arrivals reveal facial features while the last strands still descend.
  vec2 nucleus=uStageBox.xy+vec2(-.02,.28-uFraming.y)*vec2(fit/ar,fit)*uStageBox.zw;
  vec2 control=mix(nucleus,uBustBox.xy,.48)+vec2(.09*sin(seed*29.),.04*cos(seed*23.));
  vec2 direct=mix(globalClip,bust.clip,descent);
  globalClip=mix(direct,control,.45*arc)+vec2(.055*sin(seed*31.+descent*5.),-.035)*arc;
  morphLight=arc;
 }
 gl_Position=vec4(mix(globalClip,portraitClip,noaBlend),0.,1.);
 float flicker=.88+.12*sin(uTime*(1.2+seed*1.5)+seed*135.);
 float star=step(.9975,seed);
 vec3 color=aData.rgb;
 // Silky cool violet highlights in the shadows, with a warm wave traveling
 // from wrist to fingertips. Preserve the luminous white particle details.
 float lum=max(color.r,max(color.g,color.b));
 float aurora=.5+.5*sin(p.x*5.8+p.y*4.3-uTime*1.65);
 vec3 cool=vec3(.65,.54,1.)*lum,warm=vec3(1.,.36,.80)*lum;
 color=mix(color,mix(cool,warm,aurora),.22*(1.-.45*core));
 color=mix(color,spectral,magic);
 float focused=0.;
 if(uFocus>=0.&&uExit<=0.){
  float focusAngle=(uFocus/7.)*6.2831853;
  vec2 anchor=center+vec2(cos(focusAngle),sin(focusAngle))*.39;
  vec2 delta=p.xy-anchor;focused=exp(-dot(delta,delta)*12.);
  color=mix(color,vec3(1.,.82,.95),.36*focused);
 }
 color=mix(color,vec3(1.,.77,.91),noaBlend);
 color=mix(color,vec3(1.,.14,.64),clamp(uPulse*.38*(core+.55*flow),0.,.63));
 float bright=(.75+.25*flow*core)*flicker*(.94+.06*v.z);
 float edge=smoothstep(0.,.15,1.-abs(aPos.y))*smoothstep(0.,.21,1.776833-abs(aPos.x));
 float energyWave=pow(.5+.5*sin(progress*24.-uTime*3.2),4.);
 float alpha=clamp((.22+.055*core+.024*star)*uExposure*bright*(1.+uPulse*.24*flow),.024,.94)*edge;
 // A restrained ribbon of moving sparkles, not solid neon laser lines.
 if(stream>.5){
  color=mix(color,vec3(1.,.55,.85),energyWave*.45);
  alpha=clamp((.09+.115*energyWave+.09*uPulse)*uExposure*(.72+.28*seed),.02,.60);
 }
 // A very short pulse at the first touch turns into the luminous core.
 float firstSpark=exp(-pow((uIntro-5.13)/.32,2.))*coreGroup*(1.-stream);
 color=mix(color,vec3(1.,.46,.85),.85*firstSpark);
 alpha*=opacity*(1.+1.8*firstSpark)*auraAlpha;
 if(magic>.95)alpha=(.19+.055*flow)*uExposure*opacity*auraAlpha;
 // Bigger rare particles have a soft aura, not uniformly larger point sizes.
 float shimmer=pow(.5+.5*sin(uTime*2.1+seed*180.),4.);
 alpha*=1.+.12*aurora*(1.-magic)+.48*focused;
 // Normalize repeated portrait samples across all adaptive particle tiers.
 float portraitAlpha=(.20+.38*portraitLight)*(196608./uCount);
 alpha=mix(alpha,portraitAlpha*opacity,noaBlend);
 vGlow=max(glow,star*.72);
 if(descent>0.){
  color=mix(color,bust.color,descent*(1.-noaBlend));
  // Preserve luminous flow in the middle of the transfer rather than going dark.
  vec3 flightTint=mix(vec3(.82,.49,.96),vec3(.46,.72,1.),smoothstep(.25,.86,uDescent));
  color=mix(color,flightTint,.22*morphLight*(1.-noaBlend));
  alpha=mix(alpha,bust.alpha*mix(opacity,1.,smoothstep(.12,.75,uDescent)),descent*(1.-noaBlend))*(1.+.22*morphLight);
  vGlow=mix(vGlow,seed>.997?1.:.28,descent);
 }
 vColor=color;vAlpha=alpha;
 float point=(.86+.22*pow(seed,5.)+star*1.00)*uDpr*uDensity;
 if(stream>.5)point=(.65+.25*energyWave+star*.60)*uDpr*uDensity;
 point=mix(point,(1.12+.68*shimmer+star*.8)*uDpr*uDensity,magic);
 if(star>.5)point+=.65*uDpr;
 if(descent>0.)point=mix(point,bust.size,descent);
 gl_PointSize=clamp(mix(point,1.55*uDpr,noaBlend),1.,5.);
}`;
const FRAG=`#version 300 es
precision highp float;
in vec3 vColor;in float vAlpha;in float vGlow;out vec4 outColor;
void main(){vec2 p=gl_PointCoord*2.-1.;float a=1.-dot(p,p);if(a<=0.)discard;float halo=exp(-dot(p,p)*3.9)*a;float crisp=pow(a,.70);float mask=mix(crisp,.68*crisp+.32*halo,vGlow);outColor=vec4(vColor,vAlpha*mask);}
`;



// A self-contained, client-side visual. It never calls an AI provider or blocks Start.
export function mountGenesis({canvas,stage,figure,panel,poster,loading,onStatus=()=>{}}){
 const reduced=matchMedia('(prefers-reduced-motion: reduce)');
 const tiers=[196608,393216,786432,1572864,MAX_PARTICLES];
 const mobile=()=>innerWidth<=680||matchMedia('(pointer: coarse)').matches;
 let gl,program,vao,buffer,texture,lumenTex,portraitTex,portraitMetaTex,uniforms,allocated=0,count=0,noaCount=0,sampler=null,assetLoading=false,assetAbort=null,loadTimer=0,portraitReady=false;
 let frame=0,last=0,drawAt=0,measureAt=0,frames=0,slow=0,visible=true,ready=false,disposed=false,exitAt=null,exitRequestedAt=null,exitIntro=0,staticExit=false;
 let intro=0,time=0,focus=-1,hover=-1,energy=0,target=[0,0],rotation=[0,0],trail=Array.from({length:4},()=>[0,0,0,0]),lastPointer=0,dpr=1,descent=0,gaze=[-.22,0],portraitTime=PORTRAIT_NEUTRAL,stageVisible=true,panelVisible=false;
 const trailData=new Float32Array(16);
 const stop=()=>{if(frame)cancelAnimationFrame(frame);frame=0;last=drawAt=measureAt=frames=0;};
 const schedule=()=>{if(ready&&!disposed&&!document.hidden&&visible&&!frame)frame=requestAnimationFrame(draw)};
 function status(text){onStatus(text);}
 function fallback(reason){
  ready=false;stop();poster.hidden=false;canvas.hidden=true;loading.hidden=true;
  stage.dataset.genesis='poster';stage.dataset.particles='0';window.__genesisDiagnostics={renderer:'Poster',particles:0,maxParticles:MAX_PARTICLES,agents:12,engines:7,layers:7};status('Đã sẵn sàng. Có thể mở workspace.');
  if(exitRequestedAt!==null){staticExit=true;stage.dataset.handoff='fallback'}
  if(reason)console.warn('AI Genesis fallback:',reason);
 }
 function shader(type,src){
  const s=gl.createShader(type);gl.shaderSource(s,src);gl.compileShader(s);
  if(!gl.getShaderParameter(s,gl.COMPILE_STATUS)){const error=gl.getShaderInfoLog(s);gl.deleteShader(s);throw new Error(error)}
  return s;
 }
 function bind(amount){
  let data=cloud(sampler,amount),next=gl.createBuffer();
  if(!next)throw new Error('Particle buffer unavailable');
  gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,next);
  for(let i=0;i<8&&gl.getError()!==gl.NO_ERROR&&!gl.isContextLost();i++){}
  gl.bufferData(gl.ARRAY_BUFFER,new Uint8Array(data),gl.STATIC_DRAW);
  if(gl.getError()!==gl.NO_ERROR||gl.isContextLost()){gl.deleteBuffer(next);throw new Error('Particle buffer allocation failed')}
  gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,3,gl.FLOAT,false,20,0);
  gl.enableVertexAttribArray(1);gl.vertexAttribPointer(1,4,gl.UNSIGNED_BYTE,true,20,12);
  gl.enableVertexAttribArray(2);gl.vertexAttribPointer(2,2,gl.UNSIGNED_BYTE,true,20,16);
  gl.enableVertexAttribArray(3);gl.vertexAttribPointer(3,1,gl.UNSIGNED_SHORT,false,20,18);
  if(buffer)gl.deleteBuffer(buffer);buffer=next;allocated=amount;switchCount(amount);
 }
 function switchCount(n){count=n;stage.dataset.particles=String(n);window.__genesisDiagnostics={renderer:'WebGL2',particles:n,maxParticles:MAX_PARTICLES,phase:intro,noaReady:noaCount>0,agents:12,engines:7,layers:7};}
 function resize(){
  if(!ready)return;
  const r=stage.getBoundingClientRect();if(!r.width||!r.height)return;
  dpr=Math.min(devicePixelRatio||1,mobile()?1.25:1.5);
  const w=Math.max(1,Math.round(innerWidth*dpr)),h=Math.max(1,Math.round(innerHeight*dpr));
  if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h;gl.viewport(0,0,w,h);}
  if(mobile()&&count>393216)switchCount(Math.min(196608,allocated));
  schedule();
 }
 function uploadNoa(bytes){
  if(!ready||gl.isContextLost())return;
  const n=Math.floor(bytes.length/5),width=256,height=Math.ceil(n/width),rgba=new Uint8Array(width*height*4);
  for(let i=0;i<n;i++){rgba[i*4]=bytes[i*5];rgba[i*4+1]=bytes[i*5+1];rgba[i*4+2]=bytes[i*5+2];rgba[i*4+3]=bytes[i*5+3];}
  gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,texture);
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,width,height,0,gl.RGBA,gl.UNSIGNED_BYTE,rgba);
  if(gl.getError()===gl.NO_ERROR){noaCount=n;if(window.__genesisDiagnostics)window.__genesisDiagnostics.noaReady=true;}
 }
 function initGPU(){
  canvas.hidden=false;gl=canvas.getContext('webgl2',{alpha:true,antialias:false,depth:false,stencil:false,powerPreference:'high-performance',preserveDrawingBuffer:false});
  if(!gl)throw new Error('WebGL 2 unavailable');
  const vs=shader(gl.VERTEX_SHADER,VERT),fs=shader(gl.FRAGMENT_SHADER,FRAG);
  program=gl.createProgram();gl.attachShader(program,vs);gl.attachShader(program,fs);gl.linkProgram(program);gl.deleteShader(vs);gl.deleteShader(fs);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw new Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);vao=gl.createVertexArray();gl.bindVertexArray(vao);
  uniforms=Object.fromEntries(['uViewport','uRot','uFraming','uTrail[0]','uStageBox','uBustBox','uGaze','uLumenTexture','uLumenCount','uPortraitAtlas','uPortraitRows','uPortraitTime','uPortraitReady','uFaceRig','uTime','uDpr','uDensity','uIntensity','uPulse','uExposure','uDescent','uIntro','uExit','uFocus','uCount','uNoaTexture','uNoaCount'].map(k=>[k,gl.getUniformLocation(program,k)]));
  texture=gl.createTexture();gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,texture);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array([128,128,128,0]));
  // 262,144 RGBA float texels (position & normal), 4 MiB shared by all tiers.
  lumenTex=gl.createTexture();gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,lumenTex);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA32F,256,LUMEN_SAMPLES*2/256,0,gl.RGBA,gl.FLOAT,lumenTexture());
  if(gl.getError()!==gl.NO_ERROR)throw new Error('Lumen point surface upload failed');
  portraitReady=false;
  // Bind complete placeholders so both shader paths are valid before the atlas loads.
  function portraitTexture(unit,filter){
   const tex=gl.createTexture();gl.activeTexture(unit);gl.bindTexture(gl.TEXTURE_2D,tex);
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,filter);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,filter);
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
   gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array(4));return tex;
  }
  portraitTex=portraitTexture(gl.TEXTURE2,gl.LINEAR);portraitMetaTex=portraitTexture(gl.TEXTURE3,gl.NEAREST);
  const context=gl,atlasTexture=portraitTex,metaTexture=portraitMetaTex;
  loadPortrait().then(({image,rows})=>{
   if(disposed||gl!==context||portraitTex!==atlasTexture||gl.isContextLost())return;
   gl.activeTexture(gl.TEXTURE2);gl.bindTexture(gl.TEXTURE_2D,atlasTexture);
   gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);
   gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,image);
   gl.activeTexture(gl.TEXTURE3);gl.bindTexture(gl.TEXTURE_2D,metaTexture);
   gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA32F,PORTRAIT_ROWS,PORTRAIT_FRAMES,0,gl.RGBA,gl.FLOAT,rows);
   portraitReady=gl.getError()===gl.NO_ERROR;gl.activeTexture(gl.TEXTURE0);schedule();
  }).catch(()=>{});
  gl.activeTexture(gl.TEXTURE0);
  const low=(navigator.deviceMemory||8)<4||(navigator.hardwareConcurrency||8)<4;
  let wanted=mobile()?196608:low?786432:MAX_PARTICLES,error=null;
  for(let i=tiers.indexOf(wanted);i>=0;i--){try{bind(tiers[i]);error=null;break}catch(e){error=e}}
  if(error)throw error;
  ready=true;stage.dataset.genesis='webgl2';resize();status('Đã sẵn sàng. Có thể mở workspace.');
  // Noa is the existing project asset: load independently; Start never waits for it.
  import('./noa-point-data.mjs').then(({noaPoints})=>uploadNoa(Uint8Array.from(atob(noaPoints),c=>c.charCodeAt(0)))).catch(()=>{});
  schedule();
 }
 function load(){
  if(loadTimer||ready||assetLoading||disposed||staticExit||reduced.matches||!visible||document.hidden)return;
  loadTimer=setTimeout(()=>{loadTimer=0;loadNow()},600);
 }
 async function loadNow(){
  if(ready||assetLoading||disposed||staticExit||reduced.matches||!visible||document.hidden)return;
  assetLoading=true;assetAbort=new AbortController();loading.hidden=false;stage.dataset.genesis='loading';stage.dataset.genesisAttempted='true';
  try{
   if(typeof DecompressionStream!=='function')throw new Error('DecompressionStream unavailable');
   const response=await fetch(new URL(mobile()?'./genesis-lite.bin':'./genesis-full.bin',import.meta.url),{signal:assetAbort.signal});
   if(!response.ok)throw new Error('Particle data: HTTP '+response.status);
   // Own the network read before starting a local decompression stream.
   // Safari may reject a navigation-aborted network body independently of
   // its piped reader; avoid leaving that second promise unobserved.
   const packed=await response.arrayBuffer();
   if(disposed||staticExit||reduced.matches)return;
   const data=new Uint8Array(await new Response(new Response(packed).body.pipeThrough(new DecompressionStream('deflate'))).arrayBuffer());
   if(disposed||staticExit||reduced.matches)return;
   if(data.length!==7101036&&data.length!==1800000)throw new Error('Invalid particle data length');
   sampler=createSampler(data);if(disposed||staticExit||reduced.matches)return;
   initGPU();
  }catch(e){if(!disposed&&!staticExit&&!reduced.matches&&e?.name!=='AbortError')fallback(e);}finally{assetAbort=null;assetLoading=false;if(!disposed)loading.hidden=true;}
 }
 function draw(now){
  frame=0;if(!ready||disposed||document.hidden||!visible||gl.isContextLost()||reduced.matches)return;
  const minFrame=mobile()?32:16;
  if(drawAt&&now-drawAt<minFrame&&!reduced.matches){schedule();return;}
  const delta=last?Math.min(.25,(now-last)/1000):.016;last=now;drawAt=now;
  if(reduced.matches)intro=9.4;
  else{
   if(exitRequestedAt!==null){
    const prelude=exitAt-exitRequestedAt;
    intro=prelude<=0?9.4:exitIntro+(9.4-exitIntro)*smooth(0,prelude,now-exitRequestedAt);
   }else intro=Math.min(9.4,intro+delta);
   time+=Math.min(.05,delta);
  }
  energy*=Math.exp(-delta*2.6);for(const p of trail)p[2]*=Math.exp(-delta*3.2);
  const ease=1-Math.exp(-delta*4.8);rotation[0]+=(target[0]-rotation[0])*ease;rotation[1]+=(target[1]-rotation[1])*ease;
  const exiting=exitAt===null?0:clamp((now-exitAt)/GENESIS_EVA_EXIT_MS,0,1);
  gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);gl.enable(gl.BLEND);gl.blendFuncSeparate(gl.SRC_ALPHA,gl.ONE,gl.ONE,gl.ONE_MINUS_SRC_ALPHA);gl.useProgram(program);gl.bindVertexArray(vao);
  const uni=(k,v)=>gl.uniform1f(uniforms[k],v);
  gl.uniform2f(uniforms.uViewport,canvas.width,canvas.height);gl.uniform2f(uniforms.uRot,...rotation);
  for(let i=0;i<4;i++)trailData.set(trail[i],i*4);
  gl.uniform4fv(uniforms['uTrail[0]'],trailData);
  const ratio=MAX_PARTICLES/count;
  const sr=stage.getBoundingClientRect(),br=figure.getBoundingClientRect(),w=innerWidth,h=innerHeight;
  const framing=genesisFraming(sr.width/sr.height,intro),evaFit=genesisFraming(w/h,intro).portraitFit;
  const b=lumenFrame(br);
  gl.uniform4f(uniforms.uStageBox,(sr.left+sr.width*.5)*2/w-1,1-(sr.top+sr.height*.5)*2/h,sr.width/w,sr.height/h);
  gl.uniform4f(uniforms.uBustBox,b.x*2/w-1,1-b.y*2/h,b.scale*2/w,b.scale*2/h);
  gl.uniform2f(uniforms.uGaze,...gaze);gl.uniform1i(uniforms.uLumenTexture,1);gl.uniform1i(uniforms.uLumenCount,LUMEN_SAMPLES);
  gl.uniform1i(uniforms.uPortraitAtlas,2);gl.uniform1i(uniforms.uPortraitRows,3);
  gl.uniform3f(uniforms.uFaceRig,...portraitRig(portraitTime));uni('uPortraitTime',portraitTime);uni('uPortraitReady',portraitReady?1:0);
  gl.uniform3f(uniforms.uFraming,framing.handFit,framing.handCenterY,evaFit);
  const artHeight=framing.handFit*canvas.height/dpr;
  const brightness=Math.min(1.15,Math.max(.24,Math.pow(artHeight/790,1.5)));
  uni('uTime',time);uni('uDpr',dpr);uni('uDensity',Math.min(1.85,Math.pow(ratio,.22)));uni('uExposure',Math.min(3,Math.pow(ratio,.64)*brightness));
  uni('uIntensity',.85);uni('uPulse',energy);uni('uDescent',descent);uni('uIntro',intro);uni('uExit',exiting);uni('uCount',count);uni('uFocus',hover>=0?hover:focus);
  gl.uniform1i(uniforms.uNoaCount,noaCount);gl.uniform1i(uniforms.uNoaTexture,0);
  gl.drawArrays(gl.POINTS,0,count);
  poster.hidden=true;loading.hidden=true;
  Object.assign(window.__genesisDiagnostics,{particles:count,phase:intro,noaReady:noaCount>0,exit:exiting,descent,gaze:[...gaze],lumenSamples:LUMEN_SAMPLES,portraitReady,portraitTime,exitPhase:exitRequestedAt===null?'idle':now<exitAt?'forming-core':exiting<.38?'withdrawing':exiting<.84?'morphing-eva':'eva-ready',focus:hover>=0?hover:focus});
  if(!measureAt)measureAt=now;
  frames++;
  if(now-measureAt>1250){const fps=frames*1000/(now-measureAt);slow=fps<23?slow+1:0;measureAt=now;frames=0;if(slow>=2&&count>196608&&!exiting){switchCount(tiers[Math.max(0,tiers.indexOf(count)-1)]);slow=0;}}
  if(!reduced.matches&&exiting<1)schedule();
 }
 function pointer(e){
  if(!ready||reduced.matches||intro<9.4||exitAt!==null||e.pointerType==='touch')return;
  const r=stage.getBoundingClientRect(),x=(e.clientX-r.left)/r.width*2-1,y=1-(e.clientY-r.top)/r.height*2;
  if(Math.abs(x)>1.1||Math.abs(y)>1.1)return;
  target=[clamp(x*.08,-.11,.11),clamp(y*.05,-.07,.07)];
  if(performance.now()-lastPointer>27){trail.unshift([x,y,.85,0]);trail.pop();lastPointer=performance.now()}
  schedule();
 }
 const resetPointer=()=>{target=[0,0];};
 stage.addEventListener('pointermove',pointer,{passive:true});stage.addEventListener('pointerleave',resetPointer,{passive:true});
 const ro=new ResizeObserver(resize);ro.observe(stage);
 const io=new IntersectionObserver(entries=>{for(const entry of entries){if(entry.target===stage)stageVisible=entry.isIntersecting;else panelVisible=entry.isIntersecting}visible=stageVisible||panelVisible||exitRequestedAt!==null;if(visible){if(ready&&!reduced.matches)canvas.hidden=false;load();schedule()}else{stop();canvas.hidden=true}});io.observe(stage);io.observe(panel);
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stop();else{load();schedule()}});
 reduced.addEventListener('change',()=>{if(reduced.matches){stop();poster.hidden=false;canvas.hidden=true;stage.dataset.genesis='poster';status('Đã sẵn sàng. Có thể mở workspace.');}else{if(ready){canvas.hidden=false;poster.hidden=true;stage.dataset.genesis='webgl2';switchCount(count);schedule();status('Đã sẵn sàng. Có thể mở workspace.');}else load();}});
 canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();fallback('WebGL context lost')});
 canvas.addEventListener('webglcontextrestored',()=>{try{if(sampler&&!disposed&&!staticExit&&!reduced.matches)initGPU()}catch(e){fallback(e);}});
 if(reduced.matches)fallback();else load();
 return {isGPU(){return ready&&!reduced.matches;},descent(value,yaw=-.22,pitch=0,scrub=PORTRAIT_NEUTRAL){if(exitRequestedAt!==null)return;descent=clamp(value,0,1);gaze=[yaw,pitch];portraitTime=clamp(scrub,0,1);schedule();},corePosition(){
  const r=stage.getBoundingClientRect();if(!r.width||!r.height)return null;
  const f=genesisFraming(r.width/r.height,ready?intro:9.4),scale=r.height*f.handFit*.5;
  return {x:r.left+r.width*.5-.02*scale,y:r.top+r.height*.5-(.28-f.handCenterY)*scale,radius:scale*.51};
 },select(index){focus=index;energy=.75;schedule();},hover(index){hover=index;schedule();},exit(){
  descent=lumenScroll(panel.getBoundingClientRect().top,innerHeight);
  exitRequestedAt=performance.now();exitIntro=intro;target=[0,0];energy=0;
  if(!ready||!noaCount){staticExit=true;assetAbort?.abort();stop();stage.dataset.handoff='fallback';return 0;}
  visible=true;canvas.hidden=false;
  const prelude=descent>=.999?0:exitPreludeMs(intro);exitAt=exitRequestedAt+prelude;
  // Fixed viewport: the EVA projection lands at center independently of
  // scroll position, without moving a clipped canvas from the first scene.
  stage.dataset.handoff='animated';schedule();return prelude+GENESIS_EVA_EXIT_MS;
 },reset(){exitAt=exitRequestedAt=null;staticExit=false;target=[0,0];energy=0;delete stage.dataset.handoff;load();resize();schedule();},dispose(){disposed=true;clearTimeout(loadTimer);assetAbort?.abort();stop();ro.disconnect();io.disconnect();if(gl&&!gl.isContextLost()){if(buffer)gl.deleteBuffer(buffer);if(vao)gl.deleteVertexArray(vao);if(texture)gl.deleteTexture(texture);if(lumenTex)gl.deleteTexture(lumenTex);if(portraitTex)gl.deleteTexture(portraitTex);if(portraitMetaTex)gl.deleteTexture(portraitMetaTex);if(program)gl.deleteProgram(program);}}};
}
