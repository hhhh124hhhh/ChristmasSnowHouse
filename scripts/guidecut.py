from pathlib import Path
import subprocess
p=Path('release/Guide')
ass=Path('scripts/orbit.ass').read_text(encoding='utf-8-sig').split("Dialogue:")[0].replace("20,20,248","20,20,223").replace("30,30,254","30,30,262")
def stamp(t):return '0:00:%05.2f'%t
def line(a,b,style,s):return f'Dialogue: 0,{stamp(a)},{stamp(b)},{style},,0,0,0,,{{\\fad(70,80)}}{s}\n'
ass+=line(0,32,'Small','PICO 模拟器实录   /   模拟客厅 · 合成手势')
for a,b,title,note in [
 (0,2,'看向礼盒','等金色光环亮满'),
 (2,6.85,'跟着金色的手做','捏住左右两个金环，向外拉'),
 (6.85,10,'你把它叫醒了','给它喂颗星星吧'),
 (10,14.65,'伸手捏住星星','拇指和食指轻轻合拢'),
 (14.65,16.3,'沿光点往上抛','抬手，再松开'),
 (16.3,19.1,'星鲸背上长出了森林','换只手，点亮雪屋'),
 (19.1,22.3,'试试双手一起抛','两颗星，同时松手'),
 (22.3,27.5,'礼物开始自己组装了','最后一块，咔哒！'),
 (27.5,32,'午夜玩具奇境','转头找找，鲸鱼游到哪了？')]:
 ass+=line(a,b,'Head',title)+line(a,b,'Note',note)
Path('logs/guide.ass').write_text(ass,encoding='utf8')
graph="[0:v]trim=end_frame=1050,select='lt(n,396)+gte(n,486)',setpts=N/(30*TB),crop=1216:1216:6:50,scale=1080:1080,setsar=1,eq=saturation=1.1:gamma=1.045,split=2[a][b];[a]scale=240:240,boxblur=22:2,scale=1920:1920,crop=1080:1920,eq=brightness=-.155[bg];[bg][b]overlay=0:400,subtitles=logs/guide.ass,format=yuv420p[v]"
subprocess.run(['ffmpeg','-y','-loglevel','error','-i',p/'PICO-Raw.mp4','-i','logs/guide.wav','-filter_complex',graph,'-map','[v]','-map','1:a','-c:v','libx264','-preset','veryfast','-crf','16','-c:a','aac','-b:a','192k','-movflags','+faststart',p/'Guide.mp4'],check=True)
