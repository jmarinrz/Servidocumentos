"""Pruebas de Servidocumentos (datos ficticios). Ejecutar: .venv\\Scripts\\python pruebas.py"""
import base64
import io
import json
import tempfile
from datetime import date
from pathlib import Path

import anthropic
import httpx2
from PIL import Image
from streamlit.testing.v1 import AppTest

import documentos as doc
import ia

# ---------------------------------------------------------------- IA con respuestas simuladas (no gasta)
pedidos, respuesta = [], {}


def simular(request):
    pedidos.append((request, json.loads(request.content)))
    return httpx2.Response(respuesta.get("estado", 200), json={
        "id": "msg_prueba", "type": "message", "role": "assistant", "model": ia.MODELO, "stop_sequence": None,
        "content": [{"type": "text", "text": respuesta["texto"]}], "stop_reason": respuesta.get("parada", "end_turn"),
        "usage": {"input_tokens": 1, "output_tokens": 1}})


cliente_real = anthropic.Anthropic
anthropic.Anthropic = lambda: cliente_real(api_key="prueba", max_retries=0, http_client=httpx2.Client(transport=httpx2.MockTransport(simular)))
foto = io.BytesIO()
Image.new("RGB", (4000, 3000), "white").save(foto, "JPEG")

respuesta["texto"] = '{"nombre": "ANA PRUEBA", "cedula": "11111111", "expedida": "Armenia Quindío", "genero": "F", "avisos": []}'
assert ia.leer_cedula([("cedula.jpg", foto.getvalue())])["nombre"] == "ANA PRUEBA"
request, cuerpo = pedidos[-1]
assert cuerpo["model"] == "claude-opus-5-5" and cuerpo["fallbacks"] == "default"
assert "server-side-fallback-2026-07-01" in request.headers["anthropic-beta"]
assert cuerpo["output_config"]["format"]["type"] == "json_schema" and cuerpo["output_config"]["effort"] == "medium"
imagen = cuerpo["messages"][0]["content"][0]
assert imagen["type"] == "image" and imagen["source"]["media_type"] == "image/jpeg"
assert max(Image.open(io.BytesIO(base64.b64decode(imagen["source"]["data"]))).size) == 1568

respuesta["texto"] = json.dumps(dict.fromkeys(["direccion", "descripcion", "linderos", "matricula", "oficina_registro", "ficha_catastral", "tradicion"], "x")
                                | {"titulares": [], "alertas": ["Anotación 5: HIPOTECA"], "avisos": []})
assert ia.leer_certificado([("cert.pdf", b"%PDF-1.4 prueba")])["alertas"] == ["Anotación 5: HIPOTECA"]
assert pedidos[-1][1]["messages"][0]["content"][0]["type"] == "document"

respuesta["texto"] = "  dinero que LA PROMITENTE COMPRADORA pagará [[$1000000]].  "
assert ia.redactar("forma de pago", ["ejemplo"], "datos", "paga un millón") == "dinero que LA PROMITENTE COMPRADORA pagará [[$1000000]]."
assert "format" not in pedidos[-1][1]["output_config"]

for caso, mensaje in [({"parada": "refusal"}, "no procesó"), ({"estado": 401}, "clave"), ({"estado": 500}, "error (500)")]:
    respuesta.update(caso)
    try:
        ia.redactar("x", [], "", "")
        raise AssertionError(f"esperaba ErrorIA en {caso}")
    except ia.ErrorIA as e:
        assert mensaje in str(e), str(e)
    respuesta.pop("parada", None), respuesta.pop("estado", None)
try:
    ia.leer_cedula([("foto.jpg", b"no es imagen")])
    raise AssertionError("esperaba ErrorIA")
except ia.ErrorIA as e:
    assert "No se pudo abrir" in str(e)
anthropic.Anthropic = cliente_real

# ---------------------------------------------------------------- valores, fechas y concordancia
for n, esperado in {1: "un", 21: "veintiún", 31: "treinta y un", 100: "cien", 101: "ciento un", 115: "ciento quince",
                    1000: "mil", 1001: "mil un", 21_000: "veintiún mil", 101_000: "ciento un mil", 1_000_000: "un millón",
                    1_001_000: "un millón mil", 1_300_000: "un millón trescientos mil", 21_000_000: "veintiún millones",
                    1_000_000_000: "mil millones", 2_500_000_000: "dos mil quinientos millones",
                    999_999: "novecientos noventa y nueve mil novecientos noventa y nueve"}.items():
    assert doc.letras(n) == esperado, (n, doc.letras(n))
assert doc.pesos(65_000_000) == "SESENTA Y CINCO MILLONES DE PESOS MCT. ($65.000.000)"
assert doc.pesos(1_300_000) == "UN MILLÓN TRESCIENTOS MIL PESOS MCT. ($1.300.000)"
assert doc.pesos(400_000) == "CUATROCIENTOS MIL PESOS MCT. ($400.000)"

f = doc.fecha(date(2026, 3, 28))
assert f["larga"] == "VEINTIOCHO (28) DE MARZO DE 2026", f
assert f["a_los"] == "a los veintiocho (28) días del mes de marzo de 2026", f
assert doc.fecha(date(2026, 3, 21))["larga"] == "VEINTIUNO (21) DE MARZO DE 2026"
assert doc.fecha(date(2026, 1, 31))["larga"] == "TREINTA Y UNO (31) DE ENERO DE 2026"
assert doc.fecha(date(2026, 5, 1))["larga"] == "PRIMERO (1) DE MAYO DE 2026"
assert doc.fecha(date(2026, 5, 1))["a_los"] == "al primer (1er.) día del mes de mayo de 2026"

assert doc.formato_cedula("1115195243") == "1.115.195.243"
assert doc.marcadores("paga [[$20000000]] el [[fecha:2026-12-15]].") == \
    "paga VEINTE MILLONES DE PESOS MCT. ($20.000.000) el QUINCE (15) DE DICIEMBRE DE 2026."
assert doc.pendientes("a [FALTA: banco] b [COMPLETAR: x]") == ["[FALTA: banco]", "[COMPLETAR: x]"]

ROL = ["ARRENDADOR", "ARRENDADORA", "ARRENDADORES", "ARRENDADORAS"]
ANA = {"nombre": "ana prueba", "cedula": "11111111", "expedida": "Armenia Quindío", "genero": "F", "domicilio": "Armenia Quindío"}
LUIS = {"nombre": "luis prueba", "cedula": "22222222", "expedida": "Caicedonia Valle", "genero": "M", "domicilio": "Caicedonia Valle"}
g = doc.grupo([ANA], ROL)
assert (g.EL, g.DEL, g.o, g.a, g.personas[0].nombre) == ("LA ARRENDADORA", "DE LA ARRENDADORA", "a", "a", "ANA PRUEBA")
g = doc.grupo([LUIS], ROL)
assert (g.EL, g.DEL, g.o, g.a) == ("EL ARRENDADOR", "DEL ARRENDADOR", "o", "")
g = doc.grupo([ANA, LUIS], ROL)
assert g.EL == "LOS ARRENDADORES" and g.personas[0].sep == " y " and g.personas[1].sep == ""

# ---------------------------------------------------------------- los 4 trámites con datos ficticios
INMUEBLE = {"direccion": "CALLE 1 # 2-3 APARTAMENTO 101", "descripcion": "Coeficiente de copropiedad 1.5%", "linderos": "NORTE: con la calle 1.",
            "matricula": "000-12345", "oficina_registro": "Sevilla Valle", "ficha_catastral": "0100000000000000",
            "tradicion": "por COMPRAVENTA que le hizo a JUAN PRUEBA, mediante escritura pública No. 1 de fecha 2 de enero de 2020"}
ARRIENDO = {
    "papeles": {"arrendador": [LUIS], "arrendatario": [ANA], "coarrendatario": []},
    "campos": {"tipo_inmueble": "UNA CASA DE HABITACIÓN", "direccion_inmueble": "CALLE 1 # 2-3", "ciudad": "Caicedonia Valle",
               "canon": 900_000, "incluye_administracion": False, "dias_pago": "cinco (05)", "banco": "", "tipo_cuenta": "ahorros",
               "numero_cuenta": "", "duracion": "UN (01) AÑO", "fecha_inicio": date(2026, 11, 1), "deposito": 0, "fecha_firma": date(2026, 10, 28)},
}


def texto(tramite, datos):
    archivo, t = doc.generar(tramite, datos)
    assert archivo[:2] == b"PK" and "{{" not in t and "{%" not in t and "}}" not in t, t[:300]
    return t


t = texto("arrendamiento_vivienda", ARRIENDO)
assert "EL ARRENDADOR" in t and "LA ARRENDADORA" not in t and "LA ARRENDATARIA" in t
assert "CONTRATO DE ARRENDAMIENTO DE UNA CASA DE HABITACIÓN EN CAICEDONIA VALLE:" in t and "ubicada en CALLE 1" in t
assert "NOVECIENTOS MIL PESOS MCT. ($900.000);" in t and "Consignados" not in t
assert "DECIMA OCTAVA" not in t and "DECIMA NOVENA" not in t and "COARRENDATARI" not in t
assert "a los veintiocho (28) días del mes de octubre de 2026" in t

ARRIENDO["papeles"]["coarrendatario"] = [ANA, LUIS]
ARRIENDO["campos"].update(banco="Bancolombia", numero_cuenta="123-456")
t = texto("arrendamiento_vivienda", ARRIENDO)
assert "DECIMA OCTAVA: Para garantizar" in t and "tiene como COARRENDATARIOS a la señora ANA PRUEBA" in t
assert "y al señor LUIS PRUEBA" in t and "quienes para efectos de este Contrato obran" in t
assert "Consignados en la cuenta de ahorros Bancolombia No. 123-456 a nombre de EL ARRENDADOR." in t
ARRIENDO["campos"]["deposito"] = 500_000
t = texto("arrendamiento_vivienda", ARRIENDO)
assert "DECIMA OCTAVA: LA ARRENDATARIA entrega" in t and "DECIMA NOVENA: Para garantizar" in t

PROMESA = {
    "papeles": {"vendedor": [LUIS], "comprador": [ANA]},
    "inmuebles": [INMUEBLE],
    "campos": {"municipio": "Caicedonia Valle", "precio": 80_000_000, "forma_pago": "dinero que LA PROMITENTE COMPRADORA pagará el día [[fecha:2026-11-03]].",
               "fecha_entrega": date(2026, 10, 28), "fecha_escritura": date(2026, 11, 3), "notaria": "Notaría Única de Caicedonia Valle",
               "hora_escritura": "9:00 a.m.", "gastos": "ley", "clausula_penal": 0, "fecha_firma": date(2026, 10, 28)},
}
t = texto("promesa_compraventa_inmueble", PROMESA)
assert "EL PROMITENTE VENDEDOR se obliga a vender a LA PROMITENTE COMPRADORA y ésta a su vez se obliga a comprar a aquel," in t
assert "LOS PROMITENTES CONTRATANTES" in t and "OCHENTA MILLONES DE PESOS MCT. ($80.000.000), dinero que" in t
assert "pagará el día TRES (3) DE NOVIEMBRE DE 2026." in t and "se hará el día de hoy VEINTIOCHO (28) DE OCTUBRE DE 2026" in t
assert "por valor de OCHO MILLONES DE PESOS MCT. ($8.000.000)" in t, "cláusula penal en 0 = 10% del precio"
assert "por partes iguales, salvo la retención en la fuente que estará a cargo de EL PROMITENTE VENDEDOR." in t
assert "Registro de la compraventa, correrán únicamente por cuenta de LA PROMITENTE COMPRADORA." in t
PROMESA["campos"].update(gastos="otro", gastos_otro="Todos los gastos serán asumidos por LA PROMITENTE COMPRADORA.", clausula_penal=5_000_000)
t = texto("promesa_compraventa_inmueble", PROMESA)
assert "a las 9:00 a.m. Todos los gastos serán asumidos por LA PROMITENTE COMPRADORA." in t and "retención" not in t
assert "por valor de CINCO MILLONES DE PESOS MCT. ($5.000.000)" in t

# dos vendedores y dos compradores, con crédito hipotecario
PROMESA["papeles"] = {"vendedor": [ANA, dict(ANA, nombre="eva prueba")], "comprador": [LUIS, ANA]}
PROMESA["campos"].update(gastos="ley", credito=True, banco_credito="BANCO PRUEBA S.A.", estudio_titulos=True)
t = texto("promesa_compraventa_inmueble", PROMESA)
assert "ANA PRUEBA, mayor de edad e identificada" in t and " y EVA PRUEBA, mayor de edad" in t
assert "quienes en adelante se denominarán LAS PROMITENTES VENDEDORAS" in t and "quienes se denominarán LOS PROMITENTES COMPRADORES" in t
assert "LAS PROMITENTES VENDEDORAS se obligan a vender a LOS PROMITENTES COMPRADORES y éstos a su vez se obligan a comprar a aquellas" in t
assert "que tienen y ejercen" in t and "LAS PROMITENTES VENDEDORAS adquirieron" in t and "garantizan que el inmueble que prometen" in t
assert "Declaran LOS PROMITENTES COMPRADORES" in t and "con que cancelarán el precio pactado y asumen" in t
assert "PARÁGRAFO PRIMERO: Las partes contratantes convienen expresa e irrevocablemente autorizar a BANCO PRUEBA S.A." in t
assert "exigida por BANCO PRUEBA S.A. La titulación" in t and "LOS PROMITENTES COMPRADORES quedan libres" in t
assert "se hará el día de la firma de la escritura pública de compraventa" in t and "o donde lo indique BANCO PRUEBA S.A." in t
assert "no se fija cláusula penal" in t and "MULTA" not in t and "constitución de la hipoteca" in t
for firma in ("PROMITENTE VENDEDORA", "PROMITENTE COMPRADOR\n"):
    assert firma in t + "\n"

PODER = {"papeles": {"poderdante": [dict(LUIS, estado_civil="soltero")], "apoderado": [ANA]},
         "inmuebles": [INMUEBLE], "campos": {"relacion_apoderado": "", "autocontrato": False, "copropiedad": "", "cancelaciones": []}}
t = texto("poder_venta_inmueble", PODER)
assert "PARA LA VENTA DE UN INMUEBLE." in t and "a la señora ANA PRUEBA" in t and "MISM" not in t and "auto contratar" not in t
assert "declaro que el inmueble arriba descrito no se encuentra afectado a vivienda familiar." in t and "675" not in t and not doc.pendientes(t)
assert "Mi apoderada está facultada" in t and "ACEPTO EL PODER" in t and "Nosotros" not in t and "CANCELACIÓN" not in t

# los dos cónyuges venden y cancelan la afectación a vivienda familiar
PODER["papeles"]["poderdante"] = [dict(LUIS, estado_civil="casado"), dict(ANA, estado_civil="casado")]
PODER["papeles"]["apoderado"] = [dict(LUIS, nombre="pedro prueba")]
PODER["campos"]["cancelaciones"] = [{"tipo": "AFECTACIÓN A VIVIENDA FAMILIAR", "detalle": "", "escritura": "1 del 2 de enero de 2020 de la Notaría Única", "matricula": "000-12345"}]
t = texto("poder_venta_inmueble", PODER)
assert "PARA LA CANCELACIÓN DE AFECTACIÓN A VIVIENDA FAMILIAR Y VENTA DE UN INMUEBLE." in t
assert "Nosotros, LUIS PRUEBA" in t and " y ANA PRUEBA, mayor de edad, de estado civil casada con sociedad conyugal vigente" in t
assert "conferimos PODER" in t and "en nuestro nombre y representación" in t and "a nuestros intereses" in t
assert "suscriba la escritura pública de CANCELACIÓN DE AFECTACIÓN A VIVIENDA FAMILIAR, constituida por medio de la escritura pública número 1 del 2" in t
assert "hacemos las siguientes" in t and "declaramos que el inmueble" in t and "ya que se cancelará en la parte inicial de la escritura." in t
assert "hayamos convenido" in t and "Que No tenemos" in t and "nos impidan" in t and "aportaremos" in t and "solicitamos se de" in t
assert "Nuestro apoderado está facultado" in t and "como nuestro apoderado" in t
PODER["campos"]["cancelaciones"] = [{"tipo": "PATRIMONIO DE FAMILIA INEMBARGABLE", "detalle": "a nuestro favor", "escritura": "3 de 2002", "matricula": "1"},
                                    {"tipo": "CONDICIÓN RESOLUTORIA", "detalle": "A FAVOR DEL FOREC", "escritura": "3 de 2002", "matricula": "1"}]
t = texto("poder_venta_inmueble", PODER)
assert "LA CANCELACIÓN DE PATRIMONIO DE FAMILIA INEMBARGABLE, CANCELACIÓN DE CONDICIÓN RESOLUTORIA Y VENTA" in t
assert "PATRIMONIO DE FAMILIA INEMBARGABLE a nuestro favor, constituido" in t and "CONDICIÓN RESOLUTORIA A FAVOR DEL FOREC, constituida" in t
assert "a vivienda familiar." in t and "ya que se cancelará" not in t
PODER["papeles"] = {"poderdante": [dict(LUIS, estado_civil="soltero")], "apoderado": [ANA]}
PODER["campos"]["cancelaciones"] = []

PODER["campos"].update(relacion_apoderado="mi hermana", autocontrato=True, copropiedad="Conjunto Prueba")
PODER["inmuebles"] = [INMUEBLE, dict(INMUEBLE, matricula="000-99999")]
t = texto("poder_venta_inmueble", PODER)
assert "a mi hermana la señora ANA PRUEBA" in t and "A SÍ MISMA o" in t and "enajenar estos inmuebles" in t
assert "del CONJUNTO PRUEBA." in t and "000-99999" in t

COMPRA = dict(PODER, campos={"lote": False, "relacion_apoderado": "", "copropiedad": ""})
t = texto("poder_compra_inmueble", COMPRA)
assert "NO ES PROCEDENTE AFECTAR A VIVIENDA FAMILIAR los inmuebles" in t and not doc.pendientes(t)
COMPRA["papeles"] = {"poderdante": [dict(ANA, estado_civil="casado")], "apoderado": [LUIS]}
t = texto("poder_compra_inmueble", COMPRA)
assert doc.pendientes(t) and "yo como compradora" not in t  # casada sin datos del cónyuge; sin copropiedad no va la Ley 675
COMPRA["papeles"]["conyuge"] = [dict(LUIS, nombre="mario prueba")]
t = texto("poder_compra_inmueble", COMPRA)
assert "mi estado civil es casada con sociedad conyugal vigente, con el señor MARIO PRUEBA, mayor de edad e identificado" in t
assert "es nuestro deseo AFECTAR A VIVIENDA FAMILIAR. Manifestación que de manera expresa hago" in t and not doc.pendientes(t)
assert t.count("C.C.") == 2, "el cónyuge no firma"
COMPRA["papeles"] = {"poderdante": [dict(ANA, estado_civil="union"), dict(LUIS, estado_civil="union")], "apoderado": [LUIS]}
t = texto("poder_compra_inmueble", COMPRA)
assert "Nosotros, ANA PRUEBA, mayor de edad, de estado civil soltera con compañero permanente" in t
assert "somos de estado civil solteros compañeros permanentes entre sí, por lo tanto, es nuestro deseo AFECTAR" in t
assert "conferimos PODER" in t and "de nuestras facultades" in t and "a nuestro favor" in t and "Nuestro apoderado está facultado" in t
COMPRA["campos"].update(lote=True, copropiedad="Edificio Prueba")
t = texto("poder_compra_inmueble", COMPRA)
assert "Manifestamos bajo la gravedad del juramento que lo que vamos a adquirir es un lote de terreno; por consiguiente, NO ES PROCEDENTE" in t
assert "nosotros como compradores, manifestamos que nos declaramos solidariamente responsables" in t

# ---------------------------------------------------------------- ejemplos que sube la oficina
with tempfile.TemporaryDirectory() as tmp:
    carpeta = doc.guardar_ejemplos(Path(tmp), "Cartas: laborales", [("../../fuera.docx", b"1"), ("a.pdf", b"2"), ("a.pdf", b"3")], " es el modelo nuevo ")
    assert carpeta.parent == Path(tmp) / "Cartas laborales", carpeta
    assert sorted(f.name for f in carpeta.iterdir()) == ["a.pdf", "a_.pdf", "fuera.docx", "nota.txt"], "nada sale de la carpeta ni se sobrescribe"
    assert (carpeta / "nota.txt").read_text(encoding="utf-8") == "es el modelo nuevo"
    assert doc.ejemplos_recibidos(Path(tmp)) == {"Cartas laborales": 3}
assert doc.ejemplos_recibidos(Path("no-existe")) == {}

# ---------------------------------------------------------------- la app de punta a punta
at = AppTest.from_file(str(Path(__file__).parent / "app.py"), default_timeout=60).run()
assert not at.exception, at.exception
at.button(key="ejemplos").click().run()
assert not at.exception, at.exception
assert "ejemplos.tramite" in [x.key for x in at.selectbox], "abre la ventana para subir ejemplos"
at.radio(key="tramite").set_value("poder_venta_inmueble").run()
at.button(key="generar").click().run()
assert at.error and "faltan" in at.error[0].value, "no genera si faltan datos"
assert any("Poderdante (quien vende) 1: falta el nombre" in m.value for m in at.markdown), "lista lo que falta"

T = "poder_venta_inmueble."
for clave, valor in {"poderdante.0.nombre": "Pedro Prueba", "poderdante.0.cedula": "12.345.678", "poderdante.0.expedida": "Armenia Quindío",
                     "apoderado.0.nombre": "Lina Prueba", "apoderado.0.cedula": "87654321", "apoderado.0.expedida": "Caicedonia Valle",
                     "inm.0.direccion": "CALLE 1 # 2-3", "inm.0.matricula": "000-1", "inm.0.oficina_registro": "Sevilla Valle",
                     "inm.0.ficha_catastral": "0100"}.items():
    at.text_input(key=T + clave).input(valor)
at.radio(key=T + "poderdante.0.genero").set_value("M")
at.radio(key=T + "apoderado.0.genero").set_value("F")
at.selectbox(key=T + "poderdante.0.estado_civil").select("casado")
at.button(key=T + "campo.cancelaciones.n.mas").click().run()
at.button(key="generar").click().run()
assert any("Limitación 1: falta" in m.value for m in at.markdown), "la limitación agregada pide sus datos"
at.text_input(key=T + "campo.cancelaciones.0.escritura").input("123 del 15 de marzo de 2019 de la Notaría Única")
at.text_input(key=T + "campo.cancelaciones.0.matricula").input("000-1")
at.button(key="generar").click().run()
assert not at.exception and not at.error, [e.value for e in at.error]
assert "Documento listo" in at.success[0].value

at.radio(key="tramite").set_value("promesa_compraventa_inmueble").run()
P = "promesa_compraventa_inmueble.campo."
assert P + "gastos_otro" not in [x.key for x in at.text_area], "solo aparece si los gastos son 'otro'"
at.selectbox(key=P + "gastos").select("otro").run()
assert P + "gastos_otro" in [x.key for x in at.text_area]
at.number_input(key=P + "precio").set_value(50_000_000).run()
assert any("10% del precio de venta: CINCO MILLONES DE PESOS" in c.value for c in at.caption), [c.value for c in at.caption]
assert P + "fecha_escritura" in [x.key for x in at.date_input] and P + "banco_credito" not in [x.key for x in at.text_input]
at.checkbox(key=P + "credito").check().run()
assert P + "fecha_escritura" not in [x.key for x in at.date_input] and P + "banco_credito" in [x.key for x in at.text_input]
assert P + "clausula_penal" not in [x.key for x in at.number_input], "con crédito no se fija cláusula penal"

for archivo in (Path(__file__).parent / "generados").glob("*PEDRO PRUEBA*"):
    archivo.unlink()
print("Todas las pruebas pasaron.")
