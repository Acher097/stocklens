"""Export the same self-contained report and audit JSON without network or secrets."""
import argparse
import json
from pathlib import Path
from backend.analysis import sample

ROOT = Path(__file__).resolve().parents[1]


def export(result, folder):
    folder.mkdir(parents=True, exist_ok=True)
    ui = ROOT / 'frontend'
    template = (ui/'analysis.html').read_text(encoding='utf-8')
    template = template.replace('<link rel="icon" href="logo.svg">','').replace('<img src="logo.svg" alt="" width="32">','')
    css = (ui/'analysis.css').read_text(encoding='utf-8')
    template = template.replace('<link rel="stylesheet" href="analysis.css">','<style>'+css+'</style>')
    bundle = json.dumps(result,ensure_ascii=False).replace('<',r'\u003c')
    for file in ['analysis.js','study-ui.js']:
        script = (ui/file).read_text(encoding='utf-8')
        if file == 'analysis.js':
            script='window.STOCKLENS_REPORT='+bundle+';\n'+script
        template = template.replace(f'<script src="{file}"></script>', '<script>'+script+'</script>')
    base = folder / (result['code']+'_场内外综合分析')
    base.with_suffix('.html').write_text(template,encoding='utf-8')
    base.with_suffix('.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return base.with_suffix('.html')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'output'/'study')
    args=parser.parse_args()
    print(export(sample('600519'),args.output))
