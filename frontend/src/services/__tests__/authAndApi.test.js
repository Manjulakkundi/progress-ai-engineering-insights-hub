import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const mockSignInWithOAuth = vi.fn();
const mockSignOut = vi.fn();
const mockGetSession = vi.fn();
const mockRefreshSession = vi.fn();
const mockOnAuthStateChange = vi.fn();
const mockCreateClient = vi.fn(() => ({
  auth: {
    signInWithOAuth: mockSignInWithOAuth,
    signOut: mockSignOut,
    getSession: mockGetSession,
    refreshSession: mockRefreshSession,
    onAuthStateChange: mockOnAuthStateChange,
  },
}));

vi.mock('@supabase/supabase-js', () => ({
  createClient: mockCreateClient,
}));

describe('supabaseAuth and apiClient', () => {
  beforeEach(() => {
    vi.resetModules();
    vi.clearAllMocks();
    vi.stubEnv('VITE_SUPABASE_URL', 'https://demo-project.supabase.co');
    vi.stubEnv('VITE_SUPABASE_ANON_KEY', 'anon-key-placeholder');
    globalThis.window = {
      location: {
        origin: 'http://localhost:5173',
        pathname: '/',
        search: '',
        hash: '',
      },
      history: {
        replaceState: vi.fn(),
      },
    };
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    delete globalThis.window;
    delete globalThis.fetch;
  });

  it('initializes Supabase client with PKCE flow and triggers Google OAuth', async () => {
    mockSignInWithOAuth.mockResolvedValue({ error: null });
    const { getSupabaseClient, signInWithGoogle } = await import('../supabaseAuth.js');

    getSupabaseClient();
    expect(mockCreateClient).toHaveBeenCalledWith(
      'https://demo-project.supabase.co',
      'anon-key-placeholder',
      {
        auth: {
          flowType: 'pkce',
          autoRefreshToken: true,
          persistSession: true,
          detectSessionInUrl: true,
        },
      }
    );

    await signInWithGoogle();
    expect(mockSignInWithOAuth).toHaveBeenCalledWith({
      provider: 'google',
      options: {
        redirectTo: 'http://localhost:5173/',
        queryParams: { prompt: 'select_account' },
      },
    });
  });

  it('attaches Supabase Bearer token to API requests and omits X-Demo-Persona', async () => {
    const futureExp = Math.floor(Date.now() / 1000) + 3600;
    mockGetSession.mockResolvedValue({
      data: { session: { access_token: 'jwt-abc-123', expires_at: futureExp } },
      error: null,
    });
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ role: 'member' }),
    });
    globalThis.fetch = fetchMock;

    const { fetchCurrentUser } = await import('../apiClient.js');
    const result = await fetchCurrentUser({ persona: 'admin', useDemoPersona: true });

    expect(result.role).toBe('member');
    const [, options] = fetchMock.mock.calls[0];
    expect(options.headers.Authorization).toBe('Bearer jwt-abc-123');
    expect(options.headers['X-Demo-Persona']).toBeUndefined();
  });

  it('surfaces backend 401 and 403 status codes clearly via ApiError', async () => {
    mockGetSession.mockResolvedValue({ data: { session: null }, error: null });
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 403,
      json: async () => ({ detail: 'Role member is not authorized' }),
    });

    const { ApiError, triggerIngestion } = await import('../apiClient.js');
    await expect(triggerIngestion({ persona: 'member', useDemoPersona: false })).rejects.toMatchObject({
      name: ApiError.name,
      status: 403,
      message: 'Role member is not authorized',
    });
  });

  it('extracts OAuth error_description from callback URL and cleans query string', async () => {
    globalThis.window.location.search = '?error=server_error&error_description=Database+error+saving+new+user';
    const { extractOAuthCallbackError } = await import('../supabaseAuth.js');

    const msg = extractOAuthCallbackError();
    expect(msg).toBe('Database error saving new user');
    expect(globalThis.window.history.replaceState).toHaveBeenCalledWith(null, '', '/');
  });
});
