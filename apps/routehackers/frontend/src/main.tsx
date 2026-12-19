import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './styles/tokens.css'
import './styles/global.css'
import App from './App'
import StatesGallery from './pages/StatesGallery'

const showStates = new URLSearchParams(window.location.search).has('states')

createRoot(document.getElementById('root')!).render(
  <StrictMode>{showStates ? <StatesGallery /> : <App />}</StrictMode>,
)
