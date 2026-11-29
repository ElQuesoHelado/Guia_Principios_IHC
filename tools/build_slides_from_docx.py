"""Convierte el informe Word íntegro a diapositivas, conservando niveles y orden."""
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from pathlib import Path
from html import escape
import math, re, struct, json
import build_presentacion_hta_v11 as ppt

BASE=ppt.BASE
SOURCE=BASE/'INFORME_USUARIOS_HTA_V11_INTERFAZ.docx'
OUTPUT=BASE/'PRESENTACION_HTA_V11_INTERFAZ.pptx'
NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
    'a':ppt.A,'r':ppt.R}
PAGES=[]

def source_blocks():
    with ZipFile(SOURCE) as z:
        rels={r.get('Id'):r.get('Target') for r in ET.fromstring(z.read('word/_rels/document.xml.rels'))}
        root=ET.fromstring(z.read('word/document.xml'))
        blocks=[]
        for para in root.findall('w:body/w:p',NS):
            style=para.find('w:pPr/w:pStyle',NS)
            style=style.get('{'+NS['w']+'}val') if style is not None else 'Normal'
            ind=para.find('w:pPr/w:ind',NS)
            indent=int(ind.get('{'+NS['w']+'}left','0')) if ind is not None else 0
            text=''.join(t.text or '' for t in para.findall('.//w:t',NS))
            if text:blocks.append({'text':text,'style':style,'indent':indent})
            for blip in para.findall('.//a:blip',NS):
                target=rels[blip.get('{'+ppt.R+'}embed')]
                filename=Path(target).name
                assert z.read('word/'+target)==(ppt.CAP/filename).read_bytes()
                blocks.append({'picture':filename})
        return blocks

def paginate(blocks):
    title='Análisis de usuarios, HTA v11 e interfaz'
    section='';subsection='';items=[];used=0;pending=False
    def flush():
        nonlocal items,used,pending
        if items or pending:
            PAGES.append({'title':title,'section':section,'subsection':subsection,'blocks':items})
        items=[];used=0;pending=False
    for block in blocks:
        if 'picture' in block:
            flush()
            PAGES.append({'title':title,'section':section,'subsection':subsection,'blocks':[block]})
            continue
        style=block['style'];text=block['text']
        if style in ('Title','Heading1','Heading2'):
            flush();title=text;pending=True
            if style=='Heading1':section=text;subsection=''
            elif style=='Heading2':subsection=text
            continue
        # Encabezados de tareas/planes acompañan al contenido que describen.
        if style=='Heading3':
            flush();title=text;pending=True
            continue
        if style=='Task':
            # El Word usa sangría absoluta: se conserva en la diapositiva.
            chunks=[text]
        else:
            # Párrafos completos por bloque, salvo los que necesitan otra diapositiva.
            chunks=ppt.text_chunks(text,390)
        for chunk in chunks:
            size=16 if style=='Task' else (12 if style=='Caption' else 17)
            width=8200000-int(block['indent']*635)
            chars=max(35,int(width/(size*12700*.49)))
            lines=max(1,math.ceil(len(chunk)/chars))
            height=int(lines*size*12700*1.18+100000)
            if items and used+height>3500000:flush()
            items.append({**block,'text':chunk,'height':height,'size':size})
            used+=height
    flush()

def render(index,title,items,pic):
    page=PAGES[index-1]
    shapes=[ppt.shape(2,title,300000,170000,8500000,650000,25 if len(title)<58 else 18,True,'0B665D')]
    context=page['section']
    if page['subsection'] and page['subsection']!=title:context+=' · '+page['subsection']
    shapes.append(ppt.shape(3,context,350000,790000,8300000,260000,10,False,'596968'))
    shapes.append(ppt.shape(4,f'Lingua IA · {index} / {len(PAGES)}',350000,4780000,8200000,220000,10,False,'596968'))
    y=1100000
    for j,b in enumerate(page['blocks'],5):
        if 'picture' in b:
            shapes.append(ppt.picture(j,b['picture'],450000,1100000,8200000,3500000))
            continue
        x=450000+int(b['indent']*635)
        width=8200000-int(b['indent']*635)
        bold=b['style']=='Task' and b['indent']<=300
        color='0B665D' if bold else ('596968' if b['style']=='Caption' else '202C2C')
        shapes.append(ppt.shape(j,b['text'],x,y,width,b['height'],b['size'],bold,color))
        y+=b['height']
    assert y<=4700000,(index,y)
    return ppt.XML+f'<p:sld xmlns:p="{ppt.P}" xmlns:a="{ppt.A}" xmlns:r="{ppt.R}"><p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'+''.join(shapes)+'</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'

def html_preview():
    pages=[]
    for i,page in enumerate(PAGES,1):
        blocks=[]
        for b in page['blocks']:
            if 'picture' in b:
                blocks.append(f'<img src="docs/screenshots/actual/{b["picture"]}" alt="Captura de la interfaz">')
            else:
                blocks.append(f'<p style="margin-left:{b["indent"]/10}px;font-size:{b["size"]}pt">{escape(b["text"])}</p>')
        pages.append(f'<section><h2>{escape(page["title"])}</h2><aside>{escape(page["section"])}</aside>'+''.join(blocks)+f'<footer>{i} / {len(PAGES)}</footer></section>')
    doc='<!doctype html><html lang="es"><meta charset="utf-8"><title>Diapositivas · Lingua IA</title><style>body{background:#dfe7e4;font-family:Calibri,Arial;color:#202c2c}section{background:white;width:1000px;min-height:560px;box-sizing:border-box;padding:32px 46px;margin:24px auto;position:relative;break-after:page}h2{color:#0b665d;margin:0 0 12px;font-size:24px}aside,footer{font-size:12px;color:#596968}p{line-height:1.25;margin-top:12px;margin-bottom:12px}img{display:block;max-height:440px;max-width:100%;margin:12px auto}footer{margin-top:24px;text-align:right}@media print{body{background:white}section{margin:0;min-height:0}}</style>'+''.join(pages)+'</html>'
    (BASE/'PRESENTACION_HTA_V11_INTERFAZ.html').write_text(doc)

def main():
    blocks=source_blocks();paginate(blocks)
    ppt.SLIDES=[(p['title'],[],next((b['picture'] for b in p['blocks'] if 'picture' in b),None)) for p in PAGES]
    ppt.slide=render;ppt.OUT=OUTPUT
    ppt.main();html_preview()
    source_text=' '.join(b['text'] for b in blocks if 'text' in b)
    # Los títulos se trasladan a las cabeceras; ningún párrafo se omite.
    rendered=' '.join(p['title']+' '+' '.join(b.get('text','') for b in p['blocks']) for p in PAGES)
    for b in blocks:
        if 'text' in b:assert b['text'] in rendered,b['text'][:80]
    assert sum('picture' in b for p in PAGES for b in p['blocks'])==17
    print('Estructura y párrafos completos del DOCX conservados; 17 imágenes; sangrías de la jerarquía mantenidas.')

if __name__=='__main__':main()
