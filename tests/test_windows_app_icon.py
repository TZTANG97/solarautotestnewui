# -*- coding: utf-8 -*-
import os

from utils.windows_app_icon import app_icon_path


def test_taskbar_icon_file_is_the_app_logo():
    path = app_icon_path()
    assert os.path.isfile(path)
    assert os.path.basename(path) == "logo.ico"
