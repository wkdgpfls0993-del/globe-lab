"""표준 라이브러리만으로 .xlsx 시트를 행 목록으로 읽는 작은 도우미 (population_build.py 에서 사용)."""
import re
import zipfile
import xml.etree.ElementTree as ET

NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def col_index(ref):
    letters = re.match(r'[A-Z]+', ref).group(0)
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def read_sheets(path):
    z = zipfile.ZipFile(path)
    shared = []
    if 'xl/sharedStrings.xml' in z.namelist():
        root = ET.fromstring(z.read('xl/sharedStrings.xml'))
        for si in root.findall('m:si', NS):
            shared.append(''.join(t.text or '' for t in si.iter('{%s}t' % NS['m'])))
    wb = ET.fromstring(z.read('xl/workbook.xml'))
    rels = ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
    relmap = {r.get('Id'): r.get('Target') for r in rels}
    out = {}
    for sh in wb.find('m:sheets', NS):
        rid = sh.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
        target = relmap[rid].lstrip('/')
        if not target.startswith('xl/'):
            target = 'xl/' + target
        root = ET.fromstring(z.read(target))
        rows = []
        for r in root.iter('{%s}row' % NS['m']):
            row = {}
            for c in r.findall('m:c', NS):
                t = c.get('t')
                v = c.find('m:v', NS)
                if t == 's' and v is not None:
                    val = shared[int(v.text)]
                elif t == 'inlineStr':
                    val = ''.join(x.text or '' for x in c.iter('{%s}t' % NS['m']))
                elif v is not None:
                    val = v.text
                    try:
                        val = float(val)
                    except ValueError:
                        pass
                else:
                    val = None
                row[col_index(c.get('r'))] = val
            if row:
                rows.append([row.get(i) for i in range(max(row) + 1)])
        out[sh.get('name')] = rows
    return out


if __name__ == '__main__':
    import sys
    for name, rows in read_sheets(sys.argv[1]).items():
        print('==', name, len(rows))
        for r in rows[:int(sys.argv[2]) if len(sys.argv) > 2 else 30]:
            print(r)
