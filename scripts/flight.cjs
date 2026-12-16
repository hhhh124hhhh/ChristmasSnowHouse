const puppeteer=require('puppeteer-core'),fs=require('fs')
;(async()=>{
const browser=await puppeteer.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--enable-webgl','--ignore-gpu-blocklist','--allow-file-access-from-files','--enable-unsafe-swiftshader']})
try{
const page=await browser.newPage()
page.on('pageerror',console.error)
page.on('console',msg=>console.log(msg.text().slice(0,180)))
const url=require('url').pathToFileURL(process.cwd()+'/web/index.html').href
const test=process.argv[2]!=='film'
if(test){
 await page.setViewport({width:1100,height:680})
 await page.goto(url)
 await page.waitForFunction('window.targets!==undefined')
 await new Promise(r=>setTimeout(r,650))
 await page.screenshot({path:'logs/game.jpg'})
 for(const [x,y] of await page.evaluate(()=>targets())){await page.mouse.click(x,y);await new Promise(r=>setTimeout(r,220))}
 console.log(await page.evaluate(()=>document.body.innerText))
 await page.setViewport({width:390,height:844})
 await new Promise(r=>setTimeout(r,800))
 await page.screenshot({path:'logs/mobile.jpg'})
}
await page.setViewport({width:test?360:720,height:test?640:1280})
await page.goto(url+'?film')
await page.waitForFunction('window.frame!==undefined')
fs.mkdirSync('logs/flightframes',{recursive:true})
for(const i of test?[0,2.4,4.5,5.1,6,7.5,8.4,10,12,14]:Array.from({length:480},(_,i)=>i)){
 const data=await page.evaluate(t=>window.frame(t),test?i:i/30)
 fs.writeFileSync(test?'logs/shot'+i+'.jpg':'logs/flightframes/'+String(i).padStart(4,'0')+'.jpg',Buffer.from(data.split(',')[1],'base64'))
 if(i%30===0)console.log(i,Date.now())
}
}finally{await browser.close()}
})()

