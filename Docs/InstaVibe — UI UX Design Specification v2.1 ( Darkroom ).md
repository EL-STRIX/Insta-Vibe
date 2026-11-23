# InstaVibe — UI/UX Design Specification v2.1 ("Darkroom")

**Replaces:** UI-UX.md v1.0 and the earlier "aurora + sticker" direction **Aligned with:** PRD v2.1, API v2.1, AI Analysis v2.1, Database v2.1 **Platform:** mobile-first web app (design at 390 × 844), scales up to desktop **Stack:** vanilla HTML/CSS/JS, no build step, free fonts and libraries only

**What changed in v2.1:** added the **Full Review** sheet (§10.8) for the on-demand Profile Review; Frame 1 now shows the profile type label; the "Demo data" stamp reads `collection.provider`; §15 and §16 updated. Matches AI Analysis v2.1, API v2.1, and Database v2.1.

---

## 1. Design Brief

InstaVibe turns a public Instagram profile into a short, funny, evidence-backed vibe check. The interface must feel like a **premium camera app**, not an analytics dashboard and not a template: few elements, large type, tactile motion, and every screen doing exactly one job.

**Concept: Darkroom.** You load a profile like film, the app *develops* it while you wait, and the result comes out as a roll of prints. The metaphor drives the visuals, the motion, and the copy, and it is why the loading screen shows real progress instead of a spinner.

**Principle: mono UI, color from the person.** The interface is near-black (or warm paper in light mode) with one acid accent. Color enters the app only through the profile's **aura**, so every result looks personal and the app never looks like a generic gradient site.

### 1.1 Anti-slop rules (every screen must pass)

1. **Every element carries data or an action.** If it does neither, delete it.
2. **Copy budget:** landing shows at most 12 words; a result frame at most 40 words (numbers excluded); sheets only what the task needs. No intro paragraphs, no feature explainers, no "how it works" sections.
3. **Banned:** purple-blue mesh/aurora backgrounds, stacked glass cards, sparkle "AI" icons, emoji bullet lists, fake stats or testimonials, stock phrases ("Welcome", "Unlock insights", "Powered by AI", "Discover"), identical three-card feature rows, decorative illustrations, lorem or placeholder numbers.
4. **One primary action per screen.** Secondary actions are quiet.
5. **Never show the same fact twice** on one frame. Show it big once.
6. **The word "AI" does not appear** on main screens. It lives only in Under the Hood as provider and model.
7. **Emoji only as meaning:** tone chips and reactions. Never as decoration or bullets.
8. Honesty is part of the design: sample sizes, estimates, data age, and fallback notices are always visible but small.

## 2. Feature Coverage Map

Every feature from the PRD has a home. Nothing is orphaned and nothing needs its own page.

| Feature | Where it lives |
| --- | --- |
| Username or URL input, validation | Landing input |
| Tone (wholesome / medium / unhinged) | Landing chips; changeable from result (More menu) |
| Depth (Quick / Full) | Landing toggle |
| Real stage progress | Scan screen ("developing") |
| Instagram blocks, cooldown, daily cap | Full-screen states with demo and past-roll options |
| Demo mode | Sample rolls on Landing; "Demo data" stamp on results |
| Archetype, vibe score, tldr | Frame 1: Aura print |
| Roast lines, reactions | Frame 2: Roast |
| Full profile summary (`profile_story`, `full_summary`) | Frame 3: The Full Tea + full-summary sheet |
| Stats, best and flop post, guess game | Frame 4: Contact sheet |
| Radar scores and evidence | Frame 5: Dial |
| Red and green flags | Frame 6: Flag stack |
| Plot twist (sincere compliment) | Frame 7 |
| Quests with XP | Frame 8 |
| Share card, roast a friend, run it back | Frame 9: Share |
| 22-module coverage, limits, model, data age | Under the Hood sheet |
| Past vibes (per device) | Landing "Your rolls" shelf + sheet |
| Glow-Up (then vs now) | Glow-Up sheet |
| Report versions, tone regeneration | More sheet on result |
| Retry after failure | Failure screen and More sheet |
| Settings (theme, defaults, sound, haptics, motion) | Settings sheet |
| Opt-out and data removal | Settings → Remove my data |
| Privacy notice | Info sheet from the footer line |
| Roast Battle | Later; outline in §12 |

**Added in v2.1:** the Profile Review (profile type, rating, strengths, weaknesses, improvement plan, bio rewrite) lives in the **Full Review** sheet (§10.8), opened from More. The `profile_type` label appears on Frame 1.

## 3. Information Architecture

Three routes only (hash router): `#/` Landing, `#/scan/:id` Scan, `#/vibe/:id` Result. Everything else is a **bottom sheet** on mobile and a **centered modal** on desktop. No sidebar, no top navigation menu, no separate pages.

Sheets: Under the Hood, Past Rolls, Glow-Up, More, Settings, Privacy, Share options, Full Summary, Full Review, Remove Data.

## 4. Visual System

### 4.1 Color tokens (`css/tokens.css`)

| Token | Dark ("Darkroom") | Light ("Paper") | Use |
| --- | --- | --- | --- |
| `--bg` | `#0A0A0B` | `#F3EFE6` | Page |
| `--surface` | `#141416` | `#FBF8F1` | Frames, sheets |
| `--surface-2` | `#1C1C1F` | `#EAE5D8` | Raised, pressed |
| `--line` | `#2A2A2E` | `#D6D0C2` | Hairlines |
| `--ink` | `#F4F1EA` | `#141414` | Text |
| `--muted` | `#8F8B84` | `#6A665E` | Secondary text |
| `--acid` | `#D4FF3A` | `#D4FF3A` (text on it is always `#0A0A0B`) | Primary action, active state |
| `--safelight` | `#FF4A2B` | `#D93A1D` | Roast, errors |
| `--stamp` | `#FF8A1F` | `#B85F00` | Timestamps, frame counters, "estimate" and "sample" chips |
| `--run` | `#7FE3FF` | `#0B7CA1` | Running state |

All text and control colors meet WCAG AA in both themes. Acid is used for the primary action and active states only. Status never relies on color alone: every status has a text label.

### 4.2 Aura palette (the only decorative color)

Gradient pairs keyed by archetype key. Used on the aura frame, the avatar ring, the share card, and as a slow ambient glow behind result frames.

| Archetype key | From → To |
| --- | --- |
| `main_character` | `#FF4D8D` → `#FFB36B` |
| `chaos_gremlin` | `#C6FF3D` → `#FF3D81` |
| `hashtag_hoarder` | `#3DE7FF` → `#7C5CFF` |
| `caption_novelist` | `#F4E3B1` → `#C98B4B` |
| `one_emoji_philosopher` | `#FFFFFF` → `#8E8EA0` |
| `reel_addict` | `#FF3D3D` → `#FF9A3D` |
| `photo_dump_poet` | `#FFB3C7` → `#A78BFA` |
| `aesthetic_overthinker` | `#7C5CFF` → `#FF8AD8` |
| `consistency_machine` | `#34E0A1` → `#2B7BFF` |
| `lurker_with_receipts` | `#2A2F45` → `#6C7BD1` |
| `mystery_box` | `#1A1A2E` → `#7A3CFF` |
| `wholesome_menace` | `#FFE066` → `#FF8FA3` |

### 4.3 Typography (free, Google Fonts, `font-display: swap`)

| Role | Font | Notes |
| --- | --- | --- |
| Display | **Inter Tight** 700 | Big headlines, tight tracking, 36–84 px (`clamp`) |
| Accent word | **Instrument Serif** italic | One word per headline at most, same size as display |
| UI and body | **Inter Tight** 400–600 | 16 px minimum for body |
| Data and stamps | **DM Mono** 400–500 | Numbers, frame counters, timestamps, tabular figures |

Fallbacks: `Georgia`, `system-ui`, `ui-monospace`. Preload only the display weight. Never more than three families.

### 4.4 Shape, texture, depth

- Spacing scale: 4, 8, 12, 16, 24, 32, 48. Page padding 20 px plus safe-area insets.
- Chrome (buttons, chips, inputs): full pill. Sheets: 28 px top radius. **Prints (result frames): 10 px radius**, 1 px `--line` border, 14 px inner margin, tiny corner ticks like film edges. This is the signature shape.
- Texture: one static grain PNG tile (128 px) at 5–6% opacity over the page. No animated grain, no canvas noise.
- Depth: hairlines and tone changes, not drop-shadow stacks. Only the active print casts a soft shadow.
- Icons: one consistent 1.5 px line set (Lucide, self-hosted SVG sprite), 20–24 px, used only on actions, never as decoration.
- Images (avatar, post thumbnails): always through the media proxy, shown in a print frame, fallback to an initial-letter tile on `--surface-2`.

## 5. Motion and Interaction System

| Token | Value |
| --- | --- |
| `--ease-spring` | `cubic-bezier(.34,1.56,.64,1)` (pop-ins, press release) |
| `--ease-out` | `cubic-bezier(.22,1,.36,1)` (slides, sheets) |
| Durations | 120 (press), 200 (state), 320 (slide), 520 (reveal), 900 (hero) ms |
| Haptics (`navigator.vibrate`) | tap `10`, success `[12,40,12]`, error `[30,60,30]`; guarded and user-toggleable |
| Sound | Off by default. Optional shutter click, paper tick, soft chime; one mute control |

Rules: animate only `transform`, `opacity`, and short-lived `filter`; stagger children 40–70 ms; every animation is skippable by tap; press feedback on every tappable element (scale .97 in 120 ms).

**Signature moments (build these; they are the product's character):**

1. **Shutter.** Tapping *Develop it* closes a circular iris over the screen with a click, then opens on the scan screen.
2. **Developing.** The profile photo starts black and blurred; each completed backend stage sharpens and brightens it one step. Progress you can see, and it is real.
3. **Print eject.** The first result frame slides up from a slot at the bottom edge, dark, and develops into its aura colors.
4. **Scratch reveal.** The roast is covered by a film-emulsion layer; drag to scratch it off.
5. **Flag stack.** Flags are a swipeable stack of cards (swipe right keeps, left tosses); tap a card for its evidence.
6. **Dial.** The six scores are a rotary dial; drag around it, haptic tick at each axis.
7. **Then/Now slider.** Glow-Up is a draggable divider between two prints.
8. **Shake to re-roll** the tagline (uses `alt_taglines`, no network). Button fallback; iOS motion permission requested on first use only.
9. **Guess game** during scanning (§7.2).

Every interactive moment has a plain alternative (button or tap) and is replaced by a static equivalent when reduced motion is on.

## 6. Landing (`#/`)

One screen, no scroll on a 390 × 700 viewport.

```text
+------------------------------+
| InstaVibe              Paper  ⚙ |   wordmark, theme toggle, settings
|                              |
| Your grid,                   |
| developed.                   |   last word cycles: developed / exposed / roasted
|                              |
| ( @  username or link      ) |   handle pill
| ( Soft ) ( Medium ) ( Unhinged ) |   tone chips
| Quick ●──○ Full               |   depth switch
|                              |
| [        Develop it        ] |   primary
|                              |
| YOUR ROLLS                   |   film shelf, scrolls sideways
| (o)(o)(o)(o) →               |
| Public info only.        (i) |
+------------------------------+
```

- **Input:** fixed `@` prefix; accepts username or profile link and extracts the handle (API §4.1 rules). Live validation; invalid input shakes the pill and shows one short line. Pressing Enter submits.
- **Tone chips:** single select, springy press, remembered as the default. Emoji on chips only: 😇 🌶️ 🔥.
- **Depth switch:** Quick (default) / Full. Helper text appears only for Full: "Slower. Deeper."
- **Button:** disabled while a request is in flight (no double submits); on press, haptic and shutter moment. Handles `existing: true` (opens that scan) and `cached: true` (jumps to the result).
- **Your rolls:** avatar circles with aura rings from this device's history (`GET /vibes`). Tap opens the result. Long-press offers *Compare* when two scans of the same profile exist. **Empty state:** three demo rolls (from `GET /meta`) labeled "Try a demo". No fake users, no fake counts.
- **Footer line** opens the Privacy sheet.
- The cycling word pauses when the input is focused and stops under reduced motion.
- Background: flat `--bg` with grain. No hero image, no gradient.

## 7. Scan (`#/scan/:id`) — "Developing"

```text
+------------------------------+
| ←                      Skip ▸ |
|                              |
|        [ photo, dark,        |
|          sharpening ]        |
|                              |
|   @luna.frames               |
|   Reading the grid           |   current stage, one line
|                              |
|   ● ● ● ○ ○ ○ ○   3 / 7     |   stage dots, mono counter
|                              |
|  [ Guess while you wait ]    |
+------------------------------+
```

### 7.1 Stages (real, from `GET /vibes/{id}`; no percentages)

| Stage key | Line shown | Failure or skip line |
| --- | --- | --- |
| `resolve_profile` | Finding @user | Not found / private: full-screen state (§8) |
| `collect_posts` | Reading the grid | "Only got part of the grid" |
| `collect_comments` | Checking the comments | "Comments: locked" |
| `collect_tagged` | Seeing who tags you | "Tags: skipped" |
| `derive` | Counting things | — |
| `statistics` | Doing the math | — |
| `ai_analysis` | Writing it up | "Using the backup roast" |

Each stage has at least 3 line variants in `copy.js`, rotated randomly, short and specific. Stage dots are labeled for screen readers; a polite live region announces each change. Skipped or restricted stages show a small lock or dash with text, never red alarms. The photo sharpens one step per completed stage and does **not** move backward.

- Polling follows `poll_after_ms` (1.5 s → 5 s), pauses when the tab is hidden, stops at a terminal status, and after the maximum duration shows "Taking longer than usual" with Retry and Back.
- On completion: confetti only on `completed` (not `partial`), success haptic, then the **print eject** into Frame 1.
- *Skip ▸* appears only after the first stage completes and jumps to the result as soon as it is ready.

### 7.2 Guess game (optional, local only)

A card at the bottom offers three quick guesses while waiting: *Peak posting hour*, *Hashtags per post*, *Most-used emoji* (segmented pickers, 10 seconds total). Guesses are saved locally under `guess:{vibe_id}` and compared with the real facts in Frame 4 ("You said 9 PM. It's 11 PM."). No backend, no pressure; dismissible and never shown on cached results.

## 8. Failure and Edge States

Full-screen, one message, one primary action, one quiet alternative. Each maps to an API code.

| Code or case | Headline | Primary | Quiet |
| --- | --- | --- | --- |
| `INVALID_PROFILE` | Not a handle. | Fix it (input focus) | — |
| `PROFILE_NOT_FOUND` | No such account. | Try another | Demo |
| `PROFILE_PRIVATE` | Locked account. We don't peek. | Try a public one | Demo |
| `RATE_LIMITED` | Easy. Try again in {time}. | OK | — |
| `DAILY_LIMIT_REACHED` | That's today's rolls. Back at {local time}. | See past rolls | Demo |
| `COOLDOWN_ACTIVE` | Instagram needs a breather until {local time}. | Open a past roll | See a demo |
| `NO_DATA` | Nothing to read yet. | Try another | Demo |
| Partial data | A "Sample" stamp on affected frames | — | Under the Hood |
| Backup report (`fallback`) | Small stamp: "Backup roast" | — | — |
| Offline or network error | No signal. | Retry | — |
| Expired or other device's vibe (`404`) | This roll is gone. | New scan | — |
| Low sample (fewer than 5 posts) | Stamp: "Tiny sample" | — | — |
| Demo provider | Stamp: "Demo data" on every frame | — | — |

Failed pipeline (`failed`) and failed report both offer **Try again** (`POST /vibes/{id}/retry`), with the reason in one line. Messages stay neutral and short; humor is allowed, blame is not. The UI never invents a result.

**Review states (v2.1), inside the Full Review sheet:** daily review cap (`DAILY_LIMIT_REACHED`, scope review) shows "That's today's reviews. Back at {local time}." with a Close action; `VIBE_NOT_READY` disables the button with "Still developing"; a `failed` review shows "Couldn't finish this one." with **Try again**; a `fallback` review carries the stamp "Backup review".

## 9. Result (`#/vibe/:id`) — The Roll

A full-screen story viewer. Tap the right or left third to move, swipe horizontally, hold to pause auto-advance (auto-advance is off by default; the user swipes at their own pace). Segmented progress bars at the top, a mono frame counter in `--stamp` ("03 / 09"), and a bottom dock.

```text
+------------------------------+
| ▁▁▁ ▁▁▁ ▁▁▁ ▁▁▁ ...       |
| @luna.frames        03 / 09  |
|                              |
|        [  PRINT  ]           |   one frame, one idea
|                              |
|  stamp: 22 NOV 2026 · 21:04  |
|  ♡        ↗        ⓘ      ⋯    |   react, share, under the hood, more
+------------------------------+
```

Each print carries two small stamps: the scan date and, when relevant, "Sample", "Estimate", "Backup roast", or "Demo data". Data age shows when the scan is from cache ("6h old data").

### 9.1 The nine frames

| # | Frame | Content (and nothing else) | Interaction | Source |
| --- | --- | --- | --- | --- |
| 1 | **Aura** | Photo in aura ring, archetype name (big, one italic word), vibe score counting up, small profile type label, one-line tldr | Tilt with pointer or gyro; shake or tap tagline to re-roll | `archetype`, `vibe_score`, `tldr`, `alt_taglines` |
| 2 | **Roast** | 3–5 lines, one at a time under a scratch layer | Scratch (or tap) to reveal each; 🔥 reaction per line (local count animation) | `roast_lines` |
| 3 | **The Full Tea** | One topic per mini-frame: headline, short text, up to 3 chips. Topics follow `topics_covered` | Swipe inside the frame between topics; "Read it all" opens the Full Summary sheet | `profile_story`, `full_summary` |
| 4 | **Contact sheet** | Grid of the best and flop post prints plus 6 stat tiles (posting energy, hashtags per post, caption style, top emojis, peak hour, top weekday) | Tap a tile to flip it for the formula and sample size; guess results appear here | `facts`, statistics |
| 5 | **Dial** | Six scores on a rotary dial with the vibe score in the center | Drag or tap an axis to show its evidence; keyboard arrows move axes | `radar`, `engagement_notes` |
| 6 | **Flags** | Stack of red and green flag cards | Swipe right to keep, left to toss; tap a card for evidence | `red_flags`, `green_flags` |
| 7 | **Plot twist** | One sincere line, large | Press and hold to reveal | `plot_twist` |
| 8 | **Quests** | 3 quests with an XP bar | Tap to check off; saved locally; XP fills with a spring | `quests` |
| 9 | **Share** | Live preview of the share card, three buttons | Toggle photo and handle; save, share, copy link | client-side card |

Rules: numbers appear once and large (DM Mono); estimates carry the stamp chip and tap-to-explain; any frame with no data (for example, no comments) is skipped from the roll rather than shown empty; frame order stays fixed. All text comes from `textContent`; numbers come from backend token substitution.

### 9.2 The dock

- ♡ React to the whole roll (local only, animates).
- ↗ Share (jumps to Frame 9 or opens Share options).
- ⓘ Under the Hood.
- ⋯ More: **Change tone** (regenerate a new report version), **Report versions**, **Glow-Up** (when comparable), **Try again** (when failed), **Remove my data**.

**Full review** is the first entry in More and opens the Full Review sheet (§10.8). When a requested review finishes while the sheet is closed, a small dot appears on More.

**Change tone:** a sheet with three tone chips. Selecting one calls `POST /vibes/{id}/reports`; the roll shows a short "Developing again" overlay, then refreshes with the new version. If `tone_applied` differs from `tone_requested`, a one-line note appears ("Kept it wholesome for this one."). Versions appear as small tabs in the sheet; no data is recollected.

## 10. Sheets

All sheets: drag handle, swipe down to close, `Esc` to close, focus trapped, background inert, one title, one purpose.

### 10.1 Under the Hood ("How we got this")

- Top: one line of data age and provider ("Collected 22 Nov, 21:04 · Instaloader") and a compact coverage bar from `coverage_summary` with text counts.
- Filter chips: All, Collected, Derived, Locked, Unsupported.
- Grid of all 22 modules: number, name, status **in words** (Completed, Sampled, Partial, Restricted, Unsupported, Failed, Skipped). Tap a module for its detail: sampling ("24 of 412 posts"), method, and message. Unsupported and restricted modules show their real status and no data.
- Footer: model name and prompt version, small and muted. This is the only place "AI" or model details appear.

### 10.2 Past Rolls

List of this device's scans: avatar with aura ring, handle, archetype, score, date, tone, depth. Tap to open. Two scans of the same profile show a **Glow-Up** button.

### 10.3 Glow-Up

Two prints (then and now) with a draggable divider. Below: deltas for vibe score, each dial axis, hashtags per post, posts per week, and the engagement estimate (stamped "Estimate"), each with both sample sizes and dates. When the API returns `comparable: false`, show the reason instead of deltas.

### 10.4 Full Summary

The `full_summary` paragraph in a comfortable reading width with the profile photo in a small print at the top and a copy button. One scroll, no extras.

### 10.5 Settings

Theme (Dark / Paper / Auto), default tone, haptics (on), sound (off), motion (Auto / Reduce), Clear this device's history, Remove my data. Nothing about keys or servers.

### 10.6 Privacy and Remove Data

Privacy: three short lines (public info only, no login asked, data kept 30 days). Remove data: type the username to confirm, then `DELETE /profiles/{username}/data`; success state: "Gone." with the counts returned.

### 10.7 Share options

Formats: Story (1080 × 1920) and Post (1080 × 1080), generated client-side. Card contains aura gradient, archetype, vibe score, best roast line, and a small wordmark. **Show photo is off by default** and **Show @handle is on**; sensitive content is never included. Actions: Save image, Share (Web Share API), Copy link ("Roast a friend" deep link to the landing with the handle prefilled).

### 10.8 Full Review (the coach sheet)

The serious counterpart to the roll: a full-height bottom sheet on mobile, a 520 px modal on desktop. Clear and helpful, still short. It opens from More → Full review and reads `GET /vibes/{id}/review` (API §4.6). Its voice is the coach voice (AI Analysis §9): direct, encouraging, never a roast. The review has no share card in v1.

```text
+------------------------------+
| ─────                    ✕   |
| Full review                  |
| Personal creator ·           |
| Street photography           |
|                              |
|          (  74  )            |   rating gauge
|   Solid, with clear upside   |
|                              |
| Bio          ████░░░░   62  |   seven category bars
| Content      ██████░░   78  |
| ...                          |
| Rating Fix Plan Tags Bio     |   sticky section chips
+------------------------------+
```

**States**

| `review_state` | Screen |
| --- | --- |
| `none` | Profile print, one line ("A proper rating and a plan."), button **Get my review** (calls `POST /vibes/{id}/review`) |
| `pending` | The developing look with an indeterminate print and a rotating line ("Reading everything…", 3 variants); polls by `poll_after_ms`; closing the sheet does not stop it |
| `ready` | The content below |
| `fallback` | Same content with the stamp "Backup review" |
| `failed` | "Couldn't finish this one." and **Try again** |

A cached review (`200 ready`) opens straight to the content with no waiting.

**Content, top to bottom** (each block is a print-style section; show a block only if its data exists):

1. **Header:** profile type and niche as chips. A confidence chip appears only when confidence is medium or low.
2. **Rating gauge:** half-circle gauge with the overall rating counting up and its label. Below it, the **seven category bars** (Bio, Content, Consistency, Engagement, Hashtags, Interaction, Branding) with the score in mono type; a small notch marks the baseline when the final score differs. Tap a bar to open its reason and evidence chips. Engagement carries the Estimate stamp.
3. **Summary:** the plain summary paragraph.
4. **What's working / What to fix:** a two-way segmented control; compact rows; tap a row for evidence.
5. **Quick wins:** ranked cards with word pills (for example "High impact", "Low effort"), the how and the why, and a checkbox (saved locally).
6. **30-day plan:** a pager of four week chips; each week shows its focus and a checklist of actions (saved locally).
7. **Posting times:** a 24-hour strip with the best hours highlighted and day chips. When `enough_data` is false, show one line instead: "Not enough dated posts to say." and no strip.
8. **Hashtags:** Keep, Drop, and Try chip groups plus the ideal count line; tap a chip to copy it; a **Copy the Try set** button.
9. **Captions and ideas:** caption tips (tip and why) as a list; five content ideas as swipeable cards.
10. **Bio rewrite:** current bio next to 1–2 suggested versions with a character count (max 150) and a copy button each.
11. **Footer:** limitations in small muted text (for example "Public data only. No Instagram Insights."). No promise of growth appears anywhere.

A sticky row of section chips (Rating, Fix, Plan, Tags, Bio) jumps between blocks and highlights the current one.

**Interaction and motion:** the gauge counts up, bars slide in with a stagger, checkboxes spring, copy buttons show a short toast ("Copied"). Reduced motion shows final values instantly.

**Accessibility:** the gauge has a text equivalent (number and label); bars use `role="meter"` with the score and category name; the segmented control and pager are keyboard operable; every copy button has a label; status never relies on color alone.

**Honesty:** every strength, weakness, tip, and score reason shows its evidence on tap; estimates are stamped; the sheet never shows a rating the backend did not return.

## 11. Copy and Voice

- Short, lowercase-friendly, dry humor; specific over clever; never explain a joke.
- Labels are nouns, actions are verbs: *Develop it*, *Try again*, *Share*, *Open a past roll*.
- At most one emoji per string, only where §1.1 allows.
- Roast, flag, and summary text comes from the report (AI Analysis §9); UI copy never contradicts it.
- Reading level: plain. No jargon ("module", "snapshot", "provider") outside Under the Hood.
- Every user-facing string lives in `copy.js` with variants for loading and error states.

## 12. Later: Roast Battle (outline only)

Two handles side by side on Landing; a split scan screen; results as a head-to-head dial and a verdict frame. Public data only, same safety rules. Not part of MVP.

## 13. Responsive, Accessibility, Performance

**Responsive**

- Phone: full viewport, `100dvh`, safe-area insets, sheets from the bottom.
- Tablet and desktop: a centered phone-width column (about 440 px) on the flat background; sheets become centered 480 px modals; keyboard shortcuts: ← → frames, Space pause, S share, I under the hood, Esc close.

**Accessibility**

- WCAG AA contrast; 44 × 44 px touch targets; visible focus rings (acid outline).
- Reduced motion (system or setting) disables tilt, shake, confetti, auto-advance, typewriter, and the iris; scratch becomes tap; the sharpening photo becomes a plain stage list.
- Every gesture has a button or key equivalent. The dial has a table equivalent for screen readers; flags have keep and toss buttons.
- Status is always text. A polite live region announces stage changes; errors use `role="alert"`.
- All untrusted text rendered with `textContent` only.

**Performance budget**

- Initial payload ≤ 250 KB (excluding images); JavaScript ≤ 60 KB gzipped before optional libraries.
- LCP ≤ 2.0 s on a mid-range phone over 4G; interaction latency ≤ 200 ms; animations at 60 fps.
- `canvas-confetti` loads only at scan completion; `html-to-image` only when Share opens; self-hosted, pinned versions.
- Images lazy-loaded with fixed aspect ratios; one active canvas at a time (the scratch layer).

## 14. Frontend Structure

Same layout as TRD §10 with these components: `print` (frame), `dock`, `sheet`, `shutter`, `develop` (photo sharpening), `scratch`, `flagstack`, `dial`, `compare` (then/now), `counter`, `stamp`, `grain`. Views: `landing.js`, `scan.js`, `vibe.js`. Supporting files: `aura.js` (§4.2 map), `copy.js`, `share.js`, `settings.js`, `a11y.js`, `guess.js`.

Local storage keys only: `device_id`, `settings`, `guess:{vibe_id}`, `quests:{vibe_id}`, `reactions:{vibe_id}`. Nothing sensitive is stored.

**v2.1 additions:** components `gauge`, `meter` (category bar), `weekpager`, `hourstrip`, and `copybtn`; sheet module `reviewsheet.js` (polls `GET /vibes/{id}/review`); local storage key `review-done:{vibe_id}` for checked quick wins and plan actions.

## 15. Changes Needed in Other Docs

- **Done in API v2.1 and AI Analysis v2.1:** `collection.provider`, the report fields (`tldr`, `full_summary`, `profile_story`, `topics_covered`, `profile_type`), the review endpoints, and the nine-frame result.
- **PRD §18:** reference this document; it supersedes the "aurora + sticker" description.
- **Development Phases:** Phase 9–12 add the Full Review sheet and the `profile_type` label on Frame 1; gates updated.
- **Testing.md (to be written):** include the Full Review states, the stamps, and the checklist persistence.

## 16. Acceptance Criteria

- [ ] Landing fits one mobile screen with at most 12 visible words; no hero imagery, no gradients, no explainer content.
- [ ] Only three routes exist; all secondary UI is a sheet or modal.
- [ ] The only decorative color in the app comes from the profile's aura.
- [ ] Scan shows real stage progress; the photo sharpens one step per completed stage and never goes backward; no percentages.
- [ ] Result has nine frames in fixed order; empty frames are skipped; every number appears once.
- [ ] Roast scratch reveal, flag stack, dial, then/now slider, tagline shake, and guess game work, each with a non-gesture alternative.
- [ ] Every API error code in §8 maps to its specified state with a primary action.
- [ ] Stamps show Sample, Estimate, Backup roast, Demo data, and data age where applicable.
- [ ] Under the Hood lists all 22 modules with word statuses and sampling detail.
- [ ] Tone change creates a new report version without recollection and shows `tone_applied` notes.
- [ ] Share card exports at both sizes; photo off and handle on by default.
- [ ] Remove-data flow requires typing the username and shows the result counts.
- [ ] Reduced motion removes all non-essential animation without losing any feature.
- [ ] Dark and Paper themes pass AA contrast; performance budget in §13 is met.
- [ ] A first-time user can paste a handle, wait without boredom, swipe through the roll, and share it with no dead ends.

* [ ] Full Review opens from More; the states none, pending, ready, fallback, and failed, the daily review cap, and the not-ready case are each handled; closing the sheet while pending keeps the review generating and a dot appears on More when it is ready.
* [ ] The review shows the rating gauge with count-up, seven category bars with the baseline notch and tap-for-reason, strengths and weaknesses, quick wins with word pills, the 4-week plan, the posting-times strip or the not-enough-data line, hashtag keep/drop/try, caption tips, content ideas, and the bio rewrite with character counts and copy buttons.
* [ ] The review has text equivalents (meter roles), works with reduced motion, carries Estimate and Backup stamps, and has no share card.
* [ ] Frame 1 shows the `profile_type` label; the "Demo data" stamp is driven by `collection.provider`.
* [ ] Review checklists (quick wins and plan actions) persist per vibe on the device.

## 17. Related Documents

`PRD.md`, `API.md`, `Ai Analysis.md`, `Database.md`, `TRD.md`, `Architecture.md`, `Security.md`, `Testing.md`, `Development Phases.md`.
