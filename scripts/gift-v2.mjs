import fs from 'node:fs'
import {setTimeout as wait} from 'node:timers/promises'
const key=process.env.V2FUN_API_KEY
if(!key) throw Error('Missing V2FUN_API_KEY')
const dir='art/gift-v2/', idFile=dir+'task.id', out=dir+'gift.glb'
const path='3d_models/meshes'
async function api(route,body){
 const r=await fetch('https://api.v2fun.art/api/v1/'+route,{method:body?'POST':'GET',headers:{Authorization:'Bearer '+key,'Content-Type':'application/json'},body:body&&JSON.stringify(body),signal:AbortSignal.timeout(90000)})
 if(!r.ok)throw Error('HTTP '+r.status)
 return r.json()
}
if(fs.existsSync(out))process.exit()
if(!fs.existsSync(idFile)){
 await api('balance')
 fs.writeFileSync(idFile,'pending',{flag:'wx'})
 const t=await api(path,{input_image:'data:image/png;base64,'+fs.readFileSync(dir+'reference.png','base64'),model:'pro',with_texture:true,pbr_texture:true,hd_texture:true,options:{block:false}})
 if(!t.task_uuid)throw Error('missing id')
 fs.writeFileSync(idFile,t.task_uuid)
}
const id=fs.readFileSync(idFile,'utf8').trim()
if(id==='pending')throw Error('Check previous submission')
for(;;){
 const t=await api(path+'/'+id)
 console.log(t.status,t.progress)
 if(t.status==='FAILED')throw Error('generation failed')
 if(t.status==='COMPLETED'){
 const link=t.metadata.flatMap(m=>m.downloads||[]).find(d=>d.asset_path.endsWith('.glb')).download_url
 const r=await fetch(link)
 const b=Buffer.from(await r.arrayBuffer())
 if(!r.ok||b.toString('ascii',0,4)!=='glTF'||b.readUInt32LE(8)!==b.length)throw Error('invalid download')
 fs.writeFileSync(out,b)
 break
 }
 await wait(20000)
}
