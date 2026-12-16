const {NodeIO}=require('@gltf-transform/core')
const {ALL_EXTENSIONS}=require('@gltf-transform/extensions')
;(async()=>{
 const io=new NodeIO().registerExtensions(ALL_EXTENSIONS)
 for(const n of (process.argv.length>2?process.argv.slice(2):['tree','house','deer','sled','whale'])){
 const d=await io.read('web/models/'+n+'.glb')
 for(const m of d.getRoot().listMaterials())m.setEmissiveTexture(m.getBaseColorTexture()).setEmissiveFactor([1,.94,.87])
 await io.write('app/src/main/assets/'+n+'.glb',d)
 }
})()


