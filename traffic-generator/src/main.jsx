import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
import './index.css'
import { initTopology } from './data/topologyData'

// Load the lab topology the backend runs (enterprise or ISP) before the first render.
initTopology('http://localhost:8000').finally(() => {
  ReactDOM.createRoot(document.getElementById('root')).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>,
  )
})
