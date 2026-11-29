"""Informe editable: HTA v11 íntegro y justificación de la interfaz actual."""
from pathlib import Path
from collections import Counter
from html import escape
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED
import re, struct, subprocess, json

from build_guide_docx import run, image_xml, W, R, NS, XML
from build_guides import BASE, get_rows

SOURCE = BASE/'HTA_correo_vocabulario_v11.pdf'
STEM = 'INFORME_USUARIOS_HTA_V11_INTERFAZ'
AUTHORS = 'Misael Palomino Rivadeneyra, Jose Alva Cornejo'
CAP = BASE/'docs/screenshots/actual'
USERS_V8=json.loads((BASE/'docs/hta_v8/contenido.json').read_text())['users_legacy_format']

# Código HTA, implementación observada, reglas de la guía vigente, captura y alcance.
DESIGN = [
('1.1','El chat inicial permite describir una necesidad propia, pegar un correo o partir de un ejemplo editable. La sugerencia cercana al campo propone precisar destinatario y propósito; el usuario puede añadirla, editarla o descartarla. Esto representa el comienzo de 1.1, sin comprobar datos inciertos con la fuente.','C1.3, C5.1, C8.5','02_sugerencia.png','Parcial: la interfaz no verifica identidad, relación ni otros datos del destinatario.'),
('1.2','Comparar dos peticiones y abrir ejemplos de correo permite examinar formulaciones e intención. El apoyo preparado en el chat explica significado y uso; la comparación visible deja las alternativas una junto a otra.','C2.5, C3.1, C6.9','03_comparar.png','Parcial: no busca ni evalúa referencias arbitrarias en fuentes externas o impresas.'),
('1.3','El menú de expresiones ofrece asunto, saludo, petición, razón/finalidad y cierre. Cada apoyo presenta una diferencia lingüística y pide una producción y explicación propias. La ruta es opcional y cada recurso puede consultarse desde el chat.','C3.4, C6.2, C8.7','14_expresiones.png','Parcial: los ejemplos son preparados y no cubren todas las expresiones posibles del HTA.'),
('1.4','Al escribir una dificultad, aparecen sugerencias contextuales junto al compositor. El estudiante puede expresar qué no entiende, abrir la explicación preparada y reformular la consulta. La interacción admite cambiar de camino si la ayuda no basta.','C1.1, C5.1, C7.10','16_sugerencia_ingles.png','Parcial: no hay diccionario, traductor, búsqueda web ni IA en vivo dentro del prototipo; esas vías del HTA siguen siendo externas.'),
('1.5','Pegar un correo muestra fragmentos reconocidos con original, propuesta y motivo. Se puede usar una sugerencia, conservar la frase o deshacer una decisión; las versiones permiten revisar el efecto de cada cambio.','C2.1, C3.8, C4.5, C8.2','04_revision.png','Parcial: la revisión funciona con estructuras de demostración y no evalúa cualquier correo.'),
('1.6','El chat invita a usar la expresión en otra situación y a explicar la elección. La recuperación sin ejemplos es voluntaria; el apoyo anterior se puede consultar si hace falta y esa ayuda se registra.','C7.10, C8.3, C8.7','06_recuperar.png','Parcial: se registran intentos, pero no se comprueba automáticamente si hubo aprendizaje o transferencia correcta.'),
('1.7','Mi aprendizaje agrupa aportes, tema, palabras y versiones. Conversaciones recupera la sesión local y su borrador; el cierre permite anotar dudas y descargar notas. Esto apoya la continuidad entre sesiones.','C7.1, C8.3, C8.10','07_aprendizaje.png','Parcial: el registro depende del navegador local y no programa repasos ni valida retención.'),
('2.1','La consulta de vocabulario conserva la palabra dentro de su oración y muestra el contexto antes de ofrecer una acepción. El estudiante puede comenzar con una hipótesis o abrir el significado.','C2.1, C3.8, C8.7','05_vocabulario.png','Parcial: solo hay fichas preparadas para algunos ejemplos.'),
('2.2','La ficha invita a usar pistas del contexto y a escribir una hipótesis propia antes de contrastar la explicación. Se puede omitir la inferencia cuando no hay pistas suficientes.','C3.1, C6.2, C7.10','05_vocabulario.png','Parcial: la interfaz no determina si la inferencia del estudiante tiene respaldo suficiente.'),
('2.3','La ficha muestra acepción, patrón y ejemplos junto a la oración original; la hipótesis escrita permanece visible para que el estudiante compare. Un contexto diferente no recibe automáticamente la misma definición preparada.','C3.8, C4.5, C7.10','05_vocabulario.png','Parcial: no consulta diccionarios externos ni resuelve acepciones de cualquier texto.'),
('2.4','El bloque de contraste presenta significado y construcción de la acepción del ejemplo. El estudiante explica con sus palabras y puede guardar la palabra para revisarla.','C3.1, C6.9, C8.4','05_vocabulario.png','Parcial: el prototipo ofrece material preparado; no deduce un patrón nuevo de ejemplos arbitrarios ni certifica registro.'),
('2.5','El estudiante produce una oración en el mismo chat y puede contrastarla con el apoyo. El aporte queda registrado con su tema y las ayudas consultadas, sin sustituir el correo en curso.','C1.3, C7.1, C8.7','14_expresiones.png','Parcial: la corrección de una oración libre requiere revisión humana o una fuente externa.'),
('2.6','Intentar sin ejemplos oculta el apoyo para recuperar una expresión; Usar en otra situación plantea un nuevo contexto. Mi aprendizaje conserva el intento, la explicación y la ayuda utilizada.','C7.10, C8.3, C8.8','06_recuperar.png','Parcial: la interfaz documenta la actividad, pero no prueba dominio ni mide retención posterior.'),
]

PLAN_GROUPS = [
('0, 1 y 2 · Elegir la rama', 'Partir de la necesidad: correo (1), vocabulario (2) o ambas. Guardar el punto de origen al cambiar de rama y volver con una explicación o una duda identificada. Retomar mediante 1.7 cuando la práctica se interrumpa.'),
('1.1–1.2 · Situar y comprender', 'Precisar intención, destinatario y dificultad. Con borrador, pasar a revisión; sin él, consultar una referencia pertinente. Si faltan datos, comprobarlos o dejarlos pendientes. Comparar solo formulaciones de intención equivalente.'),
('1.3–1.4 · Aprender recursos del correo', 'Elegir las partes del correo que hacen falta: asunto, saludo, petición, razón/finalidad o cierre. Comprender su significado y uso antes de justificar una aplicación. Ante una duda, elegir una fuente disponible, contrastar y regresar a la parte de origen.'),
('1.5–1.7 · Revisar, transferir y conservar', 'Conservar el borrador y comparar cada propuesta con la intención original. Aplicar, conservar o reformular con una razón. Usar lo comprendido en otra situación, registrar ayudas y versiones, y dejar pendientes lo no resuelto.'),
('2.1–2.3 · Contextualizar e interpretar', 'Conservar la oración donde aparece la expresión. Intentar una hipótesis si hay pistas; si no, consultar sin inventarla. Contrastar acepciones con el contexto y mantener la duda cuando la fuente no baste.'),
('2.4–2.6 · Caracterizar, producir y transferir', 'Estudiar ejemplos de la misma acepción, explicar significado y patrón, y producir una oración propia. Contrastar y corregir o sustituir la expresión. Intentar recuperarla sin definición y aplicarla en otro contexto, registrando la ayuda usada.'),
]

def extract():
    text=subprocess.run(['pdftotext','-layout',str(SOURCE),'-'],check=True,capture_output=True,text=True).stdout
    h0=text.index('Jerarquía completa de tareas y subtareas\n0.')
    p0=text.index('Planes de ejecución y aprendizaje\n',h0)
    p1=text.index('Criterios lingüísticos y evidencias de aprendizaje\n',p0)
    hierarchy=[]
    for line in text[h0:p0].splitlines():
        m=re.match(r'^(\s*)(0|[12](?:\.\d+)*)\.\s+(.+)$',line)
        if m:
            hierarchy.append((m[2],m[3].strip(),max(0,(len(m[1])-2)//2)))
    raw=text[p0:p1]
    raw=re.sub(r'\f?Lingua IA · HTA de aprendizaje[^\n]*\n','',raw)
    raw=re.sub(r'^\s*\d{1,2}\s*$','',raw,flags=re.M)
    matches=list(re.finditer(r'^Plan (0|[12](?:\.\d+)*) · (.+)$',raw,re.M))
    plans=[]
    for i,m in enumerate(matches):
        end=matches[i+1].start() if i+1<len(matches) else len(raw)
        chunk=raw[m.end():end]
        body=re.search(r'Plan '+re.escape(m[1])+r':\s*(.+)',chunk,re.S)
        assert body,m[1]
        content=re.sub(r'\s+',' ',body[1]).strip()
        plans.append((m[1],m[2].strip(),content))
    assert len(hierarchy)==309 and len(plans)==75,(len(hierarchy),len(plans))
    assert {p[0] for p in plans} <= {h[0] for h in hierarchy}
    return hierarchy,plans

def p(text='',style='Normal',runs=None,indent=0):
    props=f'<w:pStyle w:val="{style}"/>'
    if indent:props+=f'<w:ind w:left="{indent}"/>'
    return '<w:p><w:pPr>'+props+'</w:pPr>'+(run(text) if runs is None else runs)+'</w:p>'

def styles():
    spec=[('Normal',21,'202C2C',False),('Title',38,'0B665D',True),('Heading1',29,'0B665D',True),('Heading2',24,'0B665D',True),('Heading3',21,'0B665D',True),('Caption',18,'596968',False),('Task',19,'202C2C',False)]
    out=[f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="21"/><w:lang w:val="es-PE"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="90" w:line="255" w:lineRule="auto"/><w:widowControl/></w:pPr></w:pPrDefault></w:docDefaults>']
    for name,size,color,bold in spec:
        keep='<w:keepNext/>' if name.startswith('Heading') or name=='Title' else ''
        before='<w:spacing w:before="180" w:after="110"/>' if name.startswith('Heading') else ''
        out.append(f'<w:style w:type="paragraph" w:styleId="{name}"'+(' w:default="1"' if name=='Normal' else '')+f'><w:name w:val="{name}"/>'+('' if name=='Normal' else '<w:basedOn w:val="Normal"/>')+f'<w:pPr>{keep}{before}</w:pPr><w:rPr><w:sz w:val="{size}"/><w:color w:val="{color}"/>'+('<w:b/>' if bold else '')+'</w:rPr></w:style>')
    return ''.join(out)+'</w:styles>'

def main():
    hierarchy,plans=extract()
    titles={code:title for code,title,_ in hierarchy}
    rules={r['id']:r for r in get_rows()}
    for code,_,refs,pic,_ in DESIGN:
        assert code in titles and (CAP/pic).is_file()
        assert all(ref in rules for ref in refs.split(', '))
    md=['# Análisis de usuarios, HTA v11 y diseño de la interfaz','',f'**Alumnos:** {AUTHORS}','','**Fuente del análisis y los planes:** HTA_correo_vocabulario_v11.pdf, versión 11 del 26/11/2026. **Fuente de reglas:** GUIA_PRINCIPIOS_IHC.md.','',
        '## 1. Análisis de usuarios','',
        'El HTA v11 delimita el perfil a estudiantes universitarios hispanohablantes de 18 a 25 años, con nivel de referencia B1–B2. Pueden comprender ideas generales y elaborar borradores, pero su conocimiento y seguridad varían según el tema. El objetivo es comprender, comprobar y reutilizar recursos del inglés. Saber una regla no garantiza aplicarla.','',
        'La actividad puede surgir de una necesidad propia, un correo recibido, una consigna, un borrador o una palabra incierta dentro de un fragmento. El perfil declara el uso posible de diccionarios, traductores, IA disponible, apuntes, modelos y ayuda de otras personas. La elección depende de la disponibilidad; las rutas no son hábitos observados de todas las personas.','',
        'El trabajo puede interrumpirse. Conviene conservar contexto, versiones, referencias, ayuda usada y dudas. El HTA v11 no aporta entrevistas ni observaciones nuevas y no confirma horarios, dispositivos, frecuencia de uso o necesidades específicas de accesibilidad de todo el grupo.','',
        '## 2. Análisis jerárquico de tareas','',
        'La raíz 0 es «Aprender inglés». La tarea 1 aborda el aprendizaje mediante correos académicos y la tarea 2, vocabulario en contexto. La jerarquía indica descomposición; la secuencia, alternativas y retornos se detallan en los planes. Se transcriben a continuación las 309 tareas y los 75 planes del HTA v11, sin cambiar su numeración.','',
        '### 2.1 Planes agrupados para la exposición','']
    body=[p('Análisis de usuarios, HTA v11 y diseño de la interfaz','Title'),p(runs=run('Alumnos: ',True)+run(AUTHORS)),p('Fuente: HTA_correo_vocabulario_v11.pdf · Guía de principios IHC','Caption'),
          p('1. Análisis de usuarios','Heading1')]
    for para in md[7:13]:
        if para and not para.startswith('#'):body.append(p(para))
    users_heading='1. Análisis de potenciales grupos de usuarios (Usuarios objetivo)'
    users_md=['## '+users_heading,'','Estudiante universitario de 18 a 25 años con nivel B1-B2 de inglés.','','### Características generales del usuario objetivo','']
    users_body=[p(users_heading,'Heading1'),p(users_md[2]),p('Características generales del usuario objetivo','Heading2')]
    for i,(label,text) in enumerate(USERS_V8):
        title=f'{chr(97+i)}) {label}'
        users_md += [f'**{title}:** {text}','']
        users_body.append(p(runs=run(title+': ',True)+run(text)))
    users_md += ['### Enfoque del análisis','','El análisis y los planes de tareas proceden del HTA v11. Se conserva aquí la estructura y el perfil del análisis de usuarios del HTA v8; las condiciones concretas y las rutas requieren contraste con usuarios.','']
    users_body += [p('Enfoque del análisis','Heading2'),p(users_md[-2])]
    body=body[:3]+users_body
    task_intro=md[16]
    md=md[:6]+users_md+md[14:]
    body += [p('2. Análisis jerárquico de tareas','Heading1'),p(task_intro),p('2.1 Planes agrupados para la exposición','Heading2')]
    for label,summary in PLAN_GROUPS:
        md += [f'**{label}.** {summary}','']
        body += [p(label,'Heading3'),p(summary)]
    md += ['### 2.2 Jerarquía íntegra del HTA v11','']
    body.append(p('2.2 Jerarquía íntegra del HTA v11','Heading2'))
    for code,title,depth in hierarchy:
        text=f'{code}. {title}'
        md.append('  '*depth+'- '+text)
        body.append(p(text,'Task',indent=min(depth,6)*300))
    md+=['','### 2.3 Planes íntegros del HTA v11','']
    body.append(p('2.3 Planes íntegros del HTA v11','Heading2'))
    for code,title,plan in plans:
        md += [f'**Plan {code} · {title}**','',plan,'']
        body += [p(f'Plan {code} · {title}','Heading3'),p(plan)]
    md += ['## 3. Diseño de la interfaz y justificación por tarea','',
        'La interfaz actual es un prototipo local de chat. Los ejemplos y respuestas están preparados; no hay consulta automática a fuentes externas ni evaluación de producciones libres. Las capturas documentan escenarios reproducibles, no resultados de aprendizaje. Las reglas citadas se contrastan con la guía vigente y señalan decisiones de diseño, no una validación con estudiantes.','']
    body += [p('3. Diseño de la interfaz y justificación por tarea','Heading1'),p(md[-2])]
    media={};seen_captures={}
    groups={}
    for item in DESIGN:groups.setdefault(item[3],[]).append(item)
    ordered=[item for items in groups.values() for item in items]
    for i,(code,why,refs,pic,limit) in enumerate(ordered,1):
        head=f'{code}. {titles[code]}'
        path=CAP/pic
        if pic not in media:media[pic]=f'image{len(media)+1}'
        if pic not in seen_captures:
            seen_captures[pic]=len(seen_captures)+1
            covered=', '.join(item[0] for item in groups[pic])
            group_title=f'Pantalla {seen_captures[pic]} · Tareas {covered}'
            md += [f'### {group_title}','',f'Esta pantalla apoya las tareas {covered}. Las justificaciones se desarrollan a continuación de la imagen.','',f'![Captura {seen_captures[pic]}: tareas {covered}](docs/screenshots/actual/{pic})','']
            body += [p(group_title,'Heading2'),p(f'Esta pantalla apoya las tareas {covered}. Las justificaciones se desarrollan a continuación de la imagen.'),image_xml(path,media[pic],seen_captures[pic]),p(f'Captura {seen_captures[pic]}. Tareas {covered}: {pic}','Caption')]
        md += [f'### {head}','','**Cómo se presenta.** '+why,'',
               '**Reglas de diseño aplicadas.** '+ '; '.join(f'{r} · {rules[r]["title"]}' for r in refs.split(', '))+'.','']
        body += [p(head,'Heading3'),p(runs=run('Cómo se presenta. ',True)+run(why)),
                 p(runs=run('Reglas de diseño aplicadas. ',True)+run('; '.join(f'{r} · {rules[r]["title"]}' for r in refs.split(', '))+'.'))]
        md += ['**Alcance.** '+limit,'']
        body.append(p(runs=run('Alcance. ',True)+run(limit)))
    complements=[
        ('01_inicio.png','Inicio del chat','1.1, 1.2 y 2.1','La vista inicial permite expresar una necesidad antes de elegir apoyos. El campo libre admite el punto de partida del estudiante.','C1.3, C6.10, C8.1'),
        ('17_ejemplos_separados.png','Ejemplos de correo y vocabulario','1.2, 1.3 y 2.1','Los grupos separan las dos situaciones de aprendizaje. Preparar un ejemplo conserva la posibilidad de editar el mensaje antes de enviarlo.','C3.4, C8.5, C8.7'),
        ('08_historial.png','Conversaciones y continuidad','1.7 y 2.6','El panel permite recuperar una conversación y continuar el trabajo conservado en el navegador. No constituye un registro de dominio.','C1.2, C5.9, C7.1'),
        ('11_etapas.png','Etapa actual y ruta opcional','1.3, 1.6, 1.7 y 2.6','La ruta orienta y permite volver a una actividad. La etapa visible indica ubicación; abrirla no completa el aprendizaje.','C7.5, C7.8, C8.3'),
        ('09_inicio_movil.png','Inicio en pantalla móvil','1.1 y 2.1','La vista móvil conserva la entrada por chat y los accesos de inicio. Permite inspeccionar la presentación en un ancho reducido.','C1.2, C6.8'),
        ('10_sugerencia_movil.png','Sugerencia contextual en móvil','1.1 y 1.4','La ayuda permanece junto a la escritura también en móvil; el estudiante conserva el control de incorporarla o seguir escribiendo.','C1.3, C5.1'),
        ('12_etapas_movil.png','Ruta de aprendizaje en móvil','1.6, 1.7 y 2.6','La ruta desplegable mantiene visibles las etapas y permite desplazarse dentro del panel en pantallas pequeñas.','C7.5, C8.3'),
        ('13_historial_movil.png','Historial en móvil','1.7 y 2.6','El panel de conversaciones ofrece continuidad en la vista móvil y mantiene el cierre explícito del panel.','C2.6, C7.1'),
        ('15_razon_finalidad_movil.png','Razón y finalidad en inglés','1.3.4, 1.4 y 1.6','El apoyo contrasta una razón con because y una finalidad con to, e invita a explicar y producir una expresión propia.','C3.1, C6.2, C8.7'),
    ]
    md += ['## 4. Capturas complementarias de la interfaz','']
    body.append(p('4. Capturas complementarias de la interfaz','Heading1'))
    for pic,title,codes,why,refs in complements:
        assert pic not in media and (CAP/pic).is_file()
        media[pic]=f'image{len(media)+1}'
        number=len(media)
        caption=f'Captura {number}. {title} · Tareas {codes}'
        md += [f'### {title}','',f'**Tareas:** {codes}.','',f'![{caption}](docs/screenshots/actual/{pic})','',why,'',f'**Reglas aplicadas:** {refs}.','']
        body += [p(title,'Heading2'),p('Tareas: '+codes),image_xml(CAP/pic,media[pic],number),p(caption,'Caption'),p(why),p('Reglas aplicadas: '+refs)]
    md += ['## Correspondencia y límites','',
           'La raíz 0 del HTA describe una meta de aprendizaje; el prototipo ilustra partes de las dos ramas. Una misma pantalla puede apoyar varias subtareas y ninguna captura demuestra por sí sola que una persona comprendió o transfirió un recurso. Para comprobarlo hacen falta producciones, explicaciones y contraste con usuarios. La búsqueda en fuentes físicas o digitales, la consulta a personas y la comprobación de contenidos arbitrarios siguen siendo rutas del HTA que la demo no implementa.','']
    body += [p('Correspondencia y límites','Heading1'),p(md[-2])]
    (BASE/f'{STEM}.md').write_text('\n'.join(md)+'\n')
    sect='<w:sectPr><w:headerReference w:type="default" r:id="header"/><w:footerReference w:type="default" r:id="footer"/><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="480" w:footer="480"/></w:sectPr>'
    parts={'word/document.xml':XML+f'<w:document {NS}><w:body>'+''.join(body)+sect+'</w:body></w:document>',
           'word/styles.xml':XML+styles(),
           'word/header1.xml':XML+f'<w:hdr {NS}>'+p('Lingua IA · Informe de usuarios, HTA e interfaz','Caption')+'</w:hdr>',
           'word/footer1.xml':XML+f'<w:ftr {NS}><w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:fldSimple w:instr="PAGE">'+run('1')+'</w:fldSimple></w:p></w:ftr>'}
    rels=[('styles','styles','styles.xml'),('header','header','header1.xml'),('footer','footer','footer1.xml')]
    rels += [(rel,'image','media/'+pic) for pic,rel in media.items()]
    parts['word/_rels/document.xml.rels']=XML+'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+''.join(f'<Relationship Id="{name}" Type="{R}/{kind}" Target="{target}"/>' for name,kind,target in rels)+'</Relationships>'
    parts['_rels/.rels']=XML+f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="document" Type="{R}/officeDocument" Target="word/document.xml"/></Relationships>'
    types=[('document','document.main'),('styles','styles'),('header1','header'),('footer1','footer')]
    parts['[Content_Types].xml']=XML+'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'+''.join(f'<Override PartName="/word/{name}.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.{kind}+xml"/>' for name,kind in types)+'</Types>'
    output=BASE/f'{STEM}.docx'
    with ZipFile(output,'w',ZIP_DEFLATED) as z:
        for name,value in parts.items():ET.fromstring(value);z.writestr(name,value.encode('utf-8'))
        for pic in media:z.write(CAP/pic,'word/media/'+pic)
    print(f'Generado: {output.name}; {len(hierarchy)} tareas, {len(plans)} planes, {len(DESIGN)} justificaciones y {len(media)} capturas únicas.')

if __name__=='__main__':main()
