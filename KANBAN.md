# Tablero de Gauchada

Cada ticket es una rebanada completa: al cerrarlo hay algo nuevo que se ve andando en la pantalla.
Para mover un ticket, se mueve su línea a otra columna. Diseño: `docs/2026-12-18-ayudante-diseno.md`.

## Hecho

- T00 Prueba corta: la sesión local de Claude entiende una captura y contesta en unos 4 segundos

## En revisión

_(vacío)_

## En curso

- [T01](tickets/T01-esqueleto-boton-pedido-respuesta.md) Esqueleto: botón, pedido escrito y respuesta escrita

## Listo para arrancar

_(vacío)_

## Por hacer

### Etapa 1 · Marcar y explicar

- [T02](tickets/T02-activacion-estados-minuto.md) Activación: estados visibles, minuto y apagado · espera a T01
- [T03](tickets/T03-hablarle-voz-a-texto.md) Hablarle: el pedido por voz · espera a T02
- [T04](tickets/T04-primera-marca.md) Primera marca sobre la pantalla · espera a T01
- [T05](tickets/T05-marcas-completas.md) Marcas completas: flecha, etiqueta y pasos numerados · espera a T04
- [T06](tickets/T06-marca-exacta-por-elementos.md) Marca exacta sobre botones y campos de Windows · espera a T04
- [T07](tickets/T07-acompanar-paso-a-paso.md) Acompañar: seguir solo hasta terminar · espera a T02, T05, T06
- [T08](tickets/T08-si-duda-pregunta.md) Si duda, pregunta · espera a T03

### Etapa 2 · Abrir y buscar

- [T09](tickets/T09-abrir-programas.md) Abrir programas y pasar de uno a otro · espera a T02
- [T10](tickets/T10-buscar-en-internet.md) Buscar en internet · espera a T09
- [T11](tickets/T11-freno-para-mouse-boton.md) Freno: "pará", el mouse o el botón · seguridad · espera a T02, T09

### Etapa 3 · Clic y escritura

- [T12](tickets/T12-clic-con-cursor-propio.md) Hacer clic, con un cursor propio lento y visible · espera a T06, T11
- [T13](tickets/T13-escribir-desplazarse-atajos.md) Escribir, desplazarse y usar atajos · espera a T12
- [T14](tickets/T14-contrasenas-fuera-de-limites.md) Contraseñas fuera de límites · seguridad · espera a T06, T13
- [T15](tickets/T15-confirmacion-si-no.md) Confirmación con Sí y No antes de enviar, llamar o borrar · seguridad · espera a T12
- [T16](tickets/T16-banco-y-pagos-solo-guia.md) Banco y pagos: solo explica y marca · seguridad · espera a T12
- [T17](tickets/T17-enganos-y-ordenes-en-pantalla.md) Engaños y órdenes escritas en la pantalla · seguridad · espera a T08

### Etapa 4 · Tareas largas

- [T18](tickets/T18-tarea-de-varios-pasos.md) Tarea de varios pasos hecha por el asistente · espera a T07, T13, T15
- [T19](tickets/T19-corregir-en-el-medio.md) Corregirlo mientras trabaja · espera a T03, T18

### Etapa 5 · Familiar y pasaje a la máquina de papá

- [T20](tickets/T20-panel-del-familiar.md) Panel del familiar: cuenta, notas y contacto · espera a T01
- [T21](tickets/T21-historial.md) Historial de pedidos y acciones · espera a T20
- [T22](tickets/T22-sin-cupo-o-sin-conexion.md) Sin cupo o sin conexión · espera a T01
- [T23](tickets/T23-revision-independiente-de-seguridad.md) Revisión independiente de seguridad · seguridad · espera a T11, T14, T15, T16, T17
- [T24](tickets/T24-pasaje-a-la-maquina-de-papa.md) Pasaje a la máquina de papá · espera a T20, T22, T23

## Más adelante

- Voz hablada: El asistente dice los mensajes en voz alta, con la voz en español de Windows.
- Motor por clave de API: Alternativa a la sesión local, para cuando se acabe el cupo o si se publica.
- Mac: Versión para Mac.
- Otros públicos: Personas con baja visión o dificultad motriz.
