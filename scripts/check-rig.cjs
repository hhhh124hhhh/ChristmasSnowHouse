const assert=require('node:assert/strict')
const {NodeIO}=require('@gltf-transform/core')
const io=new NodeIO()
;(async()=>{
 const read=async n=>(await io.read('app/src/main/assets/'+n+'.glb')).getRoot()
 const whale=await read('leviathan'),robot=await read('clockwork')
 const animation=whale.listAnimations()[0]
 assert.equal(animation.listChannels().length,9)
 assert.equal(whale.listSkins()[0].listJoints().length,9)
 for(const channel of animation.listChannels()){
  const a=channel.getSampler().getOutput()
  const frames=Array.from({length:a.getCount()},(_,i)=>a.getElement(i,[]))
  const index=whale.listSkins()[0].listJoints().indexOf(channel.getTargetNode())
  assert.equal(frames.some(f=>Math.abs(f[0])+Math.abs(f[2])>.008),index>=2&&index<=6)
  assert(frames[0].every((v,k)=>Math.abs(v-frames.at(-1)[k])<.00001))
 }
 const weights=whale.listMeshes()[0].listPrimitives()[0].getAttribute('WEIGHTS_0')
 for(let i=0;i<weights.getCount();i++)assert(Math.abs(weights.getElement(i,[]).reduce((a,b)=>a+b)-1)<1e-5)
 // Evaluate the planar joint chain and skin all vertices over one full loop.
 const mesh=whale.listMeshes()[0].listPrimitives()[0]
 const pos=mesh.getAttribute('POSITION'),ids=mesh.getAttribute('JOINTS_0')
 const bones=whale.listSkins()[0].listJoints().slice(0,7)
 const bind=bones.map(b=>b.getWorldMatrix().slice(12,14))
 const tracks=bones.map(b=>animation.listChannels().find(c=>c.getTargetNode()===b).getSampler().getOutput())
 let drift=0,low=0,high=0
 for(let frame=0;frame<tracks[0].getCount();frame++){
  const chain=[]
  for(const [k,b] of bones.entries()){
   const [x,y]=b.getTranslation(),parent=chain[k-1]
   const q=tracks[k].getElement(frame,[])
   const a=(parent?.a||0)+2*Math.atan2(q[2],q[3])
   const [cx,cy]=parent?parent.point(...bind[k]):[x,y]
   chain.push({a,point:(u,v)=>[cx+(u-bind[k][0])*Math.cos(a)-(v-bind[k][1])*Math.sin(a),
                                cy+(u-bind[k][0])*Math.sin(a)+(v-bind[k][1])*Math.cos(a)]})
  }
  for(let i=0;i<pos.getCount();i++){
   const [x,y]=pos.getElement(i,[]),w=weights.getElement(i,[]),j=ids.getElement(i,[])
   let dx=0,dy=0
   for(let k=0;k<4;k++)if(w[k]){
    const [u,v]=chain[j[k]].point(x,y)
    dx+=w[k]*(u-x);dy+=w[k]*(v-y)
   }
   if(x*.51<=.272)drift=Math.max(drift,Math.hypot(dx,dy))
   if(x>1.05){low=Math.min(low,dy);high=Math.max(high,dy)}
  }
 }
 console.log({drift,low,high})
 assert(drift<1e-6 && low<-.05 && high>.05)
 const count=r=>r.listMeshes().reduce((a,m)=>a+m.listPrimitives()[0].getIndices().getCount(),0)
 assert.equal(count(robot),count(await read('bot')))
 assert.equal(robot.listNodes().filter(n=>/^Tin[0-8]$/.test(n.getName())).length,9)
 console.log('Loop and weights OK:',weights.getCount(),'vertices. Robot triangles preserved:',count(robot)/3)
})()
