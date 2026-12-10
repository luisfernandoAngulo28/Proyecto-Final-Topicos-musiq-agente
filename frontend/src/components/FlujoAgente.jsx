// Diagrama del flujo del agente: muestra en qué etapa va el mensaje del usuario.
// Se arma con los mismos pasos del registro, en vivo mientras el agente trabaja y al terminar.

const RAMAS = [
  { id: 'identificar', texto: 'Identificar canción' },
  { id: 'catalogo', texto: 'Catálogo' },
  { id: 'aclaracion', texto: 'Pedir aclaración' },
  { id: 'fuera_de_alcance', texto: 'Fuera de alcance' },
]

const EXPLICACIONES = {
  mensaje: 'Tu mensaje llegó al agente.',
  validacion: 'Se revisa que el mensaje no esté vacío ni pase de 1000 caracteres.',
  router: 'El router lee tu mensaje y elige qué camino tomar.',
  aclaracion: 'El router no está seguro (menos de 60 % de confianza): no adivina, te pregunta.',
  fuera_de_alcance:
    'El pedido no es sobre canciones: responde con un mensaje fijo, sin usar herramientas.',
  especialista: 'El especialista razona: decide si llama a una herramienta o ya puede responder.',
  herramienta: 'Se ejecuta la herramienta y el especialista observa su resultado real.',
  respuesta: 'Se arma la respuesta y queda guardada en el registro.',
}

function porcentaje(valor) {
  return `${Math.round(valor * 100)} %`
}

// Estado de cada etapa: hecho, activo, saltado o pendiente.
export function estadoDelFlujo(pasos, terminado, accionFinal) {
  const router = pasos.find((p) => p.tipo === 'router')
  const aclaracion = pasos.some((p) => p.tipo === 'aclaracion')
  const rama = router ? (aclaracion ? 'aclaracion' : router.ruta) : null
  const conEspecialista = rama === 'identificar' || rama === 'catalogo'
  const herramientas = pasos.filter((p) => p.tipo === 'herramienta')
  const ultimo = pasos.at(-1)
  const ejecutando = ultimo?.tipo === 'decision' && ultimo.accion === 'herramienta'
  const redactando =
    (ultimo?.tipo === 'decision' && ultimo.accion !== 'herramienta') ||
    ultimo?.tipo === 'limite' ||
    (rama && !conEspecialista)

  const etapas = {
    mensaje: 'hecho',
    validacion: 'hecho',
    router: router ? 'hecho' : terminado ? 'saltado' : 'activo',
    rama: rama ? 'hecho' : 'pendiente',
    especialista: 'pendiente',
    herramienta: 'pendiente',
    respuesta: terminado ? (accionFinal === 'error' ? 'error' : 'hecho') : 'pendiente',
  }

  if (rama && !conEspecialista) {
    etapas.especialista = 'saltado'
    etapas.herramienta = 'saltado'
  } else if (conEspecialista) {
    if (terminado) {
      etapas.especialista = 'hecho'
      etapas.herramienta = herramientas.length > 0 ? 'hecho' : 'saltado'
    } else if (ejecutando) {
      etapas.especialista = 'hecho'
      etapas.herramienta = 'activo'
    } else {
      etapas.especialista = redactando ? 'hecho' : 'activo'
      etapas.herramienta = herramientas.length > 0 ? 'hecho' : 'pendiente'
    }
  }
  if (!terminado && redactando) etapas.respuesta = 'activo'

  const activa = Object.keys(etapas).find((k) => etapas[k] === 'activo')
  return { etapas, router, rama, herramientas, activa }
}

function Etapa({ estado, titulo, detalle, children }) {
  return (
    <li className={`flujo-etapa flujo-${estado}`} aria-current={estado === 'activo' ? 'step' : undefined}>
      <span className="flujo-caja">
        <strong>{titulo}</strong>
        {detalle && <span className="flujo-detalle">{detalle}</span>}
        {children}
      </span>
    </li>
  )
}

export default function FlujoAgente({ pasos, terminado = false, accionFinal }) {
  const { etapas, router, rama, herramientas, activa } = estadoDelFlujo(
    pasos,
    terminado,
    accionFinal,
  )

  let explicacion
  if (terminado) {
    explicacion =
      accionFinal === 'error'
        ? 'El pedido terminó con un error; el registro guarda en qué etapa.'
        : `Listo: el resaltado verde muestra el camino que siguió tu mensaje.${
            rama === 'fuera_de_alcance' || rama === 'aclaracion' ? ` ${EXPLICACIONES[rama]}` : ''
          }`
  } else if (activa === 'respuesta' && rama === 'aclaracion') {
    explicacion = EXPLICACIONES.aclaracion
  } else if (activa === 'respuesta' && rama === 'fuera_de_alcance') {
    explicacion = EXPLICACIONES.fuera_de_alcance
  } else {
    explicacion = EXPLICACIONES[activa] ?? EXPLICACIONES.router
  }

  const nombresHerramientas = [...new Set(herramientas.map((h) => h.nombre))]
  const ultimaDecision = pasos.findLast((p) => p.tipo === 'decision')
  const herramientaEnCurso =
    etapas.herramienta === 'activo' ? ultimaDecision?.herramienta : null

  return (
    <figure className="flujo-agente">
      <ol className="flujo-lista" aria-label="Recorrido de tu mensaje: entrada y router">
        <Etapa estado={etapas.mensaje} titulo="Tu mensaje" />
        <Etapa estado={etapas.validacion} titulo="Validación" detalle="límites" />
        <Etapa
          estado={etapas.router}
          titulo="Router"
          detalle={router ? `confianza ${porcentaje(router.confianza)}` : 'elige el camino'}
        />
        <Etapa estado={etapas.rama} titulo="Camino">
          <span className="flujo-ramas">
            {RAMAS.map((r) => (
              <span
                key={r.id}
                className={`flujo-rama ${rama === r.id ? 'flujo-rama-elegida' : ''} ${
                  rama && rama !== r.id ? 'flujo-rama-descartada' : ''
                }`}
              >
                {r.texto}
              </span>
            ))}
          </span>
        </Etapa>
      </ol>
      <ol className="flujo-lista flujo-segunda" aria-label="Qué hace el agente después de elegir el camino">
        <Etapa estado={etapas.especialista} titulo="Especialista" detalle="razona (ReAct)" />
        <Etapa
          estado={etapas.herramienta}
          titulo="Herramienta"
          detalle={
            herramientaEnCurso ??
            (nombresHerramientas.length > 0
              ? `${nombresHerramientas.join(', ')} ×${herramientas.length}`
              : 'actúa y observa')
          }
        />
        <Etapa estado={etapas.respuesta} titulo="Respuesta" detalle="y registro" />
      </ol>
      {herramientas.length > 0 && etapas.especialista !== 'saltado' && (
        <p className="flujo-bucle">
          ↻ Ciclo ReAct: razonó, usó una herramienta y volvió a razonar con su resultado
          {herramientas.length > 1 ? ` (${herramientas.length} veces)` : ''}.
        </p>
      )}
      <figcaption className="flujo-explicacion" aria-live="polite">
        {explicacion}
      </figcaption>
    </figure>
  )
}
