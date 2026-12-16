import io
import json
import tempfile
import unittest
from pathlib import Path
from tongyu_desktop.customer671 import Extraction,extract_data,extract_group,edited_names,report_xlsx,clean_name,text_names,automatic_names

A='测试甲材料有限公司';B='测试乙设备有限公司'

class LocalExtractionTests(unittest.TestCase):
    def workbook(self,rows):
        from openpyxl import Workbook
        w=Workbook();s=w.active
        for r in rows:s.append(r)
        o=io.BytesIO();w.save(o);return o.getvalue()
    def test_xlsx_more_than_three_and_duplicate(self):
        names=[f'测试{i}材料有限公司' for i in range(15)]
        r=Extraction();data=self.workbook([['企业全称','联系人','账户','备注']]+[[n,'private@example.com','PRIVATE_ACCOUNT','其他乙公司'] for n in names]+[[names[0],'','','']]);extract_data(r,data,'.xlsx','名单.xlsx')
        self.assertEqual(r.names,names);self.assertEqual(r.read_files,1);self.assertTrue(all('行' in v[0] for v in r.sources.values()));self.assertNotIn('PRIVATE_ACCOUNT',repr(r))
    def test_template_examples_separate(self):
        r=Extraction();extract_data(r,self.workbook([['画像一级模块','字段名称','字段展示示例','字段类型'],['客户概览','客户名称',A,'文本型'],['基本信息','主营业务','无关示例公司','文本型']]),'.xlsx','模板.xlsx')
        self.assertEqual(r.names,[]);self.assertEqual(list(r.example_sources),[A]);self.assertEqual(len(r.templates),1)
    def test_automatic_attachment_examples_only_if_requested(self):
        r=Extraction();extract_data(r,self.workbook([['画像一级模块','字段名称','字段展示示例','字段类型'],['客户概览','客户名称',A,'文本型']]),'.xlsx','模板.xlsx')
        self.assertEqual(automatic_names(r,'请对上传文件中的企业开展调查'),[A]);self.assertEqual(automatic_names(r,'请解释这个字段模板'),[])
    def test_csv_and_gb18030(self):
        r=Extraction();extract_data(r,('客户名称,联系人\n'+A+',123\n'+B+',abc\n').encode('gb18030'),'.csv','名单.csv');self.assertEqual(r.names,[A,B])
    def test_docx_table_and_plain_text(self):
        from docx import Document
        d=Document();d.add_paragraph('目标企业：'+A+'。');table=d.add_table(rows=2,cols=2);table.cell(0,0).text='公司全称';table.cell(0,1).text='业务说明';table.cell(1,0).text=B;table.cell(1,1).text='不应抽取第三家公司';o=io.BytesIO();d.save(o)
        r=Extraction();extract_data(r,o.getvalue(),'.docx','客户资料.docx');self.assertEqual(r.names,[A,B])
        r=Extraction();extract_data(r,('1. '+A+'\n2. '+B).encode(),'.txt','名单.txt');self.assertEqual(r.names,[A,B])
    def test_pdf_text_and_blank_page(self):
        from pypdf import PdfWriter
        from pypdf.generic import DictionaryObject,NameObject,DecodedStreamObject
        writer=PdfWriter();page=writer.add_blank_page(width=612,height=792)
        font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
        page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):writer._add_object(font)})})
        stream=DecodedStreamObject();stream.set_data(b'BT /F1 12 Tf 30 740 Td (Acme Materials Ltd) Tj ET');page[NameObject('/Contents')]=writer._add_object(stream)
        o=io.BytesIO();writer.write(o);r=Extraction();extract_data(r,o.getvalue(),'.pdf','companies.pdf');self.assertEqual(r.names,['Acme Materials Ltd'])
        blank=PdfWriter();blank.add_blank_page(width=100,height=100);b=io.BytesIO();blank.write(b);r=Extraction();extract_data(r,b.getvalue(),'.pdf','scan.pdf');self.assertFalse(r.names);self.assertTrue(r.warnings)

    def test_selected_files_only_and_no_silent_failure(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/'selected.csv').write_text('客户名称\n'+A,encoding='utf-8');(root/'other.txt').write_text(B,encoding='utf-8');(root/'broken.xlsx').write_bytes(b'bad')
            r=extract_group({'root':str(root)},['selected.csv','broken.xlsx']);self.assertEqual(r.names,[A]);self.assertEqual(r.read_files,1);self.assertTrue(r.warnings)
    def test_preview_edits_and_secrets(self):
        self.assertEqual(edited_names(A+'\n'+A+'\n'+B),[A,B]);self.assertIsNone(clean_name('foo@example.com'))
        with self.assertRaises(ValueError):edited_names(A+'\nhttps://evil.example')
    def test_excel_report_literal_values_and_sources(self):
        from openpyxl import load_workbook
        report='# 企业对接价值研判报告\n## 对接决策总览\n| 企业 | 最终建议 | 主体核验 | 已审计证据条数 |\n|---|---|---|---:|\n| '+A+' | **值得对接** | 已核验 | 2 |\n## '+A+'\n### 判断理由\n=HYPERLINK("x")\n### 客户画像字段核验\n| 字段编号 / 位置 | 公开参考值 | 原定义来源 | 证据 |\n|---|---|---|---|\n| P001 | 测试值 | 公开 | [E1-1] |\n### 检索覆盖与来源\n- [E1-1] 证据 — https://example.org/a\n'
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'result.xlsx';report_xlsx(report,p);w=load_workbook(p)
            try:
                self.assertEqual(w['对接决策']['A2'].value,A);self.assertEqual(w['对接决策']['B2'].value,'值得对接');self.assertEqual(w['画像核验']['B2'].value,'P001');self.assertIn('https://example.org',w['证据来源']['C2'].value)
                self.assertFalse(any(c.data_type=='f' for s in w for row in s for c in row))
            finally:w.close()
    def test_source_routes_both_use_attachment_submission(self):
        import ast
        path=Path(__file__).resolve().parents[1]/'tongyu_desktop'/'app.py';source=path.read_text(encoding='utf-8');tree=ast.parse(source)
        methods={node.name:ast.get_source_segment(source,node) for node in ast.walk(tree) if isinstance(node,ast.FunctionDef)}
        self.assertIn('submit_customer671',methods['submit_chosen_expert']);self.assertIn('submit_customer671',methods['submit_task']);self.assertIn('customer_companies=companies',methods['customer671_ready']);self.assertNotIn('请先取消本地文件/分组',source);self.assertNotIn('QDialog(',methods['customer671_ready'])
