# TAiM deadline reminder email integration

This Apps Script sends only the existing Smart Reminders deadline notifications. It does not create new reminder categories or change reminder eligibility.

## Deployment prerequisites

1. Deploy the updated Flask backend to the existing Vercel project.
2. In the Vercel project environment variables, add `TAIM_REMINDER_EMAIL_SECRET` with a random value of at least 32 characters. Use the same value in Apps Script. Do not commit the real value or place it in frontend files.
3. Redeploy the backend after adding the environment variable.
4. Confirm `TAIM_ENABLE_V2=true` is already enabled for the migrated production database. The endpoint intentionally returns HTTP 503 while V2 is disabled.

## Create the Apps Script project

1. Sign in to the personal Gmail account that should send the reminders.
2. Open <https://script.google.com/> and create a standalone project.
3. Replace the starter `Code.gs` contents with the `Code.gs` file in this folder.
4. Open **Project Settings** and set the time zone to `Asia/Manila` (the trigger also explicitly uses this timezone).
5. Under **Project Settings → Script Properties**, add:
   - `TAIM_API_URL`: the deployed backend URL ending in `/api/internal/reminders/deadline-email` (placeholder until the production URL is confirmed).
   - `TAIM_REMINDER_EMAIL_SECRET`: exactly the same random secret configured in Vercel.
6. Save the project. Run `runDailyDeadlineReminders` once from the editor and approve Google's requested send-email and external-request permissions. This first run is also the manual delivery test; use a test student account with an eligible task and verify the inbox.
7. After the manual test succeeds, run `installDailyTrigger` once and approve trigger permissions. This creates one daily trigger in the 8 AM hour, Philippines time.

## Delivery behavior

- The script runs under the Gmail account that created the trigger; that account is the sender.
- The backend uses each student's saved email address, deadline preference, lead-day setting, open tasks, and existing deadline rule.
- Overdue tasks remain eligible, matching the existing Smart Reminders page.
- Each task can be emailed once per scheduled date. Failed sends can be retried by a later run; claims older than 30 minutes can be reclaimed.
- Consumer Gmail Apps Script quota is currently 100 email recipients per day. Quotas can change; the script checks `MailApp.getRemainingDailyQuota()` before sending.
- Apps Script time-driven triggers may run within the selected hour rather than at an exact minute.

## Operational notes

- Keep the Vercel secret and Apps Script Script Properties private.
- Do not deploy the Apps Script as a public web app. The script calls the protected backend endpoint directly.
- Check **Apps Script → Executions** for scheduled-run failures. Google may also email trigger-failure notices to the trigger owner.
- A send may succeed while the subsequent backend acknowledgement fails due to a network interruption. In that narrow failure window, the same reminder could be sent again after the backend claim expires. Exactly-once delivery cannot be guaranteed across Gmail and Firestore because they do not share a transaction.
- The 8 AM send hour is a configurable placeholder, not a previously confirmed user preference.
