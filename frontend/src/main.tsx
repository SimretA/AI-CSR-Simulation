import { createRoot } from 'react-dom/client';
import App from './App';
import { viewModeFor } from './viewMode';
import './styles.css';
createRoot(document.getElementById('root')!).render(<App mode={viewModeFor(window.location)}/>);
