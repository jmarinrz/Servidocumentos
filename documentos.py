"""Lógica de los documentos: valores y fechas en letras, concordancia de género y número, y generación del Word."""
import io
import json
import re
from datetime import date, datetime
from pathlib import Path

from docx import Document
from docxtpl import DocxTemplate

TRAMITES = Path(__file__).parent / "tramites"

# ---------------------------------------------------------------- números y fechas en letras

_UNIDADES = ("cero un dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis "
             "diecisiete dieciocho diecinueve veinte veintiún veintidós veintitrés veinticuatro veinticinco "
             "veintiséis veintisiete veintiocho veintinueve").split()
_DECENAS = "_ _ _ treinta cuarenta cincuenta sesenta setenta ochenta noventa".split()
_CENTENAS = "_ ciento doscientos trescientos cuatrocientos quinientos seiscientos setecientos ochocientos novecientos".split()
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def _hasta_999(n):
    centenas, resto = divmod(n, 100)
    partes = ["cien" if n == 100 else _CENTENAS[centenas]] if centenas else []
    if 0 < resto < 30:
        partes.append(_UNIDADES[resto])
    elif resto >= 30:
        decenas, unidad = divmod(resto, 10)
        partes.append(_DECENAS[decenas] + (f" y {_UNIDADES[unidad]}" if unidad else ""))
    return " ".join(partes)


def letras(n: int) -> str:
    """Número en letras con apócope ("un", "veintiún"), como se escribe antes de "mil", "millones" o "pesos"."""
    if n == 0:
        return "cero"
    millones, resto = divmod(n, 1_000_000)
    miles, unidades = divmod(resto, 1000)
    partes = []
    if millones:
        partes.append("un millón" if millones == 1 else letras(millones) + " millones")
    if miles:
        partes.append("mil" if miles == 1 else _hasta_999(miles) + " mil")
    if unidades:
        partes.append(_hasta_999(unidades))
    return " ".join(partes)


def pesos(n: int) -> str:
    """65000000 -> 'SESENTA Y CINCO MILLONES DE PESOS MCT. ($65.000.000)'"""
    de = " DE" if n % 1_000_000 == 0 else ""
    return f"{letras(n).upper()}{de} PESOS MCT. (${n:,})".replace(",", ".")


def fecha(f: date) -> dict:
    """Las formas en que la oficina escribe una fecha."""
    dia = "primero" if f.day == 1 else re.sub(r"\bun$", "uno", letras(f.day)).replace("veintiún", "veintiuno")
    mes = MESES[f.month - 1]
    a_los = "al primer (1er.) día" if f.day == 1 else f"a los {dia} ({f.day}) días"
    return {
        "iso": f.isoformat(),
        "larga": f"{dia} ({f.day}) de {mes} de {f.year}".upper(),  # VEINTIOCHO (28) DE MARZO DE 2026
        "a_los": f"{a_los} del mes de {mes} de {f.year}",  # a los veintiocho (28) días del mes de marzo de 2026
    }


def formato_cedula(cedula: str) -> str:
    digitos = re.sub(r"\D", "", cedula or "")
    return f"{int(digitos):,}".replace(",", ".") if digitos else ""


def marcadores(texto: str) -> str:
    """Convierte [[$15000000]] y [[fecha:2026-10-15]] (lo que escribe la IA) a letras."""
    texto = re.sub(r"\[\[\$\s*([\d.,]+)\]\]", lambda m: pesos(int(re.sub(r"\D", "", m[1]))), texto)
    return re.sub(r"\[\[fecha:(\d{4}-\d{2}-\d{2})\]\]", lambda m: fecha(date.fromisoformat(m[1]))["larga"], texto)


def pendientes(texto: str) -> list[str]:
    """Marcas que la IA o la plantilla dejan cuando falta información."""
    return re.findall(r"\[(?:FALTA|COMPLETAR)[^\]]*\]", texto)

# ---------------------------------------------------------------- género y número

ESTADOS_CIVILES = {  # clave: (hombre, mujer)
    "soltero": ("soltero sin compañera permanente", "soltera sin compañero permanente"),
    "casado": ("casado con sociedad conyugal vigente", "casada con sociedad conyugal vigente"),
    "casado_liquidada": ("casado con sociedad conyugal disuelta y liquidada", "casada con sociedad conyugal disuelta y liquidada"),
    "union": ("soltero con compañera permanente", "soltera con compañero permanente"),
    "divorciado": ("divorciado sin compañera permanente", "divorciada sin compañero permanente"),
    "viudo": ("viudo sin compañera permanente", "viuda sin compañero permanente"),
}
SIN_PAREJA = {"soltero", "divorciado", "viudo"}  # no procede afectación a vivienda familiar (Ley 258 de 1996)
PAREJA_ENTRE_SI = {"casado": "casados con sociedad conyugal vigente entre sí", "union": "solteros compañeros permanentes entre sí"}


class Concordancia:
    """Palabras que cambian con el género y el número. En la plantilla: {{ x.EL }}, identificad{{ x.o }},
    portador{{ x.a }}, se llamará{{ x.n }}, quien{{ x.es }}, {{ x.g('éste', 'ésta', 'éstos', 'éstas') }},
    {{ x.num('confiero', 'conferimos') }}."""

    def __init__(self, femenino: bool, plural: bool, rol=("", "", "", "")):
        k = 2 * plural + femenino  # 0 hombre, 1 mujer, 2 hombres o mixto, 3 mujeres
        self._k, self.femenino, self.plural = k, femenino, plural
        self.ART = ("EL", "LA", "LOS", "LAS")[k]
        self.art = self.ART.lower()
        self.ROL = rol[k]
        self.EL = f"{self.ART} {self.ROL}"
        self.DEL = f"{('DEL', 'DE LA', 'DE LOS', 'DE LAS')[k]} {self.ROL}"
        self.o = ("o", "a", "os", "as")[k]
        self.a = ("", "a", "es", "as")[k]
        self.s, self.es, self.n = ("s", "es", "n") if plural else ("", "", "")
        self.sr = ("el señor", "la señora", "los señores", "las señoras")[k]
        self.al_sr = ("al señor", "a la señora", "a los señores", "a las señoras")[k]

    def g(self, *formas):
        return formas[self._k]

    def num(self, singular, plural):
        return plural if self.plural else singular


def persona(datos: dict, rol, firma=None) -> Concordancia:
    p = Concordancia(datos.get("genero") == "F", False, rol)
    p.nombre = datos["nombre"].strip().upper()
    p.cedula = formato_cedula(datos["cedula"])
    p.expedida = datos["expedida"].strip()
    p.domicilio = (datos.get("domicilio") or "").strip()
    clave = datos.get("estado_civil") or ""
    p.estado_civil = ESTADOS_CIVILES[clave][p.femenino] if clave else ""
    p.sin_pareja = clave in SIN_PAREJA
    p.FIRMA = firma or p.ROL
    return p


def grupo(lista: list[dict], rol, firma=None) -> Concordancia:
    personas = [persona(d, rol, firma) for d in lista]
    g = Concordancia(bool(personas) and all(p.femenino for p in personas), len(personas) > 1, rol)
    for i, p in enumerate(personas):
        p.sep = "" if i == len(personas) - 1 else " y " if i == len(personas) - 2 else ", "
    g.personas = personas
    g.sin_pareja = all(p.sin_pareja for p in personas)
    claves = {d.get("estado_civil") for d in lista}
    # dos personas casadas o en unión marital entre sí (ej. esposos que compran juntos)
    g.estado_pareja = PAREJA_ENTRE_SI.get(claves.pop(), "") if len(personas) == 2 and len(claves) == 1 else ""
    return g

# ---------------------------------------------------------------- trámites

def listar() -> dict:
    return {d.name: cargar(d.name) for d in sorted(TRAMITES.iterdir()) if (d / "tramite.json").exists()}


def cargar(tramite_id: str) -> dict:
    return json.loads((TRAMITES / tramite_id / "tramite.json").read_text(encoding="utf-8"))


def valor_por_defecto(campo: dict, campos: dict) -> int:
    """Valor de un campo de dinero dejado en 0, ej. cláusula penal = 10% del precio."""
    p = campo.get("defecto_porcentaje")
    return round(int(campos.get(p["campo"]) or 0) * p["porcentaje"] / 100) if p else 0


def contexto(tramite: dict, datos: dict) -> dict:
    """datos = {"papeles": {papel: [persona, ...]}, "inmuebles": [...], "campos": {campo: valor}}"""
    ctx, firmantes = {}, []
    for papel in tramite["papeles"]:
        g = grupo(datos["papeles"].get(papel["id"], []), papel["rol"], papel.get("firma"))
        ctx[papel["id"]] = g
        if papel.get("firma") is not False:  # el cónyuge que solo se menciona no firma
            firmantes += g.personas
    ctx["firmantes"] = firmantes
    ctx["partes"] = Concordancia(all(p.femenino for p in firmantes), True)
    inmuebles = [{k: (v or "").strip() for k, v in i.items()} for i in datos.get("inmuebles", [])]
    ctx["inmuebles"] = inmuebles
    ctx["inmueble"] = inmuebles[0] if inmuebles else {}
    ctx["inm"] = Concordancia(False, len(inmuebles) > 1)
    for c in tramite["campos"]:
        v = datos["campos"].get(c["id"])
        if c["tipo"] == "dinero":
            v = v or valor_por_defecto(c, datos["campos"])
            v = pesos(int(v)) if v else ""
        elif c["tipo"] == "fecha":
            v = fecha(v) if v else {}
        elif c["tipo"] == "redaccion":
            v = marcadores(v or "").strip()
        elif c["tipo"] == "lista":
            v = [{k: (x or "").strip() for k, x in fila.items()} for fila in v or []]
        elif isinstance(v, str):
            v = v.strip()
        ctx[c["id"]] = "" if v is None else v  # Jinja escribiría "None"
    return ctx


def generar(tramite_id: str, datos: dict) -> tuple[bytes, str]:
    """Devuelve el Word generado y su texto (para revisar marcas pendientes)."""
    plantilla = DocxTemplate(TRAMITES / tramite_id / "plantilla.docx")
    plantilla.render(contexto(cargar(tramite_id), datos), autoescape=True)
    salida = io.BytesIO()
    plantilla.save(salida)
    texto = "\n".join(p.text for p in Document(io.BytesIO(salida.getvalue())).paragraphs)
    return salida.getvalue(), texto

# ---------------------------------------------------------------- ejemplos que manda la oficina

def _nombre_seguro(texto: str) -> str:
    return re.sub(r'[\/:*?"<>|]', "", texto).strip(" .") or "sin nombre"


def guardar_ejemplos(destino: Path, tramite: str, archivos: list[tuple[str, bytes]], nota: str = "") -> Path:
    """Guarda documentos de ejemplo de un trámite en destino/<trámite>/<fecha y hora>/; devuelve esa carpeta."""
    carpeta = destino / _nombre_seguro(tramite) / f"{datetime.now():%Y-%m-%d %H%M%S}"
    carpeta.mkdir(parents=True, exist_ok=True)
    for nombre, datos in archivos:
        ruta = carpeta / _nombre_seguro(Path(nombre).name)  # .name descarta rutas como ../../
        while ruta.exists():  # dos archivos con el mismo nombre en una misma subida
            ruta = ruta.with_stem(ruta.stem + "_")
        ruta.write_bytes(datos)
    if nota.strip():
        (carpeta / "nota.txt").write_text(nota.strip(), encoding="utf-8")
    return carpeta


def ejemplos_recibidos(destino: Path) -> dict[str, int]:
    """Cuántos documentos de ejemplo hay por trámite (sin contar las notas)."""
    if not destino.exists():
        return {}
    return {t.name: sum(1 for f in t.rglob("*") if f.is_file() and f.name != "nota.txt") for t in sorted(destino.iterdir()) if t.is_dir()}
