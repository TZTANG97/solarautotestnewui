# -*- coding: utf-8 -*-
from __future__ import annotations

from infra.logging_setup import LOG_UI_BLOCK_LIMIT, cap_log_widget


class _Doc:
    def __init__(self):
        self.limit = 0

    def setMaximumBlockCount(self, value):
        self.limit = int(value)


class _TextEdit:
    def __init__(self):
        self._doc = _Doc()

    def document(self):
        return self._doc


class _PlainEdit:
    def __init__(self):
        self.limit = 0

    def setMaximumBlockCount(self, value):
        self.limit = int(value)


def test_cap_text_edit_sets_document_limit():
    edit = _TextEdit()
    cap_log_widget(edit)
    assert edit.document().limit == LOG_UI_BLOCK_LIMIT


def test_cap_plain_edit_sets_block_limit():
    edit = _PlainEdit()
    cap_log_widget(edit, 100)
    assert edit.limit == 100
