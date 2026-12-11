import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router';
import App from './App';
import { routeFor } from './viewMode';
import './styles.css';
const route=routeFor(window.location);
createRoot(document.getElementById('root')!).render(<BrowserRouter><App mode={route.mode} participantToken={route.token}/></BrowserRouter>);
