import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './app';
import { Mini } from './features/mini';
import './lib/i18n';
import { connectStore } from './lib/store';
import { applyTheme } from './lib/theme';
import './styles.css';

applyTheme();
connectStore();

const root = document.getElementById('root');
if (!root) throw new Error('Missing root element');
createRoot(root).render(<StrictMode>{location.hash === '#mini' ? <Mini /> : <App />}</StrictMode>);
