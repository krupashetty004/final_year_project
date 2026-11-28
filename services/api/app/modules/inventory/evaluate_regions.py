"""Score exported, independently labelled shelf-region predictions; does not run inference."""
import argparse,json
from pathlib import Path
from collections import Counter
from .field_metrics import evaluate_regions

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--iou',type=float,default=.5)
    a=p.parse_args()
    rows=[json.loads(line) for line in a.manifest.read_text(encoding='utf-8').splitlines() if line.strip()]
    metrics=evaluate_regions(rows,a.iou)
    report={'source_kinds':dict(Counter(r['source_kind'] for r in rows if r['split']=='test')),
        'provenance':'Manifest declarations; operator must independently verify permissions, hashes, labels and prediction provenance.',
        'metrics':metrics}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':main()
