# -*- coding: utf-8 -*-
from utils import live_curve_buffer as buf


def test_seq_keeps_unacked_until_contiguous_ack(tmp_path):
    buf.start_session(17, root=tmp_path)
    first = buf.append_sample({"u_rms": 230, "i_rms": 1, "p": 200, "freq": 50}, root=tmp_path)
    second = buf.append_sample({"u_rms": 231, "i_rms": 1.1, "p": 210, "freq": 50}, root=tmp_path)
    third = buf.append_sample({"u_rms": 232, "i_rms": 1.2, "p": 220, "freq": 50}, root=tmp_path)
    assert first["seq"] == 1
    assert third["seq"] == 3
    buf.mark_acked(1, job_id=17, root=tmp_path)
    left = buf.unacked_points(root=tmp_path)
    assert [p["seq"] for p in left] == [2, 3]
    buf.bind_job_id(17, root=tmp_path)
    assert buf.current_job_id(root=tmp_path) == 17
    buf.stop_session(root=tmp_path)
    assert buf.append_sample({"u_rms": 1}, root=tmp_path) is None
    assert second["u_rms"] == 231


def test_new_session_keeps_previous_unacked(tmp_path):
    buf.start_session(8, root=tmp_path)
    buf.append_sample({"p": 10}, root=tmp_path)
    buf.start_session(9, root=tmp_path)
    assert 8 in buf.leftover_job_ids(root=tmp_path)
    old = buf.unacked_points(root=buf.job_root(8, root=tmp_path))
    assert old and old[0]["seq"] == 1
    assert buf.current_job_id(root=tmp_path) == 9
