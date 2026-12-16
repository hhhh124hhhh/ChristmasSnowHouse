const fs=require('fs')
const {NodeIO,getBounds}=require('@gltf-transform/core')
const {ALL_EXTENSIONS}=require('@gltf-transform/extensions')
const {dedup,weld,simplify,textureCompress,prune}=require('@gltf-transform/functions')
const {MeshoptSimplifier}=require('meshoptimizer')
const sharp=require('sharp')
async function run(){
 await MeshoptSimplifier.ready
 const io=new NodeIO().registerExtensions(ALL_EXTENSIONS)
 fs.mkdirSync('app/src/main/assets',{recursive:true})
 for(const name of (process.argv.length>2?process.argv.slice(2):['tree','house','deer','sled','whale'])){
 const src='logs/'+name+'.glb'
 if(!fs.existsSync(src))continue
 const doc=await io.read(src),root=doc.getRoot(),scene=root.listScenes()[0]
 await doc.transform(dedup(),weld())
 const count=()=>root.listMeshes().flatMap(m=>m.listPrimitives()).reduce((a,p)=>a+p.getIndices().getCount()/3,0)
 console.log(name,count(),getBounds(scene))
 await doc.transform(simplify({simplifier:MeshoptSimplifier,ratio:Math.min(1,36000/count()),error:0.012}),textureCompress({encoder:sharp,targetFormat:'jpeg',resize:[1536,1536],quality:90}),prune())
 const {min,max}=getBounds(scene),s=1/(max[1]-min[1])
 const pivot=doc.createNode('Snowline').setScale([s,s,s]).setTranslation([-(max[0]+min[0])*s/2,-min[1]*s,-(max[2]+min[2])*s/2])
 for(const child of scene.listChildren())pivot.addChild(child)
 scene.addChild(pivot)
 console.log(count(),getBounds(scene))
 const dest='web/models/'+name+'.glb'
 await io.write(dest,doc)
 fs.copyFileSync(dest,'app/src/main/assets/'+name+'.glb')
 }
}
run()


