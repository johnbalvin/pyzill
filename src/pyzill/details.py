from typing import Any
from curl_cffi import requests
from pyzill.parse import parse_body_home,parse_body_deparments
from pyzill.exceptions import ZillowBlockedError
from json import dumps
from urllib.parse import urlencode


PROPERTY_QUERY_HASH = "f067bfaa3668be5e0d18ff05cf7a7dfb41ee11d1c6b49e51a1ba0a4c163a1f56"

headers = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
    "Accept-Language": "en",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Sec-Ch-Ua": '"Chromium";v="152", "Google Chrome";v="152", "Not?A_Brand";v="99"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Windows"',
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/152.0.0.0 Safari/537.36",
}


def _raise_if_blocked(response) -> None:
    body = response.text or ""
    if response.status_code in (403, 429) or "px-captcha" in body or "Access to this page has been denied" in body:
        raise ZillowBlockedError(
            "Zillow returned a captcha/bot challenge. Use a residential proxy or an "
            "authenticated session cookie; fresh datacenter IPs are frequently blocked."
        )


def _price_history_from_graphql(session, zpid: int, home_url: str) -> list[dict[str, Any]]:
    extensions = {
        "persistedQuery": {
            "version": 1,
            "sha256Hash": PROPERTY_QUERY_HASH,
        }
    }
    variables = {
        "zpid": zpid,
        "platform": "DESKTOP_WEB",
        "formType": "OPAQUE",
        "contactFormRenderParameter": {
            "zpid": zpid,
            "platform": "desktop",
            "isDoubleScroll": True,
        },
        "skipCFRD": False,
    }
    query = urlencode(
        {
            "extensions": dumps(extensions, separators=(",", ":")),
            "variables": dumps(variables, separators=(",", ":")),
        }
    )
    graphql_headers = {
        "Accept": "*/*",
        "Accept-Language": "en",
        "Cache-Control": "no-cache",
        "client-id": "for-sale-sub-app-browser-client",
        "content-type": "application/json",
        "Pragma": "no-cache",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-origin",
        "x-enabled-listings-flag": "restricted",
        "x-z-enable-oauth-conversion": "true",
        "User-Agent": headers["User-Agent"],
        "Referer": home_url,
    }
    try:
        response = session.get(
            f"https://www.zillow.com/graphql/?{query}",
            headers=graphql_headers,
            impersonate="chrome",
        )
        if response.status_code in (403, 429):
            return []
        response.raise_for_status()
        payload = response.json()
        property_data = ((payload.get("data") or {}).get("property") or {})
        history = property_data.get("priceHistory")
        return history if isinstance(history, list) else []
    except (ValueError, requests.RequestException):
        return []

def get_from_home_id(
    property_id: int, proxy_url: str | None = None
) -> dict[str, Any]:
    """Scrape data for property based on property ID from zillow

    Args:
        property_id (int): ID for any property from zillow
        proxy_url (str | None, optional): proxy URL for masking the request. Defaults to None.

    Returns:
        dict[str, Any]: parsed property information
    """
    home_url = f"https://www.zillow.com/homedetails/any-title/{property_id}_zpid/"
    data = get_from_home_url(home_url, proxy_url)
    return data

def get_from_deparment_id(
    deparment_id: str, proxy_url: str | None = None
) -> dict[str, Any]:
    """Scrape data for property based on deparment ID from zillow

    Args:
        property_id (int): ID for any property from zillow
        proxy_url (str | None, optional): proxy URL for masking the request. Defaults to None.

    Returns:
        dict[str, Any]: parsed property information
    """
    
    home_url = f"https://www.zillow.com/apartments/texas/the-lennox/{deparment_id}"
    proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None
    response = requests.get(url=home_url, headers=headers, proxies=proxies, impersonate="chrome")
    _raise_if_blocked(response)
    data = parse_body_deparments(response.content)
    return data

def get_from_deparment_url(
    deparment_url: int, proxy_url: str | None = None
) -> dict[str, Any]:
    """Scrape data for property based on deparment ID from zillow

    Args:
        property_id (int): ID for any property from zillow
        proxy_url (str | None, optional): proxy URL for masking the request. Defaults to None.

    Returns:
        dict[str, Any]: parsed property information
    """
    proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None
    response = requests.get(url=deparment_url, headers=headers, proxies=proxies, impersonate="chrome")
    _raise_if_blocked(response)
    data = parse_body_deparments(response.content)
    return data

def get_from_home_url(home_url: str, proxy_url: str | None = None) -> dict[str, Any]:
    """Scrape given URL and parse home detail

    Args:
        home_url (str): URL for the property
        proxy_url (str | None, optional): proxy URL for masking the request. Defaults to None.

    Returns:
        dict[str, Any]: parsed property information
    """
    proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None
    session = requests.Session()
    try:
        response = session.get(
            url=home_url,
            headers=headers,
            proxies=proxies,
            impersonate="chrome",
        )
        _raise_if_blocked(response)
        response.raise_for_status()
        data = parse_body_home(response.content)
        if not data.get("priceHistory"):
            zpid = data.get("zpid")
            can_show = ((data.get("listingMetadata") or {}).get("canShowPriceHistory"))
            if isinstance(zpid, int) and can_show is not False:
                history = _price_history_from_graphql(session, zpid, home_url)
                if history:
                    data["priceHistory"] = history
    finally:
        session.close()
    return data
