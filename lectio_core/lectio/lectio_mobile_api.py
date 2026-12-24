"""Small, read-only Lectio mobile API client for an app-owned Playwright session.

Use LectioMobileAPI(browser.context.request, "577") after the existing app's
normal browser login. No personal cookies, credentials or persistent state are
included in this file. The running app is not modified by this module.
"""
from __future__ import annotations

import asyncio
import copy
import re
import time
from datetime import date
from urllib.parse import urlencode

from lectio_core.foundation.public_errors import transient_request_error, NETWORK_MESSAGE

ORIGIN = "https://www.lectio.dk"


class LectioAPIError(RuntimeError):
    """An error whose message does not include authentication material."""


class LoginRequired(LectioAPIError):
    pass


class AccountChanged(LectioAPIError):
    pass


class LectioMobileAPI:
    """Uses the cookie jar of the supplied Playwright APIRequestContext.

    In the app, pass browser.context.request. expected_user_id is the API's
    User.UsrId from a previously verified login, NOT the website's elevid.
    school_number is the URL's LectioAfdNo, NOT the response's User.SchoolId.
    Keep the existing website-based AccountBinding verification as well.

    Reuse a client within one operation to coalesce identity checks. Its small
    in-memory identity cache belongs to this request context only: discard the
    client when login, profile or browser context changes. ``force=True`` on
    current_user explicitly revalidates the server identity.
    """
    def __init__(self, request, school_number: str | int, *, expected_user_id: int | None = None,
                 identity_ttl: float = 5.0):
        school = str(school_number)
        if not re.fullmatch(r"[1-9][0-9]{0,8}", school):
            raise ValueError("Ugyldigt Lectio-skolenummer.")
        if expected_user_id is not None and (type(expected_user_id) is not int or expected_user_id <= 0):
            raise ValueError("Ugyldigt API-bruger-id.")
        if (not isinstance(identity_ttl, (int, float)) or isinstance(identity_ttl, bool)
                or not 0 <= identity_ttl <= 30):
            raise ValueError("Ugyldig levetid for identitetskontrol.")
        self.request = request
        self.school_number = school
        self.expected_user_id = expected_user_id
        self.school_root = f"{ORIGIN}/lectio/{school}"
        self.api_root = f"{self.school_root}/MobileApp/MobileAppApi.api/"
        self.identity_ttl = float(identity_ttl)
        self._user = None
        self._user_checked = 0.0
        self._user_lock = asyncio.Lock()

    def invalidate_identity(self):
        """Forget the operation's identity after login/session changes."""
        self._user = None
        self._user_checked = 0.0

    def login_url(self, login_type: str = "mitId") -> str:
        """Normal website login returning to the app-owned browser, not an OS URI."""
        if login_type not in ("mitId", "brugernavn"):
            raise ValueError("Ukendt loginform.")
        return self.school_root + "/login.aspx?" + urlencode({
            "type": login_type, "prevurl": "forside.aspx"
        })

    async def _get_response(self, method: str, params: dict | None = None):
        # Retry only idempotent reads, once. Authentication and malformed data
        # are not transport failures, and asyncio cancellation must propagate.
        timeouts = (15000, 15000) if method in {"GetCurrentUser", "GetNavigation", "GetSkemaDays"} else (15000,)
        for attempt, timeout in enumerate(timeouts):
            last_attempt = attempt == len(timeouts) - 1
            try:
                response = await self.request.get(
                    self.api_root + method, params=params,
                    headers={"Accept": "application/json", "Cache-Control":"no-cache", "Pragma":"no-cache"},
                    timeout=timeout, max_redirects=0, fail_on_status_code=False,
                )
            except Exception as error:
                if last_attempt or not transient_request_error(error):
                    self.invalidate_identity()
                    # Transport errors may contain cookies and callback URLs.
                    raise LectioAPIError(NETWORK_MESSAGE) from None
            else:
                if last_attempt or response.status not in (502, 503, 504):
                    return response
                await self._dispose(response)
            await asyncio.sleep(.4)

    @staticmethod
    async def _dispose(response):
        try:
            await response.dispose()
        except Exception:
            # A closed request context should not replace the useful error.
            pass

    async def _read(self, method: str, params: dict | None = None) -> dict:
        if method not in {"GetCurrentUser", "GetNavigation", "GetSkemaDays"}:
            raise ValueError("API-metoden er ikke understøttet af denne læseklient.")
        response = await self._get_response(method, params)
        try:
            if response.status == 401 or 300 <= response.status < 400:
                raise LoginRequired("Log ind på Lectio igen.")
            is_json = "application/json" in response.headers.get("content-type", "").lower()
            data = None
            if is_json:
                try:
                    data = await response.json()
                except Exception:
                    if response.status == 200:
                        raise LectioAPIError("Lectios svar kunne ikke læses.") from None
            # Lectio also returns Code/Message on unsuccessful HTTP responses.
            # Never expose arbitrary server messages containing request data.
            if isinstance(data, dict) and data.get("Code") == "NotAuthenticated":
                raise LoginRequired("Log ind på Lectio igen.")
            if response.status != 200:
                raise LectioAPIError(f"Lectio svarede med HTTP {response.status}.")
            if not is_json:
                raise LectioAPIError("Lectio returnerede ikke JSON.")
            if not isinstance(data, dict):
                raise LectioAPIError("Lectio returnerede et uventet svar.")
            expected_field = {"GetCurrentUser":"User", "GetNavigation":"Tabs", "GetSkemaDays":"Days"}[method]
            if data.get("Code") and expected_field not in data:
                raise LectioAPIError("Lectio kunne ikke gennemføre forespørgslen. Prøv igen om lidt.")
            return data
        except BaseException:
            self.invalidate_identity()
            raise
        finally:
            await self._dispose(response)

    async def current_user(self, *, force: bool = False) -> dict:
        async with self._user_lock:
            if not force and self._user is not None and time.monotonic() - self._user_checked < self.identity_ttl:
                return copy.deepcopy(self._user)
            self.invalidate_identity()
            data = await self._read("GetCurrentUser")
            user = data.get("User")
            if not isinstance(user, dict) or type(user.get("UsrId")) is not int or user["UsrId"] <= 0:
                raise LectioAPIError("Lectio kunne ikke bekræfte brugeridentiteten.")
            if self.expected_user_id is not None and user["UsrId"] != self.expected_user_id:
                raise AccountChanged("Lectio-sessionen tilhører en anden bruger.")
            self._user = copy.deepcopy(user)
            self._user_checked = time.monotonic()
            return copy.deepcopy(user)

    async def navigation(self) -> dict:
        await self.current_user()
        data = await self._read("GetNavigation")
        if (not isinstance(data.get("Tabs"), list) or any(not isinstance(tab, dict) for tab in data["Tabs"])
                or ("MoreItems" in data and (not isinstance(data["MoreItems"], list)
                    or any(not isinstance(item, dict) for item in data["MoreItems"])))):
            raise LectioAPIError("Lectio returnerede en ugyldig navigation.")
        return data

    async def skema_days(self, from_date: date, day_count: int = 7) -> list[dict]:
        if type(from_date) is not date:
            raise ValueError("Brug en datetime.date som startdato.")
        if type(day_count) is not int or not 1 <= day_count <= 31:
            raise ValueError("Vælg mellem 1 og 31 dage.")
        await self.current_user()
        data = await self._read("GetSkemaDays", {
            "fromDate": from_date.isoformat() + "T00:00:00", "dayCount": day_count
        })
        days = data.get("Days")
        if not isinstance(days, list) or any(not isinstance(day, dict) for day in days):
            raise LectioAPIError("Lectio returnerede et ugyldigt skema.")
        return days
