# Security Architecture and Current Controls

Kestrel is a local desktop development tool. The backend must bind to loopback and must not be exposed to a network. Its API is not a hosted multi-tenant service.

## Implemented controls

- Python static analysis parses source with `ast`; static analysis does not execute submitted code.
- Dynamic simulation runs only when Docker is available. It has no host-Python fallback. A Docker error or missing daemon results in an unavailable response.
- Workspace file APIs accept only paths relative to the selected workspace and reject parent traversal and symlinks that resolve outside that root.
- Routes that access or mutate local resources require a valid local bearer session. Guest sessions are local, short-lived sessions with limited profile data.
- OAuth state is random, time-limited, provider-bound, and consumed on callback. OAuth profile data is obtained from the provider exchange; caller-supplied profile login is disabled.
- CORS is limited to local development and desktop origins. Request bodies are capped by middleware, and source scan models have per-input limits.
- Passwords are stored as salted PBKDF2 hashes. User configuration is stored under the OS user configuration directory; database/cache data is stored under user application data.
- Secret redaction includes common token formats and PEM private-key blocks before code is sent to an external model.

## Limitations

- Local bearer tokens are stored by the frontend in local storage. Treat the local user account and browser profile as trusted; a same-origin script injection can access tokens.
- Static secret patterns cannot identify every credential format. Review code and rotate any credential that may have been exposed.
- Docker isolation depends on the installed Docker runtime and host configuration. Kestrel refuses to execute submitted code if Docker is unavailable.
- Source scanning and workspace discovery are bounded, but not every language or dependency manifest has a security analyzer. Workspace scans report when the file cap truncates results.
- Network encryption is not applicable to loopback desktop traffic. If deploying remotely, add TLS, external authentication, request rate limiting, and a reviewed production deployment boundary first.

## Not provided

Kestrel does not currently provide a distributed rate limiter, a hard parser process timeout, an enforced no-training guarantee for external AI services, production OAuth PKCE, or a guarantee that third-party provider logs are disabled. Do not describe these as enforced controls.
