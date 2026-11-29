"""PDF de revisión usando textos, imágenes y posiciones del PPTX final."""
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import subprocess,tempfile,re
from build_guides import BASE
from build_pdf import tex

PPT=BASE/'PRESENTACION_HTA_V11_INTERFAZ.pptx'
NS={'a':'http://schemas.openxmlformats.org/drawingml/2006/main',
    'p':'http://schemas.openxmlformats.org/presentationml/2006/main'}
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'

def main():
 with tempfile.TemporaryDirectory(prefix='lingua-slides-pdf-') as temp:
  folder=Path(temp)
  content=[r'\documentclass{article}',r'\usepackage[utf8]{inputenc}',r'\usepackage[T1]{fontenc}',r'\usepackage{helvet}',r'\renewcommand{\familydefault}{\sfdefault}',r'\usepackage[paperwidth=10in,paperheight=5.625in,margin=0pt]{geometry}',r'\usepackage{graphicx,xcolor}',r'\pagestyle{empty}',r'\setlength{\parindent}{0pt}',r'\setlength{\unitlength}{1pt}',r'\begin{document}']
  with ZipFile(PPT) as z:
   slides=sorted([n for n in z.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml',n)],key=lambda n:int(re.search(r'\d+',n)[0]))
   for i,name in enumerate(slides):
    if i:content.append(r'\newpage')
    content.append(r'\noindent\begin{picture}(720,405)')
    relpath=name.replace('/slides/','/slides/_rels/')+'.rels'
    rels={r.get('Id'):r.get('Target') for r in ET.fromstring(z.read(relpath))}
    root=ET.fromstring(z.read(name))
    for shape in root.findall('p:cSld/p:spTree/*',NS):
     trans=shape.find('p:spPr/a:xfrm',NS)
     if trans is None:continue
     off=trans.find('a:off',NS);ext=trans.find('a:ext',NS)
     x,y=int(off.get('x'))/12700,int(off.get('y'))/12700
     w,h=int(ext.get('cx'))/12700,int(ext.get('cy'))/12700
     if shape.tag.endswith('}pic'):
      embed=shape.find('p:blipFill/a:blip',NS).get('{'+R+'}embed')
      target=rels[embed].replace('../','ppt/')
      path=folder/Path(target).name;path.write_bytes(z.read(target))
      content.append(f'\\put({x:.2f},{405-y-h:.2f}){{\\includegraphics[width={w:.2f}pt,height={h:.2f}pt]{{{path}}}}}')
     else:
      text=''.join(t.text or '' for t in shape.findall('.//a:t',NS))
      run=shape.find('.//a:rPr',NS)
      if run is None:continue
      size=int(run.get('sz'))/100
      color=run.find('a:solidFill/a:srgbClr',NS).get('val')
      bold=r'\bfseries ' if run.get('b')=='1' else ''
      # Insets del mismo cuadro del PPTX, con una pequeña reserva para el ajuste.
      content.append(f'\\put({x+5.5:.2f},{405-y-4-size:.2f}){{\\makebox(0,0)[lt]{{\\parbox[t]{{{w-11:.2f}pt}}{{\\raggedright\\color[HTML]{{{color}}}\\fontsize{{{size}}}{{{size*1.16:.2f}}}\\selectfont {bold}{tex(text)}}}}}}}')
    content.append(r'\end{picture}')
  content.append(r'\end{document}')
  source=folder/'slides.tex';source.write_text('\n'.join(content))
  result=subprocess.run(['pdflatex','-interaction=nonstopmode','-halt-on-error','-output-directory',str(folder),str(source)],capture_output=True,text=True)
  if result.returncode:raise RuntimeError(result.stdout[-2500:])
  (BASE/'PRESENTACION_HTA_V11_INTERFAZ.pdf').write_bytes((folder/'slides.pdf').read_bytes())
  print('PDF de revisión generado desde el PPTX:',len(slides),'diapositivas.')
  print('Advertencias de ancho:',result.stdout.count('Overfull \\hbox'))

if __name__=='__main__':main()
