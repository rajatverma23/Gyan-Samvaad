import '@fontsource/noto-sans/latin-400.css'
import '@fontsource/noto-sans/latin-ext-400.css'
import '@fontsource/noto-sans/devanagari-400.css'
import '@fontsource/noto-sans/latin-600.css'
import '@fontsource/noto-sans/latin-ext-600.css'
import '@fontsource/noto-sans/devanagari-600.css'
import '@fontsource/noto-serif/latin-400.css'
import '@fontsource/noto-serif/latin-ext-400.css'
import '@fontsource/noto-serif/latin-400-italic.css'
import '@fontsource/noto-serif/latin-ext-400-italic.css'
import '@fontsource/noto-serif/latin-600.css'
import '@fontsource/noto-serif/latin-ext-600.css'
import '@fontsource/noto-serif-devanagari/devanagari-400.css'
import '@fontsource/noto-serif-devanagari/devanagari-600.css'
import './styles.css'

import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
