from __future__ import annotations
import argparse, json
from pathlib import Path
from .benchmark import run, ROOT

def main(argv=None):
    p=argparse.ArgumentParser(prog='cuencalab',description='Reproducible historical CAMELS-CL 7-day streamflow benchmark')
    sub=p.add_subparsers(dest='command',required=True)
    ev=sub.add_parser('evaluate',help='run the chronological benchmark')
    ev.add_argument('--stream',type=Path,default=ROOT/'data/streamflow.zip')
    ev.add_argument('--attributes',type=Path,default=ROOT/'data/attributes.zip')
    ev.add_argument('--out',type=Path,default=ROOT/'demo_results.json')
    sv=sub.add_parser('serve',help='serve the interactive dashboard and JSON API')
    sv.add_argument('--host',default='127.0.0.1');sv.add_argument('--port',type=int,default=8765)
    args=p.parse_args(argv)
    if args.command=='evaluate':
        result=run(args.stream,args.attributes,args.out)
        print(json.dumps({'output':str(args.out),'basins':len(result['basins']),'aggregate':result['aggregate']},indent=2));return 0
    from .server import serve
    serve(args.host,args.port);return 0
if __name__=='__main__': raise SystemExit(main())
