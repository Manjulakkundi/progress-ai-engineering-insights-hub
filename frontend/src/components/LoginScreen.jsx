export default function LoginScreen({
  supabaseReady,
  signingIn,
  authError,
  onGoogleSignIn,
  onEnterDevDemo,
}) {
  return (
    <main id="main-content" className="login-shell" tabIndex={-1}>
      <section className="login-card" aria-labelledby="login-heading">
        <span className="brand-eyebrow" style={{ color: '#1d4ed8' }}>
          Progress Assessment Hub
        </span>
        <h1 id="login-heading">AI Engineering Insights Hub</h1>
        <p className="login-subtitle">
          Sign in with your Google account via Supabase Auth to view GitHub, Hugging Face,
          and Stack Exchange analytics scoped to your organisation and team role.
        </p>

        {authError && (
          <div role="alert" className="error-banner" style={{ marginBlockEnd: '1rem' }}>
            <span>
              <strong>Authentication Notice:</strong> {authError}
            </span>
          </div>
        )}

        <div className="login-actions">
          {supabaseReady ? (
            <button
              type="button"
              className="btn-primary login-google-btn"
              disabled={signingIn}
              onClick={onGoogleSignIn}
            >
              {signingIn ? 'Redirecting to Google...' : 'Sign in with Google'}
            </button>
          ) : (
            <div className="demo-banner" role="note">
              <span>
                <strong>Supabase Auth not configured in frontend:</strong> Set{' '}
                <code>VITE_SUPABASE_URL</code> and <code>VITE_SUPABASE_ANON_KEY</code> in{' '}
                <code>frontend/.env</code> to enable Google Sign-In.
              </span>
            </div>
          )}

          {import.meta.env.DEV && (
            <div className="dev-login-divider">
              <p className="section-caption">
                Local development testing only (<code>X-Demo-Persona</code> is disabled in production):
              </p>
              <button
                type="button"
                className="btn-secondary"
                onClick={onEnterDevDemo}
              >
                Enter Local Dev Demo Mode (Member)
              </button>
            </div>
          )}
        </div>
      </section>
    </main>
  );
}
