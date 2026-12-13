# OCR Invoice Import para Odoo 17 Community

Módulo para extraer datos de facturas de proveedor adjuntas a un borrador de Odoo, revisarlos en un asistente y guardar reglas contables reutilizables después de la confirmación del operador.

## Funciones

- OCR local de PDF e imágenes con Tesseract.
- Extracción y estructuración de los datos con la API de OpenAI.
- Asistente para revisar proveedor, fechas, comprobante, conceptos, productos, cuentas e impuestos.
- Comparación del total calculado en Odoo con el total leído del documento; diferencia menor a una unidad monetaria se ajusta mediante una línea con impuesto de compra 0% si existe en la compañía.
- Detección acotada de duplicados por proveedor, número, fecha e importe, incluyendo borradores.
- Reglas contables por empresa/proveedor/concepto. Se aprenden al confirmar la revisión.
- El OCR requiere que el proveedor exista. No crea contactos ni productos automáticamente; los productos se pueden seleccionar durante la revisión.
- Límites de procesamiento: 15 MiB por archivo, 25 MiB por ejecución, hasta 5 adjuntos, 10 páginas por PDF, 10 cuadros por imagen multipágina y 30 megapíxeles por cuadro. También se aplican límites de tiempo a la conversión y al OCR.
- Multiempresa: reglas y revisiones limitadas a las compañías habilitadas para el usuario.

## Compatibilidad

- Odoo 17 Community.
- Requiere `account`, `mail`, `base_setup` y `l10n_latam_invoice_document` (localización de documentos LATAM).
- El código de extracción está orientado a comprobantes en español/Argentina; los tipos fiscales, tasas y categorías disponibles dependen de la localización instalada y deben comprobarse en una base de prueba.

## Dependencias del sistema

Dependencias Python:

```text
packaging
openai
```

El módulo también necesita `pytesseract` y `pdf2image` en el entorno Python de Odoo, más **Pillow**, **Tesseract OCR** y **Poppler** (incluido `pdftoppm`). Instala Pillow mediante el administrador de paquetes de la distribución, con sus actualizaciones de seguridad; no lo fuerces desde PyPI en Odoo 17 con Python 3.10. Pillow 13 requiere Python 3.11 o posterior.

## Instalación

1. Instalar Tesseract y Poppler mediante el sistema operativo. Instalar Pillow con el paquete del sistema compatible con la versión de Python que usa Odoo y aplicar sus actualizaciones de seguridad.
2. Instalar las dependencias enumeradas en `requirements.txt` en el entorno Python de Odoo.
3. Instalar `pytesseract` y `pdf2image` en ese mismo entorno sin resolver de nuevo sus dependencias, para que no reemplacen Pillow administrado por el sistema: `pip install --no-deps "pytesseract>=0.3.10,<0.4" "pdf2image>=1.17,<2"`.
4. Copiar la carpeta `ocr_invoice_import` a una ruta de addons.
5. Reiniciar Odoo y actualizar la lista de aplicaciones.
6. Instalar **OCR Invoice Import**.
7. En Ajustes del sistema, establecer el parámetro `OPENAI_API_KEY` con una clave válida. Nunca incluir una clave en este repositorio, el ZIP ni capturas de pantalla.
8. En Contabilidad → Configuración → OCR, elegir el modelo de OpenAI.
9. Adjuntar una factura a un borrador de factura de proveedor y usar **Escanear OCR**. Revisar cada dato en el asistente antes de confirmar.

## Privacidad y seguridad

- El texto extraído de la factura se envía al proveedor de IA configurado (OpenAI) para su interpretación. No usar con documentos que no se deban transmitir a ese servicio.
- La clave se obtiene de Parámetros del sistema (`OPENAI_API_KEY`) o, como alternativa, de una variable de entorno del proceso Odoo. No se incluyen credenciales en el módulo.
- El módulo no habilita procesamiento de correo entrante ni busca/procesa mensajes automáticamente. El operador adjunta y ejecuta el OCR manualmente.
- Un proveedor no reconocido se rechaza para evitar altas automáticas de contactos. Los productos desconocidos quedan para selección manual.
- El resultado es una propuesta de carga, no una validación fiscal. El operador debe comprobar CUIT, destinatario, tipo y número de comprobante, impuestos, cuentas y totales, y confirmar la factura con el flujo contable habitual.
- El ZIP público fue revisado para excluir claves, contraseñas, configuración privada, datos de facturas, logs temporales y reglas del plan contable de una empresa concreta. Esta revisión de publicación no reemplaza una auditoría de hardening del servidor Odoo.

## Licencia

AGPL-3.0-or-later. Ver `LICENSE` y `NOTICE`.


