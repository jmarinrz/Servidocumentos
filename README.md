# Servidocumentos

Llena las plantillas de la oficina (arrendamientos, promesas, poderes) a partir de un formulario.
Claude lee las cédulas y los certificados de tradición y redacta las cláusulas que cambian de un caso a otro.
**Todo documento es un borrador: revíselo completo antes de imprimir.**

## Abrir la app

1. En el PC que hace de servidor, doble clic en `iniciar.bat`. La primera vez instala lo necesario (requiere [Python](https://www.python.org/downloads/) 3.12 o superior, marcando "Add python.exe to PATH" al instalarlo).
2. Se abre el navegador en `http://localhost:8501`.
3. Desde los otros equipos de la red: `http://IP-DEL-SERVIDOR:8501` (la IP se ve con `ipconfig` en el servidor). Si no abre, permita el puerto en el firewall una sola vez, en una consola de administrador:

   ```
   netsh advfirewall firewall add rule name="Servidocumentos" dir=in action=allow protocol=TCP localport=8501
   ```

El servidor debe estar prendido y con `iniciar.bat` abierto mientras se use la app.

## Clave de Claude

Sin clave la app funciona igual, llenando los datos a mano. Para activar la IA, en el servidor abra una consola y ejecute (con la clave de console.anthropic.com):

```
setx ANTHROPIC_API_KEY "sk-ant-..."
```

Cierre y vuelva a abrir `iniciar.bat`. Nunca ponga la clave en un archivo del proyecto. En la consola de Anthropic conviene poner un límite de gasto mensual.

## Documentos generados

Cada documento queda en la carpeta `generados/` (Word + los datos usados). Esa carpeta tiene datos de clientes: no se sube a GitHub.

Los ejemplos que la oficina sube con el botón **Subir documentos de ejemplo** (barra lateral) quedan en `ejemplos_recibidos/<trámite>/<fecha>/`, con su nota. Sirven para armar los trámites que faltan; tampoco se suben a GitHub.

## Cambiar una plantilla

Abra `tramites/<trámite>/plantilla.docx` en Word. El texto fijo se puede cambiar libremente. Lo que está entre `{{ }}` o `{% %}` lo llena la app: no lo borre ni le cambie letras.

| En la plantilla | Sale |
|---|---|
| `{{ arrendador.EL }}` | EL ARRENDADOR / LA ARRENDADORA |
| `{{ arrendador.DEL }}` | DEL ARRENDADOR / DE LA ARRENDADORA |
| `identificad{{ p.o }}` | identificado / identificada |
| `portador{{ p.a }}` | portador / portadora |
| `{{ p.sr }}` / `{{ p.al_sr }}` | el señor / la señora — al señor / a la señora |
| `se obliga{{ vendedor.n }}` | se obliga / se obligan (cuando son varias personas) |
| `{{ poderdante.num('confiero', 'conferimos') }}` | confiero / conferimos |
| `{{ canon }}` | UN MILLÓN TRESCIENTOS MIL PESOS MCT. ($1.300.000) |
| `{{ fecha_firma.larga }}` | VEINTIOCHO (28) DE MARZO DE 2026 |
| `{{ fecha_firma.a_los }}` | a los veintiocho (28) días del mes de marzo de 2026 |

Los datos que pide cada trámite están en `tramites/<trámite>/tramite.json`. Para agregar un trámite: una carpeta nueva con su `plantilla.docx` y su `tramite.json`, copiando uno existente.

## Pruebas

```
.venv\Scripts\python pruebas.py
```
