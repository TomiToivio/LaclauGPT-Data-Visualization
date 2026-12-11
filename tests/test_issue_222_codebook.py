"""Test the shared-codebook reader (#222). Synthetic codebook only."""

from __future__ import annotations

import textwrap

import pytest

from laclaugpt_visualization.codebook import annotation_label, load_codebook

SAMPLE = """
codebook_id: ai26
format_version: "1"
version: "2026-12-08"
title: Synthetic
project: ai26
scope:
  arenas: [parliamentary]
entries:
  - kind: sign
    id: artificial_intelligence
    english:
      signified: Artificial intelligence
      definition: "Synthetic definition."
    finnish:
      signified: Tekoäly
      definition: "Synteettinen määritelmä."
"""


def _write(tmp_path, body: str):
    path = tmp_path / "codebook.yaml"
    path.write_text(textwrap.dedent(body), encoding="utf-8")
    return path


def test_labels_follow_the_selected_language(tmp_path):
    book = load_codebook(_write(tmp_path, SAMPLE))
    assert book.label("artificial_intelligence") == "Artificial intelligence"
    assert book.label("artificial_intelligence", "finnish") == "Tekoäly"


def test_unknown_id_falls_back_to_the_id_not_an_error(tmp_path):
    book = load_codebook(_write(tmp_path, SAMPLE))
    assert book.label("not_in_the_codebook") == "not_in_the_codebook"


def test_scope_marks_out_of_arena_sources_inactive(tmp_path):
    book = load_codebook(_write(tmp_path, SAMPLE))
    assert book.arena_active("parliamentary") is True
    assert book.arena_active("elites") is False


def test_duplicate_ids_are_refused(tmp_path):
    body = SAMPLE + SAMPLE.split("entries:", 1)[1]
    with pytest.raises(ValueError):
        load_codebook(_write(tmp_path, body))


def test_annotation_label_carries_the_codebook_version(tmp_path):
    book = load_codebook(_write(tmp_path, SAMPLE))
    label = annotation_label({"entry_id": "artificial_intelligence"}, book, lang="finnish")
    assert label == "Tekoäly (ai26 2026-12-08)"
