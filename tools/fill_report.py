#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mengisi template laporan (docx) dari report/content.json lalu (opsional) mengekspor PDF.

Pakai: python3 tools/fill_report.py report/template.docx report/content.json report/Laporan_EAS.docx
"""
import copy
import json
import subprocess
import sys

from docx import Document
from docx.shared import Cm, Pt
from docx.oxml.ns import qn

GRAY_KEYS = ['ai', '__delete__', 's1_1', 's1_3', 's2_3', 's2_5', 's3_1', 's3_2',
             's4_2', 's5_1', 's5_2', 's6']


def is_gray(p):
    """Paragraf petunjuk = abu-abu (808080) DAN diawali '[' (so '(tanda tangan)' tidak ikut)."""
    if not p.text.strip().startswith('['):
        return False
    for r in p.runs:
        c = r.font.color
        if c is not None and c.type is not None and str(c.rgb) == '808080':
            return True
    return False


def new_par_after(ref_el, text, like_p=None):
    """Sisipkan paragraf teks biasa setelah elemen XML ref_el; kembalikan elemen baru."""
    from docx.text.paragraph import Paragraph
    p_el = copy.deepcopy(like_p._p) if like_p is not None else None
    if p_el is None:
        from docx.oxml import OxmlElement
        p_el = OxmlElement('w:p')
    for child in list(p_el):
        if child.tag != qn('w:pPr'):
            p_el.remove(child)
    ref_el.addnext(p_el)
    par = Paragraph(p_el, None)
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run = par.add_run(text)
    run.italic = False
    return p_el


def replace_gray(p, texts, normal_like):
    ref = p._p
    for t in texts:
        ref = new_par_after(ref, t, normal_like)
    p._p.getparent().remove(p._p)


def set_cell_text(cell, text):
    p = cell.paragraphs[0]
    if p.runs:
        p.runs[0].text = str(text)
        for r in p.runs[1:]:
            r.text = ''
    else:
        p.add_run(str(text)).font.size = Pt(10)
    for extra in cell.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)


def set_cell_lines(cell, lines):
    base = cell.paragraphs[0]._p
    for extra in cell.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)
    proto = copy.deepcopy(base)
    first = True
    prev = base
    for ln in lines:
        if first:
            el = base
            first = False
        else:
            el = copy.deepcopy(proto)
            prev.addnext(el)
        runs = el.findall(qn('w:r'))
        for r in runs[1:]:
            el.remove(r)
        if runs:
            for t in runs[0].findall(qn('w:t')):
                runs[0].remove(t)
            from docx.oxml import OxmlElement
            t = OxmlElement('w:t')
            t.text = ln
            t.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
            runs[0].append(t)
        prev = el


def fill_table(table, rows):
    need = len(rows) + 1
    while len(table.rows) < need:
        table._tbl.append(copy.deepcopy(table.rows[-1]._tr))
    while len(table.rows) > need:
        table._tbl.remove(table.rows[-1]._tr)
    for ri, row in enumerate(rows, start=1):
        for ci, val in enumerate(row):
            set_cell_text(table.cell(ri, ci), val)


def put_images(cell, paths, width_cm=15.0):
    from PIL import Image
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    tbl = cell._tc.getparent().getparent()
    # Set tblW, gridCol, and tcW to 9072 dxa (16.0 cm) so LibreOffice never clips images
    for tblW in tbl.findall('.//' + qn('w:tblW')):
        tblW.set(qn('w:w'), '9072')
        tblW.set(qn('w:type'), 'dxa')
    for gc in tbl.findall('.//' + qn('w:gridCol')):
        gc.set(qn('w:w'), '9072')
    for tcW in tbl.findall('.//' + qn('w:tcW')):
        tcW.set(qn('w:w'), '9072')
        tcW.set(qn('w:type'), 'dxa')

    if isinstance(paths, str):
        paths = [paths]
    max_h = 8.2 if len(paths) > 1 else 10.5
    max_w = 15.0

    def best_w(img_path):
        im_w, im_h = Image.open(img_path).size
        aspect = im_w / float(im_h)
        w = min(max_w, max_h * aspect)
        return Cm(w)

    for extra in cell.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)
    p = cell.paragraphs[0]
    for r in p.runs:
        r.text = ''
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(paths[0], width=best_w(paths[0]))
    for path in paths[1:]:
        np_ = cell.add_paragraph()
        np_.alignment = WD_ALIGN_PARAGRAPH.CENTER
        np_.add_run().add_picture(path, width=best_w(path))


def main():
    tpl, cj, out = sys.argv[1], sys.argv[2], sys.argv[3]
    with open(cj, encoding='utf-8') as f:
        c = json.load(f)
    d = Document(tpl)
    tabs = d.tables

    # sampul
    cv = c.get('cover', {})
    for i, key in enumerate(['nama', 'nrp', None, 'github', 'youtube', 'bag']):
        if key and key in cv:
            cell = tabs[0].cell(i, 1)
            set_cell_text(cell, ': ' + cv[key])

    normal_like = next(p for p in d.paragraphs if p.text.strip() and not is_gray(p)
                       and p.style.name == 'Normal')

    # paragraf abu-abu (petunjuk)
    grays = [p for p in d.paragraphs if is_gray(p)]
    assert len(grays) == len(GRAY_KEYS), 'jumlah paragraf petunjuk berubah: %d' % len(grays)
    for p, key in zip(grays, GRAY_KEYS):
        if key == '__delete__':
            p._p.getparent().remove(p._p)
        else:
            texts = c.get('gray', {}).get(key)
            if texts:
                replace_gray(p, texts if isinstance(texts, list) else [texts], normal_like)
            else:
                print('PERINGATAN: isi untuk "%s" belum ada (petunjuk dihapus)' % key)
                p._p.getparent().remove(p._p)

    for idx, rows in c.get('tables', {}).items():
        fill_table(tabs[int(idx)], rows)
    for idx, lines in c.get('code', {}).items():
        set_cell_lines(tabs[int(idx)].cell(0, 0), lines)
    for idx, paths in c.get('images', {}).items():
        put_images(tabs[int(idx)].cell(0, 0), paths)

    # tanda tangan / nama
    if 'signature_name' in c:
        for p in d.paragraphs:
            if p.text.strip() == 'Nama / NRP':
                set_cell_text_par = p.runs[0] if p.runs else p.add_run()
                set_cell_text_par.text = c['signature_name']
                for r in p.runs[1:]:
                    r.text = ''
            elif p.text.strip().startswith('Surabaya, ......'):
                p.runs[0].text = 'Surabaya, 20 Desember 2026'
                for r in p.runs[1:]:
                    r.text = ''
            elif p.text.strip() == '(tanda tangan)' and 'signature_image' in c:
                for r in p.runs:
                    r.text = ''
                p.runs[0].font.italic = False
                p.add_run().add_picture(c['signature_image'], width=Cm(4.2))

    # paragraf tambahan setelah caption
    for prefix, texts in c.get('after', {}).items():
        for p in d.paragraphs:
            if p.text.strip().startswith(prefix):
                ref = p._p
                if prefix.startswith('Tabel'):
                    nxt = ref.getnext()
                    while nxt is not None and nxt.tag != qn('w:tbl'):
                        nxt = nxt.getnext()
                    if nxt is not None:
                        ref = nxt
                for t in texts:
                    ref = new_par_after(ref, t, normal_like)
                break
        else:
            print('PERINGATAN: caption "%s" tidak ditemukan' % prefix)

    d.save(out)
    print('tersimpan:', out)
    if len(sys.argv) > 4 and sys.argv[4] == '--pdf':
        subprocess.check_call(['soffice', '--headless', '--convert-to', 'pdf',
                               '--outdir', out.rsplit('/', 1)[0] if '/' in out else '.', out])


if __name__ == '__main__':
    main()
