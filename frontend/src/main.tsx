import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { App } from './App';
import { DemoProfileProvider } from './session/DemoProfile';
import { ShopProvider } from './shop/ShopProvider';
import './styles.css';
import './shop/shop.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode><BrowserRouter><DemoProfileProvider><ShopProvider><App /></ShopProvider></DemoProfileProvider></BrowserRouter></StrictMode>,
);
