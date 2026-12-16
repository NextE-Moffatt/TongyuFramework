import hashlib
import io
import json
import tempfile
import unittest
import uuid
import zipfile
from pathlib import Path
from unittest.mock import patch
from docx import Document
from tongyu_desktop.project_tools import ProjectTools
from tongyu_desktop import docx610
from tongyu_desktop.api import BrainError

class LargeDocxTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.group={'root':str(self.root),'id':'a'*32,'name':'docs'}
        self.name='【0】零号本.docx';self.path=self.root/self.name
        doc=Document();doc.add_heading('项目总体技术方案',0)
        doc.add_paragraph('中文正文'+('大型文档中的内容。'*1500))
        row=doc.add_table(rows=1,cols=2).rows[0];row.cells[0].text='指标';row.cells[1].text='末尾真实证据'
        doc.save(self.path)
        self.tools=ProjectTools(self.group,[self.name],False)
    def call(self,tool,**args):
        return self.tools.execute({'command_id':uuid.uuid4().hex,'tool':'workspace.'+tool,'args':args})
    def result(self,tool,**args):
        r=self.call(tool,**args);self.assertTrue(r['ok'],r);return json.loads(r['output'])
    def test_large_package_and_expanded_media_not_read(self):
        # A standard DOCX body plus a synthetic, stored 65 MiB media member.
        # This triggers BOTH previous whole-file and decompressed package gates.
        media=self.root/'synthetic.bin'
        with media.open('wb') as f:f.truncate(65*1024*1024)
        with zipfile.ZipFile(self.path,'a') as z:z.write(media,'word/media/synthetic.bin',compress_type=zipfile.ZIP_STORED)
        self.assertGreater(self.path.stat().st_size,64*1024*1024)
        original_open=zipfile.ZipFile.open;opened=[]
        def watched(z,member,*args,**kwargs):
            opened.append(getattr(member,'filename',member));return original_open(z,member,*args,**kwargs)
        with patch.object(zipfile.ZipFile,'open',watched):
            first=self.result('read',path=self.name,offset=0)
            parts=[first['text']];current=first
            while current['next_offset'] is not None:
                current=self.result('read_page',path=self.name,page=1,offset=current['next_offset']);parts.append(current['text'])
            all_text=''.join(parts)
            self.assertEqual(len(all_text),first['total_chars']);self.assertIn('项目总体技术方案',all_text);self.assertIn('末尾真实证据',all_text)
            self.assertEqual(hashlib.sha256(all_text.encode()).hexdigest(),first['digest'])
            self.assertGreater(first['file_bytes'],64*1024*1024)
            self.assertLess(first['body_xml_bytes'],1024*1024)
            search=self.result('search',query='末尾真实证据',path='.',offset=0)
            self.assertEqual(search['matches'][0]['path'],self.name);self.assertIn('末尾真实证据',search['matches'][0]['excerpt'])
        self.assertTrue(opened);self.assertEqual(set(opened),{'word/document.xml'})
        self.assertIn(self.name,self.tools.successful_reads)
    def test_expanded_media_with_small_zip(self):
        # Highly compressible resource causes old 32 MiB aggregate check to fail.
        with zipfile.ZipFile(self.path,'a',compression=zipfile.ZIP_DEFLATED) as z:
            with z.open('word/media/expanded.bin','w') as f:
                for _ in range(35):f.write(b'x'*(1024*1024))
        self.assertLess(self.path.stat().st_size,4*1024*1024)
        self.assertIn('中文正文',self.result('read_page',path=self.name,page=1,offset=0)['text'])
    def test_real_embedded_image(self):
        from PIL import Image
        import random
        pixels=random.Random(610).randbytes(1400*1400*3)
        image=io.BytesIO();Image.frombytes('RGB',(1400,1400),pixels).save(image,format='PNG');image.seek(0)
        doc=Document();doc.add_paragraph('图文混排正文');doc.add_picture(image);doc.add_paragraph('图后文字');doc.save(self.path)
        self.assertGreater(self.path.stat().st_size,4*1024*1024)
        text=self.result('read',path=self.name,offset=0)['text'];self.assertIn('图文混排正文',text);self.assertIn('图后文字',text)
    def test_body_beyond_old_offset_cap(self):
        ns=docx610.NS[0]
        with zipfile.ZipFile(self.path,'w',compression=zipfile.ZIP_DEFLATED) as z:
            with z.open('word/document.xml','w') as f:
                f.write(f'<w:document xmlns:w="{ns}"><w:body>'.encode())
                for _ in range(2100):f.write(b'<w:p><w:r><w:t>'+b'x'*1000+b'</w:t></w:r></w:p>')
                f.write('<w:p><w:r><w:t>很长正文的末尾</w:t></w:r></w:p></w:body></w:document>'.encode())
        r=self.result('read',path=self.name,offset=2100*1001)
        self.assertIn('很长正文的末尾',r['text']);self.assertIsNone(r['next_offset'])
    def test_changed_between_fragments(self):
        r=self.result('read',path=self.name,offset=0)
        doc=Document(self.path);doc.add_paragraph('已改变');doc.save(self.path)
        fail=self.call('read',path=self.name,offset=r['next_offset']);self.assertFalse(fail['ok']);self.assertEqual(json.loads(fail['output'])['diagnostic']['document_code'],'docx_changed')
        self.assertTrue(self.call('read',path=self.name,offset=0)['ok'])
    def test_explicit_diagnostics(self):
        for raw,code in [(b'not a zip','docx_invalid_zip'),(docx610.OLE+b'fixture','docx_ole_container')]:
            self.path.write_bytes(raw);r=self.call('read',path=self.name,offset=0);self.assertFalse(r['ok']);data=json.loads(r['output']);self.assertEqual(data['diagnostic']['document_code'],code);self.assertEqual(data['diagnostic']['file_bytes'],len(raw))
        with zipfile.ZipFile(self.path,'w') as z:z.writestr('other.xml','<x/>')
        r=self.call('read_page',path=self.name,page=1,offset=0);self.assertEqual(json.loads(r['output'])['diagnostic']['document_code'],'docx_missing_body')
    def test_unsafe_xml_and_budget(self):
        with patch.object(docx610,'XML_LIMIT',10):
            r=self.call('read',path=self.name,offset=0);self.assertFalse(r['ok']);self.assertEqual(json.loads(r['output'])['diagnostic']['document_code'],'docx_xml_budget')
        with zipfile.ZipFile(self.path,'w') as z:z.writestr('word/document.xml','<!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]><x>&e;</x>')
        r=self.call('read',path=self.name,offset=0);self.assertFalse(r['ok']);self.assertEqual(json.loads(r['output'])['diagnostic']['document_code'],'docx_unsafe_xml')
    def test_no_text_and_bad_scope(self):
        Document().save(self.path)
        r=self.call('read',path=self.name,offset=0);self.assertFalse(r['ok']);self.assertEqual(json.loads(r['output'])['diagnostic']['document_code'],'docx_no_text')
        result=self.result('search',query='something',path='.',offset=0);self.assertEqual(result['unreadable'],1)
        for path in ('../other.docx','other.docx'):
            self.assertFalse(self.call('read',path=path,offset=0)['ok'])
    def test_secret_rejection_and_offsets(self):
        doc=Document();doc.add_paragraph('API_KEY = "abcdefghijklmnop"');doc.save(self.path)
        self.assertFalse(self.call('read',path=self.name,offset=0)['ok'])
        doc=Document();doc.add_paragraph('正常文字');doc.save(self.path)
        self.assertFalse(self.call('read_page',path=self.name,page=2,offset=0)['ok'])
        self.assertFalse(self.call('read',path=self.name,offset=100)['ok'])
        self.assertFalse(self.call('read',path=self.name,offset=-1)['ok'])

if __name__=='__main__':unittest.main()
