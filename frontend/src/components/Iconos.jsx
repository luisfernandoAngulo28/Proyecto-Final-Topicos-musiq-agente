// Íconos en línea: heredan el color del texto y no necesitan otra librería.

// En rem, para que crezcan junto con el texto en las pantallas grandes.
const tamanoEnRem = (px) => ({ width: `${px / 16}rem`, height: `${px / 16}rem` })

function Icono({ tamano = 18, grosor = 2, children }) {
  return (
    <svg
      style={tamanoEnRem(tamano)}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={grosor}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  )
}

const ARCOS_DEL_LOGO = (
  <>
    <path stroke="url(#logo-arco-frio)" d="M8.81 44.67A26.61 26.61 0 0 1 49.25 11.58" />
    <path stroke="url(#logo-arco-calido)" d="M56.34 21.07A26.65 26.65 0 0 1 16.26 53.53" />
  </>
)

// El mismo dibujo está en public/icono.svg, para la pestaña del navegador.
export function Logo() {
  return (
    <svg className="logo" viewBox="0 0 64 64" aria-hidden="true">
      <defs>
        <linearGradient
          id="logo-arco-frio"
          gradientUnits="userSpaceOnUse"
          x1="10.41"
          y1="12.56"
          x2="32"
          y2="32"
        >
          <stop offset="0" stopColor="#45fbfe" />
          <stop offset="0.146" stopColor="#09f4fe" />
          <stop offset="0.271" stopColor="#01cafe" />
          <stop offset="0.521" stopColor="#087cfd" />
          <stop offset="0.646" stopColor="#115dfd" />
          <stop offset="0.813" stopColor="#3235fc" />
          <stop offset="1" stopColor="#451ff9" />
        </linearGradient>
        <linearGradient
          id="logo-arco-calido"
          gradientUnits="userSpaceOnUse"
          x1="31.59"
          y1="31.7"
          x2="55.5"
          y2="49.08"
        >
          <stop offset="0" stopColor="#222ef7" />
          <stop offset="0.354" stopColor="#4e1afa" />
          <stop offset="0.688" stopColor="#9e25fb" />
          <stop offset="0.813" stopColor="#cc32fc" />
          <stop offset="0.896" stopColor="#f041fd" />
          <stop offset="1" stopColor="#fd5efc" />
        </linearGradient>
        <filter id="logo-difuso" filterUnits="userSpaceOnUse" x="-12" y="-12" width="88" height="88">
          <feGaussianBlur stdDeviation="3" />
        </filter>
      </defs>
      <g fill="none" strokeWidth="6.5" strokeLinecap="round">
        <g className="logo-brillo" filter="url(#logo-difuso)" opacity="0.3">
          {ARCOS_DEL_LOGO}
        </g>
        {ARCOS_DEL_LOGO}
      </g>
      <path
        fill="currentColor"
        d="M28.05 22.05 42.1 17.15C43 16.84 44.35 17.6 44.35 18.6V37.45C44.35 40.3 41.4 42.5 38.6 42.5 36.1 42.5 33.9 40.8 33.9 38.65 33.9 35.8 36.6 33.6 39.5 33.6 40.4 33.6 41.1 33.75 41.85 33.95V24.75Q41.85 24.1 41.4 24.3L29.65 28.45Q28.8 28.75 28.8 29.6V41.3C28.4 43.7 25.6 46.3 22.4 46.3 20 46.3 17.95 44.6 17.95 42.4 17.95 39.6 20.7 36.9 23.9 36.9 24.7 36.9 25.6 37 26.6 37.2V24.1C26.6 23.1 27.2 22.35 28.05 22.05Z"
      />
    </svg>
  )
}

export const IconoMicrofono = (props) => (
  <Icono {...props}>
    <rect x="9" y="3" width="6" height="11" rx="3" />
    <path d="M5 11a7 7 0 0 0 14 0" />
    <path d="M12 18v3" />
  </Icono>
)

export const IconoTexto = (props) => (
  <Icono {...props}>
    <path d="M4 6h16M4 12h10M4 18h13" />
  </Icono>
)

export const IconoBuscar = (props) => (
  <Icono {...props}>
    <circle cx="11" cy="11" r="7" />
    <path d="M20 20l-4-4" />
  </Icono>
)

export const IconoSubir = (props) => (
  <Icono {...props}>
    <path d="M12 16V4M7 9l5-5 5 5" />
    <path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" />
  </Icono>
)

export const IconoBajar = (props) => (
  <Icono {...props}>
    <path d="M12 4v12M7 11l5 5 5-5" />
    <path d="M4 20h16" />
  </Icono>
)

export const IconoArchivo = (props) => (
  <Icono {...props}>
    <path d="M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8z" />
    <path d="M14 3v5h5" />
  </Icono>
)

export const IconoCheck = (props) => (
  <Icono grosor={2.6} {...props}>
    <path d="M5 12l5 5 9-10" />
  </Icono>
)

export const IconoEquis = (props) => (
  <Icono grosor={2.6} {...props}>
    <path d="M6 6l12 12M18 6L6 18" />
  </Icono>
)

export const IconoAtras = (props) => (
  <Icono grosor={2.2} {...props}>
    <path d="M15 6l-6 6 6 6" />
  </Icono>
)

export const IconoAlerta = (props) => (
  <Icono {...props}>
    <circle cx="12" cy="12" r="9" />
    <path d="M12 7v6M12 16.5v.5" />
  </Icono>
)

export const IconoNota = (props) => (
  <Icono grosor={1.6} {...props}>
    <path d="M9 18V5l11-2v13" />
    <circle cx="6" cy="18" r="3" />
    <circle cx="17" cy="16" r="3" />
  </Icono>
)

export const IconoSol = (props) => (
  <Icono {...props}>
    <circle cx="12" cy="12" r="4" />
    <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
  </Icono>
)

export const IconoLuna = (props) => (
  <Icono {...props}>
    <path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" />
  </Icono>
)

export function IconoParar({ tamano = 40 }) {
  return (
    <svg style={tamanoEnRem(tamano)} viewBox="0 0 24 24" aria-hidden="true">
      <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" />
    </svg>
  )
}

export const IconoEnviar = (props) => (
  <Icono {...props}>
    <path d="M12 19V5M6 11l6-6 6 6" />
  </Icono>
)

export const IconoReintentar = (props) => (
  <Icono {...props}>
    <path d="M4 12a8 8 0 0 1 14-5.3L20 9" />
    <path d="M20 4v5h-5" />
    <path d="M20 12a8 8 0 0 1-14 5.3L4 15" />
    <path d="M4 20v-5h5" />
  </Icono>
)

export const IconoDisco = (props) => (
  <Icono {...props}>
    <rect x="3" y="3" width="18" height="18" rx="3" />
    <circle cx="12" cy="12" r="4" />
    <circle cx="12" cy="12" r="0.5" />
  </Icono>
)

export const IconoNube = (props) => (
  <Icono {...props}>
    <path d="M7 18h10a4 4 0 0 0 .5-7.97A6 6 0 0 0 6 9.5 4.25 4.25 0 0 0 7 18z" />
  </Icono>
)
