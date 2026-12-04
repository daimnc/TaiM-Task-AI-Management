/**
 * TAiM deadline reminder sender.
 * Configure TAIM_API_URL and TAIM_REMINDER_EMAIL_SECRET in Script Properties.
 * Set the Apps Script project timezone to Asia/Manila before installing the trigger.
 */
const TAIM_REMINDER = Object.freeze({
  endpointProperty: 'TAIM_API_URL',
  secretProperty: 'TAIM_REMINDER_EMAIL_SECRET',
  batchSize: 50,
  // PLACEHOLDER: 8 means the trigger runs in the 8 AM hour, Asia/Manila.
  // Change this only if the project owner chooses a different delivery time.
  sendHour: 8
});

function runDailyDeadlineReminders() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) return;
  try {
    const reminders = requestTaim_({ action: 'fetch', limit: TAIM_REMINDER.batchSize });
    let remaining = MailApp.getRemainingDailyQuota();
    for (const reminder of reminders) {
      if (remaining <= 0) {
        reportDelivery_(reminder.delivery_id, reminder.scheduled_date, 'failed');
        continue;
      }
      try {
        MailApp.sendEmail({
          to: reminder.email,
          subject: 'TAiM deadline reminder: ' + reminder.task_title,
          body: buildPlainText_(reminder),
          htmlBody: buildHtml_(reminder),
          name: 'TAiM Smart Reminders'
        });
        reportDelivery_(reminder.delivery_id, reminder.scheduled_date, 'sent');
        remaining -= 1;
      } catch (error) {
        console.error('Reminder delivery failed for delivery ID ' + reminder.delivery_id + ': ' + String(error));
        remaining = Math.min(remaining, MailApp.getRemainingDailyQuota());
        try { reportDelivery_(reminder.delivery_id, reminder.scheduled_date, 'failed'); } catch (ackError) {
          console.error('Could not report failed delivery: ' + String(ackError));
        }
      }
    }
  } finally {
    lock.releaseLock();
  }
}

function installDailyTrigger() {
  const properties = PropertiesService.getScriptProperties();
  if (!properties.getProperty(TAIM_REMINDER.endpointProperty) || !properties.getProperty(TAIM_REMINDER.secretProperty)) {
    throw new Error('Set TAIM_API_URL and TAIM_REMINDER_EMAIL_SECRET in Script Properties first.');
  }
  ScriptApp.getProjectTriggers().forEach(trigger => {
    if (trigger.getHandlerFunction() === 'runDailyDeadlineReminders') ScriptApp.deleteTrigger(trigger);
  });
  ScriptApp.newTrigger('runDailyDeadlineReminders')
    .timeBased()
    .everyDays(1)
    .atHour(TAIM_REMINDER.sendHour)
    .inTimezone('Asia/Manila')
    .create();
}

function requestTaim_(payload) {
  const properties = PropertiesService.getScriptProperties();
  const endpoint = properties.getProperty(TAIM_REMINDER.endpointProperty);
  const secret = properties.getProperty(TAIM_REMINDER.secretProperty);
  if (!endpoint || !secret) throw new Error('TAiM endpoint configuration is missing.');
  const response = UrlFetchApp.fetch(endpoint, {
    method: 'post',
    contentType: 'application/json',
    headers: { 'X-TAIM-REMINDER-SECRET': secret },
    payload: JSON.stringify(payload),
    muteHttpExceptions: true,
    followRedirects: false
  });
  const status = response.getResponseCode();
  if (status < 200 || status >= 300) throw new Error('TAiM API returned HTTP ' + status + '.');
  const parsed = JSON.parse(response.getContentText());
  if (payload.action === 'fetch') {
    if (!parsed || !Array.isArray(parsed.reminders)) throw new Error('TAiM returned an invalid reminder batch.');
    return parsed.reminders;
  }
  return parsed;
}

function reportDelivery_(deliveryId, scheduledDate, action) {
  requestTaim_({ action: action, delivery_id: deliveryId, scheduled_date: scheduledDate });
}

function buildPlainText_(reminder) {
  return 'Hello ' + (reminder.student_name || 'Student') + ',\n\n' +
    'This is a reminder about your task: ' + reminder.task_title + '.\n' +
    reminder.due_label + ' (' + reminder.deadline + ').\n\n' +
    'Open TAiM to review your tasks and plan your study time.\n\n' +
    'TAiM — Task AI Management';
}

function escapeHtml_(value) {
  return String(value == null ? '' : value).replace(/[&<>"']/g, character => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[character]);
}

function buildHtml_(reminder) {
  return '<div style="font-family:Arial,sans-serif;line-height:1.6;color:#202938">' +
    '<p>Hello ' + escapeHtml_(reminder.student_name || 'Student') + ',</p>' +
    '<p>This is a reminder about your task:</p>' +
    '<p><strong>' + escapeHtml_(reminder.task_title) + '</strong><br>' +
    escapeHtml_(reminder.due_label) + ' (' + escapeHtml_(reminder.deadline) + ')</p>' +
    '<p>Open TAiM to review your tasks and plan your study time.</p>' +
    '<p>TAiM — Task AI Management</p></div>';
}
