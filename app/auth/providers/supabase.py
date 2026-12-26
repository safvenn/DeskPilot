from supabase_auth import SyncSupabaseAuthAdmin
from supabase_auth.types import AdminUserAttributes, SignInWithPassword
from supabase_utils.http.adapters.httpx import HttpxSession


def sign_in(supabase, data):
    with supabase.auth as auth:
        return auth.sign_in_with_password(
            SignInWithPassword.email(data.email, data.password.get_secret_value())
        )


def verify_token(supabase, token):
    with supabase.auth:
        return supabase.auth.get_user(token)


def admin_client(url, key, client_factory):
    headers = {"apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    return SyncSupabaseAuthAdmin(
        url=f"{url.rstrip('/')}/auth/v1",
        http_session=HttpxSession(client_factory(timeout=10)),
        default_headers=headers,
    )


def create_login(admin, email, password):
    return admin.create_user(AdminUserAttributes(
        email=email, password=password.get_secret_value(), email_confirm=True
    ))
