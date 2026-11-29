# Security and Privacy Rules

## Secrets and configuration

- `.secrets/.env` is local sensitive configuration. Never print, copy into documentation, commit, or include its real values in generated artifacts.
- Use `.secrets/.env.example` for safe configuration examples. Keep placeholders non-functional.
- Never hard-code production credentials, JWT secrets, bank account details, or administrator passwords.
- Production must use a strong, unique `SECRET_KEY`, a production database URL, and `DEBUG=false`.

## Authentication and authorization

- Passwords must be hashed with the existing password-hashing abstraction; never store or log plaintext passwords.
- Protect customer and administrative endpoints with the existing authentication dependencies.
- Enforce administrator-only operations server-side with `require_admin`; hiding controls in the UI is not authorization.
- Registration must assign the ordinary `user` role. Do not allow clients to choose their role.
- Do not introduce default credentials, backdoors, token bypasses, or debug authentication shortcuts.
- Validate token claims and reject expired, malformed, inactive-user, or invalid-user sessions.

## Input handling and browser safety

- Validate and constrain all request fields, including category, rating, quantity, price, address, and comment length.
- Product categories are exactly `sport` and `casual`.
- Reviews are plain text. Do not add review file uploads. Escape untrusted content at the output boundary and do not render it as raw HTML.
- Prevent XSS by avoiding unsafe HTML sinks such as assigning user-controlled strings to `innerHTML`.
- Do not trust frontend validation; repeat all security- and business-critical checks in the backend.

## Commerce integrity

- Check product activity and stock on the server during checkout. Prevent duplicate product lines or inconsistent totals.
- Derive prices from database product records; never trust a client-submitted total or unit price.
- Keep payment status separate from checkout creation. A transfer instruction is not proof of payment.
- Restrict order status and tracking changes to authorized administrators and validate status transitions where workflow rules are introduced.
- Avoid exposing another customer's shipping address, order contents, or personal profile to ordinary users.

## Deployment posture

- Use HTTPS through a properly configured reverse proxy in production.
- Apply rate limiting and operational monitoring at the deployment boundary.
- Back up PostgreSQL and protect backups as sensitive data.
- Use a secret manager or deployment secret facility rather than shipping a real `.env` file.
- Review cookie flags, CORS, trusted hosts, proxy headers, and security headers before exposing the service publicly; configure them according to the actual deployment topology.
