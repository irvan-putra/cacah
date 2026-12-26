#!/usr/bin/env python3
"""Tests for ci/check-coverage.py.

The gate is the thing that decides whether every other check is enough, so it is
tested before the build runs in CI: a gate that silently passes is worse than no
gate. Each test builds a throwaway repository layout and a report, runs the gate
against it, and asserts on the exit code and on the words the failure uses.
"""

import os
import subprocess
import sys
import tempfile
import unittest

GATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check-coverage.py")

COUNTERS = ("INSTRUCTION", "BRANCH", "LINE", "COMPLEXITY", "METHOD", "CLASS")


def covered(value):
    return {name: (0, value) for name in COUNTERS}


def short(name, missed, covered_count):
    counters = covered(covered_count)
    counters[name] = (missed, covered_count)
    return counters


def report_xml(classes, grouped=False):
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<report name="JaCoCo">']
    if grouped:
        # report-aggregate nests every module's packages inside a <group>, which
        # is what a real aggregate report looks like.
        lines.append('  <group name="org.jacoco.core">')
    packages = {}
    for class_name, counters in classes.items():
        package = class_name.rsplit("/", 1)[0] if "/" in class_name else ""
        packages.setdefault(package, []).append((class_name, counters))
    for package, entries in packages.items():
        lines.append('  <package name="%s">' % package)
        for class_name, counters in entries:
            lines.append('    <class name="%s" sourcefilename="X.java">' % class_name)
            for name in COUNTERS:
                missed, hit = counters.get(name, (0, 0))
                lines.append(
                    '      <counter type="%s" missed="%d" covered="%d"/>'
                    % (name, missed, hit)
                )
            lines.append("    </class>")
        lines.append("  </package>")
    if grouped:
        lines.append("  </group>")
    for name in COUNTERS:
        missed = sum(c.get(name, (0, 0))[0] for c in classes.values())
        hit = sum(c.get(name, (0, 0))[1] for c in classes.values())
        lines.append(
            '  <counter type="%s" missed="%d" covered="%d"/>' % (name, missed, hit)
        )
    lines.append("</report>")
    return "\n".join(lines) + "\n"


def make_repo(
    root,
    modules=("org.jacoco.core", "org.jacoco.core.test"),
    sources=(),
    report=None,
):
    build = os.path.join(root, "org.jacoco.build")
    os.makedirs(build)
    with open(os.path.join(build, "pom.xml"), "w", encoding="utf-8") as handle:
        handle.write("<project><modules>\n")
        for module in modules:
            handle.write("  <module>../%s</module>\n" % module)
        handle.write("</modules></project>\n")
    for module, class_name in sources:
        path = os.path.join(root, module, "src", *class_name.split("/")) + ".java"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("class X {}\n")
    if report is not None:
        path = os.path.join(root, "org.jacoco.doc", "target", "site", "jacoco-aggregate")
        os.makedirs(path, exist_ok=True)
        with open(os.path.join(path, "jacoco.xml"), "w", encoding="utf-8") as handle:
            handle.write(report)


def run(root):
    return subprocess.run(
        [sys.executable, GATE, "--root", root],
        capture_output=True,
        text=True,
    )


class GateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.addCleanup(self.tmp.cleanup)

    def test_every_class_at_100_passes(self):
        make_repo(
            self.root,
            sources=[("org.jacoco.core", "org/jacoco/core/analysis/Analyzer")],
            report=report_xml({"org/jacoco/core/analysis/Analyzer": covered(40)}),
        )
        result = run(self.root)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("PASSED", result.stdout)
        self.assertIn("instruction", result.stdout)

    def test_one_short_counter_fails_and_names_class_and_counter(self):
        make_repo(
            self.root,
            sources=[("org.jacoco.core", "org/jacoco/core/analysis/Analyzer")],
            report=report_xml(
                {"org/jacoco/core/analysis/Analyzer": short("BRANCH", 3, 7)}
            ),
        )
        result = run(self.root)
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("branch", result.stdout)
        self.assertIn("7 of 10", result.stdout)
        self.assertIn("org/jacoco/core/analysis/Analyzer", result.stdout)
        self.assertIn("org.jacoco.core", result.stdout)
        self.assertIn("FAILED", result.stdout)

    def test_every_counter_is_gated(self):
        for counter in COUNTERS:
            with self.subTest(counter=counter):
                with tempfile.TemporaryDirectory() as root:
                    make_repo(
                        root,
                        sources=[("org.jacoco.core", "org/jacoco/core/Analyzer")],
                        report=report_xml(
                            {"org/jacoco/core/Analyzer": short(counter, 1, 9)}
                        ),
                    )
                    result = run(root)
                    self.assertEqual(1, result.returncode, result.stdout + result.stderr)
                    self.assertIn(counter.lower(), result.stdout)

    def test_class_never_measured_fails(self):
        make_repo(
            self.root,
            sources=[
                ("org.jacoco.core", "org/jacoco/core/analysis/Analyzer"),
                ("org.jacoco.core", "org/jacoco/core/analysis/NeverLoaded"),
            ],
            report=report_xml({"org/jacoco/core/analysis/Analyzer": covered(10)}),
        )
        result = run(self.root)
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("not measured at all", result.stdout)
        self.assertIn("NeverLoaded", result.stdout)

    def test_nested_class_is_gated_with_its_outer_class(self):
        make_repo(
            self.root,
            sources=[("org.jacoco.core", "org/jacoco/core/analysis/Analyzer")],
            report=report_xml(
                {
                    "org/jacoco/core/analysis/Analyzer": covered(10),
                    "org/jacoco/core/analysis/Analyzer$1": short("LINE", 2, 3),
                }
            ),
        )
        result = run(self.root)
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("Analyzer$1", result.stdout)
        self.assertIn("line", result.stdout)

    def test_generated_class_without_source_is_printed_but_not_gated(self):
        make_repo(
            self.root,
            sources=[("org.jacoco.core", "org/jacoco/core/Analyzer")],
            report=report_xml(
                {
                    "org/jacoco/core/Analyzer": covered(10),
                    "org/jacoco/agent/rt/internal_abc/Agent": short("INSTRUCTION", 90, 0),
                }
            ),
        )
        result = run(self.root)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("whole report", result.stdout)
        self.assertIn("not gated", result.stdout)
        # the whole-report instruction figure includes the generated class: 10 of 100
        self.assertIn("10/100", result.stdout)

    def test_test_sources_are_not_gated(self):
        make_repo(
            self.root,
            sources=[
                ("org.jacoco.core", "org/jacoco/core/Analyzer"),
                ("org.jacoco.core", "org/jacoco/core/AnalyzerTest"),
            ],
            report=report_xml(
                {
                    "org/jacoco/core/Analyzer": covered(10),
                    "org/jacoco/core/AnalyzerTest": short("INSTRUCTION", 50, 0),
                }
            ),
        )
        result = run(self.root)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_test_module_sources_are_not_gated(self):
        make_repo(
            self.root,
            sources=[
                ("org.jacoco.core", "org/jacoco/core/Analyzer"),
                ("org.jacoco.core.test", "org/jacoco/core/test/Harness"),
            ],
            report=report_xml(
                {
                    "org/jacoco/core/Analyzer": covered(10),
                    "org/jacoco/core/test/Harness": short("INSTRUCTION", 5, 0),
                }
            ),
        )
        result = run(self.root)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_missing_report_fails_closed(self):
        make_repo(
            self.root,
            sources=[("org.jacoco.core", "org/jacoco/core/Analyzer")],
            report=None,
        )
        result = run(self.root)
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        self.assertIn("no report at", result.stderr)
        self.assertIn("failed gate, not a pass", result.stderr)

    def test_empty_report_fails(self):
        make_repo(
            self.root,
            sources=[("org.jacoco.core", "org/jacoco/core/Analyzer")],
            report=report_xml({}),
        )
        result = run(self.root)
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("holds no classes", result.stderr)

    def test_missing_build_pom_fails(self):
        path = os.path.join(
            self.root, "org.jacoco.doc", "target", "site", "jacoco-aggregate"
        )
        os.makedirs(path)
        with open(os.path.join(path, "jacoco.xml"), "w", encoding="utf-8") as handle:
            handle.write(report_xml({"org/jacoco/core/Analyzer": covered(10)}))
        result = run(self.root)
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        self.assertIn("org.jacoco.build", result.stderr)

    def test_report_aggregate_groups_are_read(self):
        # A real report-aggregate nests packages inside a <group>; reading only
        # the direct children of <report> turned a full report into "no classes".
        make_repo(
            self.root,
            sources=[("org.jacoco.core", "org/jacoco/core/analysis/Analyzer")],
            report=report_xml(
                {"org/jacoco/core/analysis/Analyzer": covered(40)}, grouped=True
            ),
        )
        result = run(self.root)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertNotIn("holds no classes", result.stderr)
        self.assertIn("PASSED", result.stdout)

    def test_a_short_class_inside_a_group_still_fails(self):
        make_repo(
            self.root,
            sources=[("org.jacoco.core", "org/jacoco/core/analysis/Analyzer")],
            report=report_xml(
                {"org.jacoco/core/analysis/Analyzer": short("BRANCH", 3, 7)},
                grouped=True,
            ),
        )
        result = run(self.root)
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("org/jacoco/core/analysis/Analyzer", result.stdout)


if __name__ == "__main__":
    unittest.main()
