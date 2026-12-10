# Servidocumentos — contexto del proyecto

App para la oficina **Servidocumentos & Asesorías** (trámites notariales, legales y de propiedades en Caicedonia, Valle, Colombia).
Llena las plantillas Word de la oficina desde un formulario. Claude lee cédulas y certificados de tradición y redacta cláusulas.
La oficina tiene 5 empleados en 5 PC de una red local y hace unos 100 documentos al mes. El usuario (desarrollador) habla en español
y le pasa las preguntas a la dueña de la oficina por WhatsApp.

## Estado al 2026-12-10

- **4 de 22 trámites funcionan**: arrendamiento de vivienda, promesa de compraventa de inmueble, poder de venta y poder de compra de inmueble.
- **No está en uso todavía.** La clave de la API **no está configurada** (`setx ANTHROPIC_API_KEY` pendiente), así que la lectura con IA nunca
  se ha probado con documentos reales; solo con respuestas simuladas en `pruebas.py`.
- Commits: `2137e71` (versión inicial) y `62cb8e7` (del usuario). **Sin commit**: el rediseño de la pantalla (`estilo.css`, `.streamlit/`, `assets/`),
  la ventana para subir ejemplos y otros cambios. No hacer commit ni push sin que el usuario lo pida.
- Documento de estado para la oficina: https://claude.ai/artifact/ELrRyTJ7VwPzcfZjdEfECY (situación, qué falta, tabla de los 22 trámites).

## Cómo correr

```
iniciar.bat                                   # instala la primera vez y abre http://localhost:8501 (red: http://<IP>:8501)
.venv\Scripts\python pruebas.py               # todas las pruebas: deben terminar en "Todas las pruebas pasaron."
```
Python 3.14, venv en `.venv`. Dependencias fijas en `requirements.txt`: streamlit 1.66.1, docxtpl 0.20.2, python-docx 1.2.0,
anthropic 2.3.0 (usa **httpx2**, no httpx), pillow 13.

## Archivos

```
app.py            pantalla Streamlit: barra lateral (trámites, avance, limpiar, subir ejemplos), pasos en pestañas, revisión y descarga
documentos.py     lógica pura: números/fechas en letras, concordancia de género/número, contexto y render del Word, guardar ejemplos
ia.py             llamadas a Claude: leer_cedula, leer_certificado, redactar (salida JSON estructurada)
pruebas.py        asserts + AppTest de Streamlit + IA simulada con httpx2.MockTransport. Datos ficticios únicamente
tramites/<id>/    plantilla.docx (docxtpl) + tramite.json (qué datos pide). Agregar un trámite = agregar una carpeta
estilo.css        estilos extra; colores y fuente base en .streamlit/config.toml
assets/           logo.png (recortado del banner de la oficina) e icono.png (favicon)
iniciar.bat       arranque para la oficina; README.md = instrucciones para la oficina
generados/        cada Word generado + su .json de datos      (git-ignorado: datos de clientes)
ejemplos_recibidos/  ejemplos que sube la oficina desde la app (git-ignorado: datos de clientes)
```

## tramite.json

- `papeles`: `{id, titulo, rol: [m, f, m plural, f plural], min, max, pide?: ["domicilio"|"estado_civil"], firma?: "ACEPTO EL PODER" | false, ayuda?}`.
  `firma: false` = se menciona pero no firma (cónyuge en el poder de compra).
- `inmuebles?`: `{min, max, campos: [direccion, descripcion, linderos, matricula, oficina_registro, ficha_catastral, tradicion]}`.
- `campos`: `{id, etiqueta, tipo, opcional?, defecto?, ayuda?, si?: {otro_campo: valor}}` con tipos
  `texto | texto_largo | opcion (lista o dict valor→etiqueta) | si_no | fecha | dinero | redaccion | lista`.
  `dinero` acepta `defecto_porcentaje: {campo, porcentaje}` (cláusula penal = 10 % del precio si se deja en 0).
  `redaccion` lleva `instruccion` y `ejemplos` (few-shot para Claude). `lista` lleva `item`, `max` y `campos` (filas, ej. cancelaciones).

## Plantillas (docxtpl, Jinja dentro del Word)

- Cada papel es un objeto `Concordancia` (`documentos.py`): `{{ x.EL }}` LA ARRENDADORA, `{{ x.DEL }}`, `{{ x.ROL }}`, `{{ x.ART }}`/`{{ x.art }}`,
  sufijos `identificad{{ x.o }}`, `portador{{ x.a }}`, `{{ x.s }}`, `{{ x.es }}`, `se obliga{{ x.n }}`, `{{ x.sr }}`/`{{ x.al_sr }}`,
  `{{ x.g('éste','ésta','éstos','éstas') }}`, `{{ x.num('confiero','conferimos') }}`, `x.personas`, `x.sin_pareja`, `x.estado_pareja`.
- Cada persona: `nombre, cedula (con puntos), expedida, domicilio, estado_civil (texto), sin_pareja, FIRMA, sep (", " / " y " / "")` + los mismos sufijos.
- Globales: `firmantes`, `partes`, `inmuebles`, `inmueble` (el primero), `inm` (concordancia de inmuebles), cada campo por su id.
  `fecha` → `.larga` (VEINTIOCHO (28) DE MARZO DE 2026), `.a_los` (a los veintiocho (28) días del mes de marzo de 2026), `.iso`.
  `dinero` → texto completo "UN MILLÓN … PESOS MCT. ($1.300.000)".
- Claude escribe montos y fechas como `[[$15000000]]` y `[[fecha:2026-10-15]]`; `documentos.marcadores` los pasa a letras (los números en letras nunca los hace el modelo).
- `[FALTA: …]` y `[COMPLETAR: …]` en el texto generado se muestran como avisos (`documentos.pendientes`).
- Render siempre con `autoescape=True`.
- **Trampa de formato:** un `{% for %}` debe abrir y cerrar en runs con el mismo formato. Si abre dentro de un nombre en negrita y cierra
  en texto normal, el segundo nombre sale sin negrita. Por eso los ciclos abren en el texto anterior o en un run nuevo sin negrita.

## Herramientas fuera del repo (contienen datos de clientes: NUNCA copiarlas al repo)

`C:\Users\default.LAPTOP-L62R5AK4\Desktop\Servidocumentos\` (carpeta padre del repo):
- `Documentos ejemplo\` y los .doc/.docx sueltos: los 10 ejemplos reales que mandó la oficina.
- `herramientas\construir_plantillas.py`: regenera las 4 plantillas a partir de las copias .docx en `herramientas\ej\`
  (reemplazos de texto que conservan el formato de Word; cada reemplazo afirma cuántas veces encontró el texto).
- `herramientas\comparar_con_originales.py`: llena cada plantilla con los datos del ejemplo original y muestra las diferencias palabra por palabra.
  Tras cualquier cambio de plantilla, las únicas diferencias deben ser las correcciones intencionales (tildes, "expedida en", "identificado", etc.).
- `herramientas\ej2\`: los 6 ejemplos de la segunda tanda (casado, lote, cancelación de afectación/patrimonio, promesas Bancolombia y Banco Agrario).
- Para leer .doc viejos: Word por COM desde PowerShell, con macros desactivadas (`AutomationSecurity = 3`) y **copiando antes a un nombre corto**
  (Word falla con rutas de más de 255 caracteres). Los .doc antiguos traen `w:smartTag` que python-docx no ve: hay que desenvolverlos.

## Pantalla (app.py)

- Marca: carbón `#201E1F`, rojo `#EC3237` (solo decoración), botones `#C8282E` (contraste AA con texto blanco), fuente Barlow.
- Lo que llena la IA se guarda en `st.session_state["_pendiente"]` y se aplica al inicio de la siguiente ejecución (Streamlit no deja cambiar un campo ya dibujado).
- Pestañas con `key=<tid>.paso` y etiquetas fijas; los botones "Continuar" cambian de pestaña escribiendo esa clave.
- `recoger()` devuelve `(datos, errores)` con errores `(paso, mensaje)`; alimenta la lista de faltantes y el "Avance" de la barra lateral.
- Las tarjetas son `st.container(key="tarjeta-…")` para que `estilo.css` las alcance (`[class*="st-key-tarjeta"]`).
- Ventana `subir_ejemplos` (st.dialog) → `documentos.guardar_ejemplos` en `ejemplos_recibidos/<trámite>/<fecha hora>/` + `nota.txt`.
- El cuadro de subir archivos sale en inglés ("Upload"): Streamlit no lo traduce. Límite 20 MB (`server.maxUploadSize`).
- Revisión visual: Playwright instalado solo en la carpeta temporal, manejando el Edge del PC (`channel="msedge"`); las pruebas de pantalla usan AppTest.

## IA (ia.py)

Modelo `claude-opus-5-5`, `client.beta.messages.create` con `betas=["server-side-fallback-2026-07-01"]` y `fallbacks="default"`,
`output_config={"effort": "medium", "format": json_schema}`. Imágenes con `exif_transpose` y reducidas a 1568 px; PDF como bloque `document`.
Errores de la API → `ErrorIA` con mensaje en español. Sin `ANTHROPIC_API_KEY` la app funciona a mano. Costo estimado: US$5–20 al mes.

## Reglas de la oficina ya confirmadas e implementadas

- Promesa:
  - **Gastos "de ley"** (opción por defecto, con el texto de la oficina): retención en la fuente = vendedor; notariales 50/50; registro y beneficencia = comprador. Es negociable: hay opciones "todo a cargo de quien compra" y "otro".
  - **Cláusula penal:** 10 % del precio por defecto.
  - **Con crédito hipotecario:** sin cláusula penal; la escritura se firma cuando el banco lo indique; la entrega es el día de la escritura; se agregan los parágrafos del banco; el estudio de títulos es opcional.
- Arriendo: pago del canon máximo 5 días después; depósito opcional.
- Poderes:
  - Siempre llevan estado civil, Ley 2010/2019 art. 61 (precio real) y REDAM.
  - El paz y salvo de administración solo va si es propiedad horizontal.
  - **Afectación a vivienda familiar en el poder de venta:** si el inmueble está afectado, se cancela con escritura previa y firman ambos cónyuges.
  - **Poder de compra:**
    - soltero → "no procede afectar";
    - casado que compra solo → datos del cónyuge y "es nuestro deseo AFECTAR";
    - pareja que compra junta → "somos de estado civil … entre sí";
    - lote → "no procede".

## Pendiente (en orden)

1. **Clave de la API + prueba con 5 cédulas y 5 certificados reales**; medir y ajustar los prompts de `ia.py`.
2. **Revisión del abogado.**
   - Citas desactualizadas en los modelos de la oficina, que no se tocaron:
     - art. 488 del Código de Procedimiento Civil (hoy Código General del Proceso, art. 422);
     - "título valor";
     - el IPC "no inferior" en el arriendo.
   - Textos redactados al construir la app:
     - párrafo de cancelación de limitaciones;
     - pareja que compra junta;
     - lote para una sola persona.
   - Corrección "si LA ARRENDADORA recibiere el pago".
3. **Preguntas a la oficina sin respuesta:**
   - arriendo con dos arrendadores o arrendatarios (hoy máximo 1 por papel);
   - 5 vs 15 días de mora en el arriendo;
   - pareja casada que NO quiere afectar;
   - ¿todos los bancos piden estudio de títulos?;
   - venta de derecho de cuota y de nuda propiedad;
   - tamaño de hoja (carta/oficio/A4);
   - promesas reales en cuotas para los ejemplos de Claude.
4. **Puesta en marcha:**
   - PC servidor con IP fija;
   - puerto 8501 en el firewall;
   - copias de seguridad de `generados/`;
   - ¿contraseña? (hoy cualquiera en la red entra);
   - autorización de datos para clientes (Ley 1581 de 2012);
   - confirmar que el repo `jmarinrz/Servidocumentos` es privado;
   - piloto de 1–2 semanas.
5. **Los 18 trámites restantes**, con ejemplos que la oficina sube desde la app (`ejemplos_recibidos/`).
   - **Con plantilla** (vehículos, establecimientos, locales, rurales, licencias, salida del país de menores, CDT, tránsito, referencias, cartas laborales):
     carpeta nueva en `tramites/`.
   - **Redacción libre** (cartas, derechos de petición, servicios públicos, alcaldías, juzgados): necesitan una pantalla nueva donde se describa el caso y Claude redacte.
   - **Complejos** (sucesiones, custodia): borrador + revisión del abogado.
6. **Idea no pedida aún:** llenar las cancelaciones del poder de venta con las anotaciones que Claude ya detecta en el certificado.

## Forma de trabajo con el usuario

Respuestas en español y cortas. Cambios mínimos que resuelvan todo, con su prueba. Las preguntas para la oficina se entregan listas para pegar en WhatsApp.
Nunca meter datos reales de clientes en el repo, en los ejemplos de `tramite.json` ni en las pruebas.
