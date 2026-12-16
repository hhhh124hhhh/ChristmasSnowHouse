// Baked enamel and satin shading for the PICO renderer.
const T=require('three'),{RoundedBoxGeometry}=require('three/addons/geometries/RoundedBoxGeometry.js')
const {Document,NodeIO}=require('@gltf-transform/core'),sharp=require('sharp'),fs=require('fs')
const {cos,sin,PI}=Math,G=0,R=1,B=2,L=3
let pos=[],uv=[],normal=[]
function put(g,k,x,y,z,a=0,b=0){
 if(g.index)g=g.toNonIndexed()
 g.rotateZ(a).rotateY(b).translate(x,y,z)
 const p=g.attributes.position,n=g.attributes.normal
 for(let i=0;i<p.count;i++){
 pos.push(p.getX(i),p.getY(i),p.getZ(i))
 const X=n.getX(i),Y=n.getY(i),Z=n.getZ(i)
 normal.push(X,Y,Z)
 uv.push(.5+.47*(-.34*X+.74*Y+.56*Z),(k+.5+.46*X)/4)
 }
}
const box=(x,y,z,w,h,d,k,a,b)=>put(new RoundedBoxGeometry(w,h,d,1,.017),k,x,y,z,a,b)
const orb=(x,y,z,r,k)=>put(new T.SphereGeometry(r,10,7),k,x,y,z)
async function save(name){
 const d=new Document(),buf=d.createBuffer(),mesh=d.createMesh()
 const bytes=Buffer.alloc(256*256*3)
 for(let i=0;i<256;i++)for(let j=0;j<256;j++){
 const k=j>>6,u=i/255,v=(j%64)/64
 const f=.39+.64*u+.2*cos(v*5+u*10),spec=Math.exp(-100*(u-.81)**2)+.45*Math.exp(-200*(v-.08)**2)
 ;[[248,158,36],[203,14,38],[9,40,66],[255,232,161]][k].forEach((c,m)=>bytes[(j*256+i)*3+m]=Math.min(255,c*f+spec*(k==1?36:135)))
 }
 const tex=d.createTexture().setMimeType('image/png').setImage(await sharp(bytes,{raw:{width:256,height:256,channels:3}}).png().toBuffer())
 const mat=d.createMaterial().setBaseColorTexture(tex).setMetallicFactor(.3).setRoughnessFactor(.35).setEmissiveTexture(tex).setEmissiveFactor([.85,.8,.75]).setDoubleSided(true)
 const acc=(v,t='VEC3')=>d.createAccessor().setBuffer(buf).setType(t).setArray(new Float32Array(v))
 mesh.addPrimitive(d.createPrimitive().setAttribute('POSITION',acc(pos)).setAttribute('NORMAL',acc(normal)).setAttribute('TEXCOORD_0',acc(uv,'VEC2')).setMaterial(mat))
 d.createScene().addChild(d.createNode(name).setMesh(mesh))
 await new NodeIO().write('web/models/'+name+'.glb',d)
 fs.copyFileSync('web/models/'+name+'.glb','app/src/main/assets/'+name+'.glb')
 pos=[];uv=[];normal=[]
}
async function run(){
 for(const s of [-1,1]){
 box(0,0,s*.467,1,.77,.066,R);box(s*.467,0,0,.066,.77,.88,R)
 for(const t of [-1,1]){
 box(t*.476,0,s*.476,.06,.78,.06,G)
 for(let j=0;j<5;j++)orb(t*.476,j*.13-.26,s*.508,.015,L)
 }
 }
 box(0,-.36,0,1.02,.065,1.02,G)
 for(const d of [-1,1]){box(0,.37,d*.474,1.02,.035,.072,G);box(d*.474,.37,0,.072,.035,.88,G)}
 box(0,-.322,0,.91,.022,.91,B);for(let j=0;j<32;j++)orb(.37*cos(j*2.4),.07+.25*sin(j*8),.37*sin(j*2.4),.017,L)
 for(const h of [-.27,.29])for(const side of [-1,1]){box(0,h,side*.49,1.006,.012,.026,G);box(side*.49,h,0,.026,.012,1.006,G)}
 for(const s of [-1,1]){
 box(0,0,s*.505,.17,.76,.02,G);box(s*.505,0,0,.02,.76,.17,G)
 for(const t of [-1,1]){
 for(let i=-1;i<=1;i++)box(s*.293,0,t*.51,.015,.22,.013,G,i*PI/3)
 for(let j=0;j<8;j++)orb(s*(.14+j*.04),.21*cos(j*PI/7),t*.508,.011,L)
 }
 }
 put(new T.TorusGeometry(.14,.021,8,46),G,0,0,.54)
 put(new T.CylinderGeometry(.13,.13,.025,32).rotateX(PI/2),B,0,0,.54)
 for(let i=0;i<8;i++)box(0,0,.56,.018,i%2?.115:.204,.013,L,i*PI/4)
 await save('parcel')
 box(0,0,0,1.08,.18,1.08,R)
 for(const y of [-.085,.085])box(0,y,0,1.085,.022,1.085,G)
 box(0,0,0,.19,.205,1.095,G);box(0,0,0,1.095,.205,.19,G)
 for(const s of [-1,1]){
 for(let j=0;j<2;j++){
 const curve=new T.CatmullRomCurve3([[0,.15,0],[s*.29,.36-j*.08,j*.15],[s*.4,.25,j*.19],[s*.28,.145,j*.12],[0,.14,0]].map(p=>new T.Vector3(...p)))
 put(new T.TubeGeometry(curve,32,.045,10),j?G:L,0,0,0)
 }
 }
 orb(0,.18,0,.108,G)
 await save('bow')
 for(const r of [.83,.95])put(new T.TorusGeometry(r,.009,6,120).rotateX(PI/2),G,0,0,0)
 for(let j=0;j<68;j++){
 const a=j*PI/34
 put(new T.BoxGeometry(.03,.014,.19),B,.89*sin(a),-.01,.89*cos(a),0,a)
 if(j%2===0)orb(.975*sin(a),0,.975*cos(a),.014,j%4?G:L)
 }
 await save('rail')
}
run()


