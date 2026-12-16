const p=require('puppeteer-core')
;(async()=>{
const b=await p.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--enable-webgl','--ignore-gpu-blocklist','--enable-unsafe-swiftshader']})
try{
const page=await b.newPage()
page.on('pageerror',e=>console.error(e.message.slice(0,180)))
await page.setViewport({width:390,height:844})
await page.goto(require('url').pathToFileURL(process.cwd()+'/release/Toyverse/Toyverse.html').href,{timeout:90000})
await page.waitForFunction("document.getElementById('message').innerText.includes('轻触')")
await page.screenshot({path:'logs/webgift.jpg'})
await page.mouse.click(199,431)
await new Promise(r=>setTimeout(r,3100))
await page.screenshot({path:'logs/webwhale.jpg'})
for(let i=0;i<5;i++){
await page.mouse.move(242,500);await page.mouse.down()
await page.mouse.move(218,390,{steps:3});await page.mouse.up()
await new Promise(r=>setTimeout(r,1100))
console.log(await page.$eval('#score',e=>e.textContent))
}
await page.screenshot({path:'logs/webtoy.jpg'})
}finally{await b.close()}
})()
