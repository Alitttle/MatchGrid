"""仅为本机演示生成的虚构中文简历。无联系方式、外部字体下载或真实人员数据。"""
from __future__ import annotations

from io import BytesIO
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


# 用各岗位的同一组要求模拟资料完整、不完整、需要复核时的不同展示。
MATERIALS = {
    '陈静': ('组装线工序优化', '熟悉生产工艺改进，重排装配工位并更新标准作业书。', '主导跨部门改善项目，组织工艺、质量和设备三组试验新方案。'),
    '徐文博': ('新产线试制', '熟悉生产工艺改进，跟进装配线节拍测量和工位调整。', '有量产导入经验，独立编制首件检查表，跟进首批缺陷整改。'),
    '李明': ('电子组装工艺', '熟悉生产工艺改进，负责电子装配工位验证与作业文件管理。', '主导跨部门改善项目，跟进工装替换。有量产导入经验，负责培训一线员工。'),
    '张伟': ('精密组装', '熟悉生产工艺改进，负责夹具调试和装配精度验证。', '有量产导入经验，负责装配参数确认和量产首周跟踪。'),
    '周雨晴': ('生产异常管理', '熟悉生产工艺改进，参与产线不良品排查和抽检计划制定。', '主导跨部门改善项目，协同设备组确认装配偏差来源。'),
    '郑凯': ('新设备验证', '熟悉生产工艺改进，完成试产阶段的设备验证。', '参与工装设计评审，跟进多部门联合调试，归档验证记录。'),
    '方欣': ('装配工艺文件维护', '熟悉生产工艺改进，维护标准作业指导书。', '协助完成样机试制与检验记录整理。'),
    '程佳': ('供应商质量改善', '掌握质量控制流程，参与供应商审核与来料检验。', '有量产导入经验，负责样件封样和检验清单编制。'),
    '沈嘉禾': ('过程质量', '掌握质量控制流程，负责产线异常跟踪和质量周报。', '主导跨部门改善项目，跟踪产线返工原因和纠正措施。'),
    '唐珂': ('质量审核', '掌握质量控制流程，参与制造现场体系内审。', '整理内审问题与整改进度，协助更新检验规范。'),
    '高晨': ('出货检验', '掌握质量控制流程，完成抽样方案验证和出货检验。', '主导跨部门改善项目，统一生产与质检判定标准。有量产导入经验，审核首件样品。'),
    '田雨': ('客诉处理', '掌握质量控制流程，负责客诉样品的复现及异常原因分析。', '跟进工艺、研发及生产部门的整改措施。'),
    '黄子瑜': ('供应商审核', '掌握质量控制流程，负责年度供应商审核及不符合项复查。', '主导跨部门改善项目，协调供应商完成零件批次追溯。'),
    '苏远': ('装配设备点检', '熟悉设备维护流程，维护自动化产线点检计划。', '跟进气路与传感器故障处理，登记易损件更换情况。'),
    '秦越': ('设备故障分析', '熟悉设备维护流程，负责停机原因分析和预防性保养。', '有量产导入经验，参与新设备验收与操作人员培训。'),
    '林晓': ('设备调试', '熟悉设备维护流程，编制工位设备维护手册。', '主导跨部门改善项目，协同生产部门优化换型流程。有量产导入经验，负责新线调试。')
}


def fonts():
    root = Path('C:/Windows/Fonts')
    if (root/'msyh.ttc').exists() and (root/'msyhbd.ttc').exists():
        for alias, file in [('DemoRegular', 'msyh.ttc'), ('DemoBold', 'msyhbd.ttc')]:
            if alias not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(alias, str(root/file), subfontIndex=0))
        return 'DemoRegular', 'DemoBold'
    if 'STSong-Light' not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
    return 'STSong-Light', 'STSong-Light'


def resume_pdf(name: str, position: str, content: tuple[str,str,str] | None = None) -> bytes:
    project, skill, work = content or MATERIALS[name]
    regular, bold = fonts()
    output = BytesIO()
    width, height = A4
    doc = canvas.Canvas(output, pagesize=A4)
    doc.setTitle(f'{name} · {position}（演示）')
    doc.setAuthor('MatchGrid 本机示例')
    ink, blue, muted = '#182133', '#2458cb', '#495973'

    def text(value, y, size=12, strong=False, color=ink, x=48):
        face = bold if strong else regular
        doc.setFillColor(HexColor(color))
        doc.setFont(face, size)
        line = ''
        for char in value:
            if pdfmetrics.stringWidth(line+char, face, size) > width-x-46:
                doc.drawString(x, y, line)
                y -= size*1.8
                line = ''
            line += char
        doc.drawString(x, y, line)

    def rule(y):
        doc.setStrokeColor(HexColor('#dce3ec'))
        doc.line(48, y, width-48, y)

    doc.setFillColor(HexColor(blue))
    doc.rect(0, height-7, width, 7, fill=1, stroke=0)
    text('个人简历', 776, 11, True, blue)
    text('本机演示资料', 776, 10, False, muted, 484)
    text(name, 717, 29, True)
    text('应聘岗位    '+position, 680, 14, False, muted)
    rule(647)
    text('专业能力', 604, 15, True, blue)
    text(skill, 566)
    text('项目经历', 478, 15, True, blue)
    text(project, 439, 13, True)
    text(work, 406)
    text('工作方法', 300, 15, True, blue)
    text('按周整理生产现场记录，跟踪责任人和完成日期。', 262)
    text('归档试验过程、验收结果及待确认问题，供项目评审时查阅。', 233)
    rule(102)
    text('这是一份虚构的产品演示材料，未使用真实候选人信息。', 74, 10, False, muted)
    doc.showPage()
    doc.save()
    return output.getvalue()
