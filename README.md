# cacah

A fork of [JaCoCo](https://github.com/jacoco/jacoco) - the Java code coverage
library - that does not count the code the Kotlin and Compose compilers wrote.
`cacah` is Javanese for counting. Kept under `irvan-putra` so our Android builds
can measure our own code without being blocked by bytecode no call site can
reach. Nothing here is sent upstream.

**What differs from upstream**

- Three filters are added, in `org.jacoco.core`, for bytecode the Kotlin and
  Compose compilers generate and that upstream's filters do not recognise:
  1. the restart-group bookkeeping Compose emits around a composable that has a
     defaulted parameter,
  2. the generated `NoWhenBranchMatchedException` throw at the end of an
     exhaustive dispatch over a sealed set when the dispatch sits inside a
     Compose restart group,
  3. the close path the compiler writes around an inlined resource block
     (`use`) whose body cannot throw.
- Nothing else changes: no filter is removed, no counting rule is relaxed for
  handwritten code, and the public API is untouched.

**Why**

Our coverage gates ask for 100% of the code we wrote. Those three shapes are
written by the compiler, cannot be reached by any call site, and were the
difference between a gate that can be satisfied and one that cannot. Excluding
them by file or by line was not acceptable - that hides our own code when it
sits on the same line - so they are excluded by the markers the compiler itself
leaves in the bytecode, the same way the existing Kotlin and Compose filters
work.

Why a fork rather than a lower gate, a file exclusion or an upstream patch,
and where the rest of the check reasoning lives, is on
[Our five check tools](https://vanipy.com/kaji/check-tools/).

**How to use it**

JitPack builds this repository and serves each module under
`com.github.irvan-putra.cacah`, built from a tag:

    repositories { maven { url = uri("https://jitpack.io") } }
    dependencies {
        implementation("com.github.irvan-putra.cacah:org.jacoco.core:v0.8.17-cacah.1")
    }

`v0.8.17-cacah.1` is the published tag; `org.jacoco.report`, `org.jacoco.agent`
and `org.jacoco.ant` are served beside it. Pin the tag, never a branch, so the
version a measurement came from can be read back later. `jitpack.yml` asks for
JDK 21 because the build enforces it and the default image ships 17.

**What is not here**

No upstream issue, pull request or email. If a fix is small enough that upstream
would want it, that is a separate decision for the repository owner.

---

JaCoCo Java Code Coverage Library
=================================

[![Build Status](https://dev.azure.com/jacoco-org/JaCoCo/_apis/build/status/JaCoCo?branchName=master)](https://dev.azure.com/jacoco-org/JaCoCo/_build/latest?definitionId=1&branchName=master)
[![Maven Central](https://img.shields.io/maven-central/v/org.jacoco/jacoco.svg)](https://central.sonatype.com/namespace/org.jacoco)

JaCoCo is a free Java code coverage library distributed under the Eclipse Public
License.

## Starting Points

*   I want to use JaCoCo → [Download](https://www.jacoco.org/jacoco/), [Maven](https://www.jacoco.org/jacoco/trunk/doc/maven.html), [Ant](https://www.jacoco.org/jacoco/trunk/doc/ant.html), [CLI](https://www.jacoco.org/jacoco/trunk/doc/cli.html), [Other](https://www.jacoco.org/jacoco/trunk/doc/integrations.html)
*   I want to know how JaCoCo works → [Documentation](http://www.jacoco.org/jacoco/trunk/doc/)
*   I have a question → [FAQ](http://www.jacoco.org/jacoco/trunk/doc/faq.html), [Documentation](http://www.jacoco.org/jacoco/trunk/doc/), [User Forum](https://groups.google.com/forum/?fromgroups=#!forum/jacoco)
*   I found a bug → [Bug Report](https://github.com/jacoco/jacoco/issues/new/choose)
*   I have an idea → [User Forum](https://groups.google.com/forum/?fromgroups=#!forum/jacoco), [Feature Request](https://github.com/jacoco/jacoco/issues/new/choose)

The work on this repository is tracked in its [issues](https://github.com/irvan-putra/cacah/issues).

## Roadmap

Open work, grouped by area. Each line is one issue and the issue holds the detail.

**The filters**

- [Filter: generated NoWhenBranchMatchedException after a Compose restart group](https://github.com/irvan-putra/cacah/issues/1)
- [Filter: close path of an inlined resource block (use) counted as missed](https://github.com/irvan-putra/cacah/issues/2)
- [Filter: Compose restart-group bookkeeping at a defaulted parameter](https://github.com/irvan-putra/cacah/issues/3)

**Publishing and gates**

- [The agent module is not usable from JitPack as published: it silently stops instrumenting the app](https://github.com/irvan-putra/cacah/issues/4)
- [Bring every measured class to 100 now that the gate covers everything](https://github.com/irvan-putra/cacah/issues/6)
- [Mutation testing: PIT on the JVM unit tests, the gate and the first measurement](https://github.com/irvan-putra/cacah/issues/7)
