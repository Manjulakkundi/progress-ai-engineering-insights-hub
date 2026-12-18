import { createClient } from '@supabase/supabase-js';

let cachedClient = null;

export function getSupabaseConfig() {
  const url = (import.meta.env.VITE_SUPABASE_URL || '').trim().replace(/\/+$/, '');
  const anonKey = (import.meta.env.VITE_SUPABASE_ANON_KEY || '').trim();
  return { url, anonKey };
}

export function isSupabaseAuthConfigured() {
  const { url, anonKey } = getSupabaseConfig();
  return Boolean(url && anonKey);
}

export function getSupabaseClient() {
  if (!isSupabaseAuthConfigured()) {
    return null;
  }
  if (!cachedClient) {
    const { url, anonKey } = getSupabaseConfig();
    cachedClient = createClient(url, anonKey, {
      auth: {
        flowType: 'pkce',
        autoRefreshToken: true,
        persistSession: true,
        detectSessionInUrl: true,
      },
    });
  }
  return cachedClient;
}

export function resetSupabaseClientForTests() {
  cachedClient = null;
}

/**
 * Extract OAuth error details if Google/Supabase redirected back with ?error=...
 * or #error_description=..., and clean them from the URL.
 */
export function extractOAuthCallbackError() {
  if (typeof window === 'undefined') return null;

  const searchParams = new URLSearchParams(window.location.search);
  const hashParams = new URLSearchParams(
    window.location.hash.startsWith('#') ? window.location.hash.slice(1) : window.location.hash
  );

  const errorDesc =
    searchParams.get('error_description') ||
    hashParams.get('error_description') ||
    searchParams.get('error') ||
    hashParams.get('error');

  if (!errorDesc) return null;

  if (searchParams.has('error') || searchParams.has('error_description') || searchParams.has('error_code')) {
    searchParams.delete('error');
    searchParams.delete('error_description');
    searchParams.delete('error_code');
    const nextSearch = searchParams.toString();
    const nextUrl = `${window.location.pathname}${nextSearch ? `?${nextSearch}` : ''}`;
    window.history.replaceState(null, '', nextUrl);
  }

  return errorDesc;
}

export async function getInitialSession() {
  const client = getSupabaseClient();
  if (!client) {
    return { session: null, error: null };
  }
  const { data, error } = await client.auth.getSession();
  return { session: data?.session || null, error };
}

export function subscribeAuthStateChange(callback) {
  const client = getSupabaseClient();
  if (!client) {
    return () => {};
  }
  const { data } = client.auth.onAuthStateChange((event, session) => {
    callback(event, session);
  });
  return () => {
    data?.subscription?.unsubscribe();
  };
}

/**
 * Return a fresh Supabase access token, refreshing proactively if within 60s of expiry.
 */
export async function getValidAccessToken() {
  const client = getSupabaseClient();
  if (!client) return null;

  const { data, error } = await client.auth.getSession();
  if (error || !data?.session) {
    return null;
  }

  const session = data.session;
  const nowSeconds = Math.floor(Date.now() / 1000);
  if (session.expires_at && session.expires_at - nowSeconds < 60) {
    const { data: refreshed, error: refreshError } = await client.auth.refreshSession();
    if (refreshError || !refreshed?.session?.access_token) {
      return null;
    }
    return refreshed.session.access_token;
  }

  return session.access_token || null;
}

export async function signInWithGoogle() {
  const client = getSupabaseClient();
  if (!client) {
    throw new Error('Supabase Auth environment variables (VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY) are not configured.');
  }
  const redirectTo = `${window.location.origin}/`;
  const { error } = await client.auth.signInWithOAuth({
    provider: 'google',
    options: {
      redirectTo,
      queryParams: {
        prompt: 'select_account',
      },
    },
  });
  if (error) {
    throw error;
  }
}

export async function signOutSession() {
  const client = getSupabaseClient();
  if (!client) return;
  const { error } = await client.auth.signOut();
  if (error) {
    throw error;
  }
}
