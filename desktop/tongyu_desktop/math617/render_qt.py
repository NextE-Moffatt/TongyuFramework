"""Optional local fallback when Node.js is absent. Uses the existing PySide6.
Only trusted bundled JS is evaluated; formula text enters a function as JSON.
This subprocess is time-limited by the parent, not the GUI thread.
"""
import sys
from pathlib import Path
from PySide6.QtCore import QCoreApplication
from PySide6.QtQml import QJSEngine, QJSValue


def main():
    payload=sys.stdin.buffer.read(300001)
    if len(payload)>300000:return 1
    app=QCoreApplication([])
    engine=QJSEngine()
    source=(Path(__file__).resolve().parent/'mathjax617.bundle.js').read_text(encoding='utf-8')
    if engine.evaluate(source,'mathjax617.bundle.js').isError():return 1
    fn=engine.evaluate('(function(payload){const b=JSON.parse(payload);if(!Array.isArray(b)||b.length>24)throw Error("batch");return JSON.stringify(b.map(x=>TongyuMath617.renderOne(x)));})')
    if fn.isError() or not fn.isCallable():return 1
    result=fn.call([QJSValue(payload.decode('utf-8'))])
    if result.isError() or not result.isString():return 1
    sys.stdout.buffer.write(result.toString().encode('utf-8'))
    return 0


if __name__=='__main__':raise SystemExit(main())
