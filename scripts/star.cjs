const {Document,NodeIO}=require('@gltf-transform/core')
const doc=new Document(),buf=doc.createBuffer(),mesh=doc.createMesh()
const point=i=>{const r=i%2?.245:.55,a=Math.PI*(.5+i/5);return [r*Math.cos(a),r*Math.sin(a),0]}
for(let j=0;j<2;j++){
 const pos=[],normal=[]
 for(let i=j;i<10;i+=2)for(const k of [-1,1]){
 const a=point(i),b=point(i+1),c=[0,0,.17*k]
 const x=(b[1]-a[1])*c[2],y=(a[0]-b[0])*c[2],z=a[0]*b[1]-a[1]*b[0],l=Math.hypot(x,y,z)
 pos.push(...(k>0?a:b),...(k>0?b:a),...c)
 for(let m=0;m<3;m++)normal.push(k*x/l,k*y/l,k*z/l)
 }
 const acc=v=>doc.createAccessor().setBuffer(buf).setType('VEC3').setArray(new Float32Array(v))
 const col=j?[1,.36,.016]:[1,.84,.18]
 mesh.addPrimitive(doc.createPrimitive().setAttribute('POSITION',acc(pos)).setAttribute('NORMAL',acc(normal)).setMaterial(doc.createMaterial().setBaseColorFactor([...col,1]).setEmissiveFactor(col)))
}
doc.createScene().addChild(doc.createNode().setMesh(mesh))
new NodeIO().write('web/models/star.glb',doc)
