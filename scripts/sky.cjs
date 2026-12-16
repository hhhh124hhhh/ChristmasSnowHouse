const sharp=require('sharp')
const w=4096,h=2048,b=Buffer.alloc(w*h*3)
let seed=152
const r=()=> (seed=seed*16807%2147483647)/2147483647
for(let x=0;x<w;x++){
 const a=2*Math.PI*x/w,k=.6+.16*Math.sin(148*a)+.14*r(),line=831+52*Math.sin(10*a)+23*Math.cos(19*a)
 for(let y=0;y<h;y++){
 const u=(line-y)/220,f=k*Math.exp(-Math.max(0,u)*2.3-Math.max(-u,0)*18),v=Math.exp(-(((y-1080)/301)**2))
 const p=(y*w+x)*3
 b[p]=6+19*v+f*42;b[p+1]=13+38*v+f*197;b[p+2]=39+60*v+f*161
 }
}
for(let i=0;i<6500;i++){
 const x=Math.floor(r()*(w-4))+2,y=Math.floor(r()*1650)+2,L=r()*170
 for(let j=-1;j<2;j++)for(let k=-1;k<2;k++)for(let t=0;t<3;t++){
 const p=((y+j)*w+x+k)*3+t
 b[p]=Math.min(255,b[p]+L/(1+3*(j*j+k*k)))
 }
}
sharp(b,{raw:{width:w,height:h,channels:3}}).png().toFile('logs/polar-fast.png')
