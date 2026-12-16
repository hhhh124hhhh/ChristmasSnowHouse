"""Render borderless wishes with NotoSerifCJK-Regular.ttc from /system/fonts (SC index 2)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
import trimesh as tr
verses=[
    ('星河顺遂','所遇皆温柔，所行皆坦途'),
    ('平安喜乐','灯火可亲，归途有你'),
    ('一路生花','春风有信，花开有期'),
    ('岁岁安康','围炉常相聚，岁岁皆安宁'),
    ('好运连连','每次抬头，都有星光回应'),
    ('心想事成','今夜许的愿，明朝开成花'),
    ('鲸海拾光','有星河作伴，有山海可赴'),
    ('极光入梦','心藏一片海，梦有万千星'),
    ('心想事成',None)]
import argparse

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--short-only',action='store_true')
args=parser.parse_args()
for i,(title,line) in enumerate(verses):
    if args.short_only and line is not None:
        continue
    mask=Image.new('L',(1536,640))
    pen=ImageDraw.Draw(mask)
    def draw(text,y,size,gap):
        font=ImageFont.truetype('logs/serif.ttc',size,index=2)
        x=(1536-font.getlength(text)-gap*(len(text)-1))/2
        for ch in text:
            pen.text((x,y),ch,255,font,anchor='lm',stroke_width=2)
            x+=font.getlength(ch)+gap
    draw('圣诞  2026' if i<6 or line is None else '极光  2026',125 if line is None else 85,68,11)
    draw(title,350 if line is None else 277,216,49)
    if line is not None:
        draw('愿你'+line,498,96,3)
    for x in [505,1031]:
        y0=125 if line is None else 85
        pen.polygon([(x-22,y0),(x-5,y0-5),(x,y0-30),(x+5,y0-5),(x+22,y0),(x+5,y0+5),(x,y0+30),(x-5,y0+5)],255)
    im=Image.new('RGBA',mask.size,(8,14,30,0))
    for radius,color in [(36,(5,9,23)),(19,(8,12,24)),(9,(25,17,14)),(4,(18,12,9))]:
        shadow=mask.filter(ImageFilter.GaussianBlur(radius)).point(lambda a:min(239,a*5))
        im.paste(color+(255,),mask=shadow)
    y,x=np.mgrid[:640,:1536]
    t=(y+x*.16)%218
    rgb=np.stack([np.full_like(t,255),np.interp(t,[0,72,146,218],[180,249,201,180]),np.interp(t,[0,72,146,218],[65,193,92,65])],-1)
    rgb[y>403]=[255,238,183]
    if i>=6:
        rgb[(y<406)&(t<78)]=[157,255,237]
        rgb[(y<406)&(t>188)]=[228,194,255]
    im.paste(Image.fromarray(rgb.astype('uint8')).convert('RGBA'),mask=mask)
    im.save('logs/verse%d.png'%i)
    if line is None:
        # Evenly sample the glyph ink across both lines for the particle convergence.
        y_ink,x_ink=np.where(np.asarray(mask)[::8,::10]>200)
        order=np.random.default_rng(2026).permutation(len(x_ink))[:64]
        points=zip((x_ink[order]*10/1536-.5)*.72,(.5-y_ink[order]*8/640)*.30)
        Path('app/src/main/assets/wishGlyphs.csv').write_text(
            ''.join(f'{x:.5f},{y:.5f}\n' for x,y in points),encoding='ascii')
    m=tr.Trimesh([[-.36,-.15,0],[.36,-.15,0],[.36,.15,0],[-.36,.15,0]],[[0,1,2],[0,2,3]],process=False)
    m.visual=tr.visual.TextureVisuals(uv=[[0,0],[1,0],[1,1],[0,1]],material=tr.visual.material.PBRMaterial(
        baseColorTexture=im,emissiveTexture=im,emissiveFactor=[.94,.86,.72],metallicFactor=.78,roughnessFactor=.35,alphaMode='BLEND',doubleSided=True))
    m.export('app/src/main/assets/verse%d.glb'%i)

