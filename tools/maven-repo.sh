#!/bin/sh
# Lay the fork out as a static Maven repository, so a consumer can resolve it with one repository
# line and no service in the middle.
#
# The tree it writes is what GitHub Pages serves: group and artifact and version as directories,
# the pom and the jar beside each other, a checksum for every file, and maven-metadata.xml so a
# version range or a latest lookup has something to read. asm is not here: it comes from Central,
# and copying somebody else's artifacts into this repository would make us their distributor.
#
# Usage: tools/maven-repo.sh <version> [output-dir]
#   <version>     the version to publish, without the leading v: 0.8.17-cacah.6
#   [output-dir]  defaults to maven-repo
#
# Run it from the repository root. The build it drives is the same build a tag runs, so a layout
# produced any other way is not evidence of anything.
set -eu

VERSION=${1:?usage: tools/maven-repo.sh <version> [output-dir]}
OUT=${2:-maven-repo}
GROUP_PATH=org/jacoco

# The modules a consumer of the measurement tool actually resolves. org.jacoco.agent is what the
# Gradle plugin asks for, and it asks for the runtime-classified jar, so both files are laid out.
MODULES="org.jacoco.core org.jacoco.report org.jacoco.agent org.jacoco.ant org.jacoco.asm"

rm -rf "$OUT"
mkdir -p "$OUT"

echo "building $VERSION from $(git rev-parse --short HEAD)"
# The poms carry 0.8.17-SNAPSHOT. A published artifact has to carry the version the tag names,
# because a consumer resolves the coordinate it reads in the repository, not the one the build
# happened to use. Setting the version first is what makes the jar name, the pom and the directory
# agree; renaming the jar afterwards would publish a lie.
./mvnw versions:set -DnewVersion="$VERSION" -DgenerateBackupPoms=false -DprocessAllModules=true
# versions:set without processAllModules only rewrites the aggregator, which is how a build that
# said SUCCESS still produced 0.8.17-SNAPSHOT jars. Check the module pom rather than trusting it.
if ! grep -q "<version>$VERSION</version>" org.jacoco.core/pom.xml; then
	echo "versions:set did not reach org.jacoco.core/pom.xml: it still names a different version" >&2
	grep -m1 '<version>' org.jacoco.core/pom.xml >&2
	exit 1
fi
./mvnw -DskipTests -Dproject.build.outputTimestamp="${SOURCE_DATE_EPOCH:-0}" \
	-pl org.jacoco.core,org.jacoco.report,org.jacoco.agent,org.jacoco.ant,org.jacoco.asm -am package

for module in $MODULES; do
	dir="$OUT/$GROUP_PATH/$module/$VERSION"
	mkdir -p "$dir"

	target="$module/target"
	pom="$module/pom.xml"
	jar=$(ls "$target/$module-$VERSION.jar" 2>/dev/null || true)
	if [ -z "$jar" ]; then
		echo "no jar for $module at $VERSION: the build did not produce what the version says" >&2
		echo "jars present in $target:" >&2
		ls -1 "$target"/*.jar >&2 2>&1 || echo "  (none)" >&2
		exit 1
	fi

	# The pom is rewritten only where it has to be: a module that is not published keeps its
	# parent reference, because the parent is published here too.
	cp "$pom" "$dir/$module-$VERSION.pom"
	cp "$jar" "$dir/$module-$VERSION.jar"

	# Classified jars, when the module has them. org.jacoco.agent's runtime jar is the javaagent
	# itself, and the Gradle plugin resolves exactly that file.
	for classified in "$target/$module-$VERSION"-*.jar; do
		[ -f "$classified" ] || continue
		case "$classified" in
		*-sources.jar | *-javadoc.jar) continue ;;
		esac
		cp "$classified" "$dir/$(basename "$classified")"
	done

	for f in "$dir"/*; do
		(cd "$dir" && sha1sum "$(basename "$f")" >"$(basename "$f").sha1")
		(cd "$dir" && md5sum "$(basename "$f")" >"$(basename "$f").md5")
	done
done

echo "wrote $OUT"
find "$OUT" -type f | sort
