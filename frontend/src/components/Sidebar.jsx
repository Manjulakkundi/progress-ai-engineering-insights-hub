import { useEffect, useRef } from 'react';

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview' },
  { id: 'providers', label: 'Providers & Sync' },
  { id: 'explorer', label: 'Metrics Explorer' },
];

function SidebarContent({ activeSection, onSelectSection, currentUser }) {
  const authLabel =
    currentUser?.auth_source === 'supabase_jwt'
      ? 'Google OAuth (Supabase JWT)'
      : 'Local Dev Demo (X-Demo-Persona)';

  return (
    <>
      <div className="brand-block">
        <span className="brand-eyebrow">Progress Assessment Hub</span>
        <span className="brand-title">AI Engineering Insights</span>
      </div>

      <nav aria-label="Primary">
        <ul className="nav-list">
          {NAV_ITEMS.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                className="nav-btn"
                aria-current={activeSection === item.id ? 'page' : undefined}
                onClick={() => onSelectSection(item.id)}
              >
                {item.label}
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <div className="sidebar-footer">
        <div>
          <strong>Signed in as:</strong> {currentUser?.full_name || 'Loading...'}
        </div>
        <div>
          <strong>Email:</strong> {currentUser?.email || '—'}
        </div>
        <div>
          <strong>Role:</strong> {currentUser?.role ? currentUser.role.toUpperCase() : '—'}
        </div>
        <div style={{ marginTop: '0.35rem', color: '#94a3b8' }}>
          Auth mode: {authLabel}
        </div>
      </div>
    </>
  );
}

export default function Sidebar({
  activeSection,
  onSelectSection,
  currentUser,
  mobileOpen,
  onCloseMobile,
}) {
  const dialogRef = useRef(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (mobileOpen && !dialog.open) {
      dialog.showModal();
    } else if (!mobileOpen && dialog.open) {
      dialog.close();
    }
  }, [mobileOpen]);

  function handleSelect(sectionId) {
    onSelectSection(sectionId);
    onCloseMobile();
  }

  return (
    <>
      <aside className="sidebar-desktop">
        <SidebarContent
          activeSection={activeSection}
          onSelectSection={onSelectSection}
          currentUser={currentUser}
        />
      </aside>

      <dialog
        ref={dialogRef}
        id="mobile-nav-drawer"
        className="mobile-drawer"
        aria-label="Navigation drawer"
        onCancel={(event) => {
          event.preventDefault();
          onCloseMobile();
        }}
        onClick={(event) => {
          if (event.target === dialogRef.current) {
            onCloseMobile();
          }
        }}
      >
        <div className="mobile-drawer-inner">
          <button
            type="button"
            className="drawer-close-btn"
            aria-label="Close navigation menu"
            onClick={onCloseMobile}
            autoFocus
          >
            ✕
          </button>
          <SidebarContent
            activeSection={activeSection}
            onSelectSection={handleSelect}
            currentUser={currentUser}
          />
        </div>
      </dialog>
    </>
  );
}
