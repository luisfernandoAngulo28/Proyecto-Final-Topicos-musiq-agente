import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'

import { nuevoReto, terminarReto } from '../api/cliente.js'
import Caratula from '../components/Caratula.jsx'
import {
  IconoCheck,
  IconoCorazon,
  IconoEquis,
  IconoRayo,
  IconoSilencio,
  IconoSonido,
  IconoTrofeo,
} from '../components/Iconos.jsx'
import {
  cambiarSilencio,
  estaSilenciado,
  sonidoAcierto,
  sonidoError,
  sonidoFinal,
} from '../juego/sonidos.js'
import { useSesion } from '../sesion/SesionContext.jsx'

const VIDAS = 3

function Corazones({ vidas }) {
  return (
    <span className="reto-vidas" aria-label={`${vidas} de ${VIDAS} vidas`}>
      {Array.from({ length: VIDAS }, (_, i) => (
        <IconoCorazon key={i} tamano={22} lleno={i < vidas} />
      ))}
    </span>
  )
}

function Final({ aciertos, total, sinVidas, guardado, xp, alJugar }) {
  const { usuario } = useSesion()
  const perfecto = aciertos === total
  return (
    <section className="tarjeta reto-final pila" aria-live="polite">
      <span className="reto-final-icono">
        <IconoTrofeo tamano={44} />
      </span>
      <h1 className="titulo">
        {perfecto ? '¡Perfecto!' : sinVidas ? 'Te quedaste sin vidas' : '¡Reto completado!'}
      </h1>
      <p className="entrada">
        Acertaste <b>{aciertos}</b> de <b>{total}</b> canciones.
      </p>
      <div className="reto-final-datos">
        <div className="dato-juego">
          <IconoRayo tamano={22} />
          <strong>+{xp} XP</strong>
          <span className="nota">{guardado ? 'Sumado a tu cuenta' : 'Sin guardar'}</span>
        </div>
        <div className="dato-juego">
          <IconoCheck tamano={22} />
          <strong>{Math.round((aciertos / total) * 100)} %</strong>
          <span className="nota">de aciertos</span>
        </div>
      </div>
      {!usuario && (
        <p className="nota">
          <Link to="/ingreso">Ingresa</Link> para guardar tu XP, mantener tu racha y aparecer en la
          clasificación.
        </p>
      )}
      <div className="hilera reto-final-acciones">
        <button type="button" className="boton-principal" onClick={alJugar}>
          Jugar otra vez
        </button>
        <Link to="/progreso" className="boton">
          Ver mi progreso
        </Link>
      </div>
    </section>
  )
}

export default function Reto() {
  const [preguntas, setPreguntas] = useState(null)
  const [error, setError] = useState('')
  const [indice, setIndice] = useState(0)
  const [elegida, setElegida] = useState(null)
  const [comprobada, setComprobada] = useState(false)
  const [aciertos, setAciertos] = useState(0)
  const [vidas, setVidas] = useState(VIDAS)
  const [final, setFinal] = useState(null)
  const [silencio, setSilencio] = useState(estaSilenciado)
  // Evita guardar el mismo reto dos veces si se presiona Enter mientras se guarda.
  const terminando = useRef(false)

  const empezar = useCallback(() => {
    setPreguntas(null)
    setError('')
    setIndice(0)
    setElegida(null)
    setComprobada(false)
    setAciertos(0)
    setVidas(VIDAS)
    setFinal(null)
    terminando.current = false
    nuevoReto()
      .then((datos) => setPreguntas(datos.preguntas))
      .catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    empezar()
  }, [empezar])

  const pregunta = preguntas?.[indice]
  const acerto = comprobada && elegida === pregunta?.correcta

  function comprobar() {
    if (elegida === null || comprobada) return
    setComprobada(true)
    if (elegida === pregunta.correcta) {
      setAciertos((a) => a + 1)
      sonidoAcierto()
    } else {
      setVidas((v) => v - 1)
      sonidoError()
    }
  }

  async function terminar(totalAciertos, sinVidas) {
    if (terminando.current) return
    terminando.current = true
    const total = indice + 1
    sonidoFinal()
    try {
      const datos = await terminarReto(totalAciertos, total)
      setFinal({ aciertos: totalAciertos, total, sinVidas, ...datos })
    } catch {
      setFinal({
        aciertos: totalAciertos,
        total,
        sinVidas,
        xp: totalAciertos * 10,
        guardado: false,
      })
    }
  }

  function continuar() {
    if (vidas === 0) return terminar(aciertos, true)
    if (indice + 1 === preguntas.length) return terminar(aciertos, false)
    setIndice((i) => i + 1)
    setElegida(null)
    setComprobada(false)
  }

  // Teclado: 1 a 4 eligen, Enter comprueba o continúa.
  useEffect(() => {
    if (!pregunta || final) return undefined
    function alTeclear(evento) {
      if (evento.target.closest('input, textarea')) return
      const numero = Number(evento.key)
      if (!comprobada && numero >= 1 && numero <= pregunta.opciones.length) setElegida(numero - 1)
      if (evento.key === 'Enter') {
        evento.preventDefault()
        if (comprobada) continuar()
        else comprobar()
      }
    }
    window.addEventListener('keydown', alTeclear)
    return () => window.removeEventListener('keydown', alTeclear)
  })

  function alternarSilencio() {
    cambiarSilencio(!silencio)
    setSilencio(!silencio)
  }

  if (error) {
    return (
      <section className="tarjeta pila">
        <h1 className="titulo">No se pudo preparar el reto</h1>
        <p role="alert" className="error">
          {error}
        </p>
        <div>
          <button type="button" className="boton-principal" onClick={empezar}>
            Reintentar
          </button>
        </div>
      </section>
    )
  }

  if (final) return <Final {...final} alJugar={empezar} />

  if (!preguntas) {
    return (
      <section className="tarjeta pila" aria-busy="true">
        <div className="esqueleto esqueleto-barra" />
        <div className="esqueleto esqueleto-titulo" />
        <div className="reto-opciones">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="esqueleto esqueleto-opcion" />
          ))}
        </div>
      </section>
    )
  }

  const avance = ((indice + (comprobada ? 1 : 0)) / preguntas.length) * 100

  return (
    <div className="pila-grande reto">
      <div className="reto-cabecera">
        <Link to="/" className="boton-tema" aria-label="Salir del reto" title="Salir">
          <IconoEquis tamano={20} />
        </Link>
        <div
          className="reto-progreso"
          role="progressbar"
          aria-valuemin={0}
          aria-valuemax={preguntas.length}
          aria-valuenow={indice + (comprobada ? 1 : 0)}
          aria-label="Avance del reto"
        >
          <span style={{ width: `${avance}%` }} />
        </div>
        <Corazones vidas={vidas} />
        <button
          type="button"
          className="boton-tema"
          onClick={alternarSilencio}
          aria-label={silencio ? 'Activar sonido' : 'Silenciar'}
          title={silencio ? 'Activar sonido' : 'Silenciar'}
        >
          {silencio ? <IconoSilencio tamano={20} /> : <IconoSonido tamano={20} />}
        </button>
      </div>

      <section className="pila" aria-labelledby="pregunta-reto">
        <span className="ceja">
          Pregunta {indice + 1} de {preguntas.length}
        </span>
        <h1 id="pregunta-reto" className="titulo reto-pregunta">
          ¿Qué canción es?
        </h1>
        <blockquote className="reto-fragmento">«{pregunta.fragmento}»</blockquote>

        <div className="reto-opciones" role="radiogroup" aria-label="Opciones">
          {pregunta.opciones.map((opcion, i) => {
            const estado = !comprobada
              ? elegida === i
                ? 'elegida'
                : ''
              : i === pregunta.correcta
                ? 'correcta'
                : elegida === i
                  ? 'incorrecta'
                  : 'apagada'
            return (
              <button
                key={`${opcion.titulo}-${opcion.artista}`}
                type="button"
                role="radio"
                aria-checked={elegida === i}
                className={`reto-opcion ${estado}`}
                onClick={() => !comprobada && setElegida(i)}
                disabled={comprobada}
              >
                <span className="reto-opcion-tecla">{i + 1}</span>
                <Caratula titulo={opcion.titulo} artista={opcion.artista} tamano="mini" />
                <span className="reto-opcion-texto">
                  <strong>{opcion.titulo}</strong>
                  <span>{opcion.artista}</span>
                </span>
              </button>
            )
          })}
        </div>
      </section>

      <footer
        className={`reto-pie ${comprobada ? (acerto ? 'reto-pie-bien' : 'reto-pie-mal') : ''}`}
        aria-live="polite"
      >
        <div className="reto-pie-contenido">
          <div className="reto-pie-mensaje">
            {comprobada && acerto && (
              <>
                <span className="reto-pie-icono">
                  <IconoCheck tamano={26} />
                </span>
                <div>
                  <strong>¡Correcto!</strong>
                  <span>+10 XP</span>
                </div>
              </>
            )}
            {comprobada && !acerto && (
              <>
                <span className="reto-pie-icono">
                  <IconoEquis tamano={26} />
                </span>
                <div>
                  <strong>Era «{pregunta.opciones[pregunta.correcta].titulo}»</strong>
                  <span>{pregunta.opciones[pregunta.correcta].artista}</span>
                </div>
              </>
            )}
            {!comprobada && (
              <span className="nota">Elige una opción (teclas 1 a 4) y comprueba con Enter.</span>
            )}
          </div>
          {comprobada ? (
            <button type="button" className="boton-principal" onClick={continuar} autoFocus>
              Continuar
            </button>
          ) : (
            <button
              type="button"
              className="boton-principal"
              onClick={comprobar}
              disabled={elegida === null}
            >
              Comprobar
            </button>
          )}
        </div>
      </footer>
    </div>
  )
}
