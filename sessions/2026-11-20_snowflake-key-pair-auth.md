# 2026-11-20 — Snowflake key-pair authentication

**Goal:** Create a public/private key pair to attach to the Snowflake account (`HEMANTH`), so the pipeline can log in without a password.

### Done
1. Generated a 2048-bit RSA key pair with OpenSSL. The private key is in PKCS#8 format and unencrypted, which is the format Snowflake expects.
2. Stored the keys in the project root:
   - `rsa_key.p8`: private key. **Secret: never commit or share it.**
   - `rsa_key.pub`: public key.
3. Added `*.p8` and `rsa_key.pub` to `.gitignore`.
4. Public key fingerprint: `SHA256:5MwgJ9Y3ogxkC4WZu/mkvS477XQuZCyNl8JbSSpEvUQ=`
5. The user attached the public key to `HEMANTH`. `DESC USER` shows a matching `RSA_PUBLIC_KEY_FP`.
6. Rewrote `.env` in `KEY=value` format. It has these variables: `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_HOST`, `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD`, `SNOWFLAKE_AUTHENTICATOR`, `SNOWFLAKE_PRIVATE_KEY_PATH`, `SNOWFLAKE_PUBLIC_KEY_PATH` and `SNOWFLAKE_PUBLIC_KEY_FP`.
7. Installed `snowflake-connector-python` 5.2.0 into `.venv`. It is the `snowflake` optional dependency in `pyproject.toml`.
8. **Connection test passed.** Both key-pair (JWT) and password login work:
   - user `HEMANTH`, role `ACCOUNTADMIN`, warehouse `COMPUTE_WH`
   - account locator `DOB33746`, region `AWS_US_WEST_2`, Snowflake 10.42.103

### Pending
- [x] Attach the public key to the Snowflake user.
- [x] Switch the project's connection code to key-pair auth, reading the settings from `.env`. Done in [2026-11-20_snowflake-raw-landing](2026-11-20_snowflake-raw-landing.md) (`src/ci_scraper/snowflake_conn.py`).
- [ ] For GitHub Actions, store the contents of `rsa_key.p8` as a repository secret.
- [ ] Rotate the Snowflake password, because it was printed in the session output. Then remove `SNOWFLAKE_PASSWORD` from `.env`, since key-pair login works.
- [ ] Consider a dedicated service user with a smaller role for the pipeline, instead of running as `ACCOUNTADMIN`.

### Notes
- Account identifier is `EUJGYDO-WVB17180` (org-account format); the locator is `DOB33746`.
- Connection check script used: the `.env` values plus `snowflake.connector.connect(account, user, authenticator="SNOWFLAKE_JWT", private_key_file="rsa_key.p8")`.
