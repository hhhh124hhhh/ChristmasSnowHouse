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
const [parcel,bow,bot,train,rail,dial,village]=await Promise.all(['parcel','bow','bot','train','rail','orrery','village'].map(n=>loader.loadAsync('models/'+n+'.glb').then(r=>r.scene)))
boat.add(deer,village)
for(const toy of [train,bot])toy.traverse(o=>{if(o.isMesh){o.material.emissiveMap=o.material.map;o.material.emissive.setRGB(.48,.44,.39)}})
const gifts=Array.from({length:6},()=>[parcel.clone(),bow.clone()])
const coins=[star,star.clone()]
world.add(...coins,...gifts.flat(),bot,train,rail,dial)
let open=null,start=null,hits=[],score=0,held=null,ended=false
const now=()=>performance.now()*.001
const ray=new T.Raycaster()
function reset(){
 open=start=held=null;hits=[];score=0;ended=false
 $('reset').hidden=true
 $('score').textContent='✦'
 $('message').textContent='轻触拆开午夜礼物'
}
reset()
$('reset').onclick=reset
const canvas=renderer.domElement
function pointer(e){
 ray.setFromCamera(new T.Vector2(e.clientX/innerWidth*2-1,1-e.clientY/innerHeight*2),camera)
 return ray.ray.intersectPlane(new T.Plane(new T.Vector3(0,0,1),-.45),new T.Vector3())
}
canvas.onpointerdown=e=>{
 if(open===null){open=now();sound(true);return}
 if(ended||held||now()-open<2)return
 const p=pointer(e)
 const c=coins.find(o=>p.distanceTo(o.position)<.145&&!o.userData.fly)
 if(c){canvas.setPointerCapture(e.pointerId);held={c,p,point:p,id:e.pointerId};start??=now()}
}
canvas.onpointermove=e=>{if(held?.id===e.pointerId)held.point=pointer(e)}
canvas.onpointercancel=()=>held=null
canvas.onpointerup=e=>{
 if(held?.id!==e.pointerId)return
 const {c,p}=held,q=pointer(e)
 c.userData.fly={from:q,at:now(),good:q.y-p.y>.13&&Math.abs(q.x-p.x)<.58}
 held=null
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
 const age=open===null?-1:time-open
 const t=start===null?0:time-start
 const rise=ease((age-.17)/1.93),h=ease((t-45)/1.5)
 const growth=i=>hits.length<i?0:ease((time-hits[i-1])/.7)
 const x=.15*sin(time*1.4),y=.08+.055*sin(time*1.9)
 pose(dial,0,.03,-.55,.76,time*.01)
 dial.rotation.y=0;dial.rotation.z=time*.05
 gifts.forEach(([box,lid],i)=>{
 const up=i?growth(i):ease(age/.58),s=i?.125*(1-up):.4*(1-ease((age-.75)/.55))
 const X=i?(i-3)*.25:0,Y=i?-.49:-.045-.25*up,Z=i?0:.35
 pose(box,X,Y,Z,s,.24*sin(time+i))
 pose(lid,X+.35*up,Y+s*.47+.5*up,Z,s*(1-up),box.rotation.y)
 lid.rotation.z=-2*up
 })
 pose(boat,x*rise,y*rise+.15*sin(PI*rise),0,rise+.23*sin(PI*rise),.24*sin(time))
 boat.rotation.z=.075*sin(time*2)
 pose(whale,0,-.372,0,.51)
 pose(tree,-.055,.058,0,.37*growth(1))
 pose(house,-.214,.097,.01,.205*growth(2),.38)
 pose(village,0,0,0,growth(1))
 pose(deer,.125,.007,.03,.2*growth(1),.22)
 pose(sled,.4*cos(t*1.65),.38+.08*sin(t*2.4),.27*sin(t*1.65),.12*growth(5),PI/2-t*1.65)
 pose(rail,0,-.55,0,.71*growth(3))
 pose(train,.632*sin(t),-.55,.632*cos(t),.16*growth(3),t)
 pose(bot,-.47,-.53+.06*Math.abs(sin(4*t)),.2,.32*growth(4),.4)
 if(t>=45&&!ended){ended=true;held=null;$('reset').hidden=false}
 coins.forEach((c,i)=>{
 const f=c.userData.fly
 if(held?.c===c)c.position.copy(held.point)
 else if(f){
 const u=ease((time-f.at)/.55)
 c.position.copy(f.from).lerp(f.good?new T.Vector3(x-.2,y,0):new T.Vector3(0,-1,0),u)
 c.position.y+=.16*sin(PI*u)
 if(u===1){if(f.good&&!ended){hits.push(time);score+=100*Math.min(5,hits.length)}delete c.userData.fly}
 }else pose(c,(i?1:-1)*.15+.038*sin(2*time+i),-.25+.03*cos(2*time+i),.45,ended?0:.112*ease((age-1.6)/.5),.3*sin(time))
 })
 if(open!==null){
 $('message').textContent=ended?'圣诞快乐 · 共投喂 '+hits.length+' 颗星':age<2?'小心，别惊醒它…':'按住金星，向上抛给鲸鱼'
 $('score').textContent=Math.max(0,Math.ceil(45-t))+'s · '+score
 }
 for(let i=0;i<dust.count;i++){
 const v=(time*.084+i*.61803)%1
 dust.setXYZ(i,1.4*sin(i*23)+.05*cos(i+time),1.55-3.1*v,0.76*cos(13*i))
 }
 for(let i=0;i<gold.count;i++){
 const q=i/144*2*PI,b=q*3+time*1.2,r=.32+.13*rise+.32*sin(PI*ease(t/1.3))
 gold.setXYZ(i,(1-h)*r*cos(b)+h*.39*sin(q)**3,(1-h)*(.52*sin(q+time)+.1*cos(b))+h*(.259+.017*(13*cos(q)-5*cos(2*q)-2*cos(3*q)-cos(4*q))),.32*sin(b)*(1-h)+.08*h)
 }
 dust.needsUpdate=gold.needsUpdate=true

 camera.position.set(0,.09,Math.max(2.03,1.69/camera.aspect))
 camera.lookAt(0,-.015,0)
 renderer.render(scene,camera)
}
renderer.setAnimationLoop(()=>render(now()))

