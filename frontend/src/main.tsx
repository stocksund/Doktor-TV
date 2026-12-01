import React from 'react';
import ReactDOM from 'react-dom/client';
import '@fontsource-variable/geist';
import './styles.css';
import App from './App';
import { PhotoScene } from './components/PhotoScene';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    {new URLSearchParams(location.search).get('photo') === '1' ? <PhotoScene /> : <App />}
  </React.StrictMode>,
);
