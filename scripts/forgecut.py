from pathlib import Path
import subprocess
out=Path("release/Forge")
# in frame, duration, crop rectangle, title, footer
wide=(1060,1216,90,52)
cuts=[
(24,108,(1008,1158,122,96),'我拆出了一头鲸','圣诞礼物，怎么还会游？'),
(140,60,(810,930,232,188),'它把客厅当成了海','看右边的尾鳍'),
(297,90,(950,1090,266,106),'它只吃星星','捏住  ·  抬手  ·  松开'),
(470,78,wide,'双手一起喂呢？','藏在礼盒里的零件飞出来了'),
(548,75,(960,1102,140,140),'这堆零件会拼成什么？','最后一块还在转…'),
(623,81,(800,918,224,212),'第九块，咔哒！','发条小队长，报到'),
(704,96,wide,'鲸鱼又游回来了','它背着一座圣诞小镇'),
(1697,72,wide,'午夜玩具奇境','你最想拆到哪一个？')]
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
Path('logs/forge.ass').write_text(ass,encoding='utf8')
graph+=''.join('[c%d]'%i for i in range(8))+'concat=n=8:v=1:a=0,eq=saturation=1.17:gamma=1.065,split=2[p][q];[p]scale=270:310,boxblur=26:2,scale=1672:1920,crop=1080:1920,eq=brightness=-0.145:saturation=0.75[bg];[bg][q]overlay=0:306,subtitles=logs/forge.ass,format=yuv420p[v]'
subprocess.run(['ffmpeg','-y','-loglevel','error','-i',out/'PICO-Raw.mp4','-i','logs/forge.wav','-filter_complex',graph,'-map','[v]','-map','1:a','-c:v','libx264','-preset','veryfast','-crf','16','-c:a','aac','-b:a','192k','-movflags','+faststart',out/'Midnight.mp4'],check=True)
