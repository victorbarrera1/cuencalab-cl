from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
from .benchmark import ROOT

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path=='/api/results':
            path=ROOT/'demo_results.json'
            if not path.exists(): self.send_error(404,'Run cuencalab evaluate first');return
            body=path.read_bytes();self.send_response(200);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
        rel='index.html' if self.path=='/' else self.path.lstrip('/')
        p=(ROOT/'cuencalab/static'/rel).resolve()
        if not p.is_relative_to((ROOT/'cuencalab/static').resolve()) or not p.is_file(): self.send_error(404);return
        body=p.read_bytes();typ='text/html; charset=utf-8' if p.suffix=='.html' else 'application/octet-stream'
        self.send_response(200);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def log_message(self,*args): pass

def serve(host='127.0.0.1',port=8765):
    server=ThreadingHTTPServer((host,port),Handler);print(f'CuencaLab at http://{host}:{port}');server.serve_forever()
