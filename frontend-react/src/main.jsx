import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import { ErrorBoundary } from './components/layout/ErrorBoundary.jsx';
import { AuthProvider } from './context/AuthContext.jsx';
import { initPortalBridge, isPortalBridgeActive, APP_ID, APP_NAME, APP_URL } from './integration/portalBridge.js';
import './index.css';

initPortalBridge();

window.MARKET_STATUS_INTEGRATION = {
  appId: APP_ID,
  appName: APP_NAME,
  appUrl: APP_URL,
  isAvailable: function() {
    return isPortalBridgeActive();
  },
};

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <AuthProvider>
      <ErrorBoundary>
        <App />
      </ErrorBoundary>
    </AuthProvider>
  </React.StrictMode>
);