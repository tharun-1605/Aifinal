import { useCallback, useEffect, useState } from 'react';
import {
  clearChatHistory,
  fetchChatHistory,
  sendChatMessage,
} from '../services/api';

const STORAGE_KEY = 'logiai_active_session_id';

const generateSessionId = () =>
  `session_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 7)}`;

export function useChat() {
  const [sessionId, setSessionId] = useState(() => {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved) return saved;
    const fresh = generateSessionId();
    localStorage.setItem(STORAGE_KEY, fresh);
    return fresh;
  });

  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const loadHistory = useCallback(async (sid) => {
    try {
      const data = await fetchChatHistory(sid);
      const restored = [];
      for (const turn of data.history || []) {
        restored.push({
          id: `u_${turn.id}`,
          role: 'user',
          content: turn.question,
          timestamp: turn.created_at,
        });
        restored.push({
          id: `a_${turn.id}`,
          role: 'assistant',
          content: turn.answer,
          sql_query: turn.sql_query,
          validation_status: turn.validation_status,
          execution_status: turn.execution_status,
          row_count: turn.row_count,
          execution_time: 0,
          columns:
            turn.results_preview && turn.results_preview.length > 0
              ? Object.keys(turn.results_preview[0])
              : [],
          results: turn.results_preview || [],
          standalone_question: turn.standalone_question,
          timestamp: turn.created_at,
        });
      }
      setMessages(restored);
    } catch {
      // Ignore history restore errors on fresh start
    }
  }, []);

  useEffect(() => {
    loadHistory(sessionId);
  }, [sessionId, loadHistory]);

  const sendMessage = useCallback(
    async (text) => {
      const trimmed = text.trim();
      if (!trimmed || loading) return;

      setError(null);
      const userMsg = {
        id: `u_${Date.now()}`,
        role: 'user',
        content: trimmed,
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, userMsg]);
      setLoading(true);

      try {
        const res = await sendChatMessage({
          sessionId,
          message: trimmed,
        });

        const assistantMsg = {
          id: `a_${Date.now()}`,
          role: 'assistant',
          content: res.answer,
          success: res.success,
          standalone_question: res.standalone_question,
          sql_query: res.sql_query,
          validation_status: res.validation_status,
          execution_status: res.execution_status,
          error: res.error,
          row_count: res.row_count,
          execution_time: res.execution_time,
          columns: res.columns || [],
          results: res.results || [],
          timestamp: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, assistantMsg]);
      } catch (err) {
        const errMsg =
          err?.response?.data?.detail ||
          err?.message ||
          'Failed to reach AI SQL Agent.';
        setError(errMsg);
        setMessages((prev) => [
          ...prev,
          {
            id: `err_${Date.now()}`,
            role: 'assistant',
            content: `**Error:** ${errMsg}`,
            success: false,
            execution_status: 'error',
            validation_status: 'rejected',
            sql_query: '',
            columns: [],
            results: [],
            row_count: 0,
            execution_time: 0,
          },
        ]);
      } finally {
        setLoading(false);
      }
    },
    [sessionId, loading]
  );

  const clearConversation = useCallback(async () => {
    try {
      await clearChatHistory(sessionId);
    } catch {
      // ignore if backend fails
    }
    setMessages([]);
    setError(null);
  }, [sessionId]);

  const startNewSession = useCallback(() => {
    const fresh = generateSessionId();
    localStorage.setItem(STORAGE_KEY, fresh);
    setSessionId(fresh);
    setMessages([]);
    setError(null);
  }, []);

  const switchSession = useCallback((sid) => {
    localStorage.setItem(STORAGE_KEY, sid);
    setSessionId(sid);
    setError(null);
  }, []);

  return {
    sessionId,
    messages,
    loading,
    error,
    sendMessage,
    clearConversation,
    startNewSession,
    switchSession,
  };
}
