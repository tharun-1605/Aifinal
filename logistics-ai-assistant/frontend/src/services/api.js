import axios from 'axios';

const api = axios.create({
  baseURL: '/api',
  timeout: 60000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const sendChatMessage = async ({ sessionId, message }) => {
  const { data } = await api.post('/chat', {
    session_id: sessionId,
    message,
  });
  return data;
};

export const fetchChatHistory = async (sessionId) => {
  const { data } = await api.get(`/history/${encodeURIComponent(sessionId)}`);
  return data;
};

export const clearChatHistory = async (sessionId) => {
  const { data } = await api.delete(`/history/${encodeURIComponent(sessionId)}`);
  return data;
};

export const fetchSchema = async () => {
  const { data } = await api.get('/schema');
  return data;
};

export const fetchHealth = async () => {
  const { data } = await api.get('/health');
  return data;
};

export default api;
