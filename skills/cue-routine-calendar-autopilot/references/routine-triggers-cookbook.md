# Cue Routine & Event-Trigger Cookbook

Copy-paste these automation prompts directly into **Cue by Manus → Routines / Automations**.

## 1. Weekday 07:45 Executive Morning Brief (WhatsApp / Cue Push)

> "Every Mon–Fri at 07:45 local time, run `/cue-routine-calendar-autopilot`: export today's events from my connected Calendar, run `audit-day` with my local `--tz-offset`, `--min-buffer-mins 15`, `--day-start 08:30`, `--day-end 18:30`, merge any open renewal alerts from `/sandbox/workspace/renewal_alerts.json`, compile a briefing with `--max-words 200`, and send it to my WhatsApp/Cue chat."

## 2. Flight / Appointment Disruption Auto-Recovery (Email Trigger)

> "Whenever an inbound email from an airline, rail operator, hotel, or clinic mentions 'delayed', 'cancelled', 'gate change', or 'rescheduled', immediately run `/cue-routine-calendar-autopilot`: check which calendar events collide with the new time, run `propose-reschedule` to compute the top 3 clean replacement slots, and send me a single approval message with one-tap options. Do NOT message attendees until I approve."

## 3. Evening Next-Day Prep & Quiet Guard (20:30 Cron)

> "Every Sunday–Thursday at 20:30 local time, run `audit-day` on tomorrow's calendar. If `conflict_count == 0` and `buffer_squeeze_count == 0`, stay completely silent. Otherwise send one short alert listing only the conflicts and suggested fixes."

## 4. Expected `events.json` Schema

```json
[
  {
    "id": "evt_01",
    "title": "Design Review",
    "start": "2026-12-01T09:00:00+07:00",
    "end": "2026-12-01T10:00:00+07:00",
    "location": "Zoom",
    "flexibility": "medium"
  },
  {
    "id": "evt_02",
    "title": "Client Lunch",
    "start": "2026-12-01T12:00:00+07:00",
    "end": "2026-12-01T13:30:00+07:00",
    "location": "Downtown Bistro",
    "flexibility": "low"
  }
]
```
