const SUPABASE_URL = (import.meta.env.VITE_SUPABASE_URL || '').replace(/\/+$/, '');
const SUPABASE_ANON_KEY = import.meta.env.VITE_SUPABASE_ANON_KEY || '';
const TOKEN_STORAGE_KEY = 'ai_hub_supabase_access_token';

export function isSupabaseAuthConfigured() {
  return Boolean(SUPABASE_URL && SUPABASE_ANON_KEY);
}

/**
 * Extract OAuth access_token from URL hash after Supabase Google redirect
 * and store it in sessionStorage for API calls.
 */
export function consumeOAuthRedirectToken() {
  if (typeof window === 'undefined') return null;
  const hash = window.location.hash;
  if (hash && hash.includes('access_token=')) {
    const params = new URLSearchParams(hash.slice(1));
    const token = params.get('access_token');
    if (token) {
      window.sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
      window.history.replaceState(null, '', window.location.pathname + window.location.search);
      return token;
    }
  }
  return window.sessionStorage.getItem(TOKEN_STORAGE_KEY);
}

export function getStoredAccessToken() {
  if (typeof window === 'undefined') return null;
  return window.sessionStorage.getItem(TOKEN_STORAGE_KEY);
}

export function startGoogleSignIn() {
  if (!isSupabaseAuthConfigured()) {
    throw new Error('Supabase Auth environment variables are not configured.');
  }
  const redirectTo = encodeURIComponent(window.location.origin);
  window.location.assign(`${SUPABASE_URL}/auth/v1/authorize?provider=google&redirect_to=${redirectTo}`);
}

export function signOutSession() {
  if (typeof window !== 'undefined') {
    window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}
