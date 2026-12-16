// Mesh batches in metres. The room remains visible through the open armillary.
const {Document,NodeIO}=require('@gltf-transform/core')
const sharp=require('sharp')
const {cos,sin,PI,exp,sqrt}=Math,T=PI*2
let seed=57
const rand=()=> (seed=seed*16807%2147483647)/2147483647
const ice=[.78,.94,1],shade=[.28,.57,.94],pine=[.01,.16,.14],bark=[.25,.064,.015],amber=[1,.29,.02],violet=[.49,.12,1],sapphire=[.008,.065,.4]
const gold=[1,.58,.12],ivory=[1,.94,.63],blue=[.07,.72,1],mint=[.3,1,.83],pink=[1,.25,.41]
let geo
function start(){geo={}}
function tri(a,b,c,color,type='body',tex=[[0,0],[0,0],[0,0]]){
 const g=geo[type]??={p:[],uv:[],n:[],c:[]}
 for(let [i,v] of [a,b,c].entries()){
  g.p.push(...v);g.uv.push(...tex[i]);g.n.push(0,0,1);g.c.push(...color)
 }
}
function quad(a,b,c,d,col,type){
 tri(a,b,c,col,type,[[0,0],[0,1],[1,1]])
 tri(a,c,d,col,type,[[0,0],[1,1],[1,0]])
}
function glow(x,y,z,r,c,kind='bloom',h=r){
 quad([x-r,y+h,z],[x-r,y-h,z],[x+r,y-h,z],[x+r,y+h,z],c,kind)
}
function glint(x,y,z,r,c){
 for(let i=0;i<8;i++){
   const at=j=>[x+r*cos(PI*j/4)*(j%2?.16:.68),y+r*sin(PI*j/4)*(j%2?.16:1),z]
   tri([x,y,z+r*.1],at(i),at(i+1),i%2?c:ivory)
 }
 glow(x,y,z+.001,r*2.9,c)
}
function stroke(fn,n,w,color){
 for(let i=0;i<n;i++){
  const a=fn(i/n),b=fn((i+1)/n),x=b[0]-a[0],y=b[1]-a[1],d=w/Math.hypot(x,y)
  const side=(p,k)=>[p[0]+k*y*d,p[1]-k*x*d,p[2]]
  quad(side(a,-1),side(a,1),side(b,1),side(b,-1),color)
 }
}
function arc(r,z,w,c,a=0,l=T,tilt=0){
 stroke(u=>[r*cos(a+u*l),r*sin(a+u*l)*cos(tilt),z+r*sin(a+u*l)*sin(tilt)],Math.ceil(190*l/T),w,c)
}
async function save(name){
 const d=new Document(),buf=d.createBuffer(),mesh=d.createMesh()
 for(let [kind,g] of Object.entries(geo).sort(([a],[b])=>Number(b==="aurora")-Number(a==="aurora"))){
  const m=d.createMaterial(kind).setDoubleSided(true).setMetallicFactor(0).setRoughnessFactor(1)
  // Use a baked colour atlas so both eyes get the same saturated emissive colours.
  const n=128,w=n*12,b=Buffer.alloc(w*n*4)
  const colors=[gold,ivory,blue,mint,pink,ice,shade,pine,bark,amber,violet,sapphire]
  for(let j=0;j<n;j++)for(let i=0;i<w;i++){
   const u=(i%n+.5)/64-1,v=(j+.5)/64-1,r=sqrt(u*u+v*v)
   const f=kind==='body'?1:kind==='mist'?.48*exp(-3*r*r)*(1-r*r):(.56*exp(-5*r)+.85*exp(-120*r*r)+.18*exp(-65*Math.min(Math.abs(u),Math.abs(v))-4*r))*(1-r*r)
   const o=(j*w+i)*4
   colors[Math.floor(i/n)].forEach((ch,k)=>b[o+k]=Math.round(255*sqrt(ch)))
   b[o+3]=Math.round(255*Math.min(1,Math.max(0,f)))
  }
  if(kind==='aurora'){
   for(let j=0;j<n;j++)for(let i=0;i<w;i++){
    const a=i/w*T,r=1.52-j/n*1.13,z=.92+.054*sin(7*a)+.025*cos(17*a)+.02*sin(5*a)
    const f=r-z,edge=exp(-Math.abs(f)*(f<0?32:12))
    const curtain=exp(-Math.abs(f)*(f<0?6:8))*(.75+.13*cos(243*a)+.12*cos(857*a))
    const mix=.5+.5*cos(a*3+.7)
    const o=(j*w+i)*4
    b[o]=Math.floor(28+mix*125+edge*81)
    b[o+1]=Math.floor(95+60*(1-mix)+85*edge)
    b[o+2]=241
    b[o+3]=Math.min(205,Math.floor(255*(.69*curtain+.38*edge)*(.78+.22*sin(a))))
   }
  }
  const png=await sharp(b,{raw:{width:w,height:n,channels:4}}).png().toBuffer()
  const tex=d.createTexture(kind).setImage(png).setMimeType('image/png')
  m.setBaseColorTexture(tex).setEmissiveTexture(tex).setEmissiveFactor([1,1,1])
  if(kind!=='body')m.setAlphaMode('BLEND')
  if(kind!=="aurora")for(let i=0;i<g.uv.length;i+=2){
   const j=i*1.5,idx=colors.findIndex(c=>c.every((v,k)=>v===g.c[j+k]))
   g.uv[i]=(idx+.04+.92*g.uv[i])/12
   g.uv[i+1]=.04+.92*g.uv[i+1]
  }
  const acc=(v,t='VEC3')=>d.createAccessor().setBuffer(buf).setType(t).setArray(new Float32Array(v))
  mesh.addPrimitive(d.createPrimitive().setMaterial(m).setAttribute('POSITION',acc(g.p)).setAttribute('NORMAL',acc(g.n)).setAttribute('TEXCOORD_0',acc(g.uv,'VEC2')))
 }
 d.createScene().addChild(d.createNode(name).setMesh(mesh))
 await new NodeIO().write('app/src/main/assets/'+name+'.glb',d)
}
async function run(){
 start()
 arc(1.045,0,.003,gold);arc(1.12,-.025,.0019,ivory)
 for(let i=0;i<120;i++){
   const a=T*i/120, major=i%10===0
   if(major)glint(1.08*cos(a),1.08*sin(a),.013,i%30===0?.095:.054,gold)
   else stroke(u=>[(1.06+u*(i%5?.018:.041))*cos(a),(1.06+u*(i%5?.018:.041))*sin(a),0],1,.002,gold)
   
 }
 for(let i=0;i<12;i++){
  const a=i*T/12
  stroke(u=>{const r=.99-.04*sin(u*PI);return [r*cos(a+u*T/12),r*sin(a+u*T/12),.055*sin(u*T)]},20,.0017,ivory)
 }
 for(let i=0;i<520;i++){
  const a=T*rand(),r=1.19+rand()**2*.89,z=rand()*.61-.32
  const x=r*cos(a),y=r*sin(a)
  if(i%8===0)glint(x,y,z,.012+rand()*.023,i%3?gold:mint)
  else glow(x,y,z,.016+rand()*.039,i%3?blue:ivory)
 }
 // A single annular surface avoids transparent quad sorting seams.
 for(let i=0;i<192;i++){
   const v=(u,r)=>[cos(u*T)*r,sin(u*T)*r,-.48+.06*sin(u*6*T)]
   const a=i/192,b=(i+1)/192
   tri(v(a,.39),v(a,1.52),v(b,1.52),mint,'aurora',[[a,1],[a,0],[b,0]])
   tri(v(a,.39),v(b,1.52),v(b,.39),mint,'aurora',[[a,1],[b,0],[b,1]])
 }
 for(let j=0;j<7;j++){
  const r=1.26+j*.08
  const a=j*.8976,b=a+.18
  stroke(u=>[r*cos(a+u*.41),r*sin(a+u*.41),.22],27,.002,ivory)
  glint(r*cos(b),r*sin(b),.22,.061,gold)
 }
 await save('orrery')
 start()
 for(let i=0;i<4;i++){
  const c=[mint,ivory,gold,blue][i]
  const fn=u=>[1.65*u,.115*sin(7*u+i*.45)+u*.16,.15*cos(7*u+i*.7)]
  stroke(fn,132,.0022,c)
  for(let j=0;j<85;j++){
    const u=j/85,[x,y,z]=fn(u)
    if(j%5===0)glow(x,y,z,.055*(1-u*.65),c)
    if(j%9===0)glint(x,y,z,.014,c)
    glow(x,y+rand()*.21-.105,z,.033,c)
  }
 }
 await save('river')
 start()
 glow(0,0,.15,1.24,gold);glow(0,0,-.1,.83,amber,'mist');glint(0,.5,0,.13,ivory)
 glow(0,0,-.03,1.65,gold,'mist')
 arc(.73,0,.009,ivory)
 for(let j=0;j<16;j++){
  const a=j*T/16
  glint(.74*cos(a),.74*sin(a),.01,j%4?.036:.115,gold)
 }
 await save('nimbus')
 start()
 for(let i=0;i<170;i++){
  const a=T*rand(),r=.14+rand()*.85,z=rand()*.6-.3,c=[gold,ivory,mint,pink][i%4]
  const x=cos(a)*r,y=sin(a)*r
  glint(x,y,z,.008+rand()*.036,c)
  if(i%4===0)stroke(u=>[x*(.73+.27*u),y*(.73+.27*u),z],1,.002,c)
 }
 await save('nova')
 start()
 function bank(x,y,z,rx,ry,rz){
   const p=(i,j)=>[x+rx*cos(T*i/16)*cos(j*PI/8),y+ry*sin(j*PI/8),z+rz*sin(T*i/16)*cos(j*PI/8)]
   for(let j=-4;j<4;j++)for(let i=0;i<16;i++)
    quad(p(i,j),p(i+1,j),p(i+1,j+1),p(i,j+1),j<0?shade:ice)
 }
 const ground=x=>.044-.285*x
 for(let j=0;j<17;j++){
   const x=-.318+.033*j
   bank(x,ground(x)-.047,0,.062,.05,.081+.014*sin(j))
   bank(x,ground(x)-.028,.054,.028,.022,.024)
 }
 for(let j=0;j<12;j++){
   const x=-.30+.043*j,z=-.055-rand()*.034,h=.07+.092*rand()
   for(let k=0;k<4;k++){
    const y=ground(x)+.2*h*k,r=h*(.275-.042*k)
    const p=(m,v)=>[x+r*cos(m*T/10)*v,y+.4*h*(1-v),z+r*sin(m*T/10)*v]
    for(let m=0;m<10;m++){
     tri(p(m,1),p(m+1,1),p(0,0),pine)
     const snow=j=>[x+r*cos(j*T/10)*.78,y+h*(.145+.045*cos(j*3+k)),z+r*sin(j*T/10)*.78]
     tri(snow(m),snow(m+1),[x,y+.43*h,z],k===3?ice:shade)
    }
    if(k%2===0)glow(x,y+.01,z+r+.01,.027,gold)
   }
 }
 for(let j=0;j<51;j++){
  const x=-.33+.0108*j,y=ground(x)-.033+.014*cos(j*.48)
  glow(x,y,.101,.044,j%4===0?pink:gold)
  if(j%2===0)glint(x,y,.094,.004,ivory)
 }
 for(let j=0;j<49;j++){
   const u=j/49,r=.14*(1-u)+.018
   const x=-.05+r*cos(u*27),z=r*sin(u*27)
   const y=.104+u*.295
   glow(x,y,z+.025,.048,j%4===0?pink:gold)
 }
 glint(-.055,.432,0,.031,ivory)
 glow(-.056,.422,.06,.093,gold)
 await save('village')
}
// Christmas streamer fountain and rising light shafts
async function effects(){
 start()
 for(let i=0;i<22;i++){
  const a=i*2.4,side=i%2?1:-1,h=.33+rand()*.59,x=side*(.18+rand()*.62),z=.23*cos(a),c=[gold,pink,mint,ivory][i%4]
  const path=u=>[x*u+.046*sin(u*11+a)*u,h*u*(1.86-1.29*u),z*u+.04*u*cos(u*11+a)]
  for(let j=0;j<40;j++){
   const edge=(k,s)=>{
    const u=k/40,[X,Y,Z]=path(u),v=.011*s*(.22+u)
    return [X+v*cos(u*17+a),Y+v*sin(u*17+a),Z+v]
   }
   quad(edge(j,-1),edge(j+1,-1),edge(j+1,1),edge(j,1),j%13<3?ivory:c)
  }
  glint(...path(1),.026,c)
  for(let j=0;j<9;j++)glint(x*rand(),rand()*h,z,.004+.009*rand(),c)
 }
 glow(0,.18,0,.28,gold,'mist',.44)
 glow(0,.07,.015,.41,ivory)
 await save('streamers')
 start()
 for(let i=0;i<58;i++){
  const a=i*2.4,x=.305*cos(a),y=.305*sin(a)
  glint(x,y,0,i%3?.009:.024,i%2?ivory:blue)
 }
 arc(.298,0,.002,gold);arc(.328,0,.001,blue)
 for(let i=0;i<3;i++)arc(.34,0,.004,ivory,i*T/3,.46)
 glow(0,0,0,.36,blue,'mist')
 await save('forge')
 for(let name of ['pool','contact','lamp']){
  const d=new Document(),buf=d.createBuffer(),n=384,b=Buffer.alloc(n*n*4)
  for(let i=0;i<n*n;i++){
   const x=(i%n+.5)*2/n-1,y=(Math.floor(i/n)+.5)*2/n-1,r=sqrt(x*x+y*y)
   const track=name==='pool',lamp=name==='lamp'
   const halo=track?exp(-((r-.713)**2)*65):exp(-r*r*4.5)
   const k=track?exp(-((r-.713)**2)*430):0
   const rgb=lamp?[255,159,56]:track?[82-79*k,43-40*k,17-15*k]:[15,5,12]
   rgb.forEach((v,j)=>b[i*4+j]=v);b[i*4+3]=Math.min(225,(track?119*halo+110*k:halo*189)*Math.min(1,Math.max(0,(1-r)*12)))
  }
  const texture=d.createTexture().setMimeType('image/png').setImage(await sharp(b,{raw:{width:n,height:n,channels:4}}).png().toBuffer())
  const m=d.createMaterial().setDoubleSided(true).setBaseColorTexture(texture).setEmissiveTexture(texture).setEmissiveFactor([1,1,1]).setAlphaMode('BLEND')
  const acc=(v,t='VEC3')=>d.createAccessor().setBuffer(buf).setType(t).setArray(new Float32Array(v))
  const u=[0,0,0,1,1,1,0,0,1,1,1,0],p=[],norm=[]
  for(let j=0;j<u.length;j+=2){p.push(u[j]*2-1,0,u[j+1]*2-1);norm.push(0,1,0)}
  const mesh=d.createMesh().addPrimitive(d.createPrimitive().setMaterial(m).setAttribute('POSITION',acc(p)).setAttribute('NORMAL',acc(norm)).setAttribute('TEXCOORD_0',acc(u,'VEC2')))
  d.createScene().addChild(d.createNode(name).setMesh(mesh))
  await new NodeIO().write('app/src/main/assets/'+name+'.glb',d)
 }
}
async function guides(){
 for(const sign of [-1,1]){
 start()
 const curves=[
 [[0,0],[.019,.017],[.046,.018],[.063,.003],[.078,-.027],[.092,-.049],[.098,-.079],[.117,-.112]],
 [[0,-.004],[.014,-.011],[.034,-.005],[.046,-.018],[.039,-.042],[.025,-.046],[.011,-.031],[.001,-.008],[-.007,-.009],[-.01,-.022],[-.006,-.044],[.013,-.073],[.048,-.091],[.066,-.124]],
 [[.05,-.012],[.032,-.024],[.023,-.045],[.034,-.053],[.062,-.03]],
 [[.061,-.028],[.044,-.053],[.051,-.064],[.071,-.043]],
 [[.071,-.044],[.059,-.066],[.069,-.072],[.084,-.056]],
 [[.052,-.102],[.099,-.08]],[[.056,-.109],[.104,-.087]]]
 for(const path of curves){
  const curve=new (require('three').CatmullRomCurve3)(path.map(([x,y])=>new (require('three').Vector3)(x*sign,y,0)))
  stroke(u=>curve.getPoint(u).toArray(),40,.00132,ivory)
  for(let j=0;j<16;j++){let p=curve.getPoint(j/16);glow(p.x,p.y,0,.009,gold,'mist')}
 }
 glint(0,0,.002,.011,gold)
 glow(sign*.053,-.054,-.006,.077,blue,'mist')
 await save(sign<0?'teachL':'teachR')
 }
}

if(process.argv.includes('--guides'))guides();else if(require.main===module)(process.argv.includes('--effects')?effects:run)()


