import * as T from 'three'
import {GLTFLoader} from './lib/loaders/GLTFLoader.js'
const $=id=>document.getElementById(id)
const movie=location.search.includes('film')
const renderer=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:movie})
renderer.xr.enabled=true
renderer.setPixelRatio(movie?1:Math.min(devicePixelRatio,2))
document.body.append(renderer.domElement)
const scene=new T.Scene(),camera=new T.PerspectiveCamera(45,1,.01,50),world=new T.Group()
scene.add(world)
const sky=await new T.TextureLoader().loadAsync('moon.png')
sky.colorSpace=T.SRGBColorSpace
scene.background=sky
function resize(){
 camera.aspect=innerWidth/innerHeight
 camera.updateProjectionMatrix()
 renderer.setSize(innerWidth,innerHeight)
 const r=camera.aspect*1.5
 sky.repeat.set(Math.min(1,r),Math.min(1,1/r))
 sky.offset.set((1-sky.repeat.x)/2,(1-sky.repeat.y)/2)
}
resize()
addEventListener('resize',resize)
const loader=new GLTFLoader()
const [deer,whale,house,tree,sled,star]=await Promise.all(['deer','leviathan','house','tree','sled','star'].map(n=>loader.loadAsync('models/'+n+'.glb').then(r=>{r.scene.animations=r.animations;return r.scene})))
const boat=new T.Group()
boat.add(whale,house,tree)
// Keep the original Web lighting without the passthrough emissive boost.
whale.traverse(o=>{if(o.isMesh){o.material.emissiveMap=null;o.material.emissive.setScalar(0)}})
const swimMixer=new T.AnimationMixer(whale)
swimMixer.clipAction(T.AnimationClip.findByName(whale.animations,'Swim')).play()
world.add(boat,deer,sled)
scene.add(new T.HemisphereLight(0xfff5ed,0xb8caff,1.9))
for(const [x,y,z,c,i] of [[-2,3,2,0xffe6b7,2.3],[1,2,-2,0xffad54,5],[2,0,1,0x8abaff,1.3]]){
 const l=new T.DirectionalLight(c,i);l.position.set(x,y,z);scene.add(l)
}
const audio=new Audio('bells.mp3')
audio.loop=true
function sound(on){
 if(on)audio.play().catch(()=>{});else audio.pause()
 $('sound').textContent=on?'♫ 静音':'♫ 开启音乐'
}
$('sound').onclick=()=>sound(audio.paused)
const coins=[star,star.clone(),star.clone()]
world.add(...coins)
let start=null,pan=0,hits=[],last=0,score=0,combo=0,best=0,round=-1
function reset(){
 start=null
 round++
 hits=[null,null,null];score=combo=0
 $('score').textContent='☆ ☆ ☆'
 $('reset').hidden=true
 $('message').textContent='轻触小鹿开局 · 追三颗金星'
}
reset()
$('reset').onclick=reset
function pick(){
 const now=performance.now()/1000
 if(start===null||hits.every(x=>x!==null)){
 if(ray.intersectObject(deer,true).length||ray.intersectObject(boat,true).length)go()
 return
 }
 const i=coins.findIndex((c,i)=>hits[i]===null&&ray.ray.distanceToPoint(c.getWorldPosition(new T.Vector3()))<.127)
 if(i<0||now-start<.65||now-last<.25)return
 hits[i]=now-start
 combo=now-last<=5?combo+1:1
 score+=combo*100
 best=Math.max(best,score)
 last=now
 $('score').textContent=hits.map(v=>v===null?'☆':'★').join('')+'  '+score
 $('message').textContent=['点亮雪屋','点亮圣诞树','召唤雪橇'][i]+' · '+combo+' 连击'
}
function go(){
 if(start!==null){reset();return}
 last=start=performance.now()/1000
 $('reset').hidden=false
 $('message').textContent='点金星 · 5 秒内再中一颗可连击'
 if(audio.paused)sound(true)
}
const ray=new T.Raycaster()
renderer.domElement.onpointerdown=e=>{
 ray.setFromCamera({x:2*e.clientX/innerWidth-1,y:1-2*e.clientY/innerHeight},camera)
 pick()
}
renderer.domElement.onpointermove=e=>pan=(e.clientX/innerWidth-.5)*.19
window.targets=()=> (start===null?[deer]:coins.filter((_,i)=>hits[i]===null)).map(o=>{
 let v=o.localToWorld(new T.Vector3(0,o===deer?.52:0,0)).project(camera)
 return [(1+v.x)*innerWidth/2,(1-v.y)*innerHeight/2]
})
if(navigator.xr){
 for(const type of ['immersive-ar','immersive-vr']){
 if(!await navigator.xr.isSessionSupported(type).catch(()=>false))continue
 $('xr').hidden=false
 $('xr').onclick=async()=>{
 try{
 const s=await navigator.xr.requestSession(type)
 renderer.xr.setReferenceSpaceType('local')
 scene.background=type==='immersive-ar'?null:new T.Color(0x081433)
 world.position.z=-1.55
 s.addEventListener('end',()=>{world.position.z=0;scene.background=sky;resize()})
 await renderer.xr.setSession(s)
 }catch{$('message').textContent='请检查 XR 权限'}
 }
 break
 }
 for(let i=0;i<2;i++){
 const hand=renderer.xr.getController(i)
 scene.add(hand)
 hand.add(new T.Line(new T.BufferGeometry().setFromPoints([new T.Vector3(),new T.Vector3(0,0,-2)]),new T.LineBasicMaterial({color:0xffdd87})))
 hand.addEventListener('select',()=>{ray.setFromXRController(hand);pick()})
 }
}
const {sin,cos,PI}=Math
const cv=document.createElement('canvas');cv.width=cv.height=64
const ctx=cv.getContext('2d'),g=ctx.createRadialGradient(32,32,0,32,32,32)
for(const [r,c] of [[0,'white'],[.1,'#fffacb'],[.22,'#ffb54a88'],[1,'#ff983300']])g.addColorStop(r,c)
ctx.fillStyle=g;ctx.fillRect(0,0,64,64)
function stars(n,s,parent){
 const pos=new T.BufferAttribute(new Float32Array(n*3),3)
 const geo=new T.BufferGeometry().setAttribute('position',pos)
 const cloud=new T.Points(geo,new T.PointsMaterial({map:new T.CanvasTexture(cv),size:s,blending:T.AdditiveBlending,transparent:true,depthWrite:false}))
 cloud.frustumCulled=false
 parent.add(cloud)
 return pos
}
const dust=stars(1300,.032,world),gold=stars(144,.064,world),bulbs=stars(70,.067,tree)
for(let i=0;i<70;i++){
 const u=i/70,r=.44*(1-u)+.04
 bulbs.setXYZ(i,r*cos(u*30),.13+.78*u,r*sin(u*30))
}
function ease(v){v=T.MathUtils.clamp(v,0,1);return v*v*(3-2*v)}
function pose(o,x,y,z,s,a=0){o.position.set(x,y,z);o.scale.setScalar(Math.max(.0001,s));o.rotation.y=a}
function render(time){
 swimMixer.setTime(time)
 const t=movie?Math.max(0,time-2.5):start===null?0:Math.max(0,time-start)
 if(movie)hits=[2,3.5,5].map(v=>v<=t?v:null)
 const finish=hits.includes(null)?0:t-Math.max(...hits)
 const age=i=>hits[i]===null?0:t-hits[i]
 coins.forEach((coin,i)=>{
 const k=(i+round)%3,u=t*(1.4+.3*k)+i,pop=ease((t-.25)/.55),hit=ease(age(i)/.55)
 pose(coin,((k-1)*.374+.061*sin(u))*pop*(1-hit),(k===1?.547:.238)*pop*(1-hit)-.24*(1-pop),.24+.125*(k-1)+.084*cos(u),.168*pop*(1-hit),.48*sin(u))
 coin.rotation.z=.3*sin(2*u)
 })
 const rise=ease(t/2.3),turn=ease(finish/4.1),h=ease((finish-3.45)/1.6),near=sin(turn*PI)
 const a=2*PI*turn+.19*sin(time),size=rise*(1+.12*near-.08*h)
 const x=-.31*(1-rise),y=-.62+.59*rise+.03*sin(time*1.6)+.09*near-.13*h,z=-.29+.31*rise+.12*near
 pose(boat,x,y,z,size,a)
 boat.rotation.z=.05*sin(time*2)
 pose(whale,0,-.372,0,.51)
 pose(tree,-.055,.012,0,.37*ease(age(1)/.75))
 pose(house,-.214,.059,.01,.205*ease(age(0)/.72),.38)
 const d=ease(t/2)
 pose(deer,d*(x+.113*size*cos(a)),(-.24+.02*sin(time*2))*(1-d)+d*(y-.022*size)+.35*sin(PI*d),.095*(1-d)+d*(z-.113*size*sin(a)),.49*(1-d)+.2*d*size,a+.22)
 pose(sled,.4*cos(t*1.65),.38+.08*sin(t*2.4)+.26*h,.27*sin(t*1.65),.12*ease(age(2)/.7),PI/2-t*1.65)
 for(let i=0;i<dust.count;i++){
 const v=(time*.084+i*.61803)%1
 dust.setXYZ(i,1.4*sin(i*23)+.05*cos(i+time),1.55-3.1*v,0.76*cos(13*i))
 }
 for(let i=0;i<gold.count;i++){
 const q=i/144*2*PI,b=q*3+time*1.2,r=.32+.13*rise+.32*sin(PI*ease(t/1.3))
 gold.setXYZ(i,(1-h)*r*cos(b)+h*.39*sin(q)**3,(1-h)*(.52*sin(q+time)+.1*cos(b))+h*(.259+.017*(13*cos(q)-5*cos(2*q)-2*cos(3*q)-cos(4*q))),.32*sin(b)*(1-h)+.08*h)
 }
 dust.needsUpdate=gold.needsUpdate=true
 if(!renderer.xr.isPresenting){
 let distance=Math.max(1.56,1.4/camera.aspect),look=0
 if(movie){
 distance=2.54
 if(time<2.5){distance=1.74-.31*time;look=.036*time}
 else if(time<7.6){distance=1.18+1.45*ease(t/2.6);look=.1*(1-rise)-.075*rise}
 else if(time<10.2){distance=1.42+.19*(time-7.6);look=.16;pan=-.34}
 else{pan=.12*(1-h);distance=2.4+.23*h}
 }else if(finish>5)$('message').textContent='鲸夜平安 · 本局 '+score+' 分 · 最高 '+best+' 分'
 camera.position.set(pan,.055,distance)
 camera.lookAt(0,look,0)
 }
 renderer.render(scene,camera)
}
if(movie)window.frame=t=>{pan=0;render(t);return renderer.domElement.toDataURL('image/jpeg',.96)}
else renderer.setAnimationLoop(ms=>render(ms/1000))

