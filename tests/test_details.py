import unittest
from unittest.mock import MagicMock, patch

from pyzill import ZillowBlockedError
from pyzill import details


def response(status_code=200, text="", payload=None):
    result = MagicMock()
    result.status_code = status_code
    result.text = text
    result.content = text.encode()
    result.raise_for_status.return_value = None
    result.json.return_value = payload or {}
    return result


class PriceHistoryFallbackTests(unittest.TestCase):
    @patch("pyzill.details._price_history_from_graphql")
    @patch("pyzill.details.parse_body_home")
    @patch("pyzill.details.requests.Session")
    def test_home_url_fills_missing_price_history(
        self, session_type, parse_body, graphql_history
    ):
        session = MagicMock()
        session.get.return_value = response(text="<html>listing</html>")
        session_type.return_value = session
        parse_body.return_value = {
            "zpid": 6939879,
            "listingMetadata": {"canShowPriceHistory": True},
        }
        graphql_history.return_value = [{"event": "Sold", "price": 100}]

        data = details.get_from_home_url(
            "https://www.zillow.com/homedetails/example/6939879_zpid/"
        )

        self.assertEqual(data["priceHistory"], [{"event": "Sold", "price": 100}])
        graphql_history.assert_called_once()

    def test_graphql_fallback_returns_history(self):
        session = MagicMock()
        session.get.return_value = response(
            payload={
                "data": {
                    "property": {
                        "priceHistory": [{"event": "Listed for sale", "price": 500000}]
                    }
                }
            }
        )

        history = details._price_history_from_graphql(
            session, 6939879, "https://www.zillow.com/homedetails/example/6939879_zpid/"
        )

        self.assertEqual(history, [{"event": "Listed for sale", "price": 500000}])
        self.assertIn("variables=", session.get.call_args.args[0])

    def test_graphql_captcha_returns_no_history(self):
        session = MagicMock()
        session.get.return_value = response(status_code=403)

        self.assertEqual(
            details._price_history_from_graphql(
                session,
                6939879,
                "https://www.zillow.com/homedetails/example/6939879_zpid/",
            ),
            [],
        )


class CaptchaTests(unittest.TestCase):
    def test_detects_perimeterx_challenge(self):
        with self.assertRaises(ZillowBlockedError):
            details._raise_if_blocked(
                response(status_code=403, text="<title>px-captcha</title>")
            )

    def test_normal_response_is_allowed(self):
        details._raise_if_blocked(response(text="<html>property</html>"))


if __name__ == "__main__":
    unittest.main()
