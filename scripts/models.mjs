import fs from 'node:fs'
fs.mkdirSync('logs',{recursive:true})
const dir='logs/',url='https://api.v2fun.art/api/v1/'
async function api(path,body){
 const r=await fetch(url+path,{headers:{Authorization:'Bearer '+process.env.V2FUN_API_KEY,'Content-Type':'application/json'},method:body?'POST':'GET',body:body&&JSON.stringify(body),signal:AbortSignal.timeout(60000)})
 if(!body && r.status===429){await new Promise(r=>setTimeout(r,120000));return api(path)};if(!r.ok)throw Error('HTTP '+r.status+' '+(await r.text()).replaceAll(process.env.V2FUN_API_KEY,'***').slice(0,160))
 return r.json()
}
const balance=async()=>console.log('balance',JSON.stringify(await api('balance')).slice(0,100))
await balance()
const models={
 deer:'adorable baby reindeer standing on four short legs facing forward, huge shiny dark eyes, tiny cream antlers, caramel fur white spots, red nose, chunky knitted red scarf with a little brass bell',
 house:'quaint alpine Christmas post office cottage, steep asymmetrical gabled roof covered with thick icing snow, chimney, red timber walls, glowing honey yellow mullioned windows, green arched door with wreath, garlands, snow on window sills',
 tree:'lush tiered sculpted evergreen Christmas tree, dense dark emerald boughs edged with snow, lavish red and gold spherical baubles, gold garland, large gold five pointed star on top, short trunk',
 sled:'Santa red lacquered ornate sleigh, curled golden runners and gold filigree trim, filled with a huge sack and jewel colored wrapped presents, no people or animals'}
const path='3d_models/meshes'
for(const [name,s] of Object.entries(models)){
 let file=dir+name+'.id'
 if(fs.existsSync(file))continue
 fs.writeFileSync(file,'pending')
 const t=await api(path,{prompt:s+'. Single isolated full object. Luxury handcrafted painted resin Christmas village collectible, intricate storybook details, saturated colors, clean silhouette, no base, no lettering.',model:'pro',with_texture:true,pbr_texture:true,hd_texture:true,options:{block:false}})
 if(!t.task_uuid)throw Error('missing id')
 fs.writeFileSync(file,t.task_uuid);console.log(name,'submitted')
}
for(let i=0;i<100;i++){
 let done=true
 for(const name of Object.keys(models)){
 const out=dir+name+'.glb'
 if(fs.existsSync(out))continue
 await new Promise(r=>setTimeout(r,12000));const t=await api(path+'/'+fs.readFileSync(dir+name+'.id','utf8'))
 console.log(name,t.status,t.progress)
 if(t.status==='FAILED')continue
 if(t.status!=='COMPLETED'){done=false;continue}
 const link=t.metadata.flatMap(m=>m.downloads||[]).find(d=>d.asset_path.endsWith('.glb')).download_url
 const r=await fetch(link);if(!r.ok)throw Error('download '+r.status)
 const b=Buffer.from(await r.arrayBuffer());if(b.toString('ascii',0,4)!=='glTF')throw Error('format')
 fs.writeFileSync(out,b)
 }
 if(done)break
 await new Promise(r=>setTimeout(r,16000))
}
await balance()
