import axios from 'axios';
import { supabase } from '../lib/supabaseClient';

const envUrl = (import.meta.env.VITE_API_URL || '').trim();
const rawApiUrl = envUrl.startsWith('http')
  ? envUrl
  : import.meta.env.PROD
    ? 'https://workspace-pulse.onrender.com/api/'
    : 'http://127.0.0.1:8000/api/';

const baseURL = `${rawApiUrl.replace(/\/+$/, '')}/`;

const api = axios.create({
  baseURL,
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use(async (config) => {
  if (!supabase) return config;

  const { data, error } = await supabase.auth.getSession();

  if (error) {
    return Promise.reject(error);
  }

  const token = data.session?.access_token;

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }

  return config;
});

export default api;