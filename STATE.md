# STATE — lane/tables-shape-b

**Where this lane starts:** `ade78763a` (lane/tables-split), `branch lane/tables-shape-b`.
Everything green except one red: `sizes: plugins/blocks.py` — budget **389**, size **457**.

**Owner ruling:** shape B — `links.py` + a words module, lane estimate ≈368.

**Next command:** `wc -l backend/app/plugins/blocks.py` → expect 457 (matches the split's tip).

**Open question:** does the words module re-export through `blocks.py` (feedparse.py is at its
738 budget and a split import would cost it +1) or change four import sites? Leaning re-export:
`block_word_texts` is SDK surface, blocks.py stays its name.

**Last thing that worked:** worktree created by `git coworktree add /tmp/wt-shapeb`.
