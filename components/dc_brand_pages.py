# -*- coding: utf-8 -*-
"""直流 2/3/4 与直流 1 同一套品牌页：致茂 / 蓝电 / 爱科 / 是德。

蓝电单机走各自的 IP:端口（Modbus），不和直流 1 共用同一个地址记忆。
"""
from __future__ import annotations

from PyQt5 import QtCore, QtWidgets
from PyQt5.QtCore import QLocale
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

LIMIT_FIELDS = (
    ("ovp", "输出过压保护(V)"),
    ("ocp", "过流保护(A)"),
    ("load_ocp", "负载过流保护(A)"),
    ("source_opp_kw", "电源功率保护(kW)"),
    ("load_opp_kw", "负载功率保护(kW)"),
    ("overload_comp_v", "过载补偿电压(V)"),
    ("overload_detect_v", "过载电压检测(V)"),
    ("volt_upper", "电压上限(V)"),
    ("volt_lower", "电压下限(V)"),
    ("curr_upper", "电流上限(A)"),
    ("curr_lower", "电流下限(A)"),
    ("pow_upper_kw", "功率上限(kW)"),
    ("pow_lower_kw", "功率下限(kW)"),
)

DEVICE_TYPES = ("chroma", "bluesight", "itech", "keysight")
STACK_INDEX = (0, 1, 2, 0)
FACTOR_NAME = {
    "chroma": "Chroma",
    "bluesight": "Bluesight",
    "itech": "Itech",
    "keysight": "Keysight",
}
BRAND_LABELS = ["Chroma", "Bluesight", "爱科(Itech)", "是德(Keysight)"]


def sync_connect_buttons(ui, channel: int, connected: bool) -> None:
    refs = (getattr(ui, "_dc_brand_refs", None) or {}).get(int(channel))
    if not refs:
        return
    text = "取消连接" if connected else "连接"
    for key in ("bs", "itech"):
        panel = refs.get(key) or {}
        btn = panel.get("btn_connect")
        if btn is not None:
            btn.setText(text)


def _resolve_dc_page(ui, channel: int):
    """直流 1～4 在固定页；第 5 路起是后加的，不能再用 channel+1 去取。"""
    channel = int(channel)
    extra = (getattr(ui, "_extra_dc_pages", None) or {}).get(channel) or {}
    page = extra.get("page")
    if page is not None:
        return page
    stacked = getattr(ui, "stackedWidget", None)
    if stacked is None:
        return None
    try:
        fixed = stacked.widget(channel + 1)
    except Exception:
        fixed = None
    grid_name = "_grid_comboBox_DC%d" % channel
    if fixed is not None and getattr(fixed, grid_name, None) is not None:
        return fixed
    for index in range(stacked.count()):
        widget = stacked.widget(index)
        if widget is not None and getattr(widget, grid_name, None) is not None:
            return widget
    return fixed


def install_dc_brand_page(ui, channel: int, hooks: dict) -> bool:
    """把已有的致茂网格收进面包屑，并加上蓝电、爱科页。"""
    channel = int(channel)
    page = _resolve_dc_page(ui, channel)
    layout = page.layout() if page is not None else None
    grid = getattr(page, "_grid_comboBox_DC%d" % channel, None)
    if layout is None or grid is None:
        return False
    if getattr(page, "_dc_brand_installed", False):
        return True

    bs = _build_bluesight_panel(channel)
    itech = _build_itech_panel(channel)
    stack = QStackedWidget()
    stack.addWidget(grid)
    stack.addWidget(bs["container"])
    stack.addWidget(itech["container"])
    layout.removeWidget(grid)

    from components.breadcrumb import BreadcrumbWidget

    crumb = BreadcrumbWidget(BRAND_LABELS)

    def _on_brand(idx, ch=channel, stk=stack):
        if idx < 0 or idx >= len(DEVICE_TYPES):
            return
        kind = DEVICE_TYPES[idx]
        stk.setCurrentIndex(STACK_INDEX[idx])
        hooks["set_type"](ch, kind)
        ctrl = hooks["controller"](ch)
        if ctrl is not None and getattr(ctrl, "connected", False):
            hooks["set_factor"](ch, FACTOR_NAME.get(kind, "Chroma"))
        from utils.ui_field_helpers import remember_value

        remember_value("device.dc%d.brand_idx" % ch, str(idx))

    crumb.indexChanged.connect(_on_brand)
    layout.addWidget(crumb)
    layout.addWidget(stack, 1)
    _bind_bluesight(ui, channel, bs, hooks)
    _bind_itech(ui, channel, itech, hooks)
    page._dc_brand_installed = True
    refs = getattr(ui, "_dc_brand_refs", None)
    if refs is None:
        refs = {}
        ui._dc_brand_refs = refs
    refs[channel] = {"bs": bs, "itech": itech, "crumb": crumb, "stack": stack}

    from utils.ui_field_helpers import last_value

    saved = last_value("device.dc%d.brand_idx" % channel, "")
    if saved.isdigit() and int(saved) in range(len(DEVICE_TYPES)):
        crumb.setIndex(int(saved))
    return True


def _build_bluesight_panel(channel: int) -> dict:
    from components.buttons import ButtonStyle, apply_button_style
    from components.timeline import TimelineWidget, _CONNECT_BTN_QSS, _INPUT_QSS, _LOG_QSS, param_row
    from utils.ui_field_helpers import last_value

    container = QWidget()
    container.setStyleSheet("background: transparent;")
    lay = QVBoxLayout(container)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(0)
    timeline = TimelineWidget()

    ip_edit = QtWidgets.QLineEdit()
    ip_edit.setObjectName("lineEdit_bluesight_DC%d_IP" % channel)
    ip_edit.setPlaceholderText("如 192.168.1.100")
    ip_edit.setStyleSheet(_INPUT_QSS)
    ip_edit.setText(last_value("dc%d.ip" % channel, ""))
    port_edit = QtWidgets.QLineEdit()
    port_edit.setObjectName("lineEdit_bluesight_DC%d_Port" % channel)
    port_edit.setPlaceholderText("502")
    port_edit.setStyleSheet(_INPUT_QSS)
    port_edit.setText(last_value("dc%d.port" % channel, "502"))
    btn_connect = QPushButton("连接")
    btn_connect.setStyleSheet(_CONNECT_BTN_QSS)
    btn_connect.setFixedWidth(120)
    btn_connect.setCursor(QtCore.Qt.PointingHandCursor)
    connect_content = QWidget()
    connect_content.setStyleSheet("background: transparent;")
    cl = QHBoxLayout(connect_content)
    cl.setContentsMargins(0, 0, 0, 0)
    cl.setSpacing(8)
    cl.addWidget(param_row([("IP:", ip_edit), ("端口:", port_edit)]), 1)
    cl.addWidget(btn_connect)
    timeline.addStep("设备连接", connect_content)

    combo_mode = QComboBox()
    combo_mode.addItems(["原始负载", "SAS", "电池模拟器"])
    combo_mode.setStyleSheet(_INPUT_QSS)
    combo_mode.setMinimumWidth(140)
    btn_apply_mode = QPushButton("应用模式")
    apply_button_style(btn_apply_mode, ButtonStyle.PRIMARY)
    mode_content = QWidget()
    mode_content.setStyleSheet("background: transparent;")
    ml = QHBoxLayout(mode_content)
    ml.setContentsMargins(0, 0, 0, 0)
    ml.setSpacing(8)
    ml.addWidget(param_row([("工作模式:", combo_mode)]), 1)
    ml.addWidget(btn_apply_mode)
    timeline.addStep("模式选择", mode_content)

    stacked_params = QStackedWidget()
    sas_widget = QWidget()
    sas_widget.setStyleSheet("background: transparent;")
    sf_lay = QtWidgets.QGridLayout(sas_widget)
    sf_lay.setContentsMargins(0, 0, 0, 0)
    sp_pmpp = _spin(3, 0.001, 1000.0, 8.0)
    sp_umpp = _spin(2, 0.0, 2000.0, 650.0)
    sp_ff = _spin(2, 0.25, 0.95, 0.85, step=0.01)
    sf_lay.addWidget(QLabel("Pmpp_stc (kW):"), 0, 0)
    sf_lay.addWidget(sp_pmpp, 0, 1)
    sf_lay.addWidget(QLabel("Umpp_stc (V):"), 0, 2)
    sf_lay.addWidget(sp_umpp, 0, 3)
    sf_lay.addWidget(QLabel("填充因子:"), 1, 0)
    sf_lay.addWidget(sp_ff, 1, 1)
    btn_send_curve = QPushButton("下发曲线参数（已连接可反复下发）")
    apply_button_style(btn_send_curve, ButtonStyle.INFO)
    sf_lay.addWidget(btn_send_curve, 1, 2, 1, 2)
    btn_send_all = QPushButton("同一套参数下发到全部已连接蓝电")
    btn_send_all.setObjectName("pushButton_bluesight_DC%d_send_all" % channel)
    apply_button_style(btn_send_all, ButtonStyle.PRIMARY)
    sf_lay.addWidget(btn_send_all, 2, 0, 1, 4)

    orig_widget = QWidget()
    orig_widget.setStyleSheet("background: transparent;")
    orig_lay = QVBoxLayout(orig_widget)
    orig_lay.setContentsMargins(0, 0, 0, 0)
    outmode_row = QHBoxLayout()
    outmode_row.addWidget(QLabel("输出模式:"))
    combo_outmode = QComboBox()
    combo_outmode.addItems(["恒压", "恒流", "恒功率", "恒阻"])
    combo_outmode.setStyleSheet(_INPUT_QSS)
    btn_apply_outmode = QPushButton("下发负载参数")
    apply_button_style(btn_apply_outmode, ButtonStyle.PRIMARY)
    outmode_row.addWidget(combo_outmode)
    outmode_row.addWidget(btn_apply_outmode)
    outmode_row.addStretch(1)
    orig_lay.addLayout(outmode_row)
    params_stack = QStackedWidget()
    params_stack.addWidget(_param_page([
        ("输出电压(V):", {"dec": 3, "min": 0.0, "max": 2000.0}),
        ("电源内阻(Ω):", {"dec": 6, "min": 0.0, "max": 1e9}),
    ]))
    params_stack.addWidget(_param_page([
        ("输出电流(A):", {"dec": 4, "min": 0.0, "max": 10000.0}),
    ]))
    params_stack.addWidget(_param_page([
        ("输出功率(kW):", {"dec": 4, "min": 0.0, "max": 30.0}),
    ]))
    params_stack.addWidget(_param_page([
        ("负载电阻(Ω):", {"dec": 6, "min": 0.0, "max": 1e9}),
    ]))
    orig_lay.addWidget(params_stack)
    stacked_params.addWidget(sas_widget)
    stacked_params.addWidget(orig_widget)
    stacked_params.setCurrentIndex(1)
    timeline.addStep("参数设置", stacked_params, stretch=True)

    limit_widget, limit_edits, chk_remote, chk_auto, btn_save_limits = _build_limit_panel()
    timeline.addStep("保护与输出上限", limit_widget)

    btn_on = QPushButton("打开输出")
    apply_button_style(btn_on, ButtonStyle.SUCCESS)
    btn_off = QPushButton("关闭输出")
    apply_button_style(btn_off, ButtonStyle.DANGER)
    out_content = QWidget()
    out_content.setStyleSheet("background: transparent;")
    ol = QHBoxLayout(out_content)
    ol.setContentsMargins(0, 0, 0, 0)
    ol.addWidget(btn_on)
    ol.addWidget(btn_off)
    ol.addStretch(1)
    timeline.addStep("输出控制", out_content)

    log_edit = QTextEdit()
    log_edit.setReadOnly(True)
    log_edit.setStyleSheet(_LOG_QSS)
    timeline.addStep("操作日志", log_edit, stretch=True)
    timeline.finalize()
    lay.addWidget(timeline)
    return {
        "container": container,
        "ip_edit": ip_edit,
        "port_edit": port_edit,
        "btn_connect": btn_connect,
        "combo_mode": combo_mode,
        "btn_apply_mode": btn_apply_mode,
        "stacked_params": stacked_params,
        "sp_pmpp": sp_pmpp,
        "sp_umpp": sp_umpp,
        "sp_ff": sp_ff,
        "btn_send_curve": btn_send_curve,
        "btn_send_all": btn_send_all,
        "combo_outmode": combo_outmode,
        "btn_apply_outmode": btn_apply_outmode,
        "params_stack": params_stack,
        "btn_on": btn_on,
        "btn_off": btn_off,
        "log_edit": log_edit,
        "limit_edits": limit_edits,
        "chk_remote_comp": chk_remote,
        "chk_fault_auto_reset": chk_auto,
        "btn_save_limits": btn_save_limits,
        "slot": "dc%d" % channel,
    }


def _build_itech_panel(channel: int) -> dict:
    from components.buttons import ButtonStyle, apply_button_style
    from components.timeline import TimelineWidget, _CONNECT_BTN_QSS, _INPUT_QSS, _LOG_QSS, param_row

    container = QWidget()
    container.setStyleSheet("background: transparent;")
    lay = QVBoxLayout(container)
    lay.setContentsMargins(0, 0, 0, 0)
    timeline = TimelineWidget()

    comm_mode = QComboBox()
    comm_mode.addItems(["串口", "IP"])
    comm_mode.setStyleSheet(_INPUT_QSS)
    serial_combo = QComboBox()
    serial_combo.setEditable(True)
    serial_combo.setMinimumWidth(200)
    serial_combo.setStyleSheet(_INPUT_QSS)
    ip_edit = QtWidgets.QLineEdit()
    ip_edit.setObjectName("lineEdit_itech_DC%d_IP" % channel)
    ip_edit.setPlaceholderText("如 192.168.1.100")
    ip_edit.setStyleSheet(_INPUT_QSS)
    ip_edit.setVisible(False)
    port_edit = QtWidgets.QLineEdit()
    port_edit.setObjectName("lineEdit_itech_DC%d_Port" % channel)
    port_edit.setPlaceholderText("30000")
    port_edit.setStyleSheet(_INPUT_QSS)
    port_edit.setText("30000")
    port_edit.setVisible(False)
    btn_connect = QPushButton("连接")
    btn_connect.setStyleSheet(_CONNECT_BTN_QSS)
    btn_connect.setFixedWidth(120)

    def _toggle_mode(text, serial=serial_combo, ip=ip_edit, port=port_edit):
        use_ip = text == "IP"
        serial.setVisible(not use_ip)
        ip.setVisible(use_ip)
        port.setVisible(use_ip)

    comm_mode.currentTextChanged.connect(_toggle_mode)
    row = QWidget()
    row.setStyleSheet("background: transparent;")
    rl = QHBoxLayout(row)
    rl.setContentsMargins(0, 0, 0, 0)
    rl.addWidget(param_row([("通讯:", comm_mode), ("地址:", serial_combo)]), 1)
    rl.addWidget(ip_edit)
    rl.addWidget(port_edit)
    rl.addWidget(btn_connect)
    timeline.addStep("设备连接", row)

    vmp = _text("220")
    voc = _text("250")
    imp = _text("10")
    isc = _text("12")
    iv = QWidget()
    iv.setStyleSheet("background: transparent;")
    ig = QtWidgets.QGridLayout(iv)
    ig.addWidget(QLabel("Vmp"), 0, 0)
    ig.addWidget(vmp, 0, 1)
    ig.addWidget(QLabel("Voc"), 0, 2)
    ig.addWidget(voc, 0, 3)
    ig.addWidget(QLabel("Imp"), 1, 0)
    ig.addWidget(imp, 1, 1)
    ig.addWidget(QLabel("Isc"), 1, 2)
    ig.addWidget(isc, 1, 3)
    btn_send = QPushButton("下发 IV")
    apply_button_style(btn_send, ButtonStyle.INFO)
    ig.addWidget(btn_send, 2, 0, 1, 4)
    timeline.addStep("IV 参数", iv)

    btn_on = QPushButton("打开输出")
    apply_button_style(btn_on, ButtonStyle.SUCCESS)
    btn_off = QPushButton("关闭输出")
    apply_button_style(btn_off, ButtonStyle.DANGER)
    out = QWidget()
    ol = QHBoxLayout(out)
    ol.setContentsMargins(0, 0, 0, 0)
    ol.addWidget(btn_on)
    ol.addWidget(btn_off)
    ol.addStretch(1)
    timeline.addStep("输出控制", out)
    log_edit = QTextEdit()
    log_edit.setReadOnly(True)
    log_edit.setStyleSheet(_LOG_QSS)
    timeline.addStep("操作日志", log_edit, stretch=True)
    timeline.finalize()
    lay.addWidget(timeline)
    return {
        "container": container,
        "comm_mode_combo": comm_mode,
        "itech_serial_combo": serial_combo,
        "ip_edit": ip_edit,
        "port_edit": port_edit,
        "btn_connect": btn_connect,
        "textEdit_Vmp": vmp,
        "textEdit_Voc": voc,
        "textEdit_Imp": imp,
        "textEdit_Isc": isc,
        "btn_send": btn_send,
        "btn_on": btn_on,
        "btn_off": btn_off,
        "log_edit": log_edit,
    }


def _copy_spin_values(src_stack, dst_stack) -> None:
    if src_stack is None or dst_stack is None:
        return
    count = min(src_stack.count(), dst_stack.count())
    for index in range(count):
        src_spins = src_stack.widget(index).findChildren(QDoubleSpinBox)
        dst_spins = dst_stack.widget(index).findChildren(QDoubleSpinBox)
        for src_spin, dst_spin in zip(src_spins, dst_spins):
            dst_spin.setValue(src_spin.value())


def _copy_limit_panel(source, target, channel) -> None:
    src_edits = source.get("limit_edits") or {}
    dst_edits = target.get("limit_edits") or {}
    if not src_edits or not dst_edits:
        return
    raw = {}
    for key, edit in src_edits.items():
        text = edit.text().strip() if edit is not None and hasattr(edit, "text") else ""
        raw[key] = text
        dst = dst_edits.get(key)
        if dst is not None and hasattr(dst, "setText"):
            dst.setText(text)
    src_remote = source.get("chk_remote_comp")
    src_auto = source.get("chk_fault_auto_reset")
    raw["remote_comp"] = bool(src_remote.isChecked()) if src_remote is not None else False
    raw["fault_auto_reset"] = bool(src_auto.isChecked()) if src_auto is not None else True
    dst_remote = target.get("chk_remote_comp")
    dst_auto = target.get("chk_fault_auto_reset")
    if dst_remote is not None:
        dst_remote.setChecked(raw["remote_comp"])
    if dst_auto is not None:
        dst_auto.setChecked(raw["fault_auto_reset"])
    from utils.dc_software_limits import normalize_slot, save_slot

    save_slot(_ui_slot(channel), normalize_slot(raw))


def broadcast_bluesight_curve(ui, source_channel, hooks, writer=None, load_writer=None) -> list:
    """把当前蓝点页的模式、曲线/负载参数和软件上限同步到其它蓝点，并下发到已连接的台子。

    IP 仍是各路自己的。未连接的只更新页面，不发命令。
    writer(client, pmpp, umpp, ff) 返回 (ok, msg)，测试可替换。
    """
    refs = getattr(ui, "_dc_brand_refs", None) or {}
    source = (refs.get(int(source_channel)) or {}).get("bs")
    if not source:
        QtWidgets.QMessageBox.warning(None, "批量下发", "当前页没有蓝电参数")
        return []
    mode = int(source["combo_mode"].currentIndex())
    if mode not in (0, 1):
        QtWidgets.QMessageBox.information(None, "批量下发", "请先选择原始负载或 SAS，再同步到其它蓝点。")
        return []
    pmpp = float(source["sp_pmpp"].value())
    umpp = float(source["sp_umpp"].value())
    ff = float(source["sp_ff"].value())
    lines = []

    def _default_writer(client, pmpp_kw, umpp_v, fill):
        from scpi_to_modbustcp import BluesightCurveSTC, BluesightTranslator

        tr = BluesightTranslator(client, device_id=1)
        mode_ok, mode_msg = tr.translate("SYST:MODE SAS")
        curve_ok, curve_msg = tr.write_curve_block(
            stc=BluesightCurveSTC(pmpp_stc_kw=pmpp_kw, umpp_stc_v=umpp_v, fill_factor=fill)
        )
        ok = bool(mode_ok and curve_ok)
        msg = "模式 %s；曲线 %s" % (
            "OK" if mode_ok else (mode_msg or "FAIL"),
            "OK" if curve_ok else (curve_msg or "FAIL"),
        )
        return ok, msg

    def _default_load_writer(client, panel):
        from scpi_to_modbustcp import BluesightTranslator

        tr = BluesightTranslator(client, device_id=1)
        mode_ok, mode_msg = tr.translate("SYST:MODE 0")
        idx = panel["combo_outmode"].currentIndex()
        spins = panel["params_stack"].widget(idx).findChildren(QDoubleSpinBox)
        if idx == 0:
            ok, msg = tr.write_original_load_params(
                0, voltage_v=spins[0].value(), r_internal_ohm=spins[1].value()
            )
        elif idx == 1:
            ok, msg = tr.write_original_load_params(1, current_a=spins[0].value())
        elif idx == 2:
            ok, msg = tr.write_original_load_params(2, power_kw=spins[0].value())
        else:
            ok, msg = tr.write_original_load_params(3, r_load_ohm=spins[0].value())
        return bool(mode_ok and ok), "模式 %s；负载 %s" % (
            "OK" if mode_ok else (mode_msg or "FAIL"),
            "OK" if ok else (msg or "FAIL"),
        )

    send = writer or _default_writer
    send_load = load_writer or _default_load_writer
    try:
        _copy_limit_panel(source, source, source_channel)
    except Exception:
        pass
    for ch in sorted(int(k) for k in refs):
        other = (refs.get(ch) or {}).get("bs")
        if not other:
            continue
        other["combo_mode"].setCurrentIndex(mode)
        other["sp_pmpp"].setValue(pmpp)
        other["sp_umpp"].setValue(umpp)
        other["sp_ff"].setValue(ff)
        if source.get("combo_outmode") is not None and other.get("combo_outmode") is not None:
            other["combo_outmode"].setCurrentIndex(source["combo_outmode"].currentIndex())
            _copy_spin_values(source.get("params_stack"), other.get("params_stack"))
            if other.get("stacked_params") is not None:
                other["stacked_params"].setCurrentIndex(0 if mode == 1 else 1)
        if ch != int(source_channel):
            try:
                _copy_limit_panel(source, other, ch)
            except Exception as exc:
                lines.append("DC%d 软件上限同步失败 %s" % (ch, exc))
        ctrl = hooks["controller"](ch) if hooks else None
        client = getattr(ctrl, "client", None) if ctrl is not None else None
        if client is None:
            lines.append("DC%d 未连接，参数已写到页面" % ch)
            continue
        try:
            from utils.dc_software_limits import first_fail_reason

            if mode == 1:
                lim_reason = first_fail_reason(_ui_slot(ch), pmpp_kw=pmpp, umpp_v=umpp, ff=ff)
                if lim_reason:
                    ok, msg = False, lim_reason
                else:
                    ok, msg = send(client, pmpp, umpp, ff)
            else:
                lim_kwargs = {}
                idx = other["combo_outmode"].currentIndex() if other.get("combo_outmode") is not None else -1
                spins = (
                    other["params_stack"].widget(idx).findChildren(QDoubleSpinBox)
                    if other.get("params_stack") is not None and idx >= 0
                    else []
                )
                if idx == 0 and spins:
                    lim_kwargs["volt"] = spins[0].value()
                elif idx == 1 and spins:
                    lim_kwargs["curr"] = spins[0].value()
                elif idx == 2 and spins:
                    lim_kwargs["pow_kw"] = spins[0].value()
                lim_reason = first_fail_reason(_ui_slot(ch), **lim_kwargs) if lim_kwargs else ""
                if lim_reason:
                    ok, msg = False, lim_reason
                else:
                    ok, msg = send_load(client, other)
        except Exception as exc:
            ok, msg = False, str(exc)
        if ok and mode == 1:
            try:
                hooks["save_stc"](ch, {"pmpp": pmpp, "umpp": umpp, "ff": ff})
            except Exception:
                pass
        lines.append("DC%d %s %s" % (ch, "OK" if ok else "FAIL", msg))
    text = "\n".join(lines) or "没有其它直流路"
    QtWidgets.QMessageBox.information(None, "批量下发", text[:1200])
    return lines


def _bind_bluesight(ui, channel, panel, hooks) -> None:
    label = "DC%d" % channel

    def _log(text):
        panel["log_edit"].append(text)
        hooks["log"]("[%s Bluesight] %s" % (label, text))

    def _client():
        ctrl = hooks["controller"](channel)
        return getattr(ctrl, "client", None) if ctrl is not None else None

    def _sync_mode():
        idx = panel["combo_mode"].currentIndex()
        panel["stacked_params"].setCurrentIndex(0 if idx == 1 else 1)

    def _connect():
        from utils.ui_field_helpers import remember_value

        hooks["set_type"](channel, "bluesight")
        ip = panel["ip_edit"].text().strip()
        port = panel["port_edit"].text().strip() or "502"
        remember_value("dc%d.ip" % channel, ip)
        remember_value("dc%d.port" % channel, port)
        if not ip:
            QtWidgets.QMessageBox.warning(None, "提示", "请输入蓝电直流电源%d的 IP" % channel)
            return
        addr = "%s:%s" % (ip, port)
        hooks["set_address"](channel, addr)
        _log("正在连接 %s ..." % addr)
        hooks["connect"](channel)
        ctrl = hooks["controller"](channel)
        ok = ctrl is not None and getattr(ctrl, "connected", False)
        _log("连接成功 %s" % addr if ok else "连接失败 %s" % addr)
        sync_connect_buttons(ui, channel, ok)

    def _disconnect():
        _log("正在断开连接 ...")
        hooks["disconnect"](channel)
        _log("已断开连接")
        sync_connect_buttons(ui, channel, False)

    def _toggle():
        if panel["btn_connect"].text() == "取消连接":
            _disconnect()
        else:
            _connect()

    def _apply_mode():
        idx = panel["combo_mode"].currentIndex()
        if idx == 2:
            _sync_mode()
            QtWidgets.QMessageBox.information(None, "提示", "暂未开发")
            return
        client = _client()
        if client is None:
            QtWidgets.QMessageBox.warning(None, "提示", "未连接 Modbus，无法设置模式")
            return
        from scpi_to_modbustcp import BluesightTranslator

        tr = BluesightTranslator(client, device_id=1)
        mode_name = "原始负载" if idx == 0 else "SAS"
        ok, msg = tr.translate("SYST:MODE 0" if idx == 0 else "SYST:MODE SAS")
        _sync_mode()
        _log("模式下发 %s: %s" % (mode_name, "OK" if ok else "FAIL"))
        fn = QtWidgets.QMessageBox.information if ok else QtWidgets.QMessageBox.warning
        fn(None, "模式下发", (msg or "")[:800])

    def _send_curve():
        client = _client()
        if client is None:
            QtWidgets.QMessageBox.warning(None, "提示", "未连接 Modbus，无法发送曲线")
            return
        if panel["combo_mode"].currentIndex() != 1:
            QtWidgets.QMessageBox.information(None, "提示", "请先选 SAS 并应用模式，再下发曲线。")
            return
        from scpi_to_modbustcp import BluesightCurveSTC, BluesightTranslator
        from utils.dc_software_limits import first_fail_reason

        pmpp = panel["sp_pmpp"].value()
        umpp = panel["sp_umpp"].value()
        ff = panel["sp_ff"].value()
        lim_reason = first_fail_reason(_ui_slot(channel), pmpp_kw=pmpp, umpp_v=umpp, ff=ff)
        if lim_reason:
            QtWidgets.QMessageBox.warning(None, "软件上限", lim_reason)
            return
        tr = BluesightTranslator(client, device_id=1)
        ok, msg = tr.write_curve_block(stc=BluesightCurveSTC(pmpp_stc_kw=pmpp, umpp_stc_v=umpp, fill_factor=ff))
        if ok:
            hooks["save_stc"](channel, {"pmpp": pmpp, "umpp": umpp, "ff": ff})
        _log("曲线发送: %s" % ("OK" if ok else "FAIL"))
        fn = QtWidgets.QMessageBox.information if ok else QtWidgets.QMessageBox.warning
        fn(None, "曲线发送", (msg or "")[:800])

    def _apply_load():
        client = _client()
        if client is None or panel["combo_mode"].currentIndex() != 0:
            if client is None:
                QtWidgets.QMessageBox.warning(None, "提示", "未连接 Modbus，无法设置参数")
            return
        from scpi_to_modbustcp import BluesightTranslator

        tr = BluesightTranslator(client, device_id=1)
        idx = panel["combo_outmode"].currentIndex()
        spins = panel["params_stack"].widget(idx).findChildren(QDoubleSpinBox)
        names = ["恒压", "恒流", "恒功率", "恒阻"]
        from utils.dc_software_limits import first_fail_reason

        lim_kwargs = {}
        if idx == 0:
            lim_kwargs["volt"] = spins[0].value()
        elif idx == 1:
            lim_kwargs["curr"] = spins[0].value()
        elif idx == 2:
            lim_kwargs["pow_kw"] = spins[0].value()
        lim_reason = first_fail_reason(_ui_slot(channel), **lim_kwargs) if lim_kwargs else ""
        if lim_reason:
            QtWidgets.QMessageBox.warning(None, "软件上限", lim_reason)
            return
        if idx == 0:
            ok, msg = tr.write_original_load_params(0, voltage_v=spins[0].value(), r_internal_ohm=spins[1].value())
        elif idx == 1:
            ok, msg = tr.write_original_load_params(1, current_a=spins[0].value())
        elif idx == 2:
            ok, msg = tr.write_original_load_params(2, power_kw=spins[0].value())
        else:
            ok, msg = tr.write_original_load_params(3, r_load_ohm=spins[0].value())
        _log("原始负载 %s: %s" % (names[idx], "OK" if ok else "FAIL"))
        fn = QtWidgets.QMessageBox.information if ok else QtWidgets.QMessageBox.warning
        fn(None, "原始负载输出", (msg or "")[:800])

    panel["combo_mode"].currentIndexChanged.connect(lambda *_a: _sync_mode())
    panel["combo_outmode"].currentIndexChanged.connect(
        lambda *_a: panel["params_stack"].setCurrentIndex(panel["combo_outmode"].currentIndex())
    )
    panel["btn_connect"].clicked.connect(_toggle)
    panel["btn_apply_mode"].clicked.connect(_apply_mode)
    panel["btn_send_curve"].clicked.connect(_send_curve)
    panel["btn_send_all"].clicked.connect(
        lambda: broadcast_bluesight_curve(ui, channel, hooks)
    )
    panel["btn_apply_outmode"].clicked.connect(_apply_load)
    if panel.get("btn_save_limits") is not None:
        panel["btn_save_limits"].clicked.connect(
            lambda: _save_bluesight_limits(panel, channel, hooks)
        )
        fill_bluesight_limit_panel(panel, channel)
    panel["btn_on"].clicked.connect(lambda: hooks["open_output"](channel))
    panel["btn_off"].clicked.connect(lambda: hooks["close_output"](channel))


def _bind_itech(ui, channel, panel, hooks) -> None:
    label = "DC%d" % channel

    def _log(text):
        panel["log_edit"].append(text)
        hooks["log"]("[%s Itech] %s" % (label, text))

    def _connect():
        hooks["set_type"](channel, "itech")
        if panel["comm_mode_combo"].currentText() == "IP":
            ip = panel["ip_edit"].text().strip()
            port = panel["port_edit"].text().strip() or "30000"
            if not ip:
                QtWidgets.QMessageBox.warning(None, "提示", "请输入爱科直流电源%d的 IP" % channel)
                return
            addr = "%s:%s" % (ip, port)
        else:
            addr = panel["itech_serial_combo"].currentText().strip()
            if not addr:
                QtWidgets.QMessageBox.warning(None, "提示", "请选择爱科直流电源%d的地址" % channel)
                return
        hooks["set_address"](channel, addr)
        _log("正在连接 %s ..." % addr)
        hooks["connect"](channel)
        ctrl = hooks["controller"](channel)
        ok = ctrl is not None and getattr(ctrl, "connected", False)
        _log("连接成功" if ok else "连接失败")
        sync_connect_buttons(ui, channel, ok)

    def _disconnect():
        _log("正在断开连接 ...")
        hooks["disconnect"](channel)
        sync_connect_buttons(ui, channel, False)

    def _toggle():
        if panel["btn_connect"].text() == "取消连接":
            _disconnect()
        else:
            _connect()

    def _send_iv():
        ctrl = hooks["controller"](channel)
        handle = getattr(ctrl, "handle", None) if ctrl is not None else None
        if handle is None or not getattr(ctrl, "connected", False):
            QtWidgets.QMessageBox.warning(None, "提示", "直流电源%d未连接" % channel)
            return
        values = {
            "VOC": panel["textEdit_Voc"].toPlainText().strip(),
            "IMP": panel["textEdit_Imp"].toPlainText().strip(),
            "VMP": panel["textEdit_Vmp"].toPlainText().strip(),
            "ISC": panel["textEdit_Isc"].toPlainText().strip(),
        }
        if not all(values.values()):
            QtWidgets.QMessageBox.warning(None, "提示", "Vmp/Voc/Imp/Isc 不能为空")
            return
        for key in ("VOC", "IMP", "VMP", "ISC"):
            handle.write("SOL:USER:%s %s" % (key, values[key]))
        _log("IV 已下发")

    panel["btn_connect"].clicked.connect(_toggle)
    panel["btn_send"].clicked.connect(_send_iv)
    panel["btn_on"].clicked.connect(lambda: hooks["open_output"](channel))
    panel["btn_off"].clicked.connect(lambda: hooks["close_output"](channel))


def _build_limit_panel():
    from components.buttons import ButtonStyle, apply_button_style
    from components.timeline import _INPUT_QSS

    limit_widget = QWidget()
    limit_widget.setStyleSheet("background: transparent;")
    limit_lay = QtWidgets.QGridLayout(limit_widget)
    limit_lay.setContentsMargins(0, 0, 0, 0)
    limit_lay.setSpacing(6)
    hint = QLabel("只约束本软件下发的设定，不改直流源内部保护。有效上限取保护值与上限值中更紧的一项。")
    hint.setWordWrap(True)
    limit_lay.addWidget(hint, 0, 0, 1, 4)
    limit_edits = {}
    for i, (key, title) in enumerate(LIMIT_FIELDS):
        row_i = 1 + i // 2
        col = (i % 2) * 2
        edit = QLineEdit()
        edit.setPlaceholderText("未设则不检查该项")
        edit.setStyleSheet(_INPUT_QSS)
        limit_edits[key] = edit
        limit_lay.addWidget(QLabel(title), row_i, col)
        limit_lay.addWidget(edit, row_i, col + 1)
    chk_remote = QCheckBox("远端补偿")
    chk_auto = QCheckBox("故障自动复位")
    chk_auto.setChecked(True)
    limit_lay.addWidget(chk_remote, 8, 0)
    limit_lay.addWidget(chk_auto, 8, 1)
    btn_save = QPushButton("保存软件上限")
    apply_button_style(btn_save, ButtonStyle.PRIMARY)
    limit_lay.addWidget(btn_save, 8, 2, 1, 2)
    return limit_widget, limit_edits, chk_remote, chk_auto, btn_save


def _ui_slot(channel) -> str:
    """页面通道号 1～4 对应 dc1～dc4，避免和实验里的 0 基编号混用。"""
    text = str(channel or "").strip().lower()
    if text.startswith("dc") and text[2:].isdigit():
        return "dc%s" % text[2:]
    return "dc%d" % int(channel)


def fill_bluesight_limit_panel(panel, channel) -> None:
    """把该路已保存的软件上限填回蓝点页。"""
    if not isinstance(panel, dict):
        return
    edits = panel.get("limit_edits") or {}
    try:
        from utils.dc_software_limits import load_slot

        cfg = load_slot(_ui_slot(channel))
    except Exception:
        return
    for key, edit in edits.items():
        if edit is None or not hasattr(edit, "setText"):
            continue
        val = cfg.get(key)
        edit.setText("" if val is None else str(val))
    chk_remote = panel.get("chk_remote_comp")
    chk_auto = panel.get("chk_fault_auto_reset")
    if chk_remote is not None and hasattr(chk_remote, "setChecked"):
        chk_remote.setChecked(bool(cfg.get("remote_comp")))
    if chk_auto is not None and hasattr(chk_auto, "setChecked"):
        chk_auto.setChecked(bool(cfg.get("fault_auto_reset", True)))


def _save_bluesight_limits(panel, channel, hooks) -> None:
    from utils.dc_software_limits import (
        apply_curr_ceiling_to_array,
        effective_ceilings,
        normalize_slot,
        save_slot,
    )

    raw = {}
    for key, edit in (panel.get("limit_edits") or {}).items():
        raw[key] = edit.text().strip() if edit is not None and hasattr(edit, "text") else ""
    chk_remote = panel.get("chk_remote_comp")
    chk_auto = panel.get("chk_fault_auto_reset")
    raw["remote_comp"] = bool(chk_remote.isChecked()) if chk_remote is not None else False
    raw["fault_auto_reset"] = bool(chk_auto.isChecked()) if chk_auto is not None else True
    try:
        saved = save_slot(_ui_slot(channel), normalize_slot(raw))
    except Exception as exc:
        QtWidgets.QMessageBox.warning(None, "软件上限", str(exc))
        return
    try:
        apply_curr_ceiling_to_array(None)
    except Exception:
        pass
    fill_bluesight_limit_panel(panel, channel)
    ceils = effective_ceilings(saved)
    tip = "软件上限已保存（不写直流源）。"
    bits = []
    if ceils.get("volt_max") is not None:
        bits.append("电压≤%s V" % ceils["volt_max"])
    if ceils.get("curr_max") is not None:
        bits.append("电流≤%s A" % ceils["curr_max"])
    if ceils.get("pow_max_kw") is not None:
        bits.append("功率≤%s kW" % ceils["pow_max_kw"])
    if bits:
        tip += " 当前有效：" + "，".join(bits)
    panel["log_edit"].append("[DC%d Bluesight] %s" % (int(channel), tip))
    try:
        hooks["log"]("[DC%d Bluesight] %s" % (int(channel), tip))
    except Exception:
        pass
    QtWidgets.QMessageBox.information(None, "软件上限", tip)


def _spin(decimals, low, high, value, step=None):
    box = QDoubleSpinBox()
    box.setDecimals(decimals)
    box.setRange(low, high)
    box.setValue(value)
    box.setLocale(QLocale.c())
    if step is not None:
        box.setSingleStep(step)
    from components.timeline import _INPUT_QSS

    box.setStyleSheet(_INPUT_QSS)
    return box


def _text(value: str):
    from components.timeline import _INPUT_QSS

    edit = QtWidgets.QTextEdit()
    edit.setPlainText(value)
    edit.setMaximumHeight(36)
    edit.setStyleSheet(_INPUT_QSS)
    return edit


def _param_page(rows):
    from components.timeline import _INPUT_QSS

    page = QWidget()
    page.setStyleSheet("background: transparent;")
    grid = QtWidgets.QGridLayout(page)
    grid.setContentsMargins(0, 0, 0, 0)
    for row_i, (label, rng) in enumerate(rows):
        grid.addWidget(QLabel(label), row_i, 0)
        box = QDoubleSpinBox()
        box.setDecimals(rng["dec"])
        box.setRange(rng["min"], rng["max"])
        box.setLocale(QLocale.c())
        box.setStyleSheet(_INPUT_QSS)
        grid.addWidget(box, row_i, 1)
    return page
