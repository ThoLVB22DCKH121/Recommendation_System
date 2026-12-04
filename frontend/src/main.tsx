import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { App } from './App';
import { DemoProfileProvider } from './session/DemoProfile';
import './styles.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode><BrowserRouter><DemoProfileProvider><App /></DemoProfileProvider></BrowserRouter></StrictMode>,
);
