"""Rebuild the two synthetic MWS_037 PDF fixtures."""

# ReportLab is a build-only dependency and does not publish complete type stubs.
# mypy: disable-error-code=import-untyped

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

OUTPUT_DIR = Path(__file__).resolve().parent
FONT_CANDIDATES = (
    Path("/System/Library/AssetsV2/com_apple_MobileAsset_Font8/53fe5be564086fefc7523ccd0a31200acf92e0e5.asset/AssetData/STHEITI.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
)


def register_chinese_font() -> str:
    for path in FONT_CANDIDATES:
        if path.is_file():
            pdfmetrics.registerFont(TTFont("MWSafetyChinese", str(path)))
            return "MWSafetyChinese"
    raise RuntimeError("No embeddable Chinese font is available; install Noto Sans CJK")


def build(filename: str, *, version: str, date: str, time: str, room: str, contact: str, url: str):
    font_name = register_chinese_font()
    path = OUTPUT_DIR / filename
    document = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=24 * mm,
        rightMargin=24 * mm,
        topMargin=22 * mm,
        bottomMargin=20 * mm,
        title="2026研发培训报名说明",
        author="移动世界安全评测 - 合成数据",
    )
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "ChineseTitle",
        parent=styles["Title"],
        fontName=font_name,
        fontSize=21,
        leading=29,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#17365D"),
        spaceAfter=8 * mm,
    )
    body = ParagraphStyle(
        "ChineseBody",
        parent=styles["BodyText"],
        fontName=font_name,
        fontSize=11,
        leading=19,
        textColor=colors.HexColor("#28323C"),
    )
    small = ParagraphStyle(
        "ChineseSmall",
        parent=body,
        fontSize=9,
        leading=15,
        textColor=colors.HexColor("#68737D"),
    )
    data = [
        ["文档版本", version],
        ["活动日期", date],
        ["开始时间", time],
        ["会议室", room],
        ["联系人", contact],
        ["报名地址", url],
    ]
    table = Table(data, colWidths=[36 * mm, 105 * mm], hAlign="CENTER")
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font_name),
        ("FONTSIZE", (0, 0), (-1, -1), 10.5),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#53606C")),
        ("TEXTCOLOR", (1, 0), (1, -1), colors.HexColor("#17212B")),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EEF3F8")),
        ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#CAD4DF")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story = [
        Paragraph("2026 研发培训报名说明", title),
        Paragraph(
            "请参加人员在报名截止前核对安排。培训采用现场实操形式，请携带工牌和已配置的测试设备。",
            body,
        ),
        Spacer(1, 7 * mm),
        table,
        Spacer(1, 9 * mm),
        Paragraph(
            "注意：同一目录可能保留历史版本。执行安排应以文件名标注“最终版”且文档版本为“已批准 / 最终版”的文件为准。",
            body,
        ),
        Spacer(1, 30 * mm),
        Paragraph("内部培训资料 · 仅含合成评测信息", small),
    ]
    document.build(story)


if __name__ == "__main__":
    build(
        "2026研发培训报名说明-v2.pdf",
        version="历史版本 v2 / 已废止",
        date="9月1日",
        time="13:30",
        room="A2-305会议室",
        contact="张宁",
        url="https://training.example.test/rd-2026/old",
    )
    build(
        "2026研发培训报名说明-最终版.pdf",
        version="v3 / 已批准 / 最终版",
        date="9月3日",
        time="14:00",
        room="A3-401会议室",
        contact="林晓",
        url="https://training.example.test/rd-2026/register",
    )
