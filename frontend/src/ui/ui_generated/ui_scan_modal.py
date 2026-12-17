# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'scan_modal.ui'
##
## Created by: Qt User Interface Compiler version 6.12.0
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QCursor,
    QFont, QFontDatabase, QGradient, QIcon,
    QImage, QKeySequence, QLinearGradient, QPainter,
    QPalette, QPixmap, QRadialGradient, QTransform)
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QDoubleSpinBox,
    QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QPushButton,
    QRadioButton, QSizePolicy, QSpacerItem, QSpinBox,
    QStackedWidget, QTabWidget, QVBoxLayout, QWidget)

class Ui_ScanModal(object):
    def setupUi(self, ScanModal):
        if not ScanModal.objectName():
            ScanModal.setObjectName(u"ScanModal")
        ScanModal.resize(540, 646)
        ScanModal.setModal(True)
        self.verticalLayout_root = QVBoxLayout(ScanModal)
        self.verticalLayout_root.setSpacing(12)
        self.verticalLayout_root.setObjectName(u"verticalLayout_root")
        self.verticalLayout_root.setContentsMargins(16, 16, 16, 16)
        self.tab_mode = QTabWidget(ScanModal)
        self.tab_mode.setObjectName(u"tab_mode")
        self.tab_custom = QWidget()
        self.tab_custom.setObjectName(u"tab_custom")
        self.verticalLayout_custom = QVBoxLayout(self.tab_custom)
        self.verticalLayout_custom.setSpacing(12)
        self.verticalLayout_custom.setObjectName(u"verticalLayout_custom")
        self.group_scan_type = QGroupBox(self.tab_custom)
        self.group_scan_type.setObjectName(u"group_scan_type")
        self.horizontalLayout_type = QHBoxLayout(self.group_scan_type)
        self.horizontalLayout_type.setObjectName(u"horizontalLayout_type")
        self.radio_wafer_scan = QRadioButton(self.group_scan_type)
        self.radio_wafer_scan.setObjectName(u"radio_wafer_scan")
        self.radio_wafer_scan.setChecked(True)

        self.horizontalLayout_type.addWidget(self.radio_wafer_scan)

        self.radio_line_scan = QRadioButton(self.group_scan_type)
        self.radio_line_scan.setObjectName(u"radio_line_scan")

        self.horizontalLayout_type.addWidget(self.radio_line_scan)

        self.horizontalSpacer_type = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.horizontalLayout_type.addItem(self.horizontalSpacer_type)


        self.verticalLayout_custom.addWidget(self.group_scan_type)

        self.group_geometry = QGroupBox(self.tab_custom)
        self.group_geometry.setObjectName(u"group_geometry")
        self.verticalLayout_geom_wrap = QVBoxLayout(self.group_geometry)
        self.verticalLayout_geom_wrap.setObjectName(u"verticalLayout_geom_wrap")
        self.stack_geometry = QStackedWidget(self.group_geometry)
        self.stack_geometry.setObjectName(u"stack_geometry")
        self.page_wafer = QWidget()
        self.page_wafer.setObjectName(u"page_wafer")
        self.formLayout_wafer = QFormLayout(self.page_wafer)
        self.formLayout_wafer.setObjectName(u"formLayout_wafer")
        self.lbl_wafer_x_start = QLabel(self.page_wafer)
        self.lbl_wafer_x_start.setObjectName(u"lbl_wafer_x_start")

        self.formLayout_wafer.setWidget(0, QFormLayout.ItemRole.LabelRole, self.lbl_wafer_x_start)

        self.spin_wafer_x_start = QDoubleSpinBox(self.page_wafer)
        self.spin_wafer_x_start.setObjectName(u"spin_wafer_x_start")
        self.spin_wafer_x_start.setDecimals(3)
        self.spin_wafer_x_start.setMinimum(0.000000000000000)
        self.spin_wafer_x_start.setMaximum(12.000000000000000)
        self.spin_wafer_x_start.setSingleStep(0.500000000000000)
        self.spin_wafer_x_start.setValue(2.000000000000000)

        self.formLayout_wafer.setWidget(0, QFormLayout.ItemRole.FieldRole, self.spin_wafer_x_start)

        self.lbl_wafer_x_end = QLabel(self.page_wafer)
        self.lbl_wafer_x_end.setObjectName(u"lbl_wafer_x_end")

        self.formLayout_wafer.setWidget(1, QFormLayout.ItemRole.LabelRole, self.lbl_wafer_x_end)

        self.spin_wafer_x_end = QDoubleSpinBox(self.page_wafer)
        self.spin_wafer_x_end.setObjectName(u"spin_wafer_x_end")
        self.spin_wafer_x_end.setDecimals(3)
        self.spin_wafer_x_end.setMinimum(0.000000000000000)
        self.spin_wafer_x_end.setMaximum(12.000000000000000)
        self.spin_wafer_x_end.setSingleStep(0.500000000000000)
        self.spin_wafer_x_end.setValue(10.000000000000000)

        self.formLayout_wafer.setWidget(1, QFormLayout.ItemRole.FieldRole, self.spin_wafer_x_end)

        self.lbl_wafer_y_start = QLabel(self.page_wafer)
        self.lbl_wafer_y_start.setObjectName(u"lbl_wafer_y_start")

        self.formLayout_wafer.setWidget(2, QFormLayout.ItemRole.LabelRole, self.lbl_wafer_y_start)

        self.spin_wafer_y_start = QDoubleSpinBox(self.page_wafer)
        self.spin_wafer_y_start.setObjectName(u"spin_wafer_y_start")
        self.spin_wafer_y_start.setDecimals(3)
        self.spin_wafer_y_start.setMinimum(0.000000000000000)
        self.spin_wafer_y_start.setMaximum(12.000000000000000)
        self.spin_wafer_y_start.setSingleStep(0.500000000000000)
        self.spin_wafer_y_start.setValue(2.000000000000000)

        self.formLayout_wafer.setWidget(2, QFormLayout.ItemRole.FieldRole, self.spin_wafer_y_start)

        self.lbl_wafer_y_end = QLabel(self.page_wafer)
        self.lbl_wafer_y_end.setObjectName(u"lbl_wafer_y_end")

        self.formLayout_wafer.setWidget(3, QFormLayout.ItemRole.LabelRole, self.lbl_wafer_y_end)

        self.spin_wafer_y_end = QDoubleSpinBox(self.page_wafer)
        self.spin_wafer_y_end.setObjectName(u"spin_wafer_y_end")
        self.spin_wafer_y_end.setDecimals(3)
        self.spin_wafer_y_end.setMinimum(0.000000000000000)
        self.spin_wafer_y_end.setMaximum(12.000000000000000)
        self.spin_wafer_y_end.setSingleStep(0.500000000000000)
        self.spin_wafer_y_end.setValue(10.000000000000000)

        self.formLayout_wafer.setWidget(3, QFormLayout.ItemRole.FieldRole, self.spin_wafer_y_end)

        self.lbl_wafer_y_step = QLabel(self.page_wafer)
        self.lbl_wafer_y_step.setObjectName(u"lbl_wafer_y_step")

        self.formLayout_wafer.setWidget(4, QFormLayout.ItemRole.LabelRole, self.lbl_wafer_y_step)

        self.spin_wafer_y_step = QDoubleSpinBox(self.page_wafer)
        self.spin_wafer_y_step.setObjectName(u"spin_wafer_y_step")
        self.spin_wafer_y_step.setDecimals(3)
        self.spin_wafer_y_step.setMinimum(0.010000000000000)
        self.spin_wafer_y_step.setMaximum(12.000000000000000)
        self.spin_wafer_y_step.setSingleStep(0.100000000000000)
        self.spin_wafer_y_step.setValue(0.500000000000000)

        self.formLayout_wafer.setWidget(4, QFormLayout.ItemRole.FieldRole, self.spin_wafer_y_step)

        self.chk_serpentine = QCheckBox(self.page_wafer)
        self.chk_serpentine.setObjectName(u"chk_serpentine")
        self.chk_serpentine.setChecked(True)

        self.formLayout_wafer.setWidget(5, QFormLayout.ItemRole.FieldRole, self.chk_serpentine)

        self.stack_geometry.addWidget(self.page_wafer)
        self.page_line = QWidget()
        self.page_line.setObjectName(u"page_line")
        self.formLayout_line = QFormLayout(self.page_line)
        self.formLayout_line.setObjectName(u"formLayout_line")
        self.lbl_line_y = QLabel(self.page_line)
        self.lbl_line_y.setObjectName(u"lbl_line_y")

        self.formLayout_line.setWidget(0, QFormLayout.ItemRole.LabelRole, self.lbl_line_y)

        self.spin_line_y = QDoubleSpinBox(self.page_line)
        self.spin_line_y.setObjectName(u"spin_line_y")
        self.spin_line_y.setDecimals(3)
        self.spin_line_y.setMinimum(0.000000000000000)
        self.spin_line_y.setMaximum(12.000000000000000)
        self.spin_line_y.setSingleStep(0.500000000000000)
        self.spin_line_y.setValue(5.000000000000000)

        self.formLayout_line.setWidget(0, QFormLayout.ItemRole.FieldRole, self.spin_line_y)

        self.lbl_line_x_start = QLabel(self.page_line)
        self.lbl_line_x_start.setObjectName(u"lbl_line_x_start")

        self.formLayout_line.setWidget(1, QFormLayout.ItemRole.LabelRole, self.lbl_line_x_start)

        self.spin_line_x_start = QDoubleSpinBox(self.page_line)
        self.spin_line_x_start.setObjectName(u"spin_line_x_start")
        self.spin_line_x_start.setDecimals(3)
        self.spin_line_x_start.setMinimum(0.000000000000000)
        self.spin_line_x_start.setMaximum(12.000000000000000)
        self.spin_line_x_start.setSingleStep(0.500000000000000)
        self.spin_line_x_start.setValue(2.000000000000000)

        self.formLayout_line.setWidget(1, QFormLayout.ItemRole.FieldRole, self.spin_line_x_start)

        self.lbl_line_x_end = QLabel(self.page_line)
        self.lbl_line_x_end.setObjectName(u"lbl_line_x_end")

        self.formLayout_line.setWidget(2, QFormLayout.ItemRole.LabelRole, self.lbl_line_x_end)

        self.spin_line_x_end = QDoubleSpinBox(self.page_line)
        self.spin_line_x_end.setObjectName(u"spin_line_x_end")
        self.spin_line_x_end.setDecimals(3)
        self.spin_line_x_end.setMinimum(0.000000000000000)
        self.spin_line_x_end.setMaximum(12.000000000000000)
        self.spin_line_x_end.setSingleStep(0.500000000000000)
        self.spin_line_x_end.setValue(10.000000000000000)

        self.formLayout_line.setWidget(2, QFormLayout.ItemRole.FieldRole, self.spin_line_x_end)

        self.stack_geometry.addWidget(self.page_line)

        self.verticalLayout_geom_wrap.addWidget(self.stack_geometry)


        self.verticalLayout_custom.addWidget(self.group_geometry)

        self.group_acquisition = QGroupBox(self.tab_custom)
        self.group_acquisition.setObjectName(u"group_acquisition")
        self.formLayout_acq = QFormLayout(self.group_acquisition)
        self.formLayout_acq.setObjectName(u"formLayout_acq")
        self.lbl_speed = QLabel(self.group_acquisition)
        self.lbl_speed.setObjectName(u"lbl_speed")

        self.formLayout_acq.setWidget(0, QFormLayout.ItemRole.LabelRole, self.lbl_speed)

        self.spin_speed = QDoubleSpinBox(self.group_acquisition)
        self.spin_speed.setObjectName(u"spin_speed")
        self.spin_speed.setDecimals(2)
        self.spin_speed.setMinimum(0.050000000000000)
        self.spin_speed.setMaximum(10.000000000000000)
        self.spin_speed.setSingleStep(0.250000000000000)
        self.spin_speed.setValue(1.000000000000000)

        self.formLayout_acq.setWidget(0, QFormLayout.ItemRole.FieldRole, self.spin_speed)

        self.lbl_accel = QLabel(self.group_acquisition)
        self.lbl_accel.setObjectName(u"lbl_accel")

        self.formLayout_acq.setWidget(1, QFormLayout.ItemRole.LabelRole, self.lbl_accel)

        self.spin_accel = QDoubleSpinBox(self.group_acquisition)
        self.spin_accel.setObjectName(u"spin_accel")
        self.spin_accel.setDecimals(2)
        self.spin_accel.setMinimum(0.100000000000000)
        self.spin_accel.setMaximum(20.000000000000000)
        self.spin_accel.setSingleStep(0.500000000000000)
        self.spin_accel.setValue(2.000000000000000)

        self.formLayout_acq.setWidget(1, QFormLayout.ItemRole.FieldRole, self.spin_accel)

        self.lbl_sample_rate = QLabel(self.group_acquisition)
        self.lbl_sample_rate.setObjectName(u"lbl_sample_rate")

        self.formLayout_acq.setWidget(2, QFormLayout.ItemRole.LabelRole, self.lbl_sample_rate)

        self.spin_sample_rate = QSpinBox(self.group_acquisition)
        self.spin_sample_rate.setObjectName(u"spin_sample_rate")
        self.spin_sample_rate.setMinimum(1000)
        self.spin_sample_rate.setMaximum(500000)
        self.spin_sample_rate.setSingleStep(10000)
        self.spin_sample_rate.setValue(100000)

        self.formLayout_acq.setWidget(2, QFormLayout.ItemRole.FieldRole, self.spin_sample_rate)

        self.chk_trigger_step = QCheckBox(self.group_acquisition)
        self.chk_trigger_step.setObjectName(u"chk_trigger_step")

        self.formLayout_acq.setWidget(3, QFormLayout.ItemRole.LabelRole, self.chk_trigger_step)

        self.spin_trigger_step = QDoubleSpinBox(self.group_acquisition)
        self.spin_trigger_step.setObjectName(u"spin_trigger_step")
        self.spin_trigger_step.setEnabled(False)
        self.spin_trigger_step.setDecimals(3)
        self.spin_trigger_step.setMinimum(0.010000000000000)
        self.spin_trigger_step.setMaximum(10.000000000000000)
        self.spin_trigger_step.setSingleStep(0.100000000000000)
        self.spin_trigger_step.setValue(0.500000000000000)

        self.formLayout_acq.setWidget(3, QFormLayout.ItemRole.FieldRole, self.spin_trigger_step)


        self.verticalLayout_custom.addWidget(self.group_acquisition)

        self.tab_mode.addTab(self.tab_custom, "")
        self.tab_saved = QWidget()
        self.tab_saved.setObjectName(u"tab_saved")
        self.verticalLayout_saved = QVBoxLayout(self.tab_saved)
        self.verticalLayout_saved.setSpacing(10)
        self.verticalLayout_saved.setObjectName(u"verticalLayout_saved")
        self.horizontalLayout_saved_bar = QHBoxLayout()
        self.horizontalLayout_saved_bar.setObjectName(u"horizontalLayout_saved_bar")
        self.txt_search_saved = QLineEdit(self.tab_saved)
        self.txt_search_saved.setObjectName(u"txt_search_saved")

        self.horizontalLayout_saved_bar.addWidget(self.txt_search_saved)

        self.btn_browse_saved = QPushButton(self.tab_saved)
        self.btn_browse_saved.setObjectName(u"btn_browse_saved")

        self.horizontalLayout_saved_bar.addWidget(self.btn_browse_saved)


        self.verticalLayout_saved.addLayout(self.horizontalLayout_saved_bar)

        self.list_saved_scans = QListWidget(self.tab_saved)
        self.list_saved_scans.setObjectName(u"list_saved_scans")

        self.verticalLayout_saved.addWidget(self.list_saved_scans)

        self.group_saved_preview = QGroupBox(self.tab_saved)
        self.group_saved_preview.setObjectName(u"group_saved_preview")
        self.verticalLayout_preview = QVBoxLayout(self.group_saved_preview)
        self.verticalLayout_preview.setObjectName(u"verticalLayout_preview")
        self.lbl_saved_details = QLabel(self.group_saved_preview)
        self.lbl_saved_details.setObjectName(u"lbl_saved_details")
        self.lbl_saved_details.setWordWrap(True)

        self.verticalLayout_preview.addWidget(self.lbl_saved_details)


        self.verticalLayout_saved.addWidget(self.group_saved_preview)

        self.tab_mode.addTab(self.tab_saved, "")

        self.verticalLayout_root.addWidget(self.tab_mode)

        self.lbl_summary = QLabel(ScanModal)
        self.lbl_summary.setObjectName(u"lbl_summary")

        self.verticalLayout_root.addWidget(self.lbl_summary)

        self.horizontalLayout_buttons = QHBoxLayout()
        self.horizontalLayout_buttons.setObjectName(u"horizontalLayout_buttons")
        self.horizontalSpacer_buttons = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.horizontalLayout_buttons.addItem(self.horizontalSpacer_buttons)

        self.btn_cancel = QPushButton(ScanModal)
        self.btn_cancel.setObjectName(u"btn_cancel")
        self.btn_cancel.setMinimumSize(QSize(100, 38))

        self.horizontalLayout_buttons.addWidget(self.btn_cancel)

        self.btn_confirm_start = QPushButton(ScanModal)
        self.btn_confirm_start.setObjectName(u"btn_confirm_start")
        self.btn_confirm_start.setMinimumSize(QSize(120, 38))

        self.horizontalLayout_buttons.addWidget(self.btn_confirm_start)


        self.verticalLayout_root.addLayout(self.horizontalLayout_buttons)


        self.retranslateUi(ScanModal)

        self.tab_mode.setCurrentIndex(0)
        self.stack_geometry.setCurrentIndex(0)
        self.btn_confirm_start.setDefault(True)


        QMetaObject.connectSlotsByName(ScanModal)
    # setupUi

    def retranslateUi(self, ScanModal):
        ScanModal.setWindowTitle(QCoreApplication.translate("ScanModal", u"Configure Scan", None))
        self.group_scan_type.setTitle(QCoreApplication.translate("ScanModal", u"Scan Type", None))
        self.radio_wafer_scan.setText(QCoreApplication.translate("ScanModal", u"Area Scan", None))
        self.radio_line_scan.setText(QCoreApplication.translate("ScanModal", u" Line Scan", None))
        self.group_geometry.setTitle(QCoreApplication.translate("ScanModal", u"Scan Geometry", None))
        self.lbl_wafer_x_start.setText(QCoreApplication.translate("ScanModal", u"X Start (mm):", None))
        self.lbl_wafer_x_end.setText(QCoreApplication.translate("ScanModal", u"X End (mm):", None))
        self.lbl_wafer_y_start.setText(QCoreApplication.translate("ScanModal", u"Y Start (mm):", None))
        self.lbl_wafer_y_end.setText(QCoreApplication.translate("ScanModal", u"Y End (mm):", None))
        self.lbl_wafer_y_step.setText(QCoreApplication.translate("ScanModal", u"Y Step (mm):", None))
        self.chk_serpentine.setText(QCoreApplication.translate("ScanModal", u"Serpentine (bidirectional X)", None))
        self.lbl_line_y.setText(QCoreApplication.translate("ScanModal", u"Y Position (mm):", None))
        self.lbl_line_x_start.setText(QCoreApplication.translate("ScanModal", u"X Start (mm):", None))
        self.lbl_line_x_end.setText(QCoreApplication.translate("ScanModal", u"X End (mm):", None))
        self.group_acquisition.setTitle(QCoreApplication.translate("ScanModal", u"Motion & Acquisition", None))
        self.lbl_speed.setText(QCoreApplication.translate("ScanModal", u"Scan Speed (mm/s):", None))
        self.lbl_accel.setText(QCoreApplication.translate("ScanModal", u"Acceleration (mm/s\u00b2):", None))
        self.lbl_sample_rate.setText(QCoreApplication.translate("ScanModal", u"Sample Rate (Hz):", None))
        self.chk_trigger_step.setText(QCoreApplication.translate("ScanModal", u"Periodic Trigger Step (mm):", None))
        self.tab_mode.setTabText(self.tab_mode.indexOf(self.tab_custom), QCoreApplication.translate("ScanModal", u"Custom Scan", None))
        self.txt_search_saved.setPlaceholderText(QCoreApplication.translate("ScanModal", u"Filter saved scan configs...", None))
        self.btn_browse_saved.setText(QCoreApplication.translate("ScanModal", u"Browse...", None))
        self.group_saved_preview.setTitle(QCoreApplication.translate("ScanModal", u"Selected Preset Details", None))
        self.lbl_saved_details.setText(QCoreApplication.translate("ScanModal", u"Select a saved scan above to inspect its parameters.", None))
        self.tab_mode.setTabText(self.tab_mode.indexOf(self.tab_saved), QCoreApplication.translate("ScanModal", u"Saved Scans", None))
        self.lbl_summary.setText(QCoreApplication.translate("ScanModal", u"Ready", None))
        self.btn_cancel.setText(QCoreApplication.translate("ScanModal", u"Cancel", None))
        self.btn_confirm_start.setText(QCoreApplication.translate("ScanModal", u"Start Scan", None))
    # retranslateUi

