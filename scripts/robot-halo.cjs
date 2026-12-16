const {NodeIO}=require('@gltf-transform/core')
const sharp=require('sharp')
;(async()=>{
 const io=new NodeIO(),dir='app/src/main/assets/'
 const doc=await io.read(dir+'lamp.glb'),n=384,pixels=Buffer.alloc(n*n*4)
 for(let i=0;i<n*n;i++){
  const x=(i%n+.5)*2/n-1,y=(Math.floor(i/n)+.5)*2/n-1,r=Math.hypot(x,y)
  const glow=140*Math.exp(-4*r*r)+85*Math.exp(-90*(r-.69)**2)
  const edge=180*Math.exp(-4800*(r-.69)**2)+100*Math.exp(-9500*(r-.75)**2)
  pixels.set([255,183+Math.min(50,.27*edge),67+Math.min(90,.45*edge),Math.min(255,(edge+glow)*Math.max(0,Math.min(1,(1-r)*9)))],i*4)
 }
 doc.getRoot().listTextures()[0].setImage(await sharp(pixels,{raw:{width:n,height:n,channels:4}}).png().toBuffer())
 await io.write(dir+'robotHalo.glb',doc)
})()
