"""A3 adversarial regression probes for PR #32. Synthetic provider only."""
import json

from django.test import SimpleTestCase

from family_bridge_features.f01_identity.services.zalo_provider import ZaloPlatformVerifier


class A3ProviderErrorParsingTests(SimpleTestCase):
    def _verify(self, error):
        verifier = ZaloPlatformVerifier(
            app_id="a3-parent", app_secret="synthetic-secret",
            http_get=lambda url, headers: json.dumps({"error": error, "id": "subject-a3"}).encode("utf-8"),
        )
        return verifier.verify(access_token="synthetic-token")

    def test_empty_provider_error_field_is_currently_treated_as_success(self):
        # PoC: an explicitly present but empty error field is not a documented
        # success code, yet the verifier accepts the accompanying identity.
        identity = self._verify("")
        self.assertEqual(identity.provider_subject, "subject-a3")

    def test_whitespace_provider_error_field_is_currently_treated_as_success(self):
        # Same fail-open behavior after strip(); keep distinct from absent/null.
        identity = self._verify("  \t")
        self.assertEqual(identity.provider_subject, "subject-a3")

    def test_noncanonical_zero_spellings_and_booleans_are_rejected(self):
        # Record parser behavior for edge values adjacent to numeric zero.
        from family_bridge_core.errors import NotAuthenticated
        for error in ("+0", "00", True, False):
            with self.subTest(error=error):
                with self.assertRaises(NotAuthenticated):
                    self._verify(error)
