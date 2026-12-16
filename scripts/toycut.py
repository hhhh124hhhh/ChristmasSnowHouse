from pathlib import Path
import subprocess
out=Path("release/Toyverse")
# in frame, duration, crop rectangle, title, footer
wide=(1060,1216,90,52)
cuts=[
(0,105,(932,1070,165,140),'礼盒里怎么会有鲸鱼？','盯住礼盒，等它自己打开'),
(257,90,(936,1074,272,116),'它吃什么？','右手捏住星星，往上一抛'),
(348,78,(942,1082,24,116),'鲸背上长出一座雪屋','第二颗星，解锁圣诞小屋'),
(427,108,wide,'两只手，一起抛','火车和机器人一起醒了'),
(653,45,(770,884,186,380),'沙发前通车了','还有个跳舞的发条机器人'),
(681,96,wide,'它从身后游回来了','每隔 15 秒，星鲸绕我游一圈'),
(860,60,wide,'再来一次双星！','双手合击  ✦  连击加分'),
(1678,78,wide,'午夜玩具奇境','圣诞快乐，愿你一直相信童话')]
ass=Path("scripts/orbit.ass").read_text(encoding="utf-8-sig").split('Dialogue:')[0].replace('20,20,248','20,20,185').replace('30,30,123','30,30,103').replace('30,30,254','30,30,247')
def stamp(f):return '0:00:%05.2f'%(f/30)
ass+="Dialogue: 0,0:00:00.00,0:00:22.00,Small,,0,0,0,,PICO 模拟器实录   /   模拟客厅 · 合成手势\n"
graph='[0:v]split=8'+''.join('[s%d]'%i for i in range(8))+';'
f=0
for i,(start,d,(w,h,x,y),head,note) in enumerate(cuts):
 graph+=f'[s{i}]trim=start_frame={start}:end_frame={start+d},setpts=PTS-STARTPTS,crop={w}:{h}:{x}:{y},scale=1080:1240,setsar=1[c{i}];'
 for style,msg in [('Head',head),('Note',note)]:
  ass+=f'Dialogue: 0,{stamp(f)},{stamp(f+d)},{style},,0,0,0,,{{\\fad(65,95)}}{msg}\n'
 f+=d
assert f==660
Path('logs/toy.ass').write_text(ass,encoding='utf8')
graph+=''.join('[c%d]'%i for i in range(8))+'concat=n=8:v=1:a=0,eq=saturation=1.17:gamma=1.065,split=2[p][q];[p]scale=270:310,boxblur=26:2,scale=1672:1920,crop=1080:1920,eq=brightness=-0.145:saturation=0.75[bg];[bg][q]overlay=0:306,subtitles=logs/toy.ass,format=yuv420p[v]'
subprocess.run(['ffmpeg','-y','-loglevel','error','-i',out/'PICO-Raw.mp4','-i','logs/orbit.wav','-filter_complex',graph,'-map','[v]','-map','1:a','-c:v','libx264','-preset','veryfast','-crf','16','-c:a','aac','-b:a','192k','-movflags','+faststart',out/'Toyverse.mp4'],check=True)
