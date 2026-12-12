---
name: brainstorming
description: "Clarify product intent when a request is ambiguous, current docs conflict with the goal, or design choices need exploration. Ask early with concrete examples. Skip for clear work."
---

# Brainstorming

People often have not finished working out what they want. Good questions
help them think it through. But most requests already contain what matters,
and the repo and docs contain much of the rest. Find intent only where it
is actually missing.

## First: what do you actually know?

- **Everything that matters is in the request or the docs** ("make the icon
  cornflower blue", "fix the overflow on the reader page"). This is a quick,
  clear task. Do it, and say what you did.
- **Confused, or seeing competing interpretations?** Check the relevant
  consumer, then ask with a concrete example and a recommendation. Docs
  explain existing choices; the product can change.

## Asking, when asking is worth it

- One question at a time, in plain language, about a real moment or a
  concrete picture: "What's the moment you find yourself wishing this
  existed?" Offer a short menu only when they are stuck.
- Name the few decisions only they can make — what this is for, what
  success looks like, goals and anti-goals, prior art they loved or hated,
  how it gets made (platform, medium, tools) where that choice is genuinely
  theirs. Never read a checklist at them.
- Say your defaults out loud. A default they never heard is one they could
  not reject. Mark anything you are guessing as your guess.
- If they say "just guess" or "just start", propose something concrete and
  build it. If they say skip the questions, this skill is done.
- Check accessible facts yourself. Ask about judgment, not lookup work.
- Play back what you understood in a few sentences when the topic is
  tangled, and ask what is wrong or missing. Skip the playback for a small
  change; the diff shows what you understood.

Prefer showing over telling when seeing settles it faster than reading:
offer the visual companion (below) just in time, for layouts, flows, or
options that look different. Requirements, scope, and tradeoffs stay in
text. A quick throwaway spike is often the cheapest way to learn what they
want; offer one when it would help, label it throwaway, and treat keeping
what it produced as a new request.

## Size the work, proportionately

| Size | Shape | Then |
|---|---|---|
| A quick, clear task | the request itself | do it |
| A small change | a few sentences in chat | build it |
| A project with durable decisions | a short design note in its topic owner under `docs/` | build from it |

If it grows mid-task, say so and step up a size. No size creates a task
file, a plan document, or an approval gate by itself.

## A written design, only when decisions must outlive the chat

Write one only when choices need to survive beyond the conversation or be
read by someone who cannot ask the author. Keep it short: intent and why;
goals, non-goals, anti-goals; constraints; the parts of the how that were
decided, as they were decided; what is left to the builder. Put it in the
topic owner under `docs/`, not in a form of fixed sections. If it touches
a critical seam, the doc triggers in `AGENTS.md` also require an ADR in
`docs/adr/` — draft it alongside.

Check it cold when the stakes justify it: have a fresh reader with
`builder-check-prompt.md` in this directory list only the questions they
would have to guess at, where a wrong guess changes what gets built. Fold
the answers in, settle the minor ones yourself marking them as your call,
and bring only the genuinely theirs pile back — once, most important first.

## Decide, then build

Follow the decision boundaries in `AGENTS.md`, including when the owner
is unavailable. Approval covers only what was actually shown.

Reading, exploring, and an agreed throwaway spike are not building.
Keeping a spike's output is a new request and comes back through the same
test: reversible and settled, or a human's call.

There is no required next artifact after approval — the design note plus
any ADR is the handoff. Do not write step-by-step implementation plans
nobody asked for.

## Red flags

| Thought | Reality |
|---------|---------|
| "I'll offer options to save them effort" | Options steer. Ask them to describe it first. |
| "I'll fill in sensible defaults" | Good. Say them out loud. |
| "I should explain the process first" | Ask your question. The process shows itself. |
| "They said 'sounds good' to the idea" | Approval covers what you showed them. |
| "The spike works, I'll keep building on it" | Keeping it is a new request. |
| "I need approval before any step" | Only irreversible or unsettled steps need it. |

## Visual Companion

A browser tab for showing mockups, diagrams, and prototypes. It is a tool,
not a mode: accepting it does not send every question to the browser.

Offer it just in time, the first time seeing would help more than reading,
in its own message:

> "This might be easier if I show you. Want me to write some mockups you can open in your browser?"

If they decline, stay in text and do not offer again unless they raise it.
Per question, ask: would they understand this better by seeing it?
Mockups, layouts, diagrams, and side-by-side designs go in the browser;
requirements, scope, tradeoffs, and conceptual choices stay in text. If
they accept, read `visual-companion.md` in this directory before writing
the first mockup (files go in `docs/mockups/`).
