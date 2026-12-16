import ast
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from tongyu_desktop.math_render617 import (
    extract_formulas,prepare_markdown,render_batch,validate_svg,locate_node,
    MAX_TEX,BATCH_SIZE,MAX_FORMULAS
)

ROOT=Path(__file__).resolve().parents[1]


class FormulaParserTests(unittest.TestCase):
    def test_four_delimiters_and_environment(self):
        text='行内 $x_i$，'+r'\(\pi_\theta\)'+'。\n'+r'$$\frac{a}{b}$$'+'\n'+r'\[\sum_{i=1}^n x_i\]'+'\n'+r'\begin{aligned}a&=b\\c&=d\end{aligned}'
        spans=extract_formulas(text)
        self.assertEqual(len(spans),5)
        self.assertEqual([x.display for x in spans],[False,False,True,True,True])
        self.assertEqual([x.standalone for x in spans],[False,False,True,True,True])
        self.assertEqual(spans[0].tex,'x_i')
        self.assertEqual(spans[-1].tex,r'\begin{aligned}a&=b\\c&=d\end{aligned}')
        for s in spans:self.assertEqual(text[s.start:s.end],s.raw)

    def test_inline_and_fenced_code_unchanged(self):
        text='```python\nprint("$x$")\n```\n~~~latex\n$$x+y$$\n~~~\n`$a$` `` $b$ ` ` ``\n    $c$\n> ```js\n> "$d$"\n> ```\n'+r'$e$'
        self.assertEqual([x.tex for x in extract_formulas(text)],['e'])
        prepared,items=prepare_markdown(text)
        self.assertEqual(len(items),1)
        self.assertIn('print("$x$")',prepared)
        self.assertIn('~~~latex\n$$x+y$$\n~~~',prepared)
        self.assertIn('`$a$`',prepared)
        self.assertIn('    $c$',prepared)

    def test_money_escaped_markers_and_url_unchanged(self):
        text=r'价格 $20 and $30. 预算 \$100。 [link](https://example.com/$foo$) <https://example.com/$bar$> <!-- $hide$ --> $x=2$'
        spans=extract_formulas(text)
        self.assertEqual([s.tex for s in spans],['x=2'])
        p,_=prepare_markdown(text)
        self.assertIn('$20 and $30',p)
        self.assertIn(r'\$100',p)
        self.assertIn('https://example.com/$foo$',p)

    def test_unclosed_stream_literal(self):
        self.assertEqual(prepare_markdown(r'$$\frac{x}{')[0],r'$$\frac{x}{')
        self.assertEqual(prepare_markdown(r'\[x_i')[0],r'\[x_i')
        self.assertEqual(extract_formulas('```\n$x$'),[])
        self.assertEqual(len(extract_formulas(r'$$\frac{x}{2}$$')),1)

    def test_placeholders_preserve_markdown_and_block_break(self):
        text='## Formula\n**ratio** $r_t$\n'+r'$$\mathbb{E}[R]$$'+'\n| x | $y$ |\n|---|---|\n'
        out,items=prepare_markdown(text)
        self.assertEqual(len(items),3)
        self.assertIn('## Formula',out);self.assertIn('**ratio**',out)
        self.assertIn('\n\n'+items[1][0]+'\n\n',out)
        self.assertIn('| x | '+items[2][0]+' |',out)
        self.assertNotIn(r'\mathbb',out)
        self.assertEqual(items[1][1].raw,r'$$\mathbb{E}[R]$$')

    def test_bounds_preserve_source(self):
        text='$$'+'x'*(MAX_TEX+1)+'$$'
        self.assertEqual(prepare_markdown(text),(text,[]))
        text=' '.join(f'$x_{i}$' for i in range(MAX_FORMULAS+10))
        _,items=prepare_markdown(text)
        self.assertEqual(len(items),MAX_FORMULAS)
        self.assertEqual(items[-1][1].tex,f'x_{MAX_FORMULAS+9}')

    def test_render_without_runtime_soft_failure(self):
        with patch('tongyu_desktop.math_render617.locate_node',return_value=None),patch('tongyu_desktop.math_render617.qt_fallback_available',return_value=False):
            result,error=render_batch([('x',False)])
        self.assertEqual(result,{})
        self.assertIn('Node.js',error)
        with self.assertRaises(ValueError):render_batch([('x',False)]*(BATCH_SIZE+1))

    def test_svg_rejects_network_script_and_invalid_geometry(self):
        base={'width_ex':1,'height_ex':1}
        for content in ['<image href="https://example.org/x"/>','<script/>','<foreignObject/>','<g fill="url(https://example.org/x)"/>','<path onload="evil()"/>','<use href="file:///C:/secret"/>']:
            svg='<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1">'+content+'</svg>'
            self.assertIsNone(validate_svg({**base,'svg':svg}),content)
        safe='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><path d="M0 0 L10 10"/></svg>'
        self.assertIsNotNone(validate_svg({**base,'svg':safe}))
        self.assertIsNone(validate_svg({'svg':safe,'width_ex':float('inf'),'height_ex':1}))
        self.assertIsNone(validate_svg({'svg':safe,'width_ex':-1,'height_ex':1}))

    def test_all_three_views_use_math_widget_and_no_remote_loader(self):
        app=(ROOT/'tongyu_desktop'/'app.py').read_text(encoding='utf-8')
        self.assertIn('from .math_view617 import MarkdownView, shutdown_math_renderer',app)
        for view in ('output','task_output','step_detail'):self.assertIn('self.'+view+'=MarkdownView()',app)
        source=(ROOT/'tongyu_desktop'/'math_view617.py').read_text(encoding='utf-8')
        tree=ast.parse(source)
        view=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name=='MarkdownView')
        loader=next(x for x in view.body if isinstance(x,ast.FunctionDef) and x.name=='loadResource')
        self.assertEqual(len(loader.body),1)
        self.assertIsInstance(loader.body[0],ast.Return)
        self.assertIsNone(loader.body[0].value.value)
        self.assertIn('MarkdownNoHTML',source)
        self.assertIn('QTextImageFormat',source)
        self.assertIn('generation!=self._generation',source)


@unittest.skipUnless(locate_node(),'local Node.js not installed')
class ActualMathJaxTests(unittest.TestCase):
    def test_ppo_and_matrix_actual_svg(self):
        keys=[(r'\nabla_\theta J(\theta) = \mathbb{E}\big[\nabla_\theta\log\pi_\theta(a_t|s_t)\hat A_t\big]',True),
              (r'\max_\theta\mathbb{E}\Big[\frac{\pi_\theta(a_t|s_t)}{\pi_{\theta_{old}}(a_t|s_t)}\hat A_t\Big]\quad\text{s.t.}\quad\mathbb{E}[D_{KL}(\pi_{\theta_{old}}\|\pi_\theta)]\le\delta',True),
              (r'r_t(\theta)=\frac{\pi_\theta(a_t|s_t)}{\pi_{\theta_{old}}(a_t|s_t)}',False),
              (r'\begin{bmatrix}1&2\\3&4\end{bmatrix}',True),
              (r'\begin{aligned}a&=b+c\\d&=e\end{aligned}',True),
              (r'\begin{cases}x^2&x>0\\0&x\le0\end{cases}',True),
              (r'\sqrt{\frac{1}{n}\sum_{i=1}^n x_i^2}',True),
              (r'\text{中文测试}',True)]
        result,error=render_batch(keys)
        self.assertEqual(error,'')
        self.assertEqual(len(result),len(keys))
        for key in keys:
            self.assertIsNotNone(result[key],key)
            svg,w,h=result[key]
            self.assertGreater(w,0);self.assertGreater(h,0)
            self.assertIn('<svg',svg)
            self.assertNotIn('<image',svg)
            self.assertNotIn('href=',svg)

    def test_invalid_and_untrusted_commands_fall_back(self):
        keys=[(r'\href{https://example.org}{x}',True),(r'\require{html}',True),(r'\includegraphics{file:///secret}',True),(r'\notacommand',False),(r'\frac{1}{',True),(r'x^2',False)]
        result,error=render_batch(keys)
        self.assertEqual(error,'')
        for key in keys[:-1]:self.assertIsNone(result[key],key)
        self.assertIsNotNone(result[keys[-1]])


if __name__=='__main__':unittest.main()
