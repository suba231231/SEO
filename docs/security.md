# Security Notes

## Implemented Controls
1. **SSRF Protection (`backend/app/security/ssrf.py`)**:
   - Allows only `http`/`https` on ports `80`/`443`; rejects URL credentials.
   - Blocks loopback, private, link-local, multicast, reserved, CGNAT, and cloud metadata IPs (`169.254.169.254`, `100.100.100.200`, `fd00:ec2::254`, IPv4-mapped IPv6).
   - Pins connection to the validated IP with `Host` and TLS `sni_hostname` to prevent DNS rebinding.
   - Re-validates every redirect (max 5). Local test sites require explicit `TEST_ALLOWLIST_ENABLED=true` (off by default).
2. **Resource & Parser Limits**:
   - 5 MB response cap enforced while streaming and after `gzip`/`deflate` decompression.
   - `defusedxml` for sitemaps (XXE and entity expansion disabled).
3. **Application & AI Safety**:
   - Argon2id password hashing, `HttpOnly`/`SameSite=Lax` cookies, double-submit CSRF, sliding-window login rate limits, ownership checks on every project/site/crawl/issue/brief.
   - Untrusted crawled text wrapped in `<UNTRUSTED_DATA>` tags; LLM has zero tool/shell/DB/network access.
   - HTML reports escape all crawled strings (`html.escape`); CSV exports neutralize formula prefixes (`=`, `+`, `-`, `@`); PDF generation is network-isolated.

## Security Scan Results (Real Runs)
- **`bandit -r backend/app -ll`**: `0` Medium/High issues across `5,368` lines of code.
- **`pip-audit`**: `No known vulnerabilities found`.
- **SSRF & App Security Tests**: All 31 security tests in `backend/tests/security/` and `backend/tests/integration/test_phase1_auth_and_access.py` pass.
