import unittest
from tongyu_desktop.ui_perf682 import DeltaBatch, responsive_columns, rich_block_style, stream_batched

class UI682(unittest.TestCase):
    def test_stream_exact_text_no_per_token_render(self):
        emitted=[];t=[0.0];batch=DeltaBatch(emitted.append,clock=lambda:t[0]);expected=[]
        for i in range(5000):
            v=str(i)+'\n';expected.append(v);batch.add(v);t[0]+=.001
        batch.flush();self.assertEqual(''.join(emitted),''.join(expected));self.assertLess(len(emitted),100)
    def test_stream_flushes_on_failure(self):
        emitted=[]
        def call(sid,wire,emit,progress,**opts):
            emit('partial');raise RuntimeError('network')
        with self.assertRaises(RuntimeError):stream_batched(call,'s','w',emitted.append,None)
        self.assertEqual(emitted,['partial'])
    def test_width_budget(self):
        for width in (230,315,640,650,970,975,1200,1920):
            n=responsive_columns(width)
            self.assertTrue(n==1 or n*315+(n-1)*14<=width)
        self.assertEqual(responsive_columns(630),1)
        self.assertEqual(responsive_columns(975),3)
        self.assertEqual(responsive_columns(900,235,14,4),3)
    def test_long_document_uses_native_styles(self):
        self.assertFalse(rich_block_style(50000));self.assertFalse(rich_block_style(4000,20));self.assertTrue(rich_block_style(1000,3))
