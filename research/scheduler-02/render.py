from pathlib import Path
import os,re
from xml.sax.saxutils import escape
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
f='/usr/share/fonts/truetype/dejavu/DejaVuSans'
for suff,name in [('', 'Regular'),('-Bold','Strong')]:
    pdfmetrics.registerFont(TTFont(name,f+suff+'.ttf'))
pdfmetrics.registerFontFamily('Regular',normal='Regular',bold='Strong')
ink='#152F42'; muted='#455F70';accent='#006E68';light='#EBF5F2'
w,h=A4
edge=44
W=w-2*edge
C=HexColor
doc=canvas.Canvas('MMP-Research-02.pdf',pagesize=A4)
doc.setTitle('MMP/2 · Доставка общего файла')
doc.setAuthor('MMP · Research')
def inline(s):
    s=escape(s)
    s=re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',s)
    s=re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)',r'<link href="\2" color="#006E68"><u>\1</u></link>',s)
    return s
def para(s,width,size,bold=False,col=ink):
    p=Paragraph(inline(s),ParagraphStyle('a',fontName='Strong' if bold else 'Regular',fontSize=size,leading=size*1.38,textColor=C(col),splitLongWords=1))
    _,height=p.wrap(width,1200)
    return p,height
def draw(s,y,size,paint):
    p=0
    while p<len(s):
        x=s[p];p+=1
        if x.startswith('|'):
            data=[x]
            while p<len(s) and s[p].startswith('|'):data.append(s[p]);p+=1
            ratios={2:[.31,.69],3:[.49,.255,.255],4:[.4,.20,.20,.2],5:[.29,.17,.18,.18,.18]}[x.count('|')-1]
            if 'позици' in x or 'Размещение' in x:ratios=[.47,.265,.265]
            if 'Отношение' in x:ratios=[.28,.26,.21,.25]
            if 'Масштаб' in x:ratios=[.22,.4,.38]
            if 'Способ' in x:ratios=[.39,.18,.16,.27]
            if 'Цена опроса' in x:ratios=[.23,.34,.43]
            for j,line in enumerate(data):
                cells=[z.strip() for z in line.strip('|').split('|')]
                ps=[para(v,r*W-12,size*.855,j==0,'#ffffff' if not j else ink) for v,r in zip(cells,ratios)]
                height=max(z[1] for z in ps)+10
                if paint:
                    doc.setFillColor(C(ink if not j else '#eef4f6' if j%2 else '#f8fafb'))
                    doc.rect(edge,y-height,W,height,stroke=0,fill=1)
                    start=edge
                    for (obj,ph),r in zip(ps,ratios):
                        obj.drawOn(doc,start+6,y-(height+ph)/2)
                        start+=W*r
                y-=height
            y-=12
        elif x.startswith('!bar'):
            rows=[a.split('=') for a in x.split('|')[1:]]
            if paint:
                for j,(label,n) in enumerate(rows):
                    line=y-j*27-16
                    doc.setFillColor(C(ink));doc.setFont('Regular',10);doc.drawString(edge,line,label)
                    doc.setFillColor(C(accent if j==len(rows)-1 else '#90ABB6'))
                    doc.rect(edge+138,line-2,float(n)/170*(W-210),12,stroke=0,fill=1)
                    doc.setFillColor(C(ink));doc.setFont('Strong',10)
                    doc.drawRightString(w-edge,line,n.replace('.',','))
            y-=len(rows)*27+4
        else:
            t,_,body=x.partition(' ')
            if t not in ('#','##','@','>','='):body=x
            flag=t in ('>','=')
            if t=='#': fs=21 if len(body)<38 else 18
            elif t=='##':fs=size*1.23;y-=3
            elif t=='@':fs=size*.87
            elif flag:fs=size*.94
            else:fs=size
            col=accent if t in ('##','=') else muted if t=='@' else ink
            obj,ph=para(body,W-24 if flag else W,fs,t in ('#','##','='),col)
            if flag:
                if paint:
                    doc.setFillColor(C(light if t=='=' else '#F2F5F7'))
                    doc.rect(edge,y-ph-17,W,ph+17,fill=1,stroke=0)
                    doc.setFillColor(C(accent if t=='=' else '#7997A7'))
                    doc.rect(edge,y-ph-17,2.5,ph+17,fill=1,stroke=0)
                    obj.drawOn(doc,edge+12,y-ph-8)
                y-=ph+27
            else:
                if paint:obj.drawOn(doc,edge,y-ph)
                y-=ph+(5 if t=='#' else 8 if t=='##' else 10)
    return y
s=Path('paper.txt').read_text()
pages=s.strip().split('\n---\n')
for i,page in enumerate(pages,1):
    doc.bookmarkPage(str(i))
    doc.addOutlineEntry(page.splitlines()[0][2:],str(i))
    doc.setFillColor(C(accent));doc.setFont('Strong',9)
    doc.drawString(edge,h-33,'MMP/2     /     RESEARCH     02')
    doc.setFont('Regular',9);doc.setFillColor(C(muted));doc.drawRightString(w-edge,h-33,'20.12.2026     •     Экспериментальная версия')
    doc.setStrokeColor(C('#BBCDD5'));doc.setLineWidth(.6);doc.line(edge,h-43,w-edge,h-43)
    rows=[line for line in page.splitlines() if line.strip()]
    size=11.6
    while size>8 and draw(rows,h-58,size,False)<51:size-=.1
    last=draw(rows,h-58,size,True)
    print(i,round(size,1),round(last),rows[0])
    assert last>=48
    doc.line(edge,40,w-edge,40)
    doc.setFont('Regular',8.5);doc.setFillColor(C(muted));doc.drawString(edge,25,'MILK PROTO     /     Алгоритмы доставки и восстановления')
    doc.setFont('Strong',9);doc.drawRightString(w-edge,25,f'{i:02}   /   {len(pages):02}')
    doc.showPage()
doc.save()
md=[]
for x in s.splitlines():
    if x.startswith('|') and (not md or not md[-1].startswith('|')):
        md.extend([x,'|'+' --- |'*(x.count('|')-1)])
    elif x.startswith('!bar'):md+=['- '+t.replace('=',' — ')+' с' for t in x.split('|')[1:]]
    elif x.startswith('@ '):md.append('*'+x[2:]+'*')
    elif x.startswith('= '):md.append('> '+x[2:])
    else:md.append(x)
Path('MMP-Research-02.md').write_text('\n'.join(x if x.startswith(('|','- ')) else '\n'+x+'\n' for x in md))
