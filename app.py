"""Servidocumentos: llena las plantillas de la oficina. Se abre con iniciar.bat."""
import base64
import html
import json
import re
from datetime import datetime
from pathlib import Path

import streamlit as st

import documentos as doc
import ia

RAIZ = Path(__file__).parent
GENERADOS = RAIZ / "generados"
RECIBIDOS = RAIZ / "ejemplos_recibidos"
LISTA_TRAMITES = [  # la lista completa de la oficina, para subir ejemplos de los que faltan o de casos nuevos
    "Promesa de compraventa de inmueble", "Promesa de compraventa de vehículo", "Promesa de compraventa de establecimiento de comercio",
    "Poder de venta de inmueble", "Contrato de arrendamiento de casa o habitación", "Contrato de arrendamiento de local comercial",
    "Contrato de arrendamiento de predio rural", "Poder para compra de inmueble", "Poder para cancelar limitaciones al dominio",
    "Solicitud ante empresas de servicios públicos", "Poder para licencia de construcción", "Carta", "Derecho de petición", "Sucesión",
    "Permiso de salida del país de menor de edad", "Carta dirigida a alcaldía", "Carta dirigida a juzgado", "Endoso de CDT",
    "Desistimiento de tránsito", "Referencia", "Carta laboral", "Guarda y custodia de menor de edad",
]
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PERSONA = {"nombre": "el nombre", "cedula": "la cédula", "expedida": "el lugar de expedición", "genero": "el género",
           "domicilio": "el domicilio", "estado_civil": "el estado civil"}
ESTADO_CIVIL = {"soltero": "Soltero(a)", "casado": "Casado(a) con sociedad conyugal vigente",
                "casado_liquidada": "Casado(a) con sociedad conyugal disuelta y liquidada",
                "union": "Soltero(a) con compañero(a) permanente", "divorciado": "Divorciado(a)", "viudo": "Viudo(a)"}
INMUEBLE = {  # campo: (etiqueta, varias líneas, opcional)
    "direccion": ("Dirección o identificación del inmueble", False, False),
    "descripcion": ("Descripción: tipo, área, coeficiente (opcional)", True, True),
    "linderos": ("Linderos", True, False),
    "matricula": ("Matrícula inmobiliaria", False, False),
    "oficina_registro": ("Oficina de registro (ciudad)", False, False),
    "ficha_catastral": ("Ficha catastral", False, False),
    "tradicion": ("Tradición: cómo lo adquirió quien vende", True, False),
}
CORTOS = {"texto", "opcion", "si_no", "fecha", "dinero"}  # campos que van de a dos por fila

st.set_page_config(page_title="Servidocumentos & Asesorías", page_icon=str(RAIZ / "assets" / "icono.png"), layout="wide")
st.html(f"<style>{(RAIZ / 'estilo.css').read_text(encoding='utf-8')}</style>")

# Streamlit no deja cambiar un campo ya dibujado: lo que trae la IA se aplica al empezar la siguiente ejecución
for clave, valor in st.session_state.pop("_pendiente", {}).items():
    st.session_state[clave] = valor
if aviso := st.session_state.pop("_aviso", None):
    st.toast(aviso, icon=":material/check_circle:")

tramites = doc.listar()
with st.sidebar:
    logo = base64.b64encode((RAIZ / "assets" / "logo.png").read_bytes()).decode()
    st.html(f'<div class="marca"><img src="data:image/png;base64,{logo}" alt="Logo de Servidocumentos &amp; Asesorías">'
            '<div><b>Servidocumentos</b><span>&amp; Asesorías</span></div></div>')
    tid = st.radio("Documento", list(tramites), format_func=lambda t: tramites[t]["nombre"], key="tramite")
    panel_avance = st.container()
tramite = tramites[tid]
pasos = ["Personas", *(["Inmueble"] if "inmuebles" in tramite else []), "Condiciones", "Revisar y generar"]
etiquetas = [f"{i}. {paso}" for i, paso in enumerate(pasos, 1)]


def k(*partes):
    return ".".join(map(str, (tid, *partes)))


def tarjeta(*partes):
    """Recuadro blanco; la clave le da la clase CSS st-key-tarjeta-… que usa estilo.css."""
    return st.container(border=True, key="tarjeta-" + k(*partes).replace(".", "-"))


def limpiar(tramite_id):
    for clave in [c for c in st.session_state if str(c).startswith(f"{tramite_id}.")]:
        del st.session_state[clave]
    st.session_state.pop("_generado", None)


def leer_con_ia(etiqueta, clave, funcion, campos):
    if not ia.disponible():
        return
    c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
    archivos = c1.file_uploader(etiqueta, type=["jpg", "jpeg", "png", "pdf"], accept_multiple_files=True, key=k(clave, "archivos"))
    if c2.button("Leer con IA", key=k(clave, "leer"), icon=":material/document_scanner:", disabled=not archivos):
        with st.spinner("Claude está leyendo el documento..."):
            try:
                leido = funcion([(a.name, a.getvalue()) for a in archivos])
            except ia.ErrorIA as e:
                st.error(str(e))
                return
        st.session_state["_pendiente"] = {k(clave, c): leido[c] for c in campos if leido.get(c)}
        st.session_state[k(clave, "leido")] = leido
        st.rerun()


def avisos(clave):
    leido = st.session_state.get(k(clave, "leido"), {})
    for a in leido.get("alertas", []):
        st.error(f"Atención, el certificado registra: {a}")
    if leido.get("titulares"):
        st.info("Propietarios según el certificado: " + "; ".join(leido["titulares"]) + ". Verifique que coincidan con quien vende.")
    for a in leido.get("avisos", []):
        st.warning(f"Verifique: {a}")


def agregar_quitar(clave_n, minimo, maximo, nombre):
    with st.container(horizontal=True):
        if st.session_state[clave_n] < maximo and st.button(f"Agregar {nombre}", key=clave_n + ".mas", icon=":material/add:"):
            st.session_state[clave_n] += 1
            st.rerun()
        if st.session_state[clave_n] > minimo and st.button(f"Quitar {nombre} {st.session_state[clave_n]}", key=clave_n + ".menos",
                                                             icon=":material/remove:", type="tertiary"):
            st.session_state[clave_n] -= 1
            st.rerun()


def personas(papel):
    n = k(papel["id"], "n")
    st.session_state.setdefault(n, papel["min"])
    nombre = papel["titulo"].split(" (")[0].lower()
    st.subheader(papel["titulo"])
    if papel.get("ayuda"):
        st.caption(papel["ayuda"])
    if not st.session_state[n]:
        st.caption(f"Este documento no lleva {nombre}. Agréguelo solo si aplica.")
    for i in range(st.session_state[n]):
        clave = f"{papel['id']}.{i}"
        with tarjeta(clave):
            if papel["max"] > 1:
                st.markdown(f"**{nombre.capitalize()} {i + 1}**")
            leer_con_ia("Cédula: foto o PDF, frente y reverso", clave, ia.leer_cedula, ["nombre", "cedula", "expedida", "genero"])
            avisos(clave)
            c1, c2 = st.columns(2)
            c1.text_input("Nombre completo", key=k(clave, "nombre"), placeholder="Como aparece en la cédula")
            c2.text_input("Número de cédula", key=k(clave, "cedula"), placeholder="Solo números")
            c1.text_input("Expedida en", key=k(clave, "expedida"), placeholder="Ej: Armenia Quindío")
            c2.radio("Género", ["F", "M"], format_func={"F": "Mujer", "M": "Hombre"}.get, horizontal=True, index=None, key=k(clave, "genero"))
            if "domicilio" in papel.get("pide", []):
                c1.text_input("Domicilio (vecino de)", key=k(clave, "domicilio"), placeholder="Ej: Caicedonia Valle")
            if "estado_civil" in papel.get("pide", []):
                c2.selectbox("Estado civil", list(ESTADO_CIVIL), format_func=ESTADO_CIVIL.get, index=None, key=k(clave, "estado_civil"),
                             placeholder="Elija una opción")
    agregar_quitar(n, papel["min"], papel["max"], nombre)


def inmuebles(config):
    n = k("inm", "n")
    st.session_state.setdefault(n, config["min"])
    for i in range(st.session_state[n]):
        clave = f"inm.{i}"
        with tarjeta(clave):
            if config["max"] > 1:
                st.markdown(f"**Inmueble {i + 1}**")
            leer_con_ia("Certificado de tradición: PDF o fotos", clave, ia.leer_certificado, config["campos"])
            avisos(clave)
            campos = config["campos"]
            st.text_input(INMUEBLE["direccion"][0], key=k(clave, "direccion"))
            cortos = [c for c in campos if c != "direccion" and not INMUEBLE[c][1]]
            for col, c in zip(st.columns(len(cortos)) if cortos else [], cortos):
                col.text_input(INMUEBLE[c][0], key=k(clave, c))
            for c in campos:
                if INMUEBLE[c][1]:
                    st.text_area(INMUEBLE[c][0], key=k(clave, c))
    agregar_quitar(n, config["min"], config["max"], "inmueble")


def resumen():
    """Datos ya escritos, para que Claude redacte con los nombres y valores correctos."""
    datos, _ = recoger()
    lineas = []
    for papel in tramite["papeles"]:
        lista = datos["papeles"][papel["id"]]
        if lista and all(p["genero"] for p in lista):
            g = doc.grupo(lista, papel["rol"])
            lineas.append(f"{g.EL}: {', '.join(p.nombre for p in g.personas)}")
    for c in tramite["campos"]:
        v = datos["campos"].get(c["id"])
        if v and c["tipo"] in ("texto", "opcion", "fecha", "dinero"):
            lineas.append(f"{c['etiqueta']}: {doc.pesos(int(v)) if c['tipo'] == 'dinero' else v}")
    return "\n".join(lineas)


def redaccion(c, clave):
    st.markdown(f"**{c['etiqueta']}**")
    if ia.disponible():
        pedido = st.text_area("Describa lo pactado y Claude lo redacta", key=clave + ".pedido",
                              placeholder="Ej: paga 20 millones hoy y el resto con crédito del Banco Davivienda el 15 de diciembre")
        if st.button("Redactar con IA", key=clave + ".redactar", icon=":material/edit_note:", disabled=not pedido):
            with st.spinner("Claude está redactando..."):
                try:
                    texto = ia.redactar(c["instruccion"], c.get("ejemplos", []), resumen(), pedido)
                except ia.ErrorIA as e:
                    st.error(str(e))
                else:
                    st.session_state["_pendiente"] = {clave: doc.marcadores(texto)}
                    st.rerun()
    st.text_area("Texto que irá en el documento (revíselo)", key=clave, height=160)


def visible(c):
    """Campos que solo aplican según otra respuesta, ej. "si": {"gastos": "otro"}."""
    return all(st.session_state.get(k("campo", otro)) == valor for otro, valor in c.get("si", {}).items())


def lista(c, clave):
    """Filas que se agregan según el caso, ej. las limitaciones que se cancelan antes de vender."""
    n = clave + ".n"
    st.session_state.setdefault(n, 0)
    st.markdown(f"**{c['etiqueta']}**")
    st.caption(c.get("ayuda", ""))
    for i in range(st.session_state[n]):
        with tarjeta(c["id"], i):
            st.markdown(f"**{c['item'].capitalize()} {i + 1}**")
            for sub in c["campos"]:
                campo(sub, f"{clave}.{i}.{sub['id']}")
    agregar_quitar(n, 0, c.get("max", 5), c["item"])


def campo(c, clave=None):
    if not visible(c):
        return
    clave = clave or k("campo", c["id"])
    if "defecto" in c:
        st.session_state.setdefault(clave, c["defecto"])
    etiqueta, ayuda = c["etiqueta"], c.get("ayuda")
    if c["tipo"] == "texto":
        st.text_input(etiqueta, key=clave, help=ayuda)
    elif c["tipo"] == "texto_largo":
        st.text_area(etiqueta, key=clave, help=ayuda)
    elif c["tipo"] == "opcion":
        opciones = c["opciones"]
        st.selectbox(etiqueta, list(opciones), format_func=opciones.get if isinstance(opciones, dict) else str, key=clave, help=ayuda)
    elif c["tipo"] == "si_no":
        st.checkbox(etiqueta, key=clave, help=ayuda)
    elif c["tipo"] == "fecha":
        st.date_input(etiqueta, value=None, format="DD/MM/YYYY", key=clave, help=ayuda)
    elif c["tipo"] == "dinero":
        valor = st.number_input(etiqueta, min_value=0, step=100_000, key=clave, help=ayuda)
        if valor:
            st.caption(doc.pesos(int(valor)))
        elif defecto := doc.valor_por_defecto(c, {x["id"]: st.session_state.get(k("campo", x["id"])) for x in tramite["campos"]}):
            p = c["defecto_porcentaje"]
            base = next(x["etiqueta"] for x in tramite["campos"] if x["id"] == p["campo"]).lower()
            st.caption(f"Si lo deja en 0 se usa el {p['porcentaje']}% del {base}: {doc.pesos(defecto)}")
    elif c["tipo"] == "redaccion":
        redaccion(c, clave)
    elif c["tipo"] == "lista":
        lista(c, clave)


def condiciones():
    """Los campos cortos van de a dos por fila; los textos largos y las listas, a todo lo ancho."""
    fila, columna = None, 0
    for c in tramite["campos"]:
        if not visible(c):
            continue
        if c["tipo"] in CORTOS:
            if fila is None or columna == 2:
                fila, columna = st.columns(2, gap="medium"), 0
            with fila[columna]:
                campo(c)
            columna += 1
        else:
            fila = None
            campo(c)


def recoger():
    """Junta lo escrito en el formulario. Devuelve (datos, errores); cada error es (paso, mensaje)."""
    datos, errores = {"papeles": {}, "inmuebles": [], "campos": {}}, []
    for papel in tramite["papeles"]:
        lista = []
        for i in range(st.session_state.get(k(papel["id"], "n"), papel["min"])):
            clave = f"{papel['id']}.{i}"
            p = {c: st.session_state.get(k(clave, c)) or "" for c in ("nombre", "cedula", "expedida", "genero", *papel.get("pide", []))}
            quien = papel["titulo"] + (f" {i + 1}" if papel["max"] > 1 else "")
            faltan = [PERSONA[c] for c, v in p.items() if not v.strip()]
            if faltan:
                errores.append(("Personas", f"{quien}: falta {', '.join(faltan)}."))
            elif not re.fullmatch(r"\d{5,10}", re.sub(r"[.\s]", "", p["cedula"])):
                errores.append(("Personas", f"{quien}: la cédula debe tener entre 5 y 10 dígitos."))
            lista.append(p)
        datos["papeles"][papel["id"]] = lista
    if "inmuebles" in tramite:
        for i in range(st.session_state.get(k("inm", "n"), tramite["inmuebles"]["min"])):
            inmueble = {c: st.session_state.get(k(f"inm.{i}", c)) or "" for c in tramite["inmuebles"]["campos"]}
            faltan = [INMUEBLE[c][0].lower() for c, v in inmueble.items() if not v.strip() and not INMUEBLE[c][2]]
            if faltan:
                errores.append(("Inmueble", f"Inmueble {i + 1}: falta {', '.join(faltan)}."))
            datos["inmuebles"].append(inmueble)
    for c in tramite["campos"]:
        clave = k("campo", c["id"])
        if c["tipo"] == "lista":
            v = [{s["id"]: st.session_state.get(f"{clave}.{i}.{s['id']}") or "" for s in c["campos"]}
                 for i in range(st.session_state.get(clave + ".n", 0))]
            for i, fila in enumerate(v):
                faltan = [s["etiqueta"].lower() for s in c["campos"] if not s.get("opcional") and not fila[s["id"]].strip()]
                if faltan:
                    errores.append(("Condiciones", f"{c['item'].capitalize()} {i + 1}: falta {', '.join(faltan)}."))
        else:
            v = st.session_state.get(clave) if visible(c) else None
            if visible(c) and not (v.strip() if isinstance(v, str) else v) and c["tipo"] != "si_no" and not c.get("opcional"):
                errores.append(("Condiciones", f"Falta: {c['etiqueta'].lower()}."))
        datos["campos"][c["id"]] = v
    return datos, errores


def continuar(i):
    st.button(f"Continuar: {pasos[i + 1].lower()}", key=k("continuar", i), icon=":material/arrow_forward:",
              on_click=st.session_state.__setitem__, args=(k("paso"), etiquetas[i + 1]))


def generar(datos):
    archivo, texto = doc.generar(tid, datos)
    partes = " - ".join(lista[0]["nombre"].strip().upper() for lista in list(datos["papeles"].values())[:2] if lista)
    nombre = re.sub(r'[\\/:*?"<>|]', "", f"{datetime.now():%Y-%m-%d %H%M} {tramite['nombre'].upper()} - {partes}")[:150]
    GENERADOS.mkdir(exist_ok=True)
    (GENERADOS / f"{nombre}.docx").write_bytes(archivo)
    (GENERADOS / f"{nombre}.json").write_text(json.dumps({"tramite": tid, **datos}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    st.session_state["_generado"] = (tid, f"{nombre}.docx", archivo, doc.pendientes(texto), texto)


def resultado():
    generado = st.session_state.get("_generado")
    if not generado or generado[0] != tid:
        return
    _, nombre, archivo, pendientes, texto = generado
    st.success(f"Documento listo. Quedó guardado en la carpeta generados como «{nombre}». Revíselo completo antes de imprimir.",
               icon=":material/check_circle:")
    for p in pendientes:
        st.warning(f"El documento tiene una parte por completar: {p}")
    with st.container(horizontal=True):
        st.download_button("Descargar Word", archivo, file_name=nombre, mime=DOCX, type="primary", icon=":material/download:")
        st.button("Empezar otro documento", key="otro", icon=":material/add:", on_click=limpiar, args=(tid,))
    with st.expander("Ver el texto del documento", icon=":material/visibility:"):
        parrafos = "".join(f"<p>{html.escape(linea)}</p>" for linea in texto.splitlines() if linea.strip())
        st.html(f'<div class="hoja" role="document" aria-label="Vista previa del documento">{parrafos}</div>')


@st.dialog("Subir documentos de ejemplo", width="large")
def subir_ejemplos():
    st.write("Suba 2 o 3 documentos ya llenos de un trámite que falte en la app, o de un caso nuevo de uno que ya está. "
             "Con ellos se arma su plantilla.")
    nombre = st.selectbox("Trámite", [*LISTA_TRAMITES, "Otro"], index=None, placeholder="Elija el trámite", key="ejemplos.tramite")
    if nombre == "Otro":
        nombre = st.text_input("¿Qué trámite es?", key="ejemplos.otro").strip()
    archivos = st.file_uploader("Documentos: Word, PDF o fotos", type=["doc", "docx", "pdf", "jpg", "jpeg", "png"],
                                accept_multiple_files=True, key="ejemplos.archivos")
    nota = st.text_area("Notas (opcional)", key="ejemplos.nota",
                        placeholder="Ej: este modelo es para cuando hay dos arrendatarios")
    if st.button("Guardar documentos", type="primary", icon=":material/upload:", disabled=not (nombre and archivos)):
        doc.guardar_ejemplos(RECIBIDOS, nombre, [(a.name, a.getvalue()) for a in archivos], nota)
        cuantos = "1 documento" if len(archivos) == 1 else f"{len(archivos)} documentos"
        st.session_state["_aviso"] = f"Se guardó {cuantos} de «{nombre}»." if len(archivos) == 1 else f"Se guardaron {cuantos} de «{nombre}»."
        st.rerun()
    if recibidos := doc.ejemplos_recibidos(RECIBIDOS):
        st.caption("Ya recibidos: " + " · ".join(f"{t} ({n})" for t, n in recibidos.items()))
    st.caption("Quedan guardados en este computador, en la carpeta ejemplos_recibidos de la app. No se suben a internet.")


# ---------------------------------------------------------------- pantalla
st.html(f'<div class="encabezado"><span class="etiqueta">Nuevo documento</span><h1>{html.escape(tramite["nombre"])}</h1>'
        "<p>Llene los datos paso a paso. Al final descarga el Word con el formato de la oficina, listo para revisar e imprimir.</p></div>")

pestanas = st.tabs(etiquetas, key=k("paso"), on_change="rerun")
for i, paso in enumerate(pasos[:-1]):
    with pestanas[i]:
        if paso == "Personas":
            for papel in tramite["papeles"]:
                personas(papel)
        elif paso == "Inmueble":
            inmuebles(tramite["inmuebles"])
        else:
            condiciones()
        st.divider()
        continuar(i)

with pestanas[-1]:
    datos, errores = recoger()
    if errores:
        st.markdown(f"**Faltan datos en {len({p for p, _ in errores})} de los pasos.** Complételos para poder generar el documento:")
        st.markdown("\n".join(f"- **{paso}:** {mensaje}" for paso, mensaje in errores))
    else:
        st.markdown(":material/check_circle: **Todo está completo.** Ya puede generar el documento.")
    if st.button("Generar documento", type="primary", key="generar", icon=":material/description:"):
        if errores:
            st.error(f"No se puede generar todavía: faltan {len(errores)} datos de la lista de arriba.")
        else:
            generar(datos)
    resultado()

with panel_avance:
    pendientes = {paso for paso, _ in errores}
    filas = "".join(f'<li class="{"" if paso in pendientes else "ok"}">{paso}<span>{"Pendiente" if paso in pendientes else "Completo"}</span></li>'
                    for paso in pasos[:-1])
    st.html(f'<p class="avance-titulo">Avance</p><ul class="avance">{filas}</ul>')
    if ia.disponible():
        st.badge("Lectura con IA activa", icon=":material/check:", color="green")
    else:
        st.badge("IA sin configurar: datos a mano", icon=":material/info:", color="gray")
    st.button("Empezar un documento nuevo", key="limpiar", icon=":material/restart_alt:", on_click=limpiar, args=(tid,))
    st.html('<p class="avance-titulo">¿Falta un trámite?</p>')
    st.caption("Suba ejemplos ya llenos para agregarlo a la app.")
    if st.button("Subir documentos de ejemplo", key="ejemplos", icon=":material/upload_file:"):
        subir_ejemplos()
