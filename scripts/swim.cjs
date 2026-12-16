const {NodeIO}=require('@gltf-transform/core')

// Angular frequency (rad/s), rotation gain, and normalized nose-to-tail onset.
const swimSpeed=1.4, tailAmplitude=1.0, maskStart=0.5
const smooth=t=>{t=Math.max(0,Math.min(1,t));return t*t*(3-2*t)}

function tuneSwim(root){
 const skin=root.listSkins()[0], joints=skin.listJoints()
 const clip=root.listAnimations().find(a=>a.getName()==='Swim')
 const p=root.listMeshes()[0].listPrimitives()[0]
 const pos=p.getAttribute('POSITION'), ids=p.getAttribute('JOINTS_0'), weights=p.getAttribute('WEIGHTS_0')
 const lo=pos.getMin([]), hi=pos.getMax([]), span=hi.map((v,i)=>v-lo[i])
 const axis=span.indexOf(Math.max(...span))
 // Compare cross-section depth near each end. The narrow peduncle is aft.
 function depth(u){
  let a=Infinity,b=-Infinity
  for(let i=0;i<pos.getCount();i++){
   const v=pos.getElement(i,[])
   if(Math.abs((v[axis]-lo[axis])/span[axis]-u)<.035){a=Math.min(a,v[1]);b=Math.max(b,v[1])}
  }
  return b-a
 }
 const sign=depth(.8)<depth(.2)?1:-1
 if(axis!==0||sign!==1||joints.length!==9)throw Error('Unexpected Tide rig orientation or topology')
 const spine=joints.slice(0,7).map(j=>j.getWorldMatrix()[12])
 for(let i=0;i<pos.getCount();i++){
  const [x]=pos.getElement(i,[])
  const u=(x-lo[axis])/span[axis]
  // Village extends to +0.272 in island space, whale scale is 0.51.
  const w=smooth((u-maskStart)/(1-maskStart))*smooth((x-.272/.51)/.31)
  let k=2
  while(k<5&&x>spine[k+1])k++
  const f=Math.max(0,Math.min(1,(x-spine[k])/(spine[k+1]-spine[k])))
  ids.setElement(i,[0,k,k+1,1])
  weights.setElement(i,[1-w,w*(1-f),w*f,0])
 }
 // Local rotations accumulate down the chain. Root and pectorals stay at rest.
 for(const channel of clip.listChannels()){
  const k=joints.indexOf(channel.getTargetNode()), s=channel.getSampler()
  const times=s.getInput(), keys=s.getOutput()
  for(let i=0;i<times.getCount();i++){
   const phase=2*Math.PI*i/(times.getCount()-1)
   const angle=tailAmplitude*[0,0,.078,.12,.165,.21,.24,0,0][k]*Math.sin(phase-.8*(k-2))
   times.setScalar(i,phase/swimSpeed)
   keys.setElement(i,[0,0,Math.sin(angle/2),Math.cos(angle/2)])
  }
 }
}
module.exports=tuneSwim
if(require.main===module)(async()=>{
 const io=new NodeIO()
 for(const path of ['app/src/main/assets/leviathan.glb','web/models/leviathan.glb']){
  const doc=await io.read(path)
  tuneSwim(doc.getRoot())
  await io.write(path,doc)
 }
})()
