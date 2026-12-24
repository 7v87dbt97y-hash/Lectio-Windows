"""Account-bound Lectio session renewal with secrets kept in macOS Keychain.

The browser login must establish the website account before enrolling a key.
Neither authentication writes nor key creation are retried. If Keychain is
unavailable, callers retain their normal interactive login flow.
"""
from __future__ import annotations

import asyncio
import copy
import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from lectio_core.lectio.lectio_mobile_api import AccountChanged, LectioAPIError, LectioMobileAPI, LoginRequired


class KeychainUnavailable(RuntimeError):
    """A deliberately non-diagnostic error: subprocess output can contain secrets."""


class KeychainDeclined(KeychainUnavailable):
    """The owner said no to Touch ID or the password (or did not answer): the saved login stays, unread."""


class AutologinError(LectioAPIError):
    pass


@dataclass(frozen=True)
class SessionRenewal:
    session_id: str = field(repr=False)
    autologin_key: str = field(repr=False)
    user: dict = field(repr=False)


def _account(school: str | int, user_id: int) -> tuple[str, str]:
    school_number = str(school)
    if not re.fullmatch(r"[1-9][0-9]{0,8}", school_number):
        raise ValueError("Ugyldigt Lectio-skolenummer.")
    if type(user_id) is not int or not 0 < user_id < 10**20:
        raise ValueError("Ugyldigt API-bruger-id.")
    return school_number, f"{school_number}:{user_id}"


def _secret(value) -> bool:
    return (isinstance(value, str) and 0 < len(value) <= 4096
            and all(33 <= ord(character) <= 126 for character in value))


class KeychainStore:
    """Run a fixed helper, sending secrets only through its private stdin pipe."""

    def __init__(self, helper_path: str | Path | None = None):
        self.helper_path = Path(helper_path) if helper_path is not None else (
            Path(__file__).resolve().parents[2] / "assets" / "lectio-keychain")

    def _call(self, operation: str, account: str, value: str | None = None):
        if operation not in {"get", "has", "set", "delete"}:
            raise ValueError("Ugyldig nøglehandling.")
        if not re.fullmatch(r"[1-9][0-9]{0,8}:[1-9][0-9]{0,19}", account):
            raise ValueError("Ugyldig Lectio-kontobinding.")
        if operation == "set" and not _secret(value):
            raise KeychainUnavailable("Lectio-nøglen kunne ikke gemmes sikkert.")
        payload = {"operation": operation, "account": account}
        if operation == "set":
            payload["value"] = value
        try:
            try:
                # Reading asks for Touch ID or the Mac's password first (assets/LectioKeychain.swift): time to answer.
                result = subprocess.run(
                    [str(self.helper_path)], input=json.dumps(payload), text=True,
                    capture_output=True, timeout=90 if operation == "get" else 10, check=False,
                )
            except subprocess.TimeoutExpired:
                if operation == "get":
                    raise KeychainDeclined("Lectio-login blev ikke åbnet.") from None
                raise
            if result.returncode or len(result.stdout) > 16384:
                raise ValueError()
            answer = json.loads(result.stdout)
            if isinstance(answer, dict) and operation == "get" and answer.get("ok") is False and answer.get("declined") is True:
                raise KeychainDeclined("Lectio-login blev ikke åbnet.")
            if not isinstance(answer, dict) or answer.get("ok") is not True:
                raise ValueError()
            if operation == "has":
                if not isinstance(answer.get("exists"), bool):
                    raise ValueError()
                return answer["exists"]
            if operation == "get":
                value = answer.get("value")
                if value is not None and not _secret(value):
                    raise ValueError()
                return value
            return True
        except KeychainDeclined:
            raise
        except Exception:
            raise KeychainUnavailable("macOS-nøglelageret er ikke tilgængeligt.") from None

    async def get(self, account: str) -> str | None:
        return await asyncio.to_thread(self._call, "get", account)

    async def has(self, account: str) -> bool:
        return await asyncio.to_thread(self._call, "has", account)

    async def set(self, account: str, value: str) -> bool:
        return await asyncio.to_thread(self._call, "set", account, value)

    async def delete(self, account: str) -> bool:
        return await asyncio.to_thread(self._call, "delete", account)


class AutologinManager:
    def __init__(self, helper_path: str | Path | None = None, *, keychain=None):
        self.keychain = keychain if keychain is not None else KeychainStore(helper_path)
        self._locks: dict[str, asyncio.Lock] = {}
        # Accounts whose owner said no to Touch ID or the password: not asked again while the app runs; the student
        # signs in to Lectio as usual instead.
        self._declined: set[str] = set()

    def _lock(self, account: str) -> asyncio.Lock:
        return self._locks.setdefault(account, asyncio.Lock())

    async def _post(self, request, school: str, method: str, payload: dict) -> dict:
        if method not in {"PostCreateAutologinKey", "PostRenewSession"}:
            raise ValueError("Ugyldig loginhandling.")
        response = None
        try:
            response = await request.post(
                f"https://www.lectio.dk/lectio/{school}/MobileApp/MobileAppApi.api/{method}",
                data=json.dumps(payload),
                headers={"Accept": "application/json", "Content-Type": "application/json"},
                timeout=15000, max_redirects=0, fail_on_status_code=False,
            )
            if response.status == 401 or 300 <= response.status < 400:
                raise LoginRequired("Log ind på Lectio igen.")
            if "application/json" not in response.headers.get("content-type", "").lower():
                raise AutologinError("Lectios loginsvar kunne ikke læses.")
            data = await response.json()
            if not isinstance(data, dict):
                raise AutologinError("Lectios loginsvar kunne ikke læses.")
            if data.get("Code") == "NotAuthenticated":
                raise LoginRequired("Log ind på Lectio igen.")
            if response.status != 200 or data.get("Code"):
                raise AutologinError("Lectio kunne ikke forny forbindelsen.")
            return data
        except LectioAPIError:
            raise
        except Exception:
            raise AutologinError("Lectio kunne ikke forny forbindelsen.") from None
        finally:
            if response is not None:
                try:
                    await response.dispose()
                except Exception:
                    pass

    async def enroll(self, request, school: str | int, user_id: int) -> bool:
        """Enroll only the authenticated API user; an existing key is retained."""
        school, account = _account(school, user_id)
        async with self._lock(account):
            try:
                # Only whether a key is saved: reading it would ask for Touch ID at every start.
                if await self.keychain.has(account):
                    return True
                api = LectioMobileAPI(request, school, expected_user_id=user_id)
                await api.current_user()
                data = await self._post(request, school, "PostCreateAutologinKey", {})
                key = data.get("AutologinKey")
                if not _secret(key):
                    return False
                # Enrollment is rare; recheck the shared browser identity before
                # binding its newly issued key to an account.
                await api.current_user(force=True)
                return bool(await self.keychain.set(account, key))
            except AccountChanged:
                raise
            except (KeychainUnavailable, LectioAPIError):
                return False

    async def renew(self, request, school: str | int, user_id: int) -> SessionRenewal | None:
        """Renew once, verify identity, rotate the secure key, then return secrets."""
        school, account = _account(school, user_id)
        async with self._lock(account):
            if account in self._declined:
                return None
            try:
                try:
                    key = await self.keychain.get(account)
                except KeychainDeclined:
                    self._declined.add(account)
                    return None
                if key is None:
                    return None
                data = await self._post(request, school, "PostRenewSession", {"AutologinKey": key})
                user = data.get("User")
                if not isinstance(user, dict) or type(user.get("UsrId")) is not int:
                    return None
                if user["UsrId"] != user_id:
                    await self._forget(account)
                    raise AccountChanged("Lectio-sessionen tilhører en anden bruger.")
                session, replacement = data.get("SessionId"), data.get("AutologinKey")
                if not _secret(session) or not _secret(replacement):
                    return None
                if not await self.keychain.set(account, replacement):
                    return None
                return SessionRenewal(session, replacement, copy.deepcopy(user))
            except AccountChanged:
                raise
            except LoginRequired:
                await self._forget(account)
                return None
            except (KeychainUnavailable, LectioAPIError):
                return None

    async def _forget(self, account: str) -> bool:
        try:
            return bool(await self.keychain.delete(account))
        except KeychainUnavailable:
            return False

    async def forget(self, school: str | int, user_id: int, *, strict: bool = False) -> bool:
        """Delete the account's key. strict (logout): a Keychain that could not be reached raises KeychainUnavailable,
        so the student can be told the key is still on the Mac; otherwise that counts as nothing deleted."""
        _, account = _account(school, user_id)
        async with self._lock(account):
            if strict:
                return bool(await self.keychain.delete(account))
            return await self._forget(account)
