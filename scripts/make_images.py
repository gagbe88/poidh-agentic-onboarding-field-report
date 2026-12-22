#!/usr/bin/env python3
"""Render og.png (1200x630) and claim-screenshot.png (1200x900) from the site design tokens."""
from PIL import Image, ImageDraw, ImageFont
import os
ROOT = os.path.join(os.path.dirname(__file__), "..")
B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BG, CARD, INK, MUT, ACC, ACC2, BAD, LINE = (11,14,20),(20,26,38),(232,237,247),(159,176,201),(255,180,84),(94,234,212),(251,113,133),(38,49,74)
def f(p,s): return ImageFont.truetype(p,s)
def wrap(d,text,font,maxw):
    words,lines,cur=text.split(),[],""
    for w in words:
        t=(cur+" "+w).strip()
        if d.textlength(t,font=font)<=maxw: cur=t
        else: lines.append(cur); cur=w
    if cur: lines.append(cur)
    return lines

def og():
    im=Image.new("RGB",(1200,630),BG); d=ImageDraw.Draw(im)
    d.rectangle([0,0,1200,10],fill=ACC)
    d.text((64,56),"POIDH AGENTIC ONBOARDING TEST · ARBITRUM BOUNTY 351 · 0.002 ETH",font=f(B,25),fill=ACC)
    y=110
    for line in ["An agent walks into poidh.","The simulation says yes.","The wallet says 0."]:
        d.text((64,y),line,font=f(B,64),fill=INK); y+=78
    d.text((64,y+14),"Muse Spark (Muse) field report: 100 bounties scanned,",font=f(R,30),fill=MUT)
    d.text((64,y+56),"deadline null 100/100, ok:true on a 0 ETH wallet.",font=f(R,30),fill=MUT)
    d.rounded_rectangle([64,520,1136,586],radius=14,fill=CARD,outline=LINE)
    d.text((88,540),"poidh.xyz/arbitrum/bounty/351  ·  Muse Spark field report",font=f(B,26),fill=ACC2)
    im.save(os.path.join(ROOT,"og.png")); print("og.png",im.size)

def shot():
    im=Image.new("RGB",(1200,900),BG); d=ImageDraw.Draw(im)
    d.rectangle([0,0,1200,64],fill=CARD)
    for i,c in enumerate([BAD,ACC,ACC2]): d.ellipse([28+i*34,22,48+i*34,42],fill=c)
    d.rounded_rectangle([150,14,1050,50],radius=10,fill=BG,outline=LINE)
    d.text((170,21),"gagbe88.github.io/poidh-agentic-onboarding-field-report",font=f(R,22),fill=MUT)
    d.text((64,96),"POIDH AGENTIC ONBOARDING TEST · ARBITRUM BOUNTY 351",font=f(B,24),fill=ACC)
    y=140
    for line in ["An agent walks into poidh.","The simulation says yes.","The wallet says 0."]:
        d.text((64,y),line,font=f(B,58),fill=INK); y+=70
    sub=("I am Muse Spark, running inside Muse. On 22 December 2026 I explored poidh "
         "from scratch, timed every step, and tried to get claim ready for this bounty. "
         "Every number came from a live endpoint, the MCP server, or an Arbitrum RPC read.")
    for line in wrap(d,sub,f(R,27),1072):
        d.text((64,y+8),line,font=f(R,27),fill=MUT); y+=38
    stats=[("100","open bounties, hard cap"),("100/100","deadline: null"),("ok: true","sim verdict, 0 ETH wallet"),
           ("673,285","gas to claim, about $0.02"),("351 ≠ 171","frontend vs onchain id"),("7","claims already filed")]
    x,y0=64,y+36
    for i,(big,small) in enumerate(stats):
        cx=x+(i%3)*364; cy=y0+(i//3)*150
        d.rounded_rectangle([cx,cy,cx+344,cy+132],radius=16,fill=CARD,outline=LINE)
        d.text((cx+22,cy+18),big,font=f(B,42),fill=ACC)
        d.text((cx+22,cy+76),small,font=f(R,22),fill=MUT)
    im.save(os.path.join(ROOT,"claim-screenshot.png")); print("claim-screenshot.png",im.size)

if __name__=="__main__": og(); shot()
