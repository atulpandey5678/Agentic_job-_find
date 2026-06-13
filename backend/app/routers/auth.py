"""
Auth router — handles signup/login through the backend using the Supabase Admin API.
This bypasses Supabase email rate limits, email validation quirks, and
email confirmation requirements entirely.
"""
import logging
import os
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()   # ensure .env is loaded regardless of uvicorn startup order

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Auth"])


class SignupRequest(BaseModel):
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


def _get_admin_headers():
    svc = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    return {
        "apikey": svc,
        "Authorization": f"Bearer {svc}",
        "Content-Type": "application/json",
    }


def _get_anon_headers():
    anon = os.getenv("SUPABASE_ANON_KEY", "")
    return {
        "apikey": anon,
        "Content-Type": "application/json",
    }


def _base_url():
    return os.getenv("SUPABASE_URL", "").rstrip("/")


@router.post("/signup")
async def signup(body: SignupRequest):
    """
    Create a new user via the Supabase Admin API.
    - No email confirmation required
    - No email rate limit
    - No Supabase email validation quirks
    """
    url = _base_url()
    if not url:
        raise HTTPException(500, "Supabase not configured")

    email = body.email.strip().lower()
    password = body.password

    if len(password) < 6:
        raise HTTPException(400, "Password must be at least 6 characters")

    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(400, "Invalid email address")

    async with httpx.AsyncClient(timeout=15.0) as client:
        # Step 1: Create user via admin API (auto-confirmed, no email sent)
        r = await client.post(
            f"{url}/auth/v1/admin/users",
            headers=_get_admin_headers(),
            json={
                "email": email,
                "password": password,
                "email_confirm": True,   # Mark as confirmed immediately
                "user_metadata": {"signed_up_via": "carerai"},
            },
        )
        data = r.json()

        if r.status_code == 422 and "already" in str(data).lower():
            raise HTTPException(409, "This email is already registered. Please sign in instead.")

        if r.status_code not in (200, 201):
            msg = data.get("msg") or data.get("message") or data.get("error_description") or "Signup failed"
            logger.error("Admin signup failed: %s %s", r.status_code, data)
            raise HTTPException(r.status_code, msg)

        user_id = data.get("id")
        logger.info("Created user %s via admin API", email)

        # Step 2: Sign them in immediately to get a session token
        login_r = await client.post(
            f"{url}/auth/v1/token?grant_type=password",
            headers=_get_anon_headers(),
            json={"email": email, "password": password},
        )
        login_data = login_r.json()

        if login_r.status_code != 200:
            # User created but can't auto-login — that's still a success
            logger.warning("Auto-login after signup failed: %s", login_data)
            return {
                "success": True,
                "message": "Account created successfully. Please sign in.",
                "session": None,
                "user": {"id": user_id, "email": email},
            }

        return {
            "success": True,
            "message": "Account created successfully!",
            "session": {
                "access_token": login_data.get("access_token"),
                "refresh_token": login_data.get("refresh_token"),
                "expires_in": login_data.get("expires_in"),
                "token_type": login_data.get("token_type", "bearer"),
            },
            "user": {
                "id": login_data.get("user", {}).get("id") or user_id,
                "email": email,
            },
        }


@router.post("/login")
async def login(body: LoginRequest):
    """
    Sign in a user via Supabase password grant.
    Returns session tokens for the frontend to store.
    """
    url = _base_url()
    if not url:
        raise HTTPException(500, "Supabase not configured")

    email = body.email.strip().lower()
    password = body.password

    async with httpx.AsyncClient(timeout=15.0) as client:
        r = await client.post(
            f"{url}/auth/v1/token?grant_type=password",
            headers=_get_anon_headers(),
            json={"email": email, "password": password},
        )
        data = r.json()

        if r.status_code != 200:
            err = data.get("error_description") or data.get("msg") or data.get("error") or "Login failed"
            err_lower = err.lower()
            if "invalid" in err_lower and "credential" in err_lower:
                raise HTTPException(401, "Wrong email or password")
            if "email" in err_lower and "confirm" in err_lower:
                raise HTTPException(403, "Please confirm your email before logging in")
            if "disabled" in err_lower:
                raise HTTPException(403, "Email logins are disabled in Supabase settings")
            raise HTTPException(r.status_code, err)

        user = data.get("user", {})
        return {
            "success": True,
            "session": {
                "access_token": data.get("access_token"),
                "refresh_token": data.get("refresh_token"),
                "expires_in": data.get("expires_in"),
                "token_type": data.get("token_type", "bearer"),
            },
            "user": {
                "id": user.get("id"),
                "email": user.get("email"),
            },
        }


@router.get("/check")
async def check_supabase():
    """Health check for Supabase connectivity."""
    url = _base_url()
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            r = await client.get(
                f"{url}/auth/v1/settings",
                headers=_get_admin_headers(),
            )
            data = r.json()
            return {
                "reachable": True,
                "email_enabled": data.get("external", {}).get("email", False),
                "autoconfirm": data.get("mailer_autoconfirm", False),
                "signup_disabled": data.get("disable_signup", False),
            }
    except Exception as e:
        return {"reachable": False, "error": str(e)}
