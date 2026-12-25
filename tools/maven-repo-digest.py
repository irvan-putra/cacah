#!/usr/bin/env python3
"""Compare two artifact trees by content, not by bytes.

A jar built from the same sources twice is not the same file: the zip entries carry timestamps and
the OSGi manifest carries Bnd-LastModified. Both change on every build. So the digest here is taken
over what a consumer actually gets: the sorted entry names, their bytes, and the pom as text. That
is stable across builds and changes the moment a class, a resource or the pom does.

Usage: tools/maven-repo-digest.py <dir>            print one digest per artifact, sorted
       tools/maven-repo-digest.py --compare a b    exit 1 and name the files that differ
"""
import hashlib
import os
import sys
import zipfile

VOLATILE_MANIFEST_KEYS = ('Bnd-LastModified', 'Created-By', 'Build-Jdk', 'Built-By')


def manifest_digest(blob):
    keep = []
    for line in blob.decode('utf-8', 'replace').splitlines():
        key = line.split(':', 1)[0].strip()
        if key in VOLATILE_MANIFEST_KEYS:
            continue
        keep.append(line)
    return hashlib.sha256('\n'.join(keep).encode()).hexdigest()


def jar_digest(path):
    h = hashlib.sha256()
    with zipfile.ZipFile(path) as z:
        for name in sorted(z.namelist()):
            h.update(name.encode())
            data = z.read(name)
            if name == 'META-INF/MANIFEST.MF':
                h.update(manifest_digest(data).encode())
            else:
                h.update(hashlib.sha256(data).hexdigest().encode())
    return h.hexdigest()


def file_digest(path):
    if path.endswith('.jar'):
        return jar_digest(path)
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def digests(root):
    out = {}
    for dirpath, _, names in os.walk(root):
        for name in names:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root)
            if name.endswith(('.sha1', '.md5')):
                continue
            out[rel] = file_digest(full)
    return out


def main(argv):
    if len(argv) == 2:
        for rel, digest in sorted(digests(argv[1]).items()):
            print(digest, rel)
        return 0
    if len(argv) == 4 and argv[1] == '--compare':
        a, b = digests(argv[2]), digests(argv[3])
        problems = []
        for rel in sorted(set(a) | set(b)):
            if rel not in a:
                problems.append('missing from the committed tree: ' + rel)
            elif rel not in b:
                problems.append('committed but not produced by the tag: ' + rel)
            elif a[rel] != b[rel]:
                problems.append('different content: ' + rel)
        for line in problems:
            print(line, file=sys.stderr)
        return 1 if problems else 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
