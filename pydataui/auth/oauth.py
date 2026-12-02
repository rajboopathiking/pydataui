"""Built-in OAuth2 / OIDC providers for PyDataUI authentication."""
from __future__ import annotations

from typing import Any, Dict, Optional
from urllib.parse import urlencode


class OAuthProvider:
    """Base OAuth2 / OpenID Connect provider adapter."""

    def __init__(
        self,
        name: str,
        client_id: str,
        client_secret: str,
        authorize_url: str,
        token_url: str,
        userinfo_url: str,
        *,
        scope: str = "openid email profile",
        redirect_uri: Optional[str] = None,
        label: Optional[str] = None,
        extra_authorize_params: Optional[Dict[str, str]] = None,
    ) -> None:
        self.name = str(name).strip().lower()
        self.client_id = str(client_id)
        self.client_secret = str(client_secret)
        self.authorize_url = authorize_url
        self.token_url = token_url
        self.userinfo_url = userinfo_url
        self.scope = scope
        self.redirect_uri = redirect_uri
        self.label = label or self.name.replace("-", " ").title()
        self.extra_authorize_params = dict(extra_authorize_params or {})

    def build_authorize_url(self, state: str, redirect_uri: str) -> str:
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri or redirect_uri,
            "response_type": "code",
            "scope": self.scope,
            "state": state,
        }
        params.update(self.extra_authorize_params)
        sep = "&" if "?" in self.authorize_url else "?"
        return f"{self.authorize_url}{sep}{urlencode(params)}"

    def normalize_profile(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        sub = str(raw.get("sub") or raw.get("id") or raw.get("email") or raw.get("login") or "")
        email = str(raw.get("email") or "").strip()
        username = str(
            raw.get("preferred_username") or raw.get("login") or (email.split("@")[0] if email else "") or sub
        ).strip()
        return {
            "provider": self.name,
            "subject": sub,
            "email": email,
            "username": username,
            "name": str(raw.get("name") or username),
            "avatar": str(raw.get("picture") or raw.get("avatar_url") or ""),
        }

    async def exchange_code(
        self,
        code: str,
        redirect_uri: str,
        *,
        http_client: Any = None,
    ) -> Dict[str, Any]:
        import httpx

        target_redirect = self.redirect_uri or redirect_uri
        payload = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": code,
            "redirect_uri": target_redirect,
            "grant_type": "authorization_code",
        }
        async def _run(client):
            tok_resp = await client.post(
                self.token_url,
                data=payload,
                headers={"Accept": "application/json"},
            )
            tok_resp.raise_for_status()
            tok_data = tok_resp.json()
            access_token = tok_data.get("access_token")
            if not access_token:
                raise ValueError(f"OAuth provider '{self.name}' returned no access_token")
            ui_resp = await client.get(
                self.userinfo_url,
                headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
            )
            ui_resp.raise_for_status()
            return self.normalize_profile(ui_resp.json())

        if http_client is not None:
            return await _run(http_client)
        async with httpx.AsyncClient(timeout=10.0) as client:
            return await _run(client)


class GitHubOAuth(OAuthProvider):
    """Preconfigured GitHub OAuth2 login provider."""

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        *,
        redirect_uri: Optional[str] = None,
        scope: str = "read:user user:email",
        label: str = "GitHub",
    ) -> None:
        super().__init__(
            name="github",
            client_id=client_id,
            client_secret=client_secret,
            authorize_url="https://github.com/login/oauth/authorize",
            token_url="https://github.com/login/oauth/access_token",
            userinfo_url="https://api.github.com/user",
            scope=scope,
            redirect_uri=redirect_uri,
            label=label,
        )


class GoogleOAuth(OAuthProvider):
    """Preconfigured Google OpenID Connect login provider."""

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        *,
        redirect_uri: Optional[str] = None,
        scope: str = "openid email profile",
        label: str = "Google",
    ) -> None:
        super().__init__(
            name="google",
            client_id=client_id,
            client_secret=client_secret,
            authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
            token_url="https://oauth2.googleapis.com/token",
            userinfo_url="https://openidconnect.googleapis.com/v1/userinfo",
            scope=scope,
            redirect_uri=redirect_uri,
            label=label,
            extra_authorize_params={"access_type": "online", "prompt": "select_account"},
        )


class OIDCProvider(OAuthProvider):
    """Generic OpenID Connect / SSO provider (Okta, Auth0, Keycloak, Microsoft Entra)."""

    def __init__(
        self,
        name: str,
        client_id: str,
        client_secret: str,
        *,
        issuer: Optional[str] = None,
        authorize_url: Optional[str] = None,
        token_url: Optional[str] = None,
        userinfo_url: Optional[str] = None,
        scope: str = "openid email profile",
        redirect_uri: Optional[str] = None,
        label: Optional[str] = None,
    ) -> None:
        base = (issuer or "").rstrip("/")
        if not (authorize_url and token_url and userinfo_url) and not base:
            raise ValueError("OIDCProvider requires either 'issuer' or explicit authorize_url/token_url/userinfo_url.")
        super().__init__(
            name=name,
            client_id=client_id,
            client_secret=client_secret,
            authorize_url=authorize_url or f"{base}/authorize",
            token_url=token_url or f"{base}/oauth/token",
            userinfo_url=userinfo_url or f"{base}/userinfo",
            scope=scope,
            redirect_uri=redirect_uri,
            label=label,
        )
