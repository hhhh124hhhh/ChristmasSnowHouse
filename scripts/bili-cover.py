from PIL import Image,ImageDraw,ImageFont
import numpy as np,subprocess
def text(x,y,s,size,c,f):
    draw.text((x,y),s,fill=c,font=ImageFont.truetype('C:/Windows/Fonts/'+f,size),anchor='lm')
layer=Image.new('RGBA',(1920,1080),(7,17,33,255))
layer.putalpha(Image.fromarray(np.tile(np.interp(np.arange(1920),[0,480,650,817,990],[255,255,255,208,0]).astype('uint8'),(1080,1))))
draw=ImageDraw.Draw(layer)
g='#ffd690'
text(115,251,'PICO    /    MR  手势游戏',46,g,'msyhbd.ttc')
draw.line((115,324,609,324),fill='#be9958',width=3)
text(100,466,'客厅里的',137,'#fff6dd','msyhbd.ttc')
text(93,668,'圣诞鲸鱼',166,g,'msyhbd.ttc')
text(113,860,'鲸夜平安   ·   完整试玩',56,'#f3f5fb','msyh.ttc')
layer.save('logs/bili-title.png')
subprocess.run(['ffmpeg','-v','error','-y','-ss','55.35','-i','logs/bili-dock.mp4','-i','logs/bili-title.png','-filter_complex','[0:v]scale=1268:1266,crop=1268:1080:0:146,eq=saturation=1.18:gamma=1.12,pad=1920:1080:652:0[bg];[bg][1:v]overlay','-frames:v','1','-q:v','2','release/Bilibili/Cover-V2.jpg'],check=True)
