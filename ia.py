"""Claude lee cédulas y certificados de tradición y redacta cláusulas. Sin ANTHROPIC_API_KEY la app se usa a mano."""
import base64
import io
import json
import os

import anthropic
from PIL import Image, ImageOps, UnidentifiedImageError

MODELO = "claude-opus-5-5"


class ErrorIA(Exception):
    pass


def disponible() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def _archivo(nombre: str, datos: bytes) -> dict:
    if nombre.lower().endswith(".pdf"):
        return {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                               "data": base64.standard_b64encode(datos).decode()}}
    try:
        imagen = ImageOps.exif_transpose(Image.open(io.BytesIO(datos))).convert("RGB")
    except UnidentifiedImageError:
        raise ErrorIA(f"No se pudo abrir la imagen {nombre}. Use JPG, PNG o PDF.")
    imagen.thumbnail((1568, 1568))  # las fotos de celular pasan el límite de la API; este tamaño se lee bien
    salida = io.BytesIO()
    imagen.save(salida, "JPEG", quality=90)
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                        "data": base64.standard_b64encode(salida.getvalue()).decode()}}


def _pedir(sistema: str, contenido: list, esquema: dict | None = None):
    salida = {"effort": "medium"}
    if esquema:
        salida["format"] = {"type": "json_schema", "schema": esquema}
    try:
        respuesta = anthropic.Anthropic().beta.messages.create(
            model=MODELO,
            max_tokens=16000,
            system=sistema,
            messages=[{"role": "user", "content": contenido}],
            output_config=salida,
            # si el modelo se niega por un falso positivo de seguridad, la API reintenta con otro modelo
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except anthropic.AuthenticationError:
        raise ErrorIA("La clave de la API no es válida. Revise ANTHROPIC_API_KEY.")
    except anthropic.RateLimitError:
        raise ErrorIA("Demasiadas solicitudes seguidas. Espere un minuto e intente de nuevo.")
    except anthropic.APIConnectionError:
        raise ErrorIA("No hay conexión con Claude. Revise el internet.")
    except anthropic.APIStatusError as e:
        raise ErrorIA(f"Claude respondió con un error ({e.status_code}). Intente de nuevo o llene los datos a mano.")
    if respuesta.stop_reason == "refusal":
        raise ErrorIA("Claude no procesó este documento. Llene los datos a mano.")
    if respuesta.stop_reason == "max_tokens":
        raise ErrorIA("La respuesta de Claude quedó incompleta. Intente de nuevo.")
    texto = "".join(b.text for b in respuesta.content if b.type == "text")
    return json.loads(texto) if esquema else texto.strip()


def _objeto(**propiedades):
    return {"type": "object", "properties": propiedades, "required": list(propiedades), "additionalProperties": False}


_TEXTO = {"type": "string"}
_LISTA = {"type": "array", "items": {"type": "string"}}
_REGLAS = ("Transcribe nombres y números exactamente como aparecen. Si un dato no se lee con certeza, déjalo vacío "
           "y explícalo en 'avisos'. Nunca inventes ni completes datos.")

CEDULA = _objeto(nombre=_TEXTO, cedula=_TEXTO, expedida=_TEXTO, genero={"type": "string", "enum": ["F", "M", ""]}, avisos=_LISTA)
CERTIFICADO = _objeto(direccion=_TEXTO, descripcion=_TEXTO, linderos=_TEXTO, matricula=_TEXTO, oficina_registro=_TEXTO,
                      ficha_catastral=_TEXTO, tradicion=_TEXTO, titulares=_LISTA, alertas=_LISTA, avisos=_LISTA)


def leer_cedula(archivos: list[tuple[str, bytes]]) -> dict:
    sistema = (
        "Trabajas en una oficina de trámites notariales en Colombia. Recibes fotos o escaneos de una cédula de "
        "ciudadanía colombiana (frente, reverso o ambos). Extrae:\n"
        "- nombre: nombres y apellidos completos en MAYÚSCULAS, primero los nombres y después los apellidos.\n"
        "- cedula: el número, solo dígitos.\n"
        "- expedida: lugar de expedición (municipio y departamento) con mayúscula inicial y tildes, ej: 'Armenia Quindío'.\n"
        "- genero: 'F' o 'M' según el campo SEXO.\n" + _REGLAS
    )
    return _pedir(sistema, [_archivo(*a) for a in archivos] + [{"type": "text", "text": "Extrae los datos de esta cédula."}], CEDULA)


def leer_certificado(archivos: list[tuple[str, bytes]]) -> dict:
    sistema = (
        "Trabajas en una oficina de trámites notariales en Colombia. Recibes un certificado de tradición y libertad "
        "de un inmueble (Superintendencia de Notariado y Registro). Extrae:\n"
        "- direccion: dirección o nomenclatura del predio en MAYÚSCULAS, con conjunto, torre, apartamento y ciudad si aparecen.\n"
        "- descripcion: tipo de predio, área y coeficiente de copropiedad si aparecen, ej: 'Predio urbano con un área de 90 m²'.\n"
        "- linderos: copia literal de la cabida y linderos si están en el certificado; vacío si solo remite a una escritura.\n"
        "- matricula: número de matrícula inmobiliaria tal como aparece, ej: '382-30398'.\n"
        "- oficina_registro: ciudad del círculo registral con su departamento, ej: 'Sevilla Valle'.\n"
        "- ficha_catastral: la cédula o código catastral más reciente.\n"
        "- tradicion: cómo adquirió el dominio el propietario actual según la última anotación de adquisición, "
        "redactado así: 'por COMPRAVENTA que le hizo a NOMBRE DEL VENDEDOR, mediante escritura pública No. 101 de "
        "fecha 14 de febrero de 2024 de la Notaría Única de Caicedonia'.\n"
        "- titulares: propietarios actuales, con su número de identificación si aparece.\n"
        "- alertas: cada anotación VIGENTE (no cancelada) de hipoteca, embargo, afectación a vivienda familiar, "
        "patrimonio de familia, usufructo, condición resolutoria, demanda, prohibición de enajenar, falsa tradición u "
        "otra limitación o medida cautelar, con su número de anotación. Lista vacía si no hay.\n" + _REGLAS
    )
    return _pedir(sistema, [_archivo(*a) for a in archivos] + [{"type": "text", "text": "Extrae los datos de este certificado."}], CERTIFICADO)


def redactar(instruccion: str, ejemplos: list[str], datos: str, pedido: str) -> str:
    sistema = (
        "Eres el redactor de una oficina de trámites notariales en Colombia. Redactas partes de documentos imitando "
        "exactamente el estilo de los ejemplos de la oficina. Reglas:\n"
        "- Escribe solo el texto pedido: sin títulos, comillas ni explicaciones.\n"
        "- Escribe cada valor en pesos como [[$NUMERO]] (ej. [[$15000000]]) y cada fecha como [[fecha:AAAA-MM-DD]]; "
        "el sistema los pasa a letras.\n"
        "- Nombra a las partes exactamente como aparecen en los datos (ej. LA PROMITENTE COMPRADORA).\n"
        "- Si falta un dato necesario, escribe [FALTA: qué falta]. Nunca inventes datos."
    )
    texto = (f"Qué redactar: {instruccion}\n\nEjemplos de la oficina:\n"
             + "\n".join(f"<ejemplo>\n{e}\n</ejemplo>" for e in ejemplos)
             + f"\n\nDatos del documento:\n{datos}\n\nLo que se pactó, según el empleado:\n{pedido}")
    return _pedir(sistema, [{"type": "text", "text": texto}])
