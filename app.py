"""Servidocumentos: llena las plantillas de la oficina. Se abre con iniciar.bat."""
import json
import re
from datetime import datetime
from pathlib import Path

import streamlit as st

import documentos as doc
import ia

GENERADOS = Path(__file__).parent / "generados"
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

st.set_page_config(page_title="Servidocumentos", page_icon="📄")

# Streamlit no deja cambiar un campo ya dibujado: lo que trae la IA se aplica al empezar la siguiente ejecución
for clave, valor in st.session_state.pop("_pendiente", {}).items():
    st.session_state[clave] = valor

st.title("Servidocumentos")
tramites = doc.listar()
tid = st.selectbox("Trámite", list(tramites), format_func=lambda t: tramites[t]["nombre"], key="tramite")
tramite = tramites[tid]
if not ia.disponible():
    st.info("La lectura con IA no está configurada (falta ANTHROPIC_API_KEY). Llene los datos a mano.")


def k(*partes):
    return ".".join(map(str, (tid, *partes)))


def leer_con_ia(etiqueta, clave, funcion, campos):
    if not ia.disponible():
        return
    archivos = st.file_uploader(etiqueta, type=["jpg", "jpeg", "png", "pdf"], accept_multiple_files=True, key=k(clave, "archivos"))
    if archivos and st.button("Leer con IA", key=k(clave, "leer")):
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
    c1, c2 = st.columns(2)
    if st.session_state[clave_n] < maximo and c1.button(f"Agregar {nombre}", key=clave_n + ".mas"):
        st.session_state[clave_n] += 1
        st.rerun()
    if st.session_state[clave_n] > minimo and c2.button("Quitar el último", key=clave_n + ".menos"):
        st.session_state[clave_n] -= 1
        st.rerun()


def personas(papel):
    n = k(papel["id"], "n")
    st.session_state.setdefault(n, papel["min"])
    st.subheader(papel["titulo"])
    if papel.get("ayuda"):
        st.caption(papel["ayuda"])
    for i in range(st.session_state[n]):
        clave = f"{papel['id']}.{i}"
        with st.container(border=True):
            leer_con_ia("Foto o PDF de la cédula (frente y reverso)", clave, ia.leer_cedula, ["nombre", "cedula", "expedida", "genero"])
            avisos(clave)
            c1, c2 = st.columns(2)
            c1.text_input("Nombre completo", key=k(clave, "nombre"))
            c2.text_input("Cédula", key=k(clave, "cedula"))
            c1.text_input("Expedida en", key=k(clave, "expedida"), placeholder="Ej: Armenia Quindío")
            c2.radio("Género", ["F", "M"], format_func={"F": "Mujer", "M": "Hombre"}.get, horizontal=True, index=None, key=k(clave, "genero"))
            if "domicilio" in papel.get("pide", []):
                c1.text_input("Domicilio (vecino de)", key=k(clave, "domicilio"), placeholder="Ej: Caicedonia Valle")
            if "estado_civil" in papel.get("pide", []):
                c2.selectbox("Estado civil", list(ESTADO_CIVIL), format_func=ESTADO_CIVIL.get, index=None, key=k(clave, "estado_civil"))
    agregar_quitar(n, papel["min"], papel["max"], papel["titulo"].split(" (")[0].lower())


def inmuebles(config):
    n = k("inm", "n")
    st.session_state.setdefault(n, config["min"])
    st.subheader("Inmuebles" if config["max"] > 1 else "Inmueble")
    for i in range(st.session_state[n]):
        clave = f"inm.{i}"
        with st.container(border=True):
            leer_con_ia("Certificado de tradición (PDF o fotos)", clave, ia.leer_certificado, config["campos"])
            avisos(clave)
            for c in config["campos"]:
                etiqueta, largo, _ = INMUEBLE[c]
                (st.text_area if largo else st.text_input)(etiqueta, key=k(clave, c))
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
        if pedido and st.button("Redactar con IA", key=clave + ".redactar"):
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
        with st.container(border=True):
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


def recoger():
    """Junta lo escrito en el formulario. Devuelve (datos, errores)."""
    datos, errores = {"papeles": {}, "inmuebles": [], "campos": {}}, []
    for papel in tramite["papeles"]:
        lista = []
        for i in range(st.session_state.get(k(papel["id"], "n"), papel["min"])):
            clave = f"{papel['id']}.{i}"
            p = {c: st.session_state.get(k(clave, c)) or "" for c in ("nombre", "cedula", "expedida", "genero", *papel.get("pide", []))}
            quien = papel["titulo"] + (f" {i + 1}" if papel["max"] > 1 else "")
            faltan = [PERSONA[c] for c, v in p.items() if not v.strip()]
            if faltan:
                errores.append(f"{quien}: falta {', '.join(faltan)}.")
            elif not re.fullmatch(r"\d{5,10}", re.sub(r"[.\s]", "", p["cedula"])):
                errores.append(f"{quien}: la cédula debe tener entre 5 y 10 dígitos.")
            lista.append(p)
        datos["papeles"][papel["id"]] = lista
    if "inmuebles" in tramite:
        for i in range(st.session_state.get(k("inm", "n"), tramite["inmuebles"]["min"])):
            inmueble = {c: st.session_state.get(k(f"inm.{i}", c)) or "" for c in tramite["inmuebles"]["campos"]}
            faltan = [INMUEBLE[c][0].lower() for c, v in inmueble.items() if not v.strip() and not INMUEBLE[c][2]]
            if faltan:
                errores.append(f"Inmueble {i + 1}: falta {', '.join(faltan)}.")
            datos["inmuebles"].append(inmueble)
    for c in tramite["campos"]:
        clave = k("campo", c["id"])
        if c["tipo"] == "lista":
            v = [{s["id"]: st.session_state.get(f"{clave}.{i}.{s['id']}") or "" for s in c["campos"]}
                 for i in range(st.session_state.get(clave + ".n", 0))]
            for i, fila in enumerate(v):
                faltan = [s["etiqueta"].lower() for s in c["campos"] if not s.get("opcional") and not fila[s["id"]].strip()]
                if faltan:
                    errores.append(f"{c['item'].capitalize()} {i + 1}: falta {', '.join(faltan)}.")
        else:
            v = st.session_state.get(clave) if visible(c) else None
            if visible(c) and not (v.strip() if isinstance(v, str) else v) and c["tipo"] != "si_no" and not c.get("opcional"):
                errores.append(f"Falta: {c['etiqueta'].lower()}.")
        datos["campos"][c["id"]] = v
    return datos, errores


for papel in tramite["papeles"]:
    personas(papel)
if "inmuebles" in tramite:
    inmuebles(tramite["inmuebles"])
st.subheader("Condiciones")
for c in tramite["campos"]:
    campo(c)

st.divider()
if st.button("Generar documento", type="primary", key="generar"):
    datos, errores = recoger()
    for e in errores:
        st.error(e)
    if not errores:
        archivo, texto = doc.generar(tid, datos)
        partes = " - ".join(lista[0]["nombre"].strip().upper() for lista in list(datos["papeles"].values())[:2] if lista)
        nombre = re.sub(r'[\\/:*?"<>|]', "", f"{datetime.now():%Y-%m-%d %H%M} {tramite['nombre'].upper()} - {partes}")[:150]
        GENERADOS.mkdir(exist_ok=True)
        (GENERADOS / f"{nombre}.docx").write_bytes(archivo)
        (GENERADOS / f"{nombre}.json").write_text(json.dumps({"tramite": tid, **datos}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        st.session_state["_generado"] = (tid, f"{nombre}.docx", archivo, doc.pendientes(texto))

if st.session_state.get("_generado", (None,))[0] == tid:
    _, nombre, archivo, pendientes = st.session_state["_generado"]
    st.success(f"Documento listo y guardado en la carpeta generados: {nombre}. Revíselo completo antes de imprimir.")
    for p in pendientes:
        st.warning(f"El documento tiene una parte por completar: {p}")
    st.download_button("Descargar Word", archivo, file_name=nombre, mime=DOCX, type="primary")
