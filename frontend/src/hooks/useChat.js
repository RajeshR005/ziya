import { useState, useRef, useCallback, useEffect } from 'react';
import { sendChatMessage } from '../services/api';

/**
 * Generate a unique thread ID for each conversation session.
 */
function generateThreadId() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `thread_${crypto.randomUUID()}`;
  }
  return 'thread_' + Math.random().toString(36).substring(2, 15) + Date.now().toString(36);
}

export function useChat(accessToken, { onUnauthorized, onResponse } = {}) {
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const threadIdRef = useRef(generateThreadId());

  const tokenRef = useRef(accessToken);
  useEffect(() => {
    tokenRef.current = accessToken;
  }, [accessToken]);

  const addMessage = useCallback((role, content) => {
    setMessages((prev) => [
      ...prev,
      { id: Date.now() + Math.random(), role, content, timestamp: new Date() },
    ]);
  }, []);

  const resetChat = useCallback(() => {
    threadIdRef.current = generateThreadId();
    setMessages([]);
  }, []);

  const sendMessage = useCallback(
    async (text) => {
      if (!text.trim() || isLoading) return null;

      addMessage('user', text);
      setIsLoading(true);

      try {
        const response = await sendChatMessage(text, threadIdRef.current, tokenRef.current);
        addMessage('assistant', response.reply);
        onResponse?.(response);
        return response;
      } catch (error) {
        if (error.status === 401) {
          addMessage('assistant', 'Your session has expired. Please sign in again to continue.');
          onUnauthorized?.(text);
          return null;
        }
        addMessage('assistant', `Sorry, something went wrong: ${error.message}`);
        return null;
      } finally {
        setIsLoading(false);
      }
    },
    [isLoading, addMessage, onUnauthorized, onResponse],
  );

  return { messages, isLoading, sendMessage, addMessage, resetChat };
}
