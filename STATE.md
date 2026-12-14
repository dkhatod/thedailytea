# lane/green-reds — STATE

**Last thing that worked:** the 11 staged lines are committed here; nothing else on this branch is
dirty.

**The finding:** these 11 lines are byte-identical to 5ae8de9c6 on lane/dead-green-reds
(`fix(verdict): the tally reads its root at call time...`). This branch sits **13 commits behind**
1084f1eaa, so a landing from here is a transplant; the same patch applies cleanly to the
integration tip (`git apply --check` exit 0) and both touched files are byte-identical at
196feb938 and at 27c2b20dc, so one lake run proves the same content for either tree.

**Next command:** `make verdict` in this tree (lane lake-verdict owns the one lake run at
/tmp/wt-lake); the verdict must name the run's sha and the content match.
