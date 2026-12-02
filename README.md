# Central RSS V1

1. Crear un repositorio independiente, por ejemplo `central-rss`, y subir todos los archivos, incluida `.github/workflows/rss.yml`.
2. En Actions ejecutar **Actualizar Central RSS** manualmente. Verificar el estado en `public/status.json` y el XML generado. Si indica error, la fuente necesita diagnóstico; no hay garantía de acceso al sitio.
3. En Cloudflare Pages conectar el repositorio, rama main, framework None, sin comando de compilación, directorio de salida `public`.
4. La dirección del feed individual será `https://<proyecto>.pages.dev/feeds/el-diario-peronista.xml`; el general estará en `/feeds/general.xml`.
5. Probar el RSS en el importador del diario antes de activarlo. La actualización está programada cada 30 minutos (puede demorarse en GitHub Actions).

## Configuración
Editar `sources.json` para habilitar/deshabilitar fuentes, ajustar el límite diario (UTC) o añadir fuentes. El monitor es de consulta; no modifica el repositorio desde el navegador. V1 descubre feeds nativos y analiza enlaces HTML con metadatos de artículo. No ejecuta JavaScript ni elude bloqueos. Guarda el último contenido si falla la extracción. No utiliza IA ni claves API. Las fechas faltantes se sustituyen por la fecha de descubrimiento, no se atribuyen como fecha original. Se publican metadatos, extractos y enlaces al origen; comprobar los permisos de uso de las imágenes y el contenido antes de redistribuirlos.
