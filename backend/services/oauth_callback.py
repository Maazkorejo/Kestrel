# FIXES: oauth.py (line 197)
#   The OAuth callback embedded the provider's display_name directly into HTML,
#   and used json.dumps(profile) inside a <script> element. json.dumps does not
#   escape "</", so a profile name containing "</script><script>...` can break
#   out of the script context and execute in the app's local origin.
#
# WIRE-IN:
#   Replace your callback HTML-building function with render_oauth_callback_html()
#   below. Two independent fixes are applied:
#     1. The JSON payload is embedded in a non-executable <script type="application/json">
#        tag and parsed client-side with JSON.parse — this makes it inert as HTML/JS
#        even if it contains "</script>" sequences.
#     2. Any value also interpolated directly into HTML (not just the JSON blob)
#        is HTML-escaped with `html.escape`.

from __future__ import annotations

import html
import json


def _safe_json_for_script_tag(data: dict) -> str:
    """Escape '</' so a value like '</script>' inside the JSON payload can't
    terminate the surrounding <script> element early. This is the standard,
    widely-recommended mitigation for embedding JSON in HTML (used by e.g.
    Django's `json_script` and similar helpers).
    """
    raw = json.dumps(data)
    return raw.replace("</", "<\\/")


def render_oauth_callback_html(profile: dict, display_name: str) -> str:
    safe_display_name = html.escape(display_name, quote=True)
    safe_json = _safe_json_for_script_tag(profile)

    return f"""<!DOCTYPE html>
<html>
<head><title>Signing you in…</title></head>
<body>
  <p>Welcome, {safe_display_name}. Completing sign-in…</p>

  <script id="oauth-profile-data" type="application/json">{safe_json}</script>
  <script>
    (function () {{
      var raw = document.getElementById('oauth-profile-data').textContent;
      var profile = JSON.parse(raw);
      // Hand off to the opener window / Electron bridge as before,
      // but now `profile` is guaranteed to have been through JSON.parse,
      // never through direct HTML/script interpolation.
      if (window.opener) {{
        window.opener.postMessage({{ type: 'oauth-profile', profile: profile }}, window.location.origin);
        window.close();
      }}
    }})();
  </script>
</body>
</html>"""


if __name__ == "__main__":
    # Self-test: a malicious display name / profile field should not break out.
    evil_profile = {
        "name": '</script><script>alert(document.cookie)</script>',
        "email": "attacker@example.com",
    }
    out = render_oauth_callback_html(evil_profile, evil_profile["name"])
    assert "<script>alert(document.cookie)</script>" not in out, "XSS payload not neutralized!"
    assert "&lt;/script&gt;" in out or "<\\/script>" in out
    print("OK: oauth_callback.py self-test passed")
