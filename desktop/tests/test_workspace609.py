import tempfile,unittest,uuid,json
from pathlib import Path
from tongyu_desktop.project_tools import ProjectTools
from tongyu_desktop import fileops609 as f
from tongyu_desktop.api import BrainError

class Workspace609(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)/'work';self.root.mkdir();self.backup=self.root.parent/'backup';self.group={'id':'a'*32,'root':str(self.root),'name':'test'}
        (self.root/'one.txt').write_text('original',encoding='utf-8')
    def tools(self,edit=True,selected=None):return ProjectTools(self.group,selected or [],edit)
    def call(self,t,tool,**args):
        r=t.execute({'command_id':uuid.uuid4().hex,'tool':'workspace.'+tool,'args':args});self.assertTrue(r['ok'],r);return json.loads(r['output'])
    def apply(self,t,op):return f.apply(t,op['operation_id'],self.backup)
    def test_copy_move_delete_backup(self):
        t=self.tools();o=self.call(t,'copy',path='one.txt',destination='two.txt');self.assertFalse((self.root/'two.txt').exists());self.apply(t,o);self.assertEqual((self.root/'two.txt').read_text(),'original')
        o=self.call(t,'move',path='two.txt',destination='three.txt');self.assertTrue((self.root/'two.txt').exists());b=self.apply(t,o);self.assertEqual(b.read_text(),'original');self.assertFalse((self.root/'two.txt').exists());self.assertTrue((self.root/'three.txt').exists())
        o=self.call(t,'delete',path='three.txt');b=self.apply(t,o);self.assertFalse((self.root/'three.txt').exists());self.assertEqual(b.read_text(),'original')
    def test_directory_and_scope(self):
        t=self.tools();o=self.call(t,'mkdir',path='sub');self.assertFalse((self.root/'sub').exists());self.apply(t,o);self.assertIn('sub',self.call(t,'directories',offset=0)['directories']);(self.root/'sub/f.txt').write_text('data')
        with self.assertRaises(BrainError):f.stage_dir(t,'rmdir','sub')
        (self.root/'sub/f.txt').unlink();self.apply(t,self.call(t,'rmdir',path='sub'));self.assertFalse((self.root/'sub').exists())
        for path in ('../outside','/.env','.env'):
            with self.assertRaises(BrainError):f.stage_file(t,'delete',path)
        with self.assertRaises(BrainError):f.stage_file(self.tools(False),'delete','one.txt')
        with self.assertRaises(BrainError):f.stage_file(self.tools(True,['one.txt']),'copy','one.txt','two.txt')
    def test_stale_and_conflict(self):
        t=self.tools();o=self.call(t,'delete',path='one.txt');(self.root/'one.txt').write_text('changed')
        with self.assertRaises(BrainError):self.apply(t,o)
        with self.assertRaises(BrainError):f.stage_file(t,'move','one.txt','two.txt')
        self.assertEqual((self.root/'one.txt').read_text(),'changed')
    def test_paged_and_stats(self):
        t=self.tools(False);(self.root/'big.txt').write_text('a'*14000);r=self.call(t,'read_page',path='big.txt',page=1,offset=0);self.assertEqual(r['next_offset'],6500);self.assertEqual(self.call(t,'read_page',path='big.txt',page=1,offset=13000)['text'],'a'*1000)
        (self.root/'data.csv').write_text('value,name\n1,a\n3,b\n5,c\n,d\nq,e\n');s=self.call(t,'table_stats',path='data.csv',column='value',sheet='');self.assertEqual((s['numeric_count'],s['mean'],s['missing'],s['nonnumeric']),(3,3.,1,1))
    def test_office_create_edit_and_paginate(self):
        from docx import Document
        from openpyxl import load_workbook
        from pptx import Presentation
        t=self.tools()
        for path,spec in [('report.docx',{'title':'Title','paragraphs':['Old text']}),('data.xlsx',{'sheet':'Data','rows':[['value']]+[[i] for i in range(1,252)]}),('slides.pptx',{'slides':[{'title':'Old title','bullets':['item']}]})]:
            o=self.call(t,'office_create',path=path,spec=spec);self.assertFalse((self.root/path).exists());self.apply(t,o)
        r=self.call(t,'read_page',path='data.xlsx',page=1,offset=220);self.assertEqual(r['total_rows'],252);self.assertIn('[220]',r['text'])
        for path,op in [('report.docx',{'old':'Old text','new':'New text'}),('data.xlsx',{'sheet':'Data','cell':'A2','old':1,'new':100}),('slides.pptx',{'slide':1,'old':'Old title','new':'New title'})]:
            b=self.apply(t,self.call(t,'office_edit',path=path,operation=op));self.assertTrue(b.exists())
        self.assertEqual(Document(self.root/'report.docx').paragraphs[-1].text,'New text');w=load_workbook(self.root/'data.xlsx');self.assertEqual(w['Data']['A2'].value,100);w.close();self.assertEqual(Presentation(self.root/'slides.pptx').slides[0].shapes.title.text,'New title')
