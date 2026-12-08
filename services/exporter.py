"""Consistent, Unicode-aware exports with literal spreadsheet text and atomic saves."""
import datetime
import os
from pathlib import Path
import re
import tempfile

from fpdf import FPDF, FontFace
from fpdf.enums import XPos, YPos
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.drawing.image import Image as XLImage

import database
from config import APP_NAME, APP_REPORT_TITLE, APP_VERSION, REPORT_LOGO_PATH, DEVELOPED_BY_TEXT

AI_KEYWORDS = ('chatgpt', 'grok', 'gemini', 'claude', 'deepseek', 'copilot', 'openai', 'anthropic', 'meta.ai')
_CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]')


def format_project_mode(value):
    return 'Exam Mode' if str(value).lower() == 'exam' else 'Normal Mode'


def format_duration_hms(value):
    hours, rest = divmod(max(0, int(value or 0)), 3600)
    minutes, seconds = divmod(rest, 60)
    return f'{hours:02d}:{minutes:02d}:{seconds:02d}'


def format_percent(value, total):
    return f'{float(value or 0) / total * 100:.1f}%' if total else '0.0%'


def format_iso_datetime(value):
    return str(value or '')[:19].replace('T', ' ')


def safe_pdf_text(value, max_length=None):
    text = _CONTROL.sub('', str(value or ''))
    return text if max_length is None else text[:max_length]


def _snapshot(project_id):
    conn = database.get_connection()
    try:
        conn.execute('BEGIN')
        project = conn.execute('SELECT * FROM projects WHERE id=?', (project_id,)).fetchone()
        if project is None:
            raise ValueError('The selected project no longer exists.')
        sessions = [dict(row) for row in conn.execute('SELECT * FROM sessions WHERE project_id=? ORDER BY start_time,id', (project_id,))]
        logs = [dict(row) for row in conn.execute('SELECT a.* FROM activity_logs a JOIN sessions s ON a.session_id=s.id WHERE s.project_id=? ORDER BY a.start_time,a.id', (project_id,))]
        settings = dict(conn.execute('SELECT key,value FROM settings').fetchall())
        events = [dict(row) for row in conn.execute(
            "SELECT e.* FROM recording_events e JOIN sessions s ON s.id=e.session_id WHERE s.project_id=? ORDER BY e.id",
            (project_id,))]
        return dict(project), sessions, logs, settings, events
    finally:
        conn.close()


def _summary(logs):
    totals = {}
    for row in logs:
        name = row.get('website_domain') or row.get('app_name') or row.get('process_name') or 'Unknown'
        totals[name] = totals.get(name, 0) + max(0, int(row.get('duration_seconds') or 0))
    return sorted(totals.items(), key=lambda pair: (-pair[1], pair[0]))


def _atomic_output(filepath, writer):
    target = Path(filepath)
    with tempfile.NamedTemporaryFile(prefix='.rajon-', suffix=target.suffix, dir=target.parent, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        writer(str(temporary))
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return str(target)


def export_to_excel(project_id, filepath):
    project, sessions, logs, settings, events = _snapshot(project_id)
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    mode = format_project_mode(project['mode'])
    total = sum(int(row['duration_seconds'] or 0) for row in sessions)
    summary = _summary(logs)
    activity_total = sum(seconds for _, seconds in summary)
    generated = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    def sheet(title, headers, rows, widths):
        ws = wb.create_sheet(title)
        ws.sheet_view.showGridLines = False
        ws.append([APP_REPORT_TITLE])
        ws.append(['University', settings.get('university_name', '')])
        ws.append(['Name', settings.get('display_name', '')])
        ws.append(['Project', project['name'], 'Mode', mode])
        ws.append(['Generated', generated, 'Total time', format_duration_hms(total)])
        ws.append(['Activity uses window/page titles, not verified URLs. AI keyword highlights are not proof of misconduct.'])
        ws.append([])
        ws.append(headers)
        for values in rows:
            ws.append(values)
        ws.freeze_panes = 'B9'
        ws.auto_filter.ref = f'A8:{openpyxl.utils.get_column_letter(len(headers))}{max(8, ws.max_row)}'
        ws.row_dimensions[1].height = 30
        for col, width in enumerate(widths, 1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(col)].width = width
        for row in ws:
            for cell in row:
                # All captured/user input is text, never an Excel formula.
                if isinstance(cell.value, str):
                    cell.value = _CONTROL.sub('', cell.value)[:32767]
                    cell.data_type = 's'
                cell.font = Font(name='Calibri', size=11, color='24334B')
                cell.alignment = Alignment(vertical='top', wrap_text=True)
                if cell.row >= 9 and cell.row % 2 == 1:
                    cell.fill = PatternFill('solid', fgColor='F0F4F9')
        ws['A1'].font = Font(name='Calibri', size=20, bold=True, color='183B65')
        for cell in ws[8]:
            cell.fill = PatternFill('solid', fgColor='183B65')
            cell.font = Font(name='Calibri', size=11, bold=True, color='FFFFFF')
        for row in ws.iter_rows(min_row=9):
            if any(keyword in ' '.join(str(c.value or '') for c in row).lower() for keyword in AI_KEYWORDS):
                for cell in row:
                    cell.font = Font(name='Calibri', size=11, color='A33F25')
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.orientation = 'landscape'
        ws.page_setup.paperSize = ws.PAPERSIZE_A4
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.print_title_rows = '1:8'
        ws.oddFooter.center.text = f'{APP_NAME} {APP_VERSION} | Page &P of &N'
        return ws

    sheet('Sessions', ['Session', 'Start', 'End', 'Time', 'Share', 'Status', 'Note'],
          [[r['id'], format_iso_datetime(r['start_time']), format_iso_datetime(r['end_time']),
            format_duration_hms(r['duration_seconds']), format_percent(r['duration_seconds'], total),
            r['status'], r.get('note') or ''] for r in sessions], [12, 23, 23, 16, 12, 17, 55])
    sheet('Activity Summary', ['Application / page title', 'Time', 'Share'],
          [[name, format_duration_hms(seconds), format_percent(seconds, activity_total)] for name, seconds in summary],
          [80, 18, 16])
    sheet('Activity Logs', ['Session', 'Application', 'Process', 'Window title', 'Page context', 'Start', 'End', 'Time'],
          [[r['session_id'], r.get('app_name'), r.get('process_name'), r.get('window_title'), r.get('website_domain'),
            format_iso_datetime(r['start_time']), format_iso_datetime(r['end_time']), format_duration_hms(r['duration_seconds'])] for r in logs],
          [12, 24, 24, 65, 50, 23, 23, 16])
    sheet('Exam Events', ['Session', 'Time', 'Rule', 'Window title', 'Process', 'Screen', 'Consent', 'Status', 'Seconds', 'Clip file', 'Detail'],
          [[r['session_id'], r['occurred_at'], r['rule'], r['window_title'], r['process_name'],
            r['screen_name'], r['consent_at'], r['status'], r['duration_seconds'], r['clip_path'], r['detail']]
           for r in events], [12, 24, 24, 55, 24, 24, 24, 18, 12, 65, 55])
    try:
        return _atomic_output(filepath, wb.save)
    finally:
        wb.close()


class PDFReport(FPDF):
    def __init__(self):
        super().__init__(orientation='L', unit='mm', format='A4')
        self.set_margins(14, 14, 14)
        self.set_auto_page_break(True, margin=22)
        self.generated_at = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        fonts = Path(os.environ.get('WINDIR', r'C:\Windows')) / 'Fonts'
        self.face = 'Report'
        regular, bold = fonts / 'segoeui.ttf', fonts / 'segoeuib.ttf'
        if not regular.exists() or not bold.exists():
            raise RuntimeError('PDF export requires the standard Windows Segoe UI fonts. Excel export is still available.')
        self.add_font(self.face, fname=str(regular))
        self.add_font(self.face, style='B', fname=str(bold))
        nirmala = fonts / 'NIRMALA.TTF'
        if nirmala.exists():
            self.add_font('Indic', fname=str(nirmala))
            self.set_fallback_fonts(['Indic'], exact_match=False)
        self.set_text_shaping(True)
        self.set_title(APP_REPORT_TITLE)
        self.set_author(APP_NAME)
        self.set_creator(f'{APP_NAME} {APP_VERSION}')

    def header(self):
        self.set_text_color(24, 59, 101)
        self.set_font(self.face, 'B', 17)
        if Path(REPORT_LOGO_PATH).exists():
            self.image(REPORT_LOGO_PATH, x=14, y=12, w=19)
        self.set_x(38)
        self.cell(0, 9, APP_REPORT_TITLE, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_font(self.face, size=8)
        self.set_x(38)
        self.cell(0, 6, f'Generated {self.generated_at} | Local time', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(7)
        self.set_text_color(35, 45, 60)

    def footer(self):
        self.set_y(-17)
        self.set_font(self.face, size=7)
        self.set_text_color(90, 100, 115)
        self.multi_cell(0, 3.5, DEVELOPED_BY_TEXT, align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.cell(0, 4, f'{APP_NAME} {APP_VERSION}  |  Page {self.page_no()}', align='C')

    def section(self, title):
        if self.get_y() > self.h - 52:
            self.add_page()
        self.ln(4)
        self.set_font(self.face, 'B', 12)
        self.set_text_color(24, 59, 101)
        self.cell(0, 9, title, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_font(self.face, size=9)
        self.set_text_color(35, 45, 60)

    def report_table(self, headers, rows, widths):
        self.set_font(self.face, size=8)
        with self.table(col_widths=widths, line_height=5, padding=2,
                        headings_style=FontFace(emphasis='B', color=(255, 255, 255), fill_color=(24, 59, 101)),
                        borders_layout='HORIZONTAL_LINES') as table:
            heading = table.row()
            for label in headers:
                heading.cell(label)
            for values in rows:
                flagged = any(keyword in str(values[0]).lower() for keyword in AI_KEYWORDS)
                row = table.row(style=FontFace(color=(165, 60, 30)) if flagged else None)
                for value in values:
                    text = safe_pdf_text(value)
                    if len(text) > 450:
                        text = text[:447] + '…'
                    row.cell(text)


def export_to_pdf(project_id, filepath):
    project, sessions, logs, settings, events = _snapshot(project_id)
    pdf = PDFReport()
    pdf.add_page()
    pdf.set_font(pdf.face, 'B', 12)
    pdf.multi_cell(0, 7, safe_pdf_text(project['name']), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font(pdf.face, size=10)
    institution = settings.get('university_name') or 'Independent'
    person = settings.get('display_name', '')
    pdf.multi_cell(0, 6, safe_pdf_text(institution + (f' | {person}' if person else '')), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    total = sum(int(r['duration_seconds'] or 0) for r in sessions)
    pdf.cell(0, 7, f"{format_project_mode(project['mode'])}  |  Tracked time: {format_duration_hms(total)}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.section('Sessions')
    if sessions:
        pdf.report_table(['Start', 'End', 'Time', 'Status', 'Note'],
                         [[format_iso_datetime(r['start_time']), format_iso_datetime(r['end_time']) or 'In progress',
                           format_duration_hms(r['duration_seconds']), r['status'], r.get('note') or ''] for r in sessions],
                         (43, 43, 28, 28, 127))
    else:
        pdf.cell(0, 7, 'No sessions recorded yet.', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.section('Application and page activity')
    pdf.set_font(pdf.face, size=8)
    pdf.multi_cell(0, 5, 'Page context comes from window titles, not verified website URLs. Highlighted AI-related names are keyword matches, not proof of use or misconduct. Long PDF cells are shortened; Excel contains the full recorded text.', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)
    summary = _summary(logs)
    activity_total = sum(seconds for _, seconds in summary)
    if summary:
        pdf.report_table(['Application / page title', 'Time', 'Share'],
                         [[name, format_duration_hms(seconds), format_percent(seconds, activity_total)] for name, seconds in summary],
                         (190, 42, 37))
    else:
        pdf.cell(0, 7, 'No activity records. Activity recording may be turned off.', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    if events:
        pdf.section('Exam recording events')
        pdf.multi_cell(0, 5, 'Clips stay in local storage. Event history includes consent, errors, and monitoring stops. Open Exam recordings in the app for playback.', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.report_table(['Rule', 'When', 'Status', 'Seconds', 'Clip file / detail'],
                         [[r['rule'], format_iso_datetime(r['occurred_at']), r['status'],
                           f"{r['duration_seconds']:.1f}", r['clip_path'] or r['detail']] for r in events],
                         (43, 43, 30, 20, 133))
    return _atomic_output(filepath, pdf.output)
