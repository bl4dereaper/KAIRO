#!/usr/bin/env python3
"""Mini S-expression parser for KiCad files (sufficient subset: atoms, strings, lists).
Used by the Kairo LED panel KiCad generator to read official library files.
"""
from __future__ import annotations
import re

_TOKEN = re.compile(r'\s*(?:(\()|(\))|("(?:[^"\\]|\\.)*")|([^\s()]+))')


def tokenize(text):
    toks = []
    pos = 0
    n = len(text)
    while pos < n:
        m = _TOKEN.match(text, pos)
        if not m:
            break
        pos = m.end()
        if m.group(1):
            toks.append('(')
        elif m.group(2):
            toks.append(')')
        elif m.group(3):
            toks.append(('STR', m.group(3)[1:-1]))
        else:
            toks.append(('SYM', m.group(4)))
    toks.append(None)
    return toks


def parse(text):
    toks = tokenize(text)
    i = 0

    def next_atom():
        nonlocal i
        t = toks[i]
        assert t is not None, "unterminated"
        if t == '(':
            i += 1
            items = []
            while toks[i] != ')':
                items.append(next_atom())
            i += 1  # consume ')'
            return items
        elif t == ')':
            raise ValueError("unexpected )")
        else:
            i += 1
            return t[1]  # strip SYM/STR marker

    out = []
    while toks[i] is not None:
        out.append(next_atom())
    return out


def find_all(node, head):
    """Yield child lists whose first element == head."""
    if isinstance(node, list) and node and node[0] == head:
        yield node
    if isinstance(node, list):
        for c in node:
            if isinstance(c, list):
                yield from find_all(c, head)


def find(node, head):
    return next(find_all(node, head), None)


def find_str(node, head):
    n = find(node, head)
    if n and len(n) > 1 and isinstance(n[1], str):
        return n[1]
    return None


def fval(node, head):
    """First numeric value in (head a b c...)."""
    n = find(node, head)
    if n:
        for x in n[1:]:
            if isinstance(x, str):
                try:
                    return float(x)
                except ValueError:
                    pass
    return None


def all_numbers(node, head):
    n = find(node, head)
    if n:
        vals = []
        for x in n[1:]:
            if isinstance(x, str):
                try:
                    vals.append(float(x))
                except ValueError:
                    pass
        return vals
    return []


def test_self():
    p = parse('(a (b 1.5 "x y" (c)) d)')
    assert p == [['a', ['b', '1.5', 'x y', ['c']], 'd']], p
    assert find(p, 'b')[2] == 'x y'
    assert fval(p, 'b') == 1.5
    print("selftest ok")


if __name__ == "__main__":
    test_self()
