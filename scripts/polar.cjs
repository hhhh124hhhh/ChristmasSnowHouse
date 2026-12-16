const sharp=require("sharp")
let seed=145
function r(){return (seed=seed*16807%2147483647)/2147483647}
let svg='<svg width="4096" height="2048" xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="#02071a"/><stop offset=".36" stop-color="#081434"/><stop offset=".54" stop-color="#254476"/><stop offset=".72" stop-color="#0b1935"/><stop offset="1" stop-color="#030c20"/></linearGradient><linearGradient id="glow" x2="0" y2="1"><stop stop-color="#3d226f" stop-opacity="0"/><stop offset=".7" stop-color="#05c9da" stop-opacity=".32"/><stop offset=".94" stop-color="#4dffca" stop-opacity=".73"/><stop offset="1" stop-color="#69ddef" stop-opacity="0"/></linearGradient></defs><rect width="4096" height="2048" fill="url(#sky)"/>'
for(let x=0;x<4096;x+=3){
 let a=x*Math.PI/2048,y=812+66*Math.sin(a*13)+34*Math.cos(a*24)
 svg+='<rect x="'+x+'" y="'+(y-310)+'" width="4" height="310" fill="url(#glow)" opacity="'+(.31+r()*.42)+'"/>'
}
for(let i=0;i<9000;i++)svg+='<circle fill="white" opacity="'+r()+'" cx="'+r()*4096+'" cy="'+r()*1800+'" r="'+(.34+r()**5*1.9)+'"/>'
sharp(Buffer.from(svg+'</svg>')).png().toFile('logs/polar.png')
