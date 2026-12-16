const {NodeIO}=require('@gltf-transform/core')
const {prune}=require('@gltf-transform/functions')
const io=new NodeIO(),dir='app/src/main/assets/'
async function build(name){
 const d=await io.read(dir+name+'.glb'),root=d.getRoot(),scene=root.listScenes()[0],n=root.listNodes().find(n=>n.getMesh()),m=n.getWorldMatrix()
 const p=n.getMesh().listPrimitives()[0],pos=p.getAttribute('POSITION')
 for(let i=0;i<pos.getCount();i++)pos.setElement(i,pos.getElement(i,[]).map((v,j)=>v*m[0]+m[j+12]))
 scene.addChild(n)
 n.setTranslation([0,0,0]).setScale([1,1,1])
 const acc=(type,list,A=Float32Array)=>d.createAccessor().setBuffer(root.listBuffers()[0]).setType(type).setArray(new A(list))
 if(name==='bot'){
  const chunks=Array.from({length:9},()=>[]),idx=p.getIndices().getArray()
  for(let i=0;i<idx.length;i+=3){
   const tri=idx.slice(i,i+3)
   let x=0,y=0
   for(let id of tri){const v=pos.getElement(id,[]);x+=v[0]/3;y+=v[1]/3}
   const side=x>0?1:0
   const k=y>.625?1:Math.abs(x)>.193?(y>.39?2:4)+side:y<.235?6+side:y<.29?8:0
   chunks[k].push(...tri)
  }
  chunks.forEach((ids,i)=>{
   const piece=p.clone().setIndices(acc('SCALAR',ids,Uint32Array))
   scene.addChild(d.createNode('Tin'+i).setMesh(d.createMesh('plate'+i).addPrimitive(piece)))
  })
  scene.removeChild(n)
 }else{
  const skin=d.createSkin('Tide'),anim=d.createAnimation('Swim')
  const frames=Array.from({length:61},(_,i)=>i/30)
  const input=acc('SCALAR',frames),inv=[]
  const anchors=[[-.55,.72,0],[-.18,.63,0],[.11,.56,0],[.36,.50,0],[.58,.49,0],[.78,.58,0],[.93,.75,0],[-.39,.46,.19],[-.39,.46,-.19]]
  anchors.forEach(([x,y,z],i)=>{
   const joint=d.createNode('spine'+i)
   const parent=i>6?0:i-1
   const [X,Y,Z]=anchors[parent]||[0,0,0]
   joint.setTranslation([x-X,y-Y,z-Z])
   if(i===0){scene.addChild(joint);skin.setSkeleton(joint)}
   else skin.listJoints()[parent].addChild(joint)
   skin.addJoint(joint)
   inv.push(1,0,0,0,0,1,0,0,0,0,1,0,-x,-y,-z,1)
   const keys=frames.flatMap(t=>{
    const a=Math.PI*t
    const r=[.019,.052,.115,.167,.197,.24,.33,.38,-.38][i]*Math.sin(a-.69*i)
    return i>6?[Math.sin(r/2),0,0,Math.cos(r/2)]:[0,0,Math.sin(r/2),Math.cos(r/2)]
   })
   const s=d.createAnimationSampler().setInput(input).setOutput(acc('VEC4',keys))
   anim.addSampler(s).addChannel(d.createAnimationChannel().setTargetNode(joint).setTargetPath('rotation').setSampler(s))
  })
  const joints=[],weights=[]
  for(let i=0;i<pos.getCount();i++){
   const [x,y,z]=pos.getElement(i,[])
   let k=0
   while(k<5&&anchors[k+1][0]<x)k++
   const clamp=v=>Math.max(0,Math.min(1,v))
   const u=clamp((x-anchors[k][0])/(anchors[k+1][0]-anchors[k][0]))
   const f=x<.1?clamp((.49-y)*5)*clamp((Math.abs(z)-.14)*7):0
   joints.push(k,k+1,z>0?7:8,0);weights.push((1-u)*(1-f),u*(1-f),f,0)
  }
  p.setAttribute('JOINTS_0',acc('VEC4',joints,Uint16Array)).setAttribute('WEIGHTS_0',acc('VEC4',weights))
  skin.setInverseBindMatrices(acc('MAT4',inv));n.setSkin(skin)
  require("./swim.cjs")(root)
 }
 await d.transform(prune())
 await io.write(dir+(name==='bot'?'clockwork':'leviathan')+'.glb',d)
}
build('bot').then(()=>build('whale'))
