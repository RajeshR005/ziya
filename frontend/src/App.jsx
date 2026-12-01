import { useState, useCallback, useEffect, useRef } from 'react';
import { AuthProvider, useAuth } from './hooks/useAuth';
import { useChat } from './hooks/useChat';
import { getCart } from './services/api';
import Header from './components/Header/Header';
import Chat from './components/Chat/Chat';
import AuthModal from './components/AuthModal/AuthModal';
import CartDrawer from './components/CartDrawer/CartDrawer';
import './App.css';

const CART_INTENT_PATTERNS = [
  /\badd\s+(?:this|it|that|the\b.*)?\s*to\s+(?:my\s+)?cart\b/i,
  /\b(?:view|show|open|check)\s+(?:my\s+)?cart\b/i,
  /\b(?:remove|delete)\s+.*\bfrom\s+(?:my\s+)?cart\b/i,
  /\bupdate\s+(?:my\s+)?cart\b/i,
  /\bwhat(?:'s| is)\s+in\s+(?:my\s+)?cart\b/i,
];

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
      const isExplicitCartIntent = CART_INTENT_PATTERNS.some((pattern) => pattern.test(text));
      if (isExplicitCartIntent && !isAuthenticated) {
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
