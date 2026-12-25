# Rules for anyone working in this repository

This is `cacah`, a fork of JaCoCo. These rules do not depend on remembering any
conversation; read them before you touch the repo.

## Never contact upstream

No issue, no pull request, no comment, no email, no forum post, anywhere in
`jacoco/jacoco` or its mailing lists. Not to report a bug, not to offer a fix,
not to ask a question. The fork exists so we can measure our own code, and the
owner's decision is that nothing goes upstream. If a fix here looks like
something upstream would want, that is a decision for the repository owner to
make and communicate, not for an agent.

## Say what differs

The README states plainly what this fork changes and why. When a change lands,
the README changes with it, in the same commit.

## Commits

Author and committer are `irvan-putra <irvan.putra@gmail.com>`. One change per
commit, and the message says what changed and why, in plain words.

## Before pushing

- The build and the tests that do not need upstream's infrastructure are green.
- No new branch is left behind: work lands on `main`, and any branch used on the
  way is deleted once it is merged.
- Tags are how consumers pin this fork. A tag is never moved or deleted; if a
  release is wrong, a new tag is made.
