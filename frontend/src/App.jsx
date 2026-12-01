import { useState, useCallback, useEffect, useRef } from 'react';
import { AuthProvider, useAuth } from './hooks/useAuth';
import { useChat } from './hooks/useChat';
import { getCart } from './services/api';
import Header from './components/Header/Header';
import Chat from './components/Chat/Chat';
import AuthModal from './components/AuthModal/AuthModal';
import CartDrawer from './components/CartDrawer/CartDrawer';
import './App.css';

const EXPLICIT_CART_PATTERNS = [
  /\bcart\b/i,
  /\badd\s+(?:this|it|that|the\b|one\b|\d+\b)/i,
  /\badd\s+.+\s+to\s+(?:my\s+)?(?:cart|bag|basket)\b/i,
  /\b(?:remove|delete)\s+.*\bfrom\s+(?:my\s+)?(?:cart|bag|basket)\b/i,
];

const BUY_ADVISORY_PATTERNS = [
  /\b(?:should\s+i\s+buy|worth\s+buying|before\s+i\s+buy|to\s+buy)\b/i,
  /^\s*(?:which|what|suggest|recommend|compare)\b.*\b(?:buy|purchase)\b/i,
];

function isCartActionIntent(text) {
  if (EXPLICIT_CART_PATTERNS.some((pattern) => pattern.test(text))) {
    return true;
  }
  if (/\b(?:buy|purchase)\b/i.test(text) && !BUY_ADVISORY_PATTERNS.some((p) => p.test(text))) {
    return true;
  }
  return false;
}

function computeCartCount(cartPayload) {
  if (!cartPayload || cartPayload.status === 0) return 0;
  if (typeof cartPayload.total_items === 'number') {
    return cartPayload.total_items;
  }
  const products = cartPayload.products || [];
  return products.reduce((sum, item) => sum + (item.quantity || 1), 0);
}

function AppContent() {
  const { token, isAuthenticated, logout, pendingAction, setPendingAction } = useAuth();

  const [showAuth, setShowAuth] = useState(false);
  const [showCart, setShowCart] = useState(false);
  const [cartCount, setCartCount] = useState(0);

  const refreshCartCount = useCallback(async () => {
    if (!token) {
      setCartCount(0);
      return;
    }
    try {
      const data = await getCart(token);
      setCartCount(computeCartCount(data));
    } catch (err) {
      if (err.status === 401) {
        logout();
        setCartCount(0);
      }
    }
  }, [token, logout]);

  const handleUnauthorized = useCallback(
    (failedText) => {
      logout();
      setCartCount(0);
      if (failedText) {
        setPendingAction(failedText);
      }
      setShowAuth(true);
    },
    [logout, setPendingAction],
  );

  const { messages, isLoading, sendMessage, resetChat } = useChat(token, {
    onUnauthorized: handleUnauthorized,
    onResponse: () => {
      if (token) {
        refreshCartCount();
      }
    },
  });

  // Track auth state transitions: sync cart on login, reset chat & cart on logout
  const wasAuthenticatedRef = useRef(isAuthenticated);
  useEffect(() => {
    if (isAuthenticated) {
      refreshCartCount();
    } else if (wasAuthenticatedRef.current) {
      setCartCount(0);
      setShowCart(false);
      resetChat();
    }
    wasAuthenticatedRef.current = isAuthenticated;
  }, [isAuthenticated, refreshCartCount, resetChat]);

  const handleSendMessage = useCallback(
    (text) => {
      if (isCartActionIntent(text) && !isAuthenticated) {
        setPendingAction(text);
        setShowAuth(true);
        return;
      }
      sendMessage(text);
    },
    [isAuthenticated, sendMessage, setPendingAction],
  );

  useEffect(() => {
    if (isAuthenticated && pendingAction && !isLoading) {
      const actionToReplay = pendingAction;
      setPendingAction(null);
      sendMessage(actionToReplay);
    }
  }, [isAuthenticated, pendingAction, isLoading, sendMessage, setPendingAction]);

  return (
    <div className="app">
      <Header
        onCartClick={() => setShowCart(true)}
        onLoginClick={() => setShowAuth(true)}
        cartCount={cartCount}
      />

      <main className="main">
        <Chat
          messages={messages}
          isLoading={isLoading}
          onSendMessage={handleSendMessage}
        />
      </main>

      {showAuth && <AuthModal onClose={() => setShowAuth(false)} />}

      {showCart && isAuthenticated && (
        <CartDrawer
          onClose={() => setShowCart(false)}
          onCartCountChange={setCartCount}
          onUnauthorized={() => handleUnauthorized()}
        />
      )}
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}
