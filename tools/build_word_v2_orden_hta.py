"""Nueva versión del informe: tareas e imágenes en orden numérico del HTA."""
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree import ElementTree as E
import re
from build_informe_hta_v11_interfaz import BASE, NS, W, R, p, DESIGN

SOURCE=BASE/'INFORME_USUARIOS_HTA_V11_INTERFAZ.docx'
OUT=BASE/'INFORME_USUARIOS_HTA_V11_INTERFAZ_V2_ORDEN_HTA.docx'
A='http://schemas.openxmlformats.org/drawingml/2006/main'

def text(node):return ''.join(t.text or '' for t in node.iter('{'+W+'}t'))
def para(value,style='Normal'):
    return E.fromstring('<root '+NS+'>'+p(value,style)+'</root>')[0]
def style(node):
    value=node.find('{'+W+'}pPr/{'+W+'}pStyle')
    return value.get('{'+W+'}val') if value is not None else ''

def main():
    with ZipFile(SOURCE) as z:parts={n:z.read(n) for n in z.namelist()}
    root=E.fromstring(parts['word/document.xml']);body=root.find('{'+W+'}body')
    original=list(body)
    start=next(i for i,n in enumerate(original) if text(n).startswith('3. Diseño de la interfaz'))
    supplements=next(i for i,n in enumerate(original) if text(n).startswith('4. Capturas complementarias'))
    ending=next(i for i,n in enumerate(original) if text(n)=='Correspondencia y límites')
    rels={r.get('Id'):r.get('Target') for r in E.fromstring(parts['word/_rels/document.xml.rels'])}
    images={};metadata={};tasks={}
    for i,n in enumerate(original):
        blip=n.find('.//{'+A+'}blip')
        if blip is not None:
            name=Path(rels[blip.get('{'+R+'}embed')]).name
            images[name]=deepcopy(n)
            if i>supplements:
                metadata[name]=(text(original[i-2]),[deepcopy(original[i+2]),deepcopy(original[i+3])])
    for i in range(start,supplements):
        node=original[i]
        match=re.match(r'^([12]\.\d+)\. ',text(node))
        if style(node)=='Heading3' and match:
            tasks[match[1]]=[deepcopy(x) for x in original[i:i+4]]
    order=[c for c,_,_,_,_ in DESIGN]
    assert list(sorted(tasks,key=lambda x:tuple(map(int,x.split('.')))))==order
    placement={
        '1.1':['01_inicio.png','02_sugerencia.png','09_inicio_movil.png','10_sugerencia_movil.png'],
        '1.2':['17_ejemplos_separados.png','03_comparar.png'],
        '1.3':['14_expresiones.png','15_razon_finalidad_movil.png','11_etapas.png'],
        '1.4':['16_sugerencia_ingles.png'],
        '1.5':['04_revision.png'],
        '1.6':['06_recuperar.png','12_etapas_movil.png'],
        '1.7':['07_aprendizaje.png','08_historial.png','13_historial_movil.png'],
        '2.1':['05_vocabulario.png'],
    }
    flat=[pic for code in order for pic in placement.get(code,[])]
    assert len(flat)==17 and set(flat)==set(images)
    numbers={pic:i+1 for i,pic in enumerate(flat)}
    labels={pic:metadata[pic][0] if pic in metadata else pic.replace('.png','').split('_',1)[1].replace('_',' ').capitalize() for pic in flat}
    related={
        '2.2':['05_vocabulario.png'], '2.3':['05_vocabulario.png'],
        '2.4':['05_vocabulario.png'], '2.5':['05_vocabulario.png'],
        '2.6':['06_recuperar.png','07_aprendizaje.png','08_historial.png'],
    }
    new=[deepcopy(original[start]),deepcopy(original[start+1]),
         para('Versión 2. Las tareas de interfaz siguen el orden del HTA v11: 1.1–1.7 y 2.1–2.6. Cada tarea presenta directamente las capturas que la ilustran, incluidas las pantallas compartidas por varias tareas.')]
    instance_number=0
    for code in order:
        if code=='1.1':new.append(para('3.1 Aprender inglés mediante correos académicos','Heading2'))
        if code=='2.1':new.append(para('3.2 Aprender vocabulario inglés en contexto académico','Heading2'))
        new.extend(tasks[code])
        for pic in placement.get(code,[]):
            number=numbers[pic]
            image=deepcopy(images[pic])
            instance_number+=1
            for element in image.iter():
                if element.tag.endswith('}docPr'):element.set('id',str(instance_number))
            new.append(image)
            caption=para(f'Captura {number}. {labels[pic]} · Tarea {code} · {pic}','Caption')
            # Destino interno para las tareas que usan una pantalla compartida.
            anchor=E.Element('{'+W+'}bookmarkStart',{'{'+W+'}id':str(1000+number),'{'+W+'}name':f'captura_{number}'})
            caption.insert(1,anchor)
            caption.append(E.Element('{'+W+'}bookmarkEnd',{'{'+W+'}id':str(1000+number)}))
            new.append(caption)
            if pic in metadata:new.extend(metadata[pic][1])
            if pic=='15_razon_finalidad_movil.png':new.append(para('Correspondencia específica: subtarea 1.3.4 del HTA, comprender la expresión de razón y finalidad en inglés.'))
            if pic=='05_vocabulario.png':new.append(para('Pantalla compartida por las tareas 2.1–2.5: contexto, hipótesis, contraste, caracterización del uso y producción propia en el chat.'))
        if code in related:
            new.append(para('Capturas de apoyo de esta tarea:','Caption'))
            for pic in related[code]:
                number=numbers[pic]
                image=deepcopy(images[pic])
                instance_number+=1
                for element in image.iter():
                    if element.tag.endswith('}docPr'):element.set('id',str(instance_number))
                new.append(image)
                new.append(para(f'Captura {number}. {labels[pic]} · Tarea {code} · {pic}','Caption'))
    new.append(para('4. Índice de capturas en orden del HTA','Heading1'))
    for code in order:
        for pic in placement.get(code,[]):new.append(para(f'{numbers[pic]}. Tarea {code} · {labels[pic]}','Caption'))
    new.extend(deepcopy(original[ending:]))
    for node in original[start:]:body.remove(node)
    body.extend(new)
    parts['word/document.xml']=E.tostring(root,encoding='utf-8',xml_declaration=True)
    with ZipFile(OUT,'w',ZIP_DEFLATED) as z:
        for name,data in parts.items():
            if name.endswith(('.xml','.rels')):E.fromstring(data)
            z.writestr(name,data)
    # Conservación exacta de todo el análisis de usuarios, árbol y planes.
    assert [E.tostring(x) for x in list(body)[:start]]==[E.tostring(x) for x in original[:start]]
    assert len(body.findall('.//{'+W+'}drawing'))==24
    assert 'Ver captura' not in text(body)
    headings=[re.match(r'^([12]\.\d+)\. ',text(n))[1] for n in new if style(n)=='Heading3' and re.match(r'^([12]\.\d+)\. ',text(n))]
    assert headings==order
    print(f'Generado {OUT.name}: 13 tareas ordenadas y 24 imágenes insertadas; usuarios, jerarquía y planes íntegros.')

if __name__=='__main__':main()
