"""Actualiza capturas del informe ordenado, incorpora logo y exporta el PDF."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from xml.etree import ElementTree as E
import tempfile,subprocess,struct,math
from build_informe_hta_v11_interfaz import main as build_base, BASE, W, R, NS
from build_word_v2_orden_hta import main as build_ordered, OUT
from build_guide_docx import image_xml
from build_pdf import tex

LOGO=BASE/'images/lingua-ia-logo.png'
A='http://schemas.openxmlformats.org/drawingml/2006/main'

def add_logo():
    with ZipFile(OUT) as z:parts={n:z.read(n) for n in z.namelist()}
    root=E.fromstring(parts['word/document.xml']);body=root.find('{'+W+'}body')
    logo=E.fromstring('<root '+NS+'>'+image_xml(LOGO,'logo',400)+'</root>')[0]
    # Tamaño de portada: 4,8 pulgadas de ancho, proporción original.
    width,height=struct.unpack('>II',LOGO.read_bytes()[16:24]);cx=round(4.8*914400);cy=round(cx*height/width)
    for e in logo.iter():
        if e.tag.endswith('}extent') or (e.tag=='{'+A+'}ext'):
            e.set('cx',str(cx));e.set('cy',str(cy))
    body.insert(0,logo)
    parts['word/document.xml']=E.tostring(root,encoding='utf-8',xml_declaration=True)
    rels=E.fromstring(parts['word/_rels/document.xml.rels'])
    E.SubElement(rels,'{http://schemas.openxmlformats.org/package/2006/relationships}Relationship',{'Id':'logo','Type':R+'/image','Target':'media/lingua-ia-logo.png'})
    parts['word/_rels/document.xml.rels']=E.tostring(rels,encoding='utf-8',xml_declaration=True)
    parts['word/media/lingua-ia-logo.png']=LOGO.read_bytes()
    with ZipFile(OUT,'w',ZIP_DEFLATED) as z:
        for n,data in parts.items():z.writestr(n,data)

def export_pdf():
    with tempfile.TemporaryDirectory(prefix='lingua-informe-pdf-') as tmp,ZipFile(OUT) as z:
        temp=Path(tmp)
        rels={r.get('Id'):r.get('Target') for r in E.fromstring(z.read('word/_rels/document.xml.rels'))}
        body=E.fromstring(z.read('word/document.xml')).find('{'+W+'}body')
        content=[r'\documentclass[11pt,a4paper]{article}',r'\usepackage[utf8]{inputenc}',r'\usepackage[T1]{fontenc}',r'\usepackage[margin=2cm]{geometry}',r'\usepackage{graphicx,xcolor,hyperref,fancyhdr,helvet}',r'\renewcommand{\familydefault}{\sfdefault}',r'\definecolor{brand}{HTML}{0B665D}',r'\hypersetup{colorlinks=true,linkcolor=brand,pdfauthor={Misael Palomino Rivadeneyra, Jose Alva Cornejo},pdftitle={Análisis de usuarios, HTA v11 y diseño de la interfaz}}',r'\pagestyle{fancy}\fancyhf{}\fancyhead[L]{\small Lingua IA · Análisis de usuarios, HTA e interfaz}\fancyfoot[C]{\thepage}\setlength{\headheight}{15pt}',r'\setlength{\parindent}{0pt}\setlength{\parskip}{7pt}\setlength{\emergencystretch}{4em}',r'\begin{document}']
        for para in body.findall('{'+W+'}p'):
            blip=para.find('.//{'+A+'}blip')
            if blip is not None:
                rid=blip.get('{'+R+'}embed');target=rels[rid]
                path=temp/Path(target).name;path.write_bytes(z.read('word/'+target))
                if rid=='logo':content.append(r'\begin{center}\includegraphics[width=.75\linewidth]{'+str(path)+r'}\end{center}')
                else:
                    width,height=struct.unpack('>II',path.read_bytes()[16:24])
                    count=math.ceil(height/(width*1.5)) if height/width>2.3 else 1
                    for part in range(count):
                        image=path
                        if count>1:
                            top=round(height*part/count)
                            bottom=round(height*(part+1)/count)
                            image=temp/f'{path.stem}-parte-{part+1}.png'
                            subprocess.run(['magick',str(path),'-crop',f'{width}x{bottom-top}+0+{top}','+repage',str(image)],check=True)
                        content.append(r'\clearpage')
                        if count>1:content.append(r'{\small\color{gray} Captura completa en partes consecutivas: '+str(part+1)+' de '+str(count)+r'.\par}')
                        content.append(r'\begin{center}\includegraphics[width=\linewidth,height=.78\textheight,keepaspectratio]{'+str(image)+r'}\end{center}\nopagebreak')
                continue
            text=''.join(t.text or '' for t in para.iter('{'+W+'}t'))
            if not text:continue
            style=para.find('{'+W+'}pPr/{'+W+'}pStyle')
            style=style.get('{'+W+'}val') if style is not None else 'Normal'
            value=tex(text)
            if style=='Title':content.append(r'{\huge\bfseries\raggedright\hyphenpenalty=10000\color{brand} '+value+r'\par}\bigskip')
            elif style=='Heading1':content.append(r'\clearpage\section*{'+value+'}')
            elif style in ('Heading2','Heading3'):content.append(r'\subsection*{'+value+'}')
            elif style=='Caption':content.append(r'{\small\color{gray} '+value+r'\par}')
            elif style=='Task':
                indent=para.find('{'+W+'}pPr/{'+W+'}ind')
                left=int(indent.get('{'+W+'}left','0'))/20 if indent is not None else 0
                content.append(r'{\small\leftskip='+str(left)+r'pt\noindent '+value+r'\par}')
            else:content.append(value+r'\par')
        content.append(r'\end{document}')
        source=temp/'informe.tex';source.write_text('\n'.join(content))
        result=subprocess.run(['pdflatex','-interaction=nonstopmode','-halt-on-error','-output-directory',str(temp),str(source)],capture_output=True,text=True)
        if result.returncode:raise RuntimeError(result.stdout[-3000:])
        assert 'Overfull \\hbox' not in result.stdout,'Texto fuera del ancho del PDF.'
        output=OUT.with_suffix('.pdf');output.write_bytes((temp/'informe.pdf').read_bytes())
        print('PDF con logo y capturas completas:',output.name)

def main():
    build_base();build_ordered();add_logo();export_pdf()

if __name__=='__main__':main()
