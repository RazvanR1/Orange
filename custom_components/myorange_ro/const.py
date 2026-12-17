"""Constants for My Orange România."""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "myorange_ro"

CONF_REFRESH_TOKEN = "refresh_token"
CONF_SCAN_HOURS = "scan_hours"
DEFAULT_SCAN_HOURS = 1
SCAN_INTERVAL = timedelta(hours=DEFAULT_SCAN_HOURS)

BASE_URL = "https://www.orange.ro"
TOKEN_PATH = "/accounts/token"
USER_INFO_PATH = "/accounts/v3/userInfo"
SUBSCRIBERS_PATH = "/myaccount/api/v5/subscribers"
INVOICE_INFO_PATH = "/myaccount/api/v5/invoice/{profile_id}/{msisdn}/invoiceInfo"
LEGACY_API = "https://www.orange.ro/myaccount/api/v4"

# Public client of the MyOrange Android app (same login the app uses).
# Client values taken from pant3ras/ha-orange-ro and HAForgeLabs/utilitati_romania (MIT).
CLIENT_ID = "07f501ee-3d7f-4eed-848c-658be314219c"
CLIENT_SECRET = "cDlicFa9aaRETjgU9tDk6azeyUaBMAheQTfS"
SCOPE = (
    "oauth.userinfo.extended myaccountb2c.access asyncchat.read "
    "eshopb2c.place_order eshopb2c.read_offers openid"
)
APP_UA = "myorange_android okhttp/4.12.0"
APP_VERSION = "10.10.11"
WEB_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

UNLIMITED = "-1"
