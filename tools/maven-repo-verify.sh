#!/bin/sh
# Check that the maven-repo/ tree committed in this repository is what the tag it names builds.
#
# This is the part that rots if it is left to intention: a tree edited by hand, a version published
# from a dirty working copy, a jar rebuilt after the tag moved. All of them look fine until someone
# resolves the coordinate.
#
# The comparison is by content, through tools/maven-repo-digest.py, because a jar built twice from
# the same sources is not the same bytes: the zip entries carry timestamps and bnd writes
# Bnd-LastModified into the manifest. A byte comparison would fail on every run and be switched off
# within a week. The content digest ignores those two things and changes the moment a class, a
# resource or the pom does.
#
# Usage: tools/maven-repo-verify.sh [maven-repo-dir]
set -eu

TREE=${1:-maven-repo}
[ -d "$TREE" ] || { echo "no $TREE to verify" >&2; exit 1; }

status=0
for artifact_dir in "$TREE"/org/jacoco/*/*; do
	[ -d "$artifact_dir" ] || continue
	version=$(basename "$artifact_dir")
	artifact=$(basename "$(dirname "$artifact_dir")")
	tag="v$version"

	if ! git rev-parse -q --verify "refs/tags/$tag" >/dev/null; then
		echo "$artifact $version: no tag $tag, so the tree names a version that was never tagged" >&2
		status=1
		continue
	fi

	work=$(mktemp -d)
	git archive "$tag" | tar -x -C "$work"
	(cd "$work" && SOURCE_DATE_EPOCH=$(git log -1 --format=%ct "$tag") \
		sh tools/maven-repo.sh "$version" built >/dev/null)
	rebuilt="$work/built/org/jacoco/$artifact/$version"

	if ! python3 tools/maven-repo-digest.py --compare "$artifact_dir" "$rebuilt"; then
		echo "$artifact $version: the committed artifacts are not the ones this tag builds" >&2
		status=1
	else
		echo "$artifact $version: committed artifacts match the tag"
	fi
	rm -rf "$work"
done

exit "$status"
