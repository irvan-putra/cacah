#!/usr/bin/env python3
"""Fail unless every counter of every measured class is at 100.

JaCoCo measures itself: org.jacoco.tests attaches the agent to every test module
(prepare-agent) and org.jacoco.doc aggregates the exec data into
org.jacoco.doc/target/site/jacoco-aggregate/jacoco.xml. This gate reads that
report and fails unless every counter of every product class is fully covered,
naming the counter, the class and the module that is short.

Product classes are discovered from source on disk, never from a list: every
.java file under src/ of every module of the reactor except the test modules
(*.test, *.test.validation), so a class added tomorrow is gated the day it
lands, and a class the tests never load fails as not measured at all rather
than passing quietly. A class with no source file in the repository - the
shaded agent runtime, the generated help mojo - is not hand-written product
code: it is counted in the whole-report figure and left out of the gated one,
and the gate says so in its own output.

Exit codes: 0 every figure at 100, 1 a figure is short, 2 no usable report.
"""

import argparse
import os
import sys
import xml.etree.ElementTree as ET

# Every counter JaCoCo reports. INSTRUCTION is the closest thing JaCoCo has to
# statements, METHOD to functions; COMPLEXITY and CLASS have no counterpart in
# the other repositories' four measures, so they are gated here as well.
COUNTERS = ("INSTRUCTION", "BRANCH", "LINE", "COMPLEXITY", "METHOD", "CLASS")

DEFAULT_REPORT = os.path.join(
    "org.jacoco.doc", "target", "site", "jacoco-aggregate", "jacoco.xml"
)
BUILD_POM = os.path.join("org.jacoco.build", "pom.xml")

# Not product code: the test modules carry their own harness classes, and the
# distribution module and the doc module carry no measured classes at all.
SKIP_SUFFIXES = (".test", ".test.validation")
SKIP_MODULES = ("org.jacoco.doc", "jacoco")
SKIP_FILES = ("package-info.java", "module-info.java")


def parse_report(path):
    """Return (classes, totals): classes is {name: {counter: (missed, covered)}}."""
    root = ET.parse(path).getroot()
    classes = {}
    # report-aggregate nests each module's packages inside a <group>, so the
    # packages are not direct children of <report>: iterate the whole tree or
    # a perfectly good 1 MB report reads as empty.
    for package in root.iter("package"):
        for cls in package.findall("class"):
            classes[cls.get("name")] = {
                counter.get("type"): (
                    int(counter.get("missed")),
                    int(counter.get("covered")),
                )
                for counter in cls.findall("counter")
            }
    totals = {
        counter.get("type"): (int(counter.get("missed")), int(counter.get("covered")))
        for counter in root.findall("counter")
    }
    return classes, totals


def product_modules(root):
    """Modules of the reactor that ship product code, from the build pom."""
    pom = os.path.join(root, BUILD_POM)
    if not os.path.exists(pom):
        print(
            "coverage gate: no %s; run this from the repository root" % BUILD_POM,
            file=sys.stderr,
        )
        raise SystemExit(2)
    modules = []
    with open(pom, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line.startswith("<module>"):
                continue
            path = line[len("<module>") : -len("</module>")].strip()
            module = os.path.normpath(os.path.join("org.jacoco.build", path))
            name = os.path.basename(module)
            if name in SKIP_MODULES or name.endswith(SKIP_SUFFIXES):
                continue
            modules.append(module)
    return modules


def measured_classes(root):
    """Class names JaCoCo should have measured, mapped to their module.

    A class name comes from the source file's own path, which is the only
    authority on what the class is called: JaCoCo's modules keep sources and
    tests in the same src/ tree, so the test classes are the ones whose name
    ends in Test.
    """
    found = {}
    for module in product_modules(root):
        source_dir = os.path.join(root, module, "src")
        if not os.path.isdir(source_dir):
            continue
        for directory, _, files in os.walk(source_dir):
            for name in files:
                if not name.endswith(".java") or name in SKIP_FILES:
                    continue
                if name.endswith("Test.java"):
                    continue
                path = os.path.join(directory, name)
                class_name = os.path.relpath(path, source_dir)[: -len(".java")]
                found[class_name.replace(os.sep, "/")] = module
    return found


def entries_for(class_name, classes):
    """Report entries for a class: the class itself and any nested class."""
    prefix = class_name + "$"
    return sorted(name for name in classes if name == class_name or name.startswith(prefix))


def figure(counters):
    """Sum counters into {counter: (missed, covered)}."""
    total = {}
    for counters_of_class in counters:
        for name, (missed, covered) in counters_of_class.items():
            before = total.get(name, (0, 0))
            total[name] = (before[0] + missed, before[1] + covered)
    return total


def percent(covered, total):
    if total == 0:
        return "   -  "
    return "%6.2f%%" % (100.0 * covered / total)


def print_figure(title, totals, note=None):
    print(title)
    if note:
        print("  (%s)" % note)
    for name in COUNTERS:
        missed, covered = totals.get(name, (0, 0))
        total = missed + covered
        print(
            "  %-11s %9d/%-9d %s"
            % (name.lower(), covered, total, percent(covered, total))
        )
    print()


def gate(root, report_path, max_short):
    if not os.path.exists(report_path):
        print("coverage gate: no report at %s" % report_path, file=sys.stderr)
        print(
            "coverage gate: the build did not reach org.jacoco.doc, so nothing was "
            "measured. A missing report is a failed gate, not a pass.",
            file=sys.stderr,
        )
        return 2

    classes, report_totals = parse_report(report_path)
    if not classes:
        print("coverage gate: %s holds no classes" % report_path, file=sys.stderr)
        print(
            "coverage gate: an empty report is a failed gate, not a pass.",
            file=sys.stderr,
        )
        return 1

    expected = measured_classes(root)
    if not expected:
        print(
            "coverage gate: no .java sources found under any product module's src/; "
            "run this from the repository root.",
            file=sys.stderr,
        )
        return 2

    short = []
    measured = []
    for class_name in sorted(expected):
        module = expected[class_name]
        entries = entries_for(class_name, classes)
        if not entries:
            short.append((class_name, module, None, 0, 0))
            continue
        for entry in entries:
            counters = classes[entry]
            measured.append(counters)
            for name in COUNTERS:
                missed, covered = counters.get(name, (0, 0))
                if missed:
                    short.append((entry, module, name, covered, missed + covered))

    modules = {expected[name] for name in expected}
    print("coverage gate: every class at 100 on every counter\n")
    print_figure(
        "product classes, gated (%d class%s in %d module%s)"
        % (
            len(expected),
            "" if len(expected) == 1 else "es",
            len(modules),
            "" if len(modules) == 1 else "s",
        ),
        figure(measured),
    )
    print_figure(
        "whole report, printed and not gated (%d class%s)"
        % (len(classes), "" if len(classes) == 1 else "es"),
        report_totals,
        note="includes classes with no source in the repository, such as the "
        "shaded agent runtime",
    )

    if not short:
        print("coverage gate: PASSED - every product class is at 100 on every counter")
        return 0

    print(
        "short: %d figure%s across %d class%s"
        % (
            len(short),
            "" if len(short) == 1 else "s",
            len({s[0] for s in short}),
            "" if len({s[0] for s in short}) == 1 else "es",
        )
    )
    for class_name, module, name, covered, total in short[:max_short]:
        if name is None:
            print("  %-11s not measured at all   %s   (%s)" % ("-", class_name, module))
        else:
            print(
                "  %-11s %d of %d   %s   (%s)"
                % (name.lower(), covered, total, class_name, module)
            )
    if len(short) > max_short:
        print("  ... and %d more" % (len(short) - max_short))
    print()
    print(
        "coverage gate: FAILED - %d figure%s short; every one of them has to reach "
        "100 before this gate is green" % (len(short), "" if len(short) == 1 else "s")
    )
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--root", default=".", help="repository root (default: the current directory)"
    )
    parser.add_argument(
        "--report",
        default=None,
        help="path to the aggregated jacoco.xml (default: %s)" % DEFAULT_REPORT,
    )
    parser.add_argument(
        "--max-short",
        type=int,
        default=60,
        help="how many short figures to list (default: 60)",
    )
    args = parser.parse_args(argv)
    root = os.path.abspath(args.root)
    report = args.report or os.path.join(root, DEFAULT_REPORT)
    return gate(root, report, args.max_short)


if __name__ == "__main__":
    sys.exit(main())
