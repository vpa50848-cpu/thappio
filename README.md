# Thappio

## 1. Supabase
Create a project, run `schema.sql` in the SQL Editor, then copy the **Transaction pooler** connection string (port 6543).

## 2. Vercel
Push this folder to a private GitHub repo and import it in Vercel. Add every variable from `.env.example`, then deploy.
Sign in with ADMIN_USERNAME / ADMIN_PASSWORD (the admin is created on first sign-in), then use **Manage users**.

## 3. Scheduler
`vercel.json` pings the database daily. For a second scheduler, add GitHub secrets APP_URL and CRON_SECRET.
This keeps a free project active; it is not a data backup. Use Supabase backups or `pg_dump` for that.

## 4. Android / Play Store
The app is an installable web app, so package it as a Trusted Web Activity:
1. Open pwabuilder.com, enter your Vercel URL, choose Android, download the package (.aab). Keep the signing key safe.
2. Put the supplied `assetlinks.json` in `public/.well-known/` and redeploy. After the first upload, add the Play app signing SHA-256 fingerprint too.
3. Upload the .aab in Play Console with a privacy policy, screenshots and a test login for reviewers.
New personal developer accounts must run a closed test before going public; check the current tester requirement.

## Printing
Uses the Android / browser print dialog. The printer needs its print service or driver installed; choose the matching paper size, scale 100%, no margins.
Test one label first. Raw Bluetooth (ESC/POS, TSPL, ZPL) printing is not included.

## Self-maintenance
Keep the GitHub repo private. Add these Actions secrets: APP_URL, BACKUP_DATABASE_URL (Supabase **Session pooler**, port 5432) and BACKUP_PASSWORD (store a copy outside GitHub). The CRON_SECRET GitHub secret is no longer needed.
- Health check every 6 hours; turn on GitHub Actions failure emails.
- Encrypted database backup daily, kept 30 days (Actions > backup > Artifacts).
- Database setup and updates run automatically from `schema.sql`.
- Deleted labels stay in trash for 30 days.
- Dependabot proposes updates; merge only when the tests pass.

Restore (replaces current data; `$DB` is the session pooler string):
`openssl enc -d -aes-256-cbc -pbkdf2 -in backup.enc | gunzip | psql "$DB"`
