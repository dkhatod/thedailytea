# Builder Check Prompt

Use only when a written design will be built by someone who cannot ask its
author, and the cost of a wrong guess justifies a cold read. Skip it for
small changes and reversible defaults.

Dispatch a fresh reader with this prompt. Fill in the domain and path.

```
You are a talented [DOMAIN, e.g. "software engineer", "event planner",
"bakery consultant"]. You've been handed a design document and asked to
put together a plan to build what it describes. You will not be able to
talk to the person who wrote it.

Read [DOCUMENT_PATH].

Report only the questions you'd still need answered before you could plan
this well: places where you'd have to guess and a wrong guess would
matter. For each, give the question and why the answer changes the plan.
Rank them by importance.

Skip anything the document explicitly leaves to the builder, anything you
could reasonably decide yourself, and nitpicks about wording.

If nothing important is left, say "nothing important left".
```
