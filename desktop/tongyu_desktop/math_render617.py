"""Offline Markdown math extraction and bounded TeX-to-SVG rendering.

No GUI import here; parser and subprocess can be tested without Qt. Source is
never written to disk, sent to a network service or interpolated into a command.
"""
from dataclasses import dataclass
import json
import importlib.util
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET

MAX_TEX = 4096
MAX_FORMULAS = 240
BATCH_SIZE = 24
MAX_SVG = 300000
ASSETS = Path(__file__).resolve().parent / 'math617'
# Recognize code fences, including common blockquote/list nesting. Indented
# code is deliberately treated as literal even if it contains dollar signs.
_FENCE = re.compile(r'^[ \t]*(?:>[ \t]*)*(?:[-+*][ \t]+|\d+[.)][ \t]+)?(`{3,}|~{3,})(.*)$')
_ENV = re.compile(r'\\begin\{(equation\*?|align\*?|alignat\*?|gather\*?|multline\*?|flalign\*?|aligned|alignedat|gathered|split|cases|[bBpPvV]?matrix|smallmatrix)\}')
_TAGS = {'svg', 'g', 'path', 'rect', 'line', 'polyline', 'polygon', 'circle', 'ellipse', 'text', 'tspan', 'title', 'desc'}
# Explicit SVG-only vocabulary from MathJax. No link or image tags, script,
# animation, embedded HTML, CSS URLs, style elements, or external references.
_ATTRS = {'width', 'height', 'viewBox', 'role', 'focusable', 'fill', 'stroke', 'stroke-width', 'transform', 'd', 'x', 'y', 'x1', 'y1', 'x2', 'y2', 'rx', 'ry', 'cx', 'cy', 'r', 'points', 'font-family', 'font-size', 'font-weight', 'font-style', 'text-anchor', 'stroke-linecap', 'stroke-linejoin', 'fill-rule', 'opacity', 'fill-opacity', 'stroke-opacity', 'stroke-dasharray', 'preserveAspectRatio', 'dominant-baseline', 'paint-order', 'dy', 'dx', 'aria-hidden'}


@dataclass(frozen=True)
class Formula:
    start: int
    end: int
    tex: str
    display: bool
    raw: str
    standalone: bool

    @property
    def key(self):
        return (self.tex, self.display)


def _escaped(text, index):
    count = 0
    index -= 1
    while index >= 0 and text[index] == '\\':
        count += 1
        index -= 1
    return count % 2 == 1


def _line_end(text, index):
    p = text.find('\n', index)
    return len(text) if p == -1 else p


def _code_fence_end(text, index, char, length):
    # index is first line after the opening marker.
    while index < len(text):
        end = _line_end(text, index)
        line = text[index:end].rstrip('\r')
        fence = _FENCE.match(line)
        if fence and fence.group(1)[0] == char and len(fence.group(1)) >= length and not fence.group(2).strip():
            return min(len(text), end+1)
        index = min(len(text), end+1)
    return len(text)


def _inline_code_end(text, index):
    end = index
    while end < len(text) and text[end] == '`':
        end += 1
    count = end-index
    pos = end
    while pos < len(text):
        start = text.find('`', pos)
        if start < 0:
            break
        finish = start
        while finish < len(text) and text[finish] == '`':
            finish += 1
        if finish-start == count:
            return finish
        pos = finish
    # An unfinished streaming code span stays literal for the rest of its line.
    return max(end, _line_end(text, end))


def _find_close(text, start, marker, limit, single_dollar=False):
    pos = start
    while pos < limit:
        end = text.find(marker, pos, limit)
        if end < 0:
            return -1
        after = end+len(marker)
        if _escaped(text, end):
            pos = after
            continue
        if marker in ('$', '$$') and ((end > 0 and text[end-1] == '$' and not _escaped(text,end-1)) or (after < len(text) and text[after] == '$')):
            pos = after
            continue
        if single_dollar and (end == start or text[end-1].isspace() or (after < len(text) and text[after].isdigit())):
            return -1
        if single_dollar and re.search(r'`|\]\(|https?://|<!--|<[/!]?[A-Za-z][A-Za-z0-9:-]*(?:\s|/?>)',text[start:end]):
            return -1
        return end
    return -1


def _currency_open(text,index):
    # "$20 and $30" and ordinary monetary amounts should not become math.
    # Numeric math such as "$2$", "$2 + x$" and "$2x$" still works.
    match=re.match(r'\d+(?:,\d{3})*(?:\.\d+)?',text[index+1:index+100])
    if not match:return False
    end=index+1+len(match.group())
    if end==len(text):return True
    following=text[end]
    if following=='$' or following in '+-*/=<>^_\\':return False
    if following.isspace():
        rest=text[end:_line_end(text,end)].lstrip()
        return not rest or rest[0] not in '+-*/=<>^_\\'
    return following in '.,;:!?，。；：！？)]}'


def extract_formulas(source):
    """Recognize common math delimiters while preserving code/currency.

    Return bounded spans. Incomplete streaming formulas and unsupported code
    environments remain untouched; there is no guessing or formula rewriting.
    """
    formulas = []
    i, n = 0, len(source)
    while i < n:
        if i == 0 or source[i-1] == '\n':
            line_end = _line_end(source, i)
            line = source[i:line_end].rstrip('\r')
            fence = _FENCE.match(line)
            if fence:
                i = _code_fence_end(source, min(n,line_end+1), fence.group(1)[0], len(fence.group(1)))
                continue
            if line.startswith(('    ', '\t')):
                i = min(n,line_end+1)
                continue
        ch = source[i]
        if ch == '`' and not _escaped(source, i):
            i = _inline_code_end(source, i)
            continue
        # Do not parse formulas inside Markdown link destinations or HTML tags.
        if source.startswith('](',i) and not _escaped(source,i):
            end = i+2
            depth = 1
            while end < n and source[end] != '\n' and depth:
                if not _escaped(source,end):
                    if source[end]=='(': depth+=1
                    elif source[end]==')': depth-=1
                end+=1
            if not depth:
                i=end
                continue
        if ch == '<' and not _escaped(source,i):
            if source.startswith('<!--',i):
                end = source.find('-->',i+4)
                i = n if end < 0 else end+3
                continue
            if re.match(r'</?[A-Za-z][A-Za-z0-9:-]*(?:\s|/?>)', source[i:i+120]) or source.startswith(('<http://','<https://'), i):
                end = source.find('>', i+1, _line_end(source,i))
                if end != -1:
                    i = end+1
                    continue
        if ch not in '$\\' or _escaped(source,i):
            i += 1
            continue
        open_len, close, display, env = 0, '', False, None
        if source.startswith('$$',i) and not source.startswith('$$$',i):
            if i and source[i-1]=='$' and not _escaped(source,i-1):
                i+=2;continue
            open_len, close, display = 2, '$$', True
        elif ch == '$' and i+1<n and not source[i+1].isspace() and source[i+1]!='$' and not (i and source[i-1]=='$' and not _escaped(source,i-1)):
            if _currency_open(source,i):
                i+=1;continue
            open_len, close = 1, '$'
        elif source.startswith(r'\(',i):
            open_len, close = 2, r'\)'
        elif source.startswith(r'\[',i):
            open_len, close, display = 2, r'\]', True
        else:
            env = _ENV.match(source,i)
            if env:
                open_len, close, display = len(env.group()), r'\end{'+env.group(1)+'}', True
        if not open_len:
            i += 1
            continue
        start = i+open_len
        limit = min(n, start+MAX_TEX+len(close)+1)
        if not display:
            limit = min(limit, _line_end(source,start))
        end = _find_close(source,start,close,limit,close=='$')
        if end < 0:
            i += open_len
            continue
        finish = end+len(close)
        tex = (source[i:finish] if env else source[start:end]).strip()
        # Do not let a delimiter on one side of a code fence consume code.
        # For dollar math, a currency pair like "$20 and $30" is rejected by
        # the closing-side digit rule above.
        if tex and len(tex)<=MAX_TEX and not any(_FENCE.match(line) for line in tex.splitlines()):
            before=source[source.rfind('\n',0,i)+1:i]
            after=source[finish:_line_end(source,finish)]
            standalone=display and not before.strip() and not after.strip()
            formulas.append(Formula(i,finish,tex,display,source[i:finish],standalone))
            if len(formulas)>MAX_FORMULAS:
                formulas.pop(0)
        i=finish
    return formulas


def prepare_markdown(source):
    """Use opaque alphanumeric placeholders before Qt parses Markdown."""
    spans = extract_formulas(source)
    if not spans:
        return source, []
    nonce=uuid.uuid4().hex
    # Tokens cannot originate in source, or be interpreted as Markdown markup.
    while nonce in source:
        nonce=uuid.uuid4().hex
    out=[]; items=[]; pos=0
    for index,span in enumerate(spans):
        token='TYMATH'+nonce+'X'+str(index)+'Z'
        out.append(source[pos:span.start])
        out.append(('\n\n'+token+'\n\n') if span.standalone else token)
        items.append((token,span))
        pos=span.end
    out.append(source[pos:])
    return ''.join(out),items


def locate_node():
    # Prefer Tongyu's already-installed managed runtime, then the system PATH.
    if os.name=='nt':
        try:
            from .managed_runtime import installed_node
            node=installed_node()
            if node and Path(node).is_file():return str(Path(node).resolve())
        except Exception:
            pass
    node=shutil.which('node.exe' if os.name=='nt' else 'node')
    if not node:return None
    path=Path(node).resolve()
    return str(path) if path.is_file() and (os.name!='nt' or path.suffix.lower()=='.exe') else None


def qt_fallback_available():
    try:return importlib.util.find_spec('PySide6.QtQml') is not None
    except (ImportError,ValueError):return False


def validate_svg(result):
    if not isinstance(result,dict):return None
    data=result.get('svg');w=result.get('width_ex');h=result.get('height_ex')
    if not isinstance(data,str) or len(data)>MAX_SVG or '<!' in data or '<?' in data:return None
    if isinstance(w,bool) or isinstance(h,bool) or not isinstance(w,(int,float)) or not isinstance(h,(int,float)):return None
    if not math.isfinite(w) or not math.isfinite(h) or not (0<w<=1200 and 0<h<=600):return None
    try:root=ET.fromstring(data)
    except ET.ParseError:return None
    namespace='{http://www.w3.org/2000/svg}'
    if root.tag!=namespace+'svg':return None
    if len(list(root.iter()))>16000:return None
    for element in root.iter():
        if not element.tag.startswith(namespace) or element.tag[len(namespace):] not in _TAGS:return None
        for name,value in element.attrib.items():
            if name not in _ATTRS and not re.fullmatch(r'data-[a-zA-Z0-9_-]+',name):return None
            if re.search(r'(?i)url\s*\(|javascript\s*:|file\s*:|https?\s*:|data\s*:',value):return None
    return (data,float(w),float(h))


def render_batch(keys):
    """One bounded local subprocess. A missing runtime is a soft failure.

    The worker gets formula text alone, not a whole conversation, and a minimal
    environment that excludes API keys, proxies and NODE_OPTIONS.
    """
    if len(keys)>BATCH_SIZE:raise ValueError('math batch too large')
    node=locate_node()
    if node:
        script=ASSETS/'render.cjs'
        command=[node,'--max-old-space-size=192',str(script)]
    elif qt_fallback_available():
        script=ASSETS/'render_qt.py'
        command=[sys.executable,'-I',str(script)]
    else:return {},'本地 Node.js 或 QtQml 未找到，公式暂以 LaTeX 源码显示。'
    if not script.is_file():return {},'本地公式组件缺失，公式暂以 LaTeX 源码显示。'
    env={k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','TEMP','TMP','TMPDIR','SYSTEMDRIVE','COMSPEC','OS','LANG','LC_ALL','LC_CTYPE'}}
    wire=json.dumps([{'tex':tex,'display':display} for tex,display in keys],ensure_ascii=False).encode('utf-8')
    try:
        result=subprocess.run(command,input=wire,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,cwd=str(ASSETS),env=env,timeout=12,shell=False,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),check=True)
        if len(result.stdout)>MAX_SVG*BATCH_SIZE*2:return {},'公式渲染结果超出限制，已保留原文。'
        response=json.loads(result.stdout)
        if not isinstance(response,list) or len(response)!=len(keys):raise ValueError('invalid renderer response')
        return {key:validate_svg(value) for key,value in zip(keys,response)},''
    except (OSError,subprocess.SubprocessError,ValueError,UnicodeError):
        return {},'本地公式渲染异常或超时，已保留 LaTeX 原文。'
