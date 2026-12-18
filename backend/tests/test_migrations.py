from pathlib import Path
import re


MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "database" / "migrations"


def test_migration_004_auth_user_provisioning_invariants():
    sql_path = MIGRATIONS_DIR / "004_auth_user_provisioning.sql"
    assert sql_path.exists(), "004_auth_user_provisioning.sql must exist"

    sql = sql_path.read_text(encoding="utf-8")
    # Strip SQL line comments before checking executable SQL invariants
    sql_no_comments = "\n".join(
        line for line in sql.splitlines() if not line.lstrip().startswith("--")
    )
    normalized = " ".join(sql_no_comments.split())

    # Trigger and security requirements
    assert "AFTER INSERT ON auth.users" in normalized
    assert "SECURITY DEFINER" in normalized
    assert "SET search_path = public" in normalized

    # Fixed default organisation and Developer Platform team UUIDs
    assert "11111111-1111-1111-1111-111111111111" in sql_no_comments
    assert "aaaa2222-2222-2222-2222-222222222222" in sql_no_comments

    # Duplicate safety & existing record preservation
    assert "ON CONFLICT (id) DO NOTHING" in normalized
    assert "ON CONFLICT DO NOTHING" in normalized
    assert "NOT EXISTS" in normalized
    assert "DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users" in normalized
    assert "REVOKE ALL ON FUNCTION public.handle_new_auth_user() FROM PUBLIC" in normalized

    # Cross-UUID email conflict must raise an exception rather than silently skipping
    assert "LOWER(up.email) = LOWER(v_email)" in normalized
    assert "up.id <> NEW.id" in normalized
    assert "RAISE EXCEPTION" in normalized
    assert "requires administrator reconciliation" in normalized
    assert "ON CONFLICT (id) DO UPDATE" not in normalized
    assert "UPDATE public.user_profiles" not in normalized
    assert "UPDATE public.user_roles" not in normalized

    # Missing email / display name fallbacks
    assert "@users.noreply.local" in sql_no_comments
    assert "'Authenticated User'" in sql_no_comments

    # Must NEVER trust role/org/team from OAuth metadata or auto-grant admin/manager
    assert "raw_user_meta_data ->> 'role'" not in sql_no_comments
    assert "raw_user_meta_data ->> 'organisation_id'" not in sql_no_comments
    assert "raw_user_meta_data ->> 'team_id'" not in sql_no_comments
    assert "raw_app_meta_data" not in sql_no_comments

    # Check INSERT INTO public.user_roles only ever inserts literal 'member'
    roles_insert_match = re.search(
        r"INSERT INTO public\.user_roles\s*\(.*?\)\s*SELECT(.*?)WHERE",
        sql_no_comments,
        flags=re.DOTALL | re.IGNORECASE,
    )
    assert roles_insert_match is not None
    insert_select_body = roles_insert_match.group(1)
    assert "'member'" in insert_select_body
    assert "'admin'" not in insert_select_body.lower()
    assert "'manager'" not in insert_select_body.lower()
