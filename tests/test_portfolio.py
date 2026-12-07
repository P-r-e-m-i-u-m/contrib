from contrib.portfolio import render_html, render_markdown

PRS = [
    {
        "number": 1,
        "title": "Add parser",
        "url": "https://github.com/a/b/pull/1",
        "repository": {"nameWithOwner": "a/b"},
        "closedAt": "2026-01-02T00:00:00Z",
    },
    {
        "number": 2,
        "title": "Fix <crash>",
        "url": "https://github.com/a/b/pull/2",
        "repository": {"nameWithOwner": "a/b"},
        "closedAt": "2026-02-02T00:00:00Z",
    },
    {
        "number": 3,
        "title": "Docs",
        "url": "https://github.com/c/d/pull/3",
        "repository": {"nameWithOwner": "c/d"},
        "closedAt": "2026-03-02T00:00:00Z",
    },
]


def test_markdown_groups_by_repo():
    out = render_markdown(PRS)
    assert "## a/b" in out
    assert "## c/d" in out
    assert "3 merged pull requests across 2 projects" in out


def test_markdown_orders_newest_first_inside_repo():
    out = render_markdown(PRS)
    assert out.index("#2 Fix <crash>") < out.index("#1 Add parser")


def test_html_escapes_titles():
    out = render_html(PRS)
    assert "&lt;crash&gt;" in out
    assert "<crash>" not in out


def test_html_has_one_section_per_repo():
    out = render_html(PRS)
    assert out.count("<section>") == 2
