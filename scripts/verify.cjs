const p=require('puppeteer-core')
;(async()=>{
const b=await p.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true,args:['--enable-webgl','--ignore-gpu-blocklist','--enable-unsafe-swiftshader']})
try{
const page=await b.newPage()
page.on('pageerror',e=>console.error(e.message.slice(0,180)))
await page.setViewport({width:390,height:844})
await page.goto(require('url').pathToFileURL(process.cwd()+'/release/Whale/Northlight.html').href)
await page.waitForFunction('window.targets!==undefined')
await page.click('#sound')
await new Promise(r=>setTimeout(r,520))
for(const [x,y] of await page.evaluate(()=>targets()))await page.mouse.click(x,y)
for(let i=0;i<3;i++){
 await new Promise(r=>setTimeout(r,i?850:1850))
 const [x,y]=await page.evaluate(()=>targets()[0])
 await page.mouse.click(x,y)
 console.log(await page.evaluate(()=>document.body.innerText))
}
await page.click('#reset')
console.log(await page.evaluate(()=>document.body.innerText))
}finally{await b.close()}
})()

