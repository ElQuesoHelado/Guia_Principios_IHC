"""Presentación PowerPoint editable con planes del HTA v11 agrupados."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree import ElementTree as ET
from html import escape
import struct,re

from build_guides import BASE, get_rows
from build_informe_hta_v11_interfaz import extract, DESIGN, USERS_V8, PLAN_GROUPS

OUT=BASE/'PRESENTACION_HTA_V11_INTERFAZ.pptx'
CAP=BASE/'docs/screenshots/actual'
P='http://schemas.openxmlformats.org/presentationml/2006/main'
A='http://schemas.openxmlformats.org/drawingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PKG='http://schemas.openxmlformats.org/package/2006/relationships'
CT='http://schemas.openxmlformats.org/package/2006/content-types'
XML='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
W,H=9144000,5143500

SLIDES=[
 ('Análisis de usuarios, HTA v11 e interfaz',[
  'Aprender inglés mediante correos académicos y vocabulario en contexto',
  'Alumnos: Misael Palomino Rivadeneyra · Jose Alva Cornejo',
  'HTA v11 completo en el Word anexo · Planes agrupados para exponer'],None),
 ('1 · Análisis de usuarios',[
  'Estudiantes universitarios hispanohablantes, 18–25 años; referencia B1–B2.',
  'Necesitan comprender, comprobar y reutilizar expresiones; la seguridad varía según el tema.',
  'Pueden partir de una consigna, un correo recibido, un borrador o una palabra incierta.',
  'Usan recursos disponibles: apuntes, modelos, diccionarios, traductores, IA o personas.',
  'El HTA v11 no añade entrevistas; rutas, dispositivos y frecuencia requieren contraste.'],None),
 ('2 · Jerarquía del HTA v11',[
  '0. Aprender inglés',
  '1. Aprender mediante correos: necesidad → referencias → recursos → consulta → revisión → transferencia → continuidad.',
  '2. Aprender vocabulario: contexto → hipótesis → contraste → uso → producción → transferencia.',
  'El árbol completo conserva 309 tareas y 75 planes. La secuencia y las alternativas están en esos planes.'],None),
 ('3 · Planes agrupados: correo',[
  '1.1–1.2 · Precisar intención, destinatario y dificultad. Con borrador, revisar; sin borrador, consultar referencias pertinentes.',
  '1.3–1.4 · Elegir la parte del correo necesaria. Comprender significado y uso; ante duda, consultar una fuente y volver al punto de origen.',
  '1.5–1.7 · Comparar propuesta y borrador, decidir con una razón, usar lo comprendido en otro contexto y conservar versiones, ayudas y dudas.',
  'Condición transversal: si faltan datos o respaldo, comprobarlos o dejar explícito el pendiente.'],None),
 ('4 · Planes agrupados: vocabulario',[
  '2.1–2.2 · Mantener la expresión en su oración. Inferir solo si hay pistas; también se puede consultar sin hipótesis.',
  '2.3–2.4 · Contrastar acepciones, explicar el significado y estudiar ejemplos de la misma acepción.',
  '2.5–2.6 · Escribir una oración propia, contrastarla y recuperar la expresión sin definición antes de usarla en otro contexto.',
  'Si una fuente no basta, ampliar contexto, cambiar de vía o conservar la duda.'],None),
 ('5 · Inicio y recursos del correo',[
  'Pantalla compartida por 1.1, 1.2, 1.3 y 1.4.',
  'El chat acepta una necesidad libre; la ayuda opcional propone precisar la consulta. Los recursos de asunto, saludo, petición, razón/finalidad y cierre aparecen por tema.',
  'Reglas: C1.3 (metas), C3.4 (agrupación), C5.1 (información junto a la acción), C8.5 (destino claro).',
  'Alcance: los modelos son preparados; no se consultan fuentes externas en vivo.'],'14_expresiones.png'),
 ('6 · Revisión del correo',[
  'Pantalla compartida por 1.3, 1.5 y parte de 1.6.',
  'El estudiante ve su frase, la propuesta y el motivo; puede usar, conservar o deshacer. Las versiones guardan el borrador.',
  'Reglas: C2.1 (proximidad), C3.8 (etiqueta junto a valor), C4.5 (estado además de color), C8.2 (cambios visibles).',
  'Alcance: la revisión reconoce estructuras de demostración; no corrige cualquier correo.'],'04_revision.png'),
 ('7 · Vocabulario en contexto',[
  'Una misma ficha apoya 2.1, 2.2, 2.3, 2.4 y 2.5.',
  'Conserva la oración, invita a formular hipótesis, presenta una acepción contextual y permite explicar o producir con palabras propias.',
  'Reglas: C2.1 (contexto junto a palabra), C3.1 (bloques breves), C3.8 (etiquetas), C7.10 (apoyo consultable).',
  'Alcance: las acepciones y ejemplos están preparados; no hay diccionario en vivo.'],'05_vocabulario.png'),
 ('8 · Recuperación y continuidad',[
  'Pantallas compartidas por 1.6, 1.7 y 2.6.',
  'Intentar sin ejemplos oculta el apoyo y permite recuperarlo; Mi aprendizaje y Conversaciones conservan aportes, tema, borrador y versiones.',
  'Reglas: C7.1 (estado recuperable), C7.10 (apoyo disponible), C8.3 (hecho y pendiente), C8.10 (cierre).',
  'Alcance: registrar un intento o una ayuda no demuestra dominio ni retención.'],'06_recuperar.png'),
 ('9 · Qué demuestra la propuesta',[
  'El HTA v11 analiza el proceso general; el prototipo ilustra algunas rutas mediante casos preparados.',
  'Una pantalla puede apoyar varias tareas: no corresponde una captura por cada nodo del árbol.',
  'El análisis y los 75 planes íntegros están en el Word editable anexo.',
  'Pendiente de validar: comprensión, transferencia y elecciones reales con estudiantes.'],None),
]

def split_plan(text):
 words=text.split(' ')
 groups=['']
 target=max(1,len(text)//4)
 for i,word in enumerate(words):
  remaining=len(words)-i
  if groups[-1] and len(groups)<4 and len(groups[-1])+len(word)>target and remaining>=5-len(groups):
   groups.append('')
  groups[-1]+=(' ' if groups[-1] else '')+word
 assert ' '.join(groups)==text
 return groups

def detailed_slides():
 hierarchy,plans=extract()
 titles={c:t for c,t,_ in hierarchy}
 plan_by_code={c:body for c,_,body in plans}
 deck=[
  ('Análisis de usuarios, HTA v11 e interfaz',[
    'Aprender inglés mediante correos académicos y vocabulario en contexto',
    'Alumnos: Misael Palomino Rivadeneyra · Jose Alva Cornejo',
    'Presentación detallada · 45 diapositivas · Informe Word editable con el HTA completo'],None),
  ('Usuarios · Perfil y objetivo',[
    'Estudiantes universitarios hispanohablantes de 18 a 25 años; nivel de referencia B1–B2.',
    'Pueden comprender ideas generales y elaborar borradores; sus conocimientos varían según el tema.',
    'La meta es comprender, comprobar y reutilizar recursos del inglés en correo y vocabulario.',
    'Conocer una regla no asegura aplicarla en una producción propia.'],None),
  ('Usuarios · Situaciones de entrada',[
    'Correo: necesidad propia, mensaje recibido, consigna o borrador existente.',
    'Vocabulario: palabra o expresión cuyo significado o uso es incierto dentro de un fragmento.',
    'La persona puede comenzar sin saber la fórmula inglesa ni la acepción correcta.',
    'La tarea admite interrupciones y continuación en sesiones posteriores.'],None),
  ('Usuarios · Recursos y límites del perfil',[
    'Recursos posibles: apuntes, modelos, diccionario, traductor, IA disponible o ayuda de otra persona.',
    'La vía elegida depende de acceso, contexto y conocimiento; ninguna es obligatoria para todos.',
    'Conviene conservar contexto, versiones, referencias, ayudas y dudas pendientes.',
    'El v11 no agrega entrevistas: hábitos, dispositivos, frecuencia y accesibilidad necesitan contraste.'],None),
  ('HTA · Objetivo y ramas',[
    '0. Aprender inglés.',
    '1. Comprender y redactar correos académicos para aprender significado, construcción y registro.',
    '2. Aprender vocabulario inglés dentro de un contexto académico.',
    'El HTA v11 tiene 309 nodos y 75 planes; la jerarquía muestra partes y los planes indican el recorrido.'],None),
  ('HTA · Rama 1: correo',[
    '1.1 Determinar la necesidad · 1.2 Comprender referencias · 1.3 Aprender recursos del correo.',
    '1.4 Resolver dificultades lingüísticas · 1.5 Aprender de la revisión.',
    '1.6 Aplicar en otra situación · 1.7 Conservar lo aprendido entre sesiones.',
    'Se puede entrar con un borrador y acudir directamente a 1.5; las dudas llevan a 1.4 y luego al origen.'],None),
  ('HTA · Rama 2: vocabulario',[
    '2.1 Contextualizar una dificultad · 2.2 Inferir un significado provisional.',
    '2.3 Contrastar la interpretación · 2.4 Caracterizar el uso.',
    '2.5 Practicar en una producción propia · 2.6 Transferir a otro contexto.',
    'La ruta conserva la oración original y puede volver al correo cuando la consulta surgió allí.'],None),
 ]
 codes=['0','1','1.1','1.2','1.3','1.3.1','1.3.2','1.3.3','1.3.4','1.3.5','1.4','1.5','1.6','1.7','2','2.1','2.2','2.3','2.4','2.5','2.6']
 assert len(codes)==21
 for code in codes:
  title=titles[code]
  short=title if len(title)<62 else title[:59]+'…'
  parts=split_plan(plan_by_code[code])
  deck.append((f'Plan {code} · {short}',parts,None))
 seen={}
 concise={
  '1.1':'El chat recibe una necesidad, un correo pegado o un ejemplo editable. La sugerencia próxima al campo ayuda a precisar destinatario y propósito; se puede añadir, editar o descartar.',
  '1.3':'El menú agrupa asunto, saludo, petición, razón/finalidad y cierre. Cada apoyo explica una diferencia del inglés y pide producción y explicación propias.',
  '1.4':'Al escribir una dificultad aparece una sugerencia contextual. El estudiante puede describir la duda, consultar la explicación preparada y reformular su mensaje.',
 }
 for code,why,refs,pic,limit in DESIGN:
  if pic not in seen:
   seen[pic]=code
   capture=pic
   visual=f'Captura compartida: {pic} (también puede apoyar otras tareas).'
  else:
   capture=None
   visual=f'La captura de {seen[pic]} muestra esta misma pantalla: {pic}.'
  lines=[f'HTA {code} · {titles[code]}',concise.get(code,why),
         'Reglas aplicadas: '+refs+'. '+visual,
         limit]
  deck.append((f'Interfaz · tarea {code}',lines,capture))
 deck += [
  ('Diseño · Una pantalla, varias tareas',[
    'El chat inicial apoya necesidad, consulta y selección de un recurso; no se necesita una pantalla por nodo del HTA.',
    'La ficha de vocabulario reúne contexto, hipótesis, acepción, explicación y producción.',
    'La revisión del correo reúne original, propuesta, razón y decisión.',
    'Las capturas del prototipo muestran funciones; el HTA describe el proceso general del estudiante.'],None),
  ('Diseño · Principios aplicados',[
    'C1.3 y C5.1: ayuda relacionada con la meta, situada junto al punto donde se escribe o decide.',
    'C2.1 y C3.8: fragmento, propuesta, explicación y etiquetas quedan cerca de su contenido.',
    'C4.5 y C8.2: las decisiones y los cambios se expresan con texto y estado visible.',
    'C7.1, C7.10 y C8.3: el usuario puede recuperar contexto, consultar apoyo y ver actividad pendiente.'],None),
  ('Diseño · Alcance de la demo',[
    'Las expresiones y fichas son ejemplos preparados; no se consulta un diccionario o IA en vivo.',
    'La revisión reconoce algunas estructuras, por lo que no corrige cualquier texto libre.',
    'Guardar un intento, aceptar una sugerencia o abrir una etapa registra actividad, no dominio.',
    'Comprensión, transferencia y decisiones reales requieren evaluación con estudiantes.'],None),
  ('Fuentes y material editable',[
    'HTA_correo_vocabulario_v11.pdf: fuente de los 309 nodos y 75 planes.',
    'INFORME_USUARIOS_HTA_V11_INTERFAZ.docx: jerarquía y planes íntegros, análisis y justificación ampliada.',
    'GUIA_PRINCIPIOS_IHC.docx: condiciones y valoración de los principios de diseño.',
    'Las capturas están incorporadas en esta presentación; el texto y las diapositivas son editables.'],None),
 ]
 assert len(deck)==45,len(deck)
 return deck

def text_chunks(text,limit=185):
 chunks=[];current=''
 for word in text.split(' '):
  if current and len(current)+len(word)+1>limit:
   chunks.append(current);current=''
  current+=(' ' if current else '')+word
 if current:chunks.append(current)
 assert ' '.join(chunks)==text
 return chunks

def complete_slides():
 hierarchy,plans=extract()
 titles={c:t for c,t,_ in hierarchy}
 rules={r['id']:r for r in get_rows()}
 deck=[('Usuarios, HTA v11 y diseño de la interfaz',[
  'Aprender inglés mediante correos académicos y vocabulario en contexto.',
  'Alumnos: Misael Palomino Rivadeneyra · Jose Alva Cornejo',
  'Contenido ampliado del informe Word · Jerarquía y planes completos · Capturas compartidas entre tareas.'],None),
  ('Análisis de potenciales grupos de usuarios',[
   'Usuarios objetivo: estudiante universitario de 18 a 25 años con nivel B1-B2 de inglés.',
   'Características generales del usuario objetivo: se conserva el formato a)–i) del HTA v8.',
   'El análisis jerárquico y los planes que siguen proceden del HTA v11.'],None)]
 for i,(label,text) in enumerate(USERS_V8):
  deck.append((f'{chr(97+i)}) {label}',text_chunks(text),None))
 deck += [('Enfoque del análisis',[
  'El objetivo es comprender, producir y reutilizar recursos del inglés.',
  'La actividad puede partir de una necesidad, una consigna, un borrador o una expresión incierta.',
  'Los casos preparados ilustran el proceso; las elecciones y secuencias requieren contraste con usuarios.',
  'Se conserva el formato de usuarios del v8 y la jerarquía de 309 nodos y 75 planes del v11.'],None),
  ('Análisis jerárquico · Cómo leerlo',[
   '0. Aprender inglés: raíz común de correo y vocabulario.',
   '1. Comprender y redactar correos académicos · 2. Aprender vocabulario en contexto académico.',
   'El árbol muestra descomposición. Los planes contienen orden, alternativas, condiciones y retornos.',
   'Las hojas no necesitan un plan propio; cada tarea descompuesta sí lo tiene.'],None)]
 for label,summary in PLAN_GROUPS:
  deck.append(('Recorrido · '+label,text_chunks(summary),None))
 # La jerarquía completa conserva el orden y cada uno de los 309 identificadores.
 for offset in range(0,len(hierarchy),5):
  batch=hierarchy[offset:offset+5]
  lines=[f'{c}. {t}' for c,t,_ in batch]
  deck.append((f'Jerarquía íntegra · {batch[0][0]} a {batch[-1][0]}',lines,None))
 # Todos los planes, paginados en bloques legibles sin omitir su contenido.
 for code,title,body in plans:
  chunks=text_chunks(body)
  pages=[chunks[i:i+4] for i in range(0,len(chunks),4)]
  for page,items in enumerate(pages,1):
   suffix=f' ({page}/{len(pages)})' if len(pages)>1 else ''
   deck.append((f'Plan {code}{suffix}',[title]+items,None))
 deck.append(('Diseño · Del HTA a la interfaz',[
  'Un mismo chat o panel puede apoyar varias tareas del análisis.',
  'Las capturas se organizan por pantalla compartida; cada grupo indica las tareas que representa.',
  'Cada explicación conecta una acción del estudiante con la decisión de diseño y las reglas aplicadas.',
  'La demostración usa respuestas preparadas; las rutas externas del HTA conservan su alcance propio.'],None))
 groups={}
 for item in DESIGN:groups.setdefault(item[3],[]).append(item)
 for picture,items in groups.items():
  codes=', '.join(x[0] for x in items)
  deck.append(('Pantalla compartida · '+codes,[
   'Tareas del HTA: '+codes+'.',
   'Esta captura se utiliza para las acciones que se explican en las diapositivas siguientes.',
   'Las funciones visibles permiten consultar, producir o decidir dentro del mismo contexto.',
   'Captura del prototipo: '+picture],picture))
  for code,why,refs,pic,limit in items:
   chunks=text_chunks(why)
   deck.append((f'Tarea {code} · Cómo se presenta',[titles[code]]+chunks+[limit],None))
   rule_lines=[]
   for ref in refs.split(', '):
    r=rules[ref]
    rule_lines.append(f'{ref} · {r["title"]}: {r["condition"]}')
   # Una regla larga puede ocupar más de un bloque, conservando el texto completo.
   lines=[chunk for line in rule_lines for chunk in text_chunks(line)]
   for offset in range(0,len(lines),4):
    deck.append((f'Tarea {code} · Reglas de diseño'+(f' ({offset//4+1})' if len(lines)>4 else ''),lines[offset:offset+4],None))
 deck.append(('Correspondencia y límites',[
  'Las 309 tareas y los 75 planes se incluyen completos, con la numeración del HTA v11.',
  'Las pantallas representan partes del proceso mediante casos preparados; la consulta externa no está integrada.',
  'La actividad guardada no certifica comprensión, transferencia ni retención. Esos resultados requieren contraste con usuarios.',
  'Fuentes: HTA v8 (formato de usuarios), HTA v11, informe Word y guía de principios IHC.'],None))
 return deck

SLIDES=complete_slides()

def rel(typ,target,rid):
 return f'<Relationship Id="{rid}" Type="{R}/{typ}" Target="{target}"/>'

def shape(idx,text,x,y,w,h,size=18,bold=False,color='202C2C',fill=None):
 txt=escape(text)
 fill_xml=f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>' if fill else '<a:noFill/>'
 return f'''<p:sp><p:nvSpPr><p:cNvPr id="{idx}" name="Texto {idx}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{fill_xml}<a:ln><a:noFill/></a:ln></p:spPr><p:txBody><a:bodyPr wrap="square" lIns="70000" tIns="50000" rIns="70000" bIns="50000" anchor="ctr"><a:normAutofit/></a:bodyPr><a:lstStyle/><a:p><a:pPr algn="l"/><a:r><a:rPr lang="es-PE" sz="{size*100}" b="{1 if bold else 0}"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill><a:latin typeface="Arial"/></a:rPr><a:t>{txt}</a:t></a:r><a:endParaRPr lang="es-PE"/></a:p></p:txBody></p:sp>'''

def picture(idx,pic,x,y,maxw,maxh):
 data=(CAP/pic).read_bytes();iw,ih=struct.unpack('>II',data[16:24])
 scale=min(maxw/iw,maxh/ih);w=int(iw*scale);h=int(ih*scale)
 x+=int((maxw-w)/2);y+=int((maxh-h)/2)
 return f'''<p:pic><p:nvPicPr><p:cNvPr id="{idx}" name="Captura {pic}" descr="Captura del prototipo Lingua IA"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="img1"/><a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{w}" cy="{h}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'''

def slide(index,title,items,pic):
 shapes=[shape(2,title,300000,200000,8500000,570000,28 if len(title)<52 else 21,True,'0B665D')]
 shapes.append(shape(3,'HTA v11 · Interfaz Lingua IA',300000,4730000,6000000,230000,10,False,'596968'))
 shapes.append(shape(4,f'{index} / {len(SLIDES)}',8100000,4730000,750000,230000,10,False,'596968'))
 if pic:
  for j,line in enumerate(items):
   shapes.append(shape(5+j,line,350000,850000+j*860000,4500000,790000,12,j==0,'202C2C', 'F2F7F5' if j%2==0 else None))
  shapes.append(picture(20,pic,5100000,850000,3600000,3450000))
 else:
  if index==1:
   for j,line in enumerate(items):shapes.append(shape(5+j,line,650000,1250000+j*830000,7900000,730000,21 if j==0 else 17,j==0,'202C2C'))
  else:
   row_h=min(750000,3700000//len(items))
   for j,line in enumerate(items):shapes.append(shape(5+j,line,450000,900000+j*row_h,8200000,row_h-60000,16,False,'202C2C','F2F7F5' if j%2==0 else None))
 return XML+f'<p:sld xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}"><p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'+''.join(shapes)+'</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'

def main():
 parts={}
 parts['ppt/theme/theme1.xml']=(BASE/'tools/pptx_theme.xml').read_bytes()
 tree=f'<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr></p:spTree>'
 parts['ppt/slideMasters/slideMaster1.xml']=XML+f'<p:sldMaster xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}"><p:cSld name="Lingua IA">{tree}</p:cSld><p:clrMap accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" bg1="lt1" bg2="lt2" folHlink="folHlink" hlink="hlink" tx1="dk1" tx2="dk2"/><p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="layout"/></p:sldLayoutIdLst><p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>'
 parts['ppt/slideMasters/_rels/slideMaster1.xml.rels']=XML+f'<Relationships xmlns="{PKG}">'+rel('theme','../theme/theme1.xml','theme')+rel('slideLayout','../slideLayouts/slideLayout1.xml','layout')+'</Relationships>'
 parts['ppt/slideLayouts/slideLayout1.xml']=XML+f'<p:sldLayout xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{R}" type="blank" preserve="1"><p:cSld name="En blanco">{tree}</p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'
 parts['ppt/slideLayouts/_rels/slideLayout1.xml.rels']=XML+f'<Relationships xmlns="{PKG}">'+rel('slideMaster','../slideMasters/slideMaster1.xml','master')+'</Relationships>'
 parts['ppt/presentation.xml']=XML+f'<p:presentation xmlns:p="{P}" xmlns:r="{R}"><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="master"/></p:sldMasterIdLst><p:sldIdLst>'+''.join(f'<p:sldId id="{255+i}" r:id="slide{i}"/>' for i in range(1,len(SLIDES)+1))+f'</p:sldIdLst><p:sldSz cx="{W}" cy="{H}" type="screen16x9"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>'
 parts['ppt/_rels/presentation.xml.rels']=XML+f'<Relationships xmlns="{PKG}">'+rel('slideMaster','slideMasters/slideMaster1.xml','master')+rel('theme','theme/theme1.xml','theme')+''.join(rel('slide',f'slides/slide{i}.xml',f'slide{i}') for i in range(1,len(SLIDES)+1))+'</Relationships>'
 parts['_rels/.rels']=XML+f'<Relationships xmlns="{PKG}">'+rel('officeDocument','ppt/presentation.xml','presentation')+'</Relationships>'
 images={}
 for i,(title,items,pic) in enumerate(SLIDES,1):
  parts[f'ppt/slides/slide{i}.xml']=slide(i,title,items,pic)
  relationships=[rel('slideLayout','../slideLayouts/slideLayout1.xml','layout')]
  if pic:
   if pic not in images:images[pic]=f'capture{len(images)+1}.png'
   relationships.append(rel('image','../media/'+images[pic],'img1'))
  parts[f'ppt/slides/_rels/slide{i}.xml.rels']=XML+f'<Relationships xmlns="{PKG}">'+''.join(relationships)+'</Relationships>'
 for pic,name in images.items():parts['ppt/media/'+name]=(CAP/pic).read_bytes()
 overrides=['ppt/presentation.xml','ppt/slideMasters/slideMaster1.xml','ppt/theme/theme1.xml','ppt/slideLayouts/slideLayout1.xml']
 overrides += [f'ppt/slides/slide{i}.xml' for i in range(1,len(SLIDES)+1)]
 def mime(name):
  if '/slides/' in name:return 'slide'
  if '/slideLayouts/' in name:return 'slideLayout'
  if '/slideMasters/' in name and '/theme/' not in name:return 'slideMaster'
  if '/theme/' in name:return 'theme'
  return 'presentation.main'
 def content_type(name):
  return 'application/vnd.openxmlformats-officedocument.theme+xml' if mime(name)=='theme' else f'application/vnd.openxmlformats-officedocument.presentationml.{mime(name)}+xml'
 parts['[Content_Types].xml']=XML+f'<Types xmlns="{CT}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'+''.join(f'<Override PartName="/{n}" ContentType="{content_type(n)}"/>' for n in overrides)+'</Types>'
 with ZipFile(OUT,'w',ZIP_DEFLATED) as z:
  for name,data in parts.items():
   if name.endswith(('.xml','.rels')):ET.fromstring(data)
   z.writestr(name,data)
 with ZipFile(OUT) as z:
  types={e.get('PartName'):e.get('ContentType') for e in ET.fromstring(z.read('[Content_Types].xml')) if e.tag.endswith('Override')}
  assert types['/ppt/presentation.xml']=='application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml'
  assert types['/ppt/theme/theme1.xml']=='application/vnd.openxmlformats-officedocument.theme+xml'
 print(f'Presentación editable: {len(SLIDES)} diapositivas y {len(images)} capturas.')

if __name__=='__main__':main()
