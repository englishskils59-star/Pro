# WDI local authentication — Windows hosting

Application: `D:\All pro\Wadi project\Wadi Visit`.
Business data: unchanged in `D:\Pro\data`.
Authentication: `%LOCALAPPDATA%\WDIAnalytics\auth\accounts.sqlite3`.
Never share the authentication directory, place it in static/, or commit its contents.
The directory ACL must allow the Windows host account and SYSTEM only.

## Starting and restoring service
Keep the existing command and LAN settings:

    python -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501 --browser.gatherUsageStats false

Use the existing Wadi launcher. Stop/restart only this application. To avoid shutdown on closing a terminal, use the existing launcher or a Windows Scheduled Task under the same Windows account. Configure the task to start at logon, restart on failure, and use the project as its working directory. A different service account has a different LOCALAPPDATA; explicitly set WDI_AUTH_DIR to the private auth directory only when configuring that account and its ACL.

## First account and passwords
The initial Admin is generated locally with a random temporary password. The one-time local file `first-admin.txt` in the private authentication directory contains its credentials. Change the temporary password on first login; the app prevents analytics and administration until this is done. Delete the one-time file after obtaining the credentials. No password is included in application source or shared frontend files.
For an empty authentication database only, `python tools/setup_admin.py` interactively initializes the first Admin without passwords in shell arguments. Do not recreate or delete a production database to reset a password; another Admin can reset it from administration.

## Sessions
Sessions are server-side and hashed at rest. Closing/reloading a browser can require a new login; no persistent authentication cookie or browser-stored token is used. Language preference alone uses the existing localStorage key. Sessions expire after eight hours or thirty minutes without an application action. A background check every thirty seconds removes revoked/expired access from the displayed session. A disabled account, password reset, or role reassignment invalidates all its sessions immediately on the server. Every protected action revalidates permissions independently. Already viewed or downloaded data cannot be recalled.

## Roles and permissions
Admin manages accounts and fixed/custom roles. The built-in Admin is protected against losing administration; use custom roles for limited administrators/operators. User-specific explicit allow/deny overrides the role; a page.view grant is required for any action on that page. No PDF permissions exist because the application has no PDF export. Import requires both data.import and data.modify because it persists central business data. Engine-rule changes, merges, global deletions, and configuration remain Admin-only as proposed. Every authorized user uses the same central dataset without RLS.

## Export transport
Excel bytes and workbook formatting are unchanged. The authorized export button sends the existing bytes over the authenticated Streamlit session and triggers a browser Blob download. It creates no public /media/ report URL. Reusing guessed old HTTP report URLs cannot produce newly exported workbooks. A denied export never sends workbook bytes to the browser. Browser save/copy of already authorized visible data is not a security boundary.

## LAN, firewall, stable address, HTTPS
Existing address 0.0.0.0 and port 8501 are retained. Access via the host's approved LAN name/IP and :8501. Use DHCP reservation or an internal DNS name managed by company IT. Do not add router port forwarding or expose to the internet.
No Windows Firewall rules, IP configuration, startup flags, certificates, or reverse proxy were changed by this implementation. Have IT restrict inbound TCP 8501 to the required company subnet and the correct Private/Domain profile. Determine the real subnet and existing firewall rule before editing; do not blindly add an unrestricted allow rule.
HTTP does not encrypt credentials. Before team LAN use, configure the company's trusted internal HTTPS certificate/reverse proxy, including WebSocket support. Keep the Streamlit process and business port as-is; proxy/Firewall changes require separate deployment approval and a real internal hostname/certificate. Trust forwarded headers only from the approved proxy. This implementation does not claim HTTPS is enabled. No authentication cookie is introduced; if a future persistent cookie is added, it must be HttpOnly, Secure over HTTPS, and use appropriate SameSite.

## Authentication backup
Use SQLite's backup API (`sqlite3.Connection.backup`) to copy accounts.sqlite3 to a private backup location while running, or stop the app and copy the database. Also back up activation.json and the deployed auth code/config. Auth backups contain sensitive account hashes and audit data: restrict ACLs and avoid the shared business folder. No business schema is migrated.
To restore, stop this application, back up its current private auth directory, restore the private database/config from a known backup, remove all rows from sessions so restored tokens cannot be reused, then restart under the original Windows account. Keep business records untouched.

## Rollback
The pre-implementation backup is recorded in backups/latest_auth.txt. Stop Wadi Visit. Restore app.py, localization.py, portal_design.py, translations.en.json from that backup and restart with the original command. This returns the prior open-access application, so do this only as an intentional administrative rollback. New auth files can remain unused. Business data was not changed by authentication integration.
