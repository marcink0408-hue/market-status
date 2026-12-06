import { Component } from 'react';
import { isDemo } from '../../hooks/useMarketData.js';

/**
 * ErrorBoundary na najwyższym poziomie — zamiast czarnego ekranu pokazuje
 * czytelny komunikat z treścią błędu i stosem (tylko w dev i przy ?demo=1;
 * w produkcji krótki komunikat z przyciskiem "Odśwież").
 */
export class ErrorBoundary extends Component {
  state = { hasError: false, error: null, errorInfo: null };

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    this.setState({ errorInfo });
    if (process.env.NODE_ENV !== 'production' && isDemo()) {
      console.error('[Market Status ErrorBoundary]', error, errorInfo);
    }
  }

  handleRefresh = () => {
    this.setState({ hasError: false, error: null, errorInfo: null });
    window.location.reload();
  };

  render() {
    const { hasError, error, errorInfo } = this.state;
    const demo = isDemo();
    const dev = process.env.NODE_ENV !== 'production';

    if (!hasError) {
      return this.props.children;
    }

    const stack = errorInfo && errorInfo.componentStack ? errorInfo.componentStack : '';
    const message = error && error.message ? error.message : 'Nieznany błąd';

    // Produkcja: krótki komunikat z przyciskiem Odśwież.
    if (!dev || !demo) {
      return (
        <div role="alert" className="p-6 text-center text-red-400 bg-red-900/20 border border-red-500/30 rounded-lg">
          <h2 className="text-lg font-bold mb-2">Błąd aplikacji</h2>
          <p className="mb-4">Wystąpił błąd podczas ładowania panelu Market Status.</p>
          <button type="button" onClick={this.handleRefresh} className="px-4 py-2 bg-red-600 hover:bg-red-500 text-white rounded">
            Odśwież
          </button>
        </div>
      );
    }

    // Dev + demo: pełny komunikat z treścią błędu i stosem.
    return (
      <div role="alert" className="p-6 text-left text-red-400 bg-red-900/20 border border-red-500/30 rounded-lg font-mono text-sm">
        <h2 className="text-lg font-bold mb-2">Błąd aplikacji (tryb dev / demo)</h2>
        <p className="mb-2"><strong>Błąd:</strong> {message}</p>
        {stack && (
          <>
            <p className="mb-2"><strong>Stos:</strong></p>
            <pre className="mb-4 overflow-x-auto whitespace-pre-wrap">{stack}</pre>
          </>
        )}
        <button type="button" onClick={this.handleRefresh} className="px-4 py-2 bg-red-600 hover:bg-red-500 text-white rounded">
          Odśwież
        </button>
      </div>
    );
  }
}