from datetime import datetime
from html import escape
import math
import os

from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


class ReportGenerator:
    PAGE_WIDTH, PAGE_HEIGHT = A4
    NAVY = colors.HexColor('#172554')
    BLUE = colors.HexColor('#2563EB')
    CYAN = colors.HexColor('#06B6D4')
    GREEN = colors.HexColor('#16A34A')
    RED = colors.HexColor('#DC2626')
    AMBER = colors.HexColor('#D97706')
    PURPLE = colors.HexColor('#7C3AED')
    INK = colors.HexColor('#172033')
    MUTED = colors.HexColor('#64748B')
    LINE = colors.HexColor('#E2E8F0')
    PANEL = colors.HexColor('#F8FAFC')

    def __init__(self, analysis_result, output_file=None):
        self.analysis_result = analysis_result if isinstance(analysis_result, dict) else {}
        self.output_file = output_file or f"舆情报告_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        self.story = []
        self._register_fonts()
        self.styles = getSampleStyleSheet()
        self._create_custom_styles()

    def _register_fonts(self):
        if hasattr(self, 'font_name'):
            return
        try:
            font_paths = [
                'C:/Windows/Fonts/simhei.ttf',
                'C:/Windows/Fonts/msyh.ttf',
                '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
                '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
            ]

            for font_path in font_paths:
                if os.path.exists(font_path):
                    pdfmetrics.registerFont(TTFont('Chinese', font_path))
                    self.font_name = 'Chinese'
                    return
        except Exception:
            pass
        pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
        self.font_name = 'STSong-Light'

    def _create_custom_styles(self):
        self.title_style = ParagraphStyle(
            'CustomTitle',
            parent=self.styles['Title'],
            fontName=self.font_name,
            fontSize=28,
            leading=38,
            textColor=colors.white,
            alignment=TA_LEFT,
        )
        self.heading1_style = ParagraphStyle(
            'CustomHeading1',
            parent=self.styles['Heading1'],
            fontName=self.font_name,
            fontSize=17,
            leading=23,
            textColor=self.NAVY,
            spaceAfter=12,
            spaceBefore=10,
            keepWithNext=True,
        )
        self.heading2_style = ParagraphStyle(
            'CustomHeading2',
            parent=self.styles['Heading2'],
            fontName=self.font_name,
            fontSize=11,
            leading=16,
            textColor=self.INK,
            spaceAfter=5,
            spaceBefore=5,
            keepWithNext=True,
        )
        self.body_style = ParagraphStyle(
            'CustomBody',
            parent=self.styles['BodyText'],
            fontName=self.font_name,
            fontSize=9.5,
            textColor=self.INK,
            spaceAfter=6,
            leading=15,
        )
        self.small_style = ParagraphStyle(
            'CustomSmall',
            parent=self.body_style,
            fontSize=8,
            leading=12,
            textColor=self.MUTED,
        )
        self.center_style = ParagraphStyle(
            'CustomCenter',
            parent=self.body_style,
            alignment=TA_CENTER,
        )
        self.metric_value_style = ParagraphStyle(
            'MetricValue',
            parent=self.body_style,
            fontSize=17,
            leading=21,
            textColor=self.NAVY,
            alignment=TA_CENTER,
        )
        self.metric_label_style = ParagraphStyle(
            'MetricLabel',
            parent=self.small_style,
            alignment=TA_CENTER,
        )

    @staticmethod
    def _safe_text(value, default=''):
        if value is None:
            value = default
        return escape(str(value), quote=True).replace('\r\n', '\n').replace('\r', '\n').replace('\n', '<br/>')

    @staticmethod
    def _number(value, default=0.0):
        try:
            number = float(value)
            return number if math.isfinite(number) else default
        except (TypeError, ValueError):
            return default

    def _integer(self, value):
        return max(0, int(self._number(value)))

    def _ratio(self, value):
        if isinstance(value, str):
            value = value.strip().rstrip('%')
        return min(100.0, max(0.0, self._number(value)))

    def _paragraph(self, value, style=None):
        return Paragraph(self._safe_text(value), style or self.body_style)

    def _section_title(self, number, title, subtitle=None):
        self.story.append(Paragraph(f"{number}　{self._safe_text(title)}", self.heading1_style))
        if subtitle:
            self.story.append(Paragraph(self._safe_text(subtitle), self.small_style))

    def _table_style(self, header_color=None, align='LEFT'):
        commands = [
            ('FONTNAME', (0, 0), (-1, -1), self.font_name),
            ('TEXTCOLOR', (0, 0), (-1, -1), self.INK),
            ('FONTSIZE', (0, 0), (-1, -1), 8.5),
            ('LEADING', (0, 0), (-1, -1), 12),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN', (0, 0), (-1, -1), align),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 7),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
            ('LINEBELOW', (0, 0), (-1, -1), 0.5, self.LINE),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, self.PANEL]),
        ]
        if header_color:
            commands.extend([
                ('BACKGROUND', (0, 0), (-1, 0), header_color),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('FONTNAME', (0, 0), (-1, 0), self.font_name),
            ])
        return TableStyle(commands)

    def _cover_page(self, canvas, doc):
        canvas.saveState()
        canvas.setFillColor(self.NAVY)
        canvas.rect(0, 0, self.PAGE_WIDTH, self.PAGE_HEIGHT, fill=1, stroke=0)
        canvas.setFillColor(self.BLUE)
        canvas.circle(self.PAGE_WIDTH - 1.3 * cm, self.PAGE_HEIGHT - 1.1 * cm, 4.2 * cm, fill=1, stroke=0)
        canvas.setFillColor(self.CYAN)
        canvas.circle(self.PAGE_WIDTH - 0.5 * cm, 1.0 * cm, 3.2 * cm, fill=1, stroke=0)
        canvas.setStrokeColor(colors.Color(1, 1, 1, alpha=0.18))
        canvas.setLineWidth(0.8)
        for offset in range(8):
            canvas.line(1.5 * cm, (2.4 + offset * 0.45) * cm, 8.5 * cm, (1.2 + offset * 0.45) * cm)
        canvas.restoreState()

    def _content_page(self, canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(self.LINE)
        canvas.setLineWidth(0.6)
        canvas.line(doc.leftMargin, self.PAGE_HEIGHT - 1.35 * cm, self.PAGE_WIDTH - doc.rightMargin, self.PAGE_HEIGHT - 1.35 * cm)
        canvas.setFont(self.font_name, 8)
        canvas.setFillColor(self.MUTED)
        canvas.drawString(doc.leftMargin, self.PAGE_HEIGHT - 1.05 * cm, '小红书舆情分析报告')
        canvas.drawRightString(self.PAGE_WIDTH - doc.rightMargin, 0.85 * cm, f'第 {doc.page} 页')
        canvas.drawString(doc.leftMargin, 0.85 * cm, '自动生成 · 仅供舆情研判参考')
        canvas.restoreState()

    def add_cover(self):
        self.story.append(Spacer(1, 4.8 * cm))
        self.story.append(Paragraph('小红书舆情<br/>分析报告', self.title_style))
        self.story.append(Spacer(1, 0.7 * cm))
        cover_line = Table([['PUBLIC OPINION INSIGHT']], colWidths=[7.2 * cm], rowHeights=[0.75 * cm])
        cover_line.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), self.CYAN),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.white),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        self.story.append(cover_line)
        self.story.append(Spacer(1, 5.4 * cm))
        stats = self.analysis_result.get('基础统计', {})
        meta = [
            [Paragraph('数据规模', self.small_style), Paragraph('生成时间', self.small_style)],
            [Paragraph(f"<font color='#FFFFFF'>{self._integer(stats.get('总评论数'))} 条评论</font>", self.body_style), Paragraph(f"<font color='#FFFFFF'>{datetime.now().strftime('%Y-%m-%d %H:%M')}</font>", self.body_style)],
        ]
        table = Table(meta, colWidths=[7.5 * cm, 7.5 * cm])
        table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0)]))
        self.story.append(table)
        self.story.append(PageBreak())

    def _key_conclusions(self):
        stats = self.analysis_result.get('基础统计', {})
        sentiment = self.analysis_result.get('情感分析', {})
        keywords = self.analysis_result.get('关键词', []) or []
        time_distribution = self.analysis_result.get('时间分布', {}) or {}
        positive = self._ratio(sentiment.get('正面占比'))
        negative = self._ratio(sentiment.get('负面占比'))
        avg_likes = self._number(stats.get('平均点赞数'))
        top_keyword = self._safe_text(keywords[0].get('关键词')) if keywords and isinstance(keywords[0], dict) else '暂无'
        recent = self._integer(time_distribution.get('小时内')) + self._integer(time_distribution.get('天内'))
        total = max(1, self._integer(stats.get('总评论数')))
        if positive >= 60:
            trend = '整体情绪积极，正向口碑占据主导。'
        elif negative >= 40:
            trend = '负面反馈占比较高，需要优先排查集中问题。'
        else:
            trend = '情绪结构相对均衡，舆情处于可控状态。'
        return [
            ('情绪态势', trend, self.GREEN if positive >= 60 else self.RED if negative >= 40 else self.AMBER),
            ('讨论焦点', f"核心关键词为“{top_keyword}”，建议结合热门评论判断具体语境。", self.BLUE),
            ('传播时效', f"近期评论占比约 {recent / total * 100:.1f}%，反映当前讨论活跃程度。", self.CYAN),
            ('互动表现', f"平均每条评论获得 {avg_likes:.1f} 个赞，最高点赞 {self._integer(stats.get('最高点赞数'))}。", self.PURPLE),
        ]

    def add_overview(self):
        self._section_title('01', '关键结论', '从情绪、焦点、时效与互动四个维度快速把握舆情态势')
        cards = []
        for title, text, color in self._key_conclusions():
            card = Table([[Paragraph(f"<b>{title}</b>", self.heading2_style)], [Paragraph(text, self.body_style)]], colWidths=[7.3 * cm])
            card.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), self.PANEL),
                ('BOX', (0, 0), (-1, -1), 0.7, self.LINE),
                ('LINEBEFORE', (0, 0), (0, -1), 4, color),
                ('LEFTPADDING', (0, 0), (-1, -1), 10),
                ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                ('TOPPADDING', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ]))
            cards.append(card)
        grid = Table([[cards[0], cards[1]], [cards[2], cards[3]]], colWidths=[7.7 * cm, 7.7 * cm], hAlign='LEFT')
        grid.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 3), ('RIGHTPADDING', (0, 0), (-1, -1), 3), ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3)]))
        self.story.append(grid)
        self.story.append(Spacer(1, 0.35 * cm))
        stats = self.analysis_result.get('基础统计', {})
        metrics = [
            ('评论总数', f"{self._integer(stats.get('总评论数')):,}"),
            ('参与用户', f"{self._integer(stats.get('用户数')):,}"),
            ('累计点赞', f"{self._integer(stats.get('总点赞数')):,}"),
            ('平均字数', f"{self._number(stats.get('平均评论长度')):.1f}"),
        ]
        metric_cells = []
        for label, value in metrics:
            metric_cells.append(Table([[Paragraph(value, self.metric_value_style)], [Paragraph(label, self.metric_label_style)]], colWidths=[3.75 * cm]))
        metric_table = Table([metric_cells], colWidths=[3.85 * cm] * 4)
        metric_table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), colors.white), ('BOX', (0, 0), (-1, -1), 0.7, self.LINE), ('INNERGRID', (0, 0), (-1, -1), 0.7, self.LINE), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE')]))
        self.story.append(metric_table)

    def _sentiment_drawing(self, values):
        drawing = Drawing(220, 165)
        pie = Pie()
        pie.x = 35
        pie.y = 15
        pie.width = 135
        pie.height = 135
        pie.data = values if sum(values) > 0 else [1, 0, 0]
        pie.slices[0].fillColor = self.GREEN
        pie.slices[1].fillColor = self.RED
        pie.slices[2].fillColor = self.AMBER
        pie.slices.strokeColor = colors.white
        pie.slices.strokeWidth = 1.5
        pie.sideLabels = False
        drawing.add(pie)
        return drawing

    def add_sentiment_analysis(self):
        self._section_title('02', '情感可视化', '展示正面、负面与中性评论的数量及占比')
        sentiment = self.analysis_result.get('情感分析', {})
        rows = [
            ('正面', self._integer(sentiment.get('正面评论数')), self._ratio(sentiment.get('正面占比')), self.GREEN),
            ('负面', self._integer(sentiment.get('负面评论数')), self._ratio(sentiment.get('负面占比')), self.RED),
            ('中性', self._integer(sentiment.get('中性评论数')), self._ratio(sentiment.get('中性占比')), self.AMBER),
        ]
        legend = [[self._paragraph('情感类型', self.small_style), self._paragraph('数量', self.small_style), self._paragraph('占比', self.small_style)]]
        for label, count, ratio, color in rows:
            label_cell = Table([['', self._paragraph(label)]], colWidths=[0.25 * cm, 2.1 * cm])
            label_cell.setStyle(TableStyle([('BACKGROUND', (0, 0), (0, 0), color), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('LEFTPADDING', (0, 0), (-1, -1), 3), ('RIGHTPADDING', (0, 0), (-1, -1), 3)]))
            legend.append([label_cell, self._paragraph(f'{count} 条'), self._paragraph(f'{ratio:.1f}%')])
        legend_table = Table(legend, colWidths=[2.7 * cm, 2.0 * cm, 2.0 * cm])
        legend_table.setStyle(self._table_style(self.NAVY, 'CENTER'))
        layout = Table([[self._sentiment_drawing([item[1] for item in rows]), legend_table]], colWidths=[8 * cm, 7.4 * cm])
        layout.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE')]))
        self.story.append(layout)

    def _bar_drawing(self, items, palette):
        width = 440
        row_height = 31
        drawing = Drawing(width, max(75, len(items) * row_height + 20))
        maximum = max([value for _, value in items] or [1]) or 1
        for index, (label, value) in enumerate(items):
            y = drawing.height - 28 - index * row_height
            drawing.add(String(0, y + 5, str(label)[:16], fontName=self.font_name, fontSize=8, fillColor=self.INK))
            drawing.add(Rect(92, y, 285, 13, fillColor=self.LINE, strokeColor=None, rx=4, ry=4))
            drawing.add(Rect(92, y, 285 * value / maximum, 13, fillColor=palette[index % len(palette)], strokeColor=None, rx=4, ry=4))
            drawing.add(String(388, y + 3, str(value), fontName='Helvetica', fontSize=8, fillColor=self.MUTED))
        return drawing

    def add_time_distribution(self):
        self._section_title('03', '时间分布', '观察评论发布的新鲜度与讨论持续性')
        distribution = self.analysis_result.get('时间分布', {}) or {}
        items = [(self._safe_text(label), self._integer(value)) for label, value in distribution.items()]
        if not items:
            items = [('暂无数据', 0)]
        self.story.append(self._bar_drawing(items, [self.CYAN, self.BLUE, self.PURPLE]))

    def add_keywords(self):
        self._section_title('04', '热门关键词', 'TOP 15 关键词按分析权重排序')
        keywords = self.analysis_result.get('关键词', []) or []
        items = []
        for item in keywords[:15]:
            if isinstance(item, dict):
                items.append((self._safe_text(item.get('关键词')), max(0.0, self._number(item.get('权重')))))
        if not items:
            self.story.append(self._paragraph('暂无关键词数据'))
            return
        maximum = max(value for _, value in items) or 1
        rows = [[self._paragraph('排名', self.small_style), self._paragraph('关键词', self.small_style), self._paragraph('相对热度', self.small_style), self._paragraph('权重', self.small_style)]]
        for index, (word, weight) in enumerate(items, 1):
            bar = Drawing(155, 12)
            bar.add(Rect(0, 1, 150, 8, fillColor=self.LINE, strokeColor=None, rx=3, ry=3))
            bar.add(Rect(0, 1, 150 * weight / maximum, 8, fillColor=self.BLUE, strokeColor=None, rx=3, ry=3))
            rows.append([self._paragraph(index, self.center_style), Paragraph(word, self.body_style), bar, self._paragraph(f'{weight:.4f}', self.center_style)])
        table = Table(rows, colWidths=[1.2 * cm, 5.2 * cm, 6.2 * cm, 2.4 * cm], repeatRows=1)
        table.setStyle(self._table_style(self.NAVY, 'LEFT'))
        self.story.append(table)

    def add_hot_comments(self):
        self.story.append(PageBreak())
        self._section_title('05', '热门评论', '按点赞数展示最具传播力的评论内容')
        comments = self.analysis_result.get('热门评论', []) or []
        if not comments:
            self.story.append(self._paragraph('暂无热门评论数据'))
            return
        for index, comment in enumerate(comments[:10], 1):
            if not isinstance(comment, dict):
                continue
            username = self._safe_text(comment.get('用户名'), '匿名用户')
            published_at = self._safe_text(comment.get('发布时间'))
            likes = self._integer(comment.get('点赞数'))
            title = Paragraph(f"<b>#{index}　{username}</b>　<font color='#64748B'>赞 {likes}　{published_at}</font>", self.heading2_style)
            content = Paragraph(self._safe_text(comment.get('评论内容'), '暂无内容'), self.body_style)
            card = Table([[title], [content]], colWidths=[15.4 * cm])
            card.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), self.PANEL),
                ('BOX', (0, 0), (-1, -1), 0.7, self.LINE),
                ('LINEBEFORE', (0, 0), (0, -1), 3, self.BLUE),
                ('LEFTPADDING', (0, 0), (-1, -1), 10),
                ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                ('TOPPADDING', (0, 0), (-1, -1), 7),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
            ]))
            self.story.append(KeepTogether([card, Spacer(1, 0.18 * cm)]))

    def add_active_users(self):
        self._section_title('06', '活跃用户', '识别评论频次最高的核心参与者')
        users = self.analysis_result.get('活跃用户', []) or []
        items = []
        for user in users[:10]:
            if isinstance(user, dict):
                items.append((self._safe_text(user.get('用户名'), '匿名用户'), self._integer(user.get('评论数'))))
        if not items:
            self.story.append(self._paragraph('暂无活跃用户数据'))
            return
        self.story.append(self._bar_drawing(items, [self.PURPLE, self.BLUE, self.CYAN]))

    def add_recommendations(self):
        self._section_title('07', '研判建议', '结合当前数据形成可执行的舆情跟进动作')
        sentiment = self.analysis_result.get('情感分析', {})
        negative = self._ratio(sentiment.get('负面占比'))
        suggestions = [
            '持续跟踪高频关键词及其语境变化，避免仅依据词频作结论。',
            '优先复核高赞负面评论，识别产品、服务或传播层面的共性问题。',
            '关注活跃用户的连续表达，区分真实核心用户与短期集中参与者。',
            '建立定期监测机制，对情绪占比、热点词与讨论时效进行环比观察。',
        ]
        if negative >= 40:
            suggestions.insert(0, '当前负面占比较高，建议及时形成问题清单、责任归属和回应口径。')
        rows = []
        for index, text in enumerate(suggestions, 1):
            rows.append([Paragraph(f"<font color='#2563EB'><b>{index:02d}</b></font>", self.heading2_style), self._paragraph(text)])
        table = Table(rows, colWidths=[1.2 * cm, 14.2 * cm])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), self.PANEL),
            ('BOX', (0, 0), (-1, -1), 0.7, self.LINE),
            ('LINEBELOW', (0, 0), (-1, -2), 0.5, self.LINE),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
            ('RIGHTPADDING', (0, 0), (-1, -1), 10),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ]))
        self.story.append(table)

    def generate(self):
        try:
            print(f"正在生成PDF报告: {self.output_file}")
            self.story = []
            doc = SimpleDocTemplate(
                self.output_file,
                pagesize=A4,
                rightMargin=2.2 * cm,
                leftMargin=2.2 * cm,
                topMargin=1.8 * cm,
                bottomMargin=1.6 * cm,
                title='小红书舆情分析报告',
                author='小红书舆情分析系统',
            )
            self.add_cover()
            self.add_overview()
            self.add_sentiment_analysis()
            self.add_time_distribution()
            self.add_keywords()
            self.add_hot_comments()
            self.add_active_users()
            self.add_recommendations()
            doc.build(self.story, onFirstPage=self._cover_page, onLaterPages=self._content_page)
            print(f"PDF报告生成成功: {self.output_file}")
            return True
        except Exception as e:
            print(f"生成PDF报告失败: {e}")
            import traceback
            traceback.print_exc()
            return False
