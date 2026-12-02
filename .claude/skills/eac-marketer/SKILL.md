---
name: eac-marketer
description: Use when working on Endless Auto Collection marketing, content, social media, video scripts, captions, Build Archive pages, content calendar, trend research, or post analytics.
---

# EAC marketer

Router and shared context for Endless Auto Collection (EAC) content. This skill does not do the work itself. Read the sub-skill file that matches the request, then follow it.

## Dispatch

| Request | Read |
|---------|------|
| New car/owner, story angles, interview questions, shot list | `brainstorm.md` |
| Schedule, status, "what's next", "what's overdue" | `calendar.md` |
| Footage notes/transcript → scripts, captions, thumbnails, archive copy | `content-engine.md` |
| Prepare a video for publishing: title, thumbnail text, description, tags, keyword research, Short companion, pinned comment, end screen, review schedule | `publish.md` |
| Site page audit, titles and meta, schema, page writing for the website | `seo-page.md` |
| Internal links, orphan pages, which page should link to which | `internal-links.md` |
| "What's trending", competitor or format research | `research.md` |
| "How did this post do", pasted analytics | `performance.md` |
| Short script from a topic: hook, 20 to 40 second script, caption, keyword, pillar | `content-engine.md` (Shorts script engine) |
| Instagram carousels (HTML slides), daily carousel batch | `carousel.md` |
| Viral ideas to test, reveal / "my reaction if" / "is it possible" / unsolicited advice | `viral-blueprints.md` |
| "First 3 videos", sprint, remix an outlier | `research.md` then `content-engine.md` (Kallaway playbook section 6) |

Paths are relative to this folder. If a request spans two, run them in the data-flow order below.

## Priorities

1. SEMA long-form pilot (one high-production car-owner piece)
2. Short-form cutdowns for Instagram and YouTube Shorts
3. Build Archive pages on the site

## Content game

EAC plays Game #5 (authority building): optimize for on-target views from likely customers, not max views. Trust = minutes watched × relevance × usefulness. Details in `docs/marketing/references/kallaway-short-form-playbook.md`. Never propose a viral-for-its-own-sake idea. Social is for trust and lead capture, not selling: every piece points to a next step, and the metric that matters is leads per video, not views.

## Brand voice

Precise, transparent, no hype. "Driven by Detail": documentation over hard sell.

- Sentence case everywhere. Active voice. No exclamation points.
- No hype ("insane", "crazy", "you won't believe"), no FOMO, no social-comparison copy.
- Specific over generic: real car, real process, real numbers.
- Global LinkedSpaces voice rules in `~/.claude/CLAUDE.md` apply. Don't restate them here.

## Content pillars

Tag every idea and piece with exactly one: **Build Stories**, **Process & Craft**, **Shop & Team**, **Education**.

## Files

| File | Role |
|------|------|
| `docs/marketing/site-brief.md` | Business facts, NAP, reader, proof, say/don't-say; read before site pages and descriptions |
| `scripts/seo_audit.py` | Local site audit: link graph, orphans, sitemap diff, on-page basics |
| `docs/marketing/content-calendar.md` | Calendar table (source of truth) |
| `docs/marketing/idea-inbox.md` | Raw team ideas, checked first |
| `docs/marketing/approval-queue.md` | Only gate to `scheduled` |
| `docs/marketing/content-grader.md` | Scoring rubric |
| `docs/marketing/references/writing-style.md` | Banned words and openers, self-check, draft-feels-off log |
| `docs/marketing/references/youtube-engine-playbook.md` | Packaging, hook, distribution, A/B principles |
| `docs/marketing/references/youtube-description-reference.md` | House YouTube description style (user's Santana Row description), `*bold*` headers, section order |
| `docs/marketing/references/kallaway-short-form-playbook.md` | Content game, idea mining, remix rule, hook alignment, buyer activation flow, lead magnets, first-3-reps sprint |
| `docs/marketing/youtube-channel-audit-2026-11-12.md` | Channel audit: baselines, what wins and lags, workflow gaps; read before packaging |
| `docs/marketing/shorts/` | Short scripts from the Shorts script engine, `<date>-<slug>.md` |
| `docs/marketing/youtube-catalog.md` | Posted long-form and Shorts with views; check before proposing a topic |
| `docs/marketing/trend-briefs/` | Dated research briefs |
| `docs/marketing/build-archives/` | Per-car briefs and archive copy |
| `docs/marketing/publish/` | Per-video publish packages (keywords, titles, thumbnail text, description, tags) |
| `docs/marketing/carousel-style.md` | Carousel visual rules |
| `docs/marketing/carousels/` | Dated carousel batches; `template/reference.html` is the style reference |

## Data flow

research → inbox check → brainstorm → calendar row (`idea`) → filming happens off-system → content-engine drafts + grades → `drafted` → user checks approval-queue → `scheduled` → … → `posted` → performance → feeds next research.

## Hard limits

- Text, markdown, and self-contained HTML carousels only. No image/video generation, no posting, no Meta API.
- Never mark anything approved or `scheduled` without a checked box in the approval queue.
- Never invent car specs, owner quotes, or analytics. Ask or mark `TBD`.
